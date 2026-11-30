"""Builds a web_fetch tool definition, rejecting combinations the API would refuse.

Pure: no I/O. The rules come from the web fetch tool docs (fetched 2026-11-30).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Sequence

from url_sources import UrlSources

TOOL_NAME = "web_fetch"


class Version(StrEnum):
    """Known ``type`` strings. Compare them by their date suffix, never as text."""

    BASIC = "web_fetch_20250910"
    DYNAMIC_FILTERING = "web_fetch_20260209"
    USE_CACHE = "web_fetch_20260309"
    RESPONSE_INCLUSION = "web_fetch_20260318"

    @property
    def date(self) -> int:
        return int(self.value.rsplit("_", 1)[1])


LATEST = Version.RESPONSE_INCLUSION
# The oldest version that accepts each version-gated parameter.
_MIN_VERSION = {
    "use_cache": Version.USE_CACHE,
    "response_inclusion": Version.RESPONSE_INCLUSION,
}


class ResponseInclusion(StrEnum):
    FULL = "full"
    EXCLUDED = "excluded"


def build_web_fetch_tool(
    version: str = LATEST,
    *,
    max_uses: int | None = None,
    allowed_domains: Sequence[str] | None = None,
    blocked_domains: Sequence[str] | None = None,
    url_sources: UrlSources | None = None,
    citations: bool | None = None,
    max_content_tokens: int | None = None,
    use_cache: bool | None = None,
    response_inclusion: str | None = None,
) -> dict:
    """Return ``{"type": version, "name": "web_fetch"}`` plus exactly the keys passed.

    ``None`` means "not passed": the key is left out and the API default applies.
    ``citations=True`` becomes ``{"citations": {"enabled": True}}``.

    Raises ``ValueError`` (and builds nothing) when:
    - ``version`` is not a known web_fetch type string;
    - both ``allowed_domains`` and ``blocked_domains`` are given;
    - a domain list is a bare string, or holds a non-string or empty entry;
    - ``max_uses`` or ``max_content_tokens`` is not an integer >= 1;
    - ``use_cache`` is given with a version older than ``web_fetch_20260309``;
    - ``response_inclusion`` is given with a version older than
      ``web_fetch_20260318``, or is not ``"full"``/``"excluded"``;
    - ``citations`` or ``use_cache`` is not a bool, or ``url_sources`` is not a
      ``UrlSources``.
    """
    try:
        parsed_version = Version(version)
    except ValueError:
        known = ", ".join(v.value for v in Version)
        raise ValueError(f"unknown web_fetch version {version!r}; known: {known}") from None

    if allowed_domains is not None and blocked_domains is not None:
        raise ValueError("allowed_domains and blocked_domains cannot be combined")

    tool: dict = {"type": parsed_version.value, "name": TOOL_NAME}

    if max_uses is not None:
        tool["max_uses"] = _positive_int("max_uses", max_uses)
    if allowed_domains is not None:
        tool["allowed_domains"] = _domains("allowed_domains", allowed_domains)
    if blocked_domains is not None:
        tool["blocked_domains"] = _domains("blocked_domains", blocked_domains)
    if url_sources is not None:
        if not isinstance(url_sources, UrlSources):
            raise ValueError(f"url_sources must be a UrlSources, got {type(url_sources).__name__}")
        tool["url_sources"] = url_sources.to_param()
    if citations is not None:
        tool["citations"] = {"enabled": _bool("citations", citations)}
    if max_content_tokens is not None:
        tool["max_content_tokens"] = _positive_int("max_content_tokens", max_content_tokens)
    if use_cache is not None:
        _require_version("use_cache", parsed_version)
        tool["use_cache"] = _bool("use_cache", use_cache)
    if response_inclusion is not None:
        _require_version("response_inclusion", parsed_version)
        try:
            tool["response_inclusion"] = ResponseInclusion(response_inclusion).value
        except ValueError:
            raise ValueError(
                f"response_inclusion must be 'full' or 'excluded', got {response_inclusion!r}"
            ) from None
    return tool


def _require_version(param: str, version: Version) -> None:
    minimum = _MIN_VERSION[param]
    if version.date < minimum.date:
        raise ValueError(f"{param} requires {minimum.value} or later; got {version.value}")


def _positive_int(name: str, value: object) -> int:
    # bool is an int subclass; True must not pass as max_uses=1.
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be an integer >= 1, got {value!r}")
    return value


def _bool(name: str, value: object) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a bool, got {value!r}")
    return value


def _domains(name: str, value: object) -> list[str]:
    # A bare str is a Sequence[str] of characters: "example.com" would become
    # eleven one-letter domains. Reject it rather than guess.
    if isinstance(value, str) or not isinstance(value, Sequence):
        raise ValueError(f"{name} must be a list of domain strings, got {value!r}")
    for entry in value:
        if not isinstance(entry, str) or not entry:
            raise ValueError(f"{name} entries must be non-empty strings, got {entry!r}")
    return list(value)
