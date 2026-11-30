"""Opt-in live probe: two real web_fetch requests, local predictions printed beside them.

Billed (two short Haiku calls plus the tokens of one small page). Needs
``ANTHROPIC_API_KEY`` and ``pip install -r requirements.txt``. Without a key it
prints a skip note and exits 0.

Probe 1: the URL is in the user message. Expect one ``Fetched`` and
``usage.server_tool_use.web_fetch_requests == 1``. Exit 1 if not.
Probe 2: the URL is only in the system prompt. Expect a refusal (probably
``url_not_in_prior_context``) or no fetch attempt at all. Reported, never
judged, because the docs do not say which of the two happens.
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from typing import Mapping

from outcomes import Fetched, parse_fetches
from provenance import fetchable
from tooldef import Version, build_web_fetch_tool

MODEL = "claude-haiku-4-5"
MAX_TOKENS = 1024
PROBE_URL = "https://example.com/"
# The basic version: no dynamic filtering, so every fetch is a direct call
# whose result sits at the top level of the response content.
PROBE_TOOL_VERSION = Version.BASIC


@dataclass(frozen=True)
class Probe:
    name: str
    system: str
    messages: list[dict]


def build_probes(url: str) -> list[Probe]:
    """The two probes, as request pieces. Pure."""
    return [
        Probe(
            name="url in user message",
            system="",
            messages=[{"role": "user", "content": f"Fetch {url} and tell me its title in one line."}],
        ),
        Probe(
            name="url only in system prompt",
            system=f"The page the user means is {url}",
            messages=[
                {
                    "role": "user",
                    "content": "Fetch the page your instructions name and tell me its title in one line.",
                }
            ],
        ),
    ]


def web_fetch_requests(usage: Mapping) -> int | None:
    """``usage.server_tool_use.web_fetch_requests``, or ``None`` when the API omits it.

    ``None`` is reported as "absent", never as 0: whether an omitted counter means
    zero is not documented.
    """
    server = usage.get("server_tool_use")
    if not isinstance(server, Mapping):
        return None
    count = server.get("web_fetch_requests")
    return count if isinstance(count, int) else None


def report(probe: Probe, url: str, response: Mapping) -> tuple[list[str], bool]:
    """Lines describing one probe's result, and whether it showed a clean single fetch.

    Raises ``ValueError`` from ``parse_fetches`` if the response content is malformed.
    """
    predicted = fetchable(url, probe.messages, system_prompt=probe.system)
    outcomes = parse_fetches(response["content"])
    requests = web_fetch_requests(response.get("usage") or {})
    lines = [
        f"probe: {probe.name}",
        f"  local model predicts: {predicted}",
        f"  stop_reason: {response.get('stop_reason')}",
        f"  usage.server_tool_use.web_fetch_requests: {'absent' if requests is None else requests}",
    ]
    lines += [f"  outcome: {o}" for o in outcomes] or ["  outcome: no web_fetch call was made"]
    clean = (
        response.get("stop_reason") == "end_turn"
        and len(outcomes) == 1
        and isinstance(outcomes[0], Fetched)
        and requests == 1
    )
    return lines, clean


def main() -> int:
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("skip: ANTHROPIC_API_KEY is not set; the live probe was not run (offline tests: run_tests.py)")
        return 0
    import anthropic  # imported here so the skip path needs no SDK

    client = anthropic.Anthropic(api_key=api_key)
    tool = build_web_fetch_tool(PROBE_TOOL_VERSION, max_uses=1)
    first_clean = False
    for index, probe in enumerate(build_probes(PROBE_URL)):
        kwargs = {"system": probe.system} if probe.system else {}
        response = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS, messages=probe.messages, tools=[tool], **kwargs
        ).model_dump()
        lines, clean = report(probe, PROBE_URL, response)
        print("\n".join(lines))
        if index == 0:
            first_clean = clean
    if not first_clean:
        print("FAIL: probe 1 did not show exactly one Fetched with web_fetch_requests == 1")
        return 1
    print("ok: probe 1 fetched once; probe 2 is reported above for the README")
    return 0


if __name__ == "__main__":
    sys.exit(main())
