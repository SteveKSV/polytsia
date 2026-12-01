namespace ReadToHeal.Api.Content;

/// <summary>Що можна віддавати фронтенду: ліцензія (якщо вимагається) + дозволені хости аудіо.</summary>
public static class MusicPolicy
{
    public static IReadOnlyList<string> ParseHosts(string? csv) =>
        (csv ?? "").Split(new[] { ',', ';', ' ' }, StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries).ToList();

    /// <summary>Порожній список = будь-який хост. Збіг: точний хост або піддомен (але evilarchive.org ≠ archive.org).</summary>
    public static bool HostAllowed(string url, IReadOnlyCollection<string> allowedHosts)
    {
        if (allowedHosts.Count == 0) return true;
        if (!Uri.TryCreate(url, UriKind.Absolute, out var u)) return false;
        return allowedHosts.Any(h => u.Host.Equals(h, StringComparison.OrdinalIgnoreCase)
                                  || u.Host.EndsWith("." + h, StringComparison.OrdinalIgnoreCase));
    }

    public static bool IsServable(string? license, string url, bool requireLicense, IReadOnlyCollection<string> allowedHosts) =>
        (!requireLicense || !string.IsNullOrWhiteSpace(license)) && HostAllowed(url, allowedHosts);
}
