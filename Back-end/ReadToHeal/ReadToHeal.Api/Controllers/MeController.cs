using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.EntityFrameworkCore;
using ReadToHeal.Api.Contracts;
using ReadToHeal.Api.Data;
using ReadToHeal.Api.Domain;

namespace ReadToHeal.Api.Controllers;

/// <summary>«Профіль». «Вийти» = клієнт відкидає токен (сервер токенів не зберігає).</summary>
[ApiController, Authorize, Route("api/me"), EnableRateLimiting("api")]
public class MeController(UserManager<AppUser> users, AppDbContext db) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> Get(CancellationToken ct)
    {
        var u = await users.GetUserAsync(User);
        return u is null ? Unauthorized() : Ok(await ToDto(u, ct));
    }

    [HttpPut]
    public async Task<IActionResult> Update(UpdateProfileRequest req, CancellationToken ct)
    {
        var u = await users.GetUserAsync(User);
        if (u is null) return Unauthorized();
        if (req.DisplayName is not null) u.DisplayName = req.DisplayName.Trim();
        if (req.ReaderFontSize is { } fs) u.ReaderFontSize = (byte)fs;
        if (req.SoundEnabled is { } se) u.SoundEnabled = se;
        await users.UpdateAsync(u);
        return Ok(await ToDto(u, ct));
    }

    /// <summary>Видалити акаунт разом з усією історією (право на видалення даних).</summary>
    [HttpDelete]
    public async Task<IActionResult> Delete()
    {
        var u = await users.GetUserAsync(User);
        if (u is null) return Unauthorized();
        var res = await users.DeleteAsync(u);
        return res.Succeeded ? NoContent() : Problem("Не вдалося видалити акаунт.");
    }

    private async Task<MeDto> ToDto(AppUser u, CancellationToken ct) => new(u.Email ?? "", u.DisplayName, DateTime.SpecifyKind(u.CreatedAtUtc, DateTimeKind.Utc),
        u.ReaderFontSize, u.SoundEnabled, await db.ReadingSessions.CountAsync(s => s.UserId == u.Id && s.CompletedAtUtc != null, ct));
}
