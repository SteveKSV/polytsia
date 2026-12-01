"""Спільне для експериментів з моделями емоцій: мітки, метрики, пороги, завантаження EmoBench-UA."""
import json
import os
import platform
import time

import numpy as np
import torch

# Схема EmoBench-UA (Ekman + None) — спільний знаменник для порівняння всіх моделей
EMO7 = ["joy", "fear", "anger", "sadness", "disgust", "surprise", "none"]
# 11 емоцій моделі tabularisai, яку використовує «Полиця»
EMO11 = ["anger", "contempt", "disgust", "fear", "frustration", "gratitude", "joy", "love", "neutral", "sadness", "surprise"]
MAP11_TO7 = {"joy": "joy", "fear": "fear", "anger": "anger", "sadness": "sadness",
             "disgust": "disgust", "surprise": "surprise", "neutral": "none"}
UNMAPPED11 = [l for l in EMO11 if l not in MAP11_TO7]          # contempt, frustration, gratitude, love


def device():
    if torch.cuda.is_available():
        return torch.device("cuda")
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def hardware_info():
    info = {"python": platform.python_version(), "platform": platform.platform(), "processor": platform.processor(),
            "torch": torch.__version__, "device": str(device()), "torch_threads": torch.get_num_threads(),
            "cpu_count": os.cpu_count()}
    try:
        import transformers
        info["transformers"] = transformers.__version__
    except Exception:
        pass
    try:
        import psutil
        info["ram_gb"] = round(psutil.virtual_memory().total / 2**30, 1)
    except Exception:
        pass
    if torch.cuda.is_available():
        info["gpu"] = torch.cuda.get_device_name(0)
    return info


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


# ---------------- EmoBench-UA ----------------
def load_emobench(name="ukr-detect/ukr-emotions-binary", limit=None):
    """Повертає {'train': [(text, set(labels))], 'dev': [...], 'test': [...]} у схемі EMO7."""
    from datasets import load_dataset
    if os.path.isdir(name):                         # локальна копія: train.csv / dev.csv / test.csv
        files = {os.path.splitext(f)[0]: os.path.join(name, f) for f in os.listdir(name) if f.endswith(".csv")}
        ds = load_dataset("csv", data_files=files)
    else:
        ds = load_dataset(name)
    print("EmoBench-UA splits:", {k: len(v) for k, v in ds.items()})
    split_map = {}
    for k in ds:
        kl = k.lower()
        split_map["dev" if kl in ("validation", "dev", "valid") else kl] = k
    cols = ds[split_map["train"]].column_names
    print("Колонки:", cols)
    low = {c.lower(): c for c in cols}
    label_cols = {e: low[e] for e in EMO7 if e in low}
    text_col = next((low[c] for c in ("text", "sentence", "tweet", "texts") if c in low), None)
    if text_col is None:
        text_col = next(c for c in cols if isinstance(ds[split_map["train"]][0][c], str) and c not in label_cols.values())
    out = {}
    for s in ("train", "dev", "test"):
        if s not in split_map:
            continue
        rows = []
        for ex in ds[split_map[s]]:
            if label_cols:
                labs = {e for e, c in label_cols.items() if ex[c] in (1, True, "1", 1.0)}
            else:                                   # варіант: одна колонка зі списком міток
                raw = ex.get("labels") or ex.get("label") or []
                labs = {str(x).lower() for x in (raw if isinstance(raw, list) else [raw])}
            if "none" not in label_cols and not labs:
                labs = {"none"}
            if not labs:
                labs = {"none"}
            rows.append((ex[text_col], labs))
        out[s] = rows[:limit] if limit else rows
    if "dev" not in out:                            # якщо dev немає — відрізаємо 10% train
        n = max(1, len(out["train"]) // 10)
        out["dev"], out["train"] = out["train"][:n], out["train"][n:]
    print("Розміри:", {k: len(v) for k, v in out.items()})
    return out


def literary_eval(path):
    """Художні фрагменти (data/literary_100.jsonl) у схемі EMO7: neutral→none; фрагменти лише з
    love/gratitude/contempt/frustration відкидаються (в схемі Екмана для них немає мітки)."""
    rows = []
    for r in read_jsonl(path):
        labs = {MAP11_TO7[l] for l in r["labels"] if l in MAP11_TO7}
        if labs:
            rows.append((r["text"], labs))
    return rows


# ---------------- метрики ----------------
def f1_report(gold, probs, thr, labels=EMO7):
    """gold: list[set]; probs: np.array [n, len(labels)]; thr: dict label->threshold."""
    per = {}
    tp_s = fp_s = fn_s = 0
    for j, l in enumerate(labels):
        pred = probs[:, j] >= thr[l]
        g = np.array([l in s for s in gold])
        tp, fp, fn = int((pred & g).sum()), int((pred & ~g).sum()), int((~pred & g).sum())
        tp_s, fp_s, fn_s = tp_s + tp, fp_s + fp, fn_s + fn
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        per[l] = {"precision": p, "recall": r, "f1": 2 * p * r / (p + r) if p + r else 0.0, "support": int(g.sum())}
    present = [l for l in labels if per[l]["support"] > 0]
    macro = float(np.mean([per[l]["f1"] for l in present])) if present else 0.0
    micro = 2 * tp_s / (2 * tp_s + fp_s + fn_s) if (2 * tp_s + fp_s + fn_s) else 0.0
    return {"macro_f1": macro, "micro_f1": micro, "per_label": per}


def tune_thresholds(gold, probs, labels=EMO7, grid=None):
    """Поріг для кожної мітки, що максимізує F1 на dev (тест при цьому не використовується)."""
    grid = grid if grid is not None else np.round(np.arange(0.05, 0.951, 0.05), 2)
    thr = {}
    for j, l in enumerate(labels):
        g = np.array([l in s for s in gold])
        best, bt = -1, 0.5
        for t in grid:
            pred = probs[:, j] >= t
            tp, fp, fn = (pred & g).sum(), (pred & ~g).sum(), (~pred & g).sum()
            f = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0
            if f > best:
                best, bt = f, float(t)
        thr[l] = bt
    return thr


class Timer:
    def __enter__(self):
        self.t = time.perf_counter()
        return self

    def __exit__(self, *a):
        self.sec = time.perf_counter() - self.t
