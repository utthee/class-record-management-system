"""The name of the app is only in app.json. Everything else uses it, and the README says the same."""
import re
from pathlib import Path

from src.utils.app_name import APP

PROJECT = Path(__file__).parent.parent
README = (PROJECT / "README.md").read_text(encoding="utf-8")
SOURCES = [path for folder in ("src",) for path in (PROJECT / folder).rglob("*") if path.suffix in (".py", ".js", ".jsx", ".html", ".css") and not {"node_modules", "dist"} & set(path.parts)]


def test_the_names():
    assert APP == {"name": "Talaan", "full_name": "Talaan for MSU-IIT", "tagline": "Class records for MSU-IIT teachers", "note": "A student project for MSU-IIT teachers."}


def test_the_readme_says_the_same():
    lines = README.splitlines()
    assert lines[0] == f"# {APP['full_name']}"
    assert APP["tagline"] in "\n".join(lines[:4]) and f"<sub>{APP['note']}</sub>" in lines[:10]


def test_the_name_is_nowhere_else_in_the_code():
    assert len(SOURCES) > 100
    for path in SOURCES:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"talaan|class record system", text, re.IGNORECASE), path


def test_the_status_words_are_nowhere_else_in_the_code():
    for path in SOURCES:
        assert not re.search(r"[\"'`>](Passed|Passing|Failing|Incomplete)\b", path.read_text(encoding="utf-8")), path
