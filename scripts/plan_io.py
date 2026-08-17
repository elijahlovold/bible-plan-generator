"""Shared helpers for reading a Bible-Plan-*.csv into (book, chapter) pairs.

The passage grammar below (split_ref / parse_passage_line) must stay in sync
with the identically-named functions in todays-notes (now in the dotfiles
repo, not here) - it's duplicated rather than imported since the two repos
aren't guaranteed to sit next to each other on disk.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PASSAGE_RE = re.compile(
    r"\s*((?:[1-3]\s+)?[A-Za-z]+(?:\s+[A-Za-z]+)*)?"
    r"\s*(\d+(?:-\d+)?)?\s*"
)


def split_ref(ref: str, last_book: str | None) -> tuple[str, str | None]:
    """Parse one comma-separated passage entry, e.g. 'Genesis 1-2' or a
    bare '94' that continues the previous entry's book."""
    match = PASSAGE_RE.fullmatch(ref)
    if not match:
        raise ValueError(f"Invalid passage reference: {ref!r}")

    book, chapters = match.groups()
    if book is None:
        if last_book is None:
            raise ValueError(
                f"Passage reference {ref!r} has no book and none precedes it"
            )
        book = last_book
    return book, chapters


def parse_passage_line(line: str) -> list[str]:
    """Turn a plan file's day line into a list of 'Book N' / 'Book N-M' /
    'Book' passage strings, e.g. 'Psalms 71, 94' -> ['Psalms 71', 'Psalms 94']."""
    passages = []
    last_book: str | None = None
    for entry in map(str.strip, line.split(",")):
        book, chapters = split_ref(entry, last_book)
        last_book = book
        passages.append(f"{book} {chapters}" if chapters else book)
    return passages


def expand_passage(passage: str, chapter_counts: dict) -> list[tuple[str, int]]:
    """'Genesis 1-2' -> [(Genesis,1),(Genesis,2)]; a bare 'Obadiah' -> every
    chapter of that book."""
    if " " in passage:
        book, chapters = passage.rsplit(" ", 1)
        if chapters.replace("-", "").isdigit():
            if "-" in chapters:
                lo, hi = (int(x) for x in chapters.split("-"))
            else:
                lo = hi = int(chapters)
            if book not in chapter_counts:
                raise ValueError(f"Unknown book {book!r} in passage {passage!r}")
            if not (1 <= lo <= hi <= chapter_counts[book]):
                raise ValueError(
                    f"Chapter range {lo}-{hi} out of bounds for {book} "
                    f"(has {chapter_counts[book]} chapters) in passage {passage!r}"
                )
            return [(book, c) for c in range(lo, hi + 1)]
        book = passage  # e.g. "Song of Solomon" with no chapter part matched above
    else:
        book = passage
    if book not in chapter_counts:
        raise ValueError(f"Unknown book {book!r} in passage {passage!r}")
    return [(book, c) for c in range(1, chapter_counts[book] + 1)]


def load_plan_days(path: Path, chapter_counts: dict) -> list[list[tuple[str, int]]]:
    """Parse a plan file into one list of (book, chapter) pairs per day/line."""
    days = []
    for line in path.read_text(encoding="utf-8").splitlines():
        pairs = []
        if line.strip():
            for passage in parse_passage_line(line):
                pairs.extend(expand_passage(passage, chapter_counts))
        days.append(pairs)
    return days
