using Microsoft.AspNetCore.Identity;
using ReadToHeal.Api.Recommendation;

namespace ReadToHeal.Api.Domain;

public enum ReviewStatus { Pending = 0, Approved = 1, Rejected = 2 }
public enum TagSource { Auto, Manual }

/// <summary>Акаунт («Профіль» / «Вийти»). Email/пароль/блокування — з ASP.NET Identity.</summary>
public class AppUser : IdentityUser
{
    public string? DisplayName { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public byte ReaderFontSize { get; set; } = 1;      // 0/1/2 — три кнопки «T» у читалці
    public bool SoundEnabled { get; set; }            // чи вмикати звук за замовчуванням
}

public class Work
{
    public int Id { get; set; }
    public string ExternalId { get; set; } = "";
    public string Author { get; set; } = "";
    public string Title { get; set; } = "";
    public int? Year { get; set; }
    public string Genre { get; set; } = "unknown";
    public string SourceUrl { get; set; } = "";
    public List<Fragment> Fragments { get; set; } = new();
}

public class Fragment
{
    public int Id { get; set; }
    public int WorkId { get; set; }
    public Work Work { get; set; } = null!;
    public int FragmentIndex { get; set; }
    public string Text { get; set; } = "";             // ОЧИЩЕНИЙ текст (див. TextCleaner)
    public int WordCount { get; set; }                 // слова очищеного тексту
    public string DominantEmotion { get; set; } = "";
    public double DominantConfidence { get; set; }
    public bool IsReadable { get; set; } = true;       // false: драма / закороткий / обірваний
    public string? CardTitle { get; set; }             // за потреби — заголовок картки замість назви твору
    public string? Setting { get; set; }               // «Кімната на другому поверсі» — заповнюється вручну
    public ReviewStatus ReviewStatus { get; set; } = ReviewStatus.Pending;
    public List<FragmentEmotion> Emotions { get; set; } = new();
    public List<FragmentTag> Tags { get; set; } = new();
}

public class FragmentEmotion
{
    public long Id { get; set; }
    public int FragmentId { get; set; }
    public Fragment Fragment { get; set; } = null!;
    public string Label { get; set; } = "";
    public double Probability { get; set; }
    public string ModelVersion { get; set; } = "";
}

/// <summary>Тема фрагмента для картки: назва («сад»), ключ іконки, чи чутлива (втрата/війна).</summary>
public class Tag
{
    public int Id { get; set; }
    public string Slug { get; set; } = "";
    public string Name { get; set; } = "";
    public string IconKey { get; set; } = "book";
    public bool IsSensitive { get; set; }
}

public class FragmentTag
{
    public int FragmentId { get; set; }
    public Fragment Fragment { get; set; } = null!;
    public int TagId { get; set; }
    public Tag Tag { get; set; } = null!;
    public TagSource Source { get; set; } = TagSource.Auto;
    public int Hits { get; set; }
}

/// <summary>
/// Трек для читалки. Category — з вашого CSV (Joy/Comfort/Calm/Balance/Inspiration/Reflection).
/// License/Attribution можуть бути порожніми лише в розробці (див. Music:RequireLicense).
/// </summary>
public class MusicTrack
{
    public int Id { get; set; }
    public int ExternalId { get; set; }                // Id з CSV
    public string SongName { get; set; } = "";
    public string Artist { get; set; } = "";
    public MusicCategory Category { get; set; }
    public int? DurationSeconds { get; set; }
    public string AudioUrl { get; set; } = "";         // StreamUrl з CSV
    public string? License { get; set; }               // напр. «CC0 1.0»
    public string? LicenseUrl { get; set; }
    public string? Attribution { get; set; }           // ввічлива подяка (для CC0 не обов'язкова)
    public string? SourceUrl { get; set; }             // сторінка, де можна перевірити ліцензію й файл
}

/// <summary>Одне проходження: оцінка «до» → 3 тексти → читання → оцінка «після».</summary>
public class ReadingSession
{
    public long Id { get; set; }
    public Guid PublicId { get; set; }
    public string UserId { get; set; } = "";
    public AppUser User { get; set; } = null!;
    public DateTime StartedAtUtc { get; set; }
    public DateTime? CompletedAtUtc { get; set; }
    public byte BeforeAnxiety { get; set; }
    public byte BeforeSadness { get; set; }
    public byte BeforeFatigue { get; set; }
    public byte BeforeEnergy { get; set; }
    public byte? AfterAnxiety { get; set; }
    public byte? AfterSadness { get; set; }
    public byte? AfterFatigue { get; set; }
    public byte? AfterEnergy { get; set; }
    public int? ReadSeconds { get; set; }
    public string? Outcome { get; set; }               // Improved / Unchanged / Worse — для калібрування підбору
    public List<SessionItem> Items { get; set; } = new();
}

/// <summary>Один із трьох запропонованих текстів (з треком).</summary>
public class SessionItem
{
    public long Id { get; set; }
    public Guid PublicId { get; set; }
    public long SessionId { get; set; }
    public ReadingSession Session { get; set; } = null!;
    public byte Rank { get; set; }
    public int FragmentId { get; set; }
    public Fragment Fragment { get; set; } = null!;
    public int? MusicTrackId { get; set; }
    public MusicTrack? MusicTrack { get; set; }
    public DateTime? OpenedAtUtc { get; set; }
    public bool Chosen { get; set; }                   // той, що користувач читав
}
