"""Print a course's settings and assignments in one table, to check them before the term starts.

Usage:
  python check_settings.py COURSE_ID

It lists each assignment's points, due date, submission type, whether it is published, and
whether grades post manually (hidden until you post them) or automatically, then the late
policy and a few course settings. It changes nothing. Things worth a look: an assignment with
no due date, a quiz or exam that posts grades automatically, an unpublished assignment due soon,
and points that do not match the syllabus.
"""
import argparse

from canvas import API, get_all, session

ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ap.add_argument("course", type=int)
a = ap.parse_args()

s, c = session(), a.course
course = s.get(f"{API}/courses/{c}", params={"include[]": "term"}).json()
print(f"{course['name']} ({course.get('course_code')}), {course.get('term', {}).get('name', '')}")
print(f"  published: {course.get('workflow_state') == 'available'}, "
      f"default view: {course.get('default_view')}, time zone: {course.get('time_zone')}")

groups = {g["id"]: g for g in get_all(s, f"/courses/{c}/assignment_groups")}
weighted = course.get("apply_assignment_group_weights")
print("\nAssignment groups" + (" (weighted)" if weighted else " (not weighted: total points)"))
for g in groups.values():
    print(f"  {g['name']:30} {str(g['group_weight']) + '%' if weighted else ''}")

print(f"\n{'Assignment':32} {'Pts':>5}  {'Due':16}  {'Pub':3}  {'Post':6}  Submission")
for x in sorted(get_all(s, f"/courses/{c}/assignments"), key=lambda x: x.get("due_at") or "9"):
    due = (x.get("due_at") or "none")[:16].replace("T", " ")
    print(f"{x['name'][:32]:32} {x['points_possible'] or 0:>5g}  {due:16}  "
          f"{'yes' if x['published'] else 'NO':3}  {'manual' if x.get('post_manually') else 'auto':6}  "
          f"{', '.join(x.get('submission_types', []))}")

r = s.get(f"{API}/courses/{c}/late_policy")
lp = r.json().get("late_policy") if r.ok else None
if lp and lp.get("late_submission_deduction_enabled"):
    print(f"\nLate policy: {lp['late_submission_deduction']}% per {lp['late_submission_interval']}, "
          f"floor {lp['late_submission_minimum_percent']}%")
else:
    print("\nLate policy: none")
if lp and lp.get("missing_submission_deduction_enabled"):
    print(f"Missing submissions get {100 - lp['missing_submission_deduction']}%")

settings = s.get(f"{API}/courses/{c}/settings").json()
print("\nCourse settings")
for k in ("hide_final_grades", "hide_distribution_graphs", "allow_student_discussion_topics",
          "allow_student_forum_attachments", "lock_all_announcements"):
    if k in settings:
        print(f"  {k:34} {settings[k]}")
