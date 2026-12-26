# Moving the new grade rules to the real database

Run everything in one PowerShell window, in the project folder, on the `backend-grades` code.
Stop at any step that does not give the expected result. Until step 5, nothing touches the real database.

```powershell
$env:Path += ";C:\Program Files\PostgreSQL\17\bin"
$env:PGUSER = "postgres"
$env:PGHOST = "localhost"
.venv\Scripts\activate
```

## 1. Back up

- [ ] Stop Flask, so nobody can save scores.
- [ ] Save the backup outside the project folder. It has student data, so never put it on GitHub.

```powershell
pg_dump -d mcs -Fc -f "$HOME\Documents\mcs_backup.dump"
```

## 2. Test the backup

- [ ] Restore it to a new database, then compare it with the real one. The numbers must be the same.

```powershell
createdb mcs_rehearsal
pg_restore --exit-on-error --no-owner -d mcs_rehearsal "$HOME\Documents\mcs_backup.dump"
psql -d mcs -f database/checks/status.sql
psql -d mcs_rehearsal -f database/checks/status.sql
```

## 3. Rehearse on the copy

- [ ] Run only the migrations that show `f` (not done yet) in the result above, in order.

```powershell
psql -v ON_ERROR_STOP=1 -d mcs_rehearsal -f database/migrations/001_enrollment_key_and_title_length.sql
psql -v ON_ERROR_STOP=1 -d mcs_rehearsal -f database/migrations/002_login_sessions.sql
psql -v ON_ERROR_STOP=1 -d mcs_rehearsal -f database/migrations/003_student_change_log.sql
psql -v ON_ERROR_STOP=1 -d mcs_rehearsal -f database/migrations/004_missing_scores.sql
psql -d mcs_rehearsal -f database/checks/status.sql
```

- [ ] All four show `t`, and every number is the same as before. If 004 says "Fix these first", correct those
      scores or assessments in the app, then start again from step 1.

## 4. Review the report

- [ ] Use the copy, not the real database. Both commands print the database name first.

```powershell
$env:DATABASE = "mcs_rehearsal"
flask grade-report --csv "$HOME\Documents\grade_report.csv"
flask recalculate-grades
```

- [ ] You understand and agree with every changed grade in the report.
- [ ] Run `flask run` and check a few classes in the app, including print. Keep `EMAIL_TEST_MODE=true`. Stop Flask.
- [ ] Go back to the real database: `Remove-Item Env:DATABASE`

## 5. Migrate the real database

- [ ] If anyone saved something after step 1, make a new backup and repeat steps 2 to 4 with it.
- [ ] Run the same migrations as in step 3, but with `-d mcs`.
- [ ] Run `flask recalculate-grades`. It must say `Database: mcs`.

## 6. Verify

- [ ] `psql -d mcs -f database/checks/status.sql` shows `t` four times and the same numbers as in step 1.
- [ ] `flask grade-report` gives the same result as in step 4, without outdated percentages.
- [ ] Start Flask, sign in, open a class, change one score and change it back, then sign out.
- [ ] Keep the backup until the semester is over. Delete the copy with `dropdb mcs_rehearsal`.

## 7. Roll back, if needed

Stop Flask first, then choose one.

**Best if nothing was saved after the migration:** go back to the backup. The migrated database stays as it is.

```powershell
createdb mcs_restored
pg_restore --exit-on-error --no-owner -d mcs_restored "$HOME\Documents\mcs_backup.dump"
```

Then set `DATABASE=mcs_restored` in `.env`.

**If new scores must be kept:** undo only the grade change. Every missing score becomes 0 again, and is listed
in the table `rollback_004_missing_scores`. Migrations 001 to 003 can stay.

```powershell
psql -v ON_ERROR_STOP=1 -d mcs -f database/rollbacks/004_missing_scores.sql
```

Both ways also need the older code:

```powershell
git switch main
cd src/client; npm install; npm run build; cd ../..
```
