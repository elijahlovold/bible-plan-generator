#!/usr/bin/env python3

import argparse
import csv

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
)


def read_plan(path):
    """Read a headerless CSV where each row is one reading."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)

        return [
            ", ".join(field.strip() for field in row if field.strip())
            for row in reader
        ]


def make_pdf(path, readings, output, columns=3):
    """Generate a multi-column PDF.

    readings: List of reading strings.
    output: Output PDF filename.
    columns: Number of columns on each page.
    """
    title = path.split(".")[0].replace("-", " ")
    page_width, page_height = letter

    margin_x = 0.55 * inch
    margin_y = 0.55 * inch
    gutter = 0.25 * inch

    usable_width = page_width - 2 * margin_x
    column_width = (
        usable_width - gutter * (columns - 1)
    ) / columns

    frames = []

    for i in range(columns):
        x = margin_x + i * (column_width + gutter)

        frames.append(
            Frame(
                x,
                margin_y,
                column_width,
                page_height - 2 * margin_y,
                leftPadding=0,
                rightPadding=0,
                topPadding=0,
                bottomPadding=0,
                id=f"column_{i}",
            )
        )

    doc = BaseDocTemplate(
        output,
        pagesize=letter,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=margin_y,
        bottomMargin=margin_y,
    )

    doc.addPageTemplates([
        PageTemplate(
            id="multi_column",
            frames=frames,
        )
    ])

    style = ParagraphStyle(
        "reading",
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        spaceAfter=7,
    )

    title_style = ParagraphStyle(
        "title",
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        spaceAfter=14,
    )

    story = [
        Paragraph(title, title_style),
    ]

    for day, reading in enumerate(readings, start=1):
        story.append(
            Paragraph(
                f"<b>{day}.</b> {reading}",
                style,
            )
        )

    doc.build(story)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", help="Input CSV file")
    parser.add_argument(
        "-o",
        "--output",
        default="bible_plan.pdf",
        help="Output PDF filename",
    )
    parser.add_argument(
        "-c",
        "--columns",
        type=int,
        default=3,
        help="Number of columns",
    )

    args = parser.parse_args()

    path = args.csv
    readings = read_plan(path)
    output = path.replace(".csv", ".pdf")
    make_pdf(path, readings, output, args.columns)


if __name__ == "__main__":
    main()
