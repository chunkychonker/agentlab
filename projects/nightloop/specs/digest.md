# Spec: `nightloop digest`, a read-only morning page across your repos

Status: **draft, awaiting owner review** (2026-11-27). Milestones 14-18 in
`../PLAN.md` build this. They stay `blocked` until the owner approves this
file, and no cycle may build against it before then.

This file covers layers 1-3 of the engineering protocol (intent, behaviour,
interfaces). It has no implementation.

## 1. Intent

Every morning, one page tells the owner where each of their repos stands
and how last night's agent run went. Then the first ten minutes of the day
go to the right thing.

The nightly loop so far only writes code (research → build → review → PR).
The digest is its first job that only reads. It runs every night, costs
cents, and gives nightloop its second real use besides agentlab.

**Out of scope for this spec.** Each of these is a later, separate decision:
- Changing any monitored repo. That rules out `git fetch`, checkout, stash,
  `gh` writes and filing issues.
- An "approve this, build it tonight" loop from the page back into the
  backlog. The intended next step is GitHub issues with a
  `nightloop:approved` label, but it is not specified here.
- Dependency audits (`npm audit`, `pip-audit`).
- Email or inbox triage, coursework, internship listings.
- Anything that is not a local git checkout. More than one machine.

## 2. Behaviour

### Inputs

- A digest config file, by default `~/.config/nightloop/digest.toml`,
  holding:
  - the repos to watch, each a local path, plus optionally a test command
    to run
  - thresholds: stale-branch days and dirty-tree days
  - the summary model (`haiku`, `sonnet` or `none`)
  - the output directory
  - an optional night-status source, which is agentlab's runner logs
    directory
- The clock, passed in. There are no direct `datetime.now()` calls in the
  core.

### Outputs

- `<output_dir>/YYYY-MM-DD.html` and `<output_dir>/latest.html`: one page
  that works offline (no network requests, no external CSS or JS).
- `<output_dir>/YYYY-MM-DD.json`: the `Digest` the page was rendered from,
  so tests and later tools can read the facts without scraping HTML.
- An exit code (see the failure modes below).

### What the page shows, top to bottom

1. **Last night.** For the most recent run in the night-status source:
   - the date
   - cycles shipped out of cycles run
   - total cost
   - the first error line, if any (auth expired, network unreachable, usage
     limit, dirty main)

   If the source has no run log dated last night, that is an ALERT: "no run
   last night". It covers the silent failures, such as a 3-second abort on
   a dirty main, a disabled launchd job, or a Mac that never woke.
2. **Start here.** An optional model-written paragraph of 3-5 sentences
   that ranks what to look at first. It is gated (invariant I3).
3. **Per repo**, ALERT findings first, then WARN, then INFO. Each finding
   is one line, plus a link when there is one.

### Findings (deterministic rules, no model)

| Kind | Severity | Rule |
|---|---|---|
| `PROBE_ERROR` | ALERT | A probe for this repo failed. The message holds the command and the last 20 lines of stderr. |
| `CI_FAILING` | ALERT | The latest CI run on the default branch concluded `failure`. Links to the run. |
| `TESTS_FAILING` | ALERT | The opt-in test command exited non-zero or timed out. |
| `TESTS_DIRTIED_TREE` | WARN | `git status --porcelain` differed after the test command from before it. |
| `UNCOMMITTED_WORK` | WARN | The tree is dirty and the oldest modified tracked file is more than `dirty_days` old. Gives the file count. |
| `UNPUSHED_COMMITS` | WARN | The current branch is ahead of its upstream by N commits (local refs only, nothing is fetched). |
| `PR_NEEDS_YOU` | WARN | An open PR requests your review, or one of your open PRs has failing checks. |
| `STALE_BRANCH` | INFO | A local branch, not merged into the default branch, whose last commit is more than `stale_branch_days` old. |
| `BEHIND_UPSTREAM` | INFO | The current branch is behind its upstream, as of the last fetch. The fetch age is shown. |

### Invariants

- **I1, read-only.** The git probe runs only these read-only subcommands:
  `status`, `for-each-ref`, `rev-list`, `log`, `rev-parse`, `config --get`,
  `merge-base`. The GitHub probe runs only `gh run list`, `gh pr list`,
  `gh pr view` and `gh repo view`.
  - Any argv outside these lists raises before it executes.
  - The opt-in test command is the one exception. It runs with cwd set to
    the repo, under a timeout, and I1 is enforced by detecting changes
    (`TESTS_DIRTIED_TREE`), not by preventing them.
- **I2, deterministic.** The same snapshots, config and clock produce
  byte-identical JSON and HTML.
- **I3, the summary adds no facts.**
  - Every repo name the summary mentions must be a configured repo.
  - Every finding kind it mentions must be present in the digest.
  - A summary that breaks either rule is dropped, and the page says
    "summary withheld: <reason>". This is a mechanical check, not an
    instruction to the model.
- **I4, provenance.** The page shows when it was generated and, for each
  repo, when it was probed and how old its last fetch is (`FETCH_HEAD`
  mtime, or "never fetched").
- **I5, cost.** With `summary_model = "none"` a run makes zero model calls.
  Otherwise it makes exactly one.

### Failure modes

| Situation | Behaviour | Exit |
|---|---|---|
| The config is missing or invalid | The message names the field. Nothing is probed. | 2 |
| One repo's probe fails (missing path, not a git repo, `gh` not authenticated, timeout) | That repo shows `PROBE_ERROR`. The other repos are probed and rendered as normal. The page is written. | 3 (PARTIAL) |
| The summary call fails, hits a usage limit, or fails I3 | The page is written without the summary, with the reason shown. | 0 |
| Writing the output fails | Raises. Nothing partial is left as `latest.html`: the file is written to a temp path, then renamed. | 1 |
| `git` or `gh` is not on PATH | The same as a probe failure for every repo it affects, not a crash. | 3 |

### Acceptance criteria

- **A1.** `nightloop digest --dry-run` prints the repos, each probe's argv
  and whether a model would be called. It executes nothing and exits 0.
- **A2.** A fixture repo with a tracked file modified more than `dirty_days`
  ago yields exactly one `UNCOMMITTED_WORK` finding with the right count.
  The same edit made today yields none.
- **A3.** An unmerged branch older than `stale_branch_days` yields
  `STALE_BRANCH`. A merged one, or a young one, yields none.
- **A4.** A fake `gh` that reports a failed latest run on the default
  branch yields `CI_FAILING` with that run's URL.
- **A5.** A missing repo path yields `PROBE_ERROR` for that repo, normal
  findings for the others, a written page and exit 3.
- **A6.** A recording fake runner shows that across the whole test suite no
  argv outside the I1 allowlists reaches it. A test that feeds the guard a
  disallowed argv (`git fetch`) gets a raise.
- **A7.** A test command that creates a file in the tree yields
  `TESTS_DIRTIED_TREE`.
- **A8.** A runner logs directory whose newest run log is two days old
  yields the "no run last night" ALERT. A run log ending in
  `shipped 1 of 1` with a total cost of $5.40 in the metrics renders both
  numbers.
- **A9.** A summary that names an unconfigured repo, or a finding kind the
  digest doesn't contain, is withheld with its reason shown on the page.
- **A10.** Rendering the same `Digest` twice gives identical bytes. The
  HTML contains no `http(s)://` reference except finding links.
- **A11.** With `summary_model = "none"`, the fake model runner records
  zero calls.

## 3. Interfaces

New package `nightloop/digest/`. The core modules are pure and import
nothing from the edge modules. Each module does one thing.

```python
# values.py: the typed facts (frozen dataclasses and enums only)
class Severity(Enum): ALERT, WARN, INFO
class FindingKind(Enum): PROBE_ERROR, CI_FAILING, TESTS_FAILING, TESTS_DIRTIED_TREE,
    UNCOMMITTED_WORK, UNPUSHED_COMMITS, PR_NEEDS_YOU, STALE_BRANCH, BEHIND_UPSTREAM
@dataclass(frozen=True) class Finding: repo: str; kind: FindingKind; severity: Severity; message: str; url: str | None
@dataclass(frozen=True) class BranchInfo: name: str; last_commit: datetime; merged_into_default: bool
@dataclass(frozen=True) class GitState: default_branch: str; current_branch: str; ahead: int; behind: int;
    dirty_paths: tuple[str, ...]; oldest_dirty_mtime: datetime | None; branches: tuple[BranchInfo, ...];
    last_fetch: datetime | None
@dataclass(frozen=True) class CiRun: conclusion: str; url: str; finished: datetime
@dataclass(frozen=True) class PullRequest: number: int; title: str; url: str; needs_review_from_owner: bool; owner_pr_failing: bool
@dataclass(frozen=True) class GitHubState: latest_default_run: CiRun | None; prs: tuple[PullRequest, ...]
@dataclass(frozen=True) class TestOutcome: exit_code: int | None; timed_out: bool; dirtied_tree: bool
@dataclass(frozen=True) class ProbeError: probe: str; argv: tuple[str, ...]; stderr_tail: str
@dataclass(frozen=True) class RepoSnapshot: name: str; probed_at: datetime;
    git: GitState | ProbeError; github: GitHubState | ProbeError | None; tests: TestOutcome | None
@dataclass(frozen=True) class NightStatus: run_date: date | None; shipped: int | None; cycles: int | None;
    cost_usd: float | None; first_error: str | None
@dataclass(frozen=True) class Summary: text: str
@dataclass(frozen=True) class SummaryWithheld: reason: str
@dataclass(frozen=True) class Digest: generated_at: datetime; night: NightStatus | None;
    findings: tuple[Finding, ...]; repos: tuple[RepoSnapshot, ...]; summary: Summary | SummaryWithheld | None

# config.py: parse and validate the TOML once, at the boundary
@dataclass(frozen=True) class RepoConfig: name: str; path: Path; test_command: tuple[str, ...] | None; test_timeout_s: int
@dataclass(frozen=True) class DigestConfig: repos: tuple[RepoConfig, ...]; stale_branch_days: int; dirty_days: int;
    summary_model: SummaryModel; output_dir: Path; night_status_dir: Path | None
def load_digest_config(text: str, *, home: Path) -> DigestConfig:
    """Raises ConfigError naming the field on any invalid or missing value."""

# assess.py: the rules table above (pure)
def assess(snapshot: RepoSnapshot, *, stale_branch_days: int, dirty_days: int, now: datetime) -> tuple[Finding, ...]: ...

# night_status.py: parse agentlab runner output (pure, takes the text)
def parse_night_status(run_log: str | None, metrics_lines: Iterable[str], *, today: date) -> tuple[NightStatus, tuple[Finding, ...]]: ...

# summary_gate.py: invariant I3 (pure)
def gate_summary(text: str, digest: Digest) -> Summary | SummaryWithheld: ...

# render.py: Digest -> HTML/JSON (pure, deterministic)
def render_html(digest: Digest) -> str: ...
def render_json(digest: Digest) -> str: ...

# allowlist.py: invariant I1 (pure)
def check_argv(argv: Sequence[str]) -> None:
    """Raises ReadOnlyViolation if argv is outside the git/gh allowlists."""

# ports.py: what the core needs from the edge
class CommandRunner(Protocol):
    def run(self, argv: Sequence[str], *, cwd: Path, timeout_s: int) -> CommandResult: ...
class SummaryModelPort(Protocol):
    def summarize(self, findings_json: str) -> str:
        """Raises SummaryUnavailable (incl. usage limit)."""
class OutputSink(Protocol):
    def write(self, day: date, html: str, json_text: str) -> None:
        """Atomic per file; raises OSError."""

# Edge adapters, one module each:
#   git_probe.py      probe_git(repo, runner, now) -> GitState | ProbeError       <- owner hand-writes (m18)
#   gh_probe.py       probe_github(repo, runner) -> GitHubState | ProbeError
#   test_probe.py     run_tests(repo, runner) -> TestOutcome
#   claude_summary.py ClaudeSummary(model): SummaryModelPort    (claude -p, no tools)
#   file_sink.py      FileSink(output_dir): OutputSink

# cli/digest_cmd.py: nightloop digest [--config PATH] [--dry-run] [--no-summary]
#   exit codes added to cli/exit_codes.py: DIGEST_PARTIAL = 3
```

## Open questions for the owner

1. **Can a headless `claude -p` run publish the page as a claude.ai
   Artifact?** This is unverified. Milestone 17 starts with a spike that
   answers it. If it can't, the page stays a local file and a macOS
   notification links `latest.html`.
2. **Which repos go in v1?** Suggested: `~/Projects/sidequest`,
   `~/finance-portal`, `~/Projects/tashantec`, `~/agentlab`.
3. **Test commands are opt-in per repo, and they run real code at night.**
   Turn them on only for repos whose tests don't touch the network or
   paid APIs.
