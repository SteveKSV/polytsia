using Microsoft.EntityFrameworkCore;
using ReadToHeal.Api.Data;
using ReadToHeal.Api.Domain;
using ReadToHeal.Api.Recommendation;

namespace ReadToHeal.Api.Services;

/// <summary>
/// Кеш векторів емоцій у пам'яті (≈500 × 11 чисел). Тексти тут НЕ зберігаються.
/// У кеш потрапляють лише читабельні та не відхилені фрагменти.
/// </summary>
public sealed class FragmentIndex(IServiceScopeFactory scopes, IConfiguration config)
{
    private IReadOnlyList<FragmentVector>? _cache;
    private DateTime _loadedAt;
    private readonly SemaphoreSlim _lock = new(1, 1);
    private static readonly TimeSpan Ttl = TimeSpan.FromMinutes(10);   // зміни ReviewStatus підхопляться за ≤10 хв

    public async Task<IReadOnlyList<FragmentVector>> GetAsync(CancellationToken ct)
    {
        if (_cache is not null && DateTime.UtcNow - _loadedAt < Ttl) return _cache;
        await _lock.WaitAsync(ct);
        try
        {
            if (_cache is not null && DateTime.UtcNow - _loadedAt < Ttl) return _cache;
            var version = config["Emotions:ModelVersion"] ?? "";
            using var scope = scopes.CreateScope();
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();

            var rows = await db.Fragments.AsNoTracking()
                .Where(f => f.IsReadable && f.ReviewStatus != ReviewStatus.Rejected)
                .Select(f => new
                {
                    f.Id, f.WorkId, f.Work.Genre, f.WordCount, f.ReviewStatus,
                    Sensitive = f.Tags.Any(t => t.Tag.IsSensitive),
                    E = f.Emotions.Where(e => e.ModelVersion == version)
                                  .Select(e => new { e.Label, e.Probability }).ToList()
                })
                .ToListAsync(ct);

            _cache = rows.Where(r => r.E.Count > 0)
                .Select(r => new FragmentVector(r.Id, r.WorkId, r.Genre, r.WordCount,
                    r.ReviewStatus == ReviewStatus.Approved, r.Sensitive,
                    r.E.ToDictionary(e => e.Label, e => e.Probability)))
                .ToList();
            _loadedAt = DateTime.UtcNow;
            return _cache;
        }
        finally { _lock.Release(); }
    }

    public void Invalidate() => _cache = null;
}
