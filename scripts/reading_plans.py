"""Generate the four Bible-Plan-*.csv files.

Two independent axes:
  - order:     linear (canonical Genesis->Revelation) vs chronological
               (event order, from data/chronological_order.json)
  - structure: straight (one track through the whole Bible) vs split
               (OT and NT read concurrently across the year)

Distribution across days is load-balanced by WEIGHT_STAT (default: word
count). Words are a better proxy for reading time than verse count - KJV
verses vary hugely in length (compare a genealogy verse to "Jesus wept"),
so balancing by verse count alone leaves some "short verse count, long
read" days heavier than they look. Chapters are grouped into contiguous,
adaptively-targeted buckets so every day's total weight stays close to the
day's fair share (see `distribute`). Leap days are ignored - every plan
spans a flat 365 days.

Split plans pace OT and NT independently (see `build_split_plan`), each
toward its own adaptive daily target, so both normally show up every day -
matching the original Split-Linear plan. Two adjustments on top of that:
NT compensates for OT's daily rounding error (aims a bit lower after an
OT-heavy day, a bit higher after a light one) since two independently
-rounded tracks summed are otherwise noticeably lumpier than either alone;
and if OT's chunk for a day is already a full day's worth of combined
reading by itself (an outlier chapter like Psalm 119), NT sits out that
day instead of stacking on top of it.

Output format matches the existing Bible-Plan-Split-Linear.csv: one line
per day, no header, no day number or date column, comma-separated
references with contiguous chapters collapsed into "Book N-M" ranges.
"""

import json
import os

from bible_data import BOOK_ORDER, NT_BOOKS, OT_BOOKS, chapters_by_book, parse_chapters, verify_canonical_set

DAYS_PER_YEAR = 365

# What each chapter's reading-load weight is measured in. "words" is the
# default (see module docstring); switch to "verses" to balance by raw
# verse count instead.
WEIGHT_STAT = "words"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
CHRONOLOGICAL_ORDER_FILE = os.path.join(SCRIPT_DIR, "data", "chronological_order.json")


def load_chapter_index(stat=WEIGHT_STAT):
    """book -> {chapter_num: weight}, weight = chapters[i][stat]."""
    chapters = parse_chapters()
    verify_canonical_set(chapters)  # raises if bible_kjv.txt doesn't parse cleanly
    return chapters_by_book(chapters, stat=stat)


def linear_order(by_book):
    return [(book, c) for book in BOOK_ORDER for c in sorted(by_book[book])]


def chronological_order_sequence():
    raw = json.load(open(CHRONOLOGICAL_ORDER_FILE, encoding="utf-8"))
    return [tuple(item.split("|", 1)) for item in raw]


def _to_int_chapters(seq):
    return [(book, int(c)) for book, c in seq]


def distribute(items, weights, days):
    """Split `items` (in order) into `days` contiguous buckets, greedily
    keeping each day's total weight close to an adaptively recomputed
    target (remaining weight / remaining days). Self-correcting, so it
    lands on exactly `days` buckets even when len(items) < days (in which
    case many buckets come back empty) or >> days.
    """
    n = len(items)
    # When there are fewer items than days, empty days are expected and
    # desirable. When there are at least as many items as days, every day
    # must get at least one item - otherwise a single oversized chapter
    # (e.g. Psalm 119) can get deferred day after day, leaving a run of
    # empty days behind it.
    sparse = n < days
    result = []
    i = 0
    for day in range(days):
        days_left = days - day
        if days_left == 1:
            result.append(items[i:])
            i = n
            continue
        remaining_weight = sum(weights[i:])
        target = remaining_weight / days_left if days_left else 0
        bucket = []
        bucket_weight = 0
        while i < n:
            w = weights[i]
            new_weight = bucket_weight + w
            if bucket and abs(new_weight - target) >= abs(bucket_weight - target):
                break
            if not bucket and sparse and abs(w - target) >= abs(target):
                # Adding the first item overshoots more than leaving the day
                # empty would undershoot - defer it to a later day.
                break
            bucket.append(items[i])
            bucket_weight = new_weight
            i += 1
        result.append(bucket)
    assert i == n, f"{n - i} items left undistributed"
    return result


def format_day(pairs):
    """pairs: list of (book, chapter) for one day, in order. Renders e.g.
    [("Genesis",1),("Genesis",2),("Matthew",1)] as 'Genesis 1-2, Matthew 1'."""
    if not pairs:
        return ""
    segments = []
    cur_book, cur_start, cur_end = pairs[0][0], pairs[0][1], pairs[0][1]
    for book, chapter in pairs[1:]:
        if book == cur_book and chapter == cur_end + 1:
            cur_end = chapter
        else:
            segments.append((cur_book, cur_start, cur_end))
            cur_book, cur_start, cur_end = book, chapter, chapter
    segments.append((cur_book, cur_start, cur_end))

    parts = []
    last_book = None
    for book, start, end in segments:
        chapter_part = f"{start}" if start == end else f"{start}-{end}"
        if book == last_book:
            parts.append(chapter_part)
        else:
            parts.append(f"{book} {chapter_part}")
        last_book = book
    return ", ".join(parts)


def build_straight_plan(order, by_book, days=DAYS_PER_YEAR):
    weights = [by_book[book][chapter] for book, chapter in order]
    buckets = distribute(order, weights, days)
    return [format_day(bucket) for bucket in buckets]


def _pull(items, weights, idx, sparse, target, force_first=False):
    """Fill a fresh bucket from items[idx:] using the same closest-fit rule
    as distribute()'s inner loop, toward `target` alone. force_first skips
    the sparse-defer check for the first item only, so a caller can prevent
    an oversized item from blocking indefinitely while target slowly
    catches up (see build_split_plan's MAX_NT_GAP)."""
    bucket, bucket_weight = [], 0
    n = len(items)
    while idx < n:
        w = weights[idx]
        new_weight = bucket_weight + w
        if bucket and abs(new_weight - target) >= abs(bucket_weight - target):
            break
        if not bucket and sparse and not force_first and abs(w - target) >= abs(target):
            break
        bucket.append(items[idx])
        bucket_weight = new_weight
        idx += 1
        force_first = False
    return idx, bucket, bucket_weight


def build_split_plan(order, by_book, days=DAYS_PER_YEAR):
    """OT and NT are paced independently, each toward its own adaptive daily
    target (same as build_straight_plan would give each alone) - so both
    show up most days, the way the original Split-Linear plan does. The one
    coupling between them: if today's OT chunk contains a single chapter
    that's already a full day's worth of combined reading by itself (an
    outlier like Psalm 119 - a handful of chapters in the whole Bible reach
    this), NT sits out that day rather than stacking on top of it. This is
    checked against individual chapters, not the day's OT total, since
    ordinary bundling of 2-3 average chapters can add up to a similar total
    without any one of them being unusual.

    NT's own day-to-day pacing also defers on oversized-relative-to-target
    chapters (see distribute()'s "sparse" case) - but since NT's adaptive
    target recomputes slowly (remaining weight / remaining days), a single
    moderately-long chapter (not a Psalm-119-scale outlier, just longer
    than average) can otherwise block the whole track for weeks while the
    target creeps up to twice that chapter's size. MAX_NT_GAP bounds that:
    after skipping NT this many days in a row, the next day takes NT's next
    chapter regardless of fit.
    """
    MAX_NT_GAP = 1

    ot_order = [(b, c) for b, c in order if b in OT_BOOKS]
    nt_order = [(b, c) for b, c in order if b in NT_BOOKS]
    ot_weights = [by_book[b][c] for b, c in ot_order]
    nt_weights = [by_book[b][c] for b, c in nt_order]
    n_ot, n_nt = len(ot_order), len(nt_order)
    # What a normal day's total reading (both tracks combined) looks like -
    # the bar a single OT chapter has to clear on its own to bump NT.
    combined_avg_target = (sum(ot_weights) + sum(nt_weights)) / days
    # OT alone outnumbers the days in the year, so it must contribute
    # whenever it's given the chance; NT alone doesn't, so it's allowed to
    # sit out a day on its own pacing too (see distribute()'s "sparse"
    # comment) - independent of the Psalm-119-style override above.
    ot_sparse = n_ot < days
    nt_sparse = n_nt < days

    oi = ni = 0
    nt_gap = 0
    lines = []
    for day in range(days):
        days_left = days - day
        if days_left == 1:
            bucket = ot_order[oi:] + nt_order[ni:]
            oi, ni = n_ot, n_nt
            lines.append(format_day(bucket))
            continue

        ot_target = sum(ot_weights[oi:]) / days_left
        oi_start = oi
        oi, ot_bucket, ot_actual = _pull(ot_order, ot_weights, oi, ot_sparse, ot_target)
        has_outlier_chapter = max(ot_weights[oi_start:oi]) >= combined_avg_target

        nt_bucket = []
        if ni < n_nt and not has_outlier_chapter:
            # NT is the flexible track (it can always skip a day), so let it
            # absorb OT's rounding error for the day instead of chasing its
            # own independent target blindly: if OT ran over today, NT aims
            # lower to bring the combined total back toward the fair share;
            # if OT ran under, NT aims higher to help fill the gap. Without
            # this, two independently-rounded tracks summed have noticeably
            # more day-to-day variance than either alone.
            nt_target = sum(nt_weights[ni:]) / days_left - (ot_actual - ot_target)
            # Don't let the MAX_NT_GAP catch-up force stack NT onto a day
            # that's already running heavy from OT's own overshoot - that
            # would create exactly the compounding-variance days the
            # compensation above is trying to avoid. Let it wait one more.
            force_first = nt_gap >= MAX_NT_GAP and ot_actual < combined_avg_target
            ni, nt_bucket, _ = _pull(nt_order, nt_weights, ni, nt_sparse, nt_target, force_first=force_first)
        nt_gap = 0 if nt_bucket else nt_gap + 1

        lines.append(format_day(ot_bucket + nt_bucket))

    assert oi == n_ot and ni == n_nt
    return lines


def write_plan(lines, filename):
    path = os.path.join(REPO_ROOT, filename)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for line in lines:
            f.write(line + "\n")
    print(f"Wrote {len(lines)} days to {path}")


def main():
    by_book = load_chapter_index()
    lin_order = linear_order(by_book)
    chrono_order = _to_int_chapters(chronological_order_sequence())

    write_plan(build_straight_plan(lin_order, by_book), "Bible-Plan-Linear.csv")
    write_plan(build_straight_plan(chrono_order, by_book), "Bible-Plan-Chronological.csv")
    write_plan(build_split_plan(lin_order, by_book), "Bible-Plan-Split-Linear.csv")
    write_plan(build_split_plan(chrono_order, by_book), "Bible-Plan-Split-Chronological.csv")


if __name__ == "__main__":
    main()
