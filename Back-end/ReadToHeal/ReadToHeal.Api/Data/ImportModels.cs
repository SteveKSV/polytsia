using System.Globalization;
using System.Text.Json.Serialization;
using System.Text.RegularExpressions;
using ReadToHeal.Api.Recommendation;

namespace ReadToHeal.Api.Data;

public sealed class EmotionBlock
{
    [JsonPropertyName("emotion")] public string Emotion { get; set; } = "";
    [JsonPropertyName("confidence")] public double Confidence { get; set; }
    [JsonPropertyName("probabilities")] public Dictionary<string, double> Probabilities { get; set; } = new();
    [JsonPropertyName("model_version")] public string ModelVersion { get; set; } = "";
}

/// <summary>Один рядок analyzed_fragments.jsonl.</summary>
public sealed class AnalyzedFragmentRecord
{
    [JsonPropertyName("work_id")] public string WorkId { get; set; } = "";
    [JsonPropertyName("fragment_index")] public int FragmentIndex { get; set; }
    [JsonPropertyName("author")] public string Author { get; set; } = "";
    [JsonPropertyName("title")] public string Title { get; set; } = "";
    [JsonPropertyName("year")] public string? Year { get; set; }
    [JsonPropertyName("genre")] public string? Genre { get; set; }
    [JsonPropertyName("source_url")] public string SourceUrl { get; set; } = "";
    [JsonPropertyName("words")] public int Words { get; set; }
    [JsonPropertyName("text")] public string Text { get; set; } = "";
    [JsonPropertyName("emotion")] public EmotionBlock Emotion { get; set; } = new();
}

public static class ImportHelpers
{
    private static readonly Regex AltSource =
        new(@"\s*\(альтернативне джерело[^)]*\)", RegexOptions.IgnoreCase | RegexOptions.Compiled);

    /// <summary>Прибирає службову примітку на кшталт «(альтернативне джерело, файли для завантаження)».</summary>
    public static string CleanTitle(string title) => AltSource.Replace(title, "").Trim();

    /// <summary>"1880" → 1880, "unknown"/порожньо → null.</summary>
    public static int? ParseYear(string? y) =>
        int.TryParse(y, NumberStyles.None, CultureInfo.InvariantCulture, out var v) ? v : null;

    /// <summary>"4:01" → 241 секунда.</summary>
    public static int? ParseDuration(string? d)
    {
        var p = d?.Split(':');
        return p is { Length: 2 } && int.TryParse(p[0], out var m) && int.TryParse(p[1], out var s) ? m * 60 + s : null;
    }

    /// <summary>Простий CSV-рядок (у music_dataset.csv лапок немає; лапки також підтримано).</summary>
    public static List<string> SplitCsvLine(string line)
    {
        var res = new List<string>(); var sb = new System.Text.StringBuilder(); bool q = false;
        foreach (var ch in line)
        {
            if (ch == '"') q = !q;
            else if (ch == ',' && !q) { res.Add(sb.ToString()); sb.Clear(); }
            else sb.Append(ch);
        }
        res.Add(sb.ToString());
        return res;
    }
}

public sealed record MusicCsvRow(int ExternalId, string Title, string Artist, MusicCategory Category,
    int? DurationSeconds, string StreamUrl, string? License, string? LicenseUrl, string? Attribution, string? SourceUrl);

/// <summary>
/// Парсер music CSV: Id, Title, Artist, EmotionCategory, StreamUrl (обов'язкові); DurationSeconds, License, LicenseUrl, Attribution, SourceUrl (необов'язкові).
/// Рядок з невідомою категорією, неабсолютним URL чи надто довгими полями відхиляється з поясненням.
/// </summary>
public static class MusicCsv
{
    private static readonly string[] Required = { "Id", "Title", "Artist", "EmotionCategory", "StreamUrl" };

    /// <summary>У вихідному файлі апостроф екрановано SQL-стилем (d''un) — повертаємо звичайний.</summary>
    private static string Fix(string s) => s.Replace("''", "'").Trim();

    public static (List<MusicCsvRow> Rows, List<string> Errors) Parse(IEnumerable<string> lines)
    {
        var rows = new List<MusicCsvRow>(); var errors = new List<string>();
        using var en = lines.GetEnumerator();
        Dictionary<string, int>? h = null;
        while (h is null && en.MoveNext())
        {
            if (string.IsNullOrWhiteSpace(en.Current)) continue;
            h = ImportHelpers.SplitCsvLine(en.Current).Select((n, i) => (Name: n.Trim().TrimStart('\uFEFF'), i))
                .ToDictionary(x => x.Name, x => x.i, StringComparer.OrdinalIgnoreCase);
        }
        if (h is null) throw new FormatException("CSV порожній.");
        foreach (var req in Required)
            if (!h.ContainsKey(req)) throw new FormatException($"У CSV немає обов'язкового стовпця '{req}'.");

        int line = 1;
        var seenIds = new HashSet<int>();
        while (en.MoveNext())
        {
            line++;
            if (string.IsNullOrWhiteSpace(en.Current)) continue;
            var c = ImportHelpers.SplitCsvLine(en.Current);
            string G(string col) => h.TryGetValue(col, out var i) && i < c.Count ? c[i].Trim() : "";

            if (!int.TryParse(G("Id"), out var id)) { errors.Add($"рядок {line}: некоректний Id"); continue; }
            if (!seenIds.Add(id)) { errors.Add($"рядок {line}: повторний Id {id}"); continue; }
            if (!Enum.TryParse<MusicCategory>(G("EmotionCategory"), true, out var cat) || !Enum.IsDefined(cat))
            { errors.Add($"рядок {line} (Id {id}): невідома категорія '{G("EmotionCategory")}' (дозволені: {string.Join(", ", Enum.GetNames<MusicCategory>())})"); continue; }
            var url = G("StreamUrl");
            if (!(url.StartsWith("https://") || url.StartsWith("http://") || url.StartsWith("/")))
            { errors.Add($"рядок {line} (Id {id}): StreamUrl має бути абсолютним"); continue; }
            var title = Fix(G("Title")); var artist = Fix(G("Artist"));
            var license = G("License"); var attr = G("Attribution"); var licUrl = G("LicenseUrl"); var srcUrl = G("SourceUrl");
            if (title.Length == 0 || title.Length > 200 || artist.Length > 200 || url.Length > 1000 || license.Length > 100 || attr.Length > 500 || licUrl.Length > 1000 || srcUrl.Length > 1000)
            { errors.Add($"рядок {line} (Id {id}): порожня або надто довга назва/виконавець/URL/ліцензія/атрибуція"); continue; }

            int? dur = int.TryParse(G("DurationSeconds"), out var d) && d > 0 ? d : null;
            rows.Add(new MusicCsvRow(id, title, artist.Length == 0 ? "Unknown" : artist, cat, dur, url,
                license.Length == 0 ? null : license, licUrl.Length == 0 ? null : licUrl,
                attr.Length == 0 ? null : attr, srcUrl.Length == 0 ? null : srcUrl));
        }
        return (rows, errors);
    }
}
