"""ЕТАП 1 (v3). Прості моделі, класичне машинне навчання та нейромережі на новому корпусі UA-LitEmo v2.
CPU, ≈ 10–20 хв.     python stage1_classic_v3.py   ->  results/stage1_v3_classic.json, results/stage1_v3_classic_test_probs.json

Дані: data/ua_litemo_v2.jsonl — 149 фрагментів сучасної прози (BRUK) + 500 фрагментів класики (ELTeC-ukr, 450–800 слів).
Поділ за творами: train 439 / dev 70 / test 140 (жоден твір не трапляється у двох частинах).

Групи моделей
  0a. Без навчання (нічого не підбирається на даних):
      random        випадкові оцінки
      lexicon_rule  словник основ: емоція є, якщо трапилось хоч одне слово з її списку
  0b. Найпростіші з навчанням:
      majority      частоти емоцій у train; завжди прогнозує 3 найчастіші емоції
      lexicon_tuned той самий словник, але оцінка = густина слів на 100 слів, а поріг кожної емоції підібрано на train
      lexicon_logreg логістична регресія на 10 ознаках словника (скільки слів кожної емоції)
  1.  Класичне ML на TF-IDF (слова + пари слів + частини слів 2–5 літер):
      naive_bayes, logreg, linear_svm, random_forest, knn
  2.  Нейромережі, що вчаться з нуля лише на train: mlp, cnn, bilstm (3 seed)

Пороги: для 0b і 1 — за 5-кратною крос-валідацією на train, згрупованою за творами (out-of-fold);
для нейромереж — на dev. Після підбору оцінки монотонно перераховуються так, що поріг = 0,5 (див. rescale).
Метрики — metrics.full_report: усі багатоміткові, ранжувальні та для головної емоції + окремо BRUK і ELTeC.
"""
import json, os, random, re, time
from collections import Counter
import numpy as np, torch
from scipy.sparse import hstack
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.naive_bayes import ComplementNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.svm import LinearSVC

import lexicon_baseline
from emo_common import EMO11, hardware_info, read_jsonl, tune_thresholds
from metrics import full_report

SEEDS = [42, 7, 2026]
os.makedirs("results", exist_ok=True)
DATA = "data/ua_litemo_v2.jsonl"
D = read_jsonl(DATA)
S = {s: [r for r in D if r["split"] == s] for s in ("train", "dev", "test")}
T = {s: [r["text"] for r in S[s]] for s in S}
Y = {s: np.array([[1 if l in r["labels"] else 0 for l in EMO11] for r in S[s]]) for s in S}
G = {s: [set(r["labels"]) for r in S[s]] for s in S}
GRP = np.array([r["group"] for r in S["train"]])
print({k: len(v) for k, v in S.items()})
R = {"data": DATA, "hardware": hardware_info(), "sizes": {k: len(v) for k, v in S.items()}, "models": {}}
PROBS = {}


def rescale(p_fit, p_test, gold_fit):
    """Поріг кожної емоції — серед власних значень моделі на p_fit; потім p' = σ((s − поріг)/σ), щоб поріг став 0,5."""
    pt = np.zeros_like(p_test, dtype=float); thr = {}
    for j, l in enumerate(EMO11):
        u = np.unique(p_fit[:, j])
        grid = np.concatenate([[u[0] - 1e-9], (u[:-1] + u[1:]) / 2, [u[-1] + 1e-9]])
        t = tune_thresholds(gold_fit, p_fit[:, [j]], [l], grid=grid)[l]; thr[l] = float(t)
        sd = p_fit[:, j].std() or 1.0
        pt[:, j] = 1 / (1 + np.exp(-(p_test[:, j] - t) / sd))
    return pt, thr


def evaluate(key, group, title, p_test, trained, extra=None):
    rep = full_report(S["test"], p_test)
    R["models"][key] = {"title": title, "group": group, "trained": trained, **rep, **(extra or {})}
    PROBS[key] = np.round(p_test, 5).tolist()
    m, p = rep["multilabel"], rep["primary"]
    print(f"[{key:15s}] macroF1 {m['macro_f1']:.3f} [{rep['macro_f1_ci95'][0]:.2f};{rep['macro_f1_ci95'][1]:.2f}] "
          f"microF1 {m['micro_f1']:.3f} AUC {m['roc_auc_macro']:.3f} | primary acc {p['accuracy']:.3f} κ {p['cohen_kappa']:.3f}")


# ---------------- 0a. без навчання ----------------
rng = np.random.default_rng(0)
evaluate("random", "0a без навчання", "Випадкові оцінки", rng.random((len(T["test"]), 11)), False)
evaluate("lexicon_rule", "0a без навчання", "Словник основ (правило «є слово — є емоція»)", lexicon_baseline.predict11(T["test"]) * 0.98 + 0.01, False)


# ---------------- 0b. найпростіші з навчанням ----------------
prior = Y["train"].mean(0); top3 = np.argsort(-prior)[:3]
pm = np.tile(prior / 2, (len(T["test"]), 1)); pm[:, top3] = 0.5 + prior[top3] / 10
evaluate("majority", "0b найпростіше з навчанням", "Найчастіші емоції (3 найчастіші з train)", pm, True)

LEX = [l for l in EMO11 if l != "neutral"]


def lex_counts(texts):
    out = np.zeros((len(texts), len(EMO11)))
    for i, t in enumerate(texts):
        low = " " + re.sub(r"\s+", " ", t.lower()) + " "; n = max(len(t.split()), 1)
        for l in LEX:
            out[i, EMO11.index(l)] = sum(low.count(s) for s in lexicon_baseline.STEMS[l]) / n * 100
        out[i, EMO11.index("neutral")] = -out[i].sum()          # «нейтральність» = мало емоційних слів
    return out


LC = {s: lex_counts(T[s]) for s in S}
pt, thr = rescale(LC["train"], LC["test"], G["train"])
evaluate("lexicon_tuned", "0b найпростіше з навчанням", "Словник + пороги, підібрані на train", pt, True, {"thresholds_raw": thr})

gkf = GroupKFold(5)


def oof_and_test(make, scorer, Xtr, Xte):
    oof, pt = np.zeros((Xtr.shape[0], 11)), np.zeros((Xte.shape[0], 11))
    for j in range(11):
        y = Y["train"][:, j]
        for tr, va in gkf.split(Xtr, y, GRP):
            oof[va, j] = scorer(make().fit(Xtr[tr], y[tr]), Xtr[va]) if 0 < y[tr].sum() < len(tr) else -1e9
        pt[:, j] = scorer(make().fit(Xtr, y), Xte) if 0 < y.sum() < len(y) else -1e9
    return oof, pt


proba = lambda m, x: m.predict_proba(x)[:, 1]
logodds = lambda m, x: m.predict_log_proba(x)[:, 1] - m.predict_log_proba(x)[:, 0]
sigm = lambda m, x: 1 / (1 + np.exp(-m.decision_function(x)))

t0 = time.perf_counter()
oof, pt = oof_and_test(lambda: LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000), proba, LC["train"], LC["test"])
pt, _ = rescale(oof, pt, G["train"])
evaluate("lexicon_logreg", "0b найпростіше з навчанням", "Логістична регресія на 11 ознаках словника", pt, True, {"train_sec": round(time.perf_counter() - t0, 2)})

# ---------------- 1. класичне ML на TF-IDF ----------------
vw = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), sublinear_tf=True, min_df=2, max_features=60000)
vc = TfidfVectorizer(lowercase=True, analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=3, max_features=60000)
Xtr = hstack([vw.fit_transform(T["train"]), vc.fit_transform(T["train"])]).tocsr()
X = {"train": Xtr, **{s: hstack([vw.transform(T[s]), vc.transform(T[s])]).tocsr() for s in ("dev", "test")}}
R["tfidf_features"] = int(Xtr.shape[1]); print("TF-IDF ознак:", Xtr.shape[1])
CLASSIC = {
    "naive_bayes": ("Наївний Баєс (ComplementNB)", lambda: ComplementNB(alpha=0.3), logodds),
    "logreg": ("Логістична регресія", lambda: LogisticRegression(C=10, class_weight="balanced", max_iter=3000), proba),
    "linear_svm": ("Лінійний SVM", lambda: LinearSVC(C=1.0, class_weight="balanced"), sigm),
    "random_forest": ("Випадковий ліс (200 дерев)", lambda: RandomForestClassifier(200, max_features="sqrt", class_weight="balanced_subsample", n_jobs=-1, random_state=42), proba),
    "knn": ("k найближчих сусідів (k = 5)", lambda: KNeighborsClassifier(5, metric="cosine", weights="distance"), proba),
}
for key, (title, make, sc) in CLASSIC.items():
    t0 = time.perf_counter()
    oof, pt = oof_and_test(make, sc, X["train"], X["test"])
    pt, thr = rescale(oof, pt, G["train"])
    evaluate(key, "1 класичне ML (TF-IDF)", title, pt, True, {"train_sec": round(time.perf_counter() - t0, 1)})

# ---------------- 2. нейромережі з нуля ----------------
torch.set_num_threads(max(1, os.cpu_count() or 1))
tok = lambda s: re.findall(r"[а-щьюяґєіїa-z']+", s.lower().replace("’", "'"))
cnt = Counter(w for t in T["train"] for w in tok(t))
VOC = {w: i + 2 for i, (w, c) in enumerate(cnt.most_common()) if c >= 2}
MAXLEN = 800


def ids(texts):
    out = np.zeros((len(texts), MAXLEN), dtype=np.int64)
    for i, t in enumerate(texts):
        s = [VOC.get(w, 1) for w in tok(t)][:MAXLEN]; out[i, :len(s)] = s
    return torch.tensor(out)


I = {s: ids(T[s]) for s in S}
Xd = {s: torch.tensor(X[s].toarray(), dtype=torch.float32) for s in S}
R["vocab_size"] = len(VOC) + 2


class MLP(torch.nn.Module):
    def __init__(self, d):
        super().__init__(); self.net = torch.nn.Sequential(torch.nn.Linear(d, 256), torch.nn.ReLU(), torch.nn.Dropout(0.5), torch.nn.Linear(256, 11))
    def forward(self, x): return self.net(x)


class CNN(torch.nn.Module):
    def __init__(self, v, e=100, f=64):
        super().__init__(); self.emb = torch.nn.Embedding(v, e, padding_idx=0)
        self.convs = torch.nn.ModuleList([torch.nn.Conv1d(e, f, k) for k in (3, 4, 5)])
        self.drop = torch.nn.Dropout(0.5); self.out = torch.nn.Linear(3 * f, 11)
    def forward(self, x):
        h = self.emb(x).transpose(1, 2)
        return self.out(self.drop(torch.cat([torch.relu(c(h)).max(2).values for c in self.convs], 1)))


class BiLSTM(torch.nn.Module):
    def __init__(self, v, e=100, h=64):
        super().__init__(); self.emb = torch.nn.Embedding(v, e, padding_idx=0)
        self.lstm = torch.nn.LSTM(e, h, batch_first=True, bidirectional=True); self.drop = torch.nn.Dropout(0.5); self.out = torch.nn.Linear(2 * h, 11)
    def forward(self, x):
        lens = (x != 0).sum(1).clamp(min=1).cpu()
        _, (hn, _) = self.lstm(torch.nn.utils.rnn.pack_padded_sequence(self.emb(x), lens, batch_first=True, enforce_sorted=False))
        return self.out(self.drop(torch.cat([hn[0], hn[1]], 1)))


def train_nn(make, inp, seed, epochs=40, patience=8, lr=1e-3, bs=16):
    torch.manual_seed(seed); random.seed(seed); np.random.seed(seed)
    m = make(); opt = torch.optim.Adam(m.parameters(), lr=lr, weight_decay=1e-4); lossf = torch.nn.BCEWithLogitsLoss()
    ytr, ydv = torch.tensor(Y["train"], dtype=torch.float32), torch.tensor(Y["dev"], dtype=torch.float32)
    best, state, hist, bad = 1e9, None, [], 0
    for ep in range(1, epochs + 1):
        m.train(); perm = torch.randperm(len(ytr)); tl = 0.0
        for i in range(0, len(perm), bs):
            b = perm[i:i + bs]; loss = lossf(m(inp["train"][b]), ytr[b]); opt.zero_grad(); loss.backward(); opt.step(); tl += loss.item() * len(b)
        m.eval()
        with torch.no_grad(): dl = lossf(m(inp["dev"]), ydv).item()
        hist.append({"epoch": ep, "train_loss": tl / len(ytr), "dev_loss": dl})
        if dl < best: best, state, bad = dl, {k: v.clone() for k, v in m.state_dict().items()}, 0
        else:
            bad += 1
            if bad >= patience: break
    m.load_state_dict(state); m.eval()
    with torch.no_grad():
        return torch.sigmoid(m(inp["dev"])).numpy(), torch.sigmoid(m(inp["test"])).numpy(), {"history": hist, "best_epoch": int(np.argmin([h["dev_loss"] for h in hist]) + 1)}, sum(p.numel() for p in m.parameters())


NN = {"mlp": ("Перцептрон (MLP) на TF-IDF", lambda: MLP(Xtr.shape[1]), Xd),
      "cnn": ("Згорткова мережа (CNN)", lambda: CNN(len(VOC) + 2), I),
      "bilstm": ("Двонаправлена LSTM", lambda: BiLSTM(len(VOC) + 2), I)}
for key, (title, make, inp) in NN.items():
    t0 = time.perf_counter(); pts, infos, per_seed = [], [], []
    for sd in SEEDS:
        pd, pt, info, npar = train_nn(make, inp, sd)
        rt, _ = rescale(pd, pt, G["dev"]); pts.append(rt); infos.append(info)
        per_seed.append(full_report(S["test"], rt)["multilabel"]["macro_f1"])
    evaluate(key, "2 нейромережі з нуля", title, np.mean(pts, 0), True,
             {"params": int(npar), "per_seed_macro_f1": per_seed, "seed_mean": float(np.mean(per_seed)), "seed_std": float(np.std(per_seed)),
              "training": infos, "train_sec": round(time.perf_counter() - t0, 1)})
    print(f"   seed: {np.round(per_seed, 3)} -> {np.mean(per_seed):.3f} ± {np.std(per_seed):.3f}")

json.dump(R, open("results/stage1_v3_classic.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
json.dump({"ids": [r["id"] for r in S["test"]], "labels": EMO11, "probs": PROBS}, open("results/stage1_v3_classic_test_probs.json", "w", encoding="utf-8"))
print("-> results/stage1_v3_classic.json")
