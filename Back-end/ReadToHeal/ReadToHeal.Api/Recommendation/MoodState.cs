namespace ReadToHeal.Api.Recommendation;

/// <summary>Чотири повзунки з фронтенду, кожен 0..10.</summary>
public readonly record struct MoodState(int Anxiety, int Sadness, int Fatigue, int Energy)
{
    public int Get(string slider) => slider.ToLowerInvariant() switch
    {
        "anxiety" => Anxiety,
        "sadness" => Sadness,
        "fatigue" => Fatigue,
        "energy" => Energy,
        _ => throw new ArgumentException($"Unknown slider '{slider}'")
    };
}
