# Class Records System - Integrated Feature Project for my.iit

### Description

The Class Records System is a school project for fulfilling one of the requirements of the course CSC181 - Software Engineering.
This web application serves as a manager for the class records of the sections handled by a professor. Its features include
basic CRUD operations for sections and the assessments of said sections. Other features include visualization of the data of
each class record for better insights on the performance of each class.

#### Initial Design Link - [Figma](https://www.figma.com/design/WDhl0eEPd8RUWWzEwg2LP1/WEBAPP?node-id=0-1&t=dEA2kCbQilpG3vVg-1)
#### ERD Links - [Lucidchart](https://lucid.app/lucidchart/72331971-adcc-440c-83fa-7f3552e6fd61/edit?viewport_loc=985%2C892%2C2558%2C1226%2C0_0&invitationId=inv_16319316-f61b-4081-aa98-3f6e5a192d19), [Mermaid](https://www.mermaidchart.com/d/b8d652ff-2b7f-4553-89fb-6793d4b8f612)

### Project Members (Group 9)

* Cejas, Francis Nelson M.
* Corpuz, Leonard John T.
* Jagonia, Andrei H.
* Macalangan, Yusuf Ali M.

### Tech Stack

![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?style=for-the-badge&logo=flask&logoColor=white)
![React](https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)

### Setup

You need Python 3.13, Node.js, and PostgreSQL. Run these from the project folder.

1. Create the database. The sample data is made up.

   ```bash
   createdb -U postgres mcs
   psql -U postgres -d mcs -f database/schema.sql
   psql -U postgres -d mcs -f database/sample_data.sql
   ```

   If you already have a database, back it up first, then run the new files in `database/migrations` in order.
   Each one can be undone with the file of the same name in `database/rollbacks`.

   Follow the checklist in [docs/moving-to-the-real-database.md](docs/moving-to-the-real-database.md).

2. Copy `.env.example` to `.env` and fill it in.

3. Install the packages and build the frontend.

   ```bash
   pip install -r requirements.txt
   cd src/client
   npm install
   npm run build
   cd ../..
   ```

4. Approve the first people. The accounts in `TEACHER_EMAILS` become teachers, and one of them becomes the first admin.

   ```bash
   flask import-teachers --by "Your name"
   flask make-admin your.name@g.msuiit.edu.ph --by "Your name"
   ```

5. Start the app, then open the address it shows.

   ```bash
   flask run
   ```

Emails go to a test inbox until you set `EMAIL_TEST_MODE=false` in `.env`.

### Grade rules

Flask computes every percentage and GWA. All the rules are in `src/utils/grades.py`: missing scores, rounding,
weights and the GWA cutoffs. After changing a rule, update `tests/test_grades.py` and run `flask recalculate-grades`.

* `flask grade-report` compares every grade before and after the new rules. It never changes data.
* `flask recalculate-grades` updates stored percentages. It shows what will change and asks first.

### Program outcomes

A program has program outcomes (POs) and a class has learning outcomes (LOs). Admins manage programs and POs in the
Admin area. Teachers tick which LOs support which POs in the Outcomes tab of their own classes. Assessments are only
linked to LOs, and grades never depend on POs.

The rules are in `src/utils/program_outcomes.py`. After changing one, update `tests/test_program_outcome_rules.py`.

* A student's PO result is the average of the linked LOs that have a score. The target is 60% everywhere.
* The app gives the codes: PO1, PO2 and so on. They only change when an admin edits them, and deleted ones are not reused.
* A link has no level. It is there or it is not.
* Students only count for the POs of their own program.
* Every class has its own LOs. Duplicating a class copies them with their links.
* Every class keeps at least one LO, and every program keeps at least one active PO.
* Older classes without LOs and programs without POs show "Needs setup" and keep working.
* Admins see totals. Groups of fewer than 5 students are hidden.

To try it with sample POs, run `database/sample_program_outcomes.sql` on a test database. It refuses to run on `mcs`.

### Deleted classes

A teacher can delete their own classes. A deleted class is only marked with a date in `section.deleted_at`. It is hidden
everywhere, but nothing in it is removed, so it can be restored from the Deleted classes page as it was. Its codes and term
stay taken. Deletes and restores are in the change log.

New queries on `section` need `deleted_at IS NULL`. `get_owned_section` and `lock_section` already check it. Students of a
deleted class still count as shared, so nobody else can change their email before the class comes back.

### Teachers and admins

Teachers manage their own classes. Admins also approve and deactivate teachers, assign roles, correct students who are
shared by several teachers, manage programs, and read the change log. They can't open the classes or scores of someone else.

* Someone new signs in and waits until an admin approves them in the Admin area. An admin can also add them first.
* Every route has a rule in Flask: `@for_everyone`, `@for_teachers` or `@for_admins`. A route without one is refused.
* Admin actions are saved in the `change_log` table. Nobody can edit or delete them.

These commands are for the person who maintains the system. They only run in a terminal on the computer that hosts the
app, and every change is logged.

* `flask make-admin EMAIL --by "Your name"` creates the first admin, or restores one if no admin can sign in.
* `flask correct-student ID --by "Your name" --email new.address@g.msuiit.edu.ph` corrects any student.

To add roles to an existing database, follow [docs/releasing-roles.md](docs/releasing-roles.md).

### Tests

The tests use their own database, which is wiped on every run.

```bash
pip install pytest
createdb -U postgres mcs_test
python -m pytest
```
