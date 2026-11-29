# Context-file audit: measuring what `CLAUDE.md` costs before trimming it

**2026-11-29 · demo mode · backlog item "Trim `CLAUDE.md` to the conventions agents would not otherwise follow"**

Topic choice: the two items above it (cross-model review, held-out tests) are
`[ ]` in `BACKLOG.md` but already have finished research on stranded branches
(`cycle/2026-11-27-unshipped-022347-1`, `cycle/2026-11-28-unshipped-021054-1`).
Re-researching them would repeat the PR #5/#6 mistake. No open PRs.

## Question

What does the evidence say a repo context file should contain, and what is the
smallest tool that lets this lab decide *what to cut from `CLAUDE.md`* with
numbers rather than taste?

## Findings

- **The study.** Gloaguen et al., [*Evaluating AGENTS.md*](https://arxiv.org/abs/2602.11988)
  (arXiv 2602.11988; v1 2026-02-12, latest revision v3 2026-09-29; ICLR 2026 listing).
  Verified from the abstract page today: context files "does not generally
  improve task success rates" and raise inference cost by over 20% on average;
  agents *follow* the instructions in them well; repository overviews did not
  help; the files are "useful for specifying non-standard coding practices."
  Recommendation: omit overviews, keep minimal non-standard requirements,
  evaluate any context file before deploying it.
- **Not verified (only from search snippets, I did not open the full paper):**
  that LLM-generated files lowered success while developer-written ones gave a
  few points of gain, and the AGENTbench size (138 issues / 12 repos). Check the
  HTML version before citing these.
- **Applicability caveat.** The study used SWE-bench-style issue fixing on
  Python repos. This lab's phases write notes and small examples, and review
  notes show the protocol actually being applied. So one paper is a reason to
  *measure*, not proof the trim helps here
  (see `research/2026-08-16-agent-architecture-discourse-vs-agentlab.md`, claim 7
  and its open question, which already proposed a cheap A/B).
- **Local fact.** The repo `CLAUDE.md` Engineering Protocol (sections 1–7) is
  largely the same doctrine as the owner's global `~/.claude/CLAUDE.md`, so a
  phase loads near-duplicate text twice. The lab-specific rules are few: the
  `MODEL` constant example, no drive-by refactors, expand/contract, never `""`
  in place of an error, the §7 reporting format.
- **Constraint.** The pipeline subagents cannot read `~/.claude/CLAUDE.md`
  reliably in every host (and it is the owner's file, out of scope), so the
  tool must work on two files passed as arguments, not on hard-coded paths.

## Build proposal

**Increment:** `examples/context-file-audit/` (name free: not in `examples/`,
no open PR or branch uses it). A stdlib-only Python tool that audits a context
file and reports, per bullet/paragraph, whether it is lab-specific or
duplicated general doctrine, with a token estimate for each. It does **not**
edit `CLAUDE.md`; the actual trim is a separate, human-reviewed change that
uses this report.

### Layer 1 — Intent
Give the trim decision evidence: which lines of a context file are
(a) near-duplicates of another file loaded in the same session, (b) generic
doctrine with no repo-specific anchor, (c) repo-specific. Out of scope: editing
any file, calling any API, judging quality of the advice, A/B-measuring task
success, `nightloop report` integration (mention as a follow-up).

### Layer 2 — Behavioral spec
- Input: path to a target file; optional paths to "also-loaded" files.
- Unit: a Markdown list item (with its wrapped continuation lines) or a
  paragraph; headings are structure, not units.
- Classification, pure and deterministic:
  - `DUPLICATE` if its normalized word-5-gram Jaccard similarity with any unit
    in an also-loaded file is ≥ 0.5 (threshold a named constant).
  - else `REPO_SPECIFIC` if it contains an anchor: a backticked token with `/`
    or `.` or `_` (path/identifier), a `PR #N`, or a `examples/`/`projects/`/
    `.pipeline/` mention.
  - else `GENERIC`.
- Token estimate: `ceil(len(chars)/4)`, labelled an estimate. Optional
  `--count-tokens` uses the free `messages.count_tokens` endpoint through an
  injected client; confirm the call shape in the `claude-api` skill first and
  keep it opt-out for the offline test.
- Output: a table of units with class, estimated tokens, and the line range;
  totals per class and the share of the file that is `GENERIC`+`DUPLICATE`.
  Exit code 0 always (report-only).
- Failure modes: missing/unreadable file → exit 2 with a message naming the
  path; empty file → report of zero units, not an error; non-UTF-8 → exit 2.
  No default substituted for an error.
- Invariants: every non-heading, non-blank line belongs to exactly one unit;
  class totals sum to the file total; same input gives byte-identical output.

### Layer 3 — Interfaces
```python
class UnitClass(Enum): DUPLICATE; REPO_SPECIFIC; GENERIC
@dataclass(frozen=True) class Unit: text: str; first_line: int; last_line: int
@dataclass(frozen=True) class Classified: unit: Unit; cls: UnitClass; est_tokens: int
def split_units(markdown: str) -> list[Unit]
def classify(units: list[Unit], also_loaded: list[Unit]) -> list[Classified]
def render(rows: list[Classified]) -> str
def main(argv: list[str]) -> int   # the only I/O; reads files, prints
```
Files: `units.py` (split), `classify.py` (pure), `render.py`, `audit.py` (CLI),
`test_audit.py`, `README.md`.

### Acceptance criteria (checkable)
1. `split_units` on a fixture with headings, a wrapped bullet, and a paragraph
   returns the expected units with correct line ranges; headings excluded.
2. A bullet copied verbatim into the also-loaded fixture is `DUPLICATE`; a
   lightly reworded one (≥ threshold) too; an unrelated one is not.
3. A bullet naming `` `examples/typed-tool-registry/agent.py` `` is
   `REPO_SPECIFIC`; "Prefer small files with clear names" is `GENERIC`.
4. Class token totals sum to the file total; running twice is byte-identical.
5. Missing path → exit 2, message contains the path; empty file → zero units,
   exit 0.
6. Run against the real `CLAUDE.md` with `~/.claude/CLAUDE.md` replaced by a
   committed fixture copy of the global protocol (do not read the owner's home
   file in tests): README shows the real output, and states the numbers are a
   heuristic, with the study's claim cited as "files raise cost >20%", not as a
   guarantee for this lab.
7. No network and no key for `test_audit.py`; `--count-tokens` is exercised
   only with a fake client.

## Open questions

- Does the heuristic's `GENERIC` bucket match a human's judgment of "would the
  agent do this anyway"? Unvalidated; README should say so.
- Whether the pipeline phases actually load `~/.claude/CLAUDE.md` in the
  `claude -p` runner (affects whether `DUPLICATE` is a real cost). Not checked.
- Whether `nightloop report` exposes per-phase tokens usable for the
  before/after the backlog item asks for; not looked at this cycle.
- Full-paper figures (see "Not verified" above).
