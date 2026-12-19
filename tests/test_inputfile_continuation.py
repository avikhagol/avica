"""A trailing backslash continues an input-file value onto the next line.

rPICARD's ``proper_line`` joins such lines; avica must read them the same way
and must never write a value that ends in a backslash, or rPICARD swallows the
following key into it (``flagfile_extensions = ...;\\`` + ``antab_name = None``).
"""

from pathlib import Path
import tempfile
import unittest

import avica
from avica.util import create_config, logical_lines, read_inputfile, update_config


TEMPLATE_DIR = Path(avica.__file__).parent / "pipe" / "input_template"

CONTINUED = (
    "#Possible extensions of flag files.\n"
    "flagfile_extensions = .fg;.FG;.flg;.FLG;\\\n"
    "                      .uvflags;.uvflgs;.flags\n"
    "\n"
    "antab_name = None\n"
)


class LogicalLinesTests(unittest.TestCase):
    def test_joins_and_strips_continuation_indent(self):
        groups = list(logical_lines(CONTINUED.splitlines()))
        texts = [text for _, text in groups]
        self.assertIn("flagfile_extensions = .fg;.FG;.flg;.FLG;.uvflags;.uvflgs;.flags", texts)
        self.assertIn("antab_name = None", texts)
        joined = next(g for g, t in groups if t.startswith("flagfile"))
        self.assertEqual(len(joined), 2)

    def test_multiple_continuations(self):
        lines = ["a = 1;\\", "  2;\\", "  3", "b = 4"]
        self.assertEqual([t for _, t in logical_lines(lines)], ["a = 1;2;3", "b = 4"])

    def test_backslash_on_last_line_is_dropped(self):
        self.assertEqual([t for _, t in logical_lines(["a = x;\\"])], ["a = x;"])

    def test_comment_lines_are_not_continued(self):
        lines = ["# note \\", "a = 1"]
        self.assertEqual([t for _, t in logical_lines(lines)], ["# note \\", "a = 1"])

    def test_space_before_backslash_is_kept(self):
        self.assertEqual([t for _, t in logical_lines(["a = x y \\", "   z"])], ["a = x y z"])


class ReadInputfileTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="avica-continuation-test-")
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name)

    def test_continued_value_and_next_key(self):
        (self.dir / "constants.inp").write_text(CONTINUED)
        p, _, _ = read_inputfile(self.dir, "constants.inp")
        self.assertEqual(p["flagfile_extensions"], ".fg;.FG;.flg;.FLG;.uvflags;.uvflgs;.flags")
        self.assertEqual(p["antab_name"], "None")

    def test_type_suffix_on_continued_line(self):
        (self.dir / "x.inp").write_text("name = a;\\\n   b # str\nn = 3\n")
        p, _, _ = read_inputfile(self.dir, "x.inp")
        self.assertEqual(p["name"], "a;b")
        self.assertEqual(p["n"], 3)

    def test_template_constants(self):
        p, _, _ = read_inputfile(TEMPLATE_DIR, "constants.inp")
        flags = p["flagfile_extensions"].split(";")
        self.assertIn(".uvflags", flags)
        self.assertIn(".flgs", flags)
        self.assertNotIn("antab_name", p["flagfile_extensions"])
        fitsidi = p["fitsidi_extensions"].split(";")
        self.assertIn(".IDI7", fitsidi)
        self.assertIn(".IDI90", fitsidi)
        self.assertFalse(any("\\" in str(v) for v in p.values()))
        self.assertIn("antab_name", p)

    def test_create_config_round_trip(self):
        p, _, _ = read_inputfile(TEMPLATE_DIR, "constants.inp")
        out = self.dir / "constants.inp"
        create_config(p, out, verbose=False, backup=False)
        text = out.read_text()
        self.assertFalse(any(l.rstrip().endswith("\\") for l in text.splitlines()))
        again, _, _ = read_inputfile(self.dir, "constants.inp")
        self.assertEqual(again["flagfile_extensions"], p["flagfile_extensions"])
        self.assertEqual(again["fitsidi_extensions"], p["fitsidi_extensions"])
        self.assertEqual(again["antab_name"], p["antab_name"])


class UpdateConfigTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="avica-continuation-test-")
        self.addCleanup(temporary.cleanup)
        self.out = Path(temporary.name) / "constants.inp"
        self.out.write_text(CONTINUED)

    def test_untouched_continuation_is_kept_verbatim(self):
        update_config({"antab_name": "x.antab"}, self.out, verbose=False, backup=False)
        text = self.out.read_text()
        self.assertIn("flagfile_extensions = .fg;.FG;.flg;.FLG;\\\n"
                      "                      .uvflags;.uvflgs;.flags\n", text)
        self.assertIn("antab_name = x.antab", text)

    def test_rewritten_key_drops_its_continuation_lines(self):
        update_config({"flagfile_extensions": ".fg;.FG"}, self.out, verbose=False, backup=False)
        lines = self.out.read_text().splitlines()
        self.assertIn("flagfile_extensions = .fg;.FG", lines)
        self.assertFalse(any(".uvflags" in l for l in lines))
        self.assertIn("antab_name = None", lines)

    def test_value_with_trailing_backslash_is_not_written(self):
        update_config({"flagfile_extensions": ".fg;.FG;\\"}, self.out, verbose=False, backup=False)
        lines = self.out.read_text().splitlines()
        self.assertIn("flagfile_extensions = .fg;.FG;", lines)
        self.assertFalse(any(l.rstrip().endswith("\\") for l in lines))


if __name__ == "__main__":
    unittest.main()


def test_all_key_continuation_regressions():
    """Exercise the all-key syntax and preserve the following assignment."""
    expected = ".fg;.FG;.uvflag;.UVFLAG;.uvflg;.UVFLG;.uvfg;.UVFG;.flag;.FLAG;.flg;.FLG;.uvflags;.uvflgs;.uvfgs;.flags;.flgs"
    exact = "flagfile_extensions =\n.fg;.FG;.uvflag;.UVFLAG;.uvflg;.UVFLG;.uvfg;.UVFG;.flag;.FLAG;.flg;.FLG;\\\n                      .uvflags;.uvflgs;.uvfgs;.flags;.flgs\n"
    cases = [
        (exact, "flagfile_extensions", expected),
        ("other = a;\\\n b;\\\n c\n", "other", "a;b;c"),
        ("other =\\\n value\n", "other", "value"),
        ("other = a;\\  \n b\n", "other", "a;b"),
        ("other = a;\\\r\n b\r\n", "other", "a;b"),
    ]
    for contents, key, value in cases:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "case.inp"
            path.write_bytes((contents + "next = kept\n").encode())
            params, _, _ = read_inputfile(directory, "case.inp")
            assert params[key] == value, contents
            assert params["next"] == "kept", contents


def test_empty_assignment_regressions():
    cases = [
        ("", ""), ("\n", ""), ("# comment\n", ""),
        ("next = kept\n", ""), ("value\n", "value"),
        ("\\\nvalue\n", "value"),
    ]
    for following, expected in cases:
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "case.inp").write_text("key =\n" + following)
            params, _, _ = read_inputfile(directory, "case.inp")
            assert params["key"] == expected, following
            if following.startswith("next"):
                assert params["next"] == "kept"


def test_orphan_lines_regression():
    with tempfile.TemporaryDirectory() as directory:
        (Path(directory) / "case.inp").write_text("orphan\nkey = kept\nstray\n")
        params, _, _ = read_inputfile(directory, "case.inp")
        assert dict(params) == {"key": "kept"}
