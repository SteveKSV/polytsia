# -*- coding: utf-8 -*-
"""
make_catalog.py — «Полиця»: будує music_cc0_catalog.csv з ПЕРЕВІРЕНИХ джерел.

Джерела (на момент перевірки обидві сторінки Internet Archive показують «Usage: CC0 1.0 Universal»):
  • https://archive.org/details/OpenGoldbergVariations — Kimiko Ishizaka, Goldberg Variations (CC0; те саме заявлено на opengoldbergvariations.org)
  • https://archive.org/details/musopen-chopin       — Musopen, The Complete Chopin Collection (CC0; завантажив акаунт musopen)

Імена файлів скопійовано зі списків «VBR MP3» на цих сторінках. CC0 = жодних умов: атрибуція не обов'язкова
(поле Attribution — ввічливе, для плеєра). Категорії EmotionCategory — РЕДАКТОРСЬКА оцінка за характером твору
(я не слухав записи): перегляньте на слух перед релізом.
"""
import csv, sys
from urllib.parse import quote

CC0 = ("CC0 1.0", "http://creativecommons.org/publicdomain/zero/1.0/")
SRC = {
    "OpenGoldbergVariations": dict(page="https://archive.org/details/OpenGoldbergVariations", artist="J.S. Bach · Kimiko Ishizaka",
        credit="J.S. Bach, Goldberg Variations — Kimiko Ishizaka (Open Goldberg Variations), CC0 1.0"),
    "musopen-chopin": dict(page="https://archive.org/details/musopen-chopin", artist="Frédéric Chopin",
        credit="F. Chopin — запис Musopen (The Complete Chopin Collection), CC0 1.0"),
}
GL = "Kimiko Ishizaka - J.S. Bach- -Open- Goldberg Variations, BWV 988 (Piano) - "   # довга форма імен (треки 01–15, 24)
GC = "KimikoIshizaka-J.s.Bach--open-GoldbergVariationsBwv988piano-"                  # коротка форма (треки 16–23, 25–31)
G, C = "OpenGoldbergVariations", "musopen-chopin"

# (item, файл, назва, категорія)
M = [
 # ── Joy
 (G, GL+"02 Variatio 1 a 1 Clav..mp3", "Goldberg Variations — Variation 1", "Joy"),
 (G, GL+"08 Variatio 7 a 1 ovvero 2 Clav..mp3", "Goldberg Variations — Variation 7", "Joy"),
 (G, GC+"30Variatio30A1Clav.Quodlibet.mp3", "Goldberg Variations — Variation 30 (Quodlibet)", "Joy"),
 (C, "Waltz Op. 64 no. 1 in D flat major.mp3", "Waltz Op. 64 No. 1 in D-flat major", "Joy"),
 (C, "Grande Valse Brilliante Op.18 In E flat major.mp3", "Grande Valse Brilliante, Op. 18", "Joy"),
 (C, "WaltzOp.34No.3InFMajor.mp3", "Waltz Op. 34 No. 3 in F major", "Joy"),
 # ── Comfort
 (G, GL+"14 Variatio 13 a 2 Clav..mp3", "Goldberg Variations — Variation 13", "Comfort"),
 (C, "Nocturne Op. 9 no. 2 in E flat major.mp3", "Nocturne Op. 9 No. 2 in E-flat major", "Comfort"),
 (C, "Nocturne Op. 15 no. 1 In F major.mp3", "Nocturne Op. 15 No. 1 in F major", "Comfort"),
 (C, "Nocturne Op. 55 no. 2 in E flat major.mp3", "Nocturne Op. 55 No. 2 in E-flat major", "Comfort"),
 (C, "Nocturne Op. 32 no. 2 in A flat major.mp3", "Nocturne Op. 32 No. 2 in A-flat major", "Comfort"),
 (C, "Waltz Op. 70 no. 1 in G flat major.mp3", "Waltz Op. 70 No. 1 in G-flat major", "Comfort"),
 # ── Calm
 (G, GL+"01 Aria.mp3", "Goldberg Variations — Aria", "Calm"),
 (G, GC+"27Variatio26A2Clav..mp3", "Goldberg Variations — Variation 26", "Calm"),
 (C, "NocturneOp27No2.mp3", "Nocturne Op. 27 No. 2 in D-flat major", "Calm"),
 (C, "Nocturne Op. 62 no. 2 in E major.mp3", "Nocturne Op. 62 No. 2 in E major", "Calm"),
 (C, "Prelude Op. 28 no. 7.mp3", "Prelude Op. 28 No. 7", "Calm"),
 (C, "Prelude Op. 28 no. 23.mp3", "Prelude Op. 28 No. 23", "Calm"),
 # ── Balance
 (G, GL+"04 Variatio 3 a 1 Clav. Canone all Unisuono.mp3", "Goldberg Variations — Variation 3 (Canone all'Unisuono)", "Balance"),
 (G, GL+"07 Variatio 6 a 1 Clav. Canone alla Seconda.mp3", "Goldberg Variations — Variation 6 (Canone alla Seconda)", "Balance"),
 (G, GL+"10 Variatio 9 a 1 Clav. Canone alla Terza.mp3", "Goldberg Variations — Variation 9 (Canone alla Terza)", "Balance"),
 (G, GL+"11 Variatio 10 a 1 Clav. Fughetta.mp3", "Goldberg Variations — Variation 10 (Fughetta)", "Balance"),
 (G, GL+"13 Variatio 12 Canone alla Quarta.mp3", "Goldberg Variations — Variation 12 (Canone alla Quarta)", "Balance"),
 (C, "Fugue in A minor B. 144.mp3", "Fugue in A minor, B. 144", "Balance"),
 # ── Inspiration
 (G, GC+"17Variatio16A1Clav.Ouverture.mp3", "Goldberg Variations — Variation 16 (Ouverture)", "Inspiration"),
 (G, GC+"29Variatio29A1Ovvero2Clav..mp3", "Goldberg Variations — Variation 29", "Inspiration"),
 (G, GL+"24 Variatio 23 a 2 Clav..mp3", "Goldberg Variations — Variation 23", "Inspiration"),
 (C, "PolonaiseOp.53InAFlatMajorheroic.mp3", "Polonaise Op. 53 in A-flat major", "Inspiration"),
 (C, "PolonaiseOp.71No.2InBFlatMajor.mp3", "Polonaise Op. 71 No. 2 in B-flat major", "Inspiration"),
 (C, "Fantasie Impromptu Op. 66.mp3", "Fantaisie-Impromptu, Op. 66", "Inspiration"),
 # ── Reflection
 (G, GC+"26Variatio25A2Clav..mp3", "Goldberg Variations — Variation 25", "Reflection"),
 (G, GC+"16Variatio15A1Clav.CanoneAllaQuinta.mp3", "Goldberg Variations — Variation 15 (Canone alla Quinta)", "Reflection"),
 (G, GC+"22Variatio21CanoneAllaSettima.mp3", "Goldberg Variations — Variation 21 (Canone alla Settima)", "Reflection"),
 (C, "Prelude Op. 28 no. 15.mp3", "Prelude Op. 28 No. 15", "Reflection"),
 (C, "NocturneOp.72No.1InEMinor.mp3", "Nocturne Op. 72 No. 1 in E minor", "Reflection"),
 (C, "Waltz Op. 69 no. 1 in A flat major.mp3", "Waltz Op. 69 No. 1 in A-flat major", "Reflection"),
]

def url(item, fname): return f"https://archive.org/download/{item}/{quote(fname)}"

# Перевірка схеми кодування: ці кінцеві частини скопійовано зі сторінок Internet Archive дослівно
PAGE_HREFS = {
 (G, GL+"01 Aria.mp3"): "Kimiko%20Ishizaka%20-%20J.S.%20Bach-%20-Open-%20Goldberg%20Variations%2C%20BWV%20988%20%28Piano%29%20-%2001%20Aria.mp3",
 (G, GL+"02 Variatio 1 a 1 Clav..mp3"): "Kimiko%20Ishizaka%20-%20J.S.%20Bach-%20-Open-%20Goldberg%20Variations%2C%20BWV%20988%20%28Piano%29%20-%2002%20Variatio%201%20a%201%20Clav..mp3",
 (G, GL+"04 Variatio 3 a 1 Clav. Canone all Unisuono.mp3"): "Kimiko%20Ishizaka%20-%20J.S.%20Bach-%20-Open-%20Goldberg%20Variations%2C%20BWV%20988%20%28Piano%29%20-%2004%20Variatio%203%20a%201%20Clav.%20Canone%20all%20Unisuono.mp3",
 (G, GC+"17Variatio16A1Clav.Ouverture.mp3"): "KimikoIshizaka-J.s.Bach--open-GoldbergVariationsBwv988piano-17Variatio16A1Clav.Ouverture.mp3",
 (C, "Waltz Op. 64 no. 1 in D flat major.mp3"): "Waltz%20Op.%2064%20no.%201%20in%20D%20flat%20major.mp3",
 (C, "Fantasie Impromptu Op. 66.mp3"): "Fantasie%20Impromptu%20Op.%2066.mp3",
 (C, "Prelude Op. 28 no. 7.mp3"): "Prelude%20Op.%2028%20no.%207.mp3",
 (C, "NocturneOp.72No.1InEMinor.mp3"): "NocturneOp.72No.1InEMinor.mp3",
}
for (it, f), href in PAGE_HREFS.items():
    assert url(it, f) == f"https://archive.org/download/{it}/{href}", f"кодування не збігається: {f}"
assert len({url(i, f) for i, f, *_ in M}) == len(M) == 36, "URL мають бути унікальними (36)"
cats = {}
for *_, c in M: cats[c] = cats.get(c, 0) + 1
assert set(cats.values()) == {6} and len(cats) == 6, cats

out = sys.argv[1] if len(sys.argv) > 1 else "music_cc0_catalog.csv"
cols = ["Id", "Title", "Artist", "EmotionCategory", "DurationSeconds", "StreamUrl", "License", "LicenseUrl", "Attribution", "SourceUrl"]
with open(out, "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader()
    for i, (it, f, title, cat) in enumerate(M, 1):
        s = SRC[it]
        w.writerow(dict(Id=i, Title=title, Artist=s["artist"], EmotionCategory=cat, DurationSeconds="",   # тривалість не перевірялась — лишаємо порожньою
                        StreamUrl=url(it, f), License=CC0[0], LicenseUrl=CC0[1],
                        Attribution=f'{s["credit"]} — {s["page"]}', SourceUrl=s["page"]))
print(f"OK: {len(M)} треків, категорії {cats}, кодування URL збігається з сторінками Internet Archive ({len(PAGE_HREFS)} перевірок) → {out}")
