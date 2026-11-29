"""Classify context-file units as duplicated, repo-specific, or generic.

Pure and deterministic: no I/O, no randomness, no clock. Same input, same
output.

The classes are a heuristic about *text*. They do not judge whether a rule is
good advice or whether an agent would follow it without being told.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from enum import Enum

from units import Unit

# A unit is DUPLICATE when its word-5-gram Jaccard similarity with some unit of
# an also-loaded file reaches this value.
DUPLICATE_THRESHOLD = 0.5
SHINGLE_SIZE = 5
# Estimated tokens per character. This is a rough rule of thumb for English
# prose, not a tokenizer. Use --count-tokens for real counts.
CHARS_PER_TOKEN = 4

_LIST_MARKER = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_WORD = re.compile(r"[a-z0-9]+")
_BACKTICK_SPAN = re.compile(r"`([^`\n]+)`")
_PR_REF = re.compile(r"\bPR #\d+")
_REPO_DIR = re.compile(r"(?:^|[\s`(\[])(?:examples|projects|\.pipeline)/")


class UnitClass(Enum):
    DUPLICATE = "DUPLICATE"
    REPO_SPECIFIC = "REPO_SPECIFIC"
    GENERIC = "GENERIC"


@dataclass(frozen=True)
class Classified:
    """A unit, its class, its estimated token cost, and its best similarity.

    ``similarity`` is the highest Jaccard score against any also-loaded unit
    (0.0 when nothing was also loaded). It is shown in the report so a reader
    can see how close a non-DUPLICATE unit came.
    """

    unit: Unit
    cls: UnitClass
    est_tokens: int
    similarity: float


def estimate_tokens(text: str) -> int:
    """``ceil(len(text) / CHARS_PER_TOKEN)``. An estimate, labelled as one."""
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def _shingles(text: str) -> frozenset[tuple[str, ...]]:
    """Normalized word-n-grams of ``text``.

    Lowercased alphanumeric words, list marker removed. A unit shorter than
    ``SHINGLE_SIZE`` words becomes a single shingle of all its words, so two
    identical short bullets still match. A unit with no words has no shingles.
    """
    lines = text.splitlines()
    if lines:
        lines[0] = _LIST_MARKER.sub("", lines[0], count=1)
    words = _WORD.findall(" ".join(lines).lower())
    if not words:
        return frozenset()
    if len(words) < SHINGLE_SIZE:
        return frozenset({tuple(words)})
    return frozenset(tuple(words[i : i + SHINGLE_SIZE]) for i in range(len(words) - SHINGLE_SIZE + 1))


def _jaccard(a: frozenset[tuple[str, ...]], b: frozenset[tuple[str, ...]]) -> float:
    union = a | b
    return len(a & b) / len(union) if union else 0.0


def has_repo_anchor(text: str) -> bool:
    """True if ``text`` names something that only exists in a particular repo.

    Anchors: a backticked span containing ``/``, ``.`` or ``_`` (a path or an
    identifier), a ``PR #N`` reference, or a mention of ``examples/``,
    ``projects/`` or ``.pipeline/``.
    """
    if any(set(span) & {"/", ".", "_"} for span in _BACKTICK_SPAN.findall(text)):
        return True
    return bool(_PR_REF.search(text) or _REPO_DIR.search(text))


def classify(units: list[Unit], also_loaded: list[Unit]) -> list[Classified]:
    """Classify each of ``units`` against the pooled ``also_loaded`` units.

    Order of tests: DUPLICATE (similarity >= DUPLICATE_THRESHOLD) first, then
    REPO_SPECIFIC (has_repo_anchor), else GENERIC. Output order matches input.
    Never fails.
    """
    others = [_shingles(u.text) for u in also_loaded]
    rows: list[Classified] = []
    for unit in units:
        mine = _shingles(unit.text)
        best = max((_jaccard(mine, other) for other in others), default=0.0)
        if best >= DUPLICATE_THRESHOLD:
            cls = UnitClass.DUPLICATE
        elif has_repo_anchor(unit.text):
            cls = UnitClass.REPO_SPECIFIC
        else:
            cls = UnitClass.GENERIC
        rows.append(Classified(unit, cls, estimate_tokens(unit.text), best))
    return rows
