using System.ComponentModel.DataAnnotations;

namespace ReadToHeal.Api.Contracts;

// ───── запити ─────
/// <summary>Чотири повзунки 0..10 (екран «Як ти почуваєшся зараз?» та «А як ти почуваєшся тепер?»).</summary>
public class MoodRequest
{
    [Required, Range(0, 10)] public int? Anxiety { get; set; }
    [Required, Range(0, 10)] public int? Sadness { get; set; }
    [Required, Range(0, 10)] public int? Fatigue { get; set; }
    [Required, Range(0, 10)] public int? Energy { get; set; }
}

public class CompleteSessionRequest
{
    [Required] public Guid? ItemId { get; set; }                 // який із трьох текстів читали
    [Range(0, 86400)] public int ReadSeconds { get; set; }       // значення таймера читалки
    [Required] public MoodRequest? After { get; set; }
}

public class UpdateProfileRequest
{
    [MaxLength(100)] public string? DisplayName { get; set; }
    [Range(0, 2)] public int? ReaderFontSize { get; set; }
    public bool? SoundEnabled { get; set; }
}

// ───── відповіді ─────
public record MoodDto(int Anxiety, int Sadness, int Fatigue, int Energy);
public record TagDto(string Slug, string Name, string IconKey);
/// <summary>AudioUrl — пряме посилання для &lt;audio src&gt;; MimeType — для &lt;source type&gt;. Показуйте Attribution/LicenseUrl/SourceUrl у плеєрі.</summary>
public record MusicDto(int Id, string Title, string Artist, string Category, int? DurationSeconds, string AudioUrl, string MimeType,
    string? License, string? LicenseUrl, string? Attribution, string? SourceUrl);

/// <summary>Картка на екрані «Ми підібрали три тексти» (без самого тексту).</summary>
public record ItemCardDto(Guid ItemId, string Title, string Author, string Genre, string? Setting, string? PrimaryTag,
    IReadOnlyList<TagDto> Tags, string IconKey, int ReadingMinutes, MusicDto? Music);

public record SessionStartedDto(Guid SessionId, IReadOnlyList<ItemCardDto> Items, SupportHintDto? Support);

/// <summary>Екран читання. Format: "prose" — блоки є абзацами; "verse" — один блок, рядки через \n (white-space: pre-line).</summary>
public record ReaderDto(Guid SessionId, Guid ItemId, string Title, string Author, string? Setting, string Format,
    IReadOnlyList<string> Blocks, int WordCount, int ReadingMinutes, string SourceUrl, MusicDto? Music);

public record ChangeDto(string Key, int Before, int After, int Delta);

/// <summary>Екран «Твоя оцінка стану змінилася».</summary>
public record SessionResultDto(Guid SessionId, string Title, int ReadSeconds, int ReadMinutes, MoodDto Before, MoodDto After,
    IReadOnlyList<ChangeDto> Changes, string Outcome, SupportHintDto? Support);

public record AveragesDto(double Before, double After);
public record HistoryPointDto(int Index, DateTime DateUtc, MoodDto Before, MoodDto After);
public record HistorySessionDto(Guid Id, string Title, string Author, DateTime DateUtc, int ReadSeconds, int ReadMinutes, string Outcome);

/// <summary>Екран «Історія читань»: Averages — плитки (5.0 → 6.0), Series — графік (від старих до нових), Sessions — список (від нових).</summary>
public record HistoryDto(int TotalSessions, IReadOnlyDictionary<string, AveragesDto> Averages,
    IReadOnlyList<HistoryPointDto> Series, IReadOnlyList<HistorySessionDto> Sessions);

public record MeDto(string Email, string? DisplayName, DateTime CreatedAtUtc, int ReaderFontSize, bool SoundEnabled, int TotalSessions);

public record SupportResourceDto(string Name, string Phone, string Hours);
public record SupportHintDto(string Message, IReadOnlyList<SupportResourceDto> Resources);

// ───── налаштування (appsettings.json → "Support") ─────
public class SupportResource { public string Name { get; set; } = ""; public string Phone { get; set; } = ""; public string Hours { get; set; } = ""; }

public class SupportOptions
{
    public int Threshold { get; set; } = 9;
    public string Message { get; set; } = "";
    public List<SupportResource> Resources { get; set; } = new();
}
