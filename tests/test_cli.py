import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from agent_handoff_kit.cli import main


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return str(p)

    def test_scan_exit_codes(self):
        dirty = self.write("a.md", "- mail: a@example.com\n")
        clean = self.write("b.md", "- note: hello\n")
        self.assertEqual(run(["scan", dirty])[0], 1)
        self.assertEqual(run(["scan", clean])[0], 0)

    def test_redact_to_file(self):
        src = self.write("a.md", "- mail: a@example.com\n")
        dst = str(self.dir / "out.md")
        code, _, _ = run(["redact", src, "-o", dst])
        self.assertEqual(code, 0)
        self.assertNotIn("a@example.com", Path(dst).read_text())

    def test_diff_and_convert(self):
        a = self.write("a.md", "- lang: python\n")
        b = self.write("b.md", "- lang: rust\n")
        self.assertEqual(run(["diff", a, b])[0], 1)
        code, out, _ = run(["convert", a, "--to", "json"])
        self.assertEqual(code, 0)
        self.assertIn('"lang": "python"', out)


if __name__ == "__main__":
    unittest.main()
