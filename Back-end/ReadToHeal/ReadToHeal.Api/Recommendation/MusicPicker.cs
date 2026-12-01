namespace ReadToHeal.Api.Recommendation;

public sealed record MusicCandidate(int Id, string Song, string Artist, MusicCategory Category, int? DurationSeconds, string AudioUrl);

/// <summary>
/// До N треків: лише дозволені категорії, випадково з перевагою вищої ваги; різні назви, різні аудіофайли
/// (щоб не пропонувати двічі той самий звук під різними назвами), по змозі різні виконавці та категорії.
/// Якщо нічого дозволеного немає — повертає порожній список (музика необов'язкова).
/// </summary>
public static class MusicPicker
{
    public static IReadOnlyList<MusicCandidate> Pick(IReadOnlyList<MusicCandidate> all, MusicCriteria c, int count,
                                                     Random rng, double temperature = 0.15)
    {
        var pool = all.Where(m => c.Allowed.Contains(m.Category)).ToList();
        var chosen = new List<MusicCandidate>();
        foreach (var relaxArtist in new[] { false, true })
        {
            while (chosen.Count < count)
            {
                var cands = pool.Where(m => chosen.All(ch => ch.Id != m.Id && ch.Song != m.Song && ch.AudioUrl != m.AudioUrl)
                                         && (relaxArtist || chosen.All(ch => ch.Artist != m.Artist))).ToList();
                if (cands.Count == 0) break;
                double Score(MusicCandidate m) => c.Weights[m.Category] - 0.10 * chosen.Count(ch => ch.Category == m.Category);
                var max = cands.Max(Score);
                var w = cands.Select(m => Math.Exp((Score(m) - max) / temperature)).ToList();
                var r = rng.NextDouble() * w.Sum();
                int i = 0;
                for (; i < w.Count - 1; i++) { r -= w[i]; if (r <= 0) break; }
                chosen.Add(cands[i]);
            }
            if (chosen.Count >= count) break;
        }
        return chosen;
    }
}
