"""
The logo of the school. It is a file in the project folder that is not in Git, and SHOW_SCHOOL_LOGO in .env turns it on.
Everything asks find_logo first and works the same without it, so a missing or broken file is never a problem.
The picture itself is never changed.
"""
import base64
import logging
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

import config

logger = logging.getLogger(__name__)

LOGO_FILE = Path(__file__).parent.parent.parent / "msu-iit-logo.png"
ALT_TEXT = "Seal of MSU-IIT"
SIGNATURE = b"\x89PNG\r\n\x1a\n"
LARGEST = 2_000_000  # bytes. It goes into every email and Excel file
EMAIL_HEIGHT = 32  # pixels
CONTENT_ID = "school-logo"
EMAIL_PLACE = "<!--school-logo-->"  # where gradeEmail.js leaves room for it


@dataclass(frozen=True)
class Logo:
    content: bytes
    width: int
    height: int
    version: str  # changes with the file, so browsers never show an old one


def find_logo() -> Logo | None:
    """None if it is turned off, missing, or not a PNG picture."""
    if not config.SHOW_SCHOOL_LOGO:
        return None
    try:
        content = LOGO_FILE.read_bytes()
    except OSError:
        logger.warning("SHOW_SCHOOL_LOGO is on, but there is no %s.", LOGO_FILE.name)
        return None
    if len(content) > LARGEST or not content.startswith(SIGNATURE) or len(content) < 33 or not content.rstrip(b"\0").endswith(b"IEND\xaeB`\x82"):
        logger.warning("%s is not a PNG picture, or it is too large.", LOGO_FILE.name)
        return None
    width, height = struct.unpack(">II", content[16:24])
    if not width or not height:
        return None
    return Logo(content, width, height, f"{zlib.crc32(content):08x}")


def with_print_size(logo: Logo, inches: float) -> bytes:
    """The same picture, with a note that it is this high on paper. The header of an Excel page has no other way."""
    per_meter = round(logo.height / inches / 0.0254)
    body = b"pHYs" + struct.pack(">IIB", per_meter, per_meter, 1)
    note = struct.pack(">I", 9) + body + struct.pack(">I", zlib.crc32(body))
    parts, at = [SIGNATURE], len(SIGNATURE)
    while at < len(logo.content):
        length = struct.unpack(">I", logo.content[at:at + 4])[0] + 12
        kind = logo.content[at + 4:at + 8]
        if kind != b"pHYs":
            parts.append(logo.content[at:at + length])
        if kind == b"IHDR":
            parts.append(note)
        at += length
    return b"".join(parts)


def add_to_email(html: str, logo: Logo | None) -> tuple[str, list[dict]]:
    """The email with the logo in its place, and the file that has to go with it. Email apps block other pictures."""
    if logo is None or EMAIL_PLACE not in html:
        return html.replace(EMAIL_PLACE, ""), []
    width = round(EMAIL_HEIGHT * logo.width / logo.height)
    image = f'<td class="logo" style="padding:0;"><img src="cid:{CONTENT_ID}" width="{width}" height="{EMAIL_HEIGHT}" alt="{ALT_TEXT}" style="display:block;border:0;font-size:9px;line-height:10px;"></td>'
    attachment = {"filename": LOGO_FILE.name, "content": base64.b64encode(logo.content).decode(), "content_type": "image/png", "content_id": CONTENT_ID}
    return html.replace(EMAIL_PLACE, image, 1).replace(EMAIL_PLACE, ""), [attachment]
