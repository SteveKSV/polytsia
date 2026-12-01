using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using ReadToHeal.Api.Contracts;
using ReadToHeal.Api.Services;

namespace ReadToHeal.Api.Controllers;

[ApiController, Authorize, Route("api/sessions"), EnableRateLimiting("api")]
public class SessionsController(SessionService svc) : ControllerBase
{
    private string UserId => User.FindFirstValue(ClaimTypes.NameIdentifier)!;

    /// <summary>«Підібрати текст»: 4 повзунки → сесія + три картки (з іконкою, тегом, часом, музикою).</summary>
    [HttpPost]
    public async Task<IActionResult> Start(MoodRequest req, CancellationToken ct)
    {
        var r = await svc.StartAsync(UserId, req, ct);
        return r is null ? NotFound(new { error = "Немає доступних текстів." }) : Ok(r);
    }

    /// <summary>Відкрити обраний текст у читалці (абзаци/вірш, музика, орієнтовний час).</summary>
    [HttpGet("{sessionId:guid}/items/{itemId:guid}")]
    public async Task<IActionResult> Read(Guid sessionId, Guid itemId, CancellationToken ct)
    {
        var r = await svc.GetReaderAsync(UserId, sessionId, itemId, ct);
        return r is null ? NotFound() : Ok(r);
    }

    /// <summary>«Зберегти результат»: який текст читали, скільки секунд, оцінка «після» → зміни.</summary>
    [HttpPost("{sessionId:guid}/complete")]
    public async Task<IActionResult> Complete(Guid sessionId, CompleteSessionRequest req, CancellationToken ct)
    {
        var r = await svc.CompleteAsync(UserId, sessionId, req, ct);
        return r.Status switch
        {
            CompleteStatus.Ok => Ok(r.Result),
            CompleteStatus.NotFound => NotFound(),
            CompleteStatus.AlreadyCompleted => Conflict(new { error = "Цю сесію вже завершено." }),
            _ => BadRequest(new { error = "Цей текст не належить до сесії." })
        };
    }
}
