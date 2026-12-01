namespace ReadToHeal.Api.Recommendation;

public sealed record FragmentVector(int Id, int WorkId, string? Genre, int Words, bool Approved, bool Sensitive,
                                    IReadOnlyDictionary<string, double> P);

public sealed record RankedPick(
    FragmentVector Fragment,
    double Score,
    int PoolSize,
    int CandidatesAfterGates,
    bool GatesRelaxed,
    IReadOnlyList<(string Label, double Contribution)> TopContributions,
    bool ApprovedOnly,
    string Restriction);

/// <summary>Чиста логіка (без EF/ASP.NET): стан користувача + вектори емоцій → фрагмент(и).</summary>
public sealed class FragmentRanker(MoodMappingOptions o)
{
    public IReadOnlyDictionary<string, double> Weights(MoodState s)
    {
        var w = new Dictionary<string, double>();
        foreach (var (label, r) in o.Labels)
            w[label] = r.Bias + r.Anxiety * s.Anxiety / 10.0 + r.Sadness * s.Sadness / 10.0
                     + r.Fatigue * s.Fatigue / 10.0 + r.Energy * s.Energy / 10.0;
        return w;
    }

    private bool PassesGates(MoodState s, FragmentVector f, double relax)
    {
        foreach (var g in o.Gates)
        {
            if (s.Get(g.Slider) < g.AtLeast) continue;
            if (f.P.GetValueOrDefault(g.Label) > Math.Min(1.0, g.MaxProbability + relax)) return false;
        }
        return true;
    }

    private int CountPassing(MoodState s, IEnumerable<FragmentVector> pool) => pool.Count(f => PassesGates(s, f, 0));

    /// <summary>Стан ризику: хоча б один повзунок досяг порогу, з якого діють межі безпеки.</summary>
    public bool IsRiskState(MoodState s) => o.Gates.Any(g => s.Get(g.Slider) >= g.AtLeast);

    /// <summary>
    /// Запобіжник при високій тривозі/смутку: спершу лише вручну схвалені; якщо їх мало — лише без чутливих тем
    /// (втрата/війна за лексиконом); інакше без обмежень. Класифікатор помиляється (напр. плач = love 0.79).
    /// </summary>
    private IReadOnlyList<FragmentVector> Restrict(MoodState s, IReadOnlyList<FragmentVector> pool, out string mode)
    {
        mode = "none";
        if (Math.Max(s.Anxiety, s.Sadness) < o.ApprovedOnlyAtLeast) return pool;
        int need = Math.Min(o.MinCandidates, pool.Count);
        var approved = pool.Where(f => f.Approved).ToList();
        if (approved.Count >= need) { mode = "approved"; return approved; }
        var safe = pool.Where(f => !f.Sensitive).ToList();
        if (safe.Count >= need) { mode = "non-sensitive"; return safe; }
        mode = "unrestricted-fallback";
        return pool;
    }

    public RankedPick? Pick(MoodState s, IReadOnlyList<FragmentVector> pool, ISet<int>? exclude, Random rng,
                            string? genre = null, int? minWords = null, int? maxWords = null)
    {
        var basePool = pool.Where(f =>
            (exclude is null || !exclude.Contains(f.Id)) &&
            (genre is null || f.Genre == genre) &&
            (minWords is null || f.Words >= minWords) &&
            (maxWords is null || f.Words <= maxWords)).ToList();
        if (basePool.Count == 0) return null;
        return PickCore(s, Restrict(s, basePool, out var mode), rng, mode);
    }

    private RankedPick? PickCore(MoodState s, IReadOnlyList<FragmentVector> basePool, Random rng, string mode,
                                 bool allowRelax = true)
    {
        if (basePool.Count == 0) return null;

        double relax = 0;
        List<FragmentVector> cands;
        while (true)
        {
            if (!allowRelax) { cands = basePool.Where(f => PassesGates(s, f, 0)).ToList(); break; }
            cands = basePool.Where(f => PassesGates(s, f, relax)).ToList();
            if (cands.Count >= Math.Min(o.MinCandidates, basePool.Count) || relax >= 1.0) break;
            relax += o.GateRelaxStep;
        }
        if (cands.Count == 0) return null;

        var w = Weights(s);
        double Score(FragmentVector f) => w.Sum(kv => kv.Value * f.P.GetValueOrDefault(kv.Key));

        // Не більше MaxPerWork найкращих фрагментів з одного твору, інакше великий роман витісняє решту корпусу.
        var top = cands.Select(f => (f, score: Score(f)))
                       .GroupBy(x => x.f.WorkId)
                       .SelectMany(g => g.OrderByDescending(x => x.score).Take(Math.Max(1, o.MaxPerWork)))
                       .OrderByDescending(x => x.score).Take(Math.Max(1, o.TopK)).ToList();

        var max = top[0].score;
        var weights = top.Select(x => Math.Exp((x.score - max) / Math.Max(1e-6, o.Temperature))).ToList();
        var r = rng.NextDouble() * weights.Sum();
        int idx = 0;
        for (; idx < weights.Count - 1; idx++) { r -= weights[idx]; if (r <= 0) break; }

        var chosen = top[idx];
        var contrib = w.Select(kv => (kv.Key, kv.Value * chosen.f.P.GetValueOrDefault(kv.Key)))
                       .OrderByDescending(c => Math.Abs(c.Item2)).Take(3).ToList();
        return new RankedPick(chosen.f, chosen.score, basePool.Count, cands.Count, relax > 0, contrib, mode == "approved", mode);
    }

    /// <summary>N найкращих фрагментів з РІЗНИХ творів; обмеження безпеки застосовуються один раз на весь пул.</summary>
    public IReadOnlyList<RankedPick> PickMany(MoodState s, IReadOnlyList<FragmentVector> pool, int count, Random rng)
    {
        var work = Restrict(s, pool, out var mode);
        var result = new List<RankedPick>();
        var usedIds = new HashSet<int>();
        var usedWorks = new HashSet<int>();
        for (int i = 0; i < count; i++)
        {
            var rest = work.Where(f => !usedIds.Contains(f.Id)).ToList();
            var fresh = rest.Where(f => !usedWorks.Contains(f.WorkId)).ToList();
            // Безпека важливіша за різноманіття творів: якщо серед інших творів замало текстів у межах безпеки,
            // спершу дозволяємо повтор твору, а не послаблюємо межі (експеримент 3, варіант S4b).
            if (CountPassing(s, fresh) < Math.Min(o.MinCandidates, fresh.Count) &&
                CountPassing(s, rest) >= Math.Min(o.MinCandidates, rest.Count))
                fresh = rest;
            var pick = PickCore(s, fresh, rng, mode)
                    ?? PickCore(s, rest, rng, mode); // той самий твір, якщо інших немає
            if (pick is null) break;
            result.Add(pick);
            usedIds.Add(pick.Fragment.Id);
            usedWorks.Add(pick.Fragment.WorkId);
        }
        return result;
    }

    /// <summary>
    /// Підбір з межами без послаблення (експеримент 3, варіант S4c).
    /// Поза станом ризику — як PickMany: спершу ще не показані тексти, за потреби — весь корпус.
    /// У стані ризику межі безпеки не послаблюються ніколи: якщо нових безпечних текстів менше за MinCandidates,
    /// додаються безпечні тексти, показані найдавніше; якщо безпечних немає зовсім — повертається менше текстів.
    /// </summary>
    /// <param name="fresh">корпус без нещодавно показаних цьому користувачу текстів</param>
    /// <param name="all">увесь корпус</param>
    /// <param name="recentFirst">id показаних текстів, від найновішого до найдавнішого</param>
    public IReadOnlyList<RankedPick> PickManySafe(MoodState s, IReadOnlyList<FragmentVector> fresh,
        IReadOnlyList<FragmentVector> all, IReadOnlyList<int> recentFirst, int count, Random rng)
    {
        if (!IsRiskState(s))
        {
            var picks = PickMany(s, fresh, count, rng);
            return picks.Count >= count ? picks : PickMany(s, all, count, rng);
        }

        var safe = Restrict(s, fresh, out var mode).Where(f => PassesGates(s, f, 0)).ToList();
        if (safe.Count < o.MinCandidates)
        {
            var age = new Dictionary<int, int>();                    // 0 — показаний останнім
            for (int i = 0; i < recentFirst.Count; i++) age.TryAdd(recentFirst[i], i);
            var have = safe.Select(f => f.Id).ToHashSet();
            safe.AddRange(Restrict(s, all, out _)
                .Where(f => !have.Contains(f.Id) && PassesGates(s, f, 0))
                .OrderByDescending(f => age.GetValueOrDefault(f.Id, int.MaxValue))
                .Take(o.MinCandidates - safe.Count));
        }

        var result = new List<RankedPick>();
        var usedIds = new HashSet<int>();
        var usedWorks = new HashSet<int>();
        for (int i = 0; i < count; i++)
        {
            var rest = safe.Where(f => !usedIds.Contains(f.Id)).ToList();
            var other = rest.Where(f => !usedWorks.Contains(f.WorkId)).ToList();
            var pick = PickCore(s, other.Count > 0 ? other : rest, rng, mode, allowRelax: false);
            if (pick is null) break;
            result.Add(pick);
            usedIds.Add(pick.Fragment.Id);
            usedWorks.Add(pick.Fragment.WorkId);
        }
        return result;
    }
}
