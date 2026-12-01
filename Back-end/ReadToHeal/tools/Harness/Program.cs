using System.Text.Json;
using System.Text.RegularExpressions;
using ReadToHeal.Api.Content;
using ReadToHeal.Api.Data;
using ReadToHeal.Api.Recommendation;

int failures = 0;
void Check(bool ok, string what) { Console.WriteLine($"  [{(ok ? "ok" : "FAIL")}] {what}"); if (!ok) failures++; }

var recs = File.ReadLines(args[0]).Where(l => !string.IsNullOrWhiteSpace(l))
    .Select(l => JsonSerializer.Deserialize<AnalyzedFragmentRecord>(l)!).ToList();
Console.WriteLine($"Loaded {recs.Count} fragments, {recs.Select(r => r.WorkId).Distinct().Count()} works");

// ───────── 1. ОЧИЩЕННЯ ─────────
Console.WriteLine("\n== 1. TextCleaner");
var cl = recs.Select(r => TextCleaner.Clean(r.Text, r.Genre)).ToList();
Console.WriteLine($"   маркерів [n] прибрано: {cl.Sum(c => c.MarkersRemoved)}; читабельних: {cl.Count(c => c.Readable)}/{recs.Count}");
Console.WriteLine("   нечитабельні за причиною: " + string.Join(", ", cl.Where(c => !c.Readable).GroupBy(c => c.Reason).Select(g => $"{g.Key}={g.Count()}")));
var art = new Regex(@"\[\d+\]|https?://|©|^\s*_{3,}\s*$", RegexOptions.Multiline);
Check(!cl.Where(c => c.Readable).Any(c => art.IsMatch(c.Text)), "у читабельних немає [n]/URL/роздільників");
Check(cl.Zip(recs).Where(x => x.First.Readable && !TextCleaner.IsVerse(x.Second.Genre))
        .All(x => !char.IsLower(x.First.Text[0]) && ".!?…»\"”)".Contains(x.First.Text[^1])),
      "проза: починається не з малої, закінчується кінцевим знаком");
Check(cl.Zip(recs).Where(x => TextCleaner.IsVerse(x.Second.Genre) && x.First.Readable).All(x => !x.First.Text.Contains("\n\n")),
      "вірші: без порожніх рядків між рядками (звернені в \\n)");
Check(cl.Zip(recs).Where(x => TextCleaner.IsDrama(x.Second.Genre)).All(x => !x.First.Readable), "драми позначені нечитабельними");
var byGenre = cl.Zip(recs).GroupBy(x => x.Second.Genre).Select(g => $"{g.Key}: {g.Count(x => x.First.Readable)}/{g.Count()}");
Console.WriteLine("   читабельні за жанром: " + string.Join("; ", byGenre));
Console.WriteLine($"   слів у читабельних: min {cl.Where(c => c.Readable).Min(c => c.Words)}, медіана {cl.Where(c => c.Readable).Select(c => c.Words).OrderBy(x => x).ElementAt(cl.Count(c => c.Readable) / 2)}");

// ───────── 2. ТЕГИ ─────────
Console.WriteLine("\n== 2. TextTagger");
var tagsRaw = TextTagger.SuggestCorpus(recs.Select(r => r.Text).ToList());
File.WriteAllText("/tmp/cs_tags.json", JsonSerializer.Serialize(tagsRaw.Select(t => t.Select(h => h.Slug).ToList())));
var tags = TextTagger.SuggestCorpus(cl.Select(c => c.Text).ToList());
var readableIdx = Enumerable.Range(0, recs.Count).Where(i => cl[i].Readable).ToList();
Console.WriteLine($"   читабельних із ≥1 тегом: {readableIdx.Count(i => tags[i].Count > 0)}/{readableIdx.Count}");
Console.WriteLine("   головний тег: " + string.Join(", ", readableIdx.Where(i => tags[i].Count > 0).GroupBy(i => tags[i][0].Slug)
    .OrderByDescending(g => g.Count()).Take(10).Select(g => $"{g.Key}={g.Count()}")));
var sensitiveSlugs = TagLexicon.All.Where(d => d.Sensitive).Select(d => d.Slug).ToHashSet();
bool IsSensitive(int i) => tags[i].Any(t => sensitiveSlugs.Contains(t.Slug));
Console.WriteLine($"   читабельних із чутливим тегом: {readableIdx.Count(IsSensitive)}");

// ───────── 3. ПІДБІР ─────────
Console.WriteLine("\n== 3. Ranker / PickMany / Music");
var workIds = recs.Select(r => r.WorkId).Distinct().Select((w, i) => (w, i)).ToDictionary(x => x.w, x => x.i);
var pool = readableIdx.Select(i => new FragmentVector(i + 1, workIds[recs[i].WorkId], recs[i].Genre, cl[i].Words, false, IsSensitive(i), recs[i].Emotion.Probabilities)).ToList();
var byId = readableIdx.ToDictionary(i => i + 1, i => i);
var opt = MoodMappingOptions.Default();
var ranker = new FragmentRanker(opt);
var (mrows, merrs) = MusicCsv.Parse(File.ReadLines(args[1]));
var tracks = mrows.Select(r => new MusicCandidate(r.ExternalId, r.Title, r.Artist, r.Category, r.DurationSeconds, r.StreamUrl)).ToList();
var scenarios = new (string n, MoodState s)[] { ("5/5/5/5", new(5,5,5,5)), ("тривога 9/3/3/4", new(9,3,3,4)), ("смуток 3/9/4/3", new(3,9,4,3)),
    ("втома 3/3/9/1", new(3,3,9,1)), ("бадьорий 1/1/1/9", new(1,1,1,9)), ("найгірше 10/10/10/0", new(10,10,10,0)), ("нулі", new(0,0,0,0)) };
foreach (var (n, s) in scenarios)
{
    bool ok = true; var authors = new Dictionary<string, int>(); int sensitiveShown = 0;
    for (int t = 0; t < 300; t++)
    {
        var rr = new Random(t);
        var many = ranker.PickMany(s, pool, 3, rr);
        if (many.Count != 3 || many.Select(m => m.Fragment.WorkId).Distinct().Count() != 3) ok = false;
        foreach (var m in many) { authors[recs[byId[m.Fragment.Id]].Author] = authors.GetValueOrDefault(recs[byId[m.Fragment.Id]].Author) + 1; if (m.Fragment.Sensitive) sensitiveShown++; }
        var crit = MusicCriteriaMapper.From(s); var mus = MusicPicker.Pick(tracks, crit, 3, rr);
        if (mus.Count != 3 || mus.Select(m => m.Song).Distinct().Count() != 3) ok = false;
    }
    Console.WriteLine($"   {n,-20} authors: {string.Join(", ", authors.OrderByDescending(a => a.Value).Take(3).Select(a => $"{a.Key.Split(' ').Last()} {a.Value * 100 / 900}%"))}; чутливих показано: {sensitiveShown}/900");
    Check(ok, $"{n}: 3 різні твори + 3 різні пісні у 300 запусках");
}
// для важких станів без схвалених: чутливі не показуються
var rngS = new Random(5); bool noSens = true;
for (int t = 0; t < 300; t++) foreach (var m in ranker.PickMany(new(3, 9, 3, 3), pool, 3, rngS)) if (m.Fragment.Sensitive) noSens = false;
Check(noSens, "смуток 9, схвалених немає → жодного чутливого фрагмента");
// схвалені мають пріоритет
var approvedIds = pool.Where(f => f.Id % 11 == 0).Select(f => f.Id).ToHashSet();
var pool2 = pool.Select(f => f with { Approved = approvedIds.Contains(f.Id) }).ToList();
var rngA = new Random(3); bool allAppr = true;
for (int t = 0; t < 300; t++) { var m = ranker.PickMany(new(9, 3, 3, 3), pool2, 3, rngA); if (m.Count != 3 || !m.All(x => approvedIds.Contains(x.Fragment.Id))) allAppr = false; }
Check(allAppr, $"тривога 9 + {approvedIds.Count} схвалених → лише схвалені");

// ───────── 4. ІСТОРІЯ ─────────
Console.WriteLine("\n== 4. SessionMath / ReadingTime / TextFormat");
var pts = new[] {
    new SessionPoint(Guid.NewGuid(), DateTime.UtcNow.AddDays(-27), new(5,4,6,4), new(7,4,6,4), 65, "Тиша перед сном", "A"),
    new SessionPoint(Guid.NewGuid(), DateTime.UtcNow,              new(5,4,6,4), new(5,4,6,4), 5,  "Ранок біля вікна", "B") };
var sum = SessionMath.Summarize(pts);
Check(sum.Total == 2 && sum.Averages["anxiety"] == new Averages(5.0, 6.0) && sum.Averages["sadness"] == new Averages(4.0, 4.0)
      && sum.Averages["fatigue"] == new Averages(6.0, 6.0) && sum.Averages["energy"] == new Averages(4.0, 4.0), "плитки історії: 5.0→6.0 / 4.0→4.0 / 6.0→6.0 / 4.0→4.0 (як на скріншоті)");
Check(SessionMath.OutcomeOf(new(5,5,5,5), new(7,5,5,5)) == Outcome.Worse && SessionMath.OutcomeOf(new(5,5,5,5), new(3,5,5,9)) == Outcome.Improved
      && SessionMath.OutcomeOf(new(5,5,5,5), new(5,5,5,1)) == Outcome.Unchanged, "Outcome: гірше / краще / без змін (енергія не враховується)");
var d = SessionMath.Deltas(new(5,5,5,5), new(7,5,5,5));
Check(d[0] == new Delta("anxiety", 5, 7, 2) && d.Count == 4, "дельти: тривога 5→7 (+2)");
Check(SessionMath.ReadMinutes(5) == 1 && SessionMath.ReadMinutes(60) == 1 && SessionMath.ReadMinutes(61) == 2 && SessionMath.ReadMinutes(0) == 1, "хвилини читання: 5с→1, 61с→2");
Check(ReadingTime.Minutes(720) == 4 && ReadingTime.Minutes(88) == 1 && ReadingTime.Minutes(800) == 5, "час читання: 720 слів→4 хв, 88→1, 800→5");

// ───────── 5. МУЗИКА: каталог CC0 ─────────
Console.WriteLine("\n== 5. Каталог CC0: MusicCsv / MusicPolicy / AudioFormat / MusicPicker / AudioLinkChecker");
var cats = mrows.GroupBy(r => r.Category).ToDictionary(g => g.Key, g => g.Count());
Check(merrs.Count == 0 && mrows.Count == 36, $"каталог: {mrows.Count} рядків, помилок парсера {merrs.Count}");
Check(cats.Count == 6 && cats.Values.All(v => v == 6), "по 6 треків у кожній із 6 категорій");
Check(mrows.All(r => r.License == "CC0 1.0" && r.LicenseUrl == "http://creativecommons.org/publicdomain/zero/1.0/"), "усі треки: CC0 1.0 + посилання на ліцензію");
Check(mrows.All(r => r.StreamUrl.StartsWith("https://archive.org/download/") && r.StreamUrl.EndsWith(".mp3") && !r.StreamUrl.Contains(' ')), "StreamUrl: https://archive.org/download/…mp3, пробіли закодовано");
Check(mrows.Select(r => r.StreamUrl).Distinct().Count() == 36, "36 різних аудіофайлів (жоден файл не повторюється під іншою назвою)");
Check(mrows.All(r => !string.IsNullOrWhiteSpace(r.SourceUrl) && !string.IsNullOrWhiteSpace(r.Attribution) && r.DurationSeconds is null), "SourceUrl та Attribution є; тривалість НЕ вигадана (порожня)");
Check(mrows.Single(r => r.Title == "Goldberg Variations — Aria").StreamUrl.EndsWith("%2C%20BWV%20988%20%28Piano%29%20-%2001%20Aria.mp3"), "URL з комами й дужками закодовано (%2C, %28, %29)");

var hosts = MusicPolicy.ParseHosts("archive.org");
Check(mrows.All(r => MusicPolicy.IsServable(r.License, r.StreamUrl, true, hosts)), "каталог проходить політику (ліцензія є, хост archive.org дозволений)");
Check(!MusicPolicy.IsServable(null, "https://archive.org/x.mp3", true, hosts) && MusicPolicy.IsServable(null, "https://archive.org/x.mp3", false, hosts), "без ліцензії: блок лише при RequireLicense=true");
Check(!MusicPolicy.IsServable("CC0 1.0", "https://www.soundhelix.com/a.mp3", true, hosts)
      && MusicPolicy.IsServable("CC0 1.0", "https://ia800000.us.archive.org/a.mp3", true, hosts)
      && MusicPolicy.IsServable("CC0 1.0", "https://www.soundhelix.com/a.mp3", true, MusicPolicy.ParseHosts("")), "хости: archive.org і піддомени так; soundhelix ні; порожній список = будь-який");
Check(!MusicPolicy.IsServable("x", "https://evilarchive.org/a.mp3", true, hosts) && !MusicPolicy.IsServable("x", "не-url", true, hosts), "evilarchive.org та сміття не проходять");
Check(AudioFormat.MimeOf(mrows[0].StreamUrl) == "audio/mpeg" && AudioFormat.MimeOf("https://x/a.OGG") == "audio/ogg" && AudioFormat.MimeOf("https://x/a.m4a") == "audio/mp4", "MIME за розширенням: mp3/ogg/m4a");

var bad = MusicCsv.Parse(new[] { "Id,Title,Artist,EmotionCategory,StreamUrl", "1,A,B,Joy,https://a/b.mp3", "1,A,B,Joy,https://a/c.mp3", "2,A,B,Happy,https://a/b.mp3",
    "3,A,B,Joy,rel/path.mp3", "4,A,B,calm,https://a/b.mp3,extra" });
Check(bad.Rows.Count == 2 && bad.Errors.Count == 3, "парсер відхиляє: повторний Id / невідома категорія / відносний URL");
bool threw = false; try { MusicCsv.Parse(new[] { "Id,Title" }); } catch (FormatException) { threw = true; }
Check(threw, "парсер відхиляє CSV без обов'язкових стовпців");
Check(MusicCsv.Parse(new[] { "Id,Title,Artist,EmotionCategory,StreamUrl", "1,\"d''un\",B,Calm,https://a/b.mp3" }).Rows.Single().Title == "d'un", "SQL-екранований апостроф d''un → d'un");

var cA = MusicCriteriaMapper.From(new(9, 3, 3, 4)); var cE = MusicCriteriaMapper.From(new(1, 1, 1, 9)); var cS = MusicCriteriaMapper.From(new(3, 9, 4, 3));
Check(cA.Allowed.Length == 3 && !cA.Allowed.Contains(MusicCategory.Joy) && cS.Allowed.Length == 3 && cE.Allowed.Length == 6, "тривога/смуток ≥ 7 → лише Calm/Comfort/Balance");
foreach (var (n, s) in scenarios)
{
    var crit = MusicCriteriaMapper.From(s); bool ok = true; int sameAudio = 0;
    for (int t = 0; t < 400; t++)
    {
        var mus = MusicPicker.Pick(tracks, crit, 3, new Random(t));
        if (mus.Count != 3 || mus.Select(m => m.Song).Distinct().Count() != 3) ok = false;
        if (mus.Select(m => m.AudioUrl).Distinct().Count() != 3) sameAudio++;
        if (mus.Any(m => !crit.Allowed.Contains(m.Category))) ok = false;
    }
    Check(ok && sameAudio == 0, $"{n,-20}: 3 різні пісні й різні файли, лише дозволені категорії");
}
double Share(Dictionary<MusicCategory, int> d, params MusicCategory[] c) => (double)c.Sum(x => d.GetValueOrDefault(x)) / Math.Max(1, d.Values.Sum());
Dictionary<MusicCategory, int> Dist(MoodState st) { var d = new Dictionary<MusicCategory, int>(); var cr = MusicCriteriaMapper.From(st);
    for (int t = 0; t < 400; t++) foreach (var m in MusicPicker.Pick(tracks, cr, 3, new Random(t))) d[m.Category] = d.GetValueOrDefault(m.Category) + 1; return d; }
var dA = Dist(new(9, 3, 3, 4)); var dS = Dist(new(3, 9, 4, 3)); var dE = Dist(new(1, 1, 1, 9));
Console.WriteLine($"   тривога 9: {string.Join(", ", dA.OrderByDescending(x => x.Value).Select(x => $"{x.Key} {x.Value * 100 / dA.Values.Sum()}%"))}");
Console.WriteLine($"   смуток 9: {string.Join(", ", dS.OrderByDescending(x => x.Value).Select(x => $"{x.Key} {x.Value * 100 / dS.Values.Sum()}%"))}");
Console.WriteLine($"   бадьорий: {string.Join(", ", dE.OrderByDescending(x => x.Value).Select(x => $"{x.Key} {x.Value * 100 / dE.Values.Sum()}%"))}");
Check(Share(dA, MusicCategory.Calm, MusicCategory.Balance) >= 0.6 && Share(dS, MusicCategory.Comfort, MusicCategory.Calm) >= 0.6 && Share(dE, MusicCategory.Joy, MusicCategory.Inspiration) >= 0.6,
      "тривога → Calm/Balance, смуток → Comfort/Calm, бадьорий → Joy/Inspiration (≥ 60%)");
Check(MusicPicker.Pick(tracks.Where(t => t.Category == MusicCategory.Joy).ToList(), MusicCriteriaMapper.From(new(9, 9, 3, 3)), 3, new Random(1)).Count == 0, "лише Joy-треки + висока тривога → музика не пропонується");

// Перевірка посилань на локальному тестовому сервері (archive.org з пісочниці недоступний)
using var listener = new System.Net.HttpListener();
const string prefix = "http://127.0.0.1:18765/";
listener.Prefixes.Add(prefix); listener.Start();
var server = Task.Run(async () =>
{
    while (listener.IsListening)
    {
        System.Net.HttpListenerContext ctx;
        try { ctx = await listener.GetContextAsync(); } catch { break; }
        var res = ctx.Response; var head = ctx.Request.HttpMethod == "HEAD";
        switch (ctx.Request.Url!.AbsolutePath)
        {
            case "/ok.mp3": res.ContentType = "audio/mpeg"; if (!head) res.OutputStream.WriteByte(0); break;
            case "/redir": res.StatusCode = 302; res.RedirectLocation = prefix + "ok.mp3"; break;
            case "/page.html": res.ContentType = "text/html"; if (!head) res.OutputStream.WriteByte(32); break;
            case "/nohead.mp3":
                if (head) res.StatusCode = 405;
                else { res.StatusCode = 206; res.ContentType = "audio/mpeg"; res.AddHeader("Content-Range", "bytes 0-0/9999"); res.OutputStream.WriteByte(0); }
                break;
            default: res.StatusCode = 404; break;
        }
        res.Close();
    }
});
using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(10) };
var lc = new[] { "ok.mp3", "redir", "page.html", "nohead.mp3", "missing.mp3" };
var lr = new List<LinkCheck>(); foreach (var u in lc) lr.Add(await AudioLinkChecker.CheckAsync(http, prefix + u));
Check(lr[0].Verdict == "OK", "посилання на mp3 → OK");
Check(lr[1].Verdict == "OK", "редирект 302 → mp3 → OK (archive.org віддає файли через редирект)");
Check(lr[2].Verdict.StartsWith("BAD_CONTENT_TYPE"), "HTML замість аудіо → BAD_CONTENT_TYPE");
Check(lr[3].Verdict == "OK" && lr[3].Length == 9999, "сервер без HEAD (405) → запасний GET Range → OK, довжина 9999");
Check(lr[4].Verdict == "HTTP_404", "404 → HTTP_404");
Check((await AudioLinkChecker.CheckAsync(http, "http://127.0.0.1:1/x.mp3")).Verdict.StartsWith("ERROR"), "недоступний хост → ERROR");
listener.Stop();

Console.WriteLine("\n== ЗРАЗКИ");
int iv = readableIdx.First(i => TextCleaner.IsVerse(recs[i].Genre));
var (fmt, blocks) = TextFormat.Blocks(cl[iv].Text, recs[iv].Genre);
Console.WriteLine($"[{fmt}] {recs[iv].Title[..Math.Min(30, recs[iv].Title.Length)]}: блоків={blocks.Length}, перші рядки: {blocks[0].Split('\n').Take(3).Aggregate((a, b) => a + " / " + b)}");
int ip = readableIdx.First(i => !TextCleaner.IsVerse(recs[i].Genre));
(fmt, blocks) = TextFormat.Blocks(cl[ip].Text, recs[ip].Genre);
Console.WriteLine($"[{fmt}] {recs[ip].Title[..Math.Min(30, recs[ip].Title.Length)]}: абзаців={blocks.Length}");
Console.WriteLine("Хвіст «Каменярі» до: " + recs.First(r => r.Title == "Каменярі").Text[^40..].Replace("\n", "⏎") + "\n            після: " + cl[recs.FindIndex(r => r.Title == "Каменярі")].Text[^40..].Replace("\n", "⏎"));
foreach (var (n, s) in new[] { scenarios[1], scenarios[2] })
{
    var rr = new Random(2); var many = ranker.PickMany(s, pool, 3, rr); var mus = MusicPicker.Pick(tracks, MusicCriteriaMapper.From(s), 3, rr);
    Console.WriteLine($"\n[{n}]");
    for (int i = 0; i < many.Count; i++)
    {
        int k = byId[many[i].Fragment.Id];
        var tg = string.Join("/", tags[k].Select(t => TagLexicon.All.First(x => x.Slug == t.Slug).Name));
        Console.WriteLine($"  {i + 1}. «{recs[k].Title[..Math.Min(28, recs[k].Title.Length)]}» {recs[k].Author.Split(' ').Last()} · {tg} · {ReadingTime.Minutes(cl[k].Words)} хв  ♪ {mus[i].Song} [{mus[i].Category}]\n      {cl[k].Text[..Math.Min(80, cl[k].Text.Length)].Replace("\n", " ")}…");
    }
}
Console.WriteLine(failures == 0 ? "\nALL CHECKS PASSED" : $"\nFAILURES: {failures}");
