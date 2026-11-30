"""C6 (offline half): the live probe's pure parts and its no-key path."""

import contextlib
import io
import os
import unittest
from unittest import mock

import run_live
from provenance import Allowed, Refused, RefusalCode

URL = run_live.PROBE_URL


def response(content, stop_reason="end_turn", requests=1):
    usage = {"input_tokens": 10, "output_tokens": 5}
    if requests is not None:
        usage["server_tool_use"] = {"web_fetch_requests": requests}
    return {"content": content, "stop_reason": stop_reason, "usage": usage}


FETCHED = [
    {"type": "server_tool_use", "id": "srvtoolu_1", "name": "web_fetch", "input": {"url": URL}},
    {
        "type": "web_fetch_tool_result",
        "tool_use_id": "srvtoolu_1",
        "content": {
            "type": "web_fetch_result",
            "url": URL,
            "retrieved_at": "2026-11-30T00:00:00Z",
            "content": {"type": "document", "source": {"type": "text", "media_type": "text/plain", "data": "Example Domain"}},
        },
    },
    {"type": "text", "text": "Example Domain"},
]


class C6LiveProbeOffline(unittest.TestCase):
    def test_local_model_predicts_allowed_then_not_in_context(self):
        """C6 the local model predicts probe 1 allowed and probe 2 url_not_in_prior_context"""
        first, second = run_live.build_probes(URL)
        self.assertIsInstance(run_live.fetchable(URL, first.messages, system_prompt=first.system), Allowed)
        verdict = run_live.fetchable(URL, second.messages, system_prompt=second.system)
        self.assertIsInstance(verdict, Refused)
        self.assertEqual(verdict.code, RefusalCode.URL_NOT_IN_PRIOR_CONTEXT)

    def test_report_is_clean_only_for_one_fetch_counted_once(self):
        """C6 a probe is clean only with end_turn, one Fetched and web_fetch_requests == 1"""
        probe = run_live.build_probes(URL)[0]
        self.assertTrue(run_live.report(probe, URL, response(FETCHED))[1])
        failed = [FETCHED[0], {"type": "web_fetch_tool_result", "tool_use_id": "srvtoolu_1",
                               "content": {"type": "web_fetch_tool_result_error", "error_code": "url_not_accessible"}}]
        for label, resp in {
            "error inside a 200": response(failed),
            "counter absent": response(FETCHED, requests=None),
            "counted twice": response(FETCHED, requests=2),
            "paused": response(FETCHED, stop_reason="pause_turn"),
            "no call": response([{"type": "text", "text": "I can't."}], requests=None),
        }.items():
            with self.subTest(label):
                self.assertFalse(run_live.report(probe, URL, resp)[1])

    def test_absent_counter_is_reported_as_absent_not_zero(self):
        """C6 a missing usage.server_tool_use is reported as 'absent', never as 0"""
        self.assertIsNone(run_live.web_fetch_requests({"input_tokens": 1}))
        self.assertIsNone(run_live.web_fetch_requests({"server_tool_use": {"web_search_requests": 1}}))
        lines, _ = run_live.report(run_live.build_probes(URL)[1], URL, response([], requests=None))
        self.assertIn("  usage.server_tool_use.web_fetch_requests: absent", lines)
        self.assertIn("  outcome: no web_fetch call was made", lines)

    def test_no_key_skips_with_exit_zero(self):
        """C6 without ANTHROPIC_API_KEY the live probe prints a skip note and exits 0"""
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), contextlib.redirect_stdout(out):
            self.assertEqual(run_live.main(), 0)
        self.assertTrue(out.getvalue().startswith("skip: ANTHROPIC_API_KEY is not set"))


if __name__ == "__main__":
    unittest.main()
