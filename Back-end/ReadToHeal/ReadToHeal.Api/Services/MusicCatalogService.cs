using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using ReadToHeal.Api.Content;
using ReadToHeal.Api.Contracts;
using ReadToHeal.Api.Data;
using ReadToHeal.Api.Recommendation;

namespace ReadToHeal.Api.Services;

/// <summary>Каталог музики для фронтенду (за тією ж політикою, що й підбір).</summary>
public sealed class MusicCatalogService(AppDbContext db, IOptions<MusicOptions> options)
{
    public async Task<IReadOnlyList<MusicDto>> ListAsync(MusicCategory? category, CancellationToken ct)
    {
        var o = options.Value;
        var q = db.MusicTracks.AsNoTracking();
        if (category is { } cat) q = q.Where(t => t.Category == cat);
        var rows = await q.OrderBy(t => t.Category).ThenBy(t => t.Id).ToListAsync(ct);
        return rows.Where(t => MusicPolicy.IsServable(t.License, t.AudioUrl, o.RequireLicense, o.Hosts)).Select(MusicMapper.ToDto).ToList();
    }

    public async Task<MusicDto?> GetAsync(int id, CancellationToken ct)
    {
        var o = options.Value;
        var t = await db.MusicTracks.AsNoTracking().FirstOrDefaultAsync(x => x.Id == id, ct);
        return t is not null && MusicPolicy.IsServable(t.License, t.AudioUrl, o.RequireLicense, o.Hosts) ? MusicMapper.ToDto(t) : null;
    }
}
