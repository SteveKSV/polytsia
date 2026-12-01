"""Зводить результати етапу 1 v3 (класичні моделі + трансформери, якщо вже є) в одну таблицю, діаграми і порівняння
«без навчання / з навчанням».      python merge_v3.py
-> results/stage1_v3_all.json, results/stage1_v3_all_test_probs.json, results/stage1_v3_table.csv, results/*.png
"""
import csv, json, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from emo_common import read_jsonl
from metrics import paired_bootstrap

M, PR, ids = {}, {}, None
for f in ["results/stage1_v3_classic.json", "results/stage1_v3_transformers.json"]:
    if not os.path.exists(f): continue
    r = json.load(open(f, encoding="utf-8")); M.update(r["models"])
    p = json.load(open(f.replace(".json", "_test_probs.json"), encoding="utf-8")); PR.update(p["probs"])
    assert ids is None or ids == p["ids"]; ids = p["ids"]; labels = p["labels"]
DATA = "data/ua_litemo_v2.jsonl"
test = {r["id"]: r for r in read_jsonl(DATA) if r["split"] == "test"}; rows = [test[i] for i in ids]


def family(k, v):
    if "family" in v: return {"zs": "3a трансформер без навчання", "zs_thr": "3b трансформер + пороги на dev",
                              "probe": "3c трансформер заморожений + LogReg", "ft": "3d трансформер донавчений"}[v["mode"]]
    return v["group"]


COLS = [("macro_f1", "multilabel"), ("micro_f1", "multilabel"), ("weighted_f1", "multilabel"), ("samples_f1", "multilabel"),
        ("macro_precision", "multilabel"), ("macro_recall", "multilabel"), ("hamming_loss", "multilabel"), ("subset_accuracy", "multilabel"),
        ("jaccard_samples", "multilabel"), ("roc_auc_macro", "multilabel"), ("pr_auc_macro", "multilabel"), ("lrap", "multilabel"),
        ("coverage_error", "multilabel"), ("ranking_loss", "multilabel"), ("log_loss", "multilabel"),
        ("accuracy", "primary"), ("balanced_accuracy", "primary"), ("macro_f1", "primary"), ("top3_accuracy", "primary"),
        ("mcc", "primary"), ("cohen_kappa", "primary")]
order = sorted(M, key=lambda k: (family(k, M[k]), -M[k]["multilabel"]["macro_f1"]))
with open("results/stage1_v3_table.csv", "w", newline="", encoding="utf-8") as fo:
    w = csv.writer(fo)
    w.writerow(["model", "title", "group", "trained", "macroF1_CI_low", "macroF1_CI_high"] + [f"{g}.{c}" for c, g in COLS] +
               ["BRUK.macro_f1", "ELTeC.macro_f1", "seed_mean", "seed_std"])
    for k in order:
        v = M[k]
        w.writerow([k, v["title"], family(k, v), v["trained"], *[round(x, 3) for x in v["macro_f1_ci95"]]] +
                   [round(v[g][c], 4) for c, g in COLS] +
                   [round(v["by_source"].get("bruk", {}).get("macro_f1", np.nan), 3), round(v["by_source"].get("eltec", {}).get("macro_f1", np.nan), 3),
                    v.get("seed_mean", ""), v.get("seed_std", "")])

best = max(M, key=lambda k: M[k]["multilabel"]["macro_f1"])
cmp = {k: paired_bootstrap(rows, np.array(PR[k]), np.array(PR[best])) for k in M if k != best}
json.dump({"models": M, "best": best, "paired_vs_best": cmp}, open("results/stage1_v3_all.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"ids": ids, "labels": labels, "probs": PR}, open("results/stage1_v3_all_test_probs.json", "w", encoding="utf-8"))

# ---- діаграма 1: macro-F1 з 95 % ДІ ----
COL = {"0a": "#9aa0a6", "0b": "#c4a35a", "1 ": "#4c78a8", "2 ": "#72b7b2", "3a": "#e45756", "3b": "#f58518", "3c": "#b279a2", "3d": "#54a24b"}
fig, ax = plt.subplots(figsize=(11, 0.32 * len(order) + 1.5))
for i, k in enumerate(order[::-1]):
    v = M[k]; f = family(k, v); c = COL.get(f[:2], "#888"); mf = v["multilabel"]["macro_f1"]; lo, hi = v["macro_f1_ci95"]
    ax.barh(i, mf, color=c); ax.errorbar(mf, i, xerr=[[mf - lo], [hi - mf]], color="#333", capsize=2, lw=1)
    ax.text(hi + 0.01, i, f"{mf:.3f}", va="center", fontsize=8)
ax.set_yticks(range(len(order))); ax.set_yticklabels([M[k]["title"][:80] for k in order[::-1]], fontsize=8)
ax.set_xlabel("macro-F1 на тесті (140 фрагментів), 95 % ДІ"); ax.set_xlim(0, 1); ax.spines[["top", "right"]].set_visible(False)
from matplotlib.patches import Patch
fams = sorted({family(k, M[k]) for k in M}); ax.legend([Patch(color=COL.get(f[:2], "#888")) for f in fams], fams, fontsize=8, loc="center right", frameon=False)
plt.tight_layout(); plt.savefig("results/stage1_v3_macro_f1.png", dpi=160); plt.close()

# ---- діаграма 2: без навчання vs з навчанням (пари) ----
pairs = [("lexicon_rule", "lexicon_tuned", "lexicon_logreg", "Словник")]
for k in ["tabularisai", "ukr_detect", "mbert", "xlmr"]:
    pairs.append((f"{k}_zs", f"{k}_probe", f"{k}_ft", k))
pairs.append(("nli_zs", "nli_zs_thr", None, "NLI"))
pairs = [p for p in pairs if any(x in M for x in p[:3] if x)]
if pairs:
    fig, ax = plt.subplots(figsize=(8, 3.6)); wd = 0.26
    for i, (a, b, c, name) in enumerate(pairs):
        for j, (k, lab, col) in enumerate([(a, "без навчання", "#9aa0a6"), (b, "часткове (пороги / заморожена модель)", "#f58518"), (c, "повне навчання", "#54a24b")]):
            if k and k in M:
                mf = M[k]["multilabel"]["macro_f1"]; ax.bar(i + (j - 1) * wd, mf, wd, color=col, label=lab if i == 0 or not ax.get_legend_handles_labels()[1].count(lab) else None)
                ax.text(i + (j - 1) * wd, mf + 0.01, f"{mf:.2f}", ha="center", fontsize=7)
    ax.set_xticks(range(len(pairs))); ax.set_xticklabels([p[3] for p in pairs], fontsize=9); ax.set_ylabel("macro-F1 (test)")
    h, l = ax.get_legend_handles_labels(); d = dict(zip(l, h)); ax.legend(d.values(), d.keys(), frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False); plt.tight_layout(); plt.savefig("results/stage1_v3_train_vs_notrain.png", dpi=160); plt.close()
print("найкраща:", best, round(M[best]["multilabel"]["macro_f1"], 3))
for k in order:
    v = M[k]; m = v["multilabel"]; p = v["primary"]
    print(f"{k:16s} {family(k, v)[:26]:26s} mF1 {m['macro_f1']:.3f} miF1 {m['micro_f1']:.3f} sF1 {m['samples_f1']:.3f} HL {m['hamming_loss']:.3f} "
          f"AUC {m['roc_auc_macro']:.3f} PR {m['pr_auc_macro']:.3f} LRAP {m['lrap']:.3f} | acc {p['accuracy']:.3f} top3 {p['top3_accuracy']:.3f} κ {p['cohen_kappa']:.3f}"
          + (f" | Δ {cmp[k]['delta']:+.3f} p={cmp[k]['p_one_sided']:.3f}" if k in cmp else " | BEST"))
