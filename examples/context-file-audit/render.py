"""Format classified units as a plain-text report.

Pure: returns a string, prints nothing. Deterministic. Floats are rounded
to fixed precision, and nothing depends on the clock or on dict ordering
beyond ``UnitClass`` declaration order.
"""

from __future__ import annotations

from classify import CHARS_PER_TOKEN, DUPLICATE_THRESHOLD, Classified, UnitClass

PREVIEW_WIDTH = 60
_CUT_CANDIDATES = (UnitClass.GENERIC, UnitClass.DUPLICATE)


def _preview(text: str) -> str:
    first = " ".join(text.split())
    return first if len(first) <= PREVIEW_WIDTH else first[: PREVIEW_WIDTH - 3] + "..."


def _share(part: int, whole: int) -> str:
    return f"{100 * part / whole:5.1f}%" if whole else "  n/a"


def render(rows: list[Classified], api_counts: dict[UnitClass, int] | None = None) -> str:
    """Render the per-unit table, per-class totals and the cut-candidate share.

    ``api_counts``, if given, adds a section with the exact per-class counts
    from ``tokens.count_by_class``. With zero rows the report says so, and
    shares print as ``n/a`` because there is nothing to divide by.
    Never fails.
    """
    out: list[str] = []
    out.append(f"{'lines':<9} {'class':<13} {'~tok':>5} {'sim':>4}  text")
    for row in rows:
        span = f"{row.unit.first_line}-{row.unit.last_line}"
        out.append(
            f"{span:<9} {row.cls.value:<13} {row.est_tokens:>5} {row.similarity:4.2f}  {_preview(row.unit.text)}"
        )
    if not rows:
        out.append("(no units: the file has no text outside headings and blank lines)")

    total = sum(row.est_tokens for row in rows)
    out.append("")
    out.append(
        f"Totals (~tok = ceil(chars/{CHARS_PER_TOKEN}), an estimate; "
        f"DUPLICATE = 5-gram Jaccard >= {DUPLICATE_THRESHOLD} with an also-loaded unit)"
    )
    for cls in UnitClass:
        members = [row for row in rows if row.cls is cls]
        tokens = sum(row.est_tokens for row in members)
        out.append(f"  {cls.value:<13} {len(members):>3} units {tokens:>6} ~tok {_share(tokens, total)}")
    out.append(f"  {'total':<13} {len(rows):>3} units {total:>6} ~tok")

    cut = sum(row.est_tokens for row in rows if row.cls in _CUT_CANDIDATES)
    out.append(f"Cut candidates (GENERIC + DUPLICATE): {cut} ~tok, {_share(cut, total).strip()} of classified text")

    if api_counts is not None:
        out.append("")
        out.append("API token counts per class (messages.count_tokens; each includes message framing)")
        for cls in UnitClass:
            shown = str(api_counts[cls]) if cls in api_counts else "-"
            out.append(f"  {cls.value:<13} {shown:>6} tok")

    return "\n".join(out) + "\n"
