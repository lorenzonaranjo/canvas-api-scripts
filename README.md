# Canvas API scripts for instructors

Short Python scripts for Canvas chores that take many clicks in the web interface. Use them as they are, or as starting points for your own. Each script is one file of plain Python that you can read in a few minutes. Every script that changes something in Canvas makes a dry run by default and only sends with `--send`.

| Script | What it does |
|---|---|
| `list_courses.py` | Lists every course you teach or taught, with its Canvas ID |
| `check_settings.py` | Prints a course's assignments, due dates, points, grade posting and late policy, to check before the term starts |
| `export_grades.py` | Exports a course's gradebook, past courses included, to a CSV for analysis |
| `upload_files.py` | Uploads files to a folder in the course's Files, replacing older versions |
| `upload_scores.py` | Uploads scores, comments and attached files (marked-up PDFs, say) to one assignment |
| `exam_copies.py` | Prints a copy of an exam for every student on the roster, with their name on it |
| `seat_cards.py` | Prints seat name cards in the same order as the exam copies |
| `canvas.py` | The helpers they share: login, pagination and file uploads |

The scripts were written at Washington University in St. Louis and point to `https://wustl.instructure.com` by default. At another school, set `CANVAS_URL` (step 2).

## 1. Get an access token

An access token lets a script act as you in Canvas. It can do exactly what you can do in the web interface, nothing more, so no administrator or special permission is needed.

1. In Canvas, open Account, then Settings.
2. Under Approved Integrations, click New Access Token.
3. Give it a purpose ("scripts") and an expiration date, then click Generate Token.
4. Copy the token. Canvas shows it only once.

Save it in a file that only you can read:

```bash
mkdir -p ~/.config/canvas
nano ~/.config/canvas/token        # paste the token, save
chmod 600 ~/.config/canvas/token
```

Treat the token like your password. It gives access to your courses and your students' records. Never put it in a script, an email or a repository. If it leaks, delete it on the same Settings page and make a new one.

## 2. Install

You need Python 3.9 or later.

```bash
git clone https://github.com/lorenzonaranjo/canvas-api-scripts.git
cd canvas-api-scripts
python -m pip install -r requirements.txt
```

Only the exam scripts need `pymupdf` and `segno`; the others need only `requests`.

The scripts read two optional settings from the environment. `CANVAS_URL` is your school's Canvas address, for example `export CANVAS_URL=https://canvas.myschool.edu`. `CANVAS_TOKEN` holds the token, in place of the file from step 1, which is handy on a shared machine or in a scheduled job.

## 3. Find your course ID

Every script takes the course's Canvas ID, a number such as `181364`. It is the number after `/courses/` in the course's web address, and `list_courses.py` lists all of them:

```bash
python list_courses.py
```

```
      ID  Term                   Students  Name
  192004  Spring 2027                  46  Spring_2027.FIN.5506.01 - Financial Technology...
  181364  Fall 2026                   121  Fall_2026.FIN.5380.01 - Stochastic Foundations...
```

If this prints your courses, the token works.

## 4. Check a course's settings

```bash
python check_settings.py 181364
```

This prints every assignment with its points, due date, submission type, whether it is published, and whether its grades post automatically or wait until you post them. Then it prints the late policy and a few course settings. It changes nothing. A quick read before the term starts catches an assignment without a due date, a quiz that would release grades the moment they are entered, or points that do not match the syllabus.

## 5. Export grades from past courses

```bash
python export_grades.py 160813 grades-fall25.csv           # one row per student
python export_grades.py 160813 grades-fall25.csv --long    # one row per student and assignment
```

Concluded courses work too. The long format is the convenient one for analysis in pandas or R, for example:

```python
import pandas as pd
g = pd.read_csv("grades-fall25.csv")
g["pct"] = g.score / g.points_possible
print(g.groupby("assignment").pct.describe())
```

The CSV holds student grades, which are protected records (FERPA in the US). Keep it in storage your institution approves for student data, not in a personal cloud folder or a repository. The `.gitignore` here keeps CSV and PDF files out of git for that reason.

## 6. Upload course files

```bash
python upload_files.py 181364 "Lecture notes" notes/*.pdf           # dry run: lists what would change
python upload_files.py 181364 "Lecture notes" notes/*.pdf --send
```

A file with the same name in that folder is replaced, so after you update your notes you rerun the same command. Links to the files from pages and modules keep working. New files take the visibility of the folder, so check in Canvas that the folder is published or hidden, as you intend.

## 7. Upload scores and comments

Put the scores in a CSV with the columns `id`, `name`, `score`, `comment` and `file`; `example-scores.csv` shows the format. The `id` is the student's Canvas ID (the ID column of a gradebook export, or the `student_id` column of `export_grades.py`). The `name` is the name as Canvas shows it ("Surname, Given"), and it is checked against Canvas to catch a shifted row. The `comment` and the `file` (a path to a PDF to attach) are optional, and a row with only a comment sends the comment without a score.

First set the assignment to post grades manually (in the gradebook, the assignment's menu, Grade Posting Policy). Students then see nothing until you post the grades. Then make a dry run:

```bash
python upload_scores.py 181364 "Problem Set 5" scores.csv
```

It changes nothing. It checks every row against the roster, every score against the assignment's points, and every file on disk. It also stops if the assignment posts grades automatically. When it reports no errors, send:

```bash
python upload_scores.py 181364 "Problem Set 5" scores.csv --send
```

The scores go up in one call, then the comments and files one student at a time. Comments and files that are already there are skipped, so running it twice creates no duplicates. At the end the script reads every submission back and compares it with the CSV; `--verify` repeats that check on its own. Canvas applies the course's late policy to the uploaded scores itself. Review the grades in SpeedGrader, then post them.

`--only 1234567 1234568` limits any run to some students, for example a late submission.

## 8. Print personalized exams and seat cards

```bash
python exam_copies.py 181364 final.pdf all-copies.pdf --copies copies/ \
       --qr "Problem (\d+)" --title "FIN 5380 Final"
python seat_cards.py 181364 seat-cards.pdf
```

`exam_copies.py` reads the active students from Canvas, sorted by section and name. It writes each student's name to the right of "Name:" on the first page (`--label` changes the text it looks for). The result is one PDF with every copy in order, ready to print in one job; `--copies` also saves one file per student. With `--qr`, each line matching the pattern (here every problem heading) gets a small QR code with the exam title, the student's name and the line. That identifies loose pages after the exam is unstapled for scanning or grading.

`seat_cards.py` prints large name cards, two per page, in the same order as the copies. To have a student's name printed differently from Canvas, write a `names.csv` with lines like `"Doe, Jane","Janie Doe"` and pass `--names names.csv` to both scripts.

Give the exam PDF an even number of pages, so that two-sided printing starts each copy on a new sheet.

## How the API works

The Canvas REST API is documented at <https://canvas.instructure.com/doc/api/>. Every call is a web request to an address such as `/api/v1/courses/181364/assignments`, with the token in a header, and returns JSON. Three things in these scripts are worth knowing before you write your own.

Lists come in pages. Canvas returns at most 100 items per request and puts the address of the next page in the response's `Link` header. `get_all` in `canvas.py` follows those links, so a roster of 300 students comes back whole.

Files are uploaded in three steps. You first tell Canvas the file's name and size, Canvas answers with an upload address, you send the file there, and Canvas confirms with the new file's ID. `upload_file` in `canvas.py` does this, for course files and for submission comments alike.

Bulk grading runs in the background. The `update_grades` call returns a progress object, which the script polls until the job is done.

A minimal script looks like this:

```python
from canvas import get_all, session

s = session()
for a in get_all(s, "/courses/181364/assignments"):
    print(a["name"], a["points_possible"], a["due_at"])
```

From there, most chores are a matter of finding the right address in the documentation. Some other ideas: create the term's assignments from a list in a spreadsheet, shift every due date by a week, post announcements, or compare how students did on the same exam across years.

## License

MIT. See `LICENSE`.
