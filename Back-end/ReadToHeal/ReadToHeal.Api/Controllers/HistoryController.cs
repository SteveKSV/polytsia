using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using ReadToHeal.Api.Services;

namespace ReadToHeal.Api.Controllers;

[ApiController, Authorize, Route("api/history"), EnableRateLimiting("api")]
public class HistoryController(SessionService svc) : ControllerBase
{
    private string UserId => User.FindFirstValue(ClaimTypes.NameIdentifier)!;

    [HttpGet]
    public async Task<IActionResult> Get([FromQuery] int take = 50, CancellationToken ct = default)
        => Ok(await svc.GetHistoryAsync(UserId, Math.Clamp(take, 1, 200), ct));

    /// <summary>«Очистити історію».</summary>
    [HttpDelete]
    public async Task<IActionResult> Clear(CancellationToken ct)
    {
        await svc.ClearHistoryAsync(UserId, ct);
        return NoContent();
    }
}
