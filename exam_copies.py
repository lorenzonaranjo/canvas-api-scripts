"""Print a personalized copy of an exam for every student on the Canvas roster.

Usage:
  python exam_copies.py COURSE_ID exam.pdf all-copies.pdf [--copies DIR] [--names names.csv]
                        [--label "Name:"] [--qr "Problem (\\d+)"] [--title "FIN 1234 Final"]

The roster is every active student in the course, sorted by section and then by name. Each copy
gets the student's name (and section, if the course has more than one) written to the right of
the first "Name:" on the first page; --label changes the text to look for. all-copies.pdf holds
every copy in order, ready to print in one job; --copies DIR also saves one PDF per student,
named NNN-<name>.pdf in roster order.

With --qr, every line of the exam that matches the regular expression gets a small QR code at
the right margin, encoding "<title> | <name> | Section <s> | <line>". Scanning a page of the
graded exam then tells you whose it is, even when the pages come apart.

names.csv overrides printed names, one "Surname, Given","Printed name" per line, for students
who go by another name. The output holds student names: keep it with your other student files.
"""
import argparse
import base64
import csv
import re
from pathlib import Path

import pymupdf
import segno

from canvas import roster, session

QR_SIZE = 54  # points, about 3/4 inch


def printed_name(sortable, overrides):
    """'Given Surname' from Canvas's 'Surname, Given', unless overridden."""
    if sortable in overrides:
        return overrides[sortable]
    last, _, first = sortable.partition(",")
    return f"{first.strip()} {last.strip()}".strip(" -")


def load_roster(course, names_csv):
    overrides = {}
    if names_csv:
        with open(names_csv, newline="", encoding="utf-8") as fh:
            overrides = {row[0].strip(): row[1].strip() for row in csv.reader(fh) if row}
    students = roster(session(), course)
    unknown = set(overrides) - {n for n, _ in students}
    if unknown:
        raise SystemExit(f"Not active students in this course: {sorted(unknown)}")
    return [(printed_name(n, overrides), sec) for n, sec in students]


def qr_png(text):
    uri = segno.make(text, error="m", micro=False).png_data_uri(scale=10, border=2)
    return base64.b64decode(uri.split(",", 1)[1])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("course", type=int)
    ap.add_argument("exam")
    ap.add_argument("out")
    ap.add_argument("--copies", help="also save one PDF per student in this folder")
    ap.add_argument("--names", help="CSV of printed-name overrides")
    ap.add_argument("--label", default="Name:", help='text after which the name goes (default "Name:")')
    ap.add_argument("--qr", help=r'regular expression for the lines that get a QR code, e.g. "Problem (\d+)"')
    ap.add_argument("--title", default="Exam", help="title encoded in the QR codes")
    a = ap.parse_args()

    students = load_roster(a.course, a.names)
    several_sections = len({sec for _, sec in students}) > 1
    exam = pymupdf.open(a.exam)
    hits = exam[0].search_for(a.label)
    if not hits:
        raise SystemExit(f"No {a.label!r} on the first page of {a.exam}")
    label = hits[0]

    qr_lines = []  # (page number, line text, line box)
    if a.qr:
        for i, page in enumerate(exam):
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(span["text"] for span in line["spans"]).strip()
                    if re.match(a.qr, text):
                        qr_lines.append((i, text, pymupdf.Rect(line["bbox"])))
    print(f"{len(students)} students, {exam.page_count} pages per copy, {len(qr_lines)} QR codes per copy")
    if exam.page_count % 2:
        print("Note: an odd page count puts the end of one copy and the start of the next on one sheet "
              "when printed two-sided. Add a blank page to the exam.")

    out = pymupdf.open()
    for name, sec in students:
        start = out.page_count
        out.insert_pdf(exam)
        text = f"{name}    Section {sec}" if several_sections else name
        out[start].insert_text((label.x1 + 8, label.y1 - 3), text, fontname="hebo", fontsize=12)
        for i, line, box in qr_lines:
            page = out[start + i]
            x1 = page.rect.width - 54
            rect = pymupdf.Rect(x1 - QR_SIZE, box.y1 - QR_SIZE + 4, x1, box.y1 + 4)
            page.insert_image(rect, stream=qr_png(f"{a.title} | {name} | Section {sec} | {line}"))
    out.save(a.out, garbage=3, deflate=True)
    print(f"Wrote {a.out}: {out.page_count} pages")

    if a.copies:
        folder, n = Path(a.copies), exam.page_count
        folder.mkdir(parents=True, exist_ok=True)
        for k, (name, _) in enumerate(students):
            one = pymupdf.open()
            one.insert_pdf(out, from_page=k * n, to_page=k * n + n - 1)
            one.save(folder / f"{k + 1:03d}-{re.sub(r'[^A-Za-z0-9]+', '-', name).strip('-')}.pdf")
        print(f"Wrote {len(students)} single copies to {folder}/")


if __name__ == "__main__":
    main()
