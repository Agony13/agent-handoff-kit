import unittest

from agent_handoff_kit.config import parse_simple, render_simple

YAML = """name: demo
port: 8080
debug: true
server:
  host: localhost
  retries: 3
"""


class TestConfig(unittest.TestCase):
    def test_yaml_to_json_roundtrip(self):
        data = parse_simple(YAML, "yaml")
        self.assertEqual(data["port"], 8080)
        self.assertIs(data["debug"], True)
        self.assertEqual(data["server"]["host"], "localhost")
        back = parse_simple(render_simple(data, "json"), "json")
        self.assertEqual(back, data)

    def test_yaml_to_toml(self):
        data = parse_simple(YAML, "yaml")
        toml = render_simple(data, "toml")
        self.assertIn("[server]", toml)
        self.assertEqual(parse_simple(toml, "toml"), data)

    def test_yaml_top_level_key_after_section(self):
        data = parse_simple("server:\n  host: localhost\nname: demo\n", "yaml")
        self.assertEqual(data, {"server": {"host": "localhost"}, "name": "demo"})

    def test_toml_key_after_section_stays_in_section(self):
        data = parse_simple("[server]\nhost = \"localhost\"\nport = 8080\n", "toml")
        self.assertEqual(data, {"server": {"host": "localhost", "port": 8080}})

    def test_bad_line_raises(self):
        with self.assertRaises(ValueError):
            parse_simple("not a config line\n", "yaml")


if __name__ == "__main__":
    unittest.main()
