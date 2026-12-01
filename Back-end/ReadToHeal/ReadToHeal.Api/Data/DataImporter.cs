using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using ReadToHeal.Api.Content;
using ReadToHeal.Api.Domain;

namespace ReadToHeal.Api.Data;

public static class DataImporter
{
    /// <summary>Каталог тегів синхронізується з лексиконом (назви, іконки, чутливість).</summary>
    public static async Task<Dictionary<string, Tag>> EnsureTagsAsync(AppDbContext db, CancellationToken ct = default)
    {
        var tags = await db.Tags.ToDictionaryAsync(t => t.Slug, ct);
        foreach (var d in TagLexicon.All)
        {
            if (tags.TryGetValue(d.Slug, out var t)) { t.Name = d.Name; t.IconKey = d.Icon; t.IsSensitive = d.Sensitive; }
            else { var nt = new Tag { Slug = d.Slug, Name = d.Name, IconKey = d.Icon, IsSensitive = d.Sensitive }; db.Tags.Add(nt); tags[d.Slug] = nt; }
        }
        await db.SaveChangesAsync(ct);
        return tags;
    }

    public static async Task<(int works, int fragments)> ImportFragmentsAsync(AppDbContext db, string path, CancellationToken ct = default)
    {
        var records = File.ReadLines(path).Where(l => !string.IsNullOrWhiteSpace(l))
            .Select(l => JsonSerializer.Deserialize<AnalyzedFragmentRecord>(l)!).ToList();

        var tagBySlug = await EnsureTagsAsync(db, ct);
        var cleaned = records.Select(rec => TextCleaner.Clean(rec.Text, rec.Genre)).ToList();
        var suggestions = TextTagger.SuggestCorpus(cleaned.Select(c => c.Text).ToList());
        var existing = (await db.Works.Select(w => w.ExternalId).ToListAsync(ct)).ToHashSet();
        int works = 0, fragments = 0;

        foreach (var g in records.Select((rec, i) => (rec, i)).GroupBy(x => x.rec.WorkId))
        {
            if (existing.Contains(g.Key)) continue;
            var first = g.First().rec;
            var work = new Work
            {
                ExternalId = g.Key,
                Author = first.Author,
                Title = ImportHelpers.CleanTitle(first.Title),
                Year = ImportHelpers.ParseYear(first.Year),
                Genre = string.IsNullOrWhiteSpace(first.Genre) ? "unknown" : first.Genre!,
                SourceUrl = first.SourceUrl
            };
            foreach (var (rec, i) in g.OrderBy(x => x.rec.FragmentIndex))
            {
                var c = cleaned[i];
                var f = new Fragment
                {
                    FragmentIndex = rec.FragmentIndex,
                    Text = c.Text, WordCount = c.Words, IsReadable = c.Readable,
                    DominantEmotion = rec.Emotion.Emotion, DominantConfidence = rec.Emotion.Confidence
                };
                foreach (var (label, p) in rec.Emotion.Probabilities)
                    f.Emotions.Add(new FragmentEmotion { Label = label, Probability = p, ModelVersion = rec.Emotion.ModelVersion });
                foreach (var h in suggestions[i])
                    f.Tags.Add(new FragmentTag { Tag = tagBySlug[h.Slug], Source = TagSource.Auto, Hits = h.Hits });
                work.Fragments.Add(f);
                fragments++;
            }
            db.Works.Add(work);
            works++;
        }
        await db.SaveChangesAsync(ct);
        return (works, fragments);
    }

    /// <summary>Перерахувати автотеги (після зміни лексикону). Ручні теги (Manual) не чіпаємо.</summary>
    public static async Task<int> RetagAsync(AppDbContext db, CancellationToken ct = default)
    {
        var tagBySlug = await EnsureTagsAsync(db, ct);
        var frags = await db.Fragments.AsNoTracking().Select(f => new { f.Id, f.Text }).ToListAsync(ct);
        var suggestions = TextTagger.SuggestCorpus(frags.Select(f => f.Text).ToList());
        var manual = (await db.FragmentTags.Where(t => t.Source == TagSource.Manual)
            .Select(t => new { t.FragmentId, t.TagId }).ToListAsync(ct)).Select(x => (x.FragmentId, x.TagId)).ToHashSet();

        await db.FragmentTags.Where(t => t.Source == TagSource.Auto).ExecuteDeleteAsync(ct);
        for (int i = 0; i < frags.Count; i++)
            foreach (var h in suggestions[i])
            {
                var tagId = tagBySlug[h.Slug].Id;
                if (manual.Contains((frags[i].Id, tagId))) continue;
                db.FragmentTags.Add(new FragmentTag { FragmentId = frags[i].Id, TagId = tagId, Source = TagSource.Auto, Hits = h.Hits });
            }
        await db.SaveChangesAsync(ct);
        return frags.Count;
    }

    /// <summary>
    /// Імпорт каталогу музики (див. music_cc0_catalog.csv). Upsert за Id з CSV: нові додаються, наявні синхронізуються
    /// (виправлені URL/ліцензія потрапляють у БД повторним запуском). Некоректні рядки повертаються з поясненням.
    /// </summary>
    public static async Task<(int added, int updated, int unlicensed, List<string> errors)> ImportMusicAsync(AppDbContext db, string path, CancellationToken ct = default)
    {
        var (rows, errors) = MusicCsv.Parse(File.ReadLines(path));
        var existing = await db.MusicTracks.ToDictionaryAsync(t => t.ExternalId, ct);
        int added = 0, updated = 0;
        foreach (var r in rows)
        {
            if (!existing.TryGetValue(r.ExternalId, out var t))
            {
                t = new MusicTrack { ExternalId = r.ExternalId };
                db.MusicTracks.Add(t);
                added++;
            }
            else updated++;
            t.SongName = r.Title; t.Artist = r.Artist; t.Category = r.Category; t.DurationSeconds = r.DurationSeconds;
            t.AudioUrl = r.StreamUrl; t.License = r.License; t.LicenseUrl = r.LicenseUrl;
            t.Attribution = r.Attribution; t.SourceUrl = r.SourceUrl;
        }
        await db.SaveChangesAsync(ct);
        return (added, updated, rows.Count(r => r.License is null), errors);
    }
}
