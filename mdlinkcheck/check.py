"""Resolve the targets parse.py found and report the ones that point at nothing."""

import os
import re
from urllib.parse import unquote

from . import parse, slugs

SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", "__pycache__", ".venv", "venv", ".tox"}
_SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*:")


def _external(target):
    return target.startswith("//") or bool(_SCHEME.match(target))


def iter_markdown(root, excludes=()):
    skip = set(SKIP_DIRS) | set(excludes or ())
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in skip)
        for name in sorted(filenames):
            if name.lower().endswith(".md"):
                yield os.path.join(dirpath, name)


def _names(parent):
    try:
        return os.listdir(parent)
    except OSError:
        return []


def _ci_match(parent, name):
    """The entry in parent that equals name ignoring case, or None."""
    low = name.lower()
    for entry in _names(parent):
        if entry.lower() == low:
            return entry
    return None


def _dir_index(path):
    """README.md or index.md inside a directory, if either is there."""
    names = _names(path)
    lowered = {n.lower(): n for n in names}
    for want in ("readme.md", "index.md"):
        if want in lowered:
            full = os.path.join(path, lowered[want])
            if os.path.isfile(full):
                return full
    return None


def _anchors_for(path, cache=None):
    key = os.path.normcase(os.path.abspath(path))
    if cache is not None and key in cache:
        return cache[key]
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            got = {a.lower() for a in slugs.slugs(fh.read())}
    except OSError:
        got = set()
    if cache is not None:
        cache[key] = got
    return got


def check_target(md_path, target, root, cache=None):
    """Return None when the target is fine, else {reason, detail}.

    reason is "missing", "case" or "anchor".  "case" means the file exists
    with a different letter case: fine on Windows and macOS, a 404 on a
    case-sensitive host.
    """
    if not target or _external(target):
        return None
    path_part, _, frag = target.partition("#")
    path_part = path_part.strip()
    if not path_part and not frag:
        return None

    target_file = md_path
    if path_part:
        rel = unquote(path_part).replace("/", os.sep)
        if path_part.startswith("/"):
            base = root
            rel = rel.lstrip(os.sep)
        else:
            base = os.path.dirname(md_path)
        candidate = os.path.normpath(os.path.join(base, rel))
        parent = os.path.dirname(candidate) or "."
        name = os.path.basename(candidate)

        if name in _names(parent):
            if os.path.isdir(candidate):
                target_file = _dir_index(candidate)
                if target_file is None:
                    return {"reason": "missing",
                            "detail": "the directory has no README.md or index.md"}
            else:
                target_file = candidate
        else:
            other = _ci_match(parent, name)
            if other is not None:
                return {"reason": "case", "detail": other}
            return {"reason": "missing", "detail": ""}

    if frag and target_file and target_file.lower().endswith(".md"):
        want = unquote(frag).lower()
        if want not in _anchors_for(target_file, cache):
            return {"reason": "anchor", "detail": "#" + unquote(frag)}
    return None


def check_tree(root, excludes=(), images=True):
    """Walk root and return (files, links, problems)."""
    files = 0
    links = 0
    problems = []
    cache = {}
    for md in iter_markdown(root, excludes):
        files += 1
        with open(md, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for link in parse.iter_links(text):
            if not images and link["kind"] == "image":
                continue
            links += 1
            bad = check_target(md, link["target"], root, cache)
            if bad:
                problems.append({
                    "file": os.path.relpath(md, root).replace(os.sep, "/"),
                    "line": link["line"],
                    "kind": link["kind"],
                    "target": link["target"],
                    "reason": bad["reason"],
                    "detail": bad.get("detail", ""),
                })
    return files, links, problems
