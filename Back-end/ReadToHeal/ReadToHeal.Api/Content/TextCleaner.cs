using System.Text.RegularExpressions;

namespace ReadToHeal.Api.Content;

public sealed record CleanResult(string Text, int Words, bool Readable, string? Reason, int MarkersRemoved);

/// <summary>
/// Готує текст для читалки: прибирає [1]/[1878], роздільники, дату/місце та заголовки в кінці;
/// для прози відрізає обірвані (з малої літери / без кінцевого знака) абзаци на краях.
/// Вірші зводить до рядків через \n (у джерелі кожен рядок був окремим «абзацом»).
/// Драми позначає як нечитабельні: репліки, обірвані посеред діалогу, не годяться для читання «на 3 хвилини».
/// </summary>
public static class TextCleaner
{
    private static readonly Regex NumMarker = new(@"\[\d+\]", RegexOptions.Compiled);
    private static readonly Regex BlankSplit = new(@"\n\s*\n", RegexOptions.Compiled);
    private static readonly Regex Separator = new(@"^\s*(?:[_*=~]+|-{3,})\s*$", RegexOptions.Compiled);
    private static readonly Regex DateLine = new(
        @"^\s*(?:\p{L}+(?:\s\p{L}+)?,\s*)?(?:д\[ня\]\s*)?\d{1,2}\s+\p{L}+\s+\d{4}(?:\s+\p{L}.*)?\s*$", RegexOptions.Compiled);
    private static readonly Regex YearOnly = new(@"^\s*\d{4}\s*$", RegexOptions.Compiled);
    private static readonly Regex Roman = new(@"^\s*[IVXLC]+\.?\s*$", RegexOptions.Compiled);
    private static readonly Regex Spaces = new(@"[ \t\u00A0]+", RegexOptions.Compiled);

    public static bool IsVerse(string? genre) => string.Equals(genre, "поезія", StringComparison.OrdinalIgnoreCase);
    public static bool IsDrama(string? genre) => genre != null && genre.StartsWith("драма", StringComparison.OrdinalIgnoreCase);

    public static CleanResult Clean(string raw, string? genre)
    {
        var markers = NumMarker.Matches(raw).Count;
        var text = NumMarker.Replace(raw.Replace("\r\n", "\n"), "");
        var paras = BlankSplit.Split(text)
            .Select(p => string.Join("\n", p.Split('\n').Select(l => Spaces.Replace(l, " ").Trim())).Trim())
            .Where(p => p.Length > 0 && !Separator.IsMatch(p)).ToList();

        bool verse = IsVerse(genre);

        for (int g = 0; g < 4 && paras.Count > 0 && IsTrailer(paras[^1]); g++) paras.RemoveAt(paras.Count - 1);
        if (!verse)
        {
            for (int g = 0; g < 3 && paras.Count > 0 && char.IsLower(paras[0][0]); g++) paras.RemoveAt(0);
            for (int g = 0; g < 3 && paras.Count > 0 && !EndsComplete(paras[^1]); g++) paras.RemoveAt(paras.Count - 1);
        }

        var result = verse
            ? string.Join("\n", paras.SelectMany(p => p.Split('\n')).Where(l => l.Length > 0))
            : string.Join("\n\n", paras);
        int words = result.Split((char[]?)null, StringSplitOptions.RemoveEmptyEntries).Length;

        if (IsDrama(genre)) return new(result, words, false, "drama", markers);
        if (words < (verse ? 40 : 150)) return new(result, words, false, "too-short", markers);
        if (!verse && !(result.Length > 0 && !char.IsLower(result[0]) && EndsComplete(result))) return new(result, words, false, "bad-edges", markers);
        return new(result, words, true, null, markers);
    }

    private static bool EndsComplete(string p) => p.Length > 0 && ".!?…»\"”)".IndexOf(p[^1]) >= 0;

    private static bool IsTrailer(string p)
    {
        if (p.Contains('\n')) return false;
        if (DateLine.IsMatch(p) || YearOnly.IsMatch(p) || Roman.IsMatch(p) || p.EndsWith("*")) return true;
        var letters = p.Where(char.IsLetter).ToList();
        return letters.Count >= 8 && !letters.Any(char.IsLower) && p.Split(' ').Length <= 12;   // ЗАГОЛОВОК КАПСОМ
    }
}
