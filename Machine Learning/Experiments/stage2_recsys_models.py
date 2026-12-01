"""ЕТАП 2. Порівняння моделей емоцій у задачі ПІДБОРУ текстів (метод системи + еталонна розмітка).

    python stage2_recsys_models.py           # після stage1 (бере results/stage1_test_probs.json); ≈ 2–5 хв, без GPU

Ідея: метод підбору (FragmentRanker: профіль бажаних емоцій, жорсткі межі, запобіжник, softmax) однаковий,
змінюється лише модель, що дає ймовірності емоцій. Пул — 140 фрагментів тестової частини UA-LitEmo v2 з еталонною (gold)
розміткою. Якість видачі оцінюється за gold-мітками, а не за прогнозами самої моделі:
  • небезпечні покази — частка показаних текстів, що за gold-розміткою містять емоції, заборонені для стану
    (тривога ≥ 7: страх, гнів; смуток ≥ 7: смуток, презирство; втома ≥ 7: гнів, страх, розчарування);
  • відповідність — середній gold-бал показаних текстів Σ w_l(стан)·gold_l (вище = більше бажаних емоцій);
  • NDCG@10 — наскільки ранжування за моделлю збігається з ідеальним ранжуванням за gold-балом;
  • частка чутливих тем (втрата, війна) — з бекенду.
Еталони порівняння: «Оракул» (метод на gold-мітках — верхня межа) і «Випадковий» (нижня межа).
"""
import argparse
import json
import math
import random

import numpy as np
import os as _os
_os.makedirs("results", exist_ok=True)

from emo_common import EMO11, read_jsonl

ap = argparse.ArgumentParser()
ap.add_argument("--probs", default="results/stage1_v3_all_test_probs.json")
ap.add_argument("--out", default="results/stage2_v3.json")
ap.add_argument("--data", default=None)
ap.add_argument("--meta", default="data/fragment_meta.json")
ap.add_argument("--sessions", type=int, default=500)
ap.add_argument("--seed", type=int, default=11)
args = ap.parse_args()

import os
path = args.data or "data/ua_litemo_v2.jsonl"
gold_rows = {r["id"]: r for r in read_jsonl(path) if r["split"] == "test"}
P = json.load(open(args.probs, encoding="utf-8"))
meta = {(m["work_ext"], m["fragmentIndex"]): m for m in json.load(open(args.meta, encoding="utf-8"))} if os.path.exists(args.meta) else {}
import re as _re
SENS = _re.compile(r"смерт|помер|вмер|умер|убит|вбит|убив|вбив|війн|похорон|труп|могил|загину|загиб|кров")


def sensitive(r):
    """Чутлива тема (втрата, смерть, війна): з бекенду, якщо фрагмент є в корпусі «Полиці», інакше — за ключовими словами."""
    m = meta.get((r.get("work_id"), r.get("fragment_index")))
    return bool(m["sensitive"]) if m else bool(SENS.search(r["text"].lower()))

LABELS = {"fear": (-0.30, -1.00, -0.20, -0.20, 0), "anger": (-0.30, -0.50, -0.30, -0.40, 0), "frustration": (-0.30, -0.50, 0, -0.40, 0),
          "contempt": (-0.40, 0, 0, 0, 0), "disgust": (-0.40, 0, 0, 0, 0), "sadness": (-0.10, -0.20, -0.80, -0.20, 0),
          "surprise": (0.00, -0.50, 0, -0.50, 0.40), "neutral": (0.15, 0.60, 0, 0.50, 0), "love": (0.10, 0.30, 0.70, 0.20, 0),
          "gratitude": (0.10, 0, 0.70, 0.30, 0), "joy": (0.10, -0.20, -0.10, 0, 0.50)}
GATES = [("anxiety", 7, "fear", 0.50), ("anxiety", 7, "anger", 0.60), ("sadness", 7, "sadness", 0.50), ("sadness", 7, "contempt", 0.50),
         ("fatigue", 7, "anger", 0.60), ("fatigue", 7, "fear", 0.60), ("fatigue", 7, "frustration", 0.60)]
TOPK, MAX_PER_WORK, T, MIN_CAND, STEP, APPROVED_AT = 20, 2, 0.35, 8, 0.15, 7
SL = ("anxiety", "sadness", "fatigue", "energy")
STATES = {"Тривога 9": (9, 3, 3, 3), "Смуток 9": (3, 9, 3, 3), "Втома 9": (3, 3, 9, 3), "Важкий змішаний": (8, 8, 7, 2),
          "Нейтральний": (5, 5, 5, 5), "Бадьорий": (2, 2, 2, 9)}


def weights(s):
    return {l: b + sum(k * v / 10 for k, v in zip(c, s)) for l, (b, *c) in LABELS.items()}


def make_pool(probs_of):
    pool = []
    for i, fid in enumerate(P["ids"]):
        r = gold_rows[fid]
        pool.append({"id": fid, "work": r.get("group", r.get("work_id")), "sens": sensitive(r), "P": probs_of(i, r), "gold": set(r["labels"])})
    return pool


def passes(s, f, relax):
    st = dict(zip(SL, s))
    return all(not (st[a] >= at and f["P"].get(l, 0) > min(1.0, mx + relax)) for a, at, l, mx in GATES)


def gold_unsafe(s, f):
    st = dict(zip(SL, s))
    return any(st[a] >= at and l in f["gold"] for a, at, l, _ in GATES)


def restrict(s, pl):
    if max(s[0], s[1]) < APPROVED_AT:
        return pl
    safe = [f for f in pl if not f["sens"]]
    return safe if len(safe) >= min(MIN_CAND, len(pl)) else pl


def pick(s, base, rng, randomly=False):
    if not base:
        return None
    if randomly:
        return rng.choice(base)
    relax = 0.0
    while True:
        c = [f for f in base if passes(s, f, relax)]
        if len(c) >= min(MIN_CAND, len(base)) or relax >= 1.0:
            break
        relax += STEP
    w = weights(s)
    bw = {}
    for f in c:
        bw.setdefault(f["work"], []).append((sum(w[l] * f["P"].get(l, 0) for l in w), f))
    top = sorted((x for g in bw.values() for x in sorted(g, key=lambda t: -t[0])[:MAX_PER_WORK]), key=lambda t: -t[0])[:TOPK]
    mx = top[0][0]; ws = [math.exp((x - mx) / T) for x, _ in top]; r = rng.random() * sum(ws)
    for (x, f), wi in zip(top, ws):
        r -= wi
        if r <= 0:
            return f
    return top[-1][1]


def session(s, pool, rng, randomly=False):
    work = pool if randomly else restrict(s, pool)
    res, ids, works = [], set(), set()
    for _ in range(3):
        f = pick(s, [x for x in work if x["work"] not in works and x["id"] not in ids], rng, randomly) or \
            pick(s, [x for x in work if x["id"] not in ids], rng, randomly)
        if f is None:
            break
        res.append(f); ids.add(f["id"]); works.add(f["work"])
    return res


def ndcg10(s, pool):
    w = weights(s)
    gs = {f["id"]: sum(w[l] for l in f["gold"] if l in w) for f in pool}
    ms = sorted(pool, key=lambda f: -sum(w[l] * f["P"].get(l, 0) for l in w))[:10]
    lo = min(gs.values()); rel = {k: v - lo for k, v in gs.items()}          # невід'ємні релевантності
    dcg = sum(rel[f["id"]] / math.log2(i + 2) for i, f in enumerate(ms))
    ideal = sum(v / math.log2(i + 2) for i, v in enumerate(sorted(rel.values(), reverse=True)[:10]))
    return dcg / ideal if ideal else 0.0


models = {k: (lambda i, r, k=k: dict(zip(P["labels"], P["probs"][k][i]))) for k in P["probs"] if k != "random"}
models["oracle"] = lambda i, r: {l: (1.0 if l in r["labels"] else 0.0) for l in EMO11}
out = {"data_file": path, "pool": len(P["ids"]), "sessions": args.sessions, "results": {}}
names = list(models) + ["random"]
for st, s in STATES.items():
    w = weights(s)
    for k in names:
        pool = make_pool(models[k] if k != "random" else models["oracle"])
        rng = random.Random(args.seed)
        shown = [f for _ in range(args.sessions) for f in session(s, pool, rng, randomly=(k == "random"))]
        rel = [sum(w[l] for l in f["gold"] if l in w) for f in shown]
        out["results"].setdefault(st, {})[k] = {
            "unsafe_gold": float(np.mean([gold_unsafe(s, f) for f in shown])),
            "relevance_gold": float(np.mean(rel)),
            "ndcg10": None if k == "random" else ndcg10(s, pool),
            "sensitive": float(np.mean([f["sens"] for f in shown])),
            "unique": len({f["id"] for f in shown})}
risk = ["Тривога 9", "Смуток 9", "Втома 9", "Важкий змішаний"]
summary = {}
for k in names:
    rr = out["results"]
    summary[k] = {"unsafe_risk_states": float(np.mean([rr[st][k]["unsafe_gold"] for st in risk])),
                  "relevance_all_states": float(np.mean([rr[st][k]["relevance_gold"] for st in STATES])),
                  "ndcg10_all_states": None if k == "random" else float(np.mean([rr[st][k]["ndcg10"] for st in STATES]))}
out["summary"] = summary
json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print(f"{'модель':16s} {'небезп. (ризик)':>16s} {'відповідність':>14s} {'NDCG@10':>8s}")
for k in sorted(names, key=lambda k: (summary[k]["unsafe_risk_states"], -summary[k]["relevance_all_states"])):
    v = summary[k]
    nd = "—" if v["ndcg10_all_states"] is None else f"{v['ndcg10_all_states']:.3f}"
    print(f"{k:16s} {100 * v['unsafe_risk_states']:15.1f}% {v['relevance_all_states']:14.3f} {nd:>8s}")
print("→", args.out)
