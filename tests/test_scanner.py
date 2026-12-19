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

    def test_detects_and_redacts_crypto_wallet_addresses(self):
        text = (
            "btc legacy: 1FakeBtcTestAddr11111111111111111\n"
            "btc p2sh: 3FakeP2shTestAddr1111111111111111\n"
            "btc bech32: bc1qfaketestaddr00000000000000000000000000\n"
            "eth: 0x1234567890abcdef1234567890ABCDEF12345678\n"
        )
        findings = scan_text(text)
        kinds = [f.kind for f in findings]
        self.assertEqual(kinds, ["btc_address", "btc_address", "btc_address", "eth_address"])
        for f in findings:
            self.assertNotEqual(f.masked(), f.match)

        redacted, _ = redact_text(text)
        self.assertIn("[REDACTED:btc_address]", redacted)
        self.assertIn("[REDACTED:eth_address]", redacted)
        self.assertNotIn("0x1234567890abcdef", redacted)
        self.assertNotIn("bc1qfaketestaddr", redacted)
        self.assertEqual(scan_text(redacted), [])

    def test_detects_and_redacts_nano_addresses(self):
        # Fictional keys: all-zero and 0x11 * 32; checksums computed with hashlib.blake2b.
        zero = "nano_1111111111111111111111111111111111111111111111111111hifc8npp"
        legacy = "xrb_16aj46aj46aj46aj46aj46aj46aj46aj46aj46aj46aj46aj46ajbtsyew7c"
        text = f"pay to: {zero}\nold wallet ({legacy})\n"
        findings = scan_text(text)
        self.assertEqual([f.kind for f in findings], ["nano_address", "nano_address"])
        self.assertEqual([f.line for f in findings], [1, 2])
        self.assertEqual(findings[0].column, len("pay to: ") + 1)
        for f in findings:
            self.assertNotEqual(f.masked(), f.match)

        redacted, _ = redact_text(text)
        self.assertEqual(
            redacted,
            "pay to: [REDACTED:nano_address]\nold wallet ([REDACTED:nano_address])\n",
        )
        self.assertEqual(scan_text(redacted), [])

    def test_nano_look_alikes_are_ignored(self):
        body = "16aj46aj46aj46aj46aj46aj46aj46aj46aj46aj46aj46aj46ajbtsyew7c"
        benign = (
            f"short: nano_{body[:-1]}\n"  # 59 characters
            f"long: nano_{body}1\n"  # 61 characters
            f"no 0/2/l/v: nano_{body[:-4]}02lv\n"
            f"first char not 1 or 3: nano_4{body[1:]}\n"
            f"glued: mynano_{body}\n"
            f"other prefix: ban_{body}\n"
        )
        self.assertEqual([f for f in scan_text(benign) if f.kind == "nano_address"], [])

    def test_crypto_false_positives_are_ignored(self):
        benign = (
            "plain hex: 1234567890abcdef1234567890abcdef12345678\n"
            "tx hash: 0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef\n"
            "md5 prefix 1: 1f8e7d6c5b4a39281716151413121110\n"
        )
        self.assertEqual(scan_text(benign), [])

    def test_detects_and_redacts_webhook_urls(self):
        urls = (
            "https://hooks.slack.com/services/T00000000/B00000000/FakeSlackToken_1234567890",
            "https://discord.com/api/webhooks/123456789012345678/FakeDiscordToken_1234567890",
            "https://open.feishu.cn/open-apis/bot/v2/hook/FakeFeishuToken_1234567890",
        )
        text = "\n".join(urls)
        findings = scan_text(text)

        self.assertEqual(
            [finding.kind for finding in findings],
            ["slack_webhook", "discord_webhook", "feishu_webhook"],
        )
        for finding, url in zip(findings, urls):
            self.assertEqual(finding.match, url)
            self.assertNotIn(url, finding.masked())
            self.assertNotEqual(finding.masked(), finding.match)

        redacted, _ = redact_text(text)
        for url in urls:
            self.assertNotIn(url, redacted)
        self.assertEqual(scan_text(redacted), [])

    def test_detects_and_redacts_anthropic_google_and_slack_tokens(self):
        tokens = (
            "anthropic: " + "sk-ant-api03-" + "FAKEFAKEFAKEFAKEFAKE1234",
            "google: " + "AIza" + "SyFAKEFAKEFAKEFAKEFAKEFAKEFAKE12345",
            "slack: " + "-".join(["xoxb", "0000000000", "0000000000", "FakeSlackBotToken12345"]),
        )
        text = "\n".join(tokens)
        findings = scan_text(text)
        self.assertEqual(
            [f.kind for f in findings],
            ["anthropic_key", "google_api_key", "slack_token"],
        )
        for f in findings:
            self.assertNotEqual(f.masked(), f.match)
        redacted, _ = redact_text(text)
        self.assertEqual(scan_text(redacted), [])

    def test_secret_assignment_with_prefixed_key_names(self):
        text = (
            "DB_PASSWORD=hunter2hunter2\n"
            "OPENAI_API_KEY=notarealkey123456\n"
            "CLIENT_SECRET: s3cr3t-value-xyz\n"
            "GITHUB_AUTH_TOKEN=abcdef123456\n"
        )
        findings = scan_text(text)
        self.assertEqual([f.kind for f in findings], ["secret_assignment"] * 4)
        self.assertEqual([f.line for f in findings], [1, 2, 3, 4])
        self.assertEqual([f.column for f in findings], [4, 8, 8, 8])
        redacted, _ = redact_text(text)
        for value in ("hunter2hunter2", "notarealkey123456", "s3cr3t-value-xyz", "abcdef123456"):
            self.assertNotIn(value, redacted)
        self.assertEqual(scan_text(redacted), [])

    def test_secret_assignment_ignores_glued_key_names(self):
        benign = "mysecret=abcdefgh\npassword_hash=abcdefghij\n"
        self.assertEqual(scan_text(benign), [])


if __name__ == "__main__":
    unittest.main()
