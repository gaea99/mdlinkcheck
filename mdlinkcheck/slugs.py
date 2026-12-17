"""Heading anchors, built the way GitHub builds them.

Enough of the rules to resolve "#fragments": lowercase, punctuation dropped,
spaces turned into hyphens, and a numeric suffix when a heading repeats.
"""

import re

from .parse import text_lines

_ATX = re.compile(r"^ {0,3}#{1,6}[ \t]+(.*?)[ \t]*$")
_CLOSING_HASHES = re.compile(r"[ \t]+#+[ \t]*$")
_HTML_ID = re.compile(r"""<a\b[^>]*\b(?:id|name)\s*=\s*["']([^"']+)["']""", re.I)
_CODE = re.compile(r"`+([^`]*)`+")
_TAG = re.compile(r"<[^>]+>")


def slugify(text):
    """The GitHub anchor for one heading line (without the leading #s)."""
    text = _CODE.sub(r"\1", text.strip())
    text = _TAG.sub("", text)
    kept = [ch for ch in text.lower() if ch.isalnum() or ch in " _-"]
    return "".join(kept).replace(" ", "-")


def slugs(text):
    """All anchor ids a markdown document exposes, in order."""
    seen = {}
    out = []
    for _lineno, raw in text_lines(text):
        m = _ATX.match(raw)
        if m:
            name = _CLOSING_HASHES.sub("", m.group(1)).strip()
            base = slugify(name)
            if not base:
                continue
            if base in seen:
                seen[base] += 1
                out.append("%s-%d" % (base, seen[base]))
            else:
                seen[base] = 0
                out.append(base)
        else:
            for name in _HTML_ID.findall(raw):
                out.append(name)
    return out
