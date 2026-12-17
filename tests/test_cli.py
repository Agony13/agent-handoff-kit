import io
import json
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

    def test_scan_directory_and_multi_file_json(self):
        sub = self.dir / "notes"
        sub.mkdir()
        git_dir = self.dir / ".git"
        git_dir.mkdir()
        (git_dir / "MEMORY.md").write_text("- mail: ignored@example.com\n", encoding="utf-8")
        (sub / "MEMORY.md").write_text("- mail: sub@example.com\n", encoding="utf-8")
        clean = self.write("clean.md", "- ok: true\n")

        code, out, _ = run(["scan", str(self.dir), clean, "--json"])
        self.assertEqual(code, 1)
        data = json.loads(out)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["kind"], "email")
        self.assertIn("file", data[0])
        self.assertNotIn(".git", data[0]["file"])

    def test_merge_cli_clean_and_conflict(self):
        base = self.write("base.md", "- lang: python\n- host: a\n")
        a = self.write("a.md", "- lang: rust\n- host: a\n")
        b = self.write("b.md", "- lang: python\n- host: b\n")
        out_path = str(self.dir / "merged.md")
        code, _, _ = run(["merge", a, b, "--base", base, "-o", out_path])
        self.assertEqual(code, 0)
        merged_txt = Path(out_path).read_text(encoding="utf-8")
        self.assertIn("- lang: rust", merged_txt)
        self.assertIn("- host: b", merged_txt)

        c = self.write("c.md", "- lang: go\n- host: b\n")
        code_conflict, out_conflict, _ = run(["merge", a, c, "--base", base])
        self.assertEqual(code_conflict, 1)
        self.assertIn("<<<<<<<", out_conflict)


if __name__ == "__main__":
    unittest.main()
