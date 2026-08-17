"""Shared helpers for reading bible_kjv.txt and computing per-chapter statistics."""

import os
import re

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIBLE_FILE = os.path.join(REPO_ROOT, "bible_kjv.txt")

# Canonical Bible order, used both as the "linear" reading order and to
# tell OT books apart from NT books for the "split" plans.
OT_BOOKS = [
    "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua",
    "Judges", "Ruth", "1 Samuel", "2 Samuel", "1 Kings", "2 Kings",
    "1 Chronicles", "2 Chronicles", "Ezra", "Nehemiah", "Esther", "Job",
    "Psalms", "Proverbs", "Ecclesiastes", "Song of Solomon", "Isaiah",
    "Jeremiah", "Lamentations", "Ezekiel", "Daniel", "Hosea", "Joel",
    "Amos", "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah",
    "Haggai", "Zechariah", "Malachi",
]

NT_BOOKS = [
    "Matthew", "Mark", "Luke", "John", "Acts", "Romans", "1 Corinthians",
    "2 Corinthians", "Galatians", "Ephesians", "Philippians", "Colossians",
    "1 Thessalonians", "2 Thessalonians", "1 Timothy", "2 Timothy", "Titus",
    "Philemon", "Hebrews", "James", "1 Peter", "2 Peter", "1 John",
    "2 John", "3 John", "Jude", "Revelation",
]

BOOK_ORDER = OT_BOOKS + NT_BOOKS

_CHAPTER_HEADING_RE = re.compile(r"^([1-3]?\s?[A-Za-z]+(?:\s[A-Za-z]+)*)\s+(\d+)$")


def parse_chapters(bible_file=BIBLE_FILE):
    """Return an ordered list of {"book", "chapter", "verses", "words"} dicts,
    one per chapter, in the order they appear in bible_kjv.txt (i.e.
    canonical/linear order). Verse and word counts are the reading-load
    statistics used to balance plans and to plot daily load."""
    chapters = []
    with open(bible_file, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.strip("\r\n")
            m = _CHAPTER_HEADING_RE.match(line)
            # Heading lines are short, standalone "Book Chapter" lines - guard
            # against verse text that happens to start with a number-like word.
            if m and line == f"{m.group(1)} {m.group(2)}":
                book, chap = m.group(1).strip(), int(m.group(2))
                chapters.append({"book": book, "chapter": chap, "verses": 0, "words": 0})
            elif line and chapters and line.lstrip()[:1].isdigit():
                # A new verse: first whitespace-separated token is the verse
                # number, the rest is text.
                chapters[-1]["verses"] += 1
                chapters[-1]["words"] += len(line.split()) - 1
            elif line and chapters:
                # Wrapped continuation of the previous verse's text.
                chapters[-1]["words"] += len(line.split())
    return chapters


def chapters_by_book(chapters, stat="verses"):
    """book -> {chapter_num: value}, where value is chapters[i][stat]
    (e.g. "verses" or "words")."""
    by_book = {}
    for c in chapters:
        by_book.setdefault(c["book"], {})[c["chapter"]] = c[stat]
    return by_book


def verify_canonical_set(chapters):
    """Sanity check that parse_chapters() found every book in BOOK_ORDER and
    nothing else, with contiguous 1..N chapter numbering."""
    by_book = chapters_by_book(chapters)
    found_books = set(by_book)
    expected_books = set(BOOK_ORDER)
    missing = expected_books - found_books
    extra = found_books - expected_books
    if missing:
        raise ValueError(f"bible_kjv.txt missing books: {sorted(missing)}")
    if extra:
        raise ValueError(f"bible_kjv.txt has unexpected books: {sorted(extra)}")
    for book, chaps in by_book.items():
        expected = set(range(1, len(chaps) + 1))
        if set(chaps) != expected:
            raise ValueError(f"{book} chapters not contiguous 1..{len(chaps)}: {sorted(chaps)}")
    return by_book
