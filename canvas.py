"""Small helpers shared by every script: the session, pagination, and file uploads.

Settings:
  CANVAS_URL    the Canvas address, default https://wustl.instructure.com
  CANVAS_TOKEN  the access token; if unset, read from ~/.config/canvas/token
"""
import os
import re
from pathlib import Path

import requests

BASE = os.environ.get("CANVAS_URL", "https://wustl.instructure.com").rstrip("/")
API = BASE + "/api/v1"
TOKEN_FILE = Path.home() / ".config/canvas/token"


def session():
    """A requests session that sends the token with every call."""
    token = os.environ.get("CANVAS_TOKEN")
    if not token:
        if not TOKEN_FILE.exists():
            raise SystemExit(f"No token: set CANVAS_TOKEN or save it in {TOKEN_FILE}")
        token = TOKEN_FILE.read_text().strip()
    s = requests.Session()
    s.headers["Authorization"] = "Bearer " + token
    return s


def get_all(s, path, **params):
    """GET every page of a list endpoint. Canvas returns at most 100 items per page
    and puts the address of the next page in the Link header."""
    url = path if path.startswith("http") else API + path
    out, params = [], {"per_page": 100, **params}
    while url:
        r = s.get(url, params=params)
        r.raise_for_status()
        out += r.json()
        url, params = r.links.get("next", {}).get("url"), None  # the next URL carries the params
    return out


def find_assignment(s, course, name):
    """The assignment whose name is exactly `name`."""
    found = [a for a in get_all(s, f"/courses/{course}/assignments") if a["name"] == name]
    if len(found) != 1:
        raise SystemExit(f"{len(found)} assignments named {name!r} in course {course}")
    return found[0]


def section_label(name):
    """'3' for a section named like 'Fall_2026.FIN.5380.03', otherwise the whole name."""
    m = re.search(r"\.0*(\d+)(?:\s|$)", name)
    return m.group(1) if m else name


def roster(s, course):
    """Active students as (sortable name, section label), sorted by section, then name.
    Sortable names are 'Surname, Given'."""
    sections = {x["id"]: section_label(x["name"]) for x in get_all(s, f"/courses/{course}/sections")}
    students = {}
    for e in get_all(s, f"/courses/{course}/enrollments",
                     **{"type[]": "StudentEnrollment", "state[]": "active"}):
        students[e["user_id"]] = (e["user"]["sortable_name"].strip(), sections[e["course_section_id"]])
    key = lambda x: (int(x[1]) if x[1].isdigit() else 0, x[1], x[0].lower())
    return sorted(students.values(), key=key)


def upload_file(s, start_url, path, **fields):
    """Canvas's three-step upload: announce the file, send the bytes to the address
    Canvas returns, then confirm. Returns the new file's JSON (its 'id' and 'url')."""
    path = Path(path)
    r = s.post(start_url, data={"name": path.name, "size": path.stat().st_size, **fields})
    r.raise_for_status()
    pre = r.json()
    with open(path, "rb") as fh:
        # No token here: the upload address carries its own authorization.
        up = requests.post(pre["upload_url"], data=pre["upload_params"],
                           files={"file": (path.name, fh)}, allow_redirects=False)
    if up.status_code in (301, 302, 303):
        up = s.get(up.headers["Location"])
    up.raise_for_status()
    return up.json()
