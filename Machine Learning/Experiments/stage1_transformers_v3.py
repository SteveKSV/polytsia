"""ЕТАП 1, трансформери: без навчання → лінійна проба → повне донавчання. Запускати на GPU (Colab T4: ≈ 60–90 хв).

    python stage1_transformers_v3.py                    # усе
    python stage1_transformers_v3.py --only xlmr        # лише одна модель (tabularisai | ukr_detect | nli | mbert | xlmr)
    python stage1_transformers_v3.py --quick            # 5 хв, перевірка що все працює (цифри не для записки)

Дані ті самі, що в stage1_classic_v3.py: data/ua_litemo_v2.jsonl (train 439 / dev 70 / test 140, поділ за творами).
Фрагменти класики довші за вікно моделі (512 токенів), тому кожен текст ділиться на шматки по ≤ CHUNK слів:
при навчанні кожен шматок отримує мітки свого фрагмента, при прогнозі оцінка фрагмента = середнє оцінок шматків.

Режими для кожної моделі
  zs        без навчання, поріг 0,5            (лише моделі, які вже вміють емоції: tabularisai, ukr_detect, nli)
  zs_thr    без навчання, пороги підібрані на dev (70 текстів) — «мінімальне налаштування»
  probe     лінійна проба: модель заморожена, на її векторах (середнє по токенах) вчиться логістична регресія
  ft        повне донавчання (перші --freeze шарів заморожені), 3 seed, вибір епохи за втратою на dev
Метрики — metrics.full_report (усі багатоміткові, ранжувальні, для головної емоції, окремо BRUK/ELTeC).
"""
import argparse, copy, json, os, random, time
import numpy as np, torch
from tqdm.auto import tqdm
from sklearn.linear_model import LogisticRegression

from emo_common import EMO11, device, hardware_info, read_jsonl, tune_thresholds, write_jsonl
from metrics import full_report, multilabel

ap = argparse.ArgumentParser()
ap.add_argument("--only", nargs="*", default=None)
ap.add_argument("--modes", nargs="*", default=["zs", "zs_thr", "probe", "ft"])
ap.add_argument("--quick", action="store_true")
ap.add_argument("--seeds", type=int, nargs="+", default=[42, 7, 2026])
ap.add_argument("--epochs", type=int, default=6)
ap.add_argument("--lr", type=float, default=3e-5)
ap.add_argument("--batch", type=int, default=16)
ap.add_argument("--freeze", type=int, default=6)
ap.add_argument("--chunk", type=int, default=200)
ap.add_argument("--max_len", type=int, default=384)
ap.add_argument("--tag", default="")
ap.add_argument("--override", nargs="*", default=[], help="ключ=шлях: замінити модель локальною копією, напр. xlmr=/content/xlmr")
ap.add_argument("--corpus", default="data/analyzed_fragments.jsonl", help="корпус «Полиці» для переанотації найкращою моделлю")
args = ap.parse_args()
if args.quick: args.seeds, args.epochs = args.seeds[:1], 1

MODELS = {   # ключ: (назва HF, назва для таблиці, чи вміє емоції без навчання)
    "tabularisai": ("tabularisai/multilingual-emotion-classification", "tabularisai (XLM-R base, 11 емоцій)", True),
    "ukr_detect": ("ukr-detect/ukr-emotions-classifier", "ukr-detect (mE5-large, 7 емоцій)", True),
    "nli": ("MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7", "mDeBERTa-v3 NLI (zero-shot)", True),
    "mbert": ("google-bert/bert-base-multilingual-cased", "mBERT base", False),
    "xlmr": ("FacebookAI/xlm-roberta-base", "XLM-RoBERTa base", False),
}
for kv in args.override:
    k_, v_ = kv.split("=", 1); MODELS[k_] = (v_,) + MODELS[k_][1:]
keys = args.only or list(MODELS)
DEV = device(); os.makedirs("results", exist_ok=True); os.makedirs("models", exist_ok=True)
from transformers import AutoModel, AutoModelForSequenceClassification, AutoTokenizer  # noqa: E402

DATA = "data/ua_litemo_v2.jsonl"
D = read_jsonl(DATA)
S = {s: [r for r in D if r["split"] == s] for s in ("train", "dev", "test")}
if args.quick: S = {"train": S["train"][:60], "dev": S["dev"][:30], "test": S["test"][:40]}
Y = {s: np.array([[1.0 if l in r["labels"] else 0.0 for l in EMO11] for r in S[s]]) for s in S}
G = {s: [set(r["labels"]) for r in S[s]] for s in S}


def chunks(rows):
    out, own = [], []
    for i, r in enumerate(rows):
        w = r["text"].split(); n = max(1, round(len(w) / args.chunk)); step = int(np.ceil(len(w) / n))
        for k in range(n): out.append(" ".join(w[k * step:(k + 1) * step])); own.append(i)
    return out, np.array(own)


CH = {s: chunks(S[s]) for s in S}
print({s: (len(S[s]), len(CH[s][0])) for s in S}, "фрагментів / шматків")


def agg(p, s):
    own = CH[s][1]; out = np.zeros((len(S[s]), p.shape[1])); np.add.at(out, own, p)
    return out / np.bincount(own, minlength=len(S[s]))[:, None]


OUT = f"results/stage1_v3_transformers{args.tag}.json"
R = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {"models": {}}
R.update({"hardware": hardware_info(), "args": vars(args), "sizes": {s: len(S[s]) for s in S},
          "chunks": {s: len(CH[s][0]) for s in S}})
PR_PATH = OUT.replace(".json", "_test_probs.json")
PROBS = json.load(open(PR_PATH))["probs"] if os.path.exists(PR_PATH) else {}


def save():
    json.dump(R, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"ids": [r["id"] for r in S["test"]], "labels": EMO11, "probs": PROBS}, open(PR_PATH, "w", encoding="utf-8"))


def rescale(p_fit, p_test, gold_fit, return_params=False):
    """Поріг кожної емоції підбирається на dev; p' = σ((p − поріг)/σ), щоб поріг став 0,5.
    Ті самі параметри (calibration.json) має застосовувати ML-сервіс."""
    pt = np.zeros_like(p_test, dtype=float); params = {}
    for j, l in enumerate(EMO11):
        u = np.unique(p_fit[:, j]); grid = np.concatenate([[u[0] - 1e-9], (u[:-1] + u[1:]) / 2, [u[-1] + 1e-9]])
        t = tune_thresholds(gold_fit, p_fit[:, [j]], [l], grid=grid)[l]; sd = float(p_fit[:, j].std() or 1.0)
        pt[:, j] = 1 / (1 + np.exp(-(p_test[:, j] - t) / sd)); params[l] = {"threshold": float(t), "scale": sd}
    return (pt, params) if return_params else pt


def apply_calibration(p, params):
    return np.stack([1 / (1 + np.exp(-(p[:, j] - params[l]["threshold"]) / params[l]["scale"])) for j, l in enumerate(EMO11)], 1)


def evaluate(key, title, family, mode, p_test, covered=None, extra=None):
    rep = full_report(S["test"], p_test)
    if covered:      # модель знає не всі 11 емоцій — окремо macro-F1 лише на тих, що знає
        ix = [EMO11.index(l) for l in covered]
        rep["covered_labels"] = covered
        rep["covered_macro_f1"] = float(np.mean([rep["multilabel"]["per_label"][EMO11[j]]["f1"] for j in ix if rep["multilabel"]["per_label"][EMO11[j]]["support"]]))
    R["models"][key] = {"title": title, "family": family, "mode": mode, "trained": mode != "zs", **rep, **(extra or {})}
    PROBS[key] = np.round(p_test, 5).tolist(); save()
    m = rep["multilabel"]
    print(f"[{key:20s}] macroF1 {m['macro_f1']:.3f} [{rep['macro_f1_ci95'][0]:.2f};{rep['macro_f1_ci95'][1]:.2f}] microF1 {m['micro_f1']:.3f} "
          f"AUC {m['roc_auc_macro']:.3f} | primary acc {rep['primary']['accuracy']:.3f}")


@torch.no_grad()
def predict(model, tok, texts, bs=16):
    model.to(DEV).eval(); out = []
    for i in tqdm(range(0, len(texts), bs), leave=False, desc="прогноз"):
        enc = tok(texts[i:i + bs], truncation=True, max_length=args.max_len, padding=True, return_tensors="pt").to(DEV)
        out.append(torch.sigmoid(model(**enc).logits.float()).cpu().numpy())
    return np.concatenate(out)


def to11(p, names):
    names = ["neutral" if n == "none" else n for n in names]; out = np.zeros((len(p), 11))
    for j, l in enumerate(EMO11):
        if l in names: out[:, j] = p[:, names.index(l)]
    return out, [l for l in EMO11 if l in names]


@torch.no_grad()
def embed(model, tok, texts, bs=16):
    model.to(DEV).eval(); out = []
    for i in tqdm(range(0, len(texts), bs), leave=False, desc="вектори"):
        enc = tok(texts[i:i + bs], truncation=True, max_length=args.max_len, padding=True, return_tensors="pt").to(DEV)
        h = model(**enc).last_hidden_state; m = enc["attention_mask"].unsqueeze(-1).float()
        out.append(((h * m).sum(1) / m.sum(1)).float().cpu().numpy())
    return np.concatenate(out)


HYP = {"anger": "гнів", "contempt": "зневагу", "disgust": "огиду", "fear": "страх", "frustration": "роздратування",
       "gratitude": "вдячність", "joy": "радість", "love": "любов", "sadness": "сум", "surprise": "здивування"}


@torch.no_grad()
def nli_scores(model, tok, texts, bs=16):
    model.to(DEV).eval(); l2i = {k.lower(): v for k, v in model.config.label2id.items()}; out = np.zeros((len(texts), 11))
    for l, h in tqdm(HYP.items(), desc="NLI", leave=False):
        j = EMO11.index(l)
        for i in range(0, len(texts), bs):
            ch = texts[i:i + bs]
            enc = tok(ch, [f"Цей текст виражає {h}."] * len(ch), truncation="only_first", max_length=args.max_len, padding=True, return_tensors="pt").to(DEV)
            lg = model(**enc).logits.float()
            out[i:i + len(ch), j] = torch.softmax(lg[:, [l2i["entailment"], l2i["contradiction"]]], -1)[:, 0].cpu().numpy()
    out[:, EMO11.index("neutral")] = 1 - np.delete(out, EMO11.index("neutral"), 1).max(1)
    return out


def finetune(make, tok, seed, bs=None):
    bs = bs or args.batch
    torch.manual_seed(seed); random.seed(seed); np.random.seed(seed)
    model = make().float()      # деякі чекпойнти збережені у fp16; навчаємо у fp32 + autocast
    model.config.problem_type = "multi_label_classification"
    for n, p in model.named_parameters():
        p.requires_grad = not (".embeddings." in n or any(f".layer.{i}." in n for i in range(args.freeze)))
    tx, own = CH["train"]; tgt = Y["train"][own]; idx = list(range(len(tx)))
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=args.lr, weight_decay=0.01)
    steps = args.epochs * ((len(idx) + bs - 1) // bs); warm = max(1, int(0.1 * steps))
    sch = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / warm) * max(0.0, 1 - s / steps))
    lossf = torch.nn.BCEWithLogitsLoss(); hist = []; best, best_state = 1e9, None; t0 = time.perf_counter()
    use_amp = DEV.type == "cuda"; scaler = torch.amp.GradScaler("cuda", enabled=use_amp)
    for ep in range(1, args.epochs + 1):
        model.to(DEV).train(); random.shuffle(idx); tl = 0.0
        for i in tqdm(range(0, len(idx), bs), desc=f"seed {seed} епоха {ep}", leave=False):
            b = idx[i:i + bs]
            enc = tok([tx[k] for k in b], truncation=True, max_length=args.max_len, padding=True, return_tensors="pt").to(DEV)
            with torch.autocast(DEV.type, enabled=use_amp):
                loss = lossf(model(**enc).logits.float(), torch.tensor(tgt[b], dtype=torch.float32, device=DEV))
            scaler.scale(loss).backward(); scaler.unscale_(opt); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt); scaler.update(); sch.step(); opt.zero_grad(); tl += loss.item() * len(b)
        pd = agg(predict(model, tok, CH["dev"][0]), "dev")
        dl = float(np.mean([-np.mean(Y["dev"][:, j] * np.log(np.clip(pd[:, j], 1e-6, 1)) + (1 - Y["dev"][:, j]) * np.log(np.clip(1 - pd[:, j], 1e-6, 1))) for j in range(11)]))
        hist.append({"epoch": ep, "train_loss": tl / len(idx), "dev_loss": dl, "dev_macro_f1@0.5": multilabel(G["dev"], pd)["macro_f1"]})
        print(f"   seed {seed} епоха {ep}: train {tl / len(idx):.4f}  dev loss {dl:.4f}  dev macroF1@0.5 {hist[-1]['dev_macro_f1@0.5']:.3f}")
        if dl < best: best, best_state = dl, copy.deepcopy(model.state_dict())
    model.load_state_dict(best_state)
    return model, {"history": hist, "best_epoch": int(np.argmin([h["dev_loss"] for h in hist]) + 1), "minutes": round((time.perf_counter() - t0) / 60, 2)}


for k in keys:
    hf, title, can_zs = MODELS[k]; print(f"\n=== {k}: {hf} ===")
    tok = AutoTokenizer.from_pretrained(hf)
    # ---- без навчання ----
    if can_zs and ({"zs", "zs_thr"} & set(args.modes)):
        if k == "nli":
            m = AutoModelForSequenceClassification.from_pretrained(hf).float()
            pd, pt = agg(nli_scores(m, tok, CH["dev"][0]), "dev"), agg(nli_scores(m, tok, CH["test"][0]), "test"); cov = EMO11
        else:
            m = AutoModelForSequenceClassification.from_pretrained(hf).float(); names = [m.config.id2label[i].lower() for i in range(m.config.num_labels)]
            (pd, cov), (pt, _) = to11(agg(predict(m, tok, CH["dev"][0]), "dev"), names), to11(agg(predict(m, tok, CH["test"][0]), "test"), names)
        cov = None if len(cov) == 11 else cov
        if "zs" in args.modes: evaluate(f"{k}_zs", f"{title} · без навчання", k, "zs", pt, cov)
        if "zs_thr" in args.modes: evaluate(f"{k}_zs_thr", f"{title} · без навчання + пороги на dev", k, "zs_thr", rescale(pd, pt, G["dev"]), cov)
        del m
    if k == "nli": continue                    # NLI-модель — лише як zero-shot
    # ---- лінійна проба ----
    if "probe" in args.modes:
        enc = AutoModel.from_pretrained(hf).float()
        E = {s: agg(embed(enc, tok, CH[s][0]), s) for s in S}; del enc
        pdv, pts = np.zeros((len(S["dev"]), 11)), np.zeros((len(S["test"]), 11))
        for j in range(11):
            y = Y["train"][:, j]
            if 0 < y.sum() < len(y):
                lr = LogisticRegression(C=1.0, class_weight="balanced", max_iter=3000).fit(E["train"], y)
                pdv[:, j], pts[:, j] = lr.predict_proba(E["dev"])[:, 1], lr.predict_proba(E["test"])[:, 1]
        evaluate(f"{k}_probe", f"{title} · заморожена + логістична регресія", k, "probe", rescale(pdv, pts, G["dev"]))
    # ---- повне донавчання ----
    if "ft" in args.modes:
        def make():
            if k == "tabularisai":
                return AutoModelForSequenceClassification.from_pretrained(hf)          # ті самі 11 емоцій — голова зберігається
            return AutoModelForSequenceClassification.from_pretrained(hf, num_labels=11, id2label=dict(enumerate(EMO11)),
                                                                      label2id={l: i for i, l in enumerate(EMO11)}, ignore_mismatched_sizes=True)
        pts, per_seed, infos, first = [], [], [], None
        for sd in args.seeds:
            m, info = finetune(make, tok, sd, bs=args.batch // 2 if k == "ukr_detect" else args.batch)   # mE5-large більша — менший батч
            names = [m.config.id2label[i].lower() for i in range(11)]
            pd = to11(agg(predict(m, tok, CH["dev"][0]), "dev"), names)[0]; pt = to11(agg(predict(m, tok, CH["test"][0]), "test"), names)[0]
            rt, calib = rescale(pd, pt, G["dev"], return_params=True); pts.append(rt); infos.append(info)
            per_seed.append(full_report(S["test"], rt)["multilabel"]["macro_f1"])
            if first is None:      # для сервісу зберігається модель першого seed разом з її калібруванням
                first = True; n_params = int(sum(p.numel() for p in m.parameters())); m.save_pretrained(f"models/{k}_ft_v3"); tok.save_pretrained(f"models/{k}_ft_v3")
                json.dump({"labels": EMO11, "chunk_words": args.chunk, "max_len": args.max_len, "aggregation": "mean",
                           "calibration": calib, "test_macro_f1_this_seed": full_report(S["test"], rt)["multilabel"]["macro_f1"]},
                          open(f"models/{k}_ft_v3/calibration.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            del m
            if DEV.type == "cuda": torch.cuda.empty_cache()
        P = np.mean(pts, 0)
        evaluate(f"{k}_ft", f"{title} · повне донавчання", k, "ft", P,
                 extra={"per_seed_macro_f1": per_seed, "seed_mean": float(np.mean(per_seed)), "seed_std": float(np.std(per_seed)), "training": infos,
                        "settings": {"epochs": args.epochs, "lr": args.lr, "batch": args.batch, "freeze": args.freeze, "chunk_words": args.chunk, "max_len": args.max_len},
                        "params": n_params})
        print(f"   по seed {np.round(per_seed, 3)} -> {np.mean(per_seed):.3f} ± {np.std(per_seed):.3f}")

# найкраща серед усіх донавчених (і з попередніх запусків, якщо їхні моделі лишились у models/)
ft_done = {key[:-3]: v["multilabel"]["macro_f1"] for key, v in R["models"].items() if key.endswith("_ft") and os.path.isdir(f"models/{key[:-3]}_ft_v3")}
if ft_done and os.path.exists(args.corpus) and not args.quick:
    k = max(ft_done, key=ft_done.get); path = f"models/{k}_ft_v3"; print(f"\nпереанотація корпусу моделлю {k}_ft_v3")
    m = AutoModelForSequenceClassification.from_pretrained(path).float(); tok = AutoTokenizer.from_pretrained(path)
    names = [m.config.id2label[i].lower() for i in range(11)]
    if not os.path.exists(f"{path}/calibration.json"):     # калібрування цієї моделі на dev
        pd = to11(agg(predict(m, tok, CH["dev"][0]), "dev"), names)[0]; _, calib = rescale(pd, pd, G["dev"], return_params=True)
        json.dump({"labels": EMO11, "chunk_words": args.chunk, "max_len": args.max_len, "aggregation": "mean", "calibration": calib},
                  open(f"{path}/calibration.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    corpus = read_jsonl(args.corpus); tx, own = chunks([{"text": r["text"]} for r in corpus])
    p = predict(m, tok, tx); P = np.zeros((len(corpus), 11)); np.add.at(P, own, p); P /= np.bincount(own)[:, None]
    P = apply_calibration(to11(P, names)[0], json.load(open(f"{path}/calibration.json"))["calibration"]); rows = []
    for r, pr in zip(corpus, P):
        d = dict(zip(EMO11, map(float, pr))); top = max(d, key=d.get); rr = dict(r)
        rr["emotion"] = {"emotion": top, "confidence": round(d[top], 4), "probabilities": {a: round(b, 4) for a, b in d.items()}, "model_version": f"{k}_ft_v3"}
        rows.append(rr)
    write_jsonl(f"data/analyzed_fragments_{k}_ft_v3.jsonl", rows); R["corpus_annotation"] = {"model": f"{k}_ft_v3", "n": len(rows)}; save()
    print(f"корпус переанотовано: data/analyzed_fragments_{k}_ft_v3.jsonl")
print("->", OUT)
