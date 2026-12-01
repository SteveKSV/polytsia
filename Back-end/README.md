# Полиця — Back-end (ASP.NET Core 8 · EF Core 8 · SQL Server · Code First)

## Екрани фронтенду → API → дані

| Екран | Запит | Що повертає / де зберігається |
|---|---|---|
| Вхід, «Вийти» | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/refresh` (вбудований Identity API) | bearer-токен; «Вийти» = фронтенд забуває токен |
| «Як ти почуваєшся зараз?» → «Підібрати текст» | `POST /api/sessions` `{anxiety,sadness,fatigue,energy}` (0–10) | `ReadingSession` (оцінка «до») + 3 `SessionItem`; відповідь — три картки |
| «Ми підібрали три тексти» | (з відповіді вище) | `title`, `author`, `primaryTag`, `tags[]`, `iconKey`, `readingMinutes`, `music` |
| Читалка (таймер, звук, розмір шрифту) | `GET /api/sessions/{sessionId}/items/{itemId}` | `format` (`prose`/`verse`), `blocks[]`, `music.audioUrl`; фіксується `OpenedAtUtc` |
| «А як ти почуваєшся тепер?» → «Зберегти результат» | `POST /api/sessions/{sessionId}/complete` `{itemId, readSeconds, after:{…}}` | зміни `5 → 7 (+2)`, `outcome`, `support` |
| «Твоя оцінка стану змінилася» → «Читати ще» | (нова сесія з оцінкою «після» як новим «до») | сервер не показує тексти, які вже пропонував цьому користувачу |
| «Історія» | `GET /api/history?take=50` | `averages` (плитки 5.0 → 6.0), `series` (графік), `sessions` (список) |
| «Очистити історію» | `DELETE /api/history` | видаляє сесії та їхні пункти |
| Каталог музики | `GET /api/music?category=Calm`, `GET /api/music/{id}` | треки з `audioUrl` (пряме посилання), `mimeType`, `license`, `attribution`, `sourceUrl` |
| «Профіль» | `GET/PUT/DELETE /api/me` | ім'я, розмір шрифту, звук за замовчуванням; видалення акаунту з усіма даними |

Авторизація: заголовок `Authorization: Bearer <accessToken>` на всіх `/api/sessions`, `/api/history`, `/api/me`.

## Запуск
```bash
# SQL Server у Docker (або LocalDB — рядок підключення в appsettings.json)
docker run -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD='Your_strong_Passw0rd' -p 1433:1433 -d mcr.microsoft.com/mssql/server:2022-latest
# ConnectionStrings:Default = "Server=localhost,1433;Database=ReadToHeal;User Id=sa;Password=Your_strong_Passw0rd;TrustServerCertificate=True"

cd ReadToHeal.Api
dotnet tool install --global dotnet-ef
dotnet ef migrations add InitialCreate    # лише якщо в проєкті ще немає папки Migrations
dotnet ef database update
# корпус і музика лежать у Machine Learning/Experiments/data (шлях від Back-end/ReadToHeal.Api)
dotnet run -- import --fragments "../../Machine Learning/Experiments/data/analyzed_fragments_tabularisai_ft_v3.jsonl" --music "../../Machine Learning/Experiments/data/music_cc0_catalog.csv"
dotnet run -- check-music     # HEAD/GET-перевірка кожного посилання на аудіо (потрібен інтернет)
dotnet run
# якщо змінили лексикон тегів:  dotnet run -- retag

# тест логіки без БД: очищення, теги, підбір, історія, безпека в довгих траєкторіях (S4c)
dotnet run --project ../tools/Harness -- "../../Machine Learning/Experiments/data/analyzed_fragments_tabularisai_ft_v3.jsonl" ../tools/Harness/fixtures/music_cc0_catalog.csv
```

Імпорт пропускає твори, які вже є в базі. Щоб замінити розмітку емоцій у вже заповненій базі, спершу перестворіть її: `dotnet ef database drop`, потім `dotnet ef database update` та імпорт (акаунти й історія при цьому видаляються).

## Підключення фронтенду (CRA)
- Бекенд у режимі Development слухає `http://localhost:5080` (`Properties/launchSettings.json`). Фронтенд бере адресу з `REACT_APP_API_URL` (типово саме цю).
- **CORS:** дозволені джерела — `Cors:Origins` в `appsettings.json` (типово `http://localhost:3000` і `http://localhost:5173`). Для іншого порту/домену фронтенду додайте його туди, інакше браузер заблокує запити.
- Для продакшену фронтенд і бекенд мають працювати по **https** (змішаний вміст блокується браузером, зокрема й аудіо).
- Токени (`accessToken` ~1 год, `refreshToken`) фронтенд зберігає в `localStorage`/`sessionStorage` і оновлює сам через `/api/auth/refresh`.
- Дати в API — UTC (позначка `Z`).

## Що робить імпорт із даними
- **Очищення** (`TextCleaner`): прибирає `[1]`, `[1878]`, `____`, дату/місце й заголовки в кінці; у прози відрізає обірвані абзаци з країв; вірші зводить до рядків через `\n`.
- **Читабельність** (`Fragment.IsReadable`): драми («Лісова пісня», «Бояриня» — 32 фрагменти) виключено з видачі; решта 508 читабельні.
- **Теги й іконки** (`TextTagger` + лексикон на 27 тем): `Tag`/`FragmentTag`; головний тег — відносно середнього по корпусу. Чутливі теми («втрата», «війна й неволя») мають `IsSensitive`.
- Назва «(альтернативне джерело…)» очищується.

## Безпека видачі (важливо)
Автотеги й класифікатор помиляються. Тому при тривозі/смутку ≥ 7:
1. якщо є ≥ 8 фрагментів зі `ReviewStatus = 'Approved'` — пропонуються лише вони;
2. інакше — лише фрагменти без чутливих тем;
3. інакше — без обмежень (запасний варіант).

**Межі безпеки за емоціями** (`FragmentRanker.PickManySafe`). Якщо хоча б один повзунок у стані ризику (тривога ≥ 7: страх ≤ 0,5, гнів ≤ 0,6; смуток ≥ 7: смуток ≤ 0,5, презирство ≤ 0,5; втома ≥ 7: гнів, страх, розчарування ≤ 0,6), межі **не послаблюються ніколи**:
- якщо нових текстів у межах менше 8, додаються безпечні тексти, які користувач бачив найдавніше;
- якщо безпечних немає зовсім, система показує менше трьох текстів;
- поза станом ризику підбір працює як раніше: межі можуть послаблюватися кроком 0,15, щоб завжди було з чого вибрати.

Обґрунтування — етап 3 експериментів (`Machine Learning/Experiments`, стратегія S4c): за 50 сесій у важкому стані частка текстів поза межами впала з 44–93 % до 0 %.

```sql
-- що переглянути (прочитайте самі!)
SELECT TOP 100 f.Id, w.Author, w.Title, f.DominantEmotion, f.WordCount, LEFT(f.[Text], 300) AS Preview
FROM Fragments f JOIN Works w ON w.Id = f.WorkId WHERE f.ReviewStatus = 'Pending' AND f.IsReadable = 1;
UPDATE Fragments SET ReviewStatus = 'Approved' WHERE Id IN (…);   -- підходить для тривожного/сумного читача
UPDATE Fragments SET ReviewStatus = 'Rejected' WHERE Id IN (…);   -- не показувати нікому
```
Кеш оновлюється раз на 10 хв (або перезапуск).

## Музика
**Каталог** `music_cc0_catalog.csv` (генерується `tools/music/make_catalog.py`): 36 треків, по 6 на категорію, з двох колекцій Internet Archive,
на сторінках яких стоїть **CC0 1.0** (жодних умов; атрибуція не обов'язкова, але надається для плеєра):
- `OpenGoldbergVariations` — Kimiko Ishizaka, Бах «Goldberg Variations» (CC0 заявлено й на opengoldbergvariations.org);
- `musopen-chopin` — Musopen, The Complete Chopin Collection (завантажив акаунт musopen).

`StreamUrl` — пряме посилання `https://archive.org/download/<item>/<файл>.mp3` (archive.org віддає файл через редирект; для `<audio src>` це працює).
Фронтенд бере `music.audioUrl` і `music.mimeType`, показує `attribution` та посилання `sourceUrl`.

**Що НЕ перевірено (зробіть до релізу):**
1. `dotnet run -- check-music` — з моєї пісочниці archive.org недоступний, тож «живість» кожного посилання я не перевіряв (лише імена файлів зі сторінок Internet Archive та кодування URL).
2. `DurationSeconds` порожній (тривалість не вигадувалась) — фронтенд може взяти її з метаданих аудіо.
3. Категорії `EmotionCategory` — редакторська оцінка за характером твору, **на слух не перевірялась**. Прослухайте добірку.
4. Виконавці Шопена в колекції Musopen на сторінці не вказані — як виконавця вказано композитора.
5. Для продакшену копіюйте файли у власне сховище/CDN (CC0 це дозволяє) і оновіть `StreamUrl`: хостинг archive.org не призначений під комерційне навантаження. Повторний `import` синхронізує оновлені URL.
6. Якщо використовуєте Web Audio API (візуалізація), перевірте CORS-заголовки хоста; для звичайного `<audio>` це не потрібно.

**Політика видачі** (`Music:RequireLicense`, `Music:AllowedHosts` в appsettings): віддаються лише треки з ліцензією та з дозволеного хоста (типово `archive.org` та його піддомени);
у `appsettings.Development.json` список хостів порожній (будь-який), ліцензія все одно обов'язкова.

**Підбір** (`Recommendation/MusicCriteria.cs`): повзунки → ваги категорій; три різні пісні й різні файли. Тривога/смуток ≥ 7 → лише Calm, Comfort, Balance.

## Налаштування підбору
`Recommendation/MoodMappingOptions.cs` → `Default()` (тексти) та `Recommendation/MusicCriteria.cs` (категорії музики) (або секція `MoodMapping` в appsettings): вага кожної з 11 емоцій залежно від повзунків, обмеження («gates»), `ResultCount` (3), `TopK`, `Temperature`, `MaxPerWork`. Це стартові гіпотези — калібруйте за `ReadingSessions.Outcome` (Improved/Unchanged/Worse).
