
using System.Threading.RateLimiting;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.EntityFrameworkCore;
using Microsoft.OpenApi;
using ReadToHeal.Api.Contracts;
using ReadToHeal.Api.Data;
using ReadToHeal.Api.Domain;
using ReadToHeal.Api.Recommendation;
using ReadToHeal.Api.Services;

var builder = WebApplication.CreateBuilder(args);

// ============================================================
// DATABASE
// ============================================================

builder.Services.AddDbContext<AppDbContext>(options =>
    options.UseSqlServer(
        builder.Configuration.GetConnectionString("Default"),
        sql => sql.EnableRetryOnFailure()));

// ============================================================
// AUTHENTICATION / IDENTITY
// ============================================================

builder.Services
    .AddIdentityApiEndpoints<AppUser>(options =>
    {
        options.User.RequireUniqueEmail = true;

        options.Password.RequiredLength = 8;
        options.Password.RequireNonAlphanumeric = false;
        options.Password.RequireUppercase = false;
    })
    .AddEntityFrameworkStores<AppDbContext>();

builder.Services.AddAuthorization();

// ============================================================
// SWAGGER + BEARER AUTHENTICATION
// ============================================================

builder.Services.AddEndpointsApiExplorer();

builder.Services.AddSwaggerGen(options =>
{
    options.SwaggerDoc("v1", new OpenApiInfo
    {
        Title = "ReadToHeal API",
        Version = "v1",
        Description =
            "API для терапевтичного читання, аналізу емоцій, " +
            "музичних рекомендацій та reading sessions."
    });

    // Bearer token definition
    options.AddSecurityDefinition("Bearer", new OpenApiSecurityScheme
    {
        Name = "Authorization",
        Type = SecuritySchemeType.Http,
        Scheme = "bearer",
        In = ParameterLocation.Header,
        BearerFormat = "Bearer",
        Description =
            "Встав accessToken, отриманий через " +
            "POST /api/auth/login?useCookies=false. " +
            "Вводь лише токен, без префікса Bearer."
    });

    // Apply Bearer authentication to API operations
    options.AddSecurityRequirement(document =>
        new OpenApiSecurityRequirement
        {
            [new OpenApiSecuritySchemeReference("Bearer", document)] = []
        });
});

// ============================================================
// MOOD MAPPING
// ============================================================

var mapping = builder.Configuration
    .GetSection(MoodMappingOptions.Section)
    .Get<MoodMappingOptions>();

if (mapping is null || mapping.Labels.Count == 0)
{
    mapping = MoodMappingOptions.Default();
}

builder.Services.AddSingleton(mapping);

// ============================================================
// RECOMMENDATION SERVICES
// ============================================================

builder.Services.AddSingleton<FragmentRanker>();
builder.Services.AddSingleton<FragmentIndex>();
builder.Services.AddSingleton<MusicIndex>();

// ============================================================
// APPLICATION SERVICES
// ============================================================

builder.Services.AddScoped<MusicCatalogService>();

builder.Services.Configure<MusicOptions>(
    builder.Configuration.GetSection("Music"));

builder.Services.AddScoped<SessionService>();

builder.Services.Configure<SupportOptions>(
    builder.Configuration.GetSection("Support"));

// ============================================================
// CONTROLLERS
// ============================================================

builder.Services.AddControllers();

// ============================================================
// CORS
// ============================================================

builder.Services.AddCors(options =>
{
    options.AddDefaultPolicy(policy =>
        policy
            .WithOrigins(
                builder.Configuration
                    .GetSection("Cors:Origins")
                    .Get<string[]>() ?? Array.Empty<string>())
            .AllowAnyHeader()
            .AllowAnyMethod());
});

// ============================================================
// RATE LIMITING
// ============================================================

builder.Services.AddRateLimiter(options =>
{
    options.RejectionStatusCode =
        StatusCodes.Status429TooManyRequests;

    options.AddPolicy("api", context =>
        RateLimitPartition.GetFixedWindowLimiter(
            context.User.Identity?.Name
                ?? context.Connection.RemoteIpAddress?.ToString()
                ?? "anon",
            _ => new FixedWindowRateLimiterOptions
            {
                PermitLimit = 30,
                Window = TimeSpan.FromMinutes(1),
                QueueLimit = 0
            }));
});

var app = builder.Build();

// ============================================================
// SWAGGER UI
// ============================================================

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();

    app.UseSwaggerUI(options =>
    {
        options.SwaggerEndpoint(
            "/swagger/v1/swagger.json",
            "ReadToHeal API v1");

        options.RoutePrefix = "swagger";
    });
}

// ============================================================
// CLI COMMANDS
//
// dotnet run -- import --fragments <jsonl> [--music <csv>]
// dotnet run -- retag
// dotnet run -- check-music
// ============================================================

if (args.Length > 0 &&
    (args[0] == "import" ||
     args[0] == "retag" ||
     args[0] == "check-music"))
{
    string? Arg(string name)
    {
        var index = Array.IndexOf(args, name);

        return index >= 0 && index + 1 < args.Length
            ? args[index + 1]
            : null;
    }

    using var scope = app.Services.CreateScope();

    var db = scope.ServiceProvider
        .GetRequiredService<AppDbContext>();

    await db.Database.MigrateAsync();

    if (args[0] == "retag")
    {
        Console.WriteLine(
            $"Retagged {await DataImporter.RetagAsync(db)} fragments");
    }

    if (args[0] == "check-music")
    {
        var tracks = await db.MusicTracks
            .AsNoTracking()
            .OrderBy(t => t.Id)
            .Select(t => new
            {
                t.Id,
                t.SongName,
                t.AudioUrl
            })
            .ToListAsync();

        using var http = new HttpClient
        {
            Timeout = TimeSpan.FromSeconds(20)
        };

        http.DefaultRequestHeaders.UserAgent.ParseAdd(
            "ReadToHealLinkCheck/1.0");

        int bad = 0;

        foreach (var track in tracks)
        {
            var result =
                await ReadToHeal.Api.Content.AudioLinkChecker
                    .CheckAsync(http, track.AudioUrl);

            Console.WriteLine(
                $"{result.Verdict,-28} #{track.Id,-3} {track.SongName}");

            if (result.Verdict != "OK")
            {
                bad++;
            }

            await Task.Delay(300);
        }

        Console.WriteLine(
            $"\nПеревірено {tracks.Count}, проблем: {bad}");

        Environment.ExitCode = bad == 0 ? 0 : 1;
        return;
    }

    if (Arg("--fragments") is { } fragmentsPath)
    {
        var (works, fragments) =
            await DataImporter.ImportFragmentsAsync(
                db, fragmentsPath);

        Console.WriteLine(
            $"Fragments: +{works} works, +{fragments} fragments");
    }

    if (Arg("--music") is { } musicPath)
    {
        var (added, updated, unlicensed, errors) =
            await DataImporter.ImportMusicAsync(db, musicPath);

        Console.WriteLine(
            $"Music: +{added} нових, {updated} синхронізовано, " +
            $"відхилено {errors.Count}, без ліцензії {unlicensed}");

        if (unlicensed > 0)
        {
            Console.WriteLine(
                "УВАГА: треки без License не віддаються, " +
                "поки Music:RequireLicense=true.");
        }

        foreach (var error in errors.Take(20))
        {
            Console.WriteLine("  - " + error);
        }
    }

    return;
}

// ============================================================
// HTTP PIPELINE
// ============================================================

app.UseCors();

app.UseAuthentication();
app.UseAuthorization();

app.UseRateLimiter();

// ============================================================
// IDENTITY API ENDPOINTS
// ============================================================

var auth = app.MapGroup("/api/auth");

auth.RequireRateLimiting("api");
auth.MapIdentityApi<AppUser>();

// ============================================================
// CONTROLLERS
// ============================================================

app.MapControllers();

app.Run();
