# For developers

Which folder has what, and how to name files, is in the [README](../README.md#where-the-files-are).

* [Test](#test)
* [Change the screens](#change-the-screens)
* [Take the screenshots again](#take-the-screenshots-again)
* [Update the packages](#update-the-packages)
* [Update an existing database](#update-an-existing-database)
* [Where the rules are](#where-the-rules-are)
* [Commands](#commands)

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

## Change the screens

While you change the screens, run `npm run dev --prefix src/client` next to `flask run`. It shows changes right away.

## Take the screenshots again

`tools/screenshots.py` takes the pictures in `docs/screenshots` again. Run it after the design changes:

```bash
pip install -r requirements-dev.txt
npm run build --prefix src/client
createdb -h localhost -U postgres mcs_screenshots_test
python tools/screenshots.py
```

The `createdb` line is only needed the first time. It uses Chrome or Edge, and a made-up teacher, students and scores in that
database, which it empties first. It refuses a database that does not end in `_test`, so it never touches `mcs`. Look at the
pictures before you commit them.

GitHub can keep showing a saved copy of a picture that changed but has the same name. So give new pictures new names: raise
`VERSION` in the script, change the links in the README, and delete the old files.

## Update the packages

Every package has an exact version in `requirements.txt` and `src/client/package-lock.json`, so every install is the
same. After you get a new version of the code, install them again:

```bash
pip install -r requirements.txt
npm ci --prefix src/client
```

To look for known security problems, run `npm audit --prefix src/client`, and `pip-audit -r requirements.txt` after
`pip install pip-audit`. Update one package at a time and run all tests after each. For Python, change the version in
`requirements.txt`.

## Update an existing database

[Back up the database](running.md#back-up) and stop the app. This shows which updates are done:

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

Then build the screens again, see [step 3](../README.md#3-install-the-packages). Each one after 001 can be
undone with the file of the same name in `database/rollbacks`, the newest first. A database made from `schema.sql` already has all of them.

After you write a new migration, change `schema.sql` and the diagram in `docs/database.md` too. `tests/test_schema.py` checks
both.

## Where the rules are

* **Grades:** `src/grades/grade_rules.py`. After a change, update `tests/test_grade_rules.py`. Percentages and final grades are
  never stored, so they always follow the scores.
  Changing, moving and merging categories is in `src/assessments/categories.py`.
  Grading scales are in `src/grades/grading_scale.py`. The name "Final grade" is in `src/client/src/lib/labels.js`.
* **Overview of a class:** `src/overview/model.py` only counts and averages what the other pages show. What it says about it, such as
  what needs attention, is in `src/client/src/features/overview/overview.js`. The Grades tab has the same list
  (`components/ui/AttentionList.jsx`) and the same words (`features/grades/gradeAttention.js`), but may name students.
* **Saved right away:** scores, attendance marks and outcome links each have a book (`scoreBook.js`, `attendanceBook.js`,
  `linkBook.js`) that sends every change and keeps what failed. They share `SaveStatus.jsx` and `LeaveGuard.jsx` in `components/ui/`.
* **Attendance:** `src/attendance/attendance_rules.py`, tested in `tests/test_attendance.py`. Turning it on in the grade is in
  `settings.py`. In the grade, it is the category with `is_attendance`.
* **Name of the app:** the name, full name, tagline and note are only in `src/client/src/lib/app.json`. The README repeats them, and
  `tests/test_app_name.py` checks that it says the same.
* **Status of a student:** "Passed", "Failed", "Incomplete" and the words of the Overview are only in `src/client/src/lib/statusWords.json`.
* **Logo of the school:** `src/school_logo/logo.py`. Emails with it are sent one by one, because Resend takes no pictures in a batch.
* **Page layout:** `src/client/src/components/ui/TabPage.jsx` is around the content of every tab of a class and of Admin, so the edges and the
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
* **Tables:** [docs/database.md](database.md) has a diagram of every table and says what can be deleted. Scores and
  weights are exact decimals, so never convert them to `float` to compute. Rows that a migration removed or corrected are
  kept in the `removed_data` table. The app does not use it.
* **Change log:** admin actions, changed grading scales and grade categories, created or corrected students, attendance settings, and
  deleted or restored classes, are in the `change_log` table. Nobody can edit it.

To try POs and GE outcomes with sample data, run `database/sample_program_outcomes.sql` on a database that is not named
`mcs`.

## Commands

These only run in a terminal on the computer that hosts the app.

| Command | What it does |
| --- | --- |
| `flask import-teachers --by "Your Name"` | Approves the emails in `TEACHER_EMAILS` |
| `flask make-admin EMAIL --by "Your Name"` | Creates the first admin, or restores one |
| `flask correct-student ID --by "Your Name" --email NEW` | Corrects any student, and logs it |
| `flask check-scores` | Lists scores above the highest score in every class, and changes nothing |
| `flask grade-report` | Compares grades before and after the new rules, and changes nothing |
