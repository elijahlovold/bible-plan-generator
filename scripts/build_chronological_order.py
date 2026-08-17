"""Build chronological_order.json: a flat, ordered list of every (book, chapter)
in the Bible, sequenced by when the events/writings occurred rather than by
canonical book order.

Source: Blue Letter Bible's "Daily Bible Reading Program - Chronological Plan"
(https://www.blueletterbible.org/assets/pdf/dbrp/1Yr_ChronologicalPlan.pdf),
which lists 365 numbered entries such as:

    1. Genesis 1-3
    4. Job 1-5
    125. Psalms 1-2, 15, 22-24, 47, 68
    277. Matthew 3; Mark 1; Luke 3

Reference chronology (which events happened when, and therefore which chapter
follows which) is treated as a factual ordering, not the plan's own pacing:
this script only extracts *order*, then reading_plans.py does its own
verse-balanced distribution across the days of the year. The raw scraped
entries live in data/chronological_order_raw.json for provenance; this script
turns them into data/chronological_order.json (a flat list of "Book N" chapter
tokens) and validates that every one of the 66 books' chapters appears exactly
once.
"""

import json
import os
import re

from bible_data import BOOK_ORDER, parse_chapters, verify_canonical_set

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
RAW_FILE = os.path.join(DATA_DIR, "chronological_order_raw.json")
OUT_FILE = os.path.join(DATA_DIR, "chronological_order.json")

# A handful of entries abbreviate a run of single-chapter books to a shared
# suffix, e.g. "2, 3 John" (= 2 John; 3 John) or "1 & 2 Thessalonians".
# BOOK_ORDER gives us the real book names to expand these against.
_BOOK_BY_BASE = {}
for _name in BOOK_ORDER:
    _m = re.match(r"^([1-3]) (.+)$", _name)
    if _m:
        _BOOK_BY_BASE.setdefault(_m.group(2), []).append(_name)

_CHAPTER_SPEC_RE = re.compile(r"^\d+(-\d+)?$")


def _books_sorted_desc():
    return sorted(BOOK_ORDER, key=len, reverse=True)


def _match_book(token, known_books):
    """If token starts with a known book name, return (book, remainder)."""
    # BLB uses singular "Psalm N" for single-chapter references to Psalms.
    if token == "Psalm" or token.startswith("Psalm "):
        token = "Psalms" + token[len("Psalm"):]
    for book in known_books:
        if token == book:
            return book, ""
        if token.startswith(book + " "):
            return book, token[len(book):].strip()
    return None, None


def _expand_chapter_spec(spec, n_chapters):
    """'', '6', or '6-7' -> list of chapter ints."""
    if spec == "":
        return list(range(1, n_chapters + 1))
    if "-" in spec:
        lo, hi = spec.split("-")
        return list(range(int(lo), int(hi) + 1))
    return [int(spec)]


def parse_entry(text, chapter_counts, known_books):
    """Parse one BLB entry's text into a list of (book, chapter) tuples."""
    text = text.replace(" & ", ", ")
    result = []
    for group in text.split(";"):
        tokens = [t.strip() for t in group.split(",") if t.strip()]
        active_book = None
        pending_prefixes = []  # bare "1" / "2" waiting for a base name, e.g. "2, 3 John"
        for token in tokens:
            book, remainder = _match_book(token, known_books)
            if book is not None:
                # Flush any pending bare-digit prefixes against this book's base name.
                m = re.match(r"^([1-3]) (.+)$", book)
                if pending_prefixes and m:
                    base = m.group(2)
                    for digit in pending_prefixes:
                        alt_book = f"{digit} {base}"
                        if alt_book not in chapter_counts:
                            raise ValueError(f"Cannot resolve prefix {digit!r} against {book!r} in {text!r}")
                        result.extend((alt_book, c) for c in _expand_chapter_spec("", chapter_counts[alt_book]))
                pending_prefixes = []
                active_book = book
                result.extend((book, c) for c in _expand_chapter_spec(remainder, chapter_counts[book]))
                continue

            if _CHAPTER_SPEC_RE.match(token):
                if active_book is not None:
                    result.extend((active_book, c) for c in _expand_chapter_spec(token, chapter_counts[active_book]))
                elif re.match(r"^[1-3]$", token):
                    pending_prefixes.append(token)
                else:
                    raise ValueError(f"Chapter spec {token!r} with no active book in {text!r}")
                continue

            raise ValueError(f"Could not parse token {token!r} in entry {text!r}")

        if pending_prefixes:
            raise ValueError(f"Unresolved bare book-number prefixes {pending_prefixes} in {text!r}")

    return result


def build():
    chapters = parse_chapters()
    by_book = verify_canonical_set(chapters)
    chapter_counts = {book: len(chaps) for book, chaps in by_book.items()}
    known_books = _books_sorted_desc()

    entries = json.load(open(RAW_FILE))
    order = []
    for num, text in entries:
        try:
            order.extend(parse_entry(text, chapter_counts, known_books))
        except ValueError as e:
            raise ValueError(f"Entry {num} ({text!r}): {e}") from e

    # Validate: every canonical chapter appears exactly once.
    expected = {(book, c) for book, chaps in by_book.items() for c in chaps}
    seen = set()
    dupes = []
    for pair in order:
        if pair in seen:
            dupes.append(pair)
        seen.add(pair)
    missing = expected - seen
    extra = seen - expected
    if dupes or missing or extra:
        raise ValueError(
            f"Chronological order validation failed: "
            f"{len(dupes)} duplicates {dupes[:5]}, "
            f"{len(missing)} missing {sorted(missing)[:5]}, "
            f"{len(extra)} unexpected {sorted(extra)[:5]}"
        )
    assert len(order) == len(expected) == 1189

    os.makedirs(DATA_DIR, exist_ok=True)
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump([f"{b}|{c}" for b, c in order], f, indent=1)
    print(f"Wrote {len(order)} chapters to {OUT_FILE}")


if __name__ == "__main__":
    build()
