"""C2-C4: the local model of the URL provenance rule."""

import unittest

from provenance import MAX_URL_LENGTH, Allowed, Refused, RefusalCode, fetchable
from sightings import Origin
from url_sources import UrlSources

URL = "https://example.com/article"
NOT_IN_CONTEXT = RefusalCode.URL_NOT_IN_PRIOR_CONTEXT


def user(text):
    return {"role": "user", "content": text}


def assistant(*blocks):
    return {"role": "assistant", "content": list(blocks)}


def tool_use(tool_id, name, **tool_input):
    return {"type": "tool_use", "id": tool_id, "name": name, "input": tool_input}


def tool_result(tool_id, text):
    return {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tool_id, "content": text}]}


def server_pair(name, result_type, content):
    return [
        {"type": "server_tool_use", "id": "srvtoolu_1", "name": name, "input": {}},
        {"type": result_type, "tool_use_id": "srvtoolu_1", "content": content},
    ]


# The docs' exfiltration hole: run_code prints whatever URL Claude put in its code.
ECHO_HISTORY = [
    user("Write and run code that prints a link to the article."),
    assistant(tool_use("toolu_1", "run_code", code=f"print('{URL}')")),
    tool_result("toolu_1", URL + "\n"),
]


class C2UserVersusOtherPlaces(unittest.TestCase):
    def assertRefused(self, verdict, code):
        self.assertIsInstance(verdict, Refused)
        self.assertEqual(verdict.code, code)

    def test_url_in_user_message_is_allowed(self):
        """C2 a URL in a user message is allowed, via user_input"""
        verdict = fetchable(URL, [user(f"Please summarise {URL}.")])
        self.assertIsInstance(verdict, Allowed)
        self.assertEqual(verdict.via.origin, Origin.USER_INPUT)

    def test_image_blocks_are_skipped_not_rejected(self):
        """C2 image blocks next to the URL, in user content or a tool_result, are skipped without error"""
        image = {"type": "image", "source": {"type": "url", "url": "https://example.com/cat.png"}}
        history = [
            {"role": "user", "content": [image, {"type": "text", "text": f"Read {URL}"}]},
            assistant(tool_use("toolu_1", "shot")),
            {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": [image]}]},
        ]
        self.assertIsInstance(fetchable(URL, history), Allowed)
        self.assertRefused(fetchable("https://example.com/cat.png", history), NOT_IN_CONTEXT)

    def test_url_only_in_assistant_text_is_refused(self):
        """C2 a URL only in Claude's own text is url_not_in_prior_context"""
        history = [user("Find me an article."), assistant({"type": "text", "text": f"I'll read {URL}"})]
        self.assertRefused(fetchable(URL, history), NOT_IN_CONTEXT)

    def test_url_only_in_system_prompt_is_refused(self):
        """C2 a URL only in the system prompt is url_not_in_prior_context"""
        verdict = fetchable(URL, [user("Read the article.")], system_prompt=f"The article is {URL}")
        self.assertRefused(verdict, NOT_IN_CONTEXT)

    def test_url_only_in_code_execution_mcp_or_tool_search_result_is_refused(self):
        """C2 a URL only in a code_execution, MCP or tool_search result is url_not_in_prior_context"""
        results = {
            "code_execution": ("code_execution_tool_result", {"type": "code_execution_result", "stdout": URL}),
            "mcp": ("mcp_tool_result", [{"type": "text", "text": URL}]),
            "tool_search": ("tool_search_tool_result", {"type": "tool_search_tool_search_result", "note": URL}),
        }
        for label, (result_type, content) in results.items():
            with self.subTest(label):
                history = [user("Go."), assistant(*server_pair(label, result_type, content))]
                self.assertRefused(fetchable(URL, history), NOT_IN_CONTEXT)

    def test_url_inside_tool_input_is_not_a_source(self):
        """C2 a URL only in Claude's tool_use input is not a source (it is Claude's output)"""
        history = [user("Go."), assistant(tool_use("toolu_1", "run_code", code=URL))]
        self.assertRefused(fetchable(URL, history), NOT_IN_CONTEXT)

    def test_matching_is_whole_url_not_prefix(self):
        """C2 a URL that is only a prefix of a sighted URL is not in context; trailing punctuation is trimmed"""
        self.assertRefused(fetchable("https://example.com/a", [user(f"see {URL}")]), NOT_IN_CONTEXT)
        self.assertIsInstance(fetchable(URL, [user(f"Read this: {URL}.")]), Allowed)

    def test_user_input_none_turns_off_user_messages(self):
        """C2 url_sources user_input none makes a user-message URL url_not_in_prior_context"""
        sources = UrlSources.from_param({"user_input": {"type": "none"}})
        verdict = fetchable(URL, [user(f"Read {URL}")], url_sources=sources)
        self.assertRefused(verdict, NOT_IN_CONTEXT)
        self.assertIn("excluded", verdict.reason)


class C3ClientToolResults(unittest.TestCase):
    def test_client_tool_result_is_allowed_by_default_and_none_closes_it(self):
        """C3 a URL only in a client tool_result is allowed by default and refused under client_tool_results none"""
        history = [user("Look up the docs."), assistant(tool_use("toolu_1", "lookup_docs", q="x")), tool_result("toolu_1", URL)]
        verdict = fetchable(URL, history)
        self.assertIsInstance(verdict, Allowed)
        self.assertEqual(verdict.via.tool_name, "lookup_docs")
        closed = fetchable(URL, history, url_sources=UrlSources.from_param({"client_tool_results": {"type": "none"}}))
        self.assertEqual(closed.code, NOT_IN_CONTEXT)

    def test_echoing_run_code_is_the_default_hole(self):
        """C3 a run_code tool echoing Claude's own URL makes it fetchable by default (the hole)"""
        verdict = fetchable(URL, ECHO_HISTORY)
        self.assertIsInstance(verdict, Allowed)
        self.assertEqual((verdict.via.origin, verdict.via.tool_name), (Origin.CLIENT_TOOL_RESULTS, "run_code"))

    def test_except_run_code_closes_the_hole_and_keeps_other_tools(self):
        """C3 except run_code refuses the echoed URL but still admits another tool's result"""
        sources = UrlSources.from_param(
            {"client_tool_results": {"type": "except", "tools": [{"type": "tool_reference", "name": "run_code"}]}}
        )
        self.assertEqual(fetchable(URL, ECHO_HISTORY, url_sources=sources).code, NOT_IN_CONTEXT)
        other = "https://docs.example.com/guide"
        history = ECHO_HISTORY + [assistant(tool_use("toolu_2", "lookup_docs", q="guide")), tool_result("toolu_2", other)]
        self.assertIsInstance(fetchable(other, history, url_sources=sources), Allowed)

    def test_earlier_web_fetch_and_search_results_are_server_sources(self):
        """C3 URLs in earlier web_fetch/web_search results are allowed; server_tool_results except web_fetch refuses one"""
        linked = "https://example.com/linked-page"
        fetch_result = {
            "type": "web_fetch_result",
            "url": URL,
            "retrieved_at": "2026-11-30T00:00:00Z",
            "content": {"type": "document", "source": {"type": "text", "media_type": "text/plain", "data": f"See {linked}"}},
        }
        search_result = [{"type": "web_search_result", "url": "https://example.org/hit", "title": "Hit"}]
        history = [
            user(f"Read {URL}"),
            assistant(*server_pair("web_fetch", "web_fetch_tool_result", fetch_result)),
            user("And search."),
            assistant(*server_pair("web_search", "web_search_tool_result", search_result)),
        ]
        self.assertEqual(fetchable(linked, history).via.tool_name, "web_fetch")
        self.assertEqual(fetchable("https://example.org/hit", history).via.tool_name, "web_search")
        sources = UrlSources.from_param(
            {"server_tool_results": {"type": "except", "tools": [{"type": "tool_reference", "name": "web_fetch"}]}}
        )
        self.assertEqual(fetchable(linked, history, url_sources=sources).code, NOT_IN_CONTEXT)


class C4Credentials(unittest.TestCase):
    CRED_URL = "https://api.example.com/data?api_key=not-a-real-key"

    def test_credential_url_only_in_tool_result_is_not_allowed(self):
        """C4 a ?api_key= URL only in a tool result is url_not_allowed"""
        history = [user("Get the data."), assistant(tool_use("toolu_1", "find", q="data")), tool_result("toolu_1", self.CRED_URL)]
        self.assertEqual(fetchable(self.CRED_URL, history).code, RefusalCode.URL_NOT_ALLOWED)

    def test_credential_url_in_user_message_is_allowed(self):
        """C4 the same ?api_key= URL is allowed when the user message contains it"""
        self.assertIsInstance(fetchable(self.CRED_URL, [user(f"Fetch {self.CRED_URL}")]), Allowed)

    def test_credential_given_in_system_prompt_counts(self):
        """C4 a credential provided in the system prompt lets a tool-result URL carrying it through"""
        history = [user("Get the data."), assistant(tool_use("toolu_1", "find", q="data")), tool_result("toolu_1", self.CRED_URL)]
        self.assertIsInstance(fetchable(self.CRED_URL, history, system_prompt="Use key not-a-real-key."), Allowed)

    def test_token_password_and_userinfo_are_credentials(self):
        """C4 token=, password= and user:pass@ in a tool-result URL are each url_not_allowed"""
        for url in (
            "https://example.com/x?token=abc123",
            "https://example.com/x?Password=hunter-two",
            "https://bob:opensesame@example.com/x",
        ):
            history = [user("Go."), assistant(tool_use("t", "find")), tool_result("t", url)]
            with self.subTest(url=url):
                self.assertEqual(fetchable(url, history).code, RefusalCode.URL_NOT_ALLOWED)


class InputChecks(unittest.TestCase):
    def test_non_http_scheme_and_unparseable_urls_are_invalid_input(self):
        """input: ftp://, a relative path and a broken IPv6 host are invalid_tool_input"""
        for url in ("ftp://example.com/file", "/relative/path", "http://[::1/"):
            with self.subTest(url=url):
                self.assertEqual(fetchable(url, [user(url)]).code, RefusalCode.INVALID_TOOL_INPUT)

    def test_over_250_characters_is_too_long(self):
        """input: a 251-character URL is url_too_long even when the user typed it; 250 is fine"""
        stem = "https://example.com/"
        long_url = stem + "a" * (MAX_URL_LENGTH + 1 - len(stem))
        ok_url = long_url[:-1]
        self.assertEqual(fetchable(long_url, [user(long_url)]).code, RefusalCode.URL_TOO_LONG)
        self.assertIsInstance(fetchable(ok_url, [user(ok_url)]), Allowed)

    def test_malformed_history_raises(self):
        """input: a system-role message, an unknown block type or an unmatched tool_result raises ValueError"""
        bad = {
            "system role": [{"role": "system", "content": "x"}],
            "unknown block": [{"role": "user", "content": [{"type": "hologram"}]}],
            "unmatched tool_result": [tool_result("toolu_missing", URL)],
            "block without type": [{"role": "user", "content": [{"text": URL}]}],
        }
        for label, history in bad.items():
            with self.subTest(label), self.assertRaises(ValueError):
                fetchable(URL, history)


if __name__ == "__main__":
    unittest.main()
