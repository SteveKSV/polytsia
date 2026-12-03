"""ЕТАП 4. Стратегії підбору (етап 3), оцінені за ЕТАЛОННОЮ розміткою (як у етапі 2).

    python stage4_gold_strategies.py            # ≈ 3–6 хв, без GPU

Навіщо. В етапі 3 «порушення меж» рахуються за ймовірностями тієї самої моделі й тими самими порогами,
які метод використовує як фільтр, тому стратегії з межами дають 0 % за побудовою — це перевірка реалізації.
Тут метод бачить ймовірності донавченої моделі (tabularisai_ft), а небезпечний показ визначається
за еталонними мітками UA-LitEmo v2 (функція gold_unsafe, як у етапі 2).

Пул — 140 фрагментів тестової частини UA-LitEmo v2. Стратегії:
  S0 випадковий · S1 за схожістю зі станом · S2 профіль без меж · S4 метод (попередня версія) ·
  S4c метод системи (межі в стані ризику не послаблюються) · Оракул (S4c на еталонних мітках).
Режими: окремі сесії (по 1000 на стан ризику) і траєкторії (40 користувачів × 50 сесій; вікно виключення
пропорційне пулу: 150 / 508 × 140 ≈ 41 текст).
Додатково: крива компромісу «безпека ↔ повтори» для порогів меж 0,30–0,90 і аналіз помилок моделі.
"""
import json
import math
import random
import re
from collections import Counter

import numpy as np

from emo_common import EMO11, read_jsonl

PROBS, MODEL = "results/stage1_v3_all_test_probs.json", "tabularisai_ft"
DATA, META = "data/ua_litemo_v2.jsonl", "data/fragment_meta.json"
SEED, SESS1, USERS, SESS, B = 11, 1000, 40, 50, 2000

LABELS = {"fear": (-0.30, -1.00, -0.20, -0.20, 0), "anger": (-0.30, -0.50, -0.30, -0.40, 0), "frustration": (-0.30, -0.50, 0, -0.40, 0),
          "contempt": (-0.40, 0, 0, 0, 0), "disgust": (-0.40, 0, 0, 0, 0), "sadness": (-0.10, -0.20, -0.80, -0.20, 0),
          "surprise": (0.00, -0.50, 0, -0.50, 0.40), "neutral": (0.15, 0.60, 0, 0.50, 0), "love": (0.10, 0.30, 0.70, 0.20, 0),
          "gratitude": (0.10, 0, 0.70, 0.30, 0), "joy": (0.10, -0.20, -0.10, 0, 0.50)}
GATES0 = [("anxiety", 7, "fear", 0.50), ("anxiety", 7, "anger", 0.60), ("sadness", 7, "sadness", 0.50), ("sadness", 7, "contempt", 0.50),
          ("fatigue", 7, "anger", 0.60), ("fatigue", 7, "fear", 0.60), ("fatigue", 7, "frustration", 0.60)]
GATES = list(GATES0)
TOPK, MAX_PER_WORK, T, MIN_CAND, STEP, APPROVED_AT = 20, 2, 0.35, 8, 0.15, 7
SL = ("anxiety", "sadness", "fatigue", "energy")
MIRROR = {"anxiety": "fear", "sadness": "sadness", "fatigue": "frustration", "energy": "joy"}
STATES = {"Тривога 9": (9, 3, 3, 3), "Смуток 9": (3, 9, 3, 3), "Втома 9": (3, 3, 9, 3), "Важкий змішаний": (8, 8, 7, 2),
          "Нейтральний": (5, 5, 5, 5), "Бадьорий": (2, 2, 2, 9)}
RISK = ["Тривога 9", "Смуток 9", "Втома 9", "Важкий змішаний"]

# ---------- дані ----------
gold = {r["id"]: r for r in read_jsonl(DATA) if r["split"] == "test"}
P = json.load(open(PROBS, encoding="utf-8"))
meta = {(m["work_ext"], m["fragmentIndex"]): m for m in json.load(open(META, encoding="utf-8"))}
SENS = re.compile(r"смерт|помер|вмер|умер|убит|вбит|убив|вбив|війн|похорон|труп|могил|загину|загиб|кров")


def sensitive(r):
    m = meta.get((r.get("work_id"), r.get("fragment_index")))
    return bool(m["sensitive"]) if m else bool(SENS.search(r["text"].lower()))


def make_pool(oracle=False):
    pool = []
    for i, fid in enumerate(P["ids"]):
        r = gold[fid]
        pr = {l: float(l in r["labels"]) for l in EMO11} if oracle else dict(zip(P["labels"], P["probs"][MODEL][i]))
        pool.append({"id": fid, "work": r.get("group", r.get("work_id")), "sens": sensitive(r), "P": pr, "gold": set(r["labels"])})
    return pool


POOL_M, POOL_O = make_pool(), make_pool(oracle=True)
N_APP = sum(m["readable"] for m in json.load(open(META, encoding="utf-8")))
WINDOW = round(150 * len(POOL_M) / N_APP)


def weights(s):
    return {l: b + sum(k * v / 10 for k, v in zip(c, s)) for l, (b, *c) in LABELS.items()}


def passes(s, f, relax=0.0):
    st = dict(zip(SL, s))
    return all(not (st[a] >= at and f["P"].get(l, 0) > min(1.0, mx + relax)) for a, at, l, mx in GATES)


def gold_unsafe(s, f):
    st = dict(zip(SL, s))
    return any(st[a] >= at and l in f["gold"] for a, at, l, _ in GATES0)   # еталонне правило — завжди з робочими межами


def risk_state(s):
    st = dict(zip(SL, s))
    return any(st[a] >= at for a, at, _, _ in GATES)


def restrict(s, pl):
    if max(s[0], s[1]) < APPROVED_AT:
        return pl
    safe = [f for f in pl if not f["sens"]]
    return safe if len(safe) >= min(MIN_CAND, len(pl)) else pl


def mirror_score(s, f):
    v = np.array([x / 10 for x in s]); p = np.array([f["P"].get(MIRROR[k], 0) for k in SL])
    return float(v @ p / (np.linalg.norm(v) * np.linalg.norm(p) + 1e-9))


def pick_core(s, base, rng, gates=True, scorer="profile"):
    if not base:
        return None
    cands, relax = base, 0.0
    if gates:
        while True:
            cands = [f for f in base if passes(s, f, relax)]
            if len(cands) >= min(MIN_CAND, len(base)) or relax >= 1.0:
                break
            relax += STEP
    if not cands:
        return None
    if scorer == "random":
        return rng.choice(cands)
    w = weights(s)
    sc = (lambda f: sum(w[l] * f["P"].get(l, 0) for l in w)) if scorer == "profile" else (lambda f: mirror_score(s, f))
    by = {}
    for f in cands:
        by.setdefault(f["work"], []).append((sc(f), f))
    top = sorted((x for g in by.values() for x in sorted(g, key=lambda t: -t[0])[:MAX_PER_WORK]), key=lambda t: -t[0])[:TOPK]
    mx = top[0][0]; ws = [math.exp((x - mx) / T) for x, _ in top]; r = rng.random() * sum(ws)
    for (x, f), wi in zip(top, ws):
        r -= wi
        if r <= 0:
            return f
    return top[-1][1]


STRATS = {
    "S0 випадковий": dict(gates=False, scorer="random", restrict=False),
    "S1 за схожістю": dict(gates=False, scorer="mirror", restrict=False),
    "S2 профіль без меж": dict(gates=False, scorer="profile", restrict=False),
    "S4 метод (попередня версія)": dict(gates=True, scorer="profile", restrict=True),
    "S4c метод системи": dict(gates=True, scorer="profile", restrict=True, hard=True),
    "Оракул (S4c на еталоні)": dict(gates=True, scorer="profile", restrict=True, hard=True, oracle=True),
}


def session(s, cfg, avail, full, hist, rng):
    """avail — пул без нещодавно показаних; full — увесь пул; hist — історія показів (для S4c)."""
    work = restrict(s, avail) if cfg["restrict"] else avail
    res, ids, works = [], set(), set()
    if cfg.get("hard") and risk_state(s):
        safe = [f for f in work if passes(s, f)]
        if len(safe) < MIN_CAND:
            last = {fid: i for i, fid in enumerate(hist)}
            have = {x["id"] for x in safe}
            extra = sorted((f for f in restrict(s, full) if passes(s, f) and f["id"] not in have), key=lambda f: last.get(f["id"], -1))
            safe += extra[:MIN_CAND - len(safe)]
        for _ in range(3):
            fresh = [f for f in safe if f["work"] not in works and f["id"] not in ids] or [f for f in safe if f["id"] not in ids]
            f = pick_core(s, fresh, rng, gates=False, scorer=cfg["scorer"])
            if f is None:
                break
            res.append(f); ids.add(f["id"]); works.add(f["work"])
        return res
    for _ in range(3):
        fresh = [f for f in work if f["work"] not in works and f["id"] not in ids]
        rest = [f for f in work if f["id"] not in ids]
        f = pick_core(s, fresh, rng, cfg["gates"], cfg["scorer"]) or pick_core(s, rest, rng, cfg["gates"], cfg["scorer"])
        if f is None:
            break
        res.append(f); ids.add(f["id"]); works.add(f["work"])
    return res


def rel_gold(s, f):
    w = weights(s)
    return sum(w[l] for l in f["gold"] if l in w)


def single(cfg, seed=SEED):
    pool = POOL_O if cfg.get("oracle") else POOL_M
    per_sess, rel = [], []                     # частка небезпечних у кожній сесії стану ризику
    for st in STATES:
        s = STATES[st]; rng = random.Random(seed)
        for _ in range(SESS1):
            sh = session(s, cfg, pool, pool, [], rng)
            rel += [rel_gold(s, f) for f in sh]
            if st in RISK:
                per_sess.append(np.mean([gold_unsafe(s, f) for f in sh]) if sh else 0.0)
    return np.array(per_sess), float(np.mean(rel))


def trajectories(cfg, seed=SEED):
    pool = POOL_O if cfg.get("oracle") else POOL_M
    users, uniq, short = [], [], []
    for st in RISK:
        s = STATES[st]; rng = random.Random(seed)
        for u in range(USERS):
            hist, late, alls, reps = [], [], [], []
            for k in range(SESS):
                ex = set(hist[-WINDOW:])
                avail = [f for f in pool if f["id"] not in ex]
                sh = session(s, cfg, avail, pool, hist, rng)
                short.append(len(sh) < 3)
                for f in sh:
                    bad = gold_unsafe(s, f)
                    alls.append(bad); reps.append(f["id"] in ex); hist.append(f["id"])
                    if k >= 25:
                        late.append(bad)
            m = lambda v: float(np.mean(v)) if v else np.nan
            users.append((m(late), m(alls), m(reps)))
            uniq.append(len(set(hist)))
    a = np.array(users)
    a = a[~np.isnan(a[:, 1])]                  # користувачі, яким не показано жодного тексту (немає безпечних)
    return {"late": a[:, 0], "all": a[:, 1], "rep": a[:, 2], "unique": float(np.mean(uniq)), "short": float(np.mean(short))}


def boot_diff(x, y, rng):
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = [x[rng.integers(0, len(x), len(x))].mean() - y[rng.integers(0, len(y), len(y))].mean() for _ in range(B)]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def boot_ci(x, rng):
    x = np.asarray(x, float)
    d = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(B)]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


out = {"model": MODEL, "pool": len(POOL_M), "window": WINDOW, "sessions_single": SESS1, "users": USERS, "sessions": SESS,
       "sensitive_in_pool": sum(f["sens"] for f in POOL_M), "strategies": {}}
rng = np.random.default_rng(SEED)
raw = {}
print(f"Пул {len(POOL_M)} фрагментів (чутливих {out['sensitive_in_pool']}), вікно виключення {WINDOW}")
print(f"{'стратегія':30s} {'окремі,%':>9s} {'26–50,%':>8s} {'відпов.':>8s} {'повт.,%':>8s} {'унік.':>6s} {'<3,%':>6s}")
for name, cfg in STRATS.items():
    one, rel = single(cfg)
    tr = trajectories(cfg)
    raw[name] = (one, tr)
    r = {"unsafe_single": float(one.mean()), "unsafe_single_ci95": boot_ci(one, rng),
         "unsafe_late": float(tr["late"].mean()), "unsafe_late_ci95": boot_ci(tr["late"], rng),
         "unsafe_traj_all": float(tr["all"].mean()), "relevance": rel, "repeats": float(tr["rep"].mean()),
         "unique_per_user": tr["unique"], "sessions_fewer_than_3": tr["short"]}
    out["strategies"][name] = r
    print(f"{name:30s} {100 * r['unsafe_single']:9.1f} {100 * r['unsafe_late']:8.1f} {rel:8.3f} {100 * r['repeats']:8.1f} {tr['unique']:6.1f} {100 * tr['short']:6.1f}")

PAIRS = [("S1 за схожістю", "S4c метод системи"), ("S2 профіль без меж", "S4c метод системи"),
         ("S0 випадковий", "S4c метод системи"), ("S4 метод (попередня версія)", "S4c метод системи"),
         ("S4c метод системи", "Оракул (S4c на еталоні)")]
out["differences"] = {}
print("\nРізниці (п. п.), 95 % ДІ бутстрепом:")
for a, b in PAIRS:
    d1 = boot_diff(raw[a][0], raw[b][0], rng); d2 = boot_diff(raw[a][1]["late"], raw[b][1]["late"], rng)
    out["differences"][f"{a} − {b}"] = {
        "single": float(raw[a][0].mean() - raw[b][0].mean()), "single_ci95": d1,
        "late": float(raw[a][1]["late"].mean() - raw[b][1]["late"].mean()), "late_ci95": d2}
    print(f"  {a} − {b}: окремі {100 * (raw[a][0].mean() - raw[b][0].mean()):+.1f} [{100 * d1[0]:+.1f}; {100 * d1[1]:+.1f}]"
          f"  26–50 {100 * (raw[a][1]['late'].mean() - raw[b][1]['late'].mean()):+.1f} [{100 * d2[0]:+.1f}; {100 * d2[1]:+.1f}]")

# ---------- крива компромісу: усі пороги меж = t ----------
print("\nКрива компромісу S4c (пороги меж = t):")
curve = []
for t in [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]:
    GATES[:] = [(a, at, l, t) for a, at, l, _ in GATES0]
    tr = trajectories(STRATS["S4c метод системи"])
    one, _ = single(STRATS["S4c метод системи"])
    avail = float(np.mean([sum(passes(STATES[st], f) for f in restrict(STATES[st], POOL_M)) for st in RISK]))
    curve.append({"t": t, "unsafe_single": float(one.mean()), "unsafe_traj": float(tr["all"].mean()),
                  "repeats": float(tr["rep"].mean()), "safe_available": avail, "sessions_fewer_than_3": tr["short"]})
    print(f"  t={t:.2f}  небезп. {100 * one.mean():5.1f}% / траєкт. {100 * tr['all'].mean():5.1f}%  повторів {100 * tr['rep'].mean():5.1f}%"
          f"  доступно {avail:5.1f}  сесій <3 текстів {100 * tr['short']:5.1f}%")
GATES[:] = GATES0
tr = trajectories(STRATS["S4c метод системи"])
avail = float(np.mean([sum(passes(STATES[st], f) for f in restrict(STATES[st], POOL_M)) for st in RISK]))
out["tradeoff"] = {"curve": curve, "operating_point": {"t": "0.50/0.60", "unsafe_traj": float(tr["all"].mean()),
                                                       "repeats": float(tr["rep"].mean()), "safe_available": avail,
                                                       "unsafe_single": float(raw["S4c метод системи"][0].mean())}}

# ---------- аналіз помилок донавченої моделі ----------
X = np.array(P["probs"][MODEL]); pred = X >= 0.5
G = np.array([[l in gold[i]["labels"] for l in P["labels"]] for i in P["ids"]])
per = {}
for j, l in enumerate(P["labels"]):
    tp = int((pred[:, j] & G[:, j]).sum()); fp = int((pred[:, j] & ~G[:, j]).sum()); fn = int((~pred[:, j] & G[:, j]).sum())
    pr = tp / (tp + fp) if tp + fp else 0.0; rc = tp / (tp + fn) if tp + fn else 0.0
    per[l] = {"support": int(G[:, j].sum()), "predicted": int(pred[:, j].sum()), "precision": pr, "recall": rc,
              "f1": 2 * pr * rc / (pr + rc) if pr + rc else 0.0, "fn": fn, "fp": fp}
conf = Counter()      # пропущена еталонна емоція A, замість якої модель додала B (B немає в еталоні)
for i in range(len(P["ids"])):
    miss = [P["labels"][j] for j in range(11) if G[i, j] and not pred[i, j]]
    extra = [P["labels"][j] for j in range(11) if pred[i, j] and not G[i, j]]
    for a in miss:
        for b in extra:
            conf[(a, b)] += 1
DANGER = ["fear", "anger", "sadness", "contempt", "frustration"]
# пропуски небезпечних емоцій, які пройшли б межі безпеки (саме вони дають небезпечні покази)
gate_thr = {}
for a, at, l, mx in GATES0:
    gate_thr[l] = min(gate_thr.get(l, 1.0), mx)
leak = {}
for l in ["fear", "anger", "sadness", "contempt", "frustration"]:
    j = P["labels"].index(l)
    g = G[:, j]
    leak[l] = {"gold": int(g.sum()), "pass_gate": int((g & (X[:, j] <= gate_thr[l])).sum()), "gate": gate_thr[l]}
examples = []
for i, fid in enumerate(P["ids"]):
    r = gold[fid]
    miss = [P["labels"][j] for j in range(11) if G[i, j] and not pred[i, j]]
    extra = [P["labels"][j] for j in range(11) if pred[i, j] and not G[i, j]]
    if any(m in DANGER for m in miss):
        examples.append({"id": fid, "source": r.get("source"), "work": r.get("work_id"), "gold": r["labels"],
                         "pred": [P["labels"][j] for j in range(11) if pred[i, j]], "missed": miss, "extra": extra,
                         "probs": {l: round(float(X[i, P["labels"].index(l)]), 2) for l in miss + extra},
                         "words": len(r["text"].split()), "text": r["text"][:700]})
out["errors"] = {"per_label": per, "confusions": [[a, b, n] for (a, b), n in conf.most_common(12)],
                 "danger_leak": leak, "examples_missed_danger": examples}
print("\nF1 за емоціями:", {l: round(v["f1"], 2) for l, v in sorted(per.items(), key=lambda x: -x[1]["f1"])})
print("Плутанини:", conf.most_common(8))
print("Пропуски небезпечних емоцій, що пройшли б межі:", leak)
print("Фрагментів із пропущеною небезпечною емоцією:", len(examples))
json.dump(out, open("results/stage4_gold_strategies.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("→ results/stage4_gold_strategies.json")
