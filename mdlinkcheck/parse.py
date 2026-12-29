"""Pull link targets out of markdown text.

This is not a markdown parser. It reads just enough to answer one question:
where does each link point. Two things it has to get right, because the quick
regexes I tried first got both wrong:

  - anything inside a fenced code block or an inline code span is not a link
  - a label can contain brackets, so the first "](" on a line is not always
    the real one ("[![shot](a.png)](b.md)" has two)
"""

import re

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
_REFDEF = re.compile(
    r"^ {0,3}\[([^\]]+)\]:[ \t]*(<[^>]*>|\S+)"
    r"(?:[ \t]+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?[ \t]*$"
)


def _cut_comments(line):
    """Blank out HTML comments on one line.

    Returns (line, opened): opened is True when a comment starts here and does
    not end on the same line.  Comment text becomes spaces so the rest of the
    line keeps its offsets, and a "<!--" inside an inline code span does not
    open anything.
    """
    probe = _blank_inline_code(line)
    while True:
        start = probe.find("<!--")
        if start < 0:
            return line, False
        end = probe.find("-->", start + 4)
        if end < 0:
            return line[:start], True
        stop = end + 3
        line = line[:start] + " " * (stop - start) + line[stop:]
        probe = probe[:start] + " " * (stop - start) + probe[stop:]


def text_lines(text):
    """Yield (line number, line) for the lines outside fences and comments."""
    fence = None
    comment = False
    for lineno, raw in enumerate(text.splitlines(), 1):
        if comment:
            end = raw.find("-->")
            if end < 0:
                continue
            comment = False
            raw = " " * (end + 3) + raw[end + 3:]
        else:
            m = _FENCE.match(raw)
            if fence is not None:
                if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= fence[1] and not m.group(2).strip():
                    fence = None
                continue
            if m:
                fence = (m.group(1)[0], len(m.group(1)))
                continue
        line, comment = _cut_comments(raw)
        yield lineno, line


def _blank_inline_code(line):
    """Blank out `code` spans (same length) so their contents are ignored."""
    out = list(line)
    i, n = 0, len(line)
    while i < n:
        if line[i] != "`":
            i += 1
            continue
        j = i
        while j < n and line[j] == "`":
            j += 1
        ticks = j - i
        k = j
        close = -1
        while k < n:
            if line[k] == "`":
                m = k
                while m < n and line[m] == "`":
                    m += 1
                if m - k == ticks:
                    close = m
                    break
                k = m
            else:
                k += 1
        if close < 0:
            i = j
            continue
        for p in range(i, close):
            out[p] = " "
        i = close
    return "".join(out)


def _label_start(line, close_idx):
    """Index of the '[' that opens the label ending at line[close_idx] == ']'."""
    depth = 0
    j = close_idx
    while j >= 0:
        ch = line[j]
        if ch == "]":
            depth += 1
        elif ch == "[":
            depth -= 1
            if depth == 0:
                return j
        elif ch == ")":
            # skip back over a balanced (...) group: an image link can sit
            # inside the label and its brackets must not be counted
            k = j
            pd = 0
            while k >= 0:
                if line[k] == ")":
                    pd += 1
                elif line[k] == "(":
                    pd -= 1
                    if pd == 0:
                        break
                k -= 1
            if k >= 0:
                j = k
        j -= 1
    return -1


def _parse_dest(s, i):
    """Read a destination starting at s[i] (just after "](").

    Returns (destination, index after the closing paren) or None.
    """
    n = len(s)
    while i < n and s[i] in " \t":
        i += 1
    if i < n and s[i] == "<":
        j = s.find(">", i + 1)
        if j < 0:
            return None
        dest = s[i + 1:j]
        i = j + 1
    else:
        start = i
        depth = 0
        while i < n:
            ch = s[i]
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            elif ch in " \t":
                break
            i += 1
        dest = s[start:i]
    while i < n and s[i] in " \t":
        i += 1
    if i < n and s[i] in "\"'(":
        closer = ")" if s[i] == "(" else s[i]
        j = s.find(closer, i + 1)
        if j < 0:
            return None
        i = j + 1
        while i < n and s[i] in " \t":
            i += 1
    if i >= n or s[i] != ")":
        return None
    return dest, i + 1


def _scan_line(lineno, line):
    found = []
    pos = 0
    while True:
        idx = line.find("](", pos)
        if idx < 0:
            break
        start = _label_start(line, idx)
        parsed = _parse_dest(line, idx + 2) if start >= 0 else None
        if parsed is None:
            pos = idx + 2
            continue
        dest, after = parsed
        kind = "image" if start > 0 and line[start - 1] == "!" else "link"
        found.append({"line": lineno, "target": dest, "kind": kind})
        pos = after
    return found


def iter_links(text):
    """Return [{line, target, kind}] for every link target in text.

    kind is "link", "image" or "ref" (a reference definition). Lines are
    1-based.
    """
    found = []
    for lineno, raw in text_lines(text):
        line = _blank_inline_code(raw)
        m = _REFDEF.match(line)
        if m:
            dest = m.group(2)
            if dest.startswith("<") and dest.endswith(">"):
                dest = dest[1:-1]
            found.append({"line": lineno, "target": dest, "kind": "ref"})
            continue
        found.extend(_scan_line(lineno, line))
    return found
