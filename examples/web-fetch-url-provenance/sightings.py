"""Lists where each URL appears in a Messages API conversation history.

Pure: a function of the message dicts alone. It records *where* a URL was seen
(user text, which client tool's result, which server tool's result) and leaves
the decision of whether that place counts to ``provenance.py``.

Places that never count as a source (Claude's own text and tool inputs, and
results of code execution, MCP and tool search) are skipped on purpose. A
block type this module does not know raises, so a new kind of block cannot be
silently treated as "no URLs here".
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Iterator, Mapping, Sequence

# An approximation: the server's own URL extraction is not documented.
_URL_RE = re.compile(r"https?://[^\s<>\"'`(){}\[\]]+")
_TRAILING_PUNCTUATION = ".,;:!?"


class Origin(StrEnum):
    """The three ``url_sources`` keys a sighting can fall under."""

    USER_INPUT = "user_input"
    CLIENT_TOOL_RESULTS = "client_tool_results"
    SERVER_TOOL_RESULTS = "server_tool_results"


@dataclass(frozen=True)
class Sighting:
    url: str
    origin: Origin
    tool_name: str | None  # None for user_input; the producing tool otherwise


# Assistant blocks whose URLs are Claude's own output, never a source.
_ASSISTANT_OWN_OUTPUT = frozenset(
    {"text", "thinking", "redacted_thinking", "tool_use", "server_tool_use", "mcp_tool_use"}
)
# Results of server tools the docs name as "not an allowed source".
_IGNORED_SERVER_RESULTS = frozenset(
    {
        "code_execution_tool_result",
        "bash_code_execution_tool_result",
        "text_editor_code_execution_tool_result",
        "mcp_tool_result",
        "tool_search_tool_result",
    }
)
# Server tool results that are a source, mapped to the tool name a
# server_tool_results filter would use for them.
_SOURCE_SERVER_RESULTS = {
    "web_search_tool_result": "web_search",
    "web_fetch_tool_result": "web_fetch",
}


def extract_urls(text: str) -> list[str]:
    """URLs in ``text``, in order, with trailing sentence punctuation removed."""
    return [match.rstrip(_TRAILING_PUNCTUATION) for match in _URL_RE.findall(text)]


def sightings(history: Sequence[Mapping]) -> list[Sighting]:
    """Every URL sighting in ``history`` that could count as a fetch source, in order.

    Raises ``ValueError`` naming the message (and block) when: a message has a
    role other than ``user``/``assistant``; a block has no ``type`` or an
    unknown one; a ``tool_result`` has no ``tool_use_id`` or one that no earlier
    assistant ``tool_use`` declared.
    """
    found: list[Sighting] = []
    client_tool_names: dict[str, str] = {}
    for m_index, message in enumerate(history):
        role = message.get("role")
        where = f"message {m_index}"
        if role == "user":
            found.extend(_user_sightings(message.get("content"), client_tool_names, where))
        elif role == "assistant":
            found.extend(_assistant_sightings(message.get("content"), client_tool_names, where))
        else:
            raise ValueError(f"{where}: role must be 'user' or 'assistant', got {role!r}")
    return found


def user_text(history: Sequence[Mapping]) -> str:
    """All text the user typed (text blocks and string content), joined by newlines.

    Tool results are not user text. Raises ``ValueError`` on the same malformed
    content ``sightings`` rejects.
    """
    parts: list[str] = []
    for m_index, message in enumerate(history):
        if message.get("role") != "user":
            continue
        for block in _blocks(message.get("content"), f"message {m_index}"):
            if block["type"] == "text":
                parts.append(_text_of(block, f"message {m_index}"))
    return "\n".join(parts)


def _user_sightings(
    content: object, client_tool_names: Mapping[str, str], where: str
) -> Iterator[Sighting]:
    for b_index, block in enumerate(_blocks(content, where)):
        here = f"{where} block {b_index}"
        kind = block["type"]
        if kind == "text":
            for url in extract_urls(_text_of(block, here)):
                yield Sighting(url, Origin.USER_INPUT, None)
        elif kind == "tool_result":
            tool_use_id = block.get("tool_use_id")
            if tool_use_id not in client_tool_names:
                raise ValueError(
                    f"{here}: tool_result for {tool_use_id!r} matches no earlier tool_use"
                )
            name = client_tool_names[tool_use_id]
            for text in _tool_result_texts(block.get("content"), here):
                for url in extract_urls(text):
                    yield Sighting(url, Origin.CLIENT_TOOL_RESULTS, name)
        elif kind == "image":
            continue  # no text to read a URL from
        else:
            raise ValueError(f"{here}: user block type {kind!r} is not modelled")


def _assistant_sightings(
    content: object, client_tool_names: dict[str, str], where: str
) -> Iterator[Sighting]:
    for b_index, block in enumerate(_blocks(content, where)):
        here = f"{where} block {b_index}"
        kind = block["type"]
        if kind == "tool_use":
            tool_id, name = block.get("id"), block.get("name")
            if not isinstance(tool_id, str) or not isinstance(name, str):
                raise ValueError(f"{here}: tool_use needs a string 'id' and 'name'")
            client_tool_names[tool_id] = name
        if kind in _ASSISTANT_OWN_OUTPUT or kind in _IGNORED_SERVER_RESULTS:
            continue
        if kind not in _SOURCE_SERVER_RESULTS:
            raise ValueError(f"{here}: assistant block type {kind!r} is not modelled")
        tool_name = _SOURCE_SERVER_RESULTS[kind]
        for url in _server_result_urls(kind, block.get("content"), here):
            yield Sighting(url, Origin.SERVER_TOOL_RESULTS, tool_name)


def _server_result_urls(kind: str, content: object, where: str) -> list[str]:
    if kind == "web_search_tool_result":
        if isinstance(content, Mapping):  # web_search_tool_result_error
            return []
        if not isinstance(content, list):
            raise ValueError(f"{where}: web_search_tool_result content must be a list or an error")
        return [item["url"] for item in content if isinstance(item, Mapping) and "url" in item]
    # web_fetch_tool_result
    if not isinstance(content, Mapping):
        raise ValueError(f"{where}: web_fetch_tool_result content must be an object")
    if content.get("type") == "web_fetch_tool_result_error":
        return []
    if content.get("type") != "web_fetch_result":
        raise ValueError(f"{where}: unknown web_fetch_tool_result content {content.get('type')!r}")
    urls = [content["url"]]
    source = content.get("content", {}).get("source", {})
    if source.get("type") == "text":
        urls.extend(extract_urls(source.get("data", "")))
    return urls


def _tool_result_texts(content: object, where: str) -> list[str]:
    if content is None:
        return []
    if isinstance(content, str):
        return [content]
    texts = []
    for block in _blocks(content, where):
        if block["type"] == "text":
            texts.append(_text_of(block, where))
        elif block["type"] != "image":
            raise ValueError(f"{where}: tool_result block type {block['type']!r} is not modelled")
    return texts


def _blocks(content: object, where: str) -> list[Mapping]:
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    if not isinstance(content, list):
        raise ValueError(f"{where}: content must be a string or a list of blocks")
    for b_index, block in enumerate(content):
        if not isinstance(block, Mapping) or not isinstance(block.get("type"), str):
            raise ValueError(f"{where} block {b_index}: a block must be an object with a 'type'")
    return content


def _text_of(block: Mapping, where: str) -> str:
    text = block.get("text")
    if not isinstance(text, str):
        raise ValueError(f"{where}: text block has no string 'text'")
    return text
