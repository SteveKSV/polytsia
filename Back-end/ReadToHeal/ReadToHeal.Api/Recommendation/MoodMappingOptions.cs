namespace ReadToHeal.Api.Recommendation;

/// <summary>Вага мітки = Bias + Σ (коефіцієнт повзунка × значення/10).</summary>
public sealed class LabelRule
{
    public double Bias { get; set; }
    public double Anxiety { get; set; }
    public double Sadness { get; set; }
    public double Fatigue { get; set; }
    public double Energy { get; set; }
}

/// <summary>Жорстке обмеження: якщо повзунок ≥ AtLeast, ймовірність мітки не може перевищувати MaxProbability.</summary>
public sealed class SliderGate
{
    public string Slider { get; set; } = "";
    public int AtLeast { get; set; }
    public string Label { get; set; } = "";
    public double MaxProbability { get; set; }
}

public sealed class MoodMappingOptions
{
    public const string Section = "MoodMapping";

    public Dictionary<string, LabelRule> Labels { get; set; } = new();
    public List<SliderGate> Gates { get; set; } = new();
    public int ResultCount { get; set; } = 3;         // скільки текстів (з музикою) повертати за один запит
    public int TopK { get; set; } = 20;               // з скількох найкращих вибираємо випадково
    public int MaxPerWork { get; set; } = 2;          // макс. фрагментів одного твору серед топ-кандидатів
    public double Temperature { get; set; } = 0.35;   // нижче = детермінованіше
    public int MinCandidates { get; set; } = 8;       // менше — послаблюємо gates
    public double GateRelaxStep { get; set; } = 0.15;
    public int ApprovedOnlyAtLeast { get; set; } = 7; // тривога/смуток ≥ цього → лише Approved (якщо їх достатньо)

    /// <summary>
    /// Стартова евристика для 11 міток вашої моделі roadtoheal-emotion-v1.
    /// Це ГІПОТЕЗА, а не клінічне правило — її треба калібрувати за відгуками користувачів.
    /// Можна повністю перевизначити секцією "MoodMapping" в appsettings.json.
    /// </summary>
    public static MoodMappingOptions Default() => new()
    {
        Labels = new()
        {
            // «важкі» / збуджуючі емоції — не підсилюємо
            ["fear"]        = new() { Bias = -0.30, Anxiety = -1.00, Fatigue = -0.20, Sadness = -0.20 },
            ["anger"]       = new() { Bias = -0.30, Anxiety = -0.50, Fatigue = -0.40, Sadness = -0.30 },
            ["frustration"] = new() { Bias = -0.30, Anxiety = -0.50, Fatigue = -0.40 },
            ["contempt"]    = new() { Bias = -0.40 },
            ["disgust"]     = new() { Bias = -0.40 },
            ["sadness"]     = new() { Bias = -0.10, Sadness = -0.80, Anxiety = -0.20, Fatigue = -0.20 },
            ["surprise"]    = new() { Bias =  0.00, Anxiety = -0.50, Fatigue = -0.50, Energy = 0.40 },
            // «підтримуючі» / спокійні
            ["neutral"]     = new() { Bias =  0.15, Anxiety =  0.60, Fatigue =  0.50 },
            ["love"]        = new() { Bias =  0.10, Sadness =  0.70, Anxiety =  0.30, Fatigue = 0.20 },
            ["gratitude"]   = new() { Bias =  0.10, Sadness =  0.70, Fatigue =  0.30 },
            ["joy"]         = new() { Bias =  0.10, Energy =  0.50, Anxiety = -0.20, Sadness = -0.10 },
        },
        Gates = new()
        {
            new() { Slider = "anxiety", AtLeast = 7, Label = "fear",        MaxProbability = 0.50 },
            new() { Slider = "anxiety", AtLeast = 7, Label = "anger",       MaxProbability = 0.60 },
            new() { Slider = "sadness", AtLeast = 7, Label = "sadness",     MaxProbability = 0.50 },
            new() { Slider = "sadness", AtLeast = 7, Label = "contempt",    MaxProbability = 0.50 },
            new() { Slider = "fatigue", AtLeast = 7, Label = "anger",       MaxProbability = 0.60 },
            new() { Slider = "fatigue", AtLeast = 7, Label = "fear",        MaxProbability = 0.60 },
            new() { Slider = "fatigue", AtLeast = 7, Label = "frustration", MaxProbability = 0.60 },
        }
    };
}
