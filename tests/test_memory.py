import json
import unittest

from agent_handoff_kit.memory import (
    diff_entries,
    find_duplicates,
    merge_entries,
    parse_entries,
    render,
    render_merged,
)

MD_A = """# Memory
## Project
- name: demo
- language: python
- owner: alice
"""

MD_B = """# Memory
## Project
- name: demo
- language: rust
- deadline: friday
"""


class TestMemory(unittest.TestCase):
    def test_parse_markdown_sections(self):
        entries = parse_entries(MD_A)
        self.assertEqual(entries["Project / name"], "demo")
        self.assertEqual(entries["Project / owner"], "alice")

    def test_parse_json_flattens(self):
        entries = parse_entries('{"a": {"b": 1}, "c": [1, 2]}')
        self.assertEqual(entries, {"a.b": "1", "c": "1; 2"})

    def test_diff_conflicts(self):
        report = diff_entries(parse_entries(MD_A), parse_entries(MD_B))
        self.assertEqual([c["key"] for c in report["conflicts"]], ["Project / language"])
        self.assertEqual(report["only_in_a"], ["Project / owner"])
        self.assertEqual(report["only_in_b"], ["Project / deadline"])
        self.assertEqual(report["identical"], 1)

    def test_duplicates(self):
        self.assertEqual(find_duplicates("- a: 1\n- a: 2\n- b: 3\n"), ["a"])

    def test_roundtrip_md_json_md(self):
        entries = parse_entries(MD_A)
        as_json = render(entries, "json")
        self.assertEqual(json.loads(as_json), entries)
        back = parse_entries(render(parse_entries(as_json), "markdown"))
        self.assertEqual(back, entries)

    def test_render_text(self):
        out = render({"name": "demo"}, "text")
        self.assertIn("name = demo", out)

    def test_two_way_merge_conflict(self):
        merged, conflicts = merge_entries(parse_entries(MD_A), parse_entries(MD_B))
        self.assertEqual(merged["Project / name"], "demo")
        self.assertEqual(merged["Project / owner"], "alice")
        self.assertEqual(merged["Project / deadline"], "friday")
        self.assertEqual([c["key"] for c in conflicts], ["Project / language"])
        rendered = render_merged(merged, conflicts, "agent-a", "agent-b")
        self.assertIn("<<<<<<< agent-a", rendered)
        self.assertIn(">>>>>>> agent-b", rendered)

    def test_three_way_merge_with_base(self):
        base = {"host": "old", "port": "8000", "keep": "yes", "drop_me": "1"}
        a = {"host": "new-a", "port": "8000", "keep": "yes"}  # modified host, deleted drop_me
        b = {"host": "old", "port": "9000", "keep": "yes", "drop_me": "1", "added": "ok"}  # modified port, added key
        merged, conflicts = merge_entries(a, b, base=base)
        self.assertEqual(conflicts, [])
        self.assertEqual(merged, {"host": "new-a", "port": "9000", "keep": "yes", "added": "ok"})

    def test_three_way_merge_true_conflict(self):
        base = {"mode": "fast"}
        a = {"mode": "safe"}
        b = {"mode": "strict"}
        merged, conflicts = merge_entries(a, b, base=base)
        self.assertEqual(merged, {})
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["base"], "fast")


if __name__ == "__main__":
    unittest.main()
