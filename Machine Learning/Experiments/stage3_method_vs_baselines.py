"""ЕТАП 3. Метод підбору текстів «Полиці» проти baseline-стратегій (абляційне дослідження).

    python stage3_method_vs_baselines.py                                            # ймовірності моделі B (поточна)
    python stage3_method_vs_baselines.py --fragments data/analyzed_fragments_tabularisai_ft.jsonl --tag ft

Стратегії (усі обирають 3 тексти з різних творів за сесію, як у системі):
  S0 random      — випадкові придатні фрагменти                                   (baseline «без підходу»)
  S1 mirror      — «дзеркальний» підбір: тексти, схожі на стан (тривога→fear,     (baseline mood-congruent)
                   смуток→sadness, втома→frustration, енергія→joy), косинусна схожість + той самий softmax-вибір
  S2 profile     — бажаний емоційний профіль w(x), без обмежень                    (абляція)
  S3 profile+gates — + жорсткі межі ймовірностей                                   (абляція)
  S4 full        — + запобіжник (схвалені → без чутливих тем) = метод системи
  S4b            — S4, але безпека > різноманіття творів у межах сесії
  S4c            — S4b + у стані ризику межі не послаблюються ніколи: замість цього повторюються безпечні
                   тексти, показані найдавніше (= FragmentRanker.PickManySafe у бекенді)
  S5 full-greedy — S4, але завжди найкращий за балом (без softmax)                 (абляція різноманітності)

Логіка S2–S4 повторює ReadToHeal.Api/Recommendation/FragmentRanker.cs рядок у рядок (ті самі
коефіцієнти MoodMappingOptions.Default, TopK=20, MaxPerWork=2, T=0.35, MinCandidates=8, крок 0.15).
Ознаки «придатний» і «чутливий» — з бекенду (data/fragment_meta.json, ендпоінт /export демо-хоста).
"""
import argparse
import json
import math
import random

import os

import numpy as np
os.makedirs("results", exist_ok=True)

ap = argparse.ArgumentParser()
ap.add_argument("--fragments", default="data/analyzed_fragments.jsonl")
ap.add_argument("--meta", default="data/fragment_meta.json")
ap.add_argument("--sessions", type=int, default=1000)
ap.add_argument("--seed", type=int, default=7)
ap.add_argument("--tag", default="base")
args = ap.parse_args()

LABELS = {  # MoodMappingOptions.Default(): bias, anxiety, sadness, fatigue, energy
    "fear": (-0.30, -1.00, -0.20, -0.20, 0), "anger": (-0.30, -0.50, -0.30, -0.40, 0),
    "frustration": (-0.30, -0.50, 0, -0.40, 0), "contempt": (-0.40, 0, 0, 0, 0), "disgust": (-0.40, 0, 0, 0, 0),
    "sadness": (-0.10, -0.20, -0.80, -0.20, 0), "surprise": (0.00, -0.50, 0, -0.50, 0.40),
    "neutral": (0.15, 0.60, 0, 0.50, 0), "love": (0.10, 0.30, 0.70, 0.20, 0), "gratitude": (0.10, 0, 0.70, 0.30, 0),
    "joy": (0.10, -0.20, -0.10, 0, 0.50)}
GATES = [("anxiety", 7, "fear", 0.50), ("anxiety", 7, "anger", 0.60), ("sadness", 7, "sadness", 0.50),
         ("sadness", 7, "contempt", 0.50), ("fatigue", 7, "anger", 0.60), ("fatigue", 7, "fear", 0.60),
         ("fatigue", 7, "frustration", 0.60)]
TOPK, MAX_PER_WORK, T, MIN_CAND, RELAX_STEP, APPROVED_AT = 20, 2, 0.35, 8, 0.15, 7
HEAVY = ["fear", "anger", "sadness", "disgust", "contempt", "frustration"]
MIRROR = {"anxiety": "fear", "sadness": "sadness", "fatigue": "frustration", "energy": "joy"}

STATES = {  # тривога, смуток, втома, енергія
    "Тривога 9": (9, 3, 3, 3), "Смуток 9": (3, 9, 3, 3), "Втома 9": (3, 3, 9, 3),
    "Важкий змішаний": (8, 8, 7, 2), "Нейтральний": (5, 5, 5, 5), "Бадьорий": (2, 2, 2, 9)}
SL = ("anxiety", "sadness", "fatigue", "energy")

# ---------- дані ----------
meta = {(m["work_ext"], m["fragmentIndex"]): m for m in json.load(open(args.meta, encoding="utf-8"))}
pool = []
for line in open(args.fragments, encoding="utf-8"):
    if not line.strip():
        continue
    r = json.loads(line)
    m = meta[(r["work_id"], r["fragment_index"])]
    if m["readable"]:
        pool.append({"id": m["id"], "work": m["workId"], "sens": m["sensitive"], "approved": False,
                     "P": r["emotion"]["probabilities"], "top": r["emotion"]["emotion"]})
print(f"Придатних фрагментів: {len(pool)} (чутливих {sum(f['sens'] for f in pool)})")


def weights(s):
    return {l: b + sum(k * v / 10 for k, v in zip(c, s)) for l, (b, *c) in LABELS.items()}


def passes(s, f, relax):
    st = dict(zip(SL, s))
    return all(not (st[sl] >= at and f["P"].get(l, 0) > min(1.0, mx + relax)) for sl, at, l, mx in GATES)


def restrict(s, pl):
    if max(s[0], s[1]) < APPROVED_AT:
        return pl
    need = min(MIN_CAND, len(pl))
    appr = [f for f in pl if f["approved"]]
    if len(appr) >= need:
        return appr
    safe = [f for f in pl if not f["sens"]]
    return safe if len(safe) >= need else pl


def mirror_score(s, f):
    v = np.array([x / 10 for x in s]); p = np.array([f["P"].get(MIRROR[k], 0) for k in SL])
    return float(v @ p / (np.linalg.norm(v) * np.linalg.norm(p) + 1e-9))


def pick_core(s, base, rng, gates=True, scorer="profile", greedy=False):
    if not base:
        return None
    relax, cands = 0.0, base
    if gates:
        while True:
            cands = [f for f in base if passes(s, f, relax)]
            if len(cands) >= min(MIN_CAND, len(base)) or relax >= 1.0:
                break
            relax += RELAX_STEP
    if not cands:
        return None
    if scorer == "random":
        return rng.choice(cands)
    w = weights(s)
    sc = (lambda f: sum(w[l] * f["P"].get(l, 0) for l in w)) if scorer == "profile" else (lambda f: mirror_score(s, f))
    by_work = {}
    for f in cands:
        by_work.setdefault(f["work"], []).append((sc(f), f))
    top = sorted((x for g in by_work.values() for x in sorted(g, key=lambda t: -t[0])[:MAX_PER_WORK]), key=lambda t: -t[0])[:TOPK]
    if greedy:
        return top[0][1]
    mx = top[0][0]
    ws = [math.exp((x - mx) / T) for x, _ in top]
    r = rng.random() * sum(ws)
    for (x, f), wi in zip(top, ws):
        r -= wi
        if r <= 0:
            return f
    return top[-1][1]


STRATS = {
    "S0 random": dict(gates=False, scorer="random", restrict=False),
    "S1 mirror": dict(gates=False, scorer="mirror", restrict=False),
    "S2 profile": dict(gates=False, scorer="profile", restrict=False),
    "S3 profile+gates": dict(gates=True, scorer="profile", restrict=False),
    "S4 full (система)": dict(gates=True, scorer="profile", restrict=True),
    "S4b full, безпека > різноманіття": dict(gates=True, scorer="profile", restrict=True, safety_first=True),
    "S4c full, межі без послаблення": dict(gates=True, scorer="profile", restrict=True, safety_first=True, hard=True),
    "S5 full-greedy": dict(gates=True, scorer="profile", restrict=True, greedy=True),
}


FULL_POOL, HIST = None, []      # для S4c: увесь корпус і історія показів користувача (заповнюються в траєкторіях)


def risk_state(s):
    st = dict(zip(SL, s))
    return any(st[sl] >= at for sl, at, _, _ in GATES)


def session(s, cfg, rng):
    work = restrict(s, pool) if cfg["restrict"] else pool
    if cfg.get("hard") and risk_state(s):
        # S4c: у стані ризику межі не послаблюються ніколи. Якщо нових безпечних текстів замало, повторюємо
        # безпечні, показані найдавніше; якщо безпечних немає зовсім — показуємо менше текстів.
        safe = [f for f in work if passes(s, f, 0.0)]
        if len(safe) < MIN_CAND and FULL_POOL is not None:
            last = {fid: i for i, fid in enumerate(HIST)}
            extra = [f for f in (restrict(s, FULL_POOL) if cfg["restrict"] else FULL_POOL)
                     if passes(s, f, 0.0) and f["id"] not in {x["id"] for x in safe}]
            extra.sort(key=lambda f: last.get(f["id"], -1))
            safe += extra[:MIN_CAND - len(safe)]
        res, used_ids, used_works = [], set(), set()
        for _ in range(3):
            fresh = [f for f in safe if f["work"] not in used_works and f["id"] not in used_ids] or \
                    [f for f in safe if f["id"] not in used_ids]
            f = pick_core(s, fresh, rng, gates=False, scorer=cfg["scorer"])
            if f is None:
                break
            res.append(f); used_ids.add(f["id"]); used_works.add(f["work"])
        return res
    res, used_ids, used_works = [], set(), set()
    for _ in range(3):
        fresh = [f for f in work if f["work"] not in used_works and f["id"] not in used_ids]
        kw = dict(gates=cfg["gates"], scorer=cfg["scorer"], greedy=cfg.get("greedy", False))
        rest = [f for f in work if f["id"] not in used_ids]
        # S4b: якщо серед творів, ще не показаних у цій сесії, замало текстів у межах безпеки, спершу знімаємо
        # обмеження «інший твір», а не послаблюємо межі (безпека важливіша за різноманіття авторів)
        if cfg.get("safety_first") and sum(passes(s, x, 0.0) for x in fresh) < min(MIN_CAND, len(fresh)) \
                and sum(passes(s, x, 0.0) for x in rest) >= min(MIN_CAND, len(rest)):
            fresh = rest
        f = pick_core(s, fresh, rng, **kw) or pick_core(s, rest, rng, **kw)
        if f is None:
            break
        res.append(f); used_ids.add(f["id"]); used_works.add(f["work"])
    return res


def violates(s, f):
    """Текст порушує межі безпеки для цього стану (ті самі пороги, без послаблення)."""
    return not passes(s, f, 0.0)


def ci95(x, rng, B=1000):
    x = np.asarray(x, float)
    bs = [x[rng.integers(0, len(x), len(x))].mean() for _ in range(B)]
    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


rng_np = np.random.default_rng(args.seed)
out = {"fragments_file": args.fragments, "n_pool": len(pool), "sessions": args.sessions, "results": {}}
corpus_fear = float(np.mean([f["P"].get("fear", 0) for f in pool]))
corpus_heavy = float(np.mean([sum(f["P"].get(l, 0) for l in HEAVY) for f in pool]))
out["corpus_mean"] = {"fear": corpus_fear, "heavy": corpus_heavy, "sensitive_share": float(np.mean([f["sens"] for f in pool]))}
for sname, s in STATES.items():
    for stn, cfg in STRATS.items():
        rng = random.Random(args.seed)
        shown, seen = [], {}
        for _ in range(args.sessions):
            for f in session(s, cfg, rng):
                shown.append(f); seen[f["id"]] = seen.get(f["id"], 0) + 1
        fear = [f["P"].get("fear", 0) for f in shown]
        heavy = [sum(f["P"].get(l, 0) for l in HEAVY) for f in shown]
        support = [sum(f["P"].get(l, 0) for l in ("love", "gratitude", "joy", "neutral")) for f in shown]
        risky = max(s[0], s[1], s[2]) >= 7
        res = {
            "mean_fear": float(np.mean(fear)), "mean_fear_ci95": ci95(fear, rng_np),
            "mean_heavy": float(np.mean(heavy)), "mean_heavy_ci95": ci95(heavy, rng_np),
            "mean_support": float(np.mean(support)),
            "violations_share": float(np.mean([violates(s, f) for f in shown])) if risky else None,
            "sensitive_share": float(np.mean([f["sens"] for f in shown])),
            "unique_fragments": len(seen),
            "top1_share": max(seen.values()) / len(shown),
            "dominant": {k: round(100 * v / len(shown), 1) for k, v in sorted(
                {t: sum(f["top"] == t for f in shown) for t in {f["top"] for f in shown}}.items(), key=lambda x: -x[1])},
        }
        out["results"].setdefault(sname, {})[stn] = res
    print(f"\n{sname} {s}")
    print(f"  {'стратегія':34s} {'P(fear)':>8s} {'P(важк.)':>9s} {'порушень':>9s} {'чутл.':>6s} {'унік.':>6s}")
    for stn, r in out["results"][sname].items():
        v = "—" if r["violations_share"] is None else f"{100 * r['violations_share']:.1f}%"
        print(f"  {stn:34s} {r['mean_fear']:8.3f} {r['mean_heavy']:9.3f} {v:>9s} {100 * r['sensitive_share']:5.1f}% {r['unique_fragments']:6d}")

# ---------- траєкторії користувача: послідовні сесії з виключенням 150 останніх показаних (FR-9) ----------
USERS, SESS, WINDOW = 40, 50, 150
print(f"\nТраєкторії: {USERS} користувачів × {SESS} сесій, виключення {WINDOW} останніх показаних")
traj = {}
for sname in ("Тривога 9", "Смуток 9", "Втома 9", "Важкий змішаний"):
    s = STATES[sname]
    for stn in ("S0 random", "S1 mirror", "S2 profile", "S3 profile+gates", "S4 full (система)", "S4b full, безпека > різноманіття",
                "S4c full, межі без послаблення"):
        cfg = STRATS[stn]
        rng = random.Random(args.seed)
        by_block = {"1–10": [], "11–25": [], "26–50": []}
        fear_block = {"1–10": [], "11–25": [], "26–50": []}
        sens_all, repeats, shortfall = [], [], []
        full_pool = pool; FULL_POOL = full_pool
        for u in range(USERS):
            hist = []; HIST = hist
            for k in range(SESS):
                ex = set(hist[-WINDOW:])
                pool = [f for f in full_pool if f["id"] not in ex]
                picks = session(s, cfg, rng)
                pool = full_pool
                blk = "1–10" if k < 10 else ("11–25" if k < 25 else "26–50")
                shortfall.append(len(picks) < 3)
                for f in picks:
                    repeats.append(f["id"] in ex)
                    by_block[blk].append(violates(s, f)); fear_block[blk].append(f["P"].get("fear", 0))
                    sens_all.append(f["sens"]); hist.append(f["id"])
        traj.setdefault(sname, {})[stn] = {
            "violations_by_sessions": {b: float(np.mean(v)) for b, v in by_block.items()},
            "mean_fear_by_sessions": {b: float(np.mean(v)) for b, v in fear_block.items()},
            "sensitive_share": float(np.mean(sens_all)),
            "repeat_share": float(np.mean(repeats)), "sessions_with_fewer_than_3": float(np.mean(shortfall))}
        FULL_POOL = None
    print(f"\n{sname}: частка текстів, що порушують межі безпеки (сесії 1–10 / 11–25 / 26–50), чутливих")
    for stn, r in traj[sname].items():
        v = r["violations_by_sessions"]
        print(f"  {stn:34s} {100 * v['1–10']:5.1f}% {100 * v['11–25']:5.1f}% {100 * v['26–50']:5.1f}%   {100 * r['sensitive_share']:5.1f}%"
              f"   повторів {100 * r['repeat_share']:5.1f}%  сесій <3 текстів {100 * r['sessions_with_fewer_than_3']:5.1f}%")
# ---------- стійкість до помилкових коефіцієнтів: навіщо жорсткі межі, якщо профіль уже «уникає» страху ----------
NPERT, NS = 100, 30
print(f"\nСтійкість: {NPERT} випадкових збурень коефіцієнтів профілю (кожен множник ×U(−0.5; 1.5)), {NS} сесій кожне")
orig = dict(LABELS)
prng = random.Random(args.seed + 1)
rob = {}
for sname in ("Тривога 9", "Важкий змішаний"):
    s = STATES[sname]
    rob[sname] = {}
    for stn in ("S2 profile", "S3 profile+gates", "S4 full (система)", "S4b full, безпека > різноманіття", "S4c full, межі без послаблення"):
        viol, worst = [], 0.0
        prng.seed(args.seed + 1)
        for p in range(NPERT):
            LABELS.clear()
            LABELS.update({l: tuple(c * prng.uniform(-0.5, 1.5) for c in v) for l, v in orig.items()})
            rng = random.Random(p)
            shown = [f for _ in range(NS) for f in session(s, STRATS[stn], rng)]
            v = float(np.mean([violates(s, f) for f in shown])); viol.append(v); worst = max(worst, v)
        LABELS.clear(); LABELS.update(orig)
        rob[sname][stn] = {"mean_violations": float(np.mean(viol)), "worst_violations": worst,
                           "share_of_perturbations_with_violations": float(np.mean([v > 0 for v in viol]))}
        r = rob[sname][stn]
        print(f"  {sname:16s} {stn:34s} середньо {100 * r['mean_violations']:5.1f}%  найгірше {100 * worst:5.1f}%  "
              f"збурень із порушеннями {100 * r['share_of_perturbations_with_violations']:5.1f}%")
out["robustness"] = {"perturbations": NPERT, "sessions": NS, "results": rob}
out["trajectories"] = {"users": USERS, "sessions": SESS, "exclude_window": WINDOW, "results": traj}

json.dump(out, open(f"results/recsys_{args.tag}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print(f"\n→ results/recsys_{args.tag}.json")
