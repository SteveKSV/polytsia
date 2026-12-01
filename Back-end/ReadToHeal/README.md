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
# якщо вже є стара папка Migrations (стара схема музики/MoodCheckIns) — видаліть її, а БД перестворіть: dotnet ef database drop
dotnet ef migrations add InitialCreate
dotnet ef database update
mkdir ../data    # покладіть сюди analyzed_fragments.jsonl та CSV з музикою (див. розділ «Музика»)
dotnet run -- import --fragments ../data/analyzed_fragments.jsonl --music ../data/music_cc0_catalog.csv
dotnet run -- check-music     # HEAD/GET-перевірка кожного посилання на аудіо (запускайте у себе, з інтернетом)
dotnet run
# якщо змінили лексикон тегів:  dotnet run -- retag

# тест логіки на ваших даних (без БД): очищення, теги, підбір, історія
dotnet run --project ../tools/Harness -- ../data/analyzed_fragments.jsonl ../tools/Harness/fixtures/music_cc0_catalog.csv
```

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