import unittest

from agent_handoff_kit.scanner import redact_text, scan_text

SAMPLE = """# Memory
- owner: alice
- contact: alice@example.com
- phone: 13800138000
- server: 203.0.113.10
- api_key: sk-proj-FAKEFAKEFAKEFAKEFAKE1234
- note: nothing sensitive here
"""


class TestScanner(unittest.TestCase):
    def test_finds_expected_kinds(self):
        kinds = {f.kind for f in scan_text(SAMPLE)}
        self.assertTrue({"email", "cn_mobile", "ipv4"} <= kinds)
        self.assertTrue(kinds & {"openai_key", "secret_assignment"})

    def test_clean_text(self):
        self.assertEqual(scan_text("just a normal note\n"), [])

    def test_line_numbers(self):
        findings = scan_text("ok\nmail me at bob@example.org\n")
        self.assertEqual(findings[0].line, 2)

    def test_redact_removes_secrets(self):
        redacted, findings = redact_text(SAMPLE)
        self.assertNotIn("alice@example.com", redacted)
        self.assertNotIn("13800138000", redacted)
        self.assertIn("[REDACTED:", redacted)
        self.assertEqual(scan_text(redacted), [])
        self.assertGreater(len(findings), 0)

    def test_preview_never_full_secret(self):
        for f in scan_text(SAMPLE):
            self.assertNotEqual(f.masked(), f.match)


if __name__ == "__main__":
    unittest.main()
