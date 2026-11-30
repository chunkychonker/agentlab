"""Decides locally whether web_fetch would accept a URL, given the conversation so far.

A pure model of the documented URL validation rule (fetched 2026-11-30). It is
an approximation of the server's validator, not a copy of it: URL extraction,
normalization and the credential heuristic are guesses, and domain filtering
(``allowed_domains``/``blocked_domains``, org settings, robots.txt, private
addresses) is not modelled at all.

Check order (also a guess, the docs do not give one): malformed input, then
length, then provenance, then credentials.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping, Sequence, Union
from urllib.parse import parse_qsl, urlsplit

from sightings import Origin, Sighting, sightings, user_text
from url_sources import UrlSources, admits

MAX_URL_LENGTH = 250
# Query keys whose value is treated as a credential. The real heuristic is
# undocumented ("URLs that appear to contain a credential").
CREDENTIAL_QUERY_KEYS = frozenset(
    {"key", "api_key", "apikey", "token", "access_token", "password", "secret", "client_secret"}
)


class RefusalCode(StrEnum):
    """The subset of web_fetch error codes the local model can predict."""

    INVALID_TOOL_INPUT = "invalid_tool_input"
    URL_TOO_LONG = "url_too_long"
    URL_NOT_IN_PRIOR_CONTEXT = "url_not_in_prior_context"
    URL_NOT_ALLOWED = "url_not_allowed"


@dataclass(frozen=True)
class Allowed:
    """The URL is fetchable. ``via`` names the first sighting that admitted it."""

    via: Sighting


@dataclass(frozen=True)
class Refused:
    code: RefusalCode
    reason: str


Verdict = Union[Allowed, Refused]


def fetchable(
    url: str,
    history: Sequence[Mapping],
    *,
    system_prompt: str = "",
    url_sources: UrlSources = UrlSources(),
) -> Verdict:
    """Predict web_fetch's verdict on ``url`` at this point in ``history``.

    ``history`` is the ``messages`` list as sent (user and assistant turns).
    ``system_prompt`` is the request's system text ("" for none); it never makes
    a URL fetchable, but a credential in it is "provided".

    Returns a ``Refused`` (never raises) for every refusal it models. Raises
    ``ValueError`` only when ``history`` itself is malformed (see
    ``sightings.sightings``).
    """
    found = sightings(history)
    typed_by_user = user_text(history)

    try:
        parts = urlsplit(url)
        parts.port  # raises ValueError on a malformed port or IPv6 literal
    except ValueError:
        return Refused(RefusalCode.INVALID_TOOL_INPUT, "URL does not parse")
    if parts.scheme not in ("http", "https") or not parts.netloc or any(c.isspace() for c in url):
        return Refused(RefusalCode.INVALID_TOOL_INPUT, "not an absolute http(s) URL")
    if len(url) > MAX_URL_LENGTH:
        return Refused(
            RefusalCode.URL_TOO_LONG, f"{len(url)} characters, limit is {MAX_URL_LENGTH}"
        )

    admitting = [s for s in found if s.url == url and _counts(s, url_sources)]
    if not admitting:
        seen_in = sorted({_describe(s) for s in found if s.url == url})
        reason = (
            f"seen only in excluded sources: {', '.join(seen_in)}"
            if seen_in
            else "not in any user message, client tool result, or web search/fetch result"
        )
        return Refused(RefusalCode.URL_NOT_IN_PRIOR_CONTEXT, reason)

    for credential in _credentials(url):
        if credential not in system_prompt and credential not in typed_by_user:
            return Refused(
                RefusalCode.URL_NOT_ALLOWED,
                "URL appears to carry a credential not given in the system prompt or user text",
            )
    return Allowed(admitting[0])


def _counts(sighting: Sighting, url_sources: UrlSources) -> bool:
    source_filter = url_sources.effective(sighting.origin.value)
    if sighting.origin is Origin.USER_INPUT:
        return admits(source_filter, "")  # user_input is All or Nothing; the name is unused
    return admits(source_filter, sighting.tool_name)


def _describe(sighting: Sighting) -> str:
    if sighting.tool_name is None:
        return sighting.origin.value
    return f"{sighting.origin.value}/{sighting.tool_name}"


def _credentials(url: str) -> list[str]:
    parts = urlsplit(url)
    found = [
        value
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() in CREDENTIAL_QUERY_KEYS and value
    ]
    if parts.password:
        found.append(parts.password)
    return found
