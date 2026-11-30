"""The url_sources type: the illegal shapes it refuses, and its JSON round trip."""

import unittest

from url_sources import ALL, NOTHING, Except, Only, UrlSources, admits

DOCS_EXCEPT = {
    "client_tool_results": {
        "type": "except",
        "tools": [{"type": "tool_reference", "name": "run_code"}],
    }
}


class UrlSourcesType(unittest.TestCase):
    def test_docs_example_round_trips(self):
        """url_sources: the docs' 'except run_code' example parses and serialises back unchanged"""
        parsed = UrlSources.from_param(DOCS_EXCEPT)
        self.assertEqual(parsed.client_tool_results, Except(frozenset({"run_code"})))
        self.assertEqual(parsed.to_param(), DOCS_EXCEPT)

    def test_unset_keys_default_to_all(self):
        """url_sources: an unset key reads as 'all' and is not serialised"""
        sources = UrlSources.from_param({})
        for key in ("user_input", "client_tool_results", "server_tool_results"):
            self.assertEqual(sources.effective(key), ALL)
        self.assertEqual(sources.to_param(), {})

    def test_illegal_shapes_raise(self):
        """url_sources: a tool filter on user_input, foreign server names, empty or malformed filters raise"""
        bad = {
            "filter on user_input": {"user_input": {"type": "only", "tools": [{"type": "tool_reference", "name": "x"}]}},
            "server filter names a client tool": {
                "server_tool_results": {"type": "except", "tools": [{"type": "tool_reference", "name": "run_code"}]}
            },
            "empty tools": {"client_tool_results": {"type": "only", "tools": []}},
            "missing tools": {"client_tool_results": {"type": "except"}},
            "bare name": {"client_tool_results": {"type": "only", "tools": ["run_code"]}},
            "duplicate name": {
                "client_tool_results": {
                    "type": "only",
                    "tools": [{"type": "tool_reference", "name": "a"}, {"type": "tool_reference", "name": "a"}],
                }
            },
            "unknown type": {"client_tool_results": {"type": "some"}},
            "unknown key": {"assistant_output": {"type": "all"}},
            "extra field on none": {"user_input": {"type": "none", "tools": []}},
        }
        for label, param in bad.items():
            with self.subTest(label), self.assertRaises(ValueError):
                UrlSources.from_param(param)
        with self.assertRaises(ValueError):
            UrlSources(user_input=Only(frozenset({"x"})))

    def test_admits_follows_each_filter(self):
        """url_sources: all/none/only/except admit exactly the tools they should"""
        self.assertTrue(admits(ALL, "run_code"))
        self.assertFalse(admits(NOTHING, "run_code"))
        self.assertTrue(admits(Only(frozenset({"lookup"})), "lookup"))
        self.assertFalse(admits(Only(frozenset({"lookup"})), "run_code"))
        self.assertFalse(admits(Except(frozenset({"run_code"})), "run_code"))
        self.assertTrue(admits(Except(frozenset({"run_code"})), "lookup"))


if __name__ == "__main__":
    unittest.main()
