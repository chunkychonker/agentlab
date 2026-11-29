"""Split a Markdown context file into auditable units.

Pure: takes a string, returns values. No filesystem, environment, or clock.

A *unit* is one Markdown list item (with its wrapped continuation lines), one
paragraph, or one fenced code block. Headings are structure, not units, and
blank lines only separate units.

Invariant (checked by the self-test): every line that is not blank and not a
heading belongs to exactly one unit. Inside a fenced code block every line,
blank or ``#``-prefixed, belongs to the fence's unit, because there it is code
and not Markdown structure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_HEADING = re.compile(r"^ {0,3}#{1,6}(\s|$)")
_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_FENCE = re.compile(r"^\s*(```|~~~)")


@dataclass(frozen=True)
class Unit:
    """One auditable chunk of a Markdown file.

    ``first_line``/``last_line`` are 1-based and inclusive. ``text`` is the
    unit's source lines joined with ``"\\n"``, unmodified.
    """

    text: str
    first_line: int
    last_line: int


def is_heading(line: str) -> bool:
    """True if ``line`` is an ATX Markdown heading (``#`` to ``######``)."""
    return bool(_HEADING.match(line))


def split_units(markdown: str) -> list[Unit]:
    """Split ``markdown`` into units, in source order.

    Rules, applied line by line:
      - a fence opener (````` or ``~~~``) starts a unit that runs to the
        matching closing fence, inclusive (or to end of file if unclosed);
      - a heading or a blank line ends the current unit and is not part of any;
      - a list-item line (``-``, ``*``, ``+``, ``1.``, ``1)``) starts a new unit;
      - any other line continues the current unit, or starts a paragraph.

    Never fails: any string is valid Markdown. An empty string gives ``[]``.
    """
    units: list[Unit] = []
    current: list[str] = []
    start = 0
    fence: str | None = None  # the opening marker while inside a fence

    def flush(end_line: int) -> None:
        nonlocal current
        if current:
            units.append(Unit("\n".join(current), start, end_line))
            current = []

    lines = markdown.splitlines()
    for number, line in enumerate(lines, start=1):
        if fence is not None:
            current.append(line)
            if line.strip().startswith(fence):
                fence = None
                flush(number)
            continue

        opener = _FENCE.match(line)
        if opener:
            flush(number - 1)
            fence = opener.group(1)
            start, current = number, [line]
            continue

        if not line.strip() or is_heading(line):
            flush(number - 1)
            continue

        if _LIST_ITEM.match(line) or not current:
            flush(number - 1)
            start, current = number, [line]
        else:
            current.append(line)

    flush(len(lines))
    return units
