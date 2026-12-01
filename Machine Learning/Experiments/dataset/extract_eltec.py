"""Нарізка 500 нових фрагментів (450–800 слів) з ELTeC-ukr (COST Action CA16204, v0.5.0, тексти — суспільне надбання,
розмітка CC BY 4.0). Виключено твори, що вже є в корпусі «Полиці» (Інститутка, Хіба ревуть воли…).
Фрагмент = кілька цілих абзаців поспіль (межа — кінець абзацу), рівномірно по всьому тексту твору."""
import csv, glob, json, random, re, sys
import xml.etree.ElementTree as ET

SRC = sys.argv[1]; OUT = sys.argv[2]
NS = {"t": "http://www.tei-c.org/ns/1.0"}
EXCLUDE = {"UKR18621_VovchokInstytutka", "UKR18801_MyrnyiKhibaRevutVoly"}
MIN_W, MAX_W, TOTAL = 450, 800, 500
meta = {r["filename"]: r for r in csv.DictReader(open(f"{SRC}/ELTeC-ukr_metadata.tsv", encoding="utf-8"), delimiter="\t")}
rng = random.Random(2026)


def paras(path):
    root = ET.parse(path).getroot()
    body = root.find(".//t:text/t:body", NS)
    out = []
    for p in body.iter():
        if p.tag in (f"{{{NS['t']}}}p", f"{{{NS['t']}}}l"):
            t = re.sub(r"\s+", " ", "".join(p.itertext())).strip()
            if t:
                out.append(t)
    return out


def windows(ps):
    """Усі можливі вікна з цілих абзаців довжиною MIN_W…MAX_W слів (зупиняємось, щойно ≥ MIN_W)."""
    res = []
    for i in range(len(ps)):
        n, j = 0, i
        while j < len(ps) and n < MIN_W:
            n += len(ps[j].split()); j += 1
        if MIN_W <= n <= MAX_W:
            res.append((i, j, n))
    return res


files = sorted(f for f in glob.glob(f"{SRC}/level1/*.xml") if f.split("/")[-1][:-4] not in EXCLUDE)
quota = {f: TOTAL // len(files) for f in files}
for f in rng.sample(files, TOTAL - sum(quota.values())):
    quota[f] += 1
# короткі твори, де не вміщається стільки неперетинних вікон, віддають квоту найдовшим
SHORT = {"UKR18583_VovchokKozachka": 9}
for f in files:
    nm = f.split("/")[-1][:-4]
    if nm in SHORT and quota[f] > SHORT[nm]:
        d = quota[f] - SHORT[nm]; quota[f] = SHORT[nm]
        for g in sorted(files, key=lambda g: -int(meta[g.split("/")[-1][:-4]]["numwords"]))[:d]:
            quota[g] += 1
frags = []
for f in files:
    name = f.split("/")[-1][:-4]; m = meta[name]; ps = paras(f); W = windows(ps); k = quota[f]
    total = sum(len(p.split()) for p in ps)
    chosen, used_until = [], -1
    # рівномірно: k опорних точок по тексту; беремо найближче вікно, що не перетинається з попереднім
    for q in range(k):
        target = int((q + 0.5) * len(ps) / k)
        cand = [w for w in W if w[0] > used_until]
        if not cand:
            break
        w = min(cand, key=lambda w: (abs(w[0] - target), w[2]))
        chosen.append(w); used_until = w[1] - 1
    # якщо рівномірний вибір не вмістив k вікон — доповнюємо будь-якими неперетинними
    for w in sorted(W, key=lambda w: w[2]):
        if len(chosen) >= k:
            break
        if all(w[1] <= c[0] or w[0] >= c[1] for c in chosen):
            chosen.append(w)
    chosen.sort()
    for idx, (i, j, n) in enumerate(chosen):
        a = m["author-name"]
        if ", " in a:
            last, first = a.split(", ", 1); a = f"{first} {last}"
        PEN = {"О. [Олександр Кониський] Яковенко": "Олександр Кониський", "А. [Олександра Куліш-Білозерська] Нечуй-Вітер": "Ганна Барвінок",
               "NA": "Іван Нечуй-Левицький"}
        a = PEN.get(a) or (re.sub(r" \[[^\]]+\]", "", a) if "[" in a else a)   # «Леся [Лариса Косач] Українка» → «Леся Українка»
        frags.append({"src": "eltec", "work_id": m["xmlid"], "file": name, "author": a,
                      "title": re.sub(r"\s*([,:(]|\. ).*$", "", m["title"]).strip(" .") or m["title"], "full_title": m["title"],
                      "year": int(m["reference-year"]), "fragment_index": idx, "para_from": i, "para_to": j, "words": n,
                      "position": round(i / len(ps), 3), "text": "\n".join(ps[i:j]),
                      "license": "суспільне надбання (текст); CC BY 4.0 (розмітка ELTeC-ukr)",
                      "source": "ELTeC-ukr v0.5.0, doi:10.5281/zenodo.4662731"})
    if len(chosen) < k:
        print("МАЛО:", name, len(chosen), "з", k, "слів", total)
for i, fr in enumerate(frags):
    fr["id"] = f"e{i + 1:03d}"
with open(OUT, "w", encoding="utf-8") as fo:
    for fr in frags:
        fo.write(json.dumps(fr, ensure_ascii=False) + "\n")
import statistics as st
print(len(frags), "фрагментів з", len(files), "творів; слів: мін", min(f["words"] for f in frags), "медіана", st.median(f["words"] for f in frags),
      "макс", max(f["words"] for f in frags), "усього", sum(f["words"] for f in frags))
