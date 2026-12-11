"""List every course you teach or taught, with its Canvas ID, term and number of students.

Usage:
  python list_courses.py

The course ID is the number the other scripts need. It is also the number after /courses/ in
the course's web address.
"""
from canvas import get_all, session

s = session()
courses = get_all(s, "/courses", enrollment_type="teacher",
                  **{"state[]": ["available", "completed", "unpublished"],
                     "include[]": ["term", "total_students"]})
print(f"{'ID':>8}  {'Term':22} {'Students':>8}  Name")
for c in sorted(courses, key=lambda c: c["id"], reverse=True):  # newest first
    term = (c.get("term") or {}).get("name", "")
    print(f"{c['id']:>8}  {term[:22]:22} {c.get('total_students', ''):>8}  {c.get('name', '')}")
