using Microsoft.AspNetCore.Identity.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore;
using ReadToHeal.Api.Domain;

namespace ReadToHeal.Api.Data;

public class AppDbContext(DbContextOptions<AppDbContext> options) : IdentityDbContext<AppUser>(options)
{
    public DbSet<Work> Works => Set<Work>();
    public DbSet<Fragment> Fragments => Set<Fragment>();
    public DbSet<FragmentEmotion> FragmentEmotions => Set<FragmentEmotion>();
    public DbSet<Tag> Tags => Set<Tag>();
    public DbSet<FragmentTag> FragmentTags => Set<FragmentTag>();
    public DbSet<MusicTrack> MusicTracks => Set<MusicTrack>();
    public DbSet<ReadingSession> ReadingSessions => Set<ReadingSession>();
    public DbSet<SessionItem> SessionItems => Set<SessionItem>();

    protected override void OnModelCreating(ModelBuilder b)
    {
        base.OnModelCreating(b);   // обов'язково для Identity

        b.Entity<AppUser>(e => e.Property(x => x.DisplayName).HasMaxLength(100));

        b.Entity<Work>(e =>
        {
            e.Property(x => x.ExternalId).HasMaxLength(32).IsRequired();
            e.HasIndex(x => x.ExternalId).IsUnique();
            e.Property(x => x.Author).HasMaxLength(200).IsRequired();
            e.Property(x => x.Title).HasMaxLength(400).IsRequired();
            e.Property(x => x.Genre).HasMaxLength(50).IsRequired();
            e.Property(x => x.SourceUrl).HasMaxLength(1000).IsRequired();
            e.HasIndex(x => x.Author);
        });

        b.Entity<Fragment>(e =>
        {
            e.Property(x => x.Text).IsRequired();                       // nvarchar(max)
            e.Property(x => x.DominantEmotion).HasMaxLength(30).IsRequired();
            e.Property(x => x.CardTitle).HasMaxLength(200);
            e.Property(x => x.Setting).HasMaxLength(200);
            e.Property(x => x.ReviewStatus).HasConversion<string>().HasMaxLength(20);
            e.HasIndex(x => new { x.WorkId, x.FragmentIndex }).IsUnique();
            e.HasIndex(x => new { x.IsReadable, x.ReviewStatus });
            e.HasOne(x => x.Work).WithMany(w => w.Fragments).HasForeignKey(x => x.WorkId).OnDelete(DeleteBehavior.Cascade);
        });

        b.Entity<FragmentEmotion>(e =>
        {
            e.Property(x => x.Label).HasMaxLength(30).IsRequired();
            e.Property(x => x.ModelVersion).HasMaxLength(64).IsRequired();
            e.HasIndex(x => new { x.FragmentId, x.Label, x.ModelVersion }).IsUnique();
            e.HasOne(x => x.Fragment).WithMany(f => f.Emotions).HasForeignKey(x => x.FragmentId).OnDelete(DeleteBehavior.Cascade);
        });

        b.Entity<Tag>(e =>
        {
            e.Property(x => x.Slug).HasMaxLength(50).IsRequired();
            e.HasIndex(x => x.Slug).IsUnique();
            e.Property(x => x.Name).HasMaxLength(60).IsRequired();
            e.Property(x => x.IconKey).HasMaxLength(30).IsRequired();
        });

        b.Entity<FragmentTag>(e =>
        {
            e.HasKey(x => new { x.FragmentId, x.TagId });
            e.Property(x => x.Source).HasConversion<string>().HasMaxLength(20);
            e.HasOne(x => x.Fragment).WithMany(f => f.Tags).HasForeignKey(x => x.FragmentId).OnDelete(DeleteBehavior.Cascade);
            e.HasOne(x => x.Tag).WithMany().HasForeignKey(x => x.TagId).OnDelete(DeleteBehavior.Cascade);
            e.HasIndex(x => x.TagId);
        });

        b.Entity<MusicTrack>(e =>
        {
            e.Property(x => x.SongName).HasMaxLength(200).IsRequired();
            e.Property(x => x.Artist).HasMaxLength(200).IsRequired();
            e.Property(x => x.Category).HasConversion<string>().HasMaxLength(20);
            e.Property(x => x.AudioUrl).HasMaxLength(1000).IsRequired();
            e.Property(x => x.License).HasMaxLength(100);
            e.Property(x => x.LicenseUrl).HasMaxLength(1000);
            e.Property(x => x.Attribution).HasMaxLength(500);
            e.Property(x => x.SourceUrl).HasMaxLength(1000);
            e.HasIndex(x => x.ExternalId).IsUnique();
            e.HasIndex(x => x.Category);
        });

        b.Entity<ReadingSession>(e =>
        {
            e.Property(x => x.UserId).IsRequired();
            e.Property(x => x.Outcome).HasMaxLength(20);
            e.HasIndex(x => x.PublicId).IsUnique();
            e.HasIndex(x => new { x.UserId, x.StartedAtUtc });
            e.ToTable(t =>
            {
                foreach (var c in new[] { "BeforeAnxiety", "BeforeSadness", "BeforeFatigue", "BeforeEnergy" })
                    t.HasCheckConstraint($"CK_ReadingSessions_{c}", $"[{c}] BETWEEN 0 AND 10");
                foreach (var c in new[] { "AfterAnxiety", "AfterSadness", "AfterFatigue", "AfterEnergy" })
                    t.HasCheckConstraint($"CK_ReadingSessions_{c}", $"[{c}] IS NULL OR [{c}] BETWEEN 0 AND 10");
            });
            // видалення акаунту видаляє всю його історію
            e.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.Cascade);
        });

        b.Entity<SessionItem>(e =>
        {
            e.HasIndex(x => x.PublicId).IsUnique();
            e.HasOne(x => x.Session).WithMany(s => s.Items).HasForeignKey(x => x.SessionId).OnDelete(DeleteBehavior.Cascade);
            // фрагменти з історією не видаляємо — позначаємо Rejected
            e.HasOne(x => x.Fragment).WithMany().HasForeignKey(x => x.FragmentId).OnDelete(DeleteBehavior.Restrict);
            e.HasOne(x => x.MusicTrack).WithMany().HasForeignKey(x => x.MusicTrackId).OnDelete(DeleteBehavior.SetNull);
        });
    }
}
