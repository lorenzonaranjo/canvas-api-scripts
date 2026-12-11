"""Export a course's gradebook, past courses included, to a CSV for analysis.

Usage:
  python export_grades.py COURSE_ID grades.csv [--long]

By default the CSV is wide, like the gradebook: one row per student, one column per assignment.
With --long it has one row per student and assignment (student, section, assignment, group,
points possible, score, submitted at, late, missing), the shape that pandas or R handle best,
for instance to see how scores on problem sets relate to the exam.

Scores are the ones Canvas shows, after any late penalty. The file holds student grades: keep it
where your institution allows student records.
"""
import argparse
import csv

from canvas import get_all, section_label, session

ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ap.add_argument("course", type=int)
ap.add_argument("out")
ap.add_argument("--long", action="store_true", help="one row per student and assignment")
a = ap.parse_args()

s, c = session(), a.course
groups = {g["id"]: g["name"] for g in get_all(s, f"/courses/{c}/assignment_groups")}
assignments = sorted(get_all(s, f"/courses/{c}/assignments"), key=lambda x: (x["position"] or 0))
sections = {x["id"]: section_label(x["name"]) for x in get_all(s, f"/courses/{c}/sections")}
students = {}
# state[] includes completed enrollments, so concluded courses export too.
for e in get_all(s, f"/courses/{c}/enrollments",
                 **{"type[]": "StudentEnrollment", "state[]": ["active", "completed"]}):
    students[e["user_id"]] = (e["user"]["sortable_name"], sections.get(e["course_section_id"], ""))
subs = get_all(s, f"/courses/{c}/students/submissions", **{"student_ids[]": "all"})
by = {(x["user_id"], x["assignment_id"]): x for x in subs}
print(f"{len(students)} students, {len(assignments)} assignments, {len(subs)} submissions")

with open(a.out, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    order = sorted(students.items(), key=lambda kv: kv[1][0].lower())
    if a.long:
        w.writerow(["student_id", "student", "section", "assignment", "group", "points_possible",
                    "score", "submitted_at", "late", "missing"])
        for sid, (name, sec) in order:
            for asg in assignments:
                x = by.get((sid, asg["id"]), {})
                w.writerow([sid, name, sec, asg["name"], groups.get(asg["assignment_group_id"], ""),
                            asg["points_possible"], x.get("score"), x.get("submitted_at"),
                            x.get("late"), x.get("missing")])
    else:
        w.writerow(["student_id", "student", "section"] + [x["name"] for x in assignments])
        for sid, (name, sec) in order:
            w.writerow([sid, name, sec] + [by.get((sid, x["id"]), {}).get("score") for x in assignments])
print("Wrote", a.out)
