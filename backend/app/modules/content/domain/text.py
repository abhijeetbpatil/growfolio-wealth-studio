"""Pure text helpers for blog posts."""

import math
import re
import unicodedata

SLUG_MAX = 120
WORDS_PER_MINUTE = 200


def slugify(text: str) -> str:
    """A web-safe address from a title: lowercase ASCII words joined by hyphens."""
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug[:SLUG_MAX].rstrip("-")


def reading_minutes(body: str) -> int:
    """Whole minutes to read, never less than one."""
    return max(1, math.ceil(len(body.split()) / WORDS_PER_MINUTE))
