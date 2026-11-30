"""C1: the tool-definition builder."""

import unittest

from tooldef import LATEST, Version, build_web_fetch_tool
from url_sources import NOTHING, UrlSources

BASE = {"type": "web_fetch_20260318", "name": "web_fetch"}


class C1Builder(unittest.TestCase):
    def test_bare_call_is_exactly_type_and_name(self):
        """C1 no arguments gives exactly {type: web_fetch_20260318, name: web_fetch}"""
        self.assertEqual(build_web_fetch_tool(), BASE)
        self.assertEqual(LATEST.value, "web_fetch_20260318")

    def test_each_argument_adds_only_its_own_key(self):
        """C1 each argument adds exactly its own key and nothing else"""
        cases = {
            "max_uses": (3, 3),
            "allowed_domains": (("example.com",), ["example.com"]),
            "blocked_domains": (["private.example.com"], ["private.example.com"]),
            "url_sources": (UrlSources(client_tool_results=NOTHING), {"client_tool_results": {"type": "none"}}),
            "citations": (True, {"enabled": True}),
            "max_content_tokens": (100000, 100000),
            "use_cache": (False, False),
            "response_inclusion": ("excluded", "excluded"),
        }
        for key, (given, expected) in cases.items():
            with self.subTest(key=key):
                self.assertEqual(build_web_fetch_tool(**{key: given}), {**BASE, key: expected})

    def test_docs_tool_definition_is_reproduced(self):
        """C1 the docs' basic-version example definition is reproduced key for key"""
        built = build_web_fetch_tool(
            Version.BASIC,
            max_uses=10,
            allowed_domains=["example.com", "docs.example.com"],
            url_sources=UrlSources(client_tool_results=NOTHING),
            citations=True,
            max_content_tokens=100000,
        )
        self.assertEqual(
            built,
            {
                "type": "web_fetch_20250910",
                "name": "web_fetch",
                "max_uses": 10,
                "allowed_domains": ["example.com", "docs.example.com"],
                "url_sources": {"client_tool_results": {"type": "none"}},
                "citations": {"enabled": True},
                "max_content_tokens": 100000,
            },
        )

    def test_the_four_invalid_combinations_raise(self):
        """C1 both domain lists, use_cache before 20260309, response_inclusion before 20260318, max_uses < 1 all raise"""
        bad = {
            "both domain lists": dict(allowed_domains=["a.com"], blocked_domains=["b.com"]),
            "use_cache on 20260209": dict(version=Version.DYNAMIC_FILTERING, use_cache=False),
            "response_inclusion on 20260309": dict(version=Version.USE_CACHE, response_inclusion="full"),
            "max_uses 0": dict(max_uses=0),
            "max_uses -1": dict(max_uses=-1),
        }
        for label, kwargs in bad.items():
            with self.subTest(label):
                with self.assertRaises(ValueError):
                    build_web_fetch_tool(**kwargs)

    def test_unknown_version_raises(self):
        """C1 an unknown version string raises instead of being sent"""
        for version in ("web_fetch_20990101", "web_search_20250305", ""):
            with self.subTest(version=version), self.assertRaises(ValueError):
                build_web_fetch_tool(version)

    def test_version_gates_open_exactly_at_their_version(self):
        """C1 use_cache is accepted from 20260309 and response_inclusion from 20260318 (boundaries)"""
        self.assertEqual(build_web_fetch_tool("web_fetch_20260309", use_cache=True)["use_cache"], True)
        self.assertEqual(
            build_web_fetch_tool("web_fetch_20260318", response_inclusion="full")["response_inclusion"], "full"
        )
        with self.assertRaises(ValueError):
            build_web_fetch_tool(Version.BASIC, use_cache=True)

    def test_wrongly_typed_values_raise(self):
        """C1 True as max_uses, a bare string as a domain list, and bad enum values raise"""
        bad = {
            "max_uses=True": dict(max_uses=True),
            "max_content_tokens=0": dict(max_content_tokens=0),
            "allowed_domains as str": dict(allowed_domains="example.com"),
            "empty domain": dict(blocked_domains=[""]),
            "citations not bool": dict(citations="yes"),
            "use_cache not bool": dict(use_cache=0),
            "response_inclusion unknown": dict(response_inclusion="partial"),
            "url_sources as dict": dict(url_sources={"user_input": {"type": "none"}}),
        }
        for label, kwargs in bad.items():
            with self.subTest(label), self.assertRaises(ValueError):
                build_web_fetch_tool(**kwargs)


if __name__ == "__main__":
    unittest.main()
