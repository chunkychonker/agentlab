# Context-file audit: what `CLAUDE.md` costs, unit by unit (stdlib only)

Every pipeline phase loads this repo's `CLAUDE.md`. The backlog item "Trim
`CLAUDE.md` to the conventions agents would not otherwise follow" asks what can
be cut. This tool answers that with numbers instead of taste. It splits a
context file into units (list items, paragraphs, code fences) and puts each
unit in one of three classes:

| Class | Rule |
|-------|------|
| `DUPLICATE` | word-5-gram Jaccard similarity ≥ 0.5 with some unit of a file passed with `--also-loaded` (a file the same session also loads) |
| `REPO_SPECIFIC` | not a duplicate, and has an anchor: a backticked span containing `/`, `.` or `_`, a `PR #N`, or a mention of `examples/`, `projects/` or `.pipeline/` |
| `GENERIC` | everything else: advice with no repo-specific anchor |

For each unit it gives an estimated token cost, `ceil(chars/4)`. With
`--count-tokens` it also gives exact per-class counts from the free
`messages.count_tokens` endpoint. It only reports and never edits a file. The
trim is a separate change that a human reviews, using this report.

From the research note:
[`research/2026-11-29-context-file-audit.md`](../../research/2026-11-29-context-file-audit.md).
The motivating study is Gloaguen et al.,
[*Evaluating AGENTS.md*](https://arxiv.org/abs/2602.11988). It found that
context files raise inference cost by over 20% on average and do not generally
improve task success. It also found they are useful for non-standard,
repo-specific practices. That study used SWE-bench-style issue fixing on
Python repos. It is a reason to measure this lab, not a guarantee that a trim
helps here.

## What's here

| File | One job |
|------|---------|
| `units.py` | Splits Markdown into `Unit`s with 1-based line ranges. Pure. |
| `classify.py` | Assigns each unit a `UnitClass` and an estimated token cost. Pure and deterministic. |
| `tokens.py` | Declares the `TokenCounter` interface and counts each class with one call. Takes the counter as an argument. |
| `api_counter.py` | `TokenCounter` backed by `client.messages.count_tokens`. The client is passed in, so this file never reads a key. |
| `render.py` | Builds the plain-text report. Pure. |
| `audit.py` | CLI shell. It reads files, reads `ANTHROPIC_API_KEY` (only with `--count-tokens`), prints, and sets the exit code. |
| `fixtures/global-protocol.md` | A committed copy of the "Engineering Protocol" section of the owner's global `~/.claude/CLAUDE.md`, taken 2026-11-29. The tests use this copy and never read the home file. |
| `test_audit.py` | Offline self-test, one test per acceptance criterion (AC1–AC7). |

## Spec (layers 1–3, from the research note)

- **Intent.** Show which lines of a context file are (a) near-duplicates of
  another file loaded in the same session, (b) generic doctrine with no repo
  anchor, or (c) repo-specific. Out of scope: editing any file, judging whether
  the advice is good, A/B-measuring task success, and `nightloop report`
  integration (a follow-up).
- **Units.** A unit is a list item plus its wrapped continuation lines, a
  paragraph, or a fenced code block. Inside a fence, `#` lines are code, not
  headings. Headings and blank lines are structure and belong to no unit.
  Invariant: every other line belongs to exactly one unit.
- **Interfaces.** `split_units(markdown) -> list[Unit]`,
  `classify(units, also_loaded) -> list[Classified]`,
  `count_by_class(rows, counter) -> dict[UnitClass, int]`,
  `render(rows, api_counts=None) -> str`, and
  `run(argv, stdout, stderr, client_factory) -> int` (`main` wraps it).
- **Exit codes.** `0` means the report was printed, always, whatever the
  classes. `2` means bad usage, a target or `--also-loaded` path that is
  missing, unreadable, a directory, or not UTF-8 (the message names the path),
  or `--count-tokens` without a key or without the SDK. All inputs are read
  before any output is written, so an error never leaves half a report. An
  empty file is a report of zero units with exit 0. An error from the
  `count_tokens` API propagates as a traceback with exit 1. It never falls
  back to the estimate.

## Run the self-test (no API key, no network, no dependencies)

```bash
cd examples/context-file-audit
python3 test_audit.py
```

Expected output:

```
ok  AC1 split_units: headings excluded, wrapped bullets and fences kept whole, every line owned once
ok  AC2 verbatim and lightly reworded bullets are DUPLICATE; an unrelated one is not
ok  AC3 path/identifier/PR anchors are REPO_SPECIFIC; plain advice is GENERIC
ok  AC4 class totals sum to the file total; two runs are byte-identical
ok  AC5 missing, non-UTF-8 or directory path exits 2 naming it; empty file is 0 units, exit 0
ok  AC6 real CLAUDE.md against the committed global-protocol fixture
ok  AC7 --count-tokens: one call per class via a fake client; failures propagate; no key exits 2

All 7 self-tests passed.
```

`python3 -I test_audit.py` (isolated mode) gives the same output. AC7 checks
`--count-tokens` against a fake client only: one call per non-empty class,
`model` set, and the text sent as one `user` message. A failure from the
client propagates, and with no key the run exits 2.

## Audit this lab's `CLAUDE.md`

```bash
cd examples/context-file-audit
python3 audit.py ../../CLAUDE.md --also-loaded fixtures/global-protocol.md
```

Output on 2026-11-29, before any trim:

```
target: ../../CLAUDE.md
also loaded: fixtures/global-protocol.md

lines     class          ~tok  sim  text
3-3       GENERIC          20 0.00  Guidance for Claude Code (and the pipeline's subagents) w...
7-11      REPO_SPECIFIC    98 0.00  `agentlab` is a portfolio of AI-agent engineering — codin...
15-16     GENERIC          36 0.00  These rules govern all code work in this repo. The pipeli...
20-20     GENERIC          14 0.21  Work down these layers — do not skip to implementation:
22-22     GENERIC          20 0.45  1. **Intent** — one sentence: the problem, and what is ex...
23-24     DUPLICATE        33 1.00  2. **Behavioral spec** — inputs, outputs, invariants, fai...
25-25     DUPLICATE        19 1.00  3. **Interfaces** — type signatures / function stubs / sc...
26-26     DUPLICATE         6 1.00  4. **Implementation.**
27-27     GENERIC          19 0.36  5. **Tests** — written against the layer-2 criteria, not ...
29-32     GENERIC          73 0.17  For anything larger than a single-function change, write ...
36-38     DUPLICATE        49 0.50  - Every module must be describable in one sentence contai...
39-39     DUPLICATE        17 1.00  - Prefer more small files with clear names over fewer lar...
43-43     DUPLICATE        18 1.00  - Export the minimum. Everything not part of the contract...
44-45     DUPLICATE        30 1.00  - Prefer narrow, explicit function signatures over wide c...
46-47     REPO_SPECIFIC    37 0.12  - Magic values are coupling-by-meaning. Use named constan...
51-53     GENERIC          52 0.41  - Core logic never imports I/O. Model APIs, filesystem, n...
54-55     GENERIC          36 0.41  - No I/O, env-var reads, or global state access inside bu...
59-60     DUPLICATE        32 1.00  - Make illegal states unrepresentable. Prefer a type that...
61-61     DUPLICATE        17 1.00  - Validate at the boundary, once. Interior code assumes v...
62-63     DUPLICATE        40 0.67  - Fail fast and loudly. Never swallow an exception to kee...
64-64     GENERIC          19 0.05  - Every function that can fail states its failure modes i...
68-69     DUPLICATE        31 0.50  - One intent per change. No drive-by refactors bundled wi...
70-71     DUPLICATE        39 1.00  - Any change with an existing consumer follows expand/con...
72-72     DUPLICATE        15 1.00  - Do not delete or rewrite code you do not understand. Ask.
73-73     GENERIC          18 0.00  - Pin dependencies enough to run. Never hardcode secrets ...
77-77     DUPLICATE        20 1.00  - Tests assert acceptance criteria from the spec, not imp...
78-78     DUPLICATE        16 1.00  - Every bug fix starts with a failing test that reproduce...
79-80     DUPLICATE        26 0.53  - Never write a test that passes trivially or asserts onl...
84-86     GENERIC          53 0.13  End substantive changes with: what changed and why (two o...

Totals (~tok = ceil(chars/4), an estimate; DUPLICATE = 5-gram Jaccard >= 0.5 with an also-loaded unit)
  DUPLICATE      16 units    408 ~tok  45.2%
  REPO_SPECIFIC   2 units    135 ~tok  15.0%
  GENERIC        11 units    360 ~tok  39.9%
  total          29 units    903 ~tok
Cut candidates (GENERIC + DUPLICATE): 768 ~tok, 85.0% of classified text
```

`sim` is the unit's best similarity against the also-loaded file, so a unit
that just missed being `DUPLICATE` (lines 22, 51–55) is visible. Headings are
not counted, so the total covers only the classified text, not the whole file.

### Reading this before trimming

- **About 900 tokens is small.** At 45% duplicate, a full trim saves roughly
  400 estimated tokens per phase load. The study's ">20% cost" figure concerns
  whole context files on another benchmark. It does not predict this saving.
  The backlog item's before/after `nightloop report` check is the real
  measurement.
- **The research note's list of "lab-specific" rules does not hold up as
  written.** The note calls expand/contract (70–71), no drive-by refactors
  (68–69) and "never `""` in place of an error" (62–63) lab-specific. They are
  near-verbatim in the global file, so here they show as `DUPLICATE`. The rule
  checks for `DUPLICATE` first. A duplicated bullet that carries one
  lab-specific clause (62–63's `""`) is therefore still reported `DUPLICATE`.
  A trim should keep that clause, not the whole bullet.
- **`GENERIC` is not "the agent would do this anyway".** It only means no
  path, identifier or PR anchor appears in the text. Whether these buckets
  match human judgment has not been checked.
- **`DUPLICATE` is only a real cost if both files load.** This audit doesn't
  check whether the `claude -p` phases in `.pipeline/run.sh` actually load
  `~/.claude/CLAUDE.md`. If they don't, the duplicates are the only copy the
  phase sees.

## Exact counts (optional, needs a key)

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...   # count_tokens is free but authenticated
python3 audit.py ../../CLAUDE.md --also-loaded fixtures/global-protocol.md --count-tokens
```

This adds a section with one `count_tokens` call per non-empty class, using
the `claude-sonnet-5` tokenizer (`MODEL` in `api_counter.py`). Each figure
includes a few tokens of message framing. The call shape was checked against
`anthropic` 2.14.0. With a bad key, the 401 `AuthenticationError` propagates
with exit 1, as designed. A live run with a valid key was not made for this
README, so no real counts are shown here.

## Known limits

- The token estimate is chars/4, which is rough. Use `--count-tokens` for
  real counts.
- Jaccard similarity penalizes length differences. A repo bullet that restates
  a global bullet and then adds a sentence can fall under 0.5 even though the
  first half is a copy (line 36–38 scored exactly 0.50).
- All `--also-loaded` files are pooled, so the report does not say which file
  a duplicate came from.
- The fixture is a snapshot. When the global file changes, re-copy it and the
  numbers above change too.
- Two Markdown details are deliberately simple. A list item and a paragraph
  without a blank line between them merge into one unit. Indented (non-fenced)
  code blocks are treated as paragraphs.
