"""Exact token counts per class, through a counter the caller injects.

The core declares ``TokenCounter``; the edge (``api_counter.py``) implements it
with the Messages API. Nothing here imports a network library or reads the
environment.
"""

from __future__ import annotations

from typing import Protocol

from classify import Classified, UnitClass


class TokenCounter(Protocol):
    def count(self, text: str) -> int:
        """Return the input-token count of ``text`` sent as one user message.

        Failure modes are the implementation's: it must raise, never return a
        placeholder number.
        """
        ...


def count_by_class(rows: list[Classified], counter: TokenCounter) -> dict[UnitClass, int]:
    """Count each class's units as one text, joined by blank lines.

    Makes one ``counter.count`` call per class that has at least one unit, in
    ``UnitClass`` declaration order. Classes with no units are absent from the
    result, not mapped to 0: there was nothing to count.

    Failure modes: any exception from ``counter.count`` propagates unchanged.
    Counts already made are discarded. There is no partial result.
    """
    result: dict[UnitClass, int] = {}
    for cls in UnitClass:
        texts = [row.unit.text for row in rows if row.cls is cls]
        if texts:
            result[cls] = counter.count("\n\n".join(texts))
    return result
