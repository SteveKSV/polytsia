using ReadToHeal.Api.Content;
using ReadToHeal.Api.Contracts;
using ReadToHeal.Api.Domain;

namespace ReadToHeal.Api.Services;

/// <summary>appsettings → "Music". AllowedHosts — через кому (напр. "archive.org"); порожньо = будь-який хост.</summary>
public sealed class MusicOptions
{
    public bool RequireLicense { get; set; } = true;
    public string? AllowedHosts { get; set; }
    public IReadOnlyList<string> Hosts => MusicPolicy.ParseHosts(AllowedHosts);
}

public static class MusicMapper
{
    public static MusicDto ToDto(MusicTrack t) => new(t.Id, t.SongName, t.Artist, t.Category.ToString(), t.DurationSeconds,
        t.AudioUrl, AudioFormat.MimeOf(t.AudioUrl), t.License, t.LicenseUrl, t.Attribution, t.SourceUrl);
}
