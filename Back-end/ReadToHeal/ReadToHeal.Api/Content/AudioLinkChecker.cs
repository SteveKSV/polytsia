using System.Net.Http.Headers;

namespace ReadToHeal.Api.Content;

public static class AudioFormat
{
    /// <summary>MIME для &lt;source type&gt; на фронтенді (за розширенням файлу в URL).</summary>
    public static string MimeOf(string url)
    {
        var path = Uri.TryCreate(url, UriKind.Absolute, out var u) ? u.AbsolutePath : url;
        return Path.GetExtension(path).ToLowerInvariant() switch
        {
            ".mp3" => "audio/mpeg",
            ".ogg" or ".oga" => "audio/ogg",
            ".opus" => "audio/ogg; codecs=opus",
            ".m4a" or ".mp4" => "audio/mp4",
            ".wav" => "audio/wav",
            ".flac" => "audio/flac",
            _ => "audio/mpeg"
        };
    }
}

public sealed record LinkCheck(string Url, int? Status, string? ContentType, long? Length, string Verdict);

/// <summary>
/// Перевірка, що посилання на аудіо живе: HEAD (з переходом за редиректами), а якщо сервер HEAD не підтримує — GET Range 0-0.
/// «OK» лише для 2xx і аудіо-типу вмісту (audio/*, application/octet-stream, video/mp4, application/ogg).
/// </summary>
public static class AudioLinkChecker
{
    public static async Task<LinkCheck> CheckAsync(HttpClient http, string url, CancellationToken ct = default)
    {
        try
        {
            using var head = new HttpRequestMessage(HttpMethod.Head, url);
            using var r = await http.SendAsync(head, HttpCompletionOption.ResponseHeadersRead, ct);
            if ((int)r.StatusCode is 405 or 403 or 501)
            {
                using var get = new HttpRequestMessage(HttpMethod.Get, url);
                get.Headers.Range = new RangeHeaderValue(0, 0);
                using var r2 = await http.SendAsync(get, HttpCompletionOption.ResponseHeadersRead, ct);
                return Classify(url, r2);
            }
            return Classify(url, r);
        }
        catch (Exception e) { return new LinkCheck(url, null, null, null, "ERROR: " + e.GetType().Name); }
    }

    private static LinkCheck Classify(string url, HttpResponseMessage r)
    {
        int status = (int)r.StatusCode;
        var type = r.Content.Headers.ContentType?.MediaType;
        long? len = r.Content.Headers.ContentRange?.Length ?? r.Content.Headers.ContentLength;
        string verdict = status is >= 200 and < 300
            ? (type is not null && (type.StartsWith("audio/") || type is "application/octet-stream" or "video/mp4" or "application/ogg")
                ? "OK" : $"BAD_CONTENT_TYPE ({type})")
            : $"HTTP_{status}";
        return new LinkCheck(url, status, type, len, verdict);
    }
}
