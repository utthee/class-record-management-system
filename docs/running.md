# Run it for a school

What an admin needs after the [installation](../README.md#install-and-run).

* [Add real students and school years](#add-real-students-and-school-years)
* [Import the catalog of the school](#import-the-catalog-of-the-school)
* [Back up and restore](#back-up-and-restore)

## Add real students and school years

**Students.** An admin imports the official list in Admin, Students, Import student list. The page has a CSV template, and
shows every change before it is saved. Teachers can also add single students, or a CSV file, in People. Those students
wait under "Needs review" in Admin, but can already be graded. "CSV" and "CSV UTF-8" from Excel both work, with the ñ in
names.

**Courses and departments.** Teachers add missing courses while they create a class. An admin checks them under "Needs
attention" in Admin, Courses. Colleges and departments are in Admin, Settings.

**School years.** An admin adds the next one in Admin, Settings. The app fills it in and reminds admins when the current
one is missing. A year that any class uses, even a deleted one, can't be removed.

**Large schools.** The app was tested with 230,000 students, 28,750 classes, 9.2 million scores and 23 million attendance
marks. The pages of a class and saving a score took well under a tenth of a second. The list of shared students in Admin took about
2 seconds. Results of a program took 5 seconds for 690 classes, so choose one term if a program has thousands of them.

## Import the catalog of the school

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

## Back up and restore

A backup is one file with everything in the database: accounts, classes, students, scores and settings. It has private
student data, so keep it outside the project folder and never put it on GitHub. Your `.env` is not in it, so keep a copy of
that file in a safe place too.

Each command asks for the password of `postgres`. On Windows, run the `$env:Path` line from
[step 4](../README.md#4-create-the-database) first.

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

4. If the backup is from an older version of the app, [update the database](development.md#update-an-existing-database).
5. Run `flask run` and check your classes. Everything that was saved after the backup is now only in `mcs_old`. When you are
   sure that you don't need it, delete it with `dropdb -h localhost -U postgres mcs_old`.

**On a new computer,** follow [Install and run](../README.md#install-and-run), but in step 4 only run the first command. Then restore the
backup into it, and skip step 7. Use the same or a newer version of PostgreSQL:

```bash
pg_restore -h localhost -U postgres --exit-on-error --no-owner -d mcs "$HOME/mcs-2026-12-27.dump"
```
