# Bible Plans

![Daily reading load by plan](images/reading_load.png)

Four one-year (365-day, leap years ignored) reading plans as plain CSVs — one
line per day, no header, comma-separated references (e.g. `Genesis 1-2,
Matthew 1`). Day *N* is the plan's *N*th line.

- **Bible-Plan-Linear.csv** — canonical order (Genesis → Revelation), one track.
- **Bible-Plan-Chronological.csv** — event order, one track.
- **Bible-Plan-Split-Linear.csv** — canonical order, OT and NT read concurrently across the year.
- **Bible-Plan-Split-Chronological.csv** — event order, OT and NT read concurrently across the year.

Split plans don't force an OT chapter and an NT chapter into every single day —
OT and NT are fair-merged into one stream first (so both finish on day 365)
and *that* stream is load-balanced. A day that lands on Psalm 119 stays
OT-only; the next day picks up extra NT to catch back up.

## scripts/

- **`bible_data.py`** — parses `bible_kjv.txt` into per-chapter verse/word counts. Shared by everything else.
- **`build_chronological_order.py`** — builds `data/chronological_order.json`, the event-order sequence of all 1189 chapters (sourced from Blue Letter Bible's chronological plan, order only — pacing is our own).
- **`reading_plans.py`** — generates the four CSVs above, balanced by word count per day (`WEIGHT_STAT` in the file — words track reading time better than verse count, since KJV verse length varies wildly; set it to `"verses"` to balance by that instead).
- **`plan_io.py`** — shared helpers for reading a plan CSV back into `(book, chapter)` pairs. Its passage grammar (`parse_passage_line`/`split_ref`) is kept in sync with `todays-notes` by hand, since that script now lives in the dotfiles repo, not here.
- **`validate_plans.py`** — checks every plan: 365 days, parsable by that same grammar, every chapter covered exactly once (no gaps/dupes).
- **`plot_reading_load.py`** — regenerates the chart above (`images/reading_load.png`).

