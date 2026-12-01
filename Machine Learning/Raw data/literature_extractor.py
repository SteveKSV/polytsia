#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
literature_extractor.py — «Read to Heal Ukraine»

Бере source_url із ukrainian_literature.csv, витягує ЛИШЕ текст твору
(без меню, реклами, футерів, «Завантажити FB2...» тощо), зберігає чисті
тексти локально та нарізає їх на фрагменти для back-end.

Залежності:  pip install requests beautifulsoup4 lxml pypdf

Команди:
  python literature_extractor.py build  ukrainian_literature.csv --out corpus
  python literature_extractor.py sample corpus --min-words 80 --max-words 250
  python literature_extractor.py url    <URL>            # швидка перевірка одного URL

ВАЖЛИВО: у production НЕ скрейпте сайти на льоту. Один раз виконайте `build`,
покладіть corpus/fragments.jsonl у БД (PostgreSQL), а API віддає дані звідти.
"""
import argparse
import csv
import hashlib
import io
import json
import random
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Iterable, List, Optional

import requests
from bs4 import BeautifulSoup, Tag

UA = {"User-Agent": "Mozilla/5.0 (research; ReadToHealUkraine thesis project)"}
REQUEST_DELAY = 1.5          # секунд між запитами — не навантажуємо сайти
MAX_OSVITA_PAGES = 400       # запобіжник пагінації

# Роки смерті авторів: твір вільний (public domain в Україні), якщо мінуло 70 років.
DEATH_YEAR = {
    "Тарас Шевченко": 1861, "Іван Франко": 1916, "Леся Українка": 1913,
    "Панас Мирний": 1920, "Марко Вовчок": 1907, "Ольга Кобилянська": 1942,
    "Іван Нечуй-Левицький": 1918, "Михайло Коцюбинський": 1913,
    "Володимир Винниченко": 1951, "Валер'ян Підмогильний": 1937,
    "Василь Симоненко": 1963, "Григір Тютюнник": 1980,
}
CURRENT_YEAR = time.localtime().tm_year


def is_public_domain(author: str) -> Optional[bool]:
    y = DEATH_YEAR.get(author)
    if y is None:
        return None  # невідомо
    return CURRENT_YEAR > y + 70


# ───────────────────────── Завантаження ─────────────────────────

def fetch(url: str) -> requests.Response:
    r = requests.get(url, headers=UA, timeout=30)
    r.raise_for_status()
    if r.encoding is None or r.encoding.lower() == "iso-8859-1":
        r.encoding = r.apparent_encoding or "utf-8"
    return r


# ───────────────────────── Очищення ─────────────────────────

# Рядки-«сміття», які бувають усередині контенту
BOILERPLATE_RE = re.compile(
    r"(завантажити|скачати|читати онлайн|fb2|epub|mobi|docx|rtf|"
    r"інші твори автора|повні тексти творів|©|все права|всі права|"
    r"republікац|републікац|політика конфіденційності|угода користувача|"
    r"реклама на сайті|поділитися|коментар|сторінка\s+\d+\s*$|"
    r"^\s*(попередня|наступна)\s*(сторінка)?\s*$|https?://)",
    re.IGNORECASE,
)
# Службові блоки, які видаляємо цілком
DROP_TAGS = ["script", "style", "noscript", "nav", "header", "footer", "aside",
             "form", "iframe", "svg", "button", "select", "input", "figure"]
DROP_ATTR_RE = re.compile(
    r"(nav|menu|footer|header|breadcrumb|sidebar|banner|advert|\bad\b|ads|"
    r"share|social|comment|related|pagination|pager|toolbar|cookie|popup|"
    r"download|rating|tags?)", re.IGNORECASE)


def _drop_noise(soup: BeautifulSoup) -> None:
    for t in DROP_TAGS:
        for el in soup.find_all(t):
            el.decompose()
    for el in soup.find_all(True):
        if el.decomposed if hasattr(el, "decomposed") else False:
            continue
        attrs = " ".join(
            [" ".join(el.get("class", [])), el.get("id", "") or ""]).strip()
        if attrs and DROP_ATTR_RE.search(attrs) and el.name not in ("html", "body"):
            el.decompose()


def _block_text(el: Tag) -> str:
    """Текст блоку зі збереженням рядків (<br> → \\n) — важливо для віршів."""
    for br in el.find_all("br"):
        br.replace_with("\n")
    return el.get_text()


def _score(container: Tag) -> int:
    """Скільки «абзацного» тексту безпосередньо в контейнері."""
    total = 0
    for p in container.find_all(["p", "div"], recursive=False):
        total += len(p.get_text(strip=True))
    for p in container.find_all("p", recursive=False):
        total += len(p.get_text(strip=True))
    return total


def extract_html(html: str) -> str:
    """Повертає чистий текст твору з HTML-сторінки."""
    soup = BeautifulSoup(html, "lxml")
    _drop_noise(soup)

    # 1) явні контейнери, якщо є
    best: Optional[Tag] = None
    for sel in ("article", "[itemprop=articleBody]", "#text", ".text",
                ".entry-content", ".post-content", "#content", ".content",
                "main"):
        found = soup.select_one(sel)
        if found and len(found.get_text(strip=True)) > 200:
            best = found
            break

    # 2) евристика: контейнер із найбільшою кількістю тексту в <p>
    if best is None:
        candidates = soup.find_all(["div", "section", "td", "body"])
        best = max(candidates, key=lambda c: sum(
            len(p.get_text(strip=True)) for p in c.find_all("p")), default=soup)
        # якщо <p> майже немає (вірші через <br>) — беремо контейнер з найбільшим текстом
        if sum(len(p.get_text(strip=True)) for p in best.find_all("p")) < 100:
            best = max(candidates, key=lambda c: len(c.get_text(strip=True)),
                       default=soup)

    blocks = best.find_all("p")
    if blocks:
        parts = [_block_text(p) for p in blocks]
    else:
        parts = [_block_text(best)]
    return clean_text("\n\n".join(parts))


def extract_pdf(data: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        t = page.extract_text() or ""
        # прибираємо ізольовані номери сторінок
        t = "\n".join(l for l in t.splitlines() if not re.fullmatch(r"\s*\d{1,4}\s*", l))
        pages.append(t)
    raw = "\n".join(pages)
    raw = re.sub(r"(\w)[-\u00ad]\n(\w)", r"\1\2", raw)   # переноси слів
    # у PDF абзац = рядок, що закінчується крапкою/знаком, а наступний з великої; склеюємо «м'які» переноси
    raw = re.sub(r"(?<![.!?…:»\"”])\n(?=[а-яіїєґ])", " ", raw)
    return clean_text(raw)


def clean_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
    text = re.sub(r"[ \t]+", " ", text)
    out_lines: List[str] = []
    for line in text.splitlines():
        s = line.strip()
        if s and BOILERPLATE_RE.search(s) and len(s) < 160:
            continue                       # коротка службова фраза
        out_lines.append(s)
    text = "\n".join(out_lines)
    text = re.sub(r"\n{3,}", "\n\n", text)  # пустий рядок = межа абзацу/строфи
    return text.strip()


# ───────────────────────── Джерела ─────────────────────────

def _osvita_base(url: str) -> Optional[str]:
    m = re.match(r"(https?://osvita\.ua/school/literature/[a-z]+/\d+)/?(?:files\.html)?$", url)
    return m.group(1) if m else None


def get_work_text(url: str) -> str:
    """Універсальний вхід: URL → чистий текст твору."""
    if url.lower().endswith(".pdf"):
        return extract_pdf(fetch(url).content)

    base = _osvita_base(url)
    if base:   # osvita.ua: files.html — сторінка завантаження; текст на base та base/list-N.html
        chunks, seen = [], set()
        urls = [base + "/"] + [f"{base}/list-{n}.html" for n in range(1, MAX_OSVITA_PAGES)]
        for u in urls:
            try:
                r = fetch(u)
            except requests.HTTPError:
                break
            t = extract_html(r.text)
            h = hashlib.md5(t.encode()).hexdigest()
            if not t or h in seen:
                break
            seen.add(h)
            chunks.append(t)
            time.sleep(REQUEST_DELAY)
        return "\n\n".join(chunks)

    return extract_html(fetch(url).text)


# ───────────────────────── Фрагменти ─────────────────────────

def _wc(s: str) -> int:
    return len(s.split())


def _split_long(par: str, max_words: int) -> List[str]:
    """Дуже довгий абзац ділимо за реченнями."""
    sents = re.split(r"(?<=[.!?…])\s+", par)
    out, cur = [], []
    for s in sents:
        if cur and _wc(" ".join(cur + [s])) > max_words:
            out.append(" ".join(cur)); cur = []
        cur.append(s)
    if cur:
        out.append(" ".join(cur))
    return out


def make_fragments(text: str, min_words: int = 80, max_words: int = 250) -> List[str]:
    """Нарізає текст на фрагменти по межах абзаців/строф (не рве посеред абзацу).
    Для вашого ML-пайплайну задайте --min-words 300 --max-words 800."""
    paragraphs: List[str] = []
    for p in re.split(r"\n\s*\n", text):
        p = p.strip()
        if not p:
            continue
        paragraphs.extend(_split_long(p, max_words) if _wc(p) > max_words else [p])

    frags, cur, cur_w = [], [], 0
    for p in paragraphs:
        w = _wc(p)
        if cur and cur_w + w > max_words:
            if cur_w >= min_words:
                frags.append("\n\n".join(cur)); cur, cur_w = [], 0
        cur.append(p); cur_w += w
    if cur:
        if frags and cur_w < min_words:
            frags[-1] += "\n\n" + "\n\n".join(cur)   # короткий хвіст приєднуємо
        else:
            frags.append("\n\n".join(cur))
    return frags


# ───────────────────────── CLI ─────────────────────────

def slugify(s: str) -> str:
    return hashlib.md5(s.encode()).hexdigest()[:10]


def cmd_build(args):
    out = Path(args.out); (out / "texts").mkdir(parents=True, exist_ok=True)
    frag_path = out / "fragments.jsonl"
    report = []
    with open(args.csv, encoding="utf-8-sig") as f, \
         open(frag_path, "w", encoding="utf-8") as fw:
        for row in csv.DictReader(f):
            title, author, url = row["title"], row["author"], row["source_url"]
            pd_flag = is_public_domain(author)
            if pd_flag is not True and not args.include_protected:
                report.append((title, "SKIP: авторське право/невідомо (--include-protected)"))
                continue
            try:
                text = get_work_text(url)
            except Exception as e:
                report.append((title, f"ERROR: {e}")); continue
            if len(text.split()) < 40:
                report.append((title, "SKIP: замало тексту (змінилась розмітка?)")); continue
            wid = slugify(url)
            (out / "texts" / f"{wid}.txt").write_text(text, encoding="utf-8")
            for i, fr in enumerate(make_fragments(text, args.min_words, args.max_words)):
                fw.write(json.dumps({
                    "work_id": wid, "fragment_index": i, "author": author,
                    "title": title, "year": row.get("year"), "genre": row.get("genre"),
                    "source_url": url, "words": _wc(fr), "text": fr,
                }, ensure_ascii=False) + "\n")
            report.append((title, f"OK ({len(text.split())} слів)"))
            time.sleep(REQUEST_DELAY)
    for t, s in report:
        print(f"{s:<60} {t}")
    print(f"\nФрагменти: {frag_path}")


def cmd_sample(args):
    path = Path(args.corpus) / "fragments.jsonl"
    items = [json.loads(l) for l in open(path, encoding="utf-8")]
    items = [i for i in items if args.min_words <= i["words"] <= args.max_words]
    if args.genre:
        items = [i for i in items if i["genre"] == args.genre]
    it = random.choice(items)
    print(f"— {it['author']}, «{it['title']}»\n\n{it['text']}")


def cmd_url(args):
    text = get_work_text(args.url)
    print(text[:3000]); print(f"\n[... всього {len(text.split())} слів]")
    for i, fr in enumerate(make_fragments(text)[:3]):
        print(f"\n=== fragment {i} ({_wc(fr)} слів) ===\n{fr[:500]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("build"); b.add_argument("csv"); b.add_argument("--out", default="corpus")
    b.add_argument("--min-words", type=int, default=80); b.add_argument("--max-words", type=int, default=250)
    b.add_argument("--include-protected", action="store_true",
                   help="також обробляти твори, що ще під авторським правом")
    b.set_defaults(fn=cmd_build)
    s = sp.add_parser("sample"); s.add_argument("corpus")
    s.add_argument("--min-words", type=int, default=0); s.add_argument("--max-words", type=int, default=10**6)
    s.add_argument("--genre"); s.set_defaults(fn=cmd_sample)
    u = sp.add_parser("url"); u.add_argument("url"); u.set_defaults(fn=cmd_url)
    args = ap.parse_args(); args.fn(args)


if __name__ == "__main__":
    main()