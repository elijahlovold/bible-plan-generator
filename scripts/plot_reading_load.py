"""Plot chapters/verses/words read per day, across the year, for every
Bible-Plan-*.csv in the repo root - one line per plan, three stacked panels
(one measure per axis; verses and words differ from chapter counts by
orders of magnitude, so they never share a scale).

Usage: python3 plot_reading_load.py [-o OUTPUT.png]
"""

import argparse
from pathlib import Path

import matplotlib.pyplot as plt

from bible_data import parse_chapters, verify_canonical_set
from plan_io import REPO_ROOT, load_plan_days

# references/palette.md categorical slots 1-4 (light mode), assigned in fixed
# order - never cycled or reassigned based on which plans are present.
SERIES_COLORS = {
    "Bible-Plan-Linear.csv": "#2a78d6",             # slot 1: blue
    "Bible-Plan-Chronological.csv": "#eb6834",       # slot 2: orange
    "Bible-Plan-Split-Linear.csv": "#1baf7a",        # slot 3: aqua
    "Bible-Plan-Split-Chronological.csv": "#eda100", # slot 4: yellow
}

INK = "#0b0b0b"
SECONDARY_INK = "#52514e"
MUTED = "#898781"
GRIDLINE = "#e1e0d9"
SURFACE = "#fcfcfb"


def daily_stats(days, chapters_index):
    chapters_per_day, verses_per_day, words_per_day = [], [], []
    for pairs in days:
        chapters_per_day.append(len(pairs))
        verses_per_day.append(sum(chapters_index[b][c]["verses"] for b, c in pairs))
        words_per_day.append(sum(chapters_index[b][c]["words"] for b, c in pairs))
    return chapters_per_day, verses_per_day, words_per_day


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-o", "--output", type=Path, default=REPO_ROOT / "images" / "reading_load.png",
        help="Output image path (default: images/reading_load.png)",
    )
    args = parser.parse_args()

    chapters = parse_chapters()
    by_book = verify_canonical_set(chapters)
    chapter_counts = {book: len(chaps) for book, chaps in by_book.items()}
    chapters_index = {
        c["book"]: {} for c in chapters
    }
    for c in chapters:
        chapters_index[c["book"]][c["chapter"]] = c

    plan_files = [p for p in sorted(REPO_ROOT.glob("Bible-Plan-*.csv")) if p.name in SERIES_COLORS]
    if not plan_files:
        raise SystemExit(f"No known Bible-Plan-*.csv files found in {REPO_ROOT}")

    fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True, facecolor=SURFACE)
    metric_names = ("Chapters / day", "Verses / day", "Words / day")

    for ax, metric_name in zip(axes, metric_names):
        ax.set_facecolor(SURFACE)
        ax.set_ylabel(metric_name, color=SECONDARY_INK, fontsize=10)
        ax.grid(True, axis="y", color=GRIDLINE, linewidth=0.8)
        ax.set_axisbelow(True)
        for spine in ("top", "right"):
            ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            ax.spines[spine].set_color(MUTED)
        ax.tick_params(colors=MUTED, labelsize=9)

    for path in plan_files:
        try:
            days = load_plan_days(path, chapter_counts)
        except ValueError as e:
            print(f"Skipping {path.name}: {e} (run validate_plans.py for full details)")
            continue
        chapters_per_day, verses_per_day, words_per_day = daily_stats(days, chapters_index)
        day_numbers = range(1, len(days) + 1)
        color = SERIES_COLORS[path.name]
        label = path.stem.replace("Bible-Plan-", "")
        for ax, series in zip(axes, (chapters_per_day, verses_per_day, words_per_day)):
            ax.plot(day_numbers, series, color=color, linewidth=1.3, alpha=0.9, label=label)

    axes[0].legend(
        loc="upper center", bbox_to_anchor=(0.5, 1.28), ncol=len(plan_files),
        frameon=False, labelcolor=INK, fontsize=10,
    )
    axes[-1].set_xlabel("Day of year", color=SECONDARY_INK, fontsize=10)
    axes[-1].set_xlim(1, 365)
    fig.suptitle("Daily reading load by plan", color=INK, fontsize=13, y=0.98)
    fig.tight_layout(rect=(0, 0, 1, 0.94))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=150, facecolor=SURFACE)
    print(f"Wrote {args.output}")
    plt.show()


if __name__ == "__main__":
    main()
