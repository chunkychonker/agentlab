"""Offline self-test for the context-file audit, one test per acceptance criterion.

Stdlib only: no API key, no network, no third-party packages. Runs under
``python3 test_audit.py`` and ``python3 -I test_audit.py`` alike. It never
reads the owner's ``~/.claude/CLAUDE.md``. The global protocol comes from the
committed ``fixtures/global-protocol.md``.
"""

from __future__ import annotations

import io
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # explicit, so isolated mode (-I) can import the core

from audit import run  # noqa: E402
from classify import DUPLICATE_THRESHOLD, UnitClass, classify  # noqa: E402
from render import render  # noqa: E402
from units import Unit, is_heading, split_units  # noqa: E402

REPO_CLAUDE_MD = HERE.parent.parent / "CLAUDE.md"
GLOBAL_FIXTURE = HERE / "fixtures" / "global-protocol.md"
AUDIT = HERE / "audit.py"

SAMPLE = """\
# Title

## Rules

- First bullet that wraps
  onto a second line.
- Second bullet.

A paragraph of prose
over two lines.

```bash
# a comment, not a heading

echo hi
```
1. Numbered item.
"""


def cli(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-I", str(AUDIT), *args],
        capture_output=True,
        text=True,
        env=env,
        cwd=HERE,
        check=False,
    )


def assert_partition(markdown: str) -> None:
    """Every non-blank, non-heading line outside fences is in exactly one unit."""
    units = split_units(markdown)
    owner: dict[int, int] = {}
    for index, unit in enumerate(units):
        for line in range(unit.first_line, unit.last_line + 1):
            assert line not in owner, f"line {line} in two units"
            owner[line] = index
    lines = markdown.splitlines()
    for number, line in enumerate(lines, start=1):
        if line.strip() and not is_heading(line):
            assert number in owner, f"line {number} {line!r} belongs to no unit"
    for unit in units:
        assert unit.text == "\n".join(lines[unit.first_line - 1 : unit.last_line])


def test_ac1_split_units() -> None:
    units = split_units(SAMPLE)
    assert [(u.first_line, u.last_line) for u in units] == [(5, 6), (7, 7), (9, 10), (12, 16), (17, 17)], units
    assert units[0].text == "- First bullet that wraps\n  onto a second line."
    assert units[2].text.startswith("A paragraph")
    assert "# a comment, not a heading" in units[3].text, "a # line inside a fence is code, not a heading"
    assert not any(u.text.startswith("#") for u in units), "headings are not units"
    assert split_units("") == []
    for markdown in (SAMPLE, REPO_CLAUDE_MD.read_text("utf-8"), GLOBAL_FIXTURE.read_text("utf-8")):
        assert_partition(markdown)


def test_ac2_duplicates() -> None:
    also = split_units(
        "- Validate at the boundary, once. Interior code assumes valid input.\n"
        "- Every module must be describable in one sentence containing no and. If you cannot, split it.\n"
    )
    target = split_units(
        "- Validate at the boundary, once. Interior code assumes valid input.\n"
        "- Every module should be describable in one sentence containing no and. If you cannot, split it.\n"
        "- Ship the nightly digest to the team channel before breakfast.\n"
    )
    verbatim, reworded, unrelated = classify(target, also)
    assert verbatim.cls is UnitClass.DUPLICATE and verbatim.similarity == 1.0
    assert reworded.similarity < 1.0, "the reworded bullet must actually differ"
    assert reworded.similarity >= DUPLICATE_THRESHOLD and reworded.cls is UnitClass.DUPLICATE, reworded
    assert unrelated.cls is not UnitClass.DUPLICATE and unrelated.similarity < DUPLICATE_THRESHOLD
    # Nothing also loaded: nothing can be a duplicate.
    assert all(row.cls is not UnitClass.DUPLICATE for row in classify(target, []))


def test_ac3_repo_specific_vs_generic() -> None:
    texts = [
        "- Use the `MODEL` constant (see `examples/typed-tool-registry/agent.py`).",
        "- Prefer small files with clear names.",
        "- Anchored to the repo root, as in PR #94.",
        "- The phase rules live in .pipeline/ next to run.sh.",
        "- Call `run_phase` for every step.",
        "- Never return `\"\"` in place of an error.",
    ]
    rows = classify([Unit(t, i + 1, i + 1) for i, t in enumerate(texts)], [])
    got = [row.cls for row in rows]
    assert got == [
        UnitClass.REPO_SPECIFIC,
        UnitClass.GENERIC,
        UnitClass.REPO_SPECIFIC,
        UnitClass.REPO_SPECIFIC,
        UnitClass.REPO_SPECIFIC,
        UnitClass.GENERIC,  # a backticked span with no / . _ is not an anchor
    ], got


def _totals(report: str) -> dict[str, tuple[int, int]]:
    found = re.findall(r"^  (\w+)\s+(\d+) units\s+(\d+) ~tok", report, flags=re.MULTILINE)
    return {name: (int(units), int(tok)) for name, units, tok in found}


def test_ac4_totals_and_determinism() -> None:
    rows = classify(split_units(REPO_CLAUDE_MD.read_text("utf-8")), split_units(GLOBAL_FIXTURE.read_text("utf-8")))
    totals = _totals(render(rows))
    per_class = [totals[c.value] for c in UnitClass]
    assert sum(u for u, _ in per_class) == totals["total"][0] == len(rows)
    assert sum(t for _, t in per_class) == totals["total"][1] == sum(r.est_tokens for r in rows)
    first = cli(str(REPO_CLAUDE_MD), "--also-loaded", str(GLOBAL_FIXTURE))
    second = cli(str(REPO_CLAUDE_MD), "--also-loaded", str(GLOBAL_FIXTURE))
    assert first.returncode == 0, first.stderr
    assert first.stdout == second.stdout and first.stdout, "same input must give byte-identical output"


def test_ac5_bad_and_empty_inputs() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        missing = Path(tmp) / "nope.md"
        result = cli(str(missing))
        assert result.returncode == 2 and str(missing) in result.stderr, result
        assert result.stdout == "", "no half report on a usage error"

        result = cli(str(REPO_CLAUDE_MD), "--also-loaded", str(missing))
        assert result.returncode == 2 and str(missing) in result.stderr, result

        latin1 = Path(tmp) / "latin1.md"
        latin1.write_bytes("- caf\xe9 rules\n".encode("latin-1"))
        result = cli(str(latin1))
        assert result.returncode == 2 and str(latin1) in result.stderr and "UTF-8" in result.stderr, result

        result = cli(tmp)  # a directory
        assert result.returncode == 2 and tmp in result.stderr, result

        empty = Path(tmp) / "empty.md"
        empty.write_text("")
        result = cli(str(empty))
        assert result.returncode == 0, result.stderr
        assert "(no units" in result.stdout and _totals(result.stdout)["total"] == (0, 0), result.stdout


def test_ac6_real_claude_md_with_fixture() -> None:
    result = cli(str(REPO_CLAUDE_MD), "--also-loaded", str(GLOBAL_FIXTURE))
    assert result.returncode == 0, result.stderr
    assert f"also loaded: {GLOBAL_FIXTURE}\n" in result.stdout, "the fixture, not the home file, is the comparison"
    totals = _totals(result.stdout)
    assert totals["total"][0] > 0
    # The fixture is a copy of the global protocol and the repo file restates
    # it, so some units must match. If this fails, the fixture or the
    # repo file changed enough that the README's numbers are stale.
    assert totals[UnitClass.DUPLICATE.value][0] > 0
    assert "Cut candidates (GENERIC + DUPLICATE)" in result.stdout


class FakeMessages:
    def __init__(self, tokens: Callable[[str], int]) -> None:
        self.calls: list[dict[str, object]] = []
        self._tokens = tokens

    def count_tokens(self, **kwargs: object) -> SimpleNamespace:
        self.calls.append(kwargs)
        messages = kwargs["messages"]
        assert isinstance(messages, list)
        return SimpleNamespace(input_tokens=self._tokens(messages[0]["content"]))


def test_ac7_count_tokens_with_fake_client() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "t.md"
        target.write_text("- Prefer small files with clear names.\n- See `examples/a/b.py`.\n- Also generic advice.\n")
        fake = SimpleNamespace(messages=FakeMessages(lambda text: 1000 + len(text)))
        out, err = io.StringIO(), io.StringIO()
        code = run([str(target), "--count-tokens"], out, err, client_factory=lambda: fake)
        assert code == 0, err.getvalue()

        calls = fake.messages.calls
        assert [c["model"] for c in calls] == ["claude-sonnet-5"] * 2, "one call per non-empty class"
        contents = [c["messages"][0]["content"] for c in calls]  # type: ignore[index]
        assert contents == [
            "- See `examples/a/b.py`.",  # REPO_SPECIFIC
            "- Prefer small files with clear names.\n\n- Also generic advice.",  # GENERIC
        ], contents
        assert all(c["messages"][0]["role"] == "user" for c in calls)  # type: ignore[index]
        report = out.getvalue()
        assert re.search(rf"REPO_SPECIFIC\s+{1000 + len(contents[0])} tok", report), report
        assert re.search(rf"GENERIC\s+{1000 + len(contents[1])} tok", report), report
        assert re.search(r"DUPLICATE\s+- tok", report), "an empty class is shown as '-', not 0"

        # An API failure propagates; no estimate is passed off as a count.
        def boom(text: str) -> int:
            raise ConnectionError("count_tokens down")

        failing = SimpleNamespace(messages=FakeMessages(boom))
        try:
            run([str(target), "--count-tokens"], io.StringIO(), io.StringIO(), client_factory=lambda: failing)
        except ConnectionError:
            pass
        else:
            raise AssertionError("a count_tokens failure must propagate")

        # Real client factory without a key: exit 2 before any output.
        env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
        result = cli(str(target), "--count-tokens", env=env)
        assert result.returncode == 2 and "ANTHROPIC_API_KEY" in result.stderr and result.stdout == "", result


TESTS: list[tuple[str, Callable[[], None]]] = [
    ("AC1 split_units: headings excluded, wrapped bullets and fences kept whole, every line owned once", test_ac1_split_units),
    ("AC2 verbatim and lightly reworded bullets are DUPLICATE; an unrelated one is not", test_ac2_duplicates),
    ("AC3 path/identifier/PR anchors are REPO_SPECIFIC; plain advice is GENERIC", test_ac3_repo_specific_vs_generic),
    ("AC4 class totals sum to the file total; two runs are byte-identical", test_ac4_totals_and_determinism),
    ("AC5 missing, non-UTF-8 or directory path exits 2 naming it; empty file is 0 units, exit 0", test_ac5_bad_and_empty_inputs),
    ("AC6 real CLAUDE.md against the committed global-protocol fixture", test_ac6_real_claude_md_with_fixture),
    ("AC7 --count-tokens: one call per class via a fake client; failures propagate; no key exits 2", test_ac7_count_tokens_with_fake_client),
]


def main() -> int:
    failed = 0
    for name, test in TESTS:
        try:
            test()
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {name}\n     {exc}")
        else:
            print(f"ok  {name}")
    print()
    if failed:
        print(f"{failed} of {len(TESTS)} self-tests failed.")
        return 1
    print(f"All {len(TESTS)} self-tests passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
