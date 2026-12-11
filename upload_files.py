"""Upload files to a course's Files area, for instance a folder of lecture notes or slides.

Usage:
  python upload_files.py COURSE_ID "Canvas folder" file1.pdf file2.pdf ...           # dry run
  python upload_files.py COURSE_ID "Canvas folder" file1.pdf file2.pdf ... --send    # upload

The folder is a path in the course's Files, such as "Lecture notes" or "Week 1/Slides"; Canvas
creates it if needed. A file with the same name in that folder is replaced, so rerunning after
you update the PDFs refreshes them, and links to them from pages and modules keep working.
Uploaded files follow the folder's visibility: check that it is published, or hidden, as intended.
"""
import argparse
from pathlib import Path

from canvas import API, get_all, session, upload_file

ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
ap.add_argument("course", type=int)
ap.add_argument("folder")
ap.add_argument("files", nargs="+", type=Path)
ap.add_argument("--send", action="store_true", help="upload (default: dry run)")
a = ap.parse_args()

missing = [f for f in a.files if not f.is_file()]
if missing:
    raise SystemExit(f"Not found: {', '.join(map(str, missing))}")
s = session()
folders = {f["full_name"]: f for f in get_all(s, f"/courses/{a.course}/folders")}
target = folders.get("course files/" + a.folder.strip("/"))
existing = set()
if target:
    existing = {f["display_name"] for f in get_all(s, f"/folders/{target['id']}/files")}
    print(f"Folder {a.folder!r}: {len(existing)} files, "
          f"{'hidden' if target.get('hidden') or target.get('locked') else 'visible to students'}")
else:
    print(f"Folder {a.folder!r} does not exist yet and will be created")
for f in a.files:
    print(f"  {f.name:40} {f.stat().st_size / 1e6:6.2f} MB  {'replace' if f.name in existing else 'new'}")
if not a.send:
    raise SystemExit("\nDry run: nothing uploaded. Add --send to upload.")
for f in a.files:
    up = upload_file(s, f"{API}/courses/{a.course}/files", f,
                     parent_folder_path=a.folder, on_duplicate="overwrite")
    print("  uploaded", up["display_name"], up["url"].split("/download")[0])
