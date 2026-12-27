"""What the app is called. The words are only in app.json, which the screens use too."""
import json
from pathlib import Path

APP = json.loads((Path(__file__).parent.parent / "client/src/lib/app.json").read_text(encoding="utf-8"))
FULL_NAME = APP["full_name"]
