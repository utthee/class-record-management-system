# Talaan for MSU-IIT

**Class records for MSU-IIT teachers**

A web app where teachers keep scores, attendance, final grades and learning outcomes in one place.

<sub>A student project for MSU-IIT teachers.</sub>

![Home page with six classes, each with its own color and number of students](docs/screenshots/home-v1.png)

*Home: every class of a teacher, by term.*

It is built with Flask, React and PostgreSQL, and works on computers, tablets and phones, and with a keyboard. It started as a
group project for CSC181 (Software Engineering). Everybody in the screenshots is made up.

* [Main features](#main-features)
* [Install and run](#install-and-run)
* [Where the files are](#where-the-files-are)
* [Credits](#credits)

| More to read | |
| --- | --- |
| [Rules](docs/rules.md) | Who can do what, and how grades, attendance and outcomes are calculated |
| [Run it for a school](docs/running.md) | Add real students, import the school catalog, back up and restore |
| [For developers](docs/development.md) | Tests, updates, and where each rule is in the code |
| [Database](docs/database.md) | A diagram of every table |

## Main features

### Overview of a class

![Overview of a class, with what needs attention, the class average, and how many students have each final grade](docs/screenshots/overview-v1.png)

*Overview: what to fix first, and how the class is doing. A new class shows how to start instead.*

### Scores and grades

![Grades of a class, with scores in categories and one final grade shown as INC](docs/screenshots/grades-v1.png)

*Grades: scores by category, and the final grade next to them. INC means that counted work is still missing.*

* **Scores.** Type them in a grid like a spreadsheet, with paste, fill and undo. Every score is saved right away.
* **Classwork.** Add exams, quizzes, projects and other work, each with a highest score and a category.
* **Weighted categories.** Each class has categories such as Quizzes 25%. Teachers can change them, and see the old and new
  grades before a change is saved.
* **INC.** While counted work is missing, the final grade is INC, and the current result is shown as "so far". A missing score
  is never a 0.
* **Grading scale.** Each class shows which percentage gives which final grade. Teachers can change it for their own classes.
* **Print and email.** Print the Report of Grades and the attendance, or email students their own grade. Their replies go to the
  teacher.
* **Excel.** Export a class as an .xlsx file with every score, the final grades, attendance and the outcome results.

### Attendance

![Taking attendance on a computer, with one student late and one near the absence limit](docs/screenshots/take-attendance-v1.png)

*Take attendance: "Mark all present", then change the exceptions.*

<img src="docs/screenshots/take-attendance-phone-v1.png" alt="Taking attendance on a phone, with large buttons for each student" width="260">

*The same page on a phone.*

* **Class days.** Mark each student Present, Late, Absent or Excused, with a note. A day can have a lecture and a lab.
* **Results.** See every class day in one table, with a rate per student and a warning near the absence limit.
* **In the grade, if you want.** It counts in no grade until the teacher turns it on, with its own weight.
* **Late joiners.** Set the day a student joined, and earlier days do not count as "Not marked".

### Outcomes

![Results of four learning outcomes, with the share of students who reached the target](docs/screenshots/outcome-results-v1.png)

*Learning outcomes: how many students reached the target of each one.*

* **Learning outcomes (LOs).** Link assessments to LOs, and see how many students reached each one.
* **Program outcomes (POs).** Link LOs to POs, and see the results per class and per program.
* **General education (GE).** GE courses have their own outcomes, for the students of every program.

### Classes and admin

* **Classes.** Create, edit and duplicate classes. A deleted class can be restored with everything in it.
* **Students.** Add students by ID or import a CSV file. Students who are not in the system yet are created on the way.
* **Courses.** Each course has a department, its programs, and learning outcomes that new classes start with.
* **Sign-in.** People use their school Google account, and an admin approves them first. Teachers only see their own classes.
* **Admin area.** Manage teachers, students, courses, programs, school years and the school grading scale, import the catalog
  of MSU-IIT, and read the change log.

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

`SHOW_SCHOOL_LOGO` shows the logo of the school in the app, print, Excel and emails. The logo is not in this repository: put it
in the project folder as `msu-iit-logo.png`, then set this to `true` and restart the app. Without the file, everything works the
same.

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

Next: [add real students and school years](docs/running.md#add-real-students-and-school-years), or
[import the catalog of the school](docs/running.md#import-the-catalog-of-the-school).

### If something goes wrong

| Problem | Fix |
| --- | --- |
| `password authentication failed` | Check `PASSWORD` in `.env`. |
| `createdb` or `psql` is not found | On Windows, run the `$env:Path` line in step 4 again. It only counts for one window. |
| "Google sign-in is not set up" | Fill in `CLIENT_ID` in `.env`, then restart the app. |
| Google says the origin is not allowed | Check the four addresses in step 5. A change can take a few minutes. |
| "Waiting for approval" after you sign in | Do step 7 with the email you signed in with. |
| The page is empty or "Not Found" | Build the screens again, see step 3. |
| A class can't be saved because the term is not open yet | An admin [adds the school year](docs/running.md#add-real-students-and-school-years). |

## Where the files are

| Folder | What is in it |
| --- | --- |
| `src/` | Flask. One folder per feature, and `utils/` for what every feature needs, such as access and errors |
| `src/client/src/` | The screens, in React. `features/` has one folder per feature |
| `database/` | `schema.sql`, the migrations, their rollbacks and sample data |
| `catalog/` | The courses, programs and outcomes that MSU-IIT publishes, to import in the Admin area |
| `docs/` | The rules, the guides, the diagram of the database and the screenshots |
| `tests/` | The tests of Flask and the database. The tests of the screens are next to their files, as `name.test.js` |
| `tools/` | `release.py` releases a tested branch on this computer and puts everything back if a check fails. `screenshots.py` takes the pictures of this page |

A feature has the same name in Flask and in the screens:

| Feature | Flask, in `src/` | Screens, in `src/client/src/features/` |
| --- | --- | --- |
| Signing in | `auth/` | `auth/` |
| Classes, courses to choose from, school years | `classes/` | `classes/` |
| Assessments and categories | `assessments/` | `assessments/` |
| Students in classes | `students/` | `students/` |
| Overview of a class | `overview/` | `overview/` |
| Attendance | `attendance/` | `attendance/` |
| Logo of the school | `school_logo/` | `lib/schoolLogo.js` and `components/ui/SchoolLogo.jsx`, because every feature can use it |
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

## Credits

Made by Group 9 for CSC181:

* Cejas, Francis Nelson M.
* Corpuz, Leonard John T.
* Jagonia, Andrei H.
* Macalangan, Yusuf Ali M.

Design and diagrams:

* Initial Design Link - [Figma](https://www.figma.com/design/WDhl0eEPd8RUWWzEwg2LP1/WEBAPP?node-id=0-1&t=dEA2kCbQilpG3vVg-1)
* Database diagram - [docs/database.md](docs/database.md)
