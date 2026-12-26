# Releasing roles and the Admin area

Run everything in one PowerShell window, in the project folder. If a step does not give the expected result,
stop there. Nothing touches the real database until step 5.

## 1. Before you start

- [ ] **The grades release is live and verified.** Migration 005 stops by itself if 004 is missing, but it can't know
      whether you verified the release.
- [ ] If the grades release needed a fix, bring it into `rbac` and run all tests again:

```powershell
git switch rbac
git merge main
python -m pytest
cd src/client; npm ci; npm test; npm run build; cd ../..
```

- [ ] `TEACHER_EMAILS` in `.env` has the teachers who should keep access. Do not delete it. A rollback needs it.
- [ ] You know which school email will be the first admin.

## 2. Stop the app and set up

- [ ] Press Ctrl+C in the Flask window. **Keep the app closed until step 7.**

```powershell
.venv\Scripts\activate
Remove-Item Env:DATABASE -ErrorAction SilentlyContinue
$env:Path += ";C:\Program Files\PostgreSQL\17\bin"
$env:PGUSER = "postgres"
$env:PGHOST = "localhost"
```

## 3. Back up and test the backup

```powershell
$backup = "$HOME\Documents\mcs_before_roles_$(Get-Date -Format yyyyMMdd_HHmm).dump"
pg_dump -d mcs -Fc -f $backup
createdb mcs_roles_rehearsal
pg_restore --exit-on-error --no-owner -d mcs_roles_rehearsal $backup
psql -d mcs -f database/checks/status.sql
psql -d mcs_roles_rehearsal -f database/checks/status.sql
```

- [ ] Both results are the same. 001 to 004 show `t`. 005 and 006 show `f`. Save these numbers.

## 4. Rehearse on the copy

```powershell
$env:DATABASE = "mcs_roles_rehearsal"
psql -v ON_ERROR_STOP=1 -d mcs_roles_rehearsal -f database/migrations/005_roles_and_change_log.sql
psql -v ON_ERROR_STOP=1 -d mcs_roles_rehearsal -f database/migrations/006_email_notices.sql
flask import-teachers --by "Your name"
flask make-admin your.name@g.msuiit.edu.ph --by "Your name"
flask run
```

- [ ] Each migration ends with `COMMIT`. Both flask commands print `Database: mcs_roles_rehearsal`.
- [ ] In the preview of `import-teachers`, nobody in "keep waiting" should have access already.
- [ ] Flask starts **without** the warning `THERE IS NO ACTIVE ADMIN`.
- [ ] You can sign in, open the Admin area, and see your own classes with the same grades.
- [ ] Press Ctrl+C, then go back to the real database: `Remove-Item Env:DATABASE`

## 5. Migrate the real database

```powershell
psql -v ON_ERROR_STOP=1 -d mcs -f database/migrations/005_roles_and_change_log.sql
psql -v ON_ERROR_STOP=1 -d mcs -f database/migrations/006_email_notices.sql
```

- [ ] Each one ends with `COMMIT`. If one shows `ERROR`, that file changed nothing. Stop there.

## 6. Give access back, before the app reopens

After the migration, nobody has access. Skipping this step locks everyone out. Both commands may still show the
warning `THERE IS NO ACTIVE ADMIN`, because it appears until `make-admin` is finished.

```powershell
flask import-teachers --by "Your name"
flask make-admin your.name@g.msuiit.edu.ph --by "Your name"
psql -d mcs -c "SELECT email, role, status FROM users ORDER BY status, email"
psql -d mcs -f database/checks/status.sql
```

- [ ] Both commands print `Database: mcs`.
- [ ] At least one person is `admin` and `active`, and every current teacher is `active`.
- [ ] All six migrations show `t`. The other numbers are the same as in step 3. Only `users` can be higher, for
      teachers in the list who never signed in.

## 7. Merge, build and start

```powershell
git tag before-roles main
git switch main
git merge --ff-only rbac
cd src/client; npm ci; npm run build; cd ../..
flask run
```

- [ ] The merge says `Fast-forward`, the build says `built in`, and Flask starts without the admin warning.

## 8. Verify before telling the teachers

- [ ] The admin can sign in, sees the Admin area, and sees their own classes.
- [ ] A teacher can sign in, sees their own classes with the same grades, and has no Admin link.
- [ ] The change log shows the approved teachers and the first admin.
- [ ] Tell the teachers that they must sign in again if the app asks for it.

## 9. Roll back, if needed

Stop Flask first. Changes made **after step 7** decide which way is best.

**A. Nothing was saved after step 7:** restore the backup.

```powershell
createdb mcs_restored
pg_restore --exit-on-error --no-owner -d mcs_restored $backup
```

Then set `DATABASE=mcs_restored` in `.env`.

**B. New scores must be kept:** undo only the roles. Classes, scores and grades are not touched. Roles, statuses,
faculty details and the log are kept in `rollback_005_users` and `rollback_005_change_log`.

```powershell
psql -v ON_ERROR_STOP=1 -d mcs -f database/rollbacks/006_email_notices.sql
psql -v ON_ERROR_STOP=1 -d mcs -f database/rollbacks/005_roles_and_change_log.sql
```

**Both ways need the older code**, which reads `TEACHER_EMAILS` again. Someone who was deactivated or declined gets
access back if they are still in that list, so check it first.

```powershell
git switch --detach before-roles
cd src/client; npm ci; npm run build; cd ../..
flask run
```

## 10. When the release is confirmed

- [ ] Remove `TEACHER_EMAILS` from `.env`, because it is not used anymore.
- [ ] Delete the copy: `dropdb mcs_roles_rehearsal`
