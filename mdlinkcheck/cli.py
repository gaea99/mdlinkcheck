import argparse
import json
import os
import sys

from . import __version__
from .check import check_tree


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="mdlinkcheck",
        description="Report relative links in Markdown files that point at nothing.",
    )
    ap.add_argument("paths", nargs="*", metavar="PATH",
                    help="directory to walk (default: .)")
    ap.add_argument("-x", "--exclude", action="append", default=[], metavar="NAME",
                    help="directory name to skip")
    ap.add_argument("--no-images", action="store_true",
                    help="do not check ![](...) targets")
    ap.add_argument("--json", action="store_true",
                    help="print {files, links, broken, problems[]} as JSON")
    ap.add_argument("--version", action="version", version="mdlinkcheck " + __version__)
    args = ap.parse_args(argv)

    paths = args.paths or ["."]
    for p in paths:
        if not os.path.isdir(p):
            sys.stderr.write("mdlinkcheck: not a directory: %s\n" % p)
            return 2

    files = links = 0
    problems = []
    for path in paths:
        f, l, p = check_tree(path, excludes=args.exclude, images=not args.no_images)
        files += f
        links += l
        problems.extend(p)

    if args.json:
        json.dump({"version": __version__, "files": files, "links": links,
                   "broken": len(problems), "problems": problems},
                  sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
    else:
        current = None
        for prob in problems:
            if prob["file"] != current:
                current = prob["file"]
                print(current)
            note = ""
            if prob["reason"] == "anchor":
                note = "  " + prob["detail"]
            elif prob["reason"] == "case":
                note = " (actual: %s)" % prob["detail"]
            print("  %-4d %-8s %s%s" % (prob["line"], prob["reason"], prob["target"], note))
        if problems:
            print()
        print("%d file%s, %d link%s, %d broken" % (
            files, "" if files == 1 else "s",
            links, "" if links == 1 else "s",
            len(problems)))
    return 1 if problems else 0
