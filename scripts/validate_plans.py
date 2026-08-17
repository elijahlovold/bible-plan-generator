"""Validate Bible-Plan-*.csv files in the repo root.

Checks, per file:
  1. Exactly 365 lines (one reading day per non-leap year, no header row).
  2. Every line parses under the same passage grammar todays-notes uses
     (kept in sync in plan_io.parse_passage_line / split_ref - todays-notes
     itself now lives in the dotfiles repo), so a plan that passes here is
     guaranteed usable by todays-notes.
  3. Every book/chapter reference resolves to a real chapter in
     bible_kjv.txt.
  4. Across the whole file, every one of the Bible's 1189 chapters is
     covered exactly once - no gaps, no duplicates, no out-of-range
     references.

Exits 0 if every discovered Bible-Plan-*.csv passes all checks, 1 otherwise.
"""

import sys

from bible_data import BOOK_ORDER, parse_chapters, verify_canonical_set
from plan_io import REPO_ROOT, expand_passage, parse_passage_line

DAYS_PER_YEAR = 365


def validate_file(path, chapter_counts) -> list[str]:
    problems = []

    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) != DAYS_PER_YEAR:
        problems.append(f"expected {DAYS_PER_YEAR} lines, found {len(lines)}")

    seen = set()
    dupes = []
    for lineno, line in enumerate(lines, start=1):
        if not line.strip():
            problems.append(f"line {lineno}: blank")
            continue
        try:
            for passage in parse_passage_line(line):
                for pair in expand_passage(passage, chapter_counts):
                    if pair in seen:
                        dupes.append((lineno, pair))
                    seen.add(pair)
        except ValueError as e:
            problems.append(f"line {lineno}: {e} (raw: {line!r})")

    expected = {(book, c) for book in BOOK_ORDER for c in range(1, chapter_counts[book] + 1)}
    missing = expected - seen
    extra = seen - expected

    if dupes:
        problems.append(f"{len(dupes)} duplicate chapter(s), e.g. {dupes[:5]}")
    if missing:
        problems.append(f"{len(missing)} missing chapter(s), e.g. {sorted(missing)[:5]}")
    if extra:
        problems.append(f"{len(extra)} unexpected chapter(s), e.g. {sorted(extra)[:5]}")

    return problems


def main() -> int:
    chapters = parse_chapters()
    by_book = verify_canonical_set(chapters)
    chapter_counts = {book: len(chaps) for book, chaps in by_book.items()}

    plan_files = sorted(REPO_ROOT.glob("Bible-Plan-*.csv"))
    if not plan_files:
        print(f"No Bible-Plan-*.csv files found in {REPO_ROOT}")
        return 1

    all_ok = True
    for path in plan_files:
        problems = validate_file(path, chapter_counts)
        if problems:
            all_ok = False
            print(f"FAIL {path.name}")
            for p in problems:
                print(f"  - {p}")
        else:
            print(f"OK   {path.name} (365 days, 1189/1189 chapters, todays-notes-parsable)")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
