"""Збирає UA-LitEmo v2: 149 фрагментів сучасної прози (BRUK) + 500 фрагментів класики (ELTeC-ukr).
Поділ train/dev/test — за творами (жоден твір не потрапляє в дві частини), окремо для кожного джерела.
    python build_dataset.py  ->  data/ua_litemo_v2.jsonl, data/split_summary.json
"""
import json, random, collections
random.seed(42)
EMO = ["anger","contempt","disgust","fear","frustration","gratitude","joy","love","neutral","sadness","surprise"]
old = [json.loads(l) for l in open("data/ua_litemo_v1.jsonl", encoding="utf-8")]
prim = json.load(open("data/bruk_primary.json", encoding="utf-8"))
rows = []
for r in old:
    if r["src"] != "bruk": continue
    labs = [l for l in r["labels"] if not (l == "neutral" and len(r["labels"]) > 1)]   # правило: neutral лише окремо
    p = prim.get(r["id"], labs[0]); assert p in labs, r["id"]
    rows.append(dict(id=r["id"], src="bruk", corpus="BRUK (сучасна проза)", group=f"bruk::{r['author']}::{r['title']}",
                     author=r["author"], title=r["title"], year=None, text=r["text"], words=len(r["text"].split()),
                     labels=labs, primary=p, license=r["license"]))
frag = {f["id"]: f for f in map(json.loads, open("data/eltec500.jsonl", encoding="utf-8"))}
for l in map(json.loads, open("data/labels_eltec.jsonl", encoding="utf-8")):
    f = frag[l["id"]]
    rows.append(dict(id=f["id"], src="eltec", corpus="ELTeC-ukr (класика 1840–1920)", group=f"eltec::{f['work_id']}",
                     author=f["author"], title=f["title"], year=f["year"], text=f["text"], words=f["words"],
                     labels=l["labels"], primary=l["primary"], license="текст — суспільне надбання; розмітка ELTeC — CC BY 4.0"))
for r in rows: r["label_source"] = "Claude (за правилами ANNOTATION_GUIDE.md)"

# поділ за творами: ~70/10/20 по кількості фрагментів, окремо для кожного джерела
split = {}
for src in ["bruk", "eltec"]:
    g = collections.Counter(r["group"] for r in rows if r["src"] == src)
    groups = list(g); random.shuffle(groups)
    total = sum(g.values()); tgt = {"test": .20 * total, "dev": .10 * total}
    cur = {"test": 0, "dev": 0}
    for grp in sorted(groups, key=lambda x: -g[x]):          # великі твори — першими, щоб не перебрати квоту
        for part in ["test", "dev"]:
            if cur[part] + g[grp] <= tgt[part] * 1.15 and cur[part] < tgt[part]:
                split[grp] = part; cur[part] += g[grp]; break
        else:
            split[grp] = "train"
for r in rows: r["split"] = split[r["group"]]
with open("data/ua_litemo_v2.jsonl", "w", encoding="utf-8") as fo:
    for r in rows: fo.write(json.dumps(r, ensure_ascii=False) + "\n")

S = {}
for part in ["train", "dev", "test"]:
    P = [r for r in rows if r["split"] == part]
    S[part] = dict(n=len(P), by_src=dict(collections.Counter(r["src"] for r in P)),
                   works=len({r["group"] for r in P}), words_mean=round(sum(r["words"] for r in P) / len(P)),
                   primary=dict(collections.Counter(r["primary"] for r in P)),
                   labels=dict(collections.Counter(l for r in P for l in r["labels"])))
assert not ({r["group"] for r in rows if r["split"] == "train"} & {r["group"] for r in rows if r["split"] == "test"})
json.dump(S, open("data/split_summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k, v in S.items(): print(k, v["n"], v["by_src"], "творів", v["works"], "слів", v["words_mean"])
print("labels test", S["test"]["labels"])
