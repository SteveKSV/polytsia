using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using ReadToHeal.Api.Recommendation;
using ReadToHeal.Api.Services;

namespace ReadToHeal.Api.Controllers;

/// <summary>Каталог музики: GET /api/music?category=Calm, GET /api/music/{id}. audioUrl — пряме посилання для плеєра.</summary>
[ApiController, Authorize, Route("api/music"), EnableRateLimiting("api")]
public class MusicController(MusicCatalogService catalog) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string? category, CancellationToken ct)
    {
        MusicCategory? cat = null;
        if (!string.IsNullOrWhiteSpace(category))
        {
            if (!Enum.TryParse<MusicCategory>(category, true, out var parsed) || !Enum.IsDefined(parsed))
                return BadRequest(new { error = $"Невідома категорія. Дозволені: {string.Join(", ", Enum.GetNames<MusicCategory>())}" });
            cat = parsed;
        }
        return Ok(await catalog.ListAsync(cat, ct));
    }

    [HttpGet("{id:int}")]
    public async Task<IActionResult> Get(int id, CancellationToken ct)
    {
        var t = await catalog.GetAsync(id, ct);
        return t is null ? NotFound() : Ok(t);
    }
}
