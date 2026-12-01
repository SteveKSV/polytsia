"""Розподіл набору даних UA-LitEmo v2 за емоціями.      python plot_datasets.py  ->  results/datasets/*.png, *.csv

  labels_distribution.png   скільки фрагментів має кожну емоцію (фрагмент може мати кілька емоцій, тому сума > 649)
  primary_distribution.png  скільки фрагментів має кожну емоцію головною (сума = 649)
  label_distribution.csv    ті самі числа таблицею
  app_labels_distribution.png / app_top_distribution.png / app_label_distribution.csv
                            те саме для корпусу «Полиці» — це прогноз донавченої моделі, не ручна розмітка:
                            емоція є, якщо відкалібрована ймовірність ≥ 0,5; головна — найімовірніша
"""
import sys
import csv, json, os
from collections import Counter
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

UA = {"anger": "гнів", "contempt": "презирство", "disgust": "огида", "fear": "страх", "frustration": "розчарування",
      "gratitude": "вдячність", "joy": "радість", "love": "любов", "neutral": "нейтрально", "sadness": "смуток", "surprise": "здивування"}
BAR, INK, INK2, GRID = "#257de0", "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 11, "axes.edgecolor": INK2, "xtick.color": INK, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False})

DATA = "data/ua_litemo_v2.jsonl"
OUT = "results/datasets"; os.makedirs(OUT, exist_ok=True)
D = [json.loads(l) for l in open(DATA, encoding="utf-8")]
labels = Counter(l for r in D for l in r["labels"])
primary = Counter(r["primary"] for r in D)


def bar_chart(counts, title, ylabel, path, note=None):
    items = sorted(UA, key=lambda l: -counts.get(l, 0))
    vals = [counts.get(l, 0) for l in items]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    bars = ax.bar(range(len(items)), vals, width=0.7, color=BAR)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v + max(vals) * 0.01, str(v), ha="center", va="bottom", fontsize=10, color=INK)
    ax.set_xticks(range(len(items))); ax.set_xticklabels([UA[l] for l in items], rotation=30, ha="right")
    ax.set_ylabel(ylabel); ax.set_xlabel("Емоція")
    ax.yaxis.grid(True, color=GRID, lw=0.8); ax.set_axisbelow(True)
    ax.set_title(title, fontsize=13, fontweight="bold", color=INK)
    if note:
        fig.text(0.01, 0.01, note, fontsize=9, color=INK2)
    fig.tight_layout(rect=(0, 0.03 if note else 0, 1, 1)); fig.savefig(path, dpi=200); plt.close(fig); print("  ", path)


bar_chart(labels, f"Розподіл емоцій у наборі UA-LitEmo v2 ({len(D)} фрагментів)", "Кількість фрагментів з емоцією",
          f"{OUT}/labels_distribution.png")
bar_chart(primary, f"Розподіл головних емоцій у наборі UA-LitEmo v2 ({len(D)} фрагментів)", "Кількість фрагментів",
          f"{OUT}/primary_distribution.png")

with open(f"{OUT}/label_distribution.csv", "w", newline="", encoding="utf-8") as fo:
    w = csv.writer(fo); w.writerow(["емоція", "label", "фрагментів з емоцією", "% фрагментів", "головна емоція"])
    for l in sorted(UA, key=lambda l: -labels.get(l, 0)):
        w.writerow([UA[l], l, labels.get(l, 0), round(100 * labels.get(l, 0) / len(D), 1), primary.get(l, 0)])
print("  ", f"{OUT}/label_distribution.csv")

# ---- корпус «Полиці» ----
APP = sys.argv[1] if len(sys.argv) > 1 else "data/analyzed_fragments_tabularisai_ft_v3.jsonl"
if os.path.exists(APP):
    A = [json.loads(l) for l in open(APP, encoding="utf-8") if l.strip()]
    model = A[0]["emotion"].get("model_version", "модель")
    app_labels = Counter(l for r in A for l, p in r["emotion"]["probabilities"].items() if p >= 0.5)
    app_top = Counter(r["emotion"]["emotion"] for r in A)
    note = f"Прогноз моделі {model}, не ручна розмітка."
    bar_chart(app_labels, f"Розподіл емоцій у корпусі «Полиці» ({len(A)} фрагментів)", "Кількість фрагментів з емоцією",
              f"{OUT}/app_labels_distribution.png", note + " Емоція є, якщо ймовірність ≥ 0,5.")
    bar_chart(app_top, f"Розподіл головних емоцій у корпусі «Полиці» ({len(A)} фрагментів)", "Кількість фрагментів",
              f"{OUT}/app_top_distribution.png", note + " Головна — найімовірніша емоція.")
    with open(f"{OUT}/app_label_distribution.csv", "w", newline="", encoding="utf-8") as fo:
        w = csv.writer(fo); w.writerow(["емоція", "label", "фрагментів з емоцією", "% фрагментів", "головна емоція"])
        for l in sorted(UA, key=lambda l: -app_labels.get(l, 0)):
            w.writerow([UA[l], l, app_labels.get(l, 0), round(100 * app_labels.get(l, 0) / len(A), 1), app_top.get(l, 0)])
    print("  ", f"{OUT}/app_label_distribution.csv")
