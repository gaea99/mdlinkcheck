# mdlinkcheck

Find relative links in a Markdown tree that point at nothing.

```bash
python -m mdlinkcheck docs/
```

```
docs/index.md
  6    missing  ../legacy.md
  7    case     Setup.md (actual: setup.md)

4 files, 7 links, 2 broken
```

Exit code is 0 when everything resolves, 1 when something does not, 2 when a
path given is not a directory. `--json` prints the same result for a script.

## Why this exists

I keep a folder of notes that a small static site renders from. Rename a file
or move it one directory down and a handful of links quietly stop working: the
editor only checks a link while I am typing it, and the site generator only
looks at the pages it happens to visit.

So this is the thing I can run over the raw files before pushing, with no
config, no network, and no interest in which generator is reading them.

## What it checks

- inline links `[text](target)` and images `![alt](target)`
- reference definitions `[id]: target` (the definition line is what gets reported)
- a link to a directory resolves when that directory has a `README.md` or an
  `index.md`
- `#fragment` is matched against the headings of the target file using the
  GitHub-slug rules: lowercase, punctuation dropped, spaces to hyphens, and a
  repeated heading gets `-1`, `-2`, ... (`<a id="...">` counts too)
- `%20` and friends are decoded before looking at the filesystem
- a leading `/` is resolved against the directory being checked
- a path that exists only under a different letter case is reported as `case`.
  That is the one that keeps biting: Windows and macOS say fine, the server 404s.

Ignored on purpose: anything with a scheme (`http:`, `https:`, `mailto:`, ...),
protocol-relative links (`//host/...`), everything inside a fenced code block or
an inline code span, and everything inside an HTML comment (`<!-- ... -->`, on
one line or across several). A heading inside a comment does not make an
anchor either. `--no-images` skips `![](...)` targets.

## Options

| flag | meaning |
|---|---|
| `-x NAME`, `--exclude NAME` | skip a directory by name, may be given more than once; `.git`, `node_modules`, `__pycache__`, `.venv` and a few others are always skipped |
| `--no-images` | do not check `![](...)` targets |
| `--json` | `{files, links, broken, problems[]}` instead of the text report |
| `--version` | print the version |

## What it does not do

- No check of external URLs. A typo in an `https://` link is not found.
- Only ATX headings (`# Heading`) make anchors. Setext headings (a line
  underlined with `===`) are not recognised.
- A link to a non-Markdown file is checked for existence only; `#...` on it is
  ignored (`foo.py#L10` is fine).
- Links that wrap over more than one line are not found.
- Indented code blocks (four spaces) are not handled; only fenced ones are.
- Inline code spans are read one line at a time, so a code span that wraps
  onto the next line does not protect a `<!--` in between.
- It never rewrites anything. It only prints.

## Tests

```bash
python -m unittest discover -s tests -v
```

## License

MIT
