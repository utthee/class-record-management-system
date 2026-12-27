"""
The rules for program outcomes (POs) and outcomes of general education (GE). They are all here, so
they are easy to change.

1. Which POs count for a student?
   The ones of the student's own program. A class with students from two programs has
   results for both, and each student only counts for one of them.
   GE belongs to no program, so every student counts for the GE outcomes.

2. How is a PO result of a student calculated?
   It is the average of the student's results for the linked learning outcomes (LOs).
   Every linked LO counts the same. An LO without a scored assessment is left out, just
   like a missing score in a grade. The LO results come from grade_rules.py.

3. Do links have a level, such as Introduced or Demonstrated?
   No. An LO is linked to a PO or it is not.

4. Who owns the LOs?
   Each class has its own, as before.

5. Who chooses the codes of POs?
   The app: PO1, PO2 and so on. A saved code only changes when an admin edits it, and the
   code of a deleted PO is not used again in the same program.

A summary only counts students who have a result. Without any, there is not enough data.
"""
import re
from decimal import Decimal
from fractions import Fraction
from typing import Iterable, Mapping, NamedTuple

from ..grades.grade_rules import round_half_up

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


def visible_groups(sizes: Mapping[int | None, int]) -> set[int | None]:
    """
    Which programs of one GE class can be shown. All students together are shown too, so what is hidden
    could be found by subtracting the rest. So the hidden ones must also be a large enough group.
    """
    small = {program: size for program, size in sizes.items() if 0 < size < SMALLEST_GROUP}
    shown = sorted((program for program, size in sizes.items() if size >= SMALLEST_GROUP), key=lambda program: sizes[program])
    while 0 < sum(small.values()) < SMALLEST_GROUP and shown:
        smallest = shown.pop(0)
        small[smallest] = sizes[smallest]
    return set(shown)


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


CODE_LENGTH = 10
GE = {"code": "GE", "name": "General education"}  # shown like a program, but it is not one


def next_outcome_code(codes: list[str], deleted: Iterable[str], start: str = "PO") -> str:
    """
    The code for a new outcome. It continues the last one with a number, so SO-04 follows SO-03.
    codes are in the order of the program. deleted are codes that must not be used again.
    """
    numbered = [match.groups() for match in (re.fullmatch(r"(.*?)([0-9]+)", code) for code in codes) if match]
    prefix, digits = numbered[-1] if numbered else (start, "0")
    used = {code.upper() for code in (*codes, *deleted)}
    for prefix, digits in ((prefix, digits), (start, "0")):
        pattern = re.escape(prefix.upper()) + r"([0-9]+)"
        numbers = [int(match[1]) for match in (re.fullmatch(pattern, code) for code in used) if match]
        code = f"{prefix}{str(max(numbers, default=0) + 1).zfill(len(digits))}"
        if len(code) <= CODE_LENGTH:
            return code
    raise ValueError("There is no code left.")
