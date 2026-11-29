# Repo context files (CLAUDE.md / AGENTS.md): what earns its tokens

- Gloaguen et al., arXiv 2602.11988 (v1 2026-02-12, v3 2026-09-29): context
  files do not generally improve task success and raise inference cost >20% on
  average. Agents follow explicit instructions well; repository overviews did
  not help. Keep non-standard conventions; evaluate before deploying.
- Unverified (snippets only): generated vs developer-written split; benchmark
  sizes. Open the paper before citing.
- Scope caveat: SWE-bench-style Python issue fixing, not this lab's note+example
  work. Treat as a reason to measure, not a verdict.
- Lab angle: `CLAUDE.md` Engineering Protocol duplicates the owner's global file;
  lab-specific rules are few. See [[nightloop-reviewer-benchmark]] for the
  measure-don't-assume stance, and `research/2026-11-29-context-file-audit.md`
  for the audit-tool proposal.
