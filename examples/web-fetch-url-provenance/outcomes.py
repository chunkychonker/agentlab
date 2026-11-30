"""Turns a response's ``content`` blocks into one typed outcome per web_fetch call.

Pure. The point: web_fetch errors arrive inside an HTTP 200, as a
``web_fetch_tool_result`` whose content is a ``web_fetch_tool_result_error``.
Here an error and a success are different types, so the error cannot be read
as a success by accident.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping, Sequence, Union

_CALL = "server_tool_use"
_RESULT = "web_fetch_tool_result"
_TOOL = "web_fetch"


class FetchError(StrEnum):
    """The documented error codes, plus one local code for a call with no result."""

    INVALID_TOOL_INPUT = "invalid_tool_input"
    URL_TOO_LONG = "url_too_long"
    URL_NOT_ALLOWED = "url_not_allowed"
    URL_NOT_IN_PRIOR_CONTEXT = "url_not_in_prior_context"
    URL_NOT_ACCESSIBLE = "url_not_accessible"
    TOO_MANY_REQUESTS = "too_many_requests"
    UNSUPPORTED_CONTENT_TYPE = "unsupported_content_type"
    CONTENT_TOO_LARGE = "content_too_large"
    MAX_USES_EXCEEDED = "max_uses_exceeded"
    UNAVAILABLE = "unavailable"
    # Local, not an API code: the call is in the response but its result is not
    # (e.g. stop_reason "tool_use" in a parallel group with a client tool, or a
    # truncated response). The fetch may still run later.
    MISSING_RESULT = "missing_result"


@dataclass(frozen=True)
class Fetched:
    """A successful fetch. ``chars`` is ``len(source.data)``: text characters,
    or base64 characters for a PDF."""

    url: str
    retrieved_at: str
    media_type: str
    chars: int


@dataclass(frozen=True)
class FetchFailed:
    """A failed (or not yet answered) fetch. ``url`` is the one Claude asked for."""

    url: str
    error_code: FetchError


FetchOutcome = Union[Fetched, FetchFailed]


def parse_fetches(content: Sequence[Mapping]) -> list[FetchOutcome]:
    """One outcome per ``server_tool_use`` named ``web_fetch``, in call order.

    Calls and results are paired by ``tool_use_id``. A call with no result is
    ``FetchFailed(url, MISSING_RESULT)``. Other blocks (text, other server
    tools and their results) are ignored.

    Raises ``ValueError`` (returning nothing, never a partial list) when: a
    block is not an object with a ``type``; a web_fetch call lacks a string
    ``id`` or ``input.url``; two calls share an id; a result's
    ``tool_use_id`` matches no web_fetch call, or two results share one; a
    result's content type is not ``web_fetch_result`` or
    ``web_fetch_tool_result_error``; an error code is unknown; a success lacks
    ``url``, ``retrieved_at`` or a document with a ``text``/``base64`` source.
    """
    calls: dict[str, str] = {}  # id -> requested url, in call order
    results: dict[str, Mapping] = {}
    for index, block in enumerate(content):
        if not isinstance(block, Mapping) or not isinstance(block.get("type"), str):
            raise ValueError(f"block {index}: must be an object with a 'type'")
        if block["type"] == _CALL and block.get("name") == _TOOL:
            call_input = block.get("input")
            call_id = block.get("id")
            url = call_input.get("url") if isinstance(call_input, Mapping) else None
            if not isinstance(call_id, str) or not isinstance(url, str):
                raise ValueError(f"block {index}: web_fetch call needs a string id and input.url")
            if call_id in calls:
                raise ValueError(f"block {index}: duplicate web_fetch call id {call_id!r}")
            calls[call_id] = url
        elif block["type"] == _RESULT:
            result_id = block.get("tool_use_id")
            if result_id in results:
                raise ValueError(f"block {index}: second result for {result_id!r}")
            results[result_id] = block

    orphans = [rid for rid in results if rid not in calls]
    if orphans:
        raise ValueError(f"web_fetch_tool_result for {orphans!r} matches no web_fetch call")

    return [
        _outcome(url, results[call_id]) if call_id in results
        else FetchFailed(url, FetchError.MISSING_RESULT)
        for call_id, url in calls.items()
    ]


def _outcome(requested_url: str, result: Mapping) -> FetchOutcome:
    where = f"result for {result.get('tool_use_id')!r}"
    body = result.get("content")
    if not isinstance(body, Mapping):
        raise ValueError(f"{where}: content must be an object")
    kind = body.get("type")
    if kind == "web_fetch_tool_result_error":
        code = body.get("error_code")
        if code == FetchError.MISSING_RESULT.value:  # local-only code, never from the API
            raise ValueError(f"{where}: unknown error_code {code!r}")
        try:
            return FetchFailed(requested_url, FetchError(code))
        except ValueError:
            raise ValueError(f"{where}: unknown error_code {code!r}") from None
    if kind != "web_fetch_result":
        raise ValueError(f"{where}: unknown content type {kind!r}")
    document = body.get("content")
    source = document.get("source") if isinstance(document, Mapping) else None
    if (
        not isinstance(body.get("url"), str)
        or not isinstance(body.get("retrieved_at"), str)
        or not isinstance(document, Mapping)
        or document.get("type") != "document"
        or not isinstance(source, Mapping)
        or source.get("type") not in ("text", "base64")
        or not isinstance(source.get("media_type"), str)
        or not isinstance(source.get("data"), str)
    ):
        raise ValueError(f"{where}: web_fetch_result is missing url, retrieved_at or a document")
    return Fetched(body["url"], body["retrieved_at"], source["media_type"], len(source["data"]))
