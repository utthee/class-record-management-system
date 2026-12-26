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

   If you already have a database, back it up and run the files in `database/migrations` instead.

2. Copy `.env.example` to `.env` and fill it in. Only the accounts in `TEACHER_EMAILS` can log in.

3. Install the packages and build the frontend.

   ```bash
   pip install -r requirements.txt
   cd src/client
   npm install --legacy-peer-deps
   npm run build
   cd ../..
   ```

4. Start the app, then open the address it shows.

   ```bash
   flask run
   ```

Emails go to a test inbox until you set `EMAIL_TEST_MODE=false` in `.env`.

### Tests

The tests use their own database, which is wiped on every run.

```bash
pip install pytest
createdb -U postgres mcs_test
python -m pytest
```
