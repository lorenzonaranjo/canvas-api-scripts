"""Upload scores, with an optional comment and an optional attached file, to one assignment.

Usage:
  python upload_scores.py COURSE_ID "Assignment name" scores.csv            # dry run
  python upload_scores.py COURSE_ID "Assignment name" scores.csv --send     # upload
  python upload_scores.py COURSE_ID "Assignment name" scores.csv --verify   # read back only
  Add --only ID [ID ...] to limit any run to some students.

scores.csv has the columns id, name, score, comment and file (see example-scores.csv):
  id       the student's Canvas user ID (in the gradebook export, the "ID" column)
  name     the sortable name as Canvas shows it, "Surname, Given"; it is checked against Canvas
  score    the score; leave empty to send only the comment
  comment  optional text comment
  file     optional path of a file to attach as a submission comment (a marked-up PDF, say)

The dry run changes nothing. It checks every row against the roster, every score against the
assignment's points, every file on disk, and that the assignment posts grades manually, so that
students see nothing until you post the grades in SpeedGrader. --send uploads all scores in one
call, then sends the comments and files, skipping any already there, so a rerun creates no
duplicates. It ends by reading every submission back.
"""
import argparse
import csv
import sys
import time
from pathlib import Path

from canvas import API, find_assignment, get_all, session, upload_file

ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ap.add_argument("course", type=int)
ap.add_argument("assignment")
ap.add_argument("csv")
ap.add_argument("--send", action="store_true", help="upload (default: dry run)")
ap.add_argument("--verify", action="store_true", help="only read the submissions back")
ap.add_argument("--only", type=int, nargs="+", default=[], help="Canvas IDs to limit the run to")
a = ap.parse_args()

s = session()
course = a.course
asg = find_assignment(s, course, a.assignment)
AID = asg["id"]
URL = f"/courses/{course}/assignments/{AID}/submissions"
print(f"{asg['name']} (id {AID}): out of {asg['points_possible']}, post_manually={asg['post_manually']}")

with open(a.csv, newline="", encoding="utf-8") as fh:
    rows = []
    for r in csv.DictReader(fh):
        sid = int(r["id"])
        if a.only and sid not in a.only:
            continue
        score = r.get("score", "").strip()
        file = (r.get("file") or "").strip()
        rows.append({"id": sid, "name": r["name"].strip(), "score": float(score) if score else None,
                     "comment": (r.get("comment") or "").strip(), "file": Path(file) if file else None})


def submissions():
    return {x["user_id"]: x for x in get_all(s, URL, **{"include[]": "submission_comments"})}


def said(sub, text):
    return [c for c in sub.get("submission_comments", []) if c.get("comment") == text]


def attached(sub, path):
    return [t for c in sub.get("submission_comments", []) for t in c.get("attachments", [])
            if t.get("display_name") == path.name]


def verify():
    subs, bad = submissions(), 0
    for r in rows:
        x, problems = subs.get(r["id"], {}), []
        entered = x.get("entered_score")  # the score before any late penalty
        if r["score"] is not None and (entered is None or abs(entered - r["score"]) > 1e-6):
            problems.append(f"score {entered} in Canvas, {r['score']:g} in the CSV")
        if r["comment"] and not r["file"] and len(said(x, r["comment"])) != 1:
            problems.append(f"comment present {len(said(x, r['comment']))} times")
        if r["file"] and len(attached(x, r["file"])) != 1:
            problems.append(f"{len(attached(x, r['file']))} attachments named {r['file'].name}")
        bad += bool(problems)
        print(f"  {'PROBLEM' if problems else 'ok':8} {r['name']:30} {'; '.join(problems)}")
    print(f"read back {len(rows)} submissions: {bad} with problems")
    return bad


if a.verify:
    sys.exit(1 if verify() else 0)

students = {u["id"]: u["sortable_name"] for u in get_all(s, f"/courses/{course}/users",
                                                        **{"enrollment_type[]": "student"})}
errors = []
if not rows:
    errors.append("no rows to send")
for r in rows:
    if r["id"] not in students:
        errors.append(f"{r['name']} ({r['id']}) is not a student in this course")
    elif students[r["id"]] != r["name"]:
        errors.append(f"{r['id']}: CSV name {r['name']!r}, Canvas name {students[r['id']]!r}")
    if r["score"] is not None and not 0 <= r["score"] <= asg["points_possible"]:
        errors.append(f"{r['name']}: score {r['score']:g} outside 0 to {asg['points_possible']}")
    if r["score"] is None and not r["comment"] and not r["file"]:
        errors.append(f"{r['name']}: nothing to send")
    if "<" in r["comment"]:
        errors.append(f"{r['name']}: Canvas cuts a comment at '<'; write 'less than'")
    if r["file"] and not r["file"].exists():
        errors.append(f"{r['name']}: no file {r['file']}")
if not asg["post_manually"]:
    errors.append("the assignment posts grades automatically: set it to post manually first")

subs = submissions()
print(f"{len(students)} students in the course, {len(rows)} rows in the CSV")
for r in rows:
    x = subs.get(r["id"], {})
    parts = [f"{r['score']:g}" if r["score"] is not None else "no score"]
    if r["comment"]:
        parts.append("comment " + ("already there" if said(x, r["comment"]) else "to send"))
    if r["file"]:
        parts.append(r["file"].name + (" already attached" if attached(x, r["file"]) else " to attach"))
    print(f"  {r['name']:30} {r['id']}  " + ", ".join(parts))
posted = [r["name"] for r in rows if subs.get(r["id"], {}).get("posted_at")]
if posted:
    print("Already posted, so visible to the student as soon as it is sent:", posted)
for e in errors:
    print("ERROR:", e)
if errors:
    sys.exit("Not sending: fix the errors above." if a.send else 1)
if not a.send:
    sys.exit("\nDry run: nothing sent. Add --send to upload.")

# 1. All scores in one call. Canvas runs it as a background job and returns its progress.
scored = {r["id"]: r["score"] for r in rows if r["score"] is not None}
if scored:
    form = {f"grade_data[{sid}][posted_grade]": f"{score:g}" for sid, score in scored.items()}
    progress = s.post(f"{API}{URL}/update_grades", data=form).json()
    while progress["workflow_state"] in ("queued", "running"):
        time.sleep(2)
        progress = s.get(progress["url"]).json()
    print("scores:", progress["workflow_state"])
    if progress["workflow_state"] != "completed":
        sys.exit("The score upload did not complete: no comments sent.")

# 2. Comments and files, one student at a time, skipping what is already there.
for r in rows:
    x, url = subs.get(r["id"], {}), f"{API}{URL}/{r['id']}"
    if r["file"]:
        if not attached(x, r["file"]):
            f = upload_file(s, f"{url}/comments/files", r["file"])
            s.put(url, data={"comment[text_comment]": r["comment"] or r["file"].name,
                             "comment[file_ids][]": f["id"]}).raise_for_status()
            print("  attached", r["file"].name, "for", r["name"])
    elif r["comment"] and not said(x, r["comment"]):
        s.put(url, data={"comment[text_comment]": r["comment"]}).raise_for_status()
        print("  comment sent to", r["name"])

sys.exit(1 if verify() else 0)
