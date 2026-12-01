using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using ReadToHeal.Api.Content;
using ReadToHeal.Api.Data;
using ReadToHeal.Api.Recommendation;

namespace ReadToHeal.Api.Services;

/// <summary>Кеш треків, які МОЖНА віддавати (MusicPolicy: ліцензія + дозволені хости).</summary>
public sealed class MusicIndex(IServiceScopeFactory scopes, IOptions<MusicOptions> options, ILogger<MusicIndex> log)
{
    private IReadOnlyList<MusicCandidate>? _cache;
    private DateTime _loadedAt;
    private readonly SemaphoreSlim _lock = new(1, 1);
    private static readonly TimeSpan Ttl = TimeSpan.FromMinutes(30);

    public async Task<IReadOnlyList<MusicCandidate>> GetAsync(CancellationToken ct)
    {
        if (_cache is not null && DateTime.UtcNow - _loadedAt < Ttl) return _cache;
        await _lock.WaitAsync(ct);
        try
        {
            if (_cache is not null && DateTime.UtcNow - _loadedAt < Ttl) return _cache;
            var o = options.Value;
            using var scope = scopes.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            var rows = await db.MusicTracks.AsNoTracking()
                .Select(t => new { t.Id, t.SongName, t.Artist, t.Category, t.DurationSeconds, t.AudioUrl, t.License })
                .ToListAsync(ct);
            var usable = rows.Where(r => MusicPolicy.IsServable(r.License, r.AudioUrl, o.RequireLicense, o.Hosts)).ToList();
            if (usable.Count < rows.Count)
                log.LogWarning("Music: {N} із {T} треків не віддаються (немає ліцензії або хост не в Music:AllowedHosts).", rows.Count - usable.Count, rows.Count);
            _cache = usable.Select(r => new MusicCandidate(r.Id, r.SongName, r.Artist, r.Category, r.DurationSeconds, r.AudioUrl)).ToList();
            _loadedAt = DateTime.UtcNow;
            return _cache;
        }
        finally { _lock.Release(); }
    }

    public void Invalidate() => _cache = null;
}
