"""What the status of a student is called. The words are only in statusWords.json, which the screens use too."""
import json
from pathlib import Path

from .grade_rules import FAILING_GRADE

STATUS = json.loads((Path(__file__).parent.parent / "client/src/lib/statusWords.json").read_text(encoding="utf-8"))


def status_of(grade) -> str:
    """The same as statusOf in labels.js."""
    if grade.is_incomplete or grade.final_grade is None:
        return STATUS["incomplete"]
    return STATUS["failed"] if grade.final_grade == FAILING_GRADE else STATUS["passed"]
