"""
The attendance rules. They are all here, so they are easy to change.

- Present counts 100% and Absent 0%. Late counts what the teacher chose for the class, 50% at first.
- Excused is left out, so it neither helps nor hurts.
- A student who is not marked in a session is not absent. It is left out too.
- The attendance rate is the average of what is left. It is also the result in the grade, if the teacher
  turned that on: without any mark the grade is incomplete, and with only Excused the category is left out.
- The absence limit only warns. It counts Absent, not Late, and never changes a grade.
"""
from decimal import Decimal
from fractions import Fraction
from typing import NamedTuple

STATUSES = ("present", "late", "absent", "excused")
LATE_PERCENT = Decimal(50)  # what a new class starts with
CATEGORY_NAME = "Attendance"


class Attendance(NamedTuple):
    """How often one student has each status in one class."""
    present: int
    late: int
    absent: int
    excused: int
    late_percent: Decimal

    @property
    def is_marked(self) -> bool:
        return self.present + self.late + self.absent + self.excused > 0

    @property
    def result(self) -> Fraction | None:
        """Where 1 is 100%. None if nothing counts, because there are no marks or only Excused."""
        counted = self.present + self.late + self.absent
        return (self.present + self.late * Fraction(self.late_percent) / 100) / counted if counted else None


def find_warning(absences: int, limit: int | None) -> str | None:
    """near is one absence before the limit, at is the last one that is allowed."""
    if limit is None or absences == 0:
        return None
    if absences > limit:
        return "over"
    return {limit: "at", limit - 1: "near"}.get(absences)
