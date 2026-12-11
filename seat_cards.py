"""Seat name cards for an exam, two per letter page to cut in half, from the Canvas roster.

Usage:
  python seat_cards.py COURSE_ID cards.pdf [--names names.csv] [--no-section]

The cards come in the same order and with the same printed names as the copies that
exam_copies.py writes, so the stack of exams and the stack of cards match. Each card has the
name in bold, as large as fits, and "Section <s>" below it when the course has more than one
section (or never, with --no-section).
"""
import argparse

import pymupdf

from exam_copies import load_roster

WIDTH, HEIGHT = 612, 792  # US letter, in points
MARGIN, NAME_SIZE, SECTION_SIZE = 40, 66, 40


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("course", type=int)
    ap.add_argument("out")
    ap.add_argument("--names", help="CSV of printed-name overrides, as for exam_copies.py")
    ap.add_argument("--no-section", action="store_true")
    a = ap.parse_args()

    students = load_roster(a.course, a.names)
    show_section = not a.no_section and len({sec for _, sec in students}) > 1
    bold, regular = pymupdf.Font("hebo"), pymupdf.Font("helv")
    half, doc = HEIGHT / 2, pymupdf.open()
    for k, (name, sec) in enumerate(students):
        if k % 2 == 0:
            page = doc.new_page(width=WIDTH, height=HEIGHT)
            page.draw_line((20, half), (WIDTH - 20, half), color=(0.6, 0.6, 0.6), width=0.5, dashes="[6 6] 0")
        middle = (k % 2) * half + half / 2
        size = min(NAME_SIZE, (WIDTH - 2 * MARGIN) / bold.text_length(name, 1))
        page.insert_text(((WIDTH - bold.text_length(name, size)) / 2, middle), name, fontname="hebo", fontsize=size)
        if show_section:
            text = f"Section {sec}"
            x = (WIDTH - regular.text_length(text, SECTION_SIZE)) / 2
            page.insert_text((x, middle + 70), text, fontname="helv", fontsize=SECTION_SIZE)
    doc.save(a.out, garbage=3, deflate=True)
    print(f"Wrote {a.out}: {len(students)} cards on {doc.page_count} pages")


if __name__ == "__main__":
    main()
