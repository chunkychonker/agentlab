"""The typed form of the web_fetch tool's ``url_sources`` parameter.

``url_sources`` has one key per source a fetchable URL may come from
(``user_input``, ``client_tool_results``, ``server_tool_results``). Each key
holds a filter, and a missing key means ``{"type": "all"}``. This module turns
that JSON into a value that cannot hold an illegal combination, and back. It
does no I/O.

Shape (from the docs, fetched 2026-11-30)::

    {"client_tool_results": {"type": "except",
                             "tools": [{"type": "tool_reference", "name": "run_code"}]}}
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping, Union

# Server-side tools whose results can be a URL source. The docs say the
# server_tool_results filters "name web_search or web_fetch".
SERVER_SOURCE_TOOLS = frozenset({"web_search", "web_fetch"})

_KEYS = ("user_input", "client_tool_results", "server_tool_results")


@dataclass(frozen=True)
class All:
    """Every result of this kind is a source (the API default)."""


@dataclass(frozen=True)
class Nothing:
    """No result of this kind is a source (``{"type": "none"}``)."""


@dataclass(frozen=True)
class Only:
    """Only results of the named tools are a source."""

    tools: frozenset[str]

    def __post_init__(self) -> None:
        _check_names(self.tools, "only")


@dataclass(frozen=True)
class Except:
    """Results of every tool except the named ones are a source."""

    tools: frozenset[str]

    def __post_init__(self) -> None:
        _check_names(self.tools, "except")


SourceFilter = Union[All, Nothing, Only, Except]
ALL = All()
NOTHING = Nothing()


@dataclass(frozen=True)
class UrlSources:
    """A ``url_sources`` value. ``None`` for a key means "not set" (it defaults to all).

    Raises ``ValueError`` at construction if ``user_input`` is a tool filter (the
    docs allow only ``all``/``none`` there) or if a ``server_tool_results`` filter
    names something other than ``web_search``/``web_fetch``.
    """

    user_input: All | Nothing | None = None
    client_tool_results: SourceFilter | None = None
    server_tool_results: SourceFilter | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.user_input, (All, Nothing, type(None))):
            raise ValueError(
                f"user_input accepts only All or Nothing, got {self.user_input!r}"
            )
        for key in ("client_tool_results", "server_tool_results"):
            value = getattr(self, key)
            if not isinstance(value, (All, Nothing, Only, Except, type(None))):
                raise ValueError(f"{key} must be a SourceFilter, got {value!r}")
        server = self.server_tool_results
        if isinstance(server, (Only, Except)):
            unknown = server.tools - SERVER_SOURCE_TOOLS
            if unknown:
                raise ValueError(
                    f"server_tool_results can name only {sorted(SERVER_SOURCE_TOOLS)}, "
                    f"got {sorted(unknown)}"
                )

    def effective(self, key: str) -> SourceFilter:
        """The filter in force for ``key``, with an unset key read as ``All``.

        Raises ``KeyError`` for a key that is not one of the three sources.
        """
        if key not in _KEYS:
            raise KeyError(key)
        value = getattr(self, key)
        return ALL if value is None else value

    def to_param(self) -> dict:
        """The JSON form, with only the keys that were set."""
        out: dict = {}
        for key in _KEYS:
            value = getattr(self, key)
            if value is not None:
                out[key] = _filter_to_param(value)
        return out

    @classmethod
    def from_param(cls, param: Mapping) -> "UrlSources":
        """Parse the JSON form.

        Raises ``ValueError`` on an unknown key, an unknown filter ``type``, a
        filter whose ``tools`` list is missing, empty or malformed, or any
        combination ``UrlSources`` itself rejects.
        """
        if not isinstance(param, Mapping):
            raise ValueError(f"url_sources must be an object, got {type(param).__name__}")
        unknown = set(param) - set(_KEYS)
        if unknown:
            raise ValueError(f"unknown url_sources keys: {sorted(unknown)}")
        parsed = {key: _filter_from_param(key, param[key]) for key in param}
        return cls(**parsed)


def admits(source_filter: SourceFilter, tool_name: str) -> bool:
    """Whether a result produced by ``tool_name`` counts as a URL source."""
    if isinstance(source_filter, All):
        return True
    if isinstance(source_filter, Nothing):
        return False
    if isinstance(source_filter, Only):
        return tool_name in source_filter.tools
    return tool_name not in source_filter.tools


def _check_names(tools: frozenset[str], kind: str) -> None:
    if not isinstance(tools, frozenset):
        raise ValueError(f"{kind!r} filter tools must be a frozenset, got {type(tools).__name__}")
    if not tools:
        raise ValueError(f"an {kind!r} filter must name at least one tool")
    for name in tools:
        if not isinstance(name, str) or not name:
            raise ValueError(f"{kind!r} filter tool names must be non-empty strings, got {name!r}")


def _filter_to_param(value: SourceFilter) -> dict:
    if isinstance(value, All):
        return {"type": "all"}
    if isinstance(value, Nothing):
        return {"type": "none"}
    kind = "only" if isinstance(value, Only) else "except"
    return {
        "type": kind,
        "tools": [{"type": "tool_reference", "name": name} for name in sorted(value.tools)],
    }


def _filter_from_param(key: str, raw: object) -> SourceFilter:
    if not isinstance(raw, Mapping) or "type" not in raw:
        raise ValueError(f"url_sources.{key} must be an object with a 'type', got {raw!r}")
    kind = raw["type"]
    if kind in ("all", "none"):
        if set(raw) != {"type"}:
            raise ValueError(f"url_sources.{key} of type {kind!r} takes no other fields: {raw!r}")
        return ALL if kind == "all" else NOTHING
    if kind not in ("only", "except"):
        raise ValueError(f"url_sources.{key} has unknown type {kind!r}")
    tools = raw.get("tools")
    if not isinstance(tools, list):
        raise ValueError(f"url_sources.{key} of type {kind!r} needs a 'tools' list")
    names = []
    for ref in tools:
        if not isinstance(ref, Mapping) or ref.get("type") != "tool_reference" or not isinstance(
            ref.get("name"), str
        ):
            raise ValueError(f"url_sources.{key} tools must be tool_reference objects, got {ref!r}")
        names.append(ref["name"])
    if len(set(names)) != len(names):
        raise ValueError(f"url_sources.{key} names a tool twice: {names}")
    return Only(frozenset(names)) if kind == "only" else Except(frozenset(names))
