import argparse
import json
import re
import html
from pathlib import Path
from collections import Counter


# ============================================================
# CONFIG
# ============================================================

DEFAULT_INPUT = "fragments.jsonl"
DEFAULT_OUTPUT = "clean_fragments.jsonl"
DEFAULT_REVIEW = "review_fragments.jsonl"
DEFAULT_REPORT = "cleaning_report.json"


# Мінімальна/максимальна довжина художнього тексту.
# Це НЕ кількість слів із початкового dataset.
MIN_WORDS = 80
MAX_WORDS = 1000


# Службові заголовки, після яких текст далі вже не є
# художнім фрагментом.
HARD_CUTOFF_PATTERNS = [
    r"^\s*джерела\s+тексту\s*:?",
    r"^\s*джерело\s+тексту\s*:?",
    r"^\s*подається\s+за\s+виданням\s*:?",
    r"^\s*подається\s+за\s+збіркою\s*:?",
    r"^\s*подається\s+за\s+текстом\s*:?",
    r"^\s*примітки\s*:?",
    r"^\s*література\s*:?",
    r"^\s*бібліографія\s*:?",
    r"^\s*коментар\s*:?",
    r"^\s*коментарі\s*:?",
]


# Службові фрази, характерні для опису твору,
# а не для самого художнього тексту.
COMMENTARY_PATTERNS = [
    r"^\s*вперше\s+опубліковано\b",
    r"^\s*уперше\s+опубліковано\b",
    r"^\s*твір\s+продовжували\s+переписувати\b",
    r"^\s*твір\s+перекладено\b",
    r"^\s*датується\s+за\s+цим\s+автографом\b",
    r"^\s*автограф\b",
    r"^\s*первісний\s+автограф\b",
    r"^\s*подається\s+за\b",
    r"^\s*джерела\s+тексту\b",
]


# Рядки, які є типовими технічними маркерами PDF/сторінок.
PAGE_MARKER_PATTERNS = [
    r"^\s*\d+\s*[сc]\.?\s*$",          # 1 с.
    r"^\s*[сc]\.\s*\d+\s*$",           # с. 1
    r"^\s*\d+\s*$",                    # сам номер сторінки
    r"^\s*сторінка\s+\d+\s*$",
    r"^\s*page\s+\d+\s*$",
    r"^\s*\(продовження\s+на\s+наступній\s+сторінці\)\s*$",
    r"^\s*продовження\s+на\s+наступній\s+сторінці\s*$",
]


# Часто зустрічаються OCR/PDF-сміттєві символи.
DASH_TRANSLATIONS = {
    "\u2013": "–",
    "\u2014": "—",
    "\u2212": "−",
    "\u00ad": "",
}


# ============================================================
# BASIC HELPERS
# ============================================================

def normalize_unicode(text: str) -> str:
    """
    Базова нормалізація символів.
    Не змінюємо українські літери та пунктуацію.
    """
    text = html.unescape(text)

    for old, new in DASH_TRANSLATIONS.items():
        text = text.replace(old, new)

    # Прибираємо zero-width characters.
    text = text.replace("\u200b", "")
    text = text.replace("\u200c", "")
    text = text.replace("\u200d", "")
    text = text.replace("\ufeff", "")

    return text


def strip_html(text: str) -> str:
    """
    Прибирає HTML/XML теги, якщо вони випадково залишилися
    у dataset.
    """
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</p\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<p[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)

    return html.unescape(text)


def normalize_whitespace(text: str) -> str:
    """
    Нормалізує пробіли, але зберігає абзаци.
    """

    # Windows / old Mac line endings
    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    # Табуляції -> пробіли
    text = text.replace("\t", " ")

    # Кілька пробілів -> один
    text = re.sub(r"[ ]{2,}", " ", text)

    # Прибираємо пробіли на початку/кінці рядків
    lines = [
        line.strip()
        for line in text.split("\n")
    ]

    # Не більше одного порожнього рядка між абзацами
    result = []
    previous_empty = False

    for line in lines:
        if not line:
            if not previous_empty:
                result.append("")
            previous_empty = True
        else:
            result.append(line)
            previous_empty = False

    return "\n".join(result).strip()


def word_count(text: str) -> int:
    """
    Підрахунок слів.
    Для українського художнього тексту цього достатньо
    для validation.
    """
    return len(re.findall(r"\b[\w’'-]+\b", text, flags=re.UNICODE))


def is_page_marker(line: str) -> bool:
    for pattern in PAGE_MARKER_PATTERNS:
        if re.match(pattern, line, flags=re.IGNORECASE):
            return True

    return False


def is_hard_cutoff(line: str) -> bool:
    for pattern in HARD_CUTOFF_PATTERNS:
        if re.match(pattern, line, flags=re.IGNORECASE):
            return True

    return False


def is_commentary_line(line: str) -> bool:
    for pattern in COMMENTARY_PATTERNS:
        if re.match(pattern, line, flags=re.IGNORECASE):
            return True

    return False


# ============================================================
# TITLE / AUTHOR REMOVAL
# ============================================================

def remove_leading_metadata(lines, title, author):
    """
    Видаляє дублікати title/author на початку text.

    Наприклад:

        Каменярі
        Іван Франко
        Я бачив дивний сон...

    перетворюється на:

        Я бачив дивний сон...
    """

    title = normalize_whitespace(str(title or ""))
    author = normalize_whitespace(str(author or ""))

    cleaned = list(lines)

    # Максимум кілька перших рядків перевіряємо.
    # Не видаляємо title/author десь усередині художнього тексту.
    for _ in range(4):
        if not cleaned:
            break

        current = cleaned[0].strip()

        if not current:
            cleaned.pop(0)
            continue

        if title and current.casefold() == title.casefold():
            cleaned.pop(0)
            continue

        if author and current.casefold() == author.casefold():
            cleaned.pop(0)
            continue

        break

    return cleaned


# ============================================================
# SPECIAL HANDLING FOR VARIANTS
# ============================================================

def remove_variant_lines(lines):
    """
    Видаляє очевидні редакторські варіанти:

        Було: старий варіант

    Важливо:
    ми НЕ видаляємо наступний рядок автоматично.

    Наприклад:

        Було: Було видно, було чутно
        Було видно, було чути

    залишиться:

        Було видно, було чути

    Це відповідає принципу:
    краще зберегти потенційно правильний художній рядок,
    ніж видалити його помилково.
    """

    result = []

    for line in lines:
        stripped = line.strip()

        if re.match(r"^\s*було\s*:", stripped, flags=re.IGNORECASE):
            continue

        # Деякі джерела можуть використовувати:
        # Варіант:
        # Варіанти:
        # Редакція:
        if re.match(
            r"^\s*(варіант|варіанти|редакція)\s*:",
            stripped,
            flags=re.IGNORECASE
        ):
            continue

        result.append(line)

    return result


# ============================================================
# CUT COMMENTARY
# ============================================================

def cut_at_commentary(lines):
    """
    Якщо зустріли жорсткий службовий заголовок,
    обрізаємо весь текст після нього.

    Наприклад:

        ... художній текст

        Джерела тексту:
        ...

    -> залишиться тільки художній текст.
    """

    result = []

    for line in lines:
        if is_hard_cutoff(line):
            break

        result.append(line)

    return result


# ============================================================
# REMOVE PDF ARTIFACTS
# ============================================================

def remove_pdf_artifacts(lines):
    """
    Прибирає номери сторінок та технічні маркери PDF.
    """

    result = []

    for line in lines:
        if is_page_marker(line):
            continue

        result.append(line)

    return result


# ============================================================
# DUPLICATE / PAGE CONTINUATION
# ============================================================

def remove_inline_artifacts(lines):
    """
    Деякі PDF містять службові вставки прямо між абзацами.
    """

    result = []

    for line in lines:
        stripped = line.strip()

        # Продовження на наступній сторінці
        if re.match(
            r"^\(?\s*продовження\s+на\s+наступній\s+сторінці\s*\)?$",
            stripped,
            flags=re.IGNORECASE
        ):
            continue

        # Типовий PDF footer/header
        if re.match(
            r"^\s*www\.[^\s]+$",
            stripped,
            flags=re.IGNORECASE
        ):
            continue

        result.append(line)

    return result


# ============================================================
# MAIN CLEANING
# ============================================================

def clean_text(raw_text, title, author):
    """
    Повний pipeline очищення одного text.
    """

    text = raw_text or ""

    # 1. Unicode
    text = normalize_unicode(text)

    # 2. HTML
    text = strip_html(text)

    # 3. Normalize line endings
    text = normalize_whitespace(text)

    lines = [
        line.strip()
        for line in text.split("\n")
    ]

    # 4. PDF artifacts
    lines = remove_pdf_artifacts(lines)

    # 5. Remove title / author duplicates
    lines = remove_leading_metadata(
        lines,
        title=title,
        author=author
    )

    # 6. Remove editorial variant lines
    lines = remove_variant_lines(lines)

    # 7. Remove inline PDF artifacts
    lines = remove_inline_artifacts(lines)

    # 8. Cut bibliography/commentary after hard marker
    lines = cut_at_commentary(lines)

    # 9. Final normalization
    text = "\n".join(lines)
    text = normalize_whitespace(text)

    return text


# ============================================================
# VALIDATION
# ============================================================

def validate_fragment(record, cleaned_text):
    """
    Перевіряє, чи можна відправляти fragment у ML.

    Повертає:
        {
            "valid": bool,
            "needs_review": bool,
            "reasons": [...]
        }
    """

    reasons = []

    if not cleaned_text:
        reasons.append("empty_text")

        return {
            "valid": False,
            "needs_review": False,
            "reasons": reasons
        }

    words = word_count(cleaned_text)

    if words < MIN_WORDS:
        reasons.append(
            f"too_short:{words}_words"
        )

    if words > MAX_WORDS:
        reasons.append(
            f"too_long:{words}_words"
        )

    # --------------------------------------------------------
    # Commentary detection
    # --------------------------------------------------------

    original_text = record.get("text", "")

    commentary_hits = 0

    for pattern in COMMENTARY_PATTERNS:
        if re.search(
            pattern,
            original_text,
            flags=re.IGNORECASE | re.MULTILINE
        ):
            commentary_hits += 1

    # Якщо в оригіналі багато службових ознак,
    # але після cleaning текст все одно залишився —
    # краще віддати на review.
    if commentary_hits >= 2:
        reasons.append(
            f"commentary_markers:{commentary_hits}"
        )

    # --------------------------------------------------------
    # Bibliographic density
    # --------------------------------------------------------

    bibliographic_patterns = [
        r"\b\d{4}\b",
        r"\bт\.\s*\d+\b",
        r"\bс\.\s*\d+",
        r"\b№\s*\d+",
        r"\bК\.\s*:",
        r"\bСПб\.",
        r"\bЛьвів\b",
        r"\bКиїв\b",
    ]

    bibliographic_hits = sum(
        len(re.findall(
            pattern,
            cleaned_text,
            flags=re.IGNORECASE
        ))
        for pattern in bibliographic_patterns
    )

    # Якщо текст дуже короткий і при цьому має
    # багато бібліографічних ознак — майже напевно
    # це не художній фрагмент.
    if words > 0 and words < 250 and bibliographic_hits >= 5:
        reasons.append(
            f"possible_bibliographic_text:{bibliographic_hits}"
        )

    # --------------------------------------------------------
    # Suspicious technical content
    # --------------------------------------------------------

    technical_patterns = [
        r"\bавтограф\b",
        r"\bрукопис\b",
        r"\bвидання\b",
        r"\bджерел[аи]\b",
        r"\bподається\b",
        r"\bопубліковано\b",
        r"\bбібліограф",
        r"\bпримітк",
    ]

    technical_hits = sum(
        len(re.findall(
            pattern,
            cleaned_text,
            flags=re.IGNORECASE
        ))
        for pattern in technical_patterns
    )

    if technical_hits >= 3:
        reasons.append(
            f"possible_editorial_text:{technical_hits}"
        )

    # --------------------------------------------------------
    # Strange text density
    # --------------------------------------------------------

    # Дуже багато цифр у художньому тексті — підозріло.
    digits = len(re.findall(r"\d", cleaned_text))

    if words > 0 and digits / max(len(cleaned_text), 1) > 0.03:
        reasons.append("high_digit_density")

    # --------------------------------------------------------
    # Final decision
    # --------------------------------------------------------

    fatal_reasons = {
        "empty_text"
    }

    has_fatal = any(
        reason in fatal_reasons
        for reason in reasons
    )

    # too_short/too_long самі по собі не означають,
    # що текст неправильний. Але для ML ми його
    # не беремо автоматично.
    length_problem = any(
        reason.startswith("too_short:")
        or reason.startswith("too_long:")
        for reason in reasons
    )

    if has_fatal:
        valid = False
        needs_review = False

    elif length_problem:
        valid = False
        needs_review = True

    elif any(
        reason.startswith("possible_")
        or reason.startswith("commentary_markers:")
        or reason == "high_digit_density"
        for reason in reasons
    ):
        valid = False
        needs_review = True

    else:
        valid = True
        needs_review = False

    return {
        "valid": valid,
        "needs_review": needs_review,
        "reasons": reasons
    }


# ============================================================
# RECORD PROCESSING
# ============================================================

def process_record(record):
    """
    Обробляє один JSON record.
    """

    cleaned = clean_text(
        raw_text=record.get("text", ""),
        title=record.get("title", ""),
        author=record.get("author", "")
    )

    validation = validate_fragment(
        record,
        cleaned
    )

    result = {
        "work_id": record.get("work_id"),
        "fragment_index": record.get("fragment_index"),
        "author": record.get("author"),
        "title": record.get("title"),
        "year": record.get("year"),
        "genre": record.get("genre"),
        "source_url": record.get("source_url"),

        # Для ML нам вже не потрібен старий words.
        # Рахуємо його заново після cleaning.
        "words": word_count(cleaned),

        "text": cleaned,
    }

    return result, validation


# ============================================================
# DUPLICATE DETECTION
# ============================================================

def normalize_for_duplicate_detection(text):
    """
    Робить текст придатним для пошуку повних дублікатів.
    """

    text = text.lower()

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    text = re.sub(
        r"[^\w\s]",
        "",
        text,
        flags=re.UNICODE
    )

    return text.strip()


def detect_duplicates(records):
    """
    Повертає індекси дублікатів.
    """

    seen = {}
    duplicates = []

    for index, record in enumerate(records):
        key = normalize_for_duplicate_detection(
            record["text"]
        )

        if not key:
            continue

        if key in seen:
            duplicates.append({
                "index": index,
                "duplicate_of": seen[key]
            })
        else:
            seen[key] = index

    return duplicates


# ============================================================
# SAVE JSONL
# ============================================================

def write_jsonl(path, records):
    with open(
        path,
        "w",
        encoding="utf-8",
        newline="\n"
    ) as f:

        for record in records:
            f.write(
                json.dumps(
                    record,
                    ensure_ascii=False
                )
                + "\n"
            )


# ============================================================
# MAIN
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description=(
            "Clean and validate RoadToHeal fragments.jsonl "
            "before ML processing."
        )
    )

    parser.add_argument(
        "--input",
        default=DEFAULT_INPUT,
        help="Input JSONL file"
    )

    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help="Clean JSONL output"
    )

    parser.add_argument(
        "--review",
        default=DEFAULT_REVIEW,
        help="Suspicious fragments JSONL"
    )

    parser.add_argument(
        "--report",
        default=DEFAULT_REPORT,
        help="Cleaning report JSON"
    )

    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output)
    review_path = Path(args.review)
    report_path = Path(args.report)

    if not input_path.exists():
        raise FileNotFoundError(
            f"Input file not found: {input_path}"
        )

    # --------------------------------------------------------
    # Read
    # --------------------------------------------------------

    records = []

    invalid_json = 0

    with open(
        input_path,
        "r",
        encoding="utf-8"
    ) as f:

        for line_number, line in enumerate(f, start=1):

            line = line.strip()

            if not line:
                continue

            try:
                record = json.loads(line)
                records.append(record)

            except json.JSONDecodeError as exc:
                invalid_json += 1

                print(
                    f"[ERROR] Invalid JSON at line "
                    f"{line_number}: {exc}"
                )

    # --------------------------------------------------------
    # Process
    # --------------------------------------------------------

    clean_records = []
    review_records = []

    reason_counter = Counter()

    genre_counter = Counter()
    author_counter = Counter()

    for record in records:

        cleaned_record, validation = process_record(
            record
        )

        for reason in validation["reasons"]:
            reason_counter[reason] += 1

        if validation["valid"]:

            clean_records.append(
                cleaned_record
            )

            genre_counter[
                cleaned_record.get("genre", "unknown")
            ] += 1

            author_counter[
                cleaned_record.get("author", "unknown")
            ] += 1

        elif validation["needs_review"]:

            review_record = dict(
                cleaned_record
            )

            review_record["_review"] = {
                "reasons": validation["reasons"]
            }

            review_records.append(
                review_record
            )

    # --------------------------------------------------------
    # Duplicate detection
    # --------------------------------------------------------

    duplicates = detect_duplicates(
        clean_records
    )

    duplicate_indices = {
        item["index"]
        for item in duplicates
    }

    duplicate_records = []

    for index in sorted(
        duplicate_indices,
        reverse=True
    ):

        duplicate_record = clean_records.pop(
            index
        )

        duplicate_record["_review"] = {
            "reasons": [
                "exact_duplicate_after_normalization"
            ]
        }

        duplicate_records.append(
            duplicate_record
        )

    # Дублікати також ідуть у review.
    review_records.extend(
        duplicate_records
    )

    # --------------------------------------------------------
    # Write
    # --------------------------------------------------------

    write_jsonl(
        output_path,
        clean_records
    )

    write_jsonl(
        review_path,
        review_records
    )

    # --------------------------------------------------------
    # Report
    # --------------------------------------------------------

    report = {
        "input_file": str(input_path),
        "output_file": str(output_path),
        "review_file": str(review_path),

        "statistics": {
            "input_records": len(records),
            "invalid_json_lines": invalid_json,
            "clean_records": len(clean_records),
            "review_records": len(review_records),
            "duplicates_removed": len(duplicates),
        },

        "reasons": dict(
            reason_counter.most_common()
        ),

        "genres_in_clean_dataset": dict(
            genre_counter.most_common()
        ),

        "authors_in_clean_dataset": dict(
            author_counter.most_common()
        ),

        "validation": {
            "min_words": MIN_WORDS,
            "max_words": MAX_WORDS
        }
    }

    with open(
        report_path,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            report,
            f,
            ensure_ascii=False,
            indent=2
        )

    # --------------------------------------------------------
    # Console output
    # --------------------------------------------------------

    print()
    print("=" * 60)
    print("RoadToHeal dataset cleaning completed")
    print("=" * 60)

    print(f"Input records:       {len(records)}")
    print(f"Clean records:       {len(clean_records)}")
    print(f"Review records:      {len(review_records)}")
    print(f"Duplicates removed:  {len(duplicates)}")
    print(f"Invalid JSON lines:  {invalid_json}")

    print()
    print("Output:")
    print(f"  ML dataset: {output_path}")
    print(f"  Review:     {review_path}")
    print(f"  Report:     {report_path}")

    if reason_counter:
        print()
        print("Review reasons:")

        for reason, count in reason_counter.most_common():
            print(f"  {reason}: {count}")


if __name__ == "__main__":
    main()