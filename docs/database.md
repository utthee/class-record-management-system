# Database

The tables are in [`database/schema.sql`](../database/schema.sql). `tests/test_schema.py` checks that this page has every table
and every link between them.

* [Rules](#rules)
* [Classes and scores](#classes-and-scores)
* [Courses, programs and outcomes](#courses-programs-and-outcomes)
* [Accounts and records](#accounts-and-records)
* [What happens when something is deleted](#what-happens-when-something-is-deleted)

## Rules

* **One permanent ID.** Everything that has a page or belongs to something else has its own `id`, and it never changes. A
  course code or a section can be corrected without touching any score.
* **Real-world values are still unique:** student number, email, course code, program code, and the course, term and section
  of a class together.
* **A score belongs to one enrollment and one assessment.** Both links also have the class in them, so the database refuses a
  score when the student and the assessment are from different classes. The outcomes of an assessment work the same way.
* **Every assessment is in one category of its class.** The weight belongs to the category, not to the assessment.
* **Percentages and final grades are never stored.** They are calculated from the scores every time.
* **Times.** `created_at` and `updated_at` are empty for rows from before migrations 021 to 028, because nobody knows them.
* **Names.** Tables are plural. A link to another table is its name and `_id`.

## Classes and scores

```mermaid
erDiagram
    users ||--o{ classes : teaches
    courses ||--o{ classes : "is given as"
    terms ||--o{ classes : "is the time of"
    classes ||--o{ enrollments : has
    students ||--o{ enrollments : "is in"
    classes ||--o{ assessments : has
    classes ||--o{ grade_categories : "is graded with"
    grade_categories ||--o{ assessments : contains
    enrollments ||--o{ scores : gets
    assessments ||--o{ scores : "is graded with"
    classes ||--o{ attendance_sessions : has
    attendance_sessions ||--o{ attendance_marks : has
    enrollments ||--o{ attendance_marks : gets
    classes ||--o{ learning_outcomes : has
    assessments ||--o{ assessment_learning_outcomes : measures
    learning_outcomes ||--o{ assessment_learning_outcomes : "is measured by"
    programs ||--o{ students : "is studied by"
    users ||--o{ students : "added new"

    terms {
        int id PK
        text academic_year "unique with semester"
        int semester "1, 2 or 3 for summer"
    }
    classes {
        int id PK
        int course_id FK "unique with term and section"
        int term_id FK
        text section_code
        int teacher_id FK
        text custom_name "only if it is not the name of the course"
        int outcome_target
        numeric[] grading_scale
        numeric late_percent "how much of a class day Late counts"
        int absence_limit "only a warning"
        time deleted_at "can still be restored"
    }
    students {
        int id PK
        text student_number UK
        text email UK
        int program_id FK
        int created_by FK
        bool needs_review
    }
    enrollments {
        int id PK
        int class_id FK "unique with student"
        int student_id FK
        date joined_on "only for a late joiner"
    }
    assessments {
        int id PK
        int class_id FK "unique with title"
        text title
        int max_score
        int category_id FK
        bool is_counted "practice work is not"
    }
    grade_categories {
        int id PK
        int class_id FK "unique with name"
        text name
        numeric weight
        text counting "points or equal"
        int display_order
        bool is_attendance "at most one per class, without assessments"
    }
    scores {
        int enrollment_id PK,FK
        int assessment_id PK,FK
        int class_id FK "the same for both"
        numeric score "empty means missing"
    }
    attendance_sessions {
        int id PK
        int class_id FK "unique with date and label"
        date held_on
        text label "such as Lecture or Lab"
    }
    attendance_marks {
        int session_id PK,FK
        int enrollment_id PK,FK
        int class_id FK "the same for both"
        text status "present, late, absent or excused"
        text note
    }
    learning_outcomes {
        int id PK
        int class_id FK "unique with number"
        int number "1 is LO1"
        text description
        int target "empty means the one of the class"
    }
    assessment_learning_outcomes {
        int assessment_id PK,FK
        int learning_outcome_id PK,FK
        int class_id FK "the same for both"
    }
```

## Courses, programs and outcomes

```mermaid
erDiagram
    colleges ||--o{ departments : has
    departments ||--o{ courses : offers
    colleges ||--o{ programs : gives
    departments ||--o{ programs : gives
    users ||--o{ courses : "added new"
    courses ||--o{ program_courses : "is in"
    programs ||--o{ program_courses : has
    programs ||--o{ outcomes : has
    programs ||--o{ deleted_outcome_codes : "does not use again"
    courses ||--o{ course_learning_outcomes : "starts classes with"
    course_learning_outcomes ||--o{ course_learning_outcome_links : supports
    outcomes ||--o{ course_learning_outcome_links : "is supported by"
    learning_outcomes ||--o{ learning_outcome_links : supports
    outcomes ||--o{ learning_outcome_links : "is supported by"

    colleges {
        int id PK
        text code UK
        text name
    }
    departments {
        int id PK
        int college_id FK "empty until an admin chooses"
        text name UK
    }
    courses {
        int id PK
        text code UK
        text name "empty until an admin chooses"
        int department_id FK
        bool is_ge "general education"
        bool needs_review
    }
    programs {
        int id PK
        text code UK
        text name "empty means Needs setup"
        int college_id FK
        int department_id FK
    }
    program_courses {
        int id PK
        int program_id FK "unique with course and year"
        int course_id FK
        text type "major, service, elective or ge"
        int curriculum_year
    }
    outcomes {
        int id PK
        int program_id FK "empty for a GE outcome"
        text code "unique in the program, or in GE"
        text description
        bool is_active
    }
    deleted_outcome_codes {
        int program_id FK
        text code
    }
    course_learning_outcomes {
        int id PK
        int course_id FK
        int number
        text description
    }
    course_learning_outcome_links {
        int course_learning_outcome_id PK,FK
        int outcome_id PK,FK
    }
    learning_outcome_links {
        int learning_outcome_id PK,FK
        int outcome_id PK,FK
    }
```

* Colleges, departments, programs, outcomes, courses and program_courses also have `needs_review` and `source`: the official
  page that a record was imported from. See [the catalog](../README.md#import-the-catalog-of-the-school).
* A learning outcome always belongs to one class. The defaults of a course are only copied into a new class, so changing them
  later never changes an existing class.
* The outcomes of a program (PO) and of general education (GE) are in one table, because they work the same way. A GE outcome
  has no program.
* A class shows the GE outcomes if its course is GE, the outcomes of the programs that its course is linked to, and every
  outcome that it is linked to already.

## Accounts and records

```mermaid
erDiagram
    departments ||--o{ users : has
    users ||--o{ login_sessions : "is signed in with"
    users ||--o{ dismissed_email_notices : hid
    students ||--o{ dismissed_email_notices : "is about"

    users {
        int id PK
        text email UK
        text role "teacher or admin"
        text status
        int department_id FK
    }
    login_sessions {
        text id PK "a hash of the token"
        int user_id FK
        time expires_at
    }
    dismissed_email_notices {
        int user_id PK,FK
        int student_id PK,FK
        time email_changed_at
    }
    school_settings {
        bool id PK "always one row"
        numeric[] grading_scale
        bool can_customize_scale
    }
    change_log {
        int id PK
        text action
        text target
        jsonb changes "nobody can edit it"
    }
    removed_data {
        text source
        jsonb data "what migrations removed or corrected"
    }
```

The change log has no links on purpose. An entry stays readable when the account, class or course in it is gone.

## What happens when something is deleted

A score is never deleted because something else is. The database refuses to delete anything that still has scores under it. The
app has to delete the scores first, in the same step, and only does so after the teacher confirms it.

| When this is deleted | This happens |
| --- | --- |
| A class or enrollment with scores or attendance, an assessment with scores, or a class day with marks | Refused. In the app, a class is only marked as deleted |
| A student who is in a class, a course or term with classes, or a teacher with classes | Refused |
| A learning outcome that an assessment uses, or a category with assessments | Refused |
| A program with students or outcomes, or an outcome that is linked | Refused |
| A college with departments, or a department with courses or teachers | Refused |
| An assessment, or a learning outcome of a class | Its links to outcomes are deleted with it |
| A course without classes | Its links to programs and its default learning outcomes are deleted with it |
| A program that nothing uses | Its list of old outcome codes is deleted with it. The app also refuses while a course is linked to it |
| An account | Its sign-ins and hidden notices are deleted with it |
