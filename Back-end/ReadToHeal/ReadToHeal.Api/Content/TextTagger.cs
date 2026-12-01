using System.Text.RegularExpressions;

namespace ReadToHeal.Api.Content;

public sealed record TagHit(string Slug, int Hits);

/// <summary>
/// Автотеги за лексиконом. Головний тег обирається НЕ за абсолютною кількістю влучань,
/// а відносно середнього по корпусу (hits / (mean+1)) — інакше «дім» перемагав би скрізь.
/// </summary>
public static class TextTagger
{
    private static readonly Regex Token = new(@"\p{L}+(?:['’ʼ-]\p{L}+)*", RegexOptions.Compiled);
    private static readonly (TagDef Def, HashSet<string> Exact)[] Index =
        TagLexicon.All.Select(d => (d, new HashSet<string>(d.Exact))).ToArray();

    public static Dictionary<string, int> Count(string text)
    {
        var res = new Dictionary<string, int>();
        foreach (Match m in Token.Matches(text.ToLowerInvariant()))
        {
            var w = m.Value.Replace('’', '\'').Replace('ʼ', '\'');
            foreach (var (def, exact) in Index)
            {
                if (exact.Contains(w) || def.Prefixes.Any(p => w.StartsWith(p, StringComparison.Ordinal)))
                    res[def.Slug] = res.GetValueOrDefault(def.Slug) + 1;
            }
        }
        return res;
    }

    public static IReadOnlyList<IReadOnlyList<TagHit>> SuggestCorpus(IReadOnlyList<string> texts, int maxTags = 3, int minHits = 3)
    {
        var counts = texts.Select(Count).ToList();
        var mean = TagLexicon.All.ToDictionary(d => d.Slug,
            d => counts.Count == 0 ? 0.0 : counts.Average(c => (double)c.GetValueOrDefault(d.Slug)));
        return counts.Select(c => (IReadOnlyList<TagHit>)c
                .Where(kv => kv.Value >= minHits)
                .OrderByDescending(kv => kv.Value / (mean[kv.Key] + 1.0))
                .ThenBy(kv => kv.Key, StringComparer.Ordinal)
                .Take(maxTags).Select(kv => new TagHit(kv.Key, kv.Value)).ToList()).ToList();
    }
}
