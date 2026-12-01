namespace ReadToHeal.Api.Recommendation;

public enum Outcome { Improved, Unchanged, Worse }

public sealed record Delta(string Key, int Before, int After, int Change);
public sealed record SessionPoint(Guid Id, DateTime AtUtc, MoodState Before, MoodState After, int ReadSeconds, string Title, string Author);
public sealed record Averages(double Before, double After);
public sealed record HistorySummary(int Total, IReadOnlyDictionary<string, Averages> Averages);

public static class SessionMath
{
    public static readonly string[] Keys = { "anxiety", "sadness", "fatigue", "energy" };

    /// <summary>Тривога + смуток + втома: менше = краще. Енергію в «поліпшення» не включаємо — її зростання не завжди добре.</summary>
    public static Outcome OutcomeOf(MoodState before, MoodState after)
    {
        int d = (after.Anxiety + after.Sadness + after.Fatigue) - (before.Anxiety + before.Sadness + before.Fatigue);
        return d < 0 ? Outcome.Improved : d > 0 ? Outcome.Worse : Outcome.Unchanged;
    }

    public static IReadOnlyList<Delta> Deltas(MoodState b, MoodState a) => Keys
        .Select(k => new Delta(k, b.Get(k), a.Get(k), a.Get(k) - b.Get(k))).ToList();

    /// <summary>Хвилини для «Ти читав(ла) … 1 хв»: округлення вгору, мінімум 1.</summary>
    public static int ReadMinutes(int seconds) => Math.Max(1, (int)Math.Ceiling(seconds / 60.0));

    /// <summary>Плитки історії: середнє «до» → середнє «після» за всі сесії (5.0 → 6.0).</summary>
    public static HistorySummary Summarize(IReadOnlyList<SessionPoint> sessions)
    {
        double R(double x) => Math.Round(x, 1, MidpointRounding.AwayFromZero);
        var avg = Keys.ToDictionary(k => k, k => sessions.Count == 0
            ? new Averages(0, 0)
            : new Averages(R(sessions.Average(s => (double)s.Before.Get(k))), R(sessions.Average(s => (double)s.After.Get(k)))));
        return new HistorySummary(sessions.Count, avg);
    }
}
