# Rules

Who can do what, and how the app calculates grades, attendance and outcomes.

* [Roles](#roles)
* [Grading rules](#grading-rules)
* [Attendance rules](#attendance-rules)
* [Outcome rules](#outcome-rules)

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
* While counted work is missing, the final grade is **INC**. The app, the Excel file and the emails show the current
  result separately, as "so far". The printed Report of Grades shows only INC, because it is a document to submit.
  The same goes for a class where a category has no work that counts yet.
* **Status.** A student with a final grade has "Passed" or "Failed". While counted work is missing it is "Incomplete". The
  Overview then says "Passing so far" and "Failing so far".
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

## Attendance rules

A class day has a date and, if there are several on one day, a label.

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
