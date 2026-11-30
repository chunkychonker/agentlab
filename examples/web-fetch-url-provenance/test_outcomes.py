"""C5: typed per-fetch outcomes from a response's content blocks."""

import unittest

from outcomes import Fetched, FetchError, FetchFailed, parse_fetches


def call(call_id, url):
    return {"type": "server_tool_use", "id": call_id, "name": "web_fetch", "input": {"url": url}}


def ok_result(call_id, url, source):
    return {
        "type": "web_fetch_tool_result",
        "tool_use_id": call_id,
        "content": {
            "type": "web_fetch_result",
            "url": url,
            "content": {"type": "document", "source": source, "citations": {"enabled": True}},
            "retrieved_at": "2025-08-25T10:30:00Z",
        },
    }


def error_result(call_id, code):
    return {"type": "web_fetch_tool_result", "tool_use_id": call_id, "content": {"type": "web_fetch_tool_result_error", "error_code": code}}


TEXT = {"type": "text", "media_type": "text/plain", "data": "Full text content of the article..."}
PDF = {"type": "base64", "media_type": "application/pdf", "data": "JVBERi0xLjQKJcOkw7zDtsOfCjIgMCBvYmo..."}

THREE = [
    {"type": "text", "text": "I'll fetch three pages."},
    call("srvtoolu_1", "https://example.com/article"),
    ok_result("srvtoolu_1", "https://example.com/article", TEXT),
    call("srvtoolu_2", "https://example.com/paper.pdf"),
    ok_result("srvtoolu_2", "https://example.com/paper.pdf", PDF),
    call("srvtoolu_3", "https://example.com/gone"),
    error_result("srvtoolu_3", "url_not_accessible"),
    {"type": "text", "text": "Done."},
]


class C5Outcomes(unittest.TestCase):
    def test_text_pdf_error_give_fetched_fetched_failed_in_order(self):
        """C5 success text, success PDF, url_not_accessible give Fetched, Fetched, FetchFailed in order"""
        self.assertEqual(
            parse_fetches(THREE),
            [
                Fetched("https://example.com/article", "2025-08-25T10:30:00Z", "text/plain", len(TEXT["data"])),
                Fetched("https://example.com/paper.pdf", "2025-08-25T10:30:00Z", "application/pdf", len(PDF["data"])),
                FetchFailed("https://example.com/gone", FetchError.URL_NOT_ACCESSIBLE),
            ],
        )

    def test_pairing_is_by_id_not_position(self):
        """C5 results are paired by tool_use_id, so reordered results still land on their calls"""
        shuffled = [THREE[1], THREE[3], THREE[5], THREE[6], THREE[2], THREE[4]]
        self.assertEqual(parse_fetches(shuffled), parse_fetches(THREE))

    def test_call_without_result_is_missing_result(self):
        """C5 a web_fetch call with no result is FetchFailed(url, missing_result)"""
        content = [call("srvtoolu_9", "https://example.com/pending"), {"type": "tool_use", "id": "toolu_1", "name": "run_code", "input": {}}]
        self.assertEqual(parse_fetches(content), [FetchFailed("https://example.com/pending", FetchError.MISSING_RESULT)])

    def test_result_without_call_raises(self):
        """C5 a result whose tool_use_id matches no web_fetch call raises ValueError"""
        with self.assertRaises(ValueError):
            parse_fetches([THREE[2]])

    def test_every_documented_error_code_is_typed(self):
        """C5 all ten documented error codes parse to FetchFailed; an unknown or the local-only code raises"""
        documented = [
            "invalid_tool_input", "url_too_long", "url_not_allowed", "url_not_in_prior_context", "url_not_accessible",
            "too_many_requests", "unsupported_content_type", "content_too_large", "max_uses_exceeded", "unavailable",
        ]
        for code in documented:
            with self.subTest(code=code):
                [outcome] = parse_fetches([call("s", "https://x.example/"), error_result("s", code)])
                self.assertEqual(outcome, FetchFailed("https://x.example/", FetchError(code)))
        for code in ("teapot", "missing_result", None):
            with self.subTest(code=code), self.assertRaises(ValueError):
                parse_fetches([call("s", "https://x.example/"), error_result("s", code)])

    def test_malformed_results_raise(self):
        """C5 an unknown content type, a missing document, a duplicate id or a call without a url raises"""
        unknown_type = error_result("s", "unavailable")
        unknown_type["content"] = {"type": "web_fetch_partial"}
        no_document = ok_result("s", "https://x.example/", TEXT)
        del no_document["content"]["content"]
        odd_source = ok_result("s", "https://x.example/", {"type": "file", "media_type": "text/plain", "data": "x"})
        cases = {
            "unknown content type": [call("s", "https://x.example/"), unknown_type],
            "missing document": [call("s", "https://x.example/"), no_document],
            "unknown source type": [call("s", "https://x.example/"), odd_source],
            "duplicate call id": [call("s", "https://x.example/"), call("s", "https://y.example/")],
            "duplicate result": [call("s", "https://x.example/"), error_result("s", "unavailable"), error_result("s", "unavailable")],
            "call without url": [{"type": "server_tool_use", "id": "s", "name": "web_fetch", "input": {}}],
            "non-object block": ["text"],
        }
        for label, content in cases.items():
            with self.subTest(label), self.assertRaises(ValueError):
                parse_fetches(content)

    def test_other_server_tools_are_ignored(self):
        """C5 web_search calls and results produce no outcomes and do not count as orphans"""
        content = [
            {"type": "server_tool_use", "id": "srvtoolu_s", "name": "web_search", "input": {"query": "x"}},
            {"type": "web_search_tool_result", "tool_use_id": "srvtoolu_s", "content": []},
        ]
        self.assertEqual(parse_fetches(content), [])


if __name__ == "__main__":
    unittest.main()
