import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from mdlinkcheck import check as checkmod
from mdlinkcheck import parse as parsemod
from mdlinkcheck.slugs import slugify, slugs


class ParseTests(unittest.TestCase):
    def targets(self, text):
        return [(l["kind"], l["target"]) for l in parsemod.iter_links(text)]

    def test_inline_link(self):
        self.assertEqual(self.targets("see [the guide](guide.md)\n"), [("link", "guide.md")])

    def test_image_is_marked(self):
        self.assertEqual(self.targets("![shot](img/a.png)\n"), [("image", "img/a.png")])

    def test_title_is_dropped(self):
        self.assertEqual(self.targets('[a](guide.md "Guide")\n'), [("link", "guide.md")])

    def test_angle_destination_keeps_spaces(self):
        self.assertEqual(self.targets("[a](<my notes.md>)\n"), [("link", "my notes.md")])

    def test_destination_with_parentheses(self):
        self.assertEqual(self.targets("[a](b(c).md)\n"), [("link", "b(c).md")])

    def test_image_inside_a_link(self):
        self.assertEqual(self.targets("[![alt](shot.png)](guide.md)\n"),
                         [("image", "shot.png"), ("link", "guide.md")])

    def test_two_links_on_one_line(self):
        self.assertEqual(self.targets("[a](a.md) and [b](b.md)\n"),
                         [("link", "a.md"), ("link", "b.md")])

    def test_link_in_fenced_block_is_ignored(self):
        text = "```\n[x](missing.md)\n```\n[y](real.md)\n"
        self.assertEqual(self.targets(text), [("link", "real.md")])

    def test_link_in_tilde_fence_is_ignored(self):
        self.assertEqual(self.targets("~~~\n[x](missing.md)\n~~~\n"), [])

    def test_link_in_inline_code_is_ignored(self):
        self.assertEqual(self.targets("use `[x](missing.md)` or [y](real.md)\n"),
                         [("link", "real.md")])

    def test_double_backtick_span(self):
        text = "``a ` [x](missing.md) b`` [y](real.md)\n"
        self.assertEqual(self.targets(text), [("link", "real.md")])

    def test_reference_definition(self):
        text = "[id]: guide.md\n[id2]: <my notes.md> \"title\"\n"
        self.assertEqual(self.targets(text), [("ref", "guide.md"), ("ref", "my notes.md")])

    def test_line_numbers(self):
        text = "line one\n\n[x](a.md)\n"
        self.assertEqual(parsemod.iter_links(text)[0]["line"], 3)

    def test_link_inside_comment_is_ignored(self):
        self.assertEqual(self.targets("text <!-- [x](missing.md) --> [y](real.md)\n"),
                         [("link", "real.md")])

    def test_comment_over_several_lines(self):
        text = "<!--\n[x](missing.md)\n-->\n[y](real.md)\n"
        self.assertEqual(self.targets(text), [("link", "real.md")])
        self.assertEqual(parsemod.iter_links(text)[0]["line"], 4)

    def test_comment_can_start_and_end_mid_line(self):
        text = "[y](real.md) <!--\n[x](missing.md)\n--> [z](also.md)\n"
        self.assertEqual(self.targets(text), [("link", "real.md"), ("link", "also.md")])

    def test_comment_marker_in_code_span_does_not_open_a_comment(self):
        self.assertEqual(self.targets("`<!--` opens one, see [y](real.md)\n"),
                         [("link", "real.md")])

    def test_comment_inside_fence_does_not_hide_what_follows(self):
        self.assertEqual(self.targets("```\n<!--\n```\n[y](real.md)\n"), [("link", "real.md")])

    def test_fence_inside_comment_does_not_open_a_fence(self):
        self.assertEqual(self.targets("<!--\n```\n-->\n[y](real.md)\n"), [("link", "real.md")])

    def test_unclosed_comment_hides_the_rest(self):
        self.assertEqual(self.targets("a\n<!--\n[x](missing.md)\n"), [])

    def test_reference_definition_inside_comment_is_ignored(self):
        text = "<!--\n[id]: missing.md\n-->\n[id]: real.md\n"
        self.assertEqual(self.targets(text), [("ref", "real.md")])


class SlugTests(unittest.TestCase):
    def test_basic_slug(self):
        self.assertEqual(slugify("Install guide"), "install-guide")

    def test_punctuation_is_dropped(self):
        self.assertEqual(slugify("Install & Run (v2)"), "install--run-v2")

    def test_underscore_and_hyphen_are_kept(self):
        self.assertEqual(slugify("snake_case and kebab-case"), "snake_case-and-kebab-case")

    def test_inline_code_inside_heading(self):
        self.assertEqual(slugify("The `--json` flag"), "the---json-flag")

    def test_duplicates_get_numbered(self):
        text = "# Notes\n## Setup\n## Setup\n## Setup\n"
        self.assertEqual(slugs(text), ["notes", "setup", "setup-1", "setup-2"])

    def test_heading_inside_fence_is_ignored(self):
        self.assertEqual(slugs("```\n# not a heading\n```\n# real\n"), ["real"])

    def test_closing_hashes_are_stripped(self):
        self.assertEqual(slugs("## Setup ##\n"), ["setup"])

    def test_html_anchor_counts(self):
        self.assertEqual(slugs('text\n<a id="custom-anchor"></a>\n'), ["custom-anchor"])

    def test_heading_inside_comment_is_not_an_anchor(self):
        self.assertEqual(slugs("<!--\n# Hidden\n-->\n# Real\n"), ["real"])

    def test_html_anchor_inside_comment_is_not_an_anchor(self):
        self.assertEqual(slugs('<!-- <a id="x"></a> -->\n<a id="y"></a>\n'), ["y"])


class TreeCase(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="mdlinkcheck-test-")
        self.addCleanup(shutil.rmtree, self.root, True)

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        parent = os.path.dirname(path)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        return path

    def run_check(self, **kw):
        return checkmod.check_tree(self.root, **kw)


class CheckTests(TreeCase):
    def test_relative_link_resolves(self):
        self.write("docs/index.md", "see [guide](guide.md)\n")
        self.write("docs/guide.md", "# Guide\n")
        files, links, problems = self.run_check()
        self.assertEqual((files, links, problems), (2, 1, []))

    def test_missing_file(self):
        self.write("index.md", "line one\n[gone](nope.md)\n")
        _, _, problems = self.run_check()
        self.assertEqual(len(problems), 1)
        self.assertEqual(problems[0]["reason"], "missing")
        self.assertEqual(problems[0]["line"], 2)
        self.assertEqual(problems[0]["file"], "index.md")

    def test_anchor_found(self):
        self.write("a.md", "[x](b.md#install-guide)\n")
        self.write("b.md", "# Install guide\n")
        self.assertEqual(self.run_check()[2], [])

    def test_anchor_missing(self):
        self.write("a.md", "[x](b.md#nope)\n")
        self.write("b.md", "# Install guide\n")
        self.assertEqual(self.run_check()[2][0]["reason"], "anchor")

    def test_same_file_anchor(self):
        self.write("a.md", "[up](#bottom)\n\ntext\n\n## Bottom\n")
        self.assertEqual(self.run_check()[2], [])

    def test_anchor_after_duplicate_heading(self):
        self.write("a.md", "[x](b.md#setup-2)\n")
        self.write("b.md", "## Setup\n\n## Setup\n\n## Setup\n")
        self.assertEqual(self.run_check()[2], [])

    def test_directory_link_uses_readme(self):
        self.write("index.md", "[docs](docs/)\n")
        self.write("docs/README.md", "# Docs\n")
        self.assertEqual(self.run_check()[2], [])

    def test_directory_without_index(self):
        self.write("index.md", "[docs](docs/)\n")
        self.write("docs/page.md", "# Page\n")
        self.assertEqual(self.run_check()[2][0]["reason"], "missing")

    def test_case_mismatch(self):
        self.write("a.md", "[x](Guide.md)\n")
        self.write("guide.md", "# Guide\n")
        problems = self.run_check()[2]
        self.assertEqual(problems[0]["reason"], "case")
        self.assertEqual(problems[0]["detail"], "guide.md")

    def test_url_encoded_path(self):
        self.write("a.md", "[x](my%20notes.md)\n")
        self.write("my notes.md", "# Notes\n")
        self.assertEqual(self.run_check()[2], [])

    def test_external_links_are_ignored(self):
        self.write("a.md", "[a](https://example.com) [b](mailto:x@y.z) [c](//cdn.example.com/x) [d](ftp://h/f)\n")
        files, links, problems = self.run_check()
        self.assertEqual((files, links), (1, 4))
        self.assertEqual(problems, [])

    def test_images_can_be_skipped(self):
        self.write("a.md", "![x](missing.png)\n")
        self.assertEqual(len(self.run_check()[2]), 1)
        self.assertEqual(self.run_check(images=False)[1:], (0, []))

    def test_reference_definition_is_checked(self):
        self.write("a.md", "text [x][id]\n\n[id]: missing.md\n")
        problems = self.run_check()[2]
        self.assertEqual(problems[0]["target"], "missing.md")
        self.assertEqual(problems[0]["kind"], "ref")

    def test_leading_slash_resolves_against_root(self):
        self.write("docs/a.md", "[x](/shared/notes.md)\n")
        self.write("shared/notes.md", "# Notes\n")
        self.assertEqual(self.run_check()[2], [])

    def test_link_inside_code_is_not_counted(self):
        self.write("a.md", "```\n[x](missing.md)\n```\n")
        self.assertEqual(self.run_check()[1], 0)

    def test_excluded_directory_is_skipped(self):
        self.write("a.md", "[x](skipped/b.md)\n")
        self.write("skipped/b.md", "# B\n")
        self.write("skipped/c.md", "[x](missing.md)\n")
        self.assertEqual(self.run_check(excludes=["skipped"])[2], [])

    def test_commented_out_link_is_not_reported(self):
        self.write("a.md", "<!-- [x](nope.md) -->\n[y](b.md)\n")
        self.write("b.md", "# B\n")
        files, links, problems = self.run_check()
        self.assertEqual((links, problems), (1, []))

    def test_anchor_only_inside_a_comment_does_not_resolve(self):
        self.write("a.md", "[x](b.md#hidden)\n")
        self.write("b.md", "<!--\n# Hidden\n-->\n# Real\n")
        self.assertEqual(self.run_check()[2][0]["reason"], "anchor")


class CliTests(TreeCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "mdlinkcheck"] + list(args),
                              cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

    def test_clean_exit_zero(self):
        self.write("a.md", "[x](b.md)\n")
        self.write("b.md", "# B\n")
        p = self.cli(self.root)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn(b"2 files, 1 link, 0 broken", p.stdout)

    def test_broken_exit_one(self):
        self.write("a.md", "[x](nope.md)\n")
        p = self.cli(self.root)
        self.assertEqual(p.returncode, 1)
        self.assertIn(b"missing", p.stdout)

    def test_json_output(self):
        self.write("a.md", "[x](nope.md)\n")
        p = self.cli("--json", self.root)
        data = json.loads(p.stdout.decode("utf-8"))
        self.assertEqual(data["broken"], 1)
        self.assertEqual(data["problems"][0]["reason"], "missing")
        self.assertEqual(p.returncode, 1)

    def test_not_a_directory_exit_two(self):
        p = self.cli(os.path.join(self.root, "nope"))
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
