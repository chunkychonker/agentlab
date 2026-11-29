"""TokenCounter backed by the free ``messages.count_tokens`` endpoint.

The edge adapter. It takes an already-built client, so it never reads a key
and never imports ``anthropic`` itself. The self-test drives it with a fake
client.
"""

from __future__ import annotations

from typing import Any

# Count with the tokenizer of a model the pipeline phases run on.
MODEL = "claude-sonnet-5"


class ApiTokenCounter:
    """Counts tokens with ``client.messages.count_tokens``.

    Call shape verified against ``anthropic`` 2.14.0 on 2026-11-29:
    ``count_tokens(model=..., messages=[...])`` returns an object whose
    ``input_tokens`` is an int.
    """

    def __init__(self, client: Any, model: str = MODEL) -> None:
        self._client = client
        self._model = model

    def count(self, text: str) -> int:
        """Return the input-token count of ``text`` as a single user message.

        The figure includes the few tokens of message framing the API adds.

        Failure modes: any SDK exception (auth, network, rate limit, invalid
        request) propagates unchanged. ``TypeError`` if the response's
        ``input_tokens`` is not an int.
        """
        response = self._client.messages.count_tokens(
            model=self._model,
            messages=[{"role": "user", "content": text}],
        )
        tokens = response.input_tokens
        if not isinstance(tokens, int):
            raise TypeError(f"count_tokens returned input_tokens={tokens!r}, expected int")
        return tokens
