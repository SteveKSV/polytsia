namespace ReadToHeal.Api.Recommendation;

public enum MusicCategory { Joy, Comfort, Calm, Balance, Inspiration, Reflection }

/// <summary>Weights — вага кожної категорії для поточного стану; Allowed — категорії, дозволені взагалі.</summary>
public sealed record MusicCriteria(IReadOnlyDictionary<MusicCategory, double> Weights, MusicCategory[] Allowed);

/// <summary>
/// Повзунки → ваги категорій музики. Це гіпотеза для калібрування за ReadingSession.Outcome, а не клінічне правило.
/// Тривога/смуток ≥ 7: дозволені лише Calm, Comfort, Balance (без Joy/Inspiration/Reflection).
/// </summary>
public static class MusicCriteriaMapper
{
    public static MusicCriteria From(MoodState s)
    {
        double a = s.Anxiety / 10.0, sd = s.Sadness / 10.0, f = s.Fatigue / 10.0, e = s.Energy / 10.0;
        var w = new Dictionary<MusicCategory, double>
        {
            [MusicCategory.Calm]        = 0.20 + 0.8 * a + 0.5 * f - 0.3 * e,
            [MusicCategory.Comfort]     = 0.10 + 0.8 * sd + 0.4 * f + 0.3 * a,
            [MusicCategory.Balance]     = 0.20 + 0.5 * a + 0.2 * sd + 0.2 * f,
            [MusicCategory.Reflection]  = 0.10 + 0.3 * sd - 0.6 * a - 0.3 * f,
            [MusicCategory.Joy]         = 0.20 + 0.7 * e - 0.6 * a - 0.5 * sd - 0.3 * f,
            [MusicCategory.Inspiration] = 0.10 + 0.6 * e - 0.4 * a - 0.2 * sd - 0.2 * f,
        };
        bool distressed = Math.Max(s.Anxiety, s.Sadness) >= 7;
        var allowed = distressed
            ? new[] { MusicCategory.Calm, MusicCategory.Comfort, MusicCategory.Balance }
            : Enum.GetValues<MusicCategory>();
        return new MusicCriteria(w, allowed);
    }
}
