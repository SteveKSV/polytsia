"""Усі метрики, які рахуємо для кожної моделі (не лише macro-F1).

Вхід: gold — список множин міток, primary — список головних емоцій, P — оцінки [n, 11] (0…1, поріг 0,5 після калібрування),
thr — поріг кожної мітки (за замовчуванням 0,5).

A. Багатоміткові (емоція «є/немає» для кожної з 11), за прогнозом «оцінка ≥ поріг»:
   macro/micro/weighted/samples F1, macro/micro precision і recall, Hamming loss, subset accuracy (точний збіг набору),
   Jaccard (samples), частка текстів хоч з однією вгаданою міткою.
B. Ранжувальні (не залежать від порогу): ROC-AUC macro, PR-AUC (average precision) macro, LRAP, coverage error,
   ranking loss, log loss (бінарна крос-ентропія, середня по мітках).
C. Головна емоція (argmax оцінок): accuracy, balanced accuracy, macro-F1, top-3 accuracy, MCC, Cohen's κ.
D. Довірчий інтервал 95 % для macro-F1 (бутстреп по текстах, 1000 повторів).
"""
import numpy as np
from sklearn import metrics as M

EMO11 = ["anger", "contempt", "disgust", "fear", "frustration", "gratitude", "joy", "love", "neutral", "sadness", "surprise"]


def _Y(gold, labels=EMO11):
    return np.array([[1 if l in g else 0 for l in labels] for g in gold])


def multilabel(gold, P, thr=None, labels=EMO11):
    Y = _Y(gold, labels)
    t = np.array([0.5 if thr is None else thr[l] for l in labels])
    Yp = (P >= t).astype(int)
    present = Y.sum(0) > 0                                   # мітки, що є в тесті
    both = present & (Y.sum(0) < len(Y))                     # для AUC потрібні обидва класи
    f1_lab = M.f1_score(Y, Yp, average=None, zero_division=0)
    out = {
        "macro_f1": float(f1_lab[present].mean()),
        "micro_f1": float(M.f1_score(Y, Yp, average="micro", zero_division=0)),
        "weighted_f1": float(M.f1_score(Y, Yp, average="weighted", zero_division=0)),
        "samples_f1": float(M.f1_score(Y, Yp, average="samples", zero_division=0)),
        "macro_precision": float(M.precision_score(Y, Yp, average=None, zero_division=0)[present].mean()),
        "macro_recall": float(M.recall_score(Y, Yp, average=None, zero_division=0)[present].mean()),
        "micro_precision": float(M.precision_score(Y, Yp, average="micro", zero_division=0)),
        "micro_recall": float(M.recall_score(Y, Yp, average="micro", zero_division=0)),
        "hamming_loss": float(M.hamming_loss(Y, Yp)),
        "subset_accuracy": float(M.accuracy_score(Y, Yp)),
        "jaccard_samples": float(M.jaccard_score(Y, Yp, average="samples", zero_division=0)),
        "any_hit_rate": float(np.mean((Y & Yp).sum(1) > 0)),
        "mean_pred_labels": float(Yp.sum(1).mean()),
        "roc_auc_macro": float(np.mean([M.roc_auc_score(Y[:, j], P[:, j]) for j in np.where(both)[0]])),
        "pr_auc_macro": float(np.mean([M.average_precision_score(Y[:, j], P[:, j]) for j in np.where(both)[0]])),
        "lrap": float(M.label_ranking_average_precision_score(Y, P)),
        "coverage_error": float(M.coverage_error(Y, P)),
        "ranking_loss": float(M.label_ranking_loss(Y, P)),
        "log_loss": float(np.mean([M.log_loss(Y[:, j], np.clip(P[:, j], 1e-6, 1 - 1e-6), labels=[0, 1]) for j in range(len(labels))])),
        "per_label": {l: {"f1": float(f1_lab[j]), "support": int(Y[:, j].sum())} for j, l in enumerate(labels)},
    }
    return out


def primary(prim_gold, P, labels=EMO11):
    g = np.array([labels.index(p) for p in prim_gold])
    order = np.argsort(-P, 1); pred = order[:, 0]
    present = sorted(set(g))
    return {
        "accuracy": float(M.accuracy_score(g, pred)),
        "balanced_accuracy": float(M.balanced_accuracy_score(g, pred)),
        "macro_f1": float(M.f1_score(g, pred, labels=present, average="macro", zero_division=0)),
        "top3_accuracy": float(np.mean([g[i] in order[i, :3] for i in range(len(g))])),
        "mcc": float(M.matthews_corrcoef(g, pred)),
        "cohen_kappa": float(M.cohen_kappa_score(g, pred)),
    }


def bootstrap_macro_f1(gold, P, thr=None, labels=EMO11, B=1000, seed=0):
    Y = _Y(gold, labels); t = np.array([0.5 if thr is None else thr[l] for l in labels]); Yp = P >= t
    rng = np.random.default_rng(seed); n = len(Y); vals = []
    for _ in range(B):
        ix = rng.integers(0, n, n); y, q = Y[ix].astype(bool), Yp[ix]
        pres = y.sum(0) > 0
        tp, fp, fn = (y & q).sum(0), (~y & q).sum(0), (y & ~q).sum(0)
        f = np.where(2 * tp + fp + fn > 0, 2 * tp / np.maximum(2 * tp + fp + fn, 1), 1.0)
        vals.append(f[pres].mean())
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def full_report(rows, P, thr=None):
    """rows — записи тесту (labels, primary, src). Повертає всі метрики + окремо для кожного джерела."""
    gold = [set(r["labels"]) for r in rows]; prim = [r["primary"] for r in rows]
    rep = {"multilabel": multilabel(gold, P, thr), "primary": primary(prim, P),
           "macro_f1_ci95": bootstrap_macro_f1(gold, P, thr), "by_source": {}}
    for src in sorted({r["src"] for r in rows}):
        ix = [i for i, r in enumerate(rows) if r["src"] == src]
        g_ = [gold[i] for i in ix]
        ml = multilabel(g_, P[ix], thr)
        rep["by_source"][src] = {"n": len(ix), "macro_f1": ml["macro_f1"], "micro_f1": ml["micro_f1"],
                                 "roc_auc_macro": ml["roc_auc_macro"], "primary_accuracy": primary([prim[i] for i in ix], P[ix])["accuracy"]}
    return rep


def paired_bootstrap(rows, PA, PB, B=2000, seed=1):
    """Різниця macro-F1 (B − A) з 95 % ДІ та одностороннім p (частка повторів, де B ≤ A)."""
    gold = [set(r["labels"]) for r in rows]; Y = _Y(gold).astype(bool)
    rng = np.random.default_rng(seed); n = len(Y); d = []
    def mf(y, q):
        pres = y.sum(0) > 0; tp, fp, fn = (y & q).sum(0), (~y & q).sum(0), (y & ~q).sum(0)
        f = np.where(2 * tp + fp + fn > 0, 2 * tp / np.maximum(2 * tp + fp + fn, 1), 1.0); return f[pres].mean()
    QA, QB = PA >= 0.5, PB >= 0.5
    for _ in range(B):
        ix = rng.integers(0, n, n); d.append(mf(Y[ix], QB[ix]) - mf(Y[ix], QA[ix]))
    d = np.array(d)
    return {"delta": float(mf(Y, QB) - mf(Y, QA)), "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
            "p_one_sided": float(np.mean(d <= 0))}
