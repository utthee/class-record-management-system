"""
The rules for program outcomes (POs). They are all here, so they are easy to change.

1. Which POs count for a student?
   The ones of the student's own program. A class with students from two programs has
   results for both, and each student only counts for one of them.

2. How is a PO result of a student calculated?
   It is the average of the student's results for the linked learning outcomes (LOs).
   Every linked LO counts the same. An LO without a scored assessment is left out, just
   like a missing score in a grade. The LO results come from grades.py.

3. Do links have a level, such as Introduced or Demonstrated?
   No. An LO is linked to a PO or it is not.

4. Who owns the LOs?
   Each class has its own, as before.

A summary only counts students who have a result. Without any, there is not enough data.
"""
from decimal import Decimal
from fractions import Fraction
from typing import Iterable, Mapping, NamedTuple

from .grades import round_half_up

# A student reaches a PO with this result. It is the same everywhere, so classes can be compared.
TARGET = Decimal(60)

# Admins only see totals. With fewer students than this, a total could show the result of
# one person, so it is hidden.
SMALLEST_GROUP = 5


class Summary(NamedTuple):
    students: int  # how many have a result
    reached: int
    average: Decimal


def clean_program(code) -> str | None:
    """Students and programs are matched by code, without looking at capitals or spaces."""
    return (code or "").strip().upper() or None


def student_result(lo_results: Mapping[int, Decimal | None], linked_los: Iterable[int]) -> Decimal | None:
    """The PO result of one student, or None if nothing is linked or scored."""
    results = [lo_results[code] for code in linked_los if lo_results.get(code) is not None]
    return round_half_up(Fraction(sum(results)) / len(results)) if results else None


def summarize(results: Iterable[Decimal | None]) -> Summary | None:
    """Sum up a group of students, or None if there is not enough data."""
    known = [result for result in results if result is not None]
    if not known:
        return None
    return Summary(
        students=len(known),
        reached=sum(result >= TARGET for result in known),
        average=round_half_up(Fraction(sum(known)) / len(known)),
    )


class ClassResults(NamedTuple):
    term: tuple
    results: list[Decimal]


def summarize_for_admins(classes: list[ClassResults]) -> tuple[list[Summary | str | None], Summary | None, bool]:
    """
    Sum up one PO over many classes. Returns a summary per class, one for all of them, and
    whether some students were left out of it.

    A class with too few students shows "hidden". Leaving it out of the row but not of the
    total would still reveal it, because the rest could be subtracted. So the small classes of
    a term only count in the total when they have enough students together. This is decided
    per term, so the total of all terms can't be compared with the total of one of them.
    """
    counted, small = [], {}
    for term, results in classes:
        if len(results) >= SMALLEST_GROUP:
            counted += results
        else:
            small.setdefault(term, []).extend(results)
    is_partial = False
    for results in small.values():
        if len(results) >= SMALLEST_GROUP:
            counted += results
        elif results:
            is_partial = True
    rows = [
        summarize(results) if len(results) >= SMALLEST_GROUP else "hidden" if results else None
        for _, results in classes
    ]
    return rows, summarize(counted), is_partial


def describe(summary: Summary | None) -> dict | None:
    """A summary as it is sent to the browser. None is shown as "Not enough data"."""
    if summary is None:
        return None
    return {
        "students": summary.students,
        "reached": summary.reached,
        "attainment": str(round_half_up(Fraction(summary.reached * 100, summary.students))),
        "average": str(summary.average),
    }
