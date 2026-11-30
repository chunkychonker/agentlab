# Spec: `nightloop digest`, a read-only morning page for the night loop

Status: **v2, approved by the owner on 2026-11-30.** Milestones 14-18 in
`../PLAN.md` build this. m14-17 are open to cycles. m18 is written by the
owner by hand.

v2 narrows v1 (2026-11-27). v1 also covered the status of every repo the
owner has: dirty trees, stale branches, CI, test runs. Existing tools already
do that part well (`devpulse`, `git-muster`, `gitwell`), so v2 drops it.
What no existing tool does is say whether an unattended agent loop is
healthy and what it needs from its owner. That part is kept. The 2026-11-30
decisions entry in `../PLAN.md` records what changed and why.

This file covers layers 1-3 of the engineering protocol (intent, behaviour,
interfaces). It has no implementation.

## 1. Intent

Every morning, one page answers two questions about the night loop. How did
last night go? Will tonight work, and if not, what does the owner need to
do? Every finding comes with the exact command or file to look at.

Each item in the findings table below maps to a real failure that went
unnoticed for one night or more:

- the dirty-`main` preflight abort (2026-10-12..15, four nights)
- the expired OAuth session (2026-10-30..11-01, three nights)
- the launchd job left disabled, where bootstrap alone silently does nothing
- the backlog starved down to filed findings only (2026-10-11)
- fix PRs that sit open because auto-merge only merges its own cycle's PR
  (#93-#96)

**Out of scope.** Each of these is a later, separate decision:
- The status of repos other than the loop's own checkout. Use `devpulse` or
  `git-muster` for that. Neither one is a dependency.
- A model-written summary. v2 makes zero model calls (I4).
- Running anyone's tests.
- Changing anything, including "fix it" actions. The page names the command
  to run, and the owner runs it.
- The wake schedule (`pmset`), the Keychain token, and stale `origin/*`
  refs in the runner.
- nightloop's own run-output format. v1 reads agentlab's runner layout
  (below). Reading nightloop's format waits until the live runner switches
  to nightloop, which is a separate decision.
- More than one loop, and more than one machine.
- An approval loop from the page back into the backlog.

## 2. Behaviour

### Inputs

- A config file, by default `~/.config/nightloop/digest.toml`:

  ```toml
  [loop]
  name          = "agentlab"
  checkout      = "~/agentlab-runner"          # the clone the job runs in
  github        = "chunkychonker/agentlab"
  launchd_label = "com.steeb.agentlab.daily"
  pr_wait_days  = 2
  keep_branches = [                            # stranded work the owner chose to keep
    "cycle/2026-09-05-unshipped-133345-1",
    "cycle/2026-09-16-unshipped-023645-2",
  ]

  [output]
  dir = "~/.local/share/nightloop/digest"
  ```

- Files read from the checkout (the **agentlab runner layout**):
  - `logs/run-<YYYY-MM-DD_HHMMSS>.log`, newest by name
  - `logs/metrics.jsonl`
  - `logs/ALERT-<run_ts>.md`, checked for existence only
  - `.pipeline/pauses`
  - `.pipeline/mode`
  - `BACKLOG.md` in demo mode, or `projects/<name>/PLAN.md` in
    `project:<name>` mode
- Read-only commands (I1): `git`, `gh` and `launchctl`.
- The clock, passed in. The core never calls `datetime.now()`.

**The expected run** is the one whose `run_ts` date is the digest's local
date. The job starts at 02:00, after midnight, and the digest runs later the
same morning.

### Outputs

- `<dir>/YYYY-MM-DD.html` and `<dir>/latest.html`: one page that works
  offline, with no network requests and no external CSS or JS.
- `<dir>/YYYY-MM-DD.json`: the `Digest` the page was rendered from.
- An exit code (see the failure modes below). Findings never change the
  exit code. An ALERT is page content, not a process failure.

### What the page shows, top to bottom

1. **Last night.**
   - the run's date, whether it finished, and `shipped N/M`
   - total cost: the sum of `total_cost_usd` over the `metrics.jsonl` rows
     whose `run_ts` matches
   - the first error line, if there is one
   - a link to the run log and to the ALERT file, if one exists
2. **Tonight.** Whether the job is scheduled, whether the checkout is clean
   enough to pass preflight, and whether there is claimable work.
3. **Waiting on you.** Open PRs, red CI, and unshipped branches.

Each section lists ALERT findings first, then WARN, then INFO. Each finding
is one line, plus a `hint` (the exact command or file) and a link when there
is one.

### Findings (deterministic rules, no model)

| Kind | Severity | Rule | Hint |
|---|---|---|---|
| `PROBE_ERROR` | ALERT | A probe failed. The message holds the argv or file and the last 20 lines of stderr. | the failing command |
| `NO_RUN` | ALERT | There is no run log for the expected date, and that date is not inside a declared pause. | `launchctl print gui/$UID/<label>` |
| `PAUSED` | INFO | The expected date is inside a declared pause. Replaces `NO_RUN` and shows the range and its note. | the `.pipeline/pauses` line |
| `RUN_FAILED` | ALERT | The expected run's log has no `=== done` line, or it contains a line matching a known-failure pattern (expired auth, network unreachable, usage limit, dirty-tree preflight abort). The message is the first such line. | per pattern, e.g. "re-login: `claude setup-token`" |
| `NOTHING_SHIPPED` | WARN | The run finished with `shipped 0/M`. | the ALERT file, and that night's `cycle/*-unshipped-*` branch |
| `JOB_NOT_SCHEDULED` | ALERT, or INFO if today is inside a declared pause | The launchd label is not loaded, or it is `disabled` in launchd's override database. | `launchctl enable` **and** `launchctl bootstrap`, both lines in full |
| `CHECKOUT_DIRTY` | ALERT | The checkout has modified tracked files, so tonight's preflight will abort. Untracked files alone don't count, since preflight moves them aside (PR #30). | `git -C <checkout> status` |
| `QUEUE_EMPTY` | WARN | There is no claimable work for the current mode. In demo mode, every unclaimed `[ ]` BACKLOG item is a filed health or observer finding. In project mode, no milestone is `not-started` or `in-progress`. | the file to edit |
| `CI_FAILING` | ALERT | The latest CI run on the default branch concluded `failure`. | the run URL |
| `PR_WAITING` | WARN | An open PR on the loop's repo is older than `pr_wait_days`. | the PR URL |
| `UNSHIPPED_BRANCH` | INFO | A `cycle/*-unshipped-*` branch exists, local or `origin/*` (nothing is fetched), and it is not in `keep_branches`. Shows its date. | `git push origin --delete <branch>`, shown as text, never run |

### Invariants

- **I1, read-only.** The probes run only these subcommands:
  - git: `status`, `for-each-ref`, `rev-parse`, `log`
  - gh: `run list`, `pr list`, `repo view`
  - launchctl: `list`, `print-disabled`

  Any argv outside these lists raises before it executes. Files are only
  read, and only the ones listed under Inputs. Nothing in the checkout is
  ever written.
- **I2, deterministic.** The same snapshot, config and clock produce
  byte-identical JSON and HTML.
- **I3, provenance.** The page shows when it was generated, which run log
  it read, and when each probe ran.
- **I4, no model.** A run makes zero model calls.

### Failure modes

| Situation | Behaviour | Exit |
|---|---|---|
| The config is missing or invalid | The message names the field. Nothing is probed. | 2 |
| One probe fails (`gh` not authenticated, unreadable file, unsupported mode, timeout) | That section shows `PROBE_ERROR`. The other probes run as normal. The page is written. | 3 (PARTIAL) |
| `.pipeline/pauses` has a malformed line | `PROBE_ERROR` naming the line number. Pauses are treated as empty, so `NO_RUN` can still fire. | 3 |
| Writing the output fails | Raises. Nothing partial is left as `latest.html`: the file is written to a temp path, then renamed. | 1 |
| `git`, `gh` or `launchctl` is not on PATH | The same as a probe failure for the sections it affects, not a crash. | 3 |

### Acceptance criteria

Fixtures are copies of real runner output where one exists. The run logs
from 2026-11-27 (`0/1`) and 2026-11-29 (`1/1`), `metrics.jsonl` rows, and
today's `pauses` file all qualify.

- **A1.** `nightloop digest --dry-run` prints every argv and file path it
  would read. It executes nothing and exits 0.
- **A2.** When the newest run log is two days old and there is no pause,
  the digest yields `NO_RUN`. When a pause covers the expected date, it
  yields `PAUSED` and no ALERT.
- **A3.** A log ending `=== done … (shipped 0/1, …)` with an ALERT file
  yields `NOTHING_SHIPPED` linking that file. A log ending `shipped 1/1`
  renders `1/1` and the cost summed to the cent from the matching
  `run_ts` rows only. Rows from other runs are ignored.
- **A4.** A log containing `OAuth session expired and could not be
  refreshed` yields `RUN_FAILED` with that line and the re-login hint. A
  log with no `=== done` line yields `RUN_FAILED: run did not finish`.
- **A5.** A `print-disabled` fixture listing the label as `disabled` yields
  `JOB_NOT_SCHEDULED` (ALERT) with a hint holding both the `enable` and
  the `bootstrap` lines. The same fixture with today inside a pause yields
  INFO.
- **A6.** A checkout with a modified tracked file yields `CHECKOUT_DIRTY`.
  One with only untracked files yields nothing.
- **A7.** `project:nightloop` mode with every milestone blocked yields
  `QUEUE_EMPTY`. This is today's real `PLAN.md`. A demo-mode BACKLOG whose
  only unclaimed items are filed findings also yields `QUEUE_EMPTY`.
- **A8.** An unshipped branch not in `keep_branches` yields
  `UNSHIPPED_BRANCH`. One that is listed yields nothing.
- **A9.** A fake `gh` reporting a failed latest default-branch run yields
  `CI_FAILING` with that run's URL. An open PR older than `pr_wait_days`
  yields `PR_WAITING`. A younger one yields nothing.
- **A10.** With `gh` failing authentication, the GitHub section shows
  `PROBE_ERROR`, the other sections render normally, the page is written,
  and the exit code is 3.
- **A11.** A recording fake runner shows that no argv outside the I1
  allowlists reaches it anywhere in the test suite. Feeding the guard
  `git fetch` raises.
- **A12.** Rendering the same `Digest` twice gives identical bytes. The
  HTML has no `http(s)://` reference except finding links.

## 3. Interfaces

New package `nightloop/digest/`. The core modules are pure and import
nothing from the edge modules. Each module does one thing.

```python
# values.py: the typed facts (frozen dataclasses and enums only)
class Severity(Enum): ALERT, WARN, INFO
class FindingKind(Enum): PROBE_ERROR, NO_RUN, PAUSED, RUN_FAILED, NOTHING_SHIPPED,
    JOB_NOT_SCHEDULED, CHECKOUT_DIRTY, QUEUE_EMPTY, CI_FAILING, PR_WAITING, UNSHIPPED_BRANCH
class Section(Enum): LAST_NIGHT, TONIGHT, WAITING_ON_YOU
@dataclass(frozen=True) class Finding: kind: FindingKind; severity: Severity; section: Section;
    message: str; hint: str | None; url: str | None
@dataclass(frozen=True) class Pause: start: date; end: date; note: str
@dataclass(frozen=True) class NightRun: run_ts: str; run_date: date; finished: bool;
    shipped: int | None; cycles: int | None; cost_usd: Decimal | None;
    first_error: str | None; alert_file: str | None
@dataclass(frozen=True) class Scheduler: loaded: bool; disabled: bool
@dataclass(frozen=True) class BranchRef: name: str; last_commit: date
@dataclass(frozen=True) class CheckoutState: dirty_tracked: tuple[str, ...]; unshipped: tuple[BranchRef, ...]
class Mode(Enum): DEMO, PROJECT
@dataclass(frozen=True) class WorkQueue: mode: Mode; claimable: int
@dataclass(frozen=True) class CiRun: conclusion: str; url: str; finished: datetime
@dataclass(frozen=True) class OpenPr: number: int; title: str; url: str; opened: datetime
@dataclass(frozen=True) class GitHubState: latest_default_run: CiRun | None; open_prs: tuple[OpenPr, ...]
@dataclass(frozen=True) class ProbeError: probe: str; target: str; stderr_tail: str
@dataclass(frozen=True) class LoopSnapshot: name: str; probed_at: datetime;
    night: NightRun | None | ProbeError;          # None = no run log for the expected date
    pauses: tuple[Pause, ...] | ProbeError; scheduler: Scheduler | ProbeError;
    checkout: CheckoutState | ProbeError; queue: WorkQueue | ProbeError; github: GitHubState | ProbeError
@dataclass(frozen=True) class Digest: generated_at: datetime; snapshot: LoopSnapshot; findings: tuple[Finding, ...]

# config.py: parse and validate the TOML once, at the boundary
@dataclass(frozen=True) class LoopConfig: name: str; checkout: Path; github: str; launchd_label: str;
    pr_wait_days: int; keep_branches: frozenset[str]
@dataclass(frozen=True) class DigestConfig: loop: LoopConfig; output_dir: Path
def load_digest_config(text: str, *, home: Path) -> DigestConfig:
    """Raises ConfigError naming the field on any invalid or missing value."""

# parse_night.py: one run log plus metrics rows -> NightRun (pure)
def parse_night(run_log: str, *, run_ts: str, metrics_lines: Iterable[str], alert_file: str | None) -> NightRun:
    """Raises NightParseError if run_ts is malformed. Unparseable metrics rows are skipped and counted."""

# parse_pauses.py: .pipeline/pauses text -> pauses (pure)
def parse_pauses(text: str) -> tuple[Pause, ...]:
    """Raises PausesFormatError(line_no) on a malformed line."""

# parse_queue.py: mode file plus backlog or plan text -> WorkQueue (pure)
def parse_queue(mode_text: str, queue_text: str) -> WorkQueue:
    """Raises UnsupportedMode for any mode other than demo / project:<name>."""

# parse_launchd.py: launchctl output -> Scheduler (pure)
def parse_launchd(list_out: str, print_disabled_out: str, *, label: str) -> Scheduler: ...

# assess.py: the findings table above (pure)
def assess(snapshot: LoopSnapshot, *, expected_date: date, today: date, now: datetime,
           pr_wait_days: int, keep_branches: frozenset[str], label: str) -> tuple[Finding, ...]: ...

# render.py: Digest -> HTML/JSON (pure, deterministic)
def render_html(digest: Digest) -> str: ...
def render_json(digest: Digest) -> str: ...

# allowlist.py: invariant I1 (pure)
def check_argv(argv: Sequence[str]) -> None:
    """Raises ReadOnlyViolation if argv is outside the git/gh/launchctl allowlists."""

# ports.py: what the core needs from the edge
class CommandRunner(Protocol):
    def run(self, argv: Sequence[str], *, cwd: Path, timeout_s: int) -> CommandResult: ...
class OutputSink(Protocol):
    def write(self, day: date, html: str, json_text: str) -> None:
        """Atomic per file; raises OSError."""

# Edge adapters, one module each:
#   git_probe.py      probe_checkout(checkout, runner) -> CheckoutState | ProbeError   <- owner hand-writes (m18)
#   gh_probe.py       probe_github(repo, runner, now) -> GitHubState | ProbeError
#   launchd_probe.py  probe_scheduler(label, runner) -> Scheduler | ProbeError
#   files_probe.py    read_night / read_pauses / read_queue: file reads -> parser inputs
#   file_sink.py      FileSink(output_dir): OutputSink

# cli/digest_cmd.py: nightloop digest [--config PATH] [--dry-run]
#   exit codes added to cli/exit_codes.py: DIGEST_PARTIAL = 3
```

## Owner decisions (2026-11-30)

The four open questions were resolved as recommended:

1. **Artifact publishing.** m17 starts with a spike on whether a headless
   run can publish the page as a claude.ai Artifact. If it can't, the page
   stays a local file and the existing morning alert (PR #74) links
   `latest.html`. Either outcome is acceptable.
2. **Schedule.** The digest runs at 07:30 local: after the 02:00 night
   run, outside 9am-5pm, and staggered from the night job.
3. **`keep_branches`.** The two branches the owner kept on 2026-11-24 are
   listed (`09-05` MCP resources, `09-16` Cargo.toml scan). Any other
   unshipped branch is reported.
4. **`RUN_FAILED` patterns.** They are a named constant in code, and each
   pattern is pinned by a fixture that holds a real log line. They are not
   in the config.
