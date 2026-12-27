# Class Record System

A web app where teachers at MSU-IIT keep their class records: students, assessments, scores and grades. It also shows how
well students reach the learning outcomes of a class and the outcomes of their program.

It is built with Flask, React and PostgreSQL. It started as a group project for CSC181 (Software Engineering).

* [Main features](#main-features)
* [Roles](#roles)
* [Grading rules](#grading-rules)
* [Outcome rules](#outcome-rules)
* [Install and run](#install-and-run)
* [Back up and restore](#back-up-and-restore)
* [Test](#test)
* [For developers](#for-developers)

## Main features

* **Classes.** Create, edit and duplicate classes. Choose a course from the list, or add a new one. A deleted class can be
  restored with everything in it.
* **Students.** Add students by ID or import a CSV file. Students who are not in the system yet are created on the way.
* **Classwork.** Add exams, quizzes, projects and other assessments, each with a highest score and a category.
* **Grade categories.** Each class has categories with a weight, such as Quizzes 25%. Teachers can add, rename, reorder,
  merge and remove them, and move assessments between them. They see the old and new grades before a change is saved.
* **Grades.** Type scores in a grid like a spreadsheet, with paste, fill and undo. Every score is saved right away.
* **Attendance.** Mark each student Present, Late, Absent or Excused, with a warning near an absence limit. A teacher can
  count it in the grade.
* **Grading scale.** Each class shows which percentage gives which final grade. Teachers can change it for their own classes.
* **Reports.** Print a report of grades, or email students their own grade. Both show the grading scale and
  the grade categories.
* **Excel.** Export a class as an .xlsx file with every score, the final grades, attendance, and the outcome results.
* **Learning outcomes.** See how many students reached each learning outcome (LO) of a class.
* **Program outcomes.** Link LOs to program outcomes (POs), and see the results per class and per program.
* **General education.** GE courses have their own outcomes, for the students of every program.
* **Courses.** Each course has a department, its programs, and learning outcomes that new classes start with.
* **Catalog of the school.** Import the colleges, programs, courses and outcomes that MSU-IIT publishes, with a preview, and
  approve them per college or program.
* **Admin area.** Approve teachers, manage courses, programs, departments, students, school years and the school grading
  scale, and read the change log.

It works on computers, tablets and phones, and with a keyboard.

## Roles

People sign in with their school Google account (`@g.msuiit.edu.ph`). Someone new has to wait until an admin approves them.

| | Teacher | Admin |
| --- | --- | --- |
| Manage their own classes, students, scores and grades | Yes | Yes |
| Create students who are not in the system yet, for their own classes | Yes | Yes |
| Add a course that is not in the list yet | Yes | Yes |
| Link the LOs of their own classes to POs or GE outcomes | Yes | Yes |
| Change the grade categories of their own classes | Yes | Yes |
| Change the grading scale of their own classes, if admins allow it | Yes | Yes |
| Approve, decline, deactivate and add teachers, and change roles | No | Yes |
| Correct students who are in the classes of several teachers | No | Yes |
| Review students that teachers added, merge duplicates and import the official student list | No | Yes |
| Add and remove school years | No | Yes |
| Change the school default scale, and turn custom scales on or off | No | Yes |
| Correct courses, link them to programs, and set their default LOs | No | Yes |
| Merge a duplicate course into the correct one | No | Yes |
| Manage colleges and departments | No | Yes |
| Import the catalog of the school, and approve what was imported | No | Yes |
| Manage programs, their POs and the GE outcomes, and see totals per program | No | Yes |
| Read the change log | No | Yes |
| Open the classes, scores or grades of another teacher | No | No, only totals per program |

Nobody can change their own role or status. Flask checks every rule, not only the screens.

## Grading rules

**Percentage.** Each class has weighted categories, and every assessment is in one of them. The percentage is the sum of
`result of the category x weight of the category`. New classes start with Quizzes 25%, Projects 25%, Midterm exam 20% and
Final exam 30%, and teachers can change them.

* The teacher chooses how the assessments of each category count:
  * **By points** (the default): all points earned, divided by all points possible.
  * **Equally:** the average of the percentages. For example, 10 of 10 and 45 of 90 are 55% by points and 75% equally.
* An assessment has no weight of its own. The app shows how much of the final grade it is now, such as "about 8%".
* A category without any scored work is left out in the same way as a missing score.
* Practice work can be marked as "Not counted". It then affects no grade and no outcome.
* A missing score is not a 0. It is left out, and the rest is scaled up. Enter 0 for work that was never submitted.
* While counted work is missing, the final grade is **INC**. The app, the print, the Excel file and the emails show the
  current result separately, as "so far". The same goes for a class where a category has no work that counts yet.
* Weights should add up to 100%. Below that, the app shows a reminder and uses them as they are. They can't go over 100%. A
  class from before categories that is over it already keeps its grades, and its total can only be lowered.
* A score can't be above the highest score. If an old one still is, the app marks it and the teacher corrects it. The app
  never lowers it.
* The percentage is rounded to two decimals before the final grade is looked up. Halves round up, so 49.995 becomes 50.00.

**Final grade.** Each class has its own grading scale: the lowest percentage for each grade. This is the school default at
first:

| Percentage | Final grade | | Percentage | Final grade |
| --- | --- | --- | --- | --- |
| 98 and up | 1.00 | | 68 to 73.99 | 2.25 |
| 92 to 97.99 | 1.25 | | 62 to 67.99 | 2.50 |
| 86 to 91.99 | 1.50 | | 56 to 61.99 | 2.75 |
| 80 to 85.99 | 1.75 | | 50 to 55.99 | 3.00 |
| 74 to 79.99 | 2.00 | | Below 50 | 5.00 |

* A new class gets a copy of the school default. Changing the default later does not change existing classes.
* A teacher sees every final grade that changes before a new scale is saved. Percentages and scores never change with it.
* The grades from 1.00 to 5.00 are fixed. Each lowest percentage must be below the one of the better grade, so there is no
  gap or overlap.
* If an admin turns custom scales off, teachers can't change a scale anymore. Existing scales and grades stay.

**Attendance.** A class day has a date and, if there are several on one day, a label.

* The attendance rate is the average of the marked days: Present is 100%, Absent 0%, and Late 50% at first. A teacher can
  change the Late value for each class. Excused is left out.
* **Not marked is not absent.** It is shown, and never counts. "Mark all present" skips students who joined after that day.
* Every student was there from the start, also one who was added to the app later. For a real late joiner, the teacher sets
  "Joined on" in People. Days before it are empty and do not count as "Not marked". Marks that are already there stay.
* The absence limit only shows a warning. It counts Absent, and never changes a grade.
* Attendance counts in no grade until the teacher turns it on. Then it is one more category with its own weight. The app
  shows the old and new grades before it is turned on or off, and before its weight or the Late value changes.
* When it counts, a student without any marked day has INC. If all marked days are Excused, the category is left out.
* Attendance never changes a learning outcome or program outcome.

## Outcome rules

**Learning outcomes.** A student's result for an LO is the average of the assessments linked to it. Each one counts the
same, and missing scores are left out. A class has one target, 60% at first. An LO can have its own target instead. Targets
only show who reached an LO. They never change a score, percentage or final grade. The share of students who reached an LO
only counts students who have a result, as for POs.

**Program outcomes.** A student's result for a PO is the average of the linked LOs that have a result. A student reaches a
PO with 60%, and only counts for the POs of their own program. Admins see totals only, and groups of fewer than 5 students
are hidden.

**General education.** GE outcomes work like POs, but they belong to no program. Every student of a GE course counts for them,
and admins can look at the students of one program.

**Which outcomes a class shows.** A class of a GE course shows the GE outcomes. Any other class shows the POs of the programs
that its course is linked to. An admin makes these links in Admin, Courses. The app suggests programs, but never links one by
itself. A course without a program is marked "Needs setup", and its classes and grades keep working. A GE course can also be
linked to a program, if it supports the POs of that program.

**Default LOs.** An admin can give a course default LOs with links to outcomes. A new class starts with a copy. The teacher
can change it, and a later change to the course never changes an existing class.

## Install and run

### 1. What you need

* [Python](https://www.python.org/downloads/) 3.12 or 3.13
* [Node.js](https://nodejs.org/) 22.12 or newer
* [PostgreSQL](https://www.postgresql.org/download/) 16 or 17, and the password you chose for the user `postgres`
* [Git](https://git-scm.com/downloads)
* A Google account that ends in `@g.msuiit.edu.ph`. For another school, change `SCHOOL_EMAIL_DOMAIN` in `config.py` and
  `SCHOOL_DOMAIN` in `src/client/src/lib/schoolEmail.js` before you build the screens.

### 2. Get the code

```bash
git clone https://github.com/utthee/class-record-management-system.git
cd class-record-management-system
```

Run every command below in this folder.

### 3. Install the packages

Windows (PowerShell):

```powershell
py -m venv .venv
.venv\Scripts\activate
python -m pip install pip==26.2
pip install -r requirements.txt
```

If PowerShell blocks `activate`, run `Set-ExecutionPolicy -Scope Process RemoteSigned` first.

macOS and Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pip==26.2
pip install -r requirements.txt
```

Then build the screens, on any system:

```bash
npm ci --prefix src/client
npm run build --prefix src/client
```

### 4. Create the database

On Windows, first make the PostgreSQL commands available in this window. Change 17 if you have another version:

```powershell
$env:Path += ";C:\Program Files\PostgreSQL\17\bin"
```

Then, on any system:

```bash
createdb -h localhost -U postgres mcs
psql -h localhost -U postgres -d mcs -f database/schema.sql
psql -h localhost -U postgres -d mcs -f database/sample_data.sql
```

Each command asks for the password of `postgres`. The last one adds school years and five made-up students. You need the
school years to create a class.

### 5. Set up Google sign-in

1. Open the [Google Cloud console](https://console.cloud.google.com/), create a project and set up the OAuth consent screen.
2. Under Credentials, create an OAuth client ID of the type "Web application".
3. Under "Authorized JavaScript origins", add these four:
   `http://localhost`, `http://localhost:5000`, `http://127.0.0.1` and `http://127.0.0.1:5000`
4. Copy the client ID. You need it in the next step.

### 6. Fill in the settings

Copy `.env.example` to a new file named `.env`:

```bash
cp .env.example .env
```

Open `.env` and fill in these values. Never commit this file.

| Setting | Value |
| --- | --- |
| `PASSWORD` | The password of `postgres` |
| `SECRET_KEY` | A long random text. Create one with `python -c "import secrets; print(secrets.token_hex(32))"` |
| `TEACHER_EMAILS` | Your school email |
| `CLIENT_ID` | The client ID from step 5 |
| `RESEND_API_KEY` and `RESEND_FROM_EMAIL` | Only needed to send emails, from [resend.com](https://resend.com/) |

Leave the others as they are. While `EMAIL_TEST_MODE` is `true`, no student receives an email.

### 7. Make yourself the first admin

```bash
flask import-teachers --by "Your Name"
flask make-admin your.name@g.msuiit.edu.ph --by "Your Name"
```

Use the same email as in `TEACHER_EMAILS`. Both commands ask before they change anything. A warning that there is no active
admin is normal until the second one is finished.

### 8. Start the app

```bash
flask run
```

Open http://127.0.0.1:5000 and sign in. To stop the app, press Ctrl+C. Next time, activate `.venv` as in step 3 and run
`flask run` again.

To try it out, create a class for a school year from the sample data, then add the student `2099-0001` under People.

### Add real students and school years

**Students.** An admin imports the official list in Admin, Students, Import student list. The page has a CSV template, and
shows every change before it is saved. Teachers can also add single students, or a CSV file, in People. Those students
wait under "Needs review" in Admin, but can already be graded.

**Courses and departments.** Teachers add missing courses while they create a class. An admin checks them under "Needs
attention" in Admin, Courses. Colleges and departments are in Admin, Settings.

**School years.** An admin adds the next one in Admin, Settings. The app fills it in and reminds admins when the current
one is missing. A year that any class uses, even a deleted one, can't be removed.

### Import the catalog of the school

The folder `catalog` has what the public pages of MSU-IIT say about its colleges, departments, undergraduate programs,
courses, curricula and program outcomes. It was collected on 27 December 2026. Every row has a link to its official page.

1. In Admin, Programs, click "Import catalog" and choose all CSV files of the folder `catalog` together.
2. Some programs have no code or no curriculum year on an open page. Type them, or leave them empty to skip them.
3. Look at the preview. Something that is saved already only changes if you check its box.
4. Click "Import". Everything is marked "Needs review".
5. Check it in Admin, Programs, "Review", and click "Approve all" for each program or college.

Nothing is imported by itself, and importing the same files again changes nothing. Students, scores and grades are never
touched. `conflicts.csv` lists where official pages disagree, and `missing.csv` what was not found. To add more, write new
rows in the files. Units, terms and tracks are only in the files. A course that is there twice can be merged: open the wrong
one in Admin, Courses, and choose "Merge into another course".

### If something goes wrong

| Problem | Fix |
| --- | --- |
| `password authentication failed` | Check `PASSWORD` in `.env`. |
| `createdb` or `psql` is not found | On Windows, run the `$env:Path` line in step 4 again. It only counts for one window. |
| "Google sign-in is not set up" | Fill in `CLIENT_ID` in `.env`, then restart the app. |
| Google says the origin is not allowed | Check the four addresses in step 5. A change can take a few minutes. |
| "Waiting for approval" after you sign in | Do step 7 with the email you signed in with. |
| The page is empty or "Not Found" | Build the screens again, see step 3. |
| A class can't be saved because the term is not open yet | An admin adds the school year, see above. |

## Back up and restore

A backup is one file with everything in the database: accounts, classes, students, scores and settings. It has private
student data, so keep it outside the project folder and never put it on GitHub. Your `.env` is not in it, so keep a copy of
that file in a safe place too.

Each command asks for the password of `postgres`. On Windows, run the `$env:Path` line from
[step 4](#4-create-the-database) first.

### Back up

You can do this while the app is running. Use a new file name every time, for example with the date:

```bash
pg_dump -h localhost -U postgres -Fc -f "$HOME/mcs-2026-12-27.dump" mcs
```

### Restore

These steps put the backup beside the current database first, so nothing is lost if the file is damaged.

1. Stop the app with Ctrl+C.
2. Restore the backup into a new database:

   ```bash
   createdb -h localhost -U postgres mcs_restored
   pg_restore -h localhost -U postgres --exit-on-error --no-owner -d mcs_restored "$HOME/mcs-2026-12-27.dump"
   ```

   If this shows an error, stop here. The app still has its current database.
3. Swap the two databases:

   ```bash
   psql -h localhost -U postgres -d postgres -c "ALTER DATABASE mcs RENAME TO mcs_old" -c "ALTER DATABASE mcs_restored RENAME TO mcs"
   ```

4. If the backup is from an older version of the app, [update the database](#update-an-existing-database).
5. Run `flask run` and check your classes. Everything that was saved after the backup is now only in `mcs_old`. When you are
   sure that you don't need it, delete it with `dropdb -h localhost -U postgres mcs_old`.

**On a new computer,** follow [Install and run](#install-and-run), but in step 4 only run the first command. Then restore the
backup into it, and skip step 7. Use the same or a newer version of PostgreSQL:

```bash
pg_restore -h localhost -U postgres --exit-on-error --no-owner -d mcs "$HOME/mcs-2026-12-27.dump"
```

## Test

The backend tests use their own database, which is wiped on every run. They never touch `mcs`, and emails are blocked.

```bash
pip install -r requirements-dev.txt
createdb -h localhost -U postgres mcs_test
python -m pytest
npm test --prefix src/client
npm run lint --prefix src/client
```

The `createdb` line is only needed the first time. `tests/test_page_layout.py` opens the built screens (`npm run build`) in Chrome or
Edge and checks that nothing moves when someone switches tabs. It is skipped without them.

## For developers

### Change the screens

While you change the screens, run `npm run dev --prefix src/client` next to `flask run`. It shows changes right away.

### Update the packages

Every package has an exact version in `requirements.txt` and `src/client/package-lock.json`, so every install is the
same. After you get a new version of the code, install them again:

```bash
pip install -r requirements.txt
npm ci --prefix src/client
```

To look for known security problems, run `npm audit --prefix src/client`, and `pip-audit -r requirements.txt` after
`pip install pip-audit`. Update one package at a time and run all tests after each. For Python, change the version in
`requirements.txt`.

### Update an existing database

[Back up the database](#back-up) and stop the app. This shows which updates are done:

```bash
psql -h localhost -U postgres -d mcs -f database/checks/status.sql
```

Run the files in `database/migrations` that are missing, one by one and in order, for example:

```bash
psql -h localhost -U postgres -d mcs -v ON_ERROR_STOP=1 -f database/migrations/032_joined_on.sql
```

Files 017 to 019 make the database refuse impossible data. If yours already has some, that file stops and changes nothing.
This lists what to fix. If only 018 stops, continue with 019 and 020, because 020 corrects the students:

```bash
psql -h localhost -U postgres -d mcs -f database/checks/problems.sql
```

Files 021 to 028 move everything into the current tables, and belong together. The last one compares every row before it
removes the old tables. What an admin has to check afterwards, such as a course with two names, is under "Needs attention" in
Admin, Courses.

Then build the screens again, see step 3. Each one after 001 can be undone with the file of the same name in
`database/rollbacks`, the newest first. A database made from `schema.sql` already has all of them.

After you write a new migration, change `schema.sql` and the diagram in `docs/database.md` too. `tests/test_schema.py` checks
both.

### Where the files are

| Folder | What is in it |
| --- | --- |
| `src/` | Flask. One folder per feature, and `utils/` for what every feature needs, such as access and errors |
| `src/client/src/` | The screens, in React. `features/` has one folder per feature |
| `database/` | `schema.sql`, the migrations, their rollbacks and sample data |
| `catalog/` | The courses, programs and outcomes that MSU-IIT publishes, to import in the Admin area |
| `docs/` | The diagram of the database |
| `tests/` | The tests of Flask and the database. The tests of the screens are next to their files, as `name.test.js` |
| `tools/` | `release.py`, which releases a tested branch on this computer and puts everything back if a check fails |

A feature has the same name in Flask and in the screens:

| Feature | Flask, in `src/` | Screens, in `src/client/src/features/` |
| --- | --- | --- |
| Signing in | `auth/` | `auth/` |
| Classes, courses to choose from, school years | `classes/` | `classes/` |
| Assessments and categories | `assessments/` | `assessments/` |
| Students in classes | `students/` | `students/` |
| Attendance | `attendance/` | `attendance/` |
| Scores, grades, grading scales, emails, print and Excel | `grades/` | `grades/` |
| Learning outcomes, program outcomes and targets | `outcomes/` | `outcomes/` |
| Admin area | `admin/`, one file per topic | `admin/`, one folder per topic |
| Home and profile | They use the routes of classes | `home/`, `profile/` |

In a feature of Flask, `controller.py` has the addresses, and `model.py` and the other files read and save the data. In the
screens, `app/` has the frame around every page, `components/ui/` has buttons, dialogs and fields, and `lib/` has code that
several features share. Code that only one feature uses is in the folder of that feature.

Names of files:

* **React components:** `PascalCase.jsx`, named after the component. Pages end in `Page`, tabs in `Tab` and dialogs in
  `Dialog`.
* **Other JavaScript:** `camelCase.js`. Hooks start with `use`.
* **Python files and folders:** `snake_case`. Tests are named after what they test, such as `test_grade_rules.py`.
* Two names must never differ only by capital letters. Windows sees them as the same file, and Linux does not.

### Where the rules are

* **Grades:** `src/grades/grade_rules.py`. After a change, update `tests/test_grade_rules.py`. Percentages and final grades are
  never stored, so they always follow the scores.
  Changing, moving and merging categories is in `src/assessments/categories.py`.
  Grading scales are in `src/grades/grading_scale.py`. The name "Final grade" is in `src/client/src/lib/labels.js`.
* **Attendance:** `src/attendance/attendance_rules.py`, tested in `tests/test_attendance.py`. Turning it on in the grade is in
  `settings.py`. In the grade, it is the category with `is_attendance`.
* **Page layout:** `components/ui/TabPage.jsx` is around the content of every tab of a class and of Admin, so the edges and the
  top are the same everywhere. On large screens the content is centered, and tables use the whole width.
* **Excel:** `src/grades/class_export.py` reads what is in the file, with the same functions as the pages. How it looks is in
  `class_workbook.py`. It calculates nothing, and always writes names as text, so none of them can run as a formula.
* **Program outcomes:** `src/outcomes/program_outcome_rules.py`, tested in `tests/test_program_outcome_rules.py`. Flask gives
  each PO its code. Codes only change when an admin edits them, and deleted ones are not reused.
* **Targets of learning outcomes:** `src/outcomes/targets.py`. An empty target uses the one of the class.
* **Outcomes of a class:** `src/outcomes/class_outcomes.py` decides which ones are shown. GE outcomes are in the same table
  as POs, without a program.
* **Access:** every route has `@for_everyone`, `@for_teachers` or `@for_admins`. A route without one is refused. For every
  address with a `class_id`, `src/utils/access.py` first checks that it is a class of this teacher. An ID in the rest of the
  address or in the data must be looked up together with that `class_id`. `tests/test_other_teachers.py` tries every route.
* **Deleted classes:** only marked in `classes.deleted_at`. New queries on `classes` need `deleted_at IS NULL`. The check in
  `src/utils/access.py` and `lock_class` already do it. Students of a deleted class still count as shared.
* **New students:** `src/students/new_students.py` has the checks for IDs, emails, programs and possible duplicates. A
  teacher only ever sees the name and ID of a student who is not in their class. Reviewing, importing the official list
  and merging are in `src/admin/students.py`.
* **Tables:** [docs/database.md](docs/database.md) has a diagram of every table and says what can be deleted. Scores and
  weights are exact decimals, so never convert them to `float` to compute. Rows that a migration removed or corrected are
  kept in the `removed_data` table. The app does not use it.
* **Change log:** admin actions, changed grading scales and grade categories, created or corrected students, and deleted or
  restored classes, are in the `change_log` table. Nobody can edit it.

To try POs and GE outcomes with sample data, run `database/sample_program_outcomes.sql` on a database that is not named
`mcs`.

### Commands

These only run in a terminal on the computer that hosts the app.

| Command | What it does |
| --- | --- |
| `flask import-teachers --by "Your Name"` | Approves the emails in `TEACHER_EMAILS` |
| `flask make-admin EMAIL --by "Your Name"` | Creates the first admin, or restores one |
| `flask correct-student ID --by "Your Name" --email NEW` | Corrects any student, and logs it |
| `flask check-scores` | Lists scores above the highest score in every class, and changes nothing |
| `flask grade-report` | Compares grades before and after the new rules, and changes nothing |

## Credits

Made by Group 9 for CSC181:

* Cejas, Francis Nelson M.
* Corpuz, Leonard John T.
* Jagonia, Andrei H.
* Macalangan, Yusuf Ali M.

Design and diagrams:

* Initial Design Link - [Figma](https://www.figma.com/design/WDhl0eEPd8RUWWzEwg2LP1/WEBAPP?node-id=0-1&t=dEA2kCbQilpG3vVg-1)
* Database diagram - [docs/database.md](docs/database.md)
