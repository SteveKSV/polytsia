using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using ReadToHeal.Api.Content;
using ReadToHeal.Api.Contracts;
using ReadToHeal.Api.Data;
using ReadToHeal.Api.Domain;
using ReadToHeal.Api.Recommendation;

namespace ReadToHeal.Api.Services;

public enum CompleteStatus { Ok, NotFound, AlreadyCompleted, ItemNotInSession }
public sealed record CompleteResult(CompleteStatus Status, SessionResultDto? Result = null);

public sealed class SessionService(
    AppDbContext db, FragmentIndex index, MusicIndex music, FragmentRanker ranker,
    MoodMappingOptions opts, IOptions<SupportOptions> support, IOptions<MusicOptions> musicOpts, ILogger<SessionService> log)
{
    private static MoodState ToState(MoodRequest r) => new(r.Anxiety!.Value, r.Sadness!.Value, r.Fatigue!.Value, r.Energy!.Value);
    private static MoodDto ToDto(MoodState s) => new(s.Anxiety, s.Sadness, s.Fatigue, s.Energy);
    private static MoodState Before(ReadingSession s) => new(s.BeforeAnxiety, s.BeforeSadness, s.BeforeFatigue, s.BeforeEnergy);
    private static MusicDto ToMusic(MusicTrack t) => MusicMapper.ToDto(t);

    // ───────── Екран 1 → 2: повзунки → три картки ─────────
    public async Task<SessionStartedDto?> StartAsync(string userId, MoodRequest req, CancellationToken ct)
    {
        var before = ToState(req);
        var pool = await index.GetAsync(ct);

        // Користувач не бачить повторів: виключаємо те, що йому вже пропонували (останні ~50 сесій).
        // У стані ризику безпека важливіша: якщо нових безпечних текстів мало, повторюємо давно показані безпечні.
        var recent = await db.SessionItems.AsNoTracking().Where(i => i.Session.UserId == userId)
            .OrderByDescending(i => i.Id).Take(150).Select(i => i.FragmentId).ToListAsync(ct);
        var seen = recent.ToHashSet();
        var fresh = pool.Where(f => !seen.Contains(f.Id)).ToList();

        var picks = ranker.PickManySafe(before, fresh, pool, recent, opts.ResultCount, Random.Shared);
        if (picks.Count == 0) return null;
        log.LogInformation("Session for state {S}: picks {Ids}, restriction={R}",
            before, string.Join(",", picks.Select(p => p.Fragment.Id)), picks[0].Restriction);

        var tracks = MusicPicker.Pick(await music.GetAsync(ct), MusicCriteriaMapper.From(before), picks.Count, Random.Shared);

        var session = new ReadingSession
        {
            PublicId = Guid.NewGuid(), UserId = userId, StartedAtUtc = DateTime.UtcNow,
            BeforeAnxiety = (byte)before.Anxiety, BeforeSadness = (byte)before.Sadness,
            BeforeFatigue = (byte)before.Fatigue, BeforeEnergy = (byte)before.Energy
        };
        for (int i = 0; i < picks.Count; i++)
            session.Items.Add(new SessionItem
            {
                PublicId = Guid.NewGuid(), Rank = (byte)(i + 1), FragmentId = picks[i].Fragment.Id,
                MusicTrackId = i < tracks.Count ? tracks[i].Id : null
            });
        db.ReadingSessions.Add(session);
        await db.SaveChangesAsync(ct);

        var ids = picks.Select(p => p.Fragment.Id).ToList();
        var meta = await db.Fragments.AsNoTracking().Where(f => ids.Contains(f.Id))
            .Select(f => new
            {
                f.Id, Title = f.CardTitle ?? f.Work.Title, f.Setting, f.Work.Author, f.Work.Genre, f.WordCount,
                Tags = f.Tags.OrderByDescending(t => t.Hits).Select(t => new { t.Tag.Slug, t.Tag.Name, t.Tag.IconKey }).ToList()
            }).ToDictionaryAsync(x => x.Id, ct);
        var trackIds = session.Items.Where(i => i.MusicTrackId != null).Select(i => i.MusicTrackId!.Value).ToList();
        var trackRows = await db.MusicTracks.AsNoTracking().Where(t => trackIds.Contains(t.Id)).ToDictionaryAsync(t => t.Id, ct);

        var cards = session.Items.OrderBy(i => i.Rank).Select(i =>
        {
            var m = meta[i.FragmentId];
            var tags = m.Tags.Select(t => new TagDto(t.Slug, t.Name, t.IconKey)).ToList();
            return new ItemCardDto(i.PublicId, m.Title, m.Author, m.Genre, m.Setting, tags.FirstOrDefault()?.Name, tags,
                tags.FirstOrDefault()?.IconKey ?? "book", ReadingTime.Minutes(m.WordCount),
                i.MusicTrackId is { } mid ? ToMusic(trackRows[mid]) : null);
        }).ToList();

        return new SessionStartedDto(session.PublicId, cards, BuildSupport(before));
    }

    // ───────── Екран 3: читалка ─────────
    public async Task<ReaderDto?> GetReaderAsync(string userId, Guid sessionId, Guid itemId, CancellationToken ct)
    {
        var item = await db.SessionItems.Include(i => i.Session).Include(i => i.MusicTrack)
            .FirstOrDefaultAsync(i => i.PublicId == itemId && i.Session.PublicId == sessionId && i.Session.UserId == userId, ct);
        if (item is null) return null;
        if (item.OpenedAtUtc is null) { item.OpenedAtUtc = DateTime.UtcNow; await db.SaveChangesAsync(ct); }

        var f = await db.Fragments.AsNoTracking().Include(x => x.Work).FirstAsync(x => x.Id == item.FragmentId, ct);
        var (format, blocks) = TextFormat.Blocks(f.Text, f.Work.Genre);
        return new ReaderDto(sessionId, itemId, f.CardTitle ?? f.Work.Title, f.Work.Author, f.Setting, format, blocks,
            f.WordCount, ReadingTime.Minutes(f.WordCount), f.Work.SourceUrl, item.MusicTrack is { } mt && MusicPolicy.IsServable(mt.License, mt.AudioUrl, musicOpts.Value.RequireLicense, musicOpts.Value.Hosts) ? ToMusic(mt) : null);
    }

    // ───────── Екрани 4 → 5: оцінка «після» → зміни ─────────
    public async Task<CompleteResult> CompleteAsync(string userId, Guid sessionId, CompleteSessionRequest req, CancellationToken ct)
    {
        var s = await db.ReadingSessions.Include(x => x.Items).FirstOrDefaultAsync(x => x.PublicId == sessionId && x.UserId == userId, ct);
        if (s is null) return new(CompleteStatus.NotFound);
        if (s.CompletedAtUtc is not null) return new(CompleteStatus.AlreadyCompleted);
        var item = s.Items.FirstOrDefault(i => i.PublicId == req.ItemId);
        if (item is null) return new(CompleteStatus.ItemNotInSession);

        var before = Before(s);
        var after = ToState(req.After!);
        var outcome = SessionMath.OutcomeOf(before, after);

        s.AfterAnxiety = (byte)after.Anxiety; s.AfterSadness = (byte)after.Sadness;
        s.AfterFatigue = (byte)after.Fatigue; s.AfterEnergy = (byte)after.Energy;
        s.ReadSeconds = req.ReadSeconds; s.CompletedAtUtc = DateTime.UtcNow; s.Outcome = outcome.ToString();
        item.Chosen = true;
        item.OpenedAtUtc ??= s.StartedAtUtc;
        await db.SaveChangesAsync(ct);

        var title = await db.Fragments.AsNoTracking().Where(f => f.Id == item.FragmentId)
            .Select(f => f.CardTitle ?? f.Work.Title).FirstAsync(ct);
        var changes = SessionMath.Deltas(before, after).Select(d => new ChangeDto(d.Key, d.Before, d.After, d.Change)).ToList();
        return new(CompleteStatus.Ok, new SessionResultDto(sessionId, title, req.ReadSeconds, SessionMath.ReadMinutes(req.ReadSeconds),
            ToDto(before), ToDto(after), changes, outcome.ToString(), BuildSupport(after)));
    }

    // ───────── Екран 6: історія ─────────
    public async Task<HistoryDto> GetHistoryAsync(string userId, int take, CancellationToken ct)
    {
        var q = db.ReadingSessions.AsNoTracking().Where(s => s.UserId == userId && s.CompletedAtUtc != null);
        var total = await q.CountAsync(ct);
        var rows = await q.OrderByDescending(s => s.CompletedAtUtc).Take(take).Select(s => new
        {
            s.PublicId, At = s.CompletedAtUtc, Secs = s.ReadSeconds, s.Outcome,
            BA = s.BeforeAnxiety, BS = s.BeforeSadness, BF = s.BeforeFatigue, BE = s.BeforeEnergy,
            AA = s.AfterAnxiety, AS = s.AfterSadness, AF = s.AfterFatigue, AE = s.AfterEnergy,
            Title = s.Items.Where(i => i.Chosen).Select(i => i.Fragment.CardTitle ?? i.Fragment.Work.Title).FirstOrDefault(),
            Author = s.Items.Where(i => i.Chosen).Select(i => i.Fragment.Work.Author).FirstOrDefault()
        }).ToListAsync(ct);

        var chrono = rows.AsEnumerable().Reverse().Select(r => new SessionPoint(r.PublicId, DateTime.SpecifyKind(r.At!.Value, DateTimeKind.Utc),
            new MoodState(r.BA, r.BS, r.BF, r.BE), new MoodState(r.AA ?? 0, r.AS ?? 0, r.AF ?? 0, r.AE ?? 0),
            r.Secs ?? 0, r.Title ?? "", r.Author ?? "")).ToList();
        var summary = SessionMath.Summarize(chrono);

        return new HistoryDto(total,
            summary.Averages.ToDictionary(kv => kv.Key, kv => new AveragesDto(kv.Value.Before, kv.Value.After)),
            chrono.Select((p, i) => new HistoryPointDto(i + 1, p.AtUtc, ToDto(p.Before), ToDto(p.After))).ToList(),
            rows.Select(r => new HistorySessionDto(r.PublicId, r.Title ?? "", r.Author ?? "", DateTime.SpecifyKind(r.At!.Value, DateTimeKind.Utc), r.Secs ?? 0,
                SessionMath.ReadMinutes(r.Secs ?? 0), r.Outcome ?? "")).ToList());
    }

    /// <summary>«Очистити історію»: видаляє всі сесії користувача (пункти сесій — каскадом у БД).</summary>
    public Task<int> ClearHistoryAsync(string userId, CancellationToken ct) =>
        db.ReadingSessions.Where(s => s.UserId == userId).ExecuteDeleteAsync(ct);

    private SupportHintDto? BuildSupport(MoodState s)
    {
        var o = support.Value;
        if (Math.Max(s.Anxiety, s.Sadness) < o.Threshold || o.Resources.Count == 0) return null;
        return new SupportHintDto(o.Message, o.Resources.Select(r => new SupportResourceDto(r.Name, r.Phone, r.Hours)).ToList());
    }
}
