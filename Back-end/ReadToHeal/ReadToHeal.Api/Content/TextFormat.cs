namespace ReadToHeal.Api.Content;

public static class TextFormat
{
    /// <summary>
    /// "verse": один блок, рядки через \n (на фронті white-space: pre-line); поділу на строфи в джерелі немає.
    /// "prose": абзаци.
    /// </summary>
    public static (string Format, string[] Blocks) Blocks(string cleanedText, string? genre) =>
        TextCleaner.IsVerse(genre)
            ? ("verse", new[] { cleanedText })
            : ("prose", cleanedText.Split("\n\n", StringSplitOptions.RemoveEmptyEntries));
}

public static class ReadingTime
{
    /// <summary>Оцінка: ~180 слів/хв мовчки. Мінімум 1 хв.</summary>
    public static int Minutes(int words, int wordsPerMinute = 180) =>
        Math.Max(1, (int)Math.Ceiling(words / (double)wordsPerMinute));
}
