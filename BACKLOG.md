# Backlog

The researcher pulls the top unclaimed item each cycle. Keep items small enough
to research and build in a single day. Newest ideas at the bottom; the pipeline
works top-down. Mark `[researching]`, `[building]`, `[done <PR#>]` as it moves.

## Coding agents
- [done #17] Eval harness for the reviewer agent: fixture-based regression tests (known-bug
  increment + assert-on-verdict runner), seeded with the self-reference and
  subdirectory-link regex bugs caught in review on 2026-08-07 — proves the
  reviewer still catches bugs it's already caught once, after any prompt change
  (marked done 2026-08-09: merged to main per `git log`, backlog entry was stale)
- [done #1] Minimal agent loop from scratch (Anthropic SDK): one tool, manual tool-use loop
- [done #2] Multi-tool agent with a typed tool registry
- [done #4] Subagent delegation: an orchestrator that fans out to specialist agents
- [done #32] Streaming the hand-written tool loop: the same one-tool loop as
  `examples/minimal-agent-loop/`, but with `client.messages.stream()`, where a
  tool's input arrives as `input_json_delta` fragments that must be accumulated
  before the tool can be called at all. Increment: a pure event accumulator
  (event sequence in → assembled `tool_use` blocks out) under a thin streaming
  shell, tested offline by replaying a recorded event sequence — same
  inject-a-fake-client trick the loop example already uses, no key needed.
  Confirm the current event names against the `claude-api` skill first.
- [done #37] Parallel specialist execution in the orchestrator. `examples/orchestrator-subagents/`
  runs its `run_specialist` calls strictly one after another and its README names
  concurrent fan-out the "natural next increment". Increment: dispatch the
  independent subtasks of a `Plan` at once (`concurrent.futures.ThreadPoolExecutor`,
  or `asyncio.gather` if the shell goes async), with `plan_task` and `synthesize`
  unchanged and results reassembled in plan order rather than completion order.
  Test offline in the style of `examples/orchestrator-subagents/test_agent.py`: a
  fake client that blocks on a latch so the test can assert the specialist calls
  overlap, plus a second assertion that the synthesised answer does not depend on
  which finished first. No key for the test. Worth a README note on the
  `[[prompt-caching]]` cache-killer that parallel calls sharing a prefix each pay
  the full cache write.
- [done #38] `thinking` blocks in the streaming accumulator. `examples/streaming-tool-loop/`
  lists them as explicitly out of scope: `accumulate()` raises on a
  `content_block_start` for a `thinking` block instead of assembling it. But a
  tool loop with extended thinking on must echo those blocks back verbatim,
  signature included, or the next turn is a 400. Increment: extend the pure
  accumulator to build `thinking` blocks from their delta + signature-delta
  events alongside `text` and `tool_use`, keep them in `content` in wire shape,
  and leave the loud-failure contract intact for genuinely malformed sequences.
  Test offline by replaying a recorded thinking+tool_use event list through
  `accumulate()` — the same trick `examples/streaming-tool-loop/test_agent.py`
  already uses, no key. Confirm the delta event names against the `claude-api`
  skill first, as the #32 item did for the base events.
- [done #46] `strict: true` tool schemas as prevention rather than cure.
  `knowledge/tool-failure-taxonomy.md` records strict schema-constrained sampling
  as removing "one whole error class", and both `examples/typed-tool-registry/`
  and `examples/tool-error-policy/` push it out of scope. Increment: a
  typed-tool-registry-shaped example whose tool schemas set the strict flag,
  showing the model can no longer emit an input that fails Pydantic validation —
  the `.call(...)` `ValueError` path `test_agent.py` exercises becomes
  unreachable from the model side. Offline part: assert the emitted schema
  carries the strict marker and is otherwise well-formed (pure, no key, like the
  existing schema-shape checks). Live part: one cheap run contrasting a strict
  and a non-strict registry on an input the loose one fumbles. Confirm the exact
  field and beta-header name against the `claude-api` skill before building; do
  not guess it.
- [done #57] Token-budget guard for the hand-written loop. Nothing in the lab stops a
  tool loop before it gets expensive: `examples/minimal-agent-loop/` runs until
  `end_turn`, however long the history grows. Increment: call the token-counting
  endpoint on the pending request before each turn and stop with a typed
  `BudgetExceeded` result (turn number, counted tokens, limit) instead of
  sending it. The decision — continue, or stop and why — is a pure function of
  (counted tokens, limit, turn) under a thin I/O shell. Offline test with an
  injected fake client whose counts climb past the limit, asserting the loop
  stops on the right turn and never sends the over-budget request. Confirm the
  endpoint name and response shape against the `claude-api` skill first.
- [done #58] The minimal agent loop again, on the Claude Agent SDK. Every agent in the
  lab is a hand-written `messages.create` loop. Increment: rebuild
  `examples/minimal-agent-loop/`'s one-tool agent on the Agent SDK (custom tool
  served in-process), and write the README as a side-by-side: what the SDK now
  owns (the loop, tool dispatch, permissions) and what it hides. Offline test
  calls the custom tool function directly; the end-to-end run is billed and
  opted out of the transcript sweep, the way `examples/mcp-connect-claude-code/`
  is. Confirm the package name and tool-registration API against the
  `claude-api` skill — do not guess either.

## Skills
- [done #7] Anatomy of a skill: a minimal model-invoked skill with a clear trigger
- [done #5, #10] A skill that shells out to a local script (like the recruiting scanner pattern)
- [done #6, #11] Packaging a skill with reference files the model loads on demand
- [done #33] Verify the `${CLAUDE_SKILL_DIR}` + `allowed-tools` no-permission-prompt claim
  against the real Claude Code host. `knowledge/agent-skills.md` records it as
  documented but carrying a still-open bug report, "worth verifying live before
  relying on it", and `examples/skill-script-execution/` bundles exactly such a
  script. Increment: a scripted end-to-end run in the style of
  `examples/mcp-connect-claude-code/run_e2e.sh` — install the skill, invoke the
  CLI, assert on the `stream-json` transcript whether the bundled script ran
  unprompted — then correct the knowledge note with whatever actually happened.
  Costs one small billed run; state that in the README like that example does.
- [done #50] Agent Skills through the raw Messages API, not Claude Code. Every
  `examples/skill-*` example so far is Claude Code's filesystem-based Skills
  (`~/.claude/skills/`); Anthropic also ships an API-hosted surface — upload a
  Skill via `/v1/skills`, reference it in a `messages.create()` call through
  `container: {"skills": [...]}` plus the code execution tool, and Claude reads
  `SKILL.md` out of a sandboxed container. `knowledge/agent-skills.md` names this
  surface but has never exercised it, and records a `skills-2025-10-02` beta
  header that today's docs no longer show anywhere (three independent
  2026-09-28 fetches agree it graduated to GA; one line inside the `claude-api`
  skill's own body still contradicts its own drift table). Filed by the
  researcher on 2026-09-28 because the Coding agents / Skills / MCP sections had
  no plain `[ ]` item left — every remaining entry is `[done #N]` or a
  `[stranded cycle/...]` claim whose branch already holds completed research and
  a build awaiting a human merge decision (re-researching one would duplicate
  it, the PR #5/#6 mistake). Increment: `examples/skill-api-container/` —
  upload one minimal custom Skill with a canary string planted in its body,
  invoke it live, and prove from the response transcript (a
  `bash_code_execution_tool_result`/`text_editor_code_execution_tool_result`
  block referencing `SKILL.md`, plus the canary in Claude's reply) that the body
  was actually read from the sandbox rather than answered from the
  name/description alone. Offline-testable: a pure frontmatter validator
  (`name`/`description` constraints, same ones the API enforces server-side)
  and a pure transcript parser fed hand-built fixture JSON (loaded /
  not-loaded / tool-used-but-no-canary) — no key, no network. One cheap live
  call (`skills.create` → `messages.create` → `skills.delete` cleanup) settles
  the beta-header question empirically and corrects
  `knowledge/agent-skills.md` with the real answer. See
  `research/2026-09-28-skill-api-container.md`.

## MCP
- [done #8] Hello-world MCP server (stdio) exposing one tool
- [done #9] MCP server wrapping a public REST API (e.g. Hacker News Algolia)
- [done #19] Connecting a custom MCP server to Claude Code and calling it end-to-end
- [done #20] MCP resources vs tools: when to use which
- [done #45] MCP prompts, the third primitive: `examples/mcp-resources-vs-tools/` sorts
  model-driven from application-driven and leaves user-driven prompts out
  entirely. Increment: add a prompt to a server (arguments included), test
  list/get through the in-memory `Client` the way
  `examples/mcp-hello-world/test_server.py` does, and check how Claude Code
  actually surfaces it rather than trusting the spec — the same discipline as
  `knowledge/claude-code-mcp-connection.md`, which found the host's real
  behaviour differed from the docs.
- [stranded cycle/2026-09-05-unshipped-133345-1] MCP resources through the real Claude Code host, not the in-memory `Client`.
  `examples/mcp-resources-vs-tools/` proves the protocol-level contract offline
  and explicitly defers the live `@`-mention flow to "PR #19's territory";
  `knowledge/mcp-resources.md` describes how the host surfaces resources
  (`@`-mention plus synthetic list/read tools) only "against current docs", never
  verified live. Increment: a scripted end-to-end run in the style of
  `examples/mcp-connect-claude-code/run_e2e.sh` — register the `notes` server,
  drive the `claude` CLI with `--bare --strict-mcp-config --mcp-config ...
  --output-format stream-json --verbose`, `@`-mention `notes://index`, and assert
  from the transcript whether the host emits synthetic resource list/read tools
  and under what `mcp__` names — then correct `knowledge/mcp-resources.md` with
  what actually happened, the docs-vs-reality discipline
  `knowledge/claude-code-mcp-connection.md` already applied. Costs one small
  billed run; state that in the README like `examples/mcp-connect-claude-code/` does.
- [done #59] MCP tool annotations: `readOnlyHint`, `destructiveHint`, `idempotentHint`,
  `openWorldHint`. No MCP example in the lab declares them, so none says
  whether a tool is safe to call without asking. Increment: a server with one
  read-only and one destructive tool, each annotated, and a test through the
  in-memory `Client` (as in `examples/mcp-hello-world/test_server.py`) asserting
  the hints arrive in `list_tools`. The README must say what the spec says plainly:
  the hints are untrusted advice from the server, not enforcement. Confirm field
  names against the current MCP spec and the installed SDK version.

- [done #66] MCP over Streamable HTTP, and the Host allowlist that 421s a first deploy.
  Every MCP example in the lab is stdio (or in-memory `Client`); none serves a port.
  Filed by the researcher on 2026-10-26 because the Coding agents / Skills / MCP /
  Hooks sections had no plain `[ ]` feature item left (only stale health findings).
  Increment: `examples/mcp-streamable-http/` -- one tool served via
  `mcp.streamable_http_app()`, driven offline by an in-process ASGI transport,
  proving the default localhost-only DNS-rebinding guard (421 on a foreign Host) and
  the `transport_security=` fix, plus modern-vs-legacy session header behaviour.
  See `research/2026-10-26-mcp-streamable-http.md`.

## Coding agents (deferred, was next before Skills/MCP got prioritized 2026-07-29)
- [done #23] Tool-use error handling and retries done well

## Health-check findings (2026-08-10, `logs/last-health.md`)
Both are small; a builder can reasonably take them in one cycle.
- [done #24] `examples/typed-tool-registry/README.md` claims "All 4 self-tests passed" but the
  suite emits "All 6" — the `run_agent` text-join and max-iterations `RuntimeError`
  checks are uncounted. Wrong since PR #2 landed; each night's reviewer only sees
  that day's diff, so nothing catches it. Fix the count, and check whether the
  README should enumerate the cases so the next drift is visible.
- [done #24] `examples/tool-error-policy/agent.py` (this line said `policy.py`; the
  function is in `agent.py:187`) — `call_tool_with_retry`'s docstring
  promises a `ValueError` for `max_attempts < 1`, but that raise is unreachable:
  `range(1, 1)` is empty, so the caller gets an `AssertionError` from unrelated
  code instead. Validate at the boundary per Protocol §4; start with a failing
  test per §6. Caught by the reviewer on 2026-08-10 and merged anyway.

## MCP (filed 2026-11-02)
- [done #69] MCP 2026-07-28 Multi Round-Trip Requests: `examples/mcp-mrtr-elicitation/` -- one
  confirm-before-delete tool via `Resolve`/`Elicit`, tested offline in modern and legacy modes with the
  in-memory `Client`. See `research/2026-11-02-mcp-mrtr-elicitation.md`.

## Context & cost
- [done #25] Previewing server-side context editing (`clear_tool_uses_20250919`) for
  $0 with the free token-counting endpoint: a pure policy type that serialises
  the `context_management` edit, and a shell that counts the same tool-heavy
  transcript twice (plain vs. edited) to report the real token saving before
  spending a cent on generation. Filed by the researcher on 2026-08-11 because
  the backlog was drained by cycle 1 and replenishment only runs after the last
  cycle — see `research/2026-08-11-context-editing-preview.md`.
- [done #27] Server-side compaction (`compact_20260112`, beta `compact-2026-01-12`): the
  summarize-don't-prune sibling of context editing. Different response shape
  (compaction blocks, `pause_after_compaction`) and the quality-degradation
  criticism practitioners aim at it. Deliberately split out of the context-editing
  cycle above; do that one first.
- [done #26] Fix the replenishment ordering gap in `run.sh`: top the backlog up *before*
  the cycle loop when unclaimed items are fewer than the night's draw, not only
  after it. Today the last cycle of every drain-the-backlog night finds nothing
  to claim and has to file its own work.

- [done #35] Prompt caching across a long tool loop: where the `cache_control` breakpoints
  go in a message list that grows every turn, and proving the saving instead of
  assuming it. Increment: a pure placement policy (message list in → list with
  breakpoints out, respecting the documented cap — 4 at last check, confirm
  against the `claude-api` skill rather than this line) plus a small runner that
  reports `cache_creation_input_tokens` vs `cache_read_input_tokens` over two
  turns. Direct sequel to the context-editing work: `knowledge/context-editing.md`
  already notes that clearing tool results invalidates the cache below the edit,
  and nothing in the lab measures that conflict. Unlike #25 this cannot be
  previewed for $0 — `count_tokens` reports no cache fields — so the runner needs
  one cheap real generation; say so plainly in the README.
- [done #40] Measure the context-editing vs prompt-caching trade — nothing in the lab does
  yet. `examples/prompt-caching-tool-loop/` and `knowledge/context-editing.md`
  both flag it: `clear_tool_uses_20250919` invalidates every cache breakpoint
  below the edit, so a long loop running both trades a smaller prompt against a
  colder cache. Increment: compose the pure `place_breakpoints` policy from
  `examples/prompt-caching-tool-loop/placement.py` with the
  `clear_tool_uses_20250919` edit from `examples/context-editing-preview/policy.py`
  over one growing tool loop, and report `cache_creation_input_tokens` /
  `cache_read_input_tokens` / `input_tokens` across the turn the edit fires: the
  net of tokens the clear removes against tokens re-billed as a fresh cache write.
  Offline test over the composed policy (pure, no key). The tokens the clear
  removes can be previewed for $0 with `count_tokens` as in #25; the cache-write
  cost that same clear incurs cannot (#35), so the net still needs one cheap real
  generation — say so in the README.
- [done #47] Previewing `clear_thinking_20251015` for $0, the sibling edit
  `examples/context-editing-preview/` names as out of scope. Increment: a second
  pure policy type beside `ClearToolUsesPolicy` in `policy.py` that serialises the
  `clear_thinking_20251015` `context_management` edit, plus a shell that counts a
  thinking-heavy transcript twice — plain vs edited — to report the tokens dropped
  by clearing reasoning blocks. The same $0 `count_tokens` discipline as #25,
  which already showed the endpoint applies these edits without a billed call.
  Offline self-test in the style of
  `examples/context-editing-preview/test_preview.py`: pure serialisation plus a
  synthetic thinking transcript, no key, no network. Check the field shapes
  against `knowledge/context-editing.md` and the `claude-api` skill first, and
  note whether `count_tokens` needs real thinking blocks in the input or accepts
  synthetic ones.
- [done #48] 1-hour cache TTL support in `examples/prompt-caching-tool-loop/`.
  Both `placement.py`'s module docstring and the README footnote name the
  1-hour TTL (`{"type": "ephemeral", "ttl": "1h"}`, a 2x write multiplier
  instead of 1.25x) as explicitly out of scope, and PR #40's own research note
  names the same thing out of scope for the context-editing-tradeoff work, so
  it's genuinely untouched. Filed by the researcher on 2026-09-16 because the
  Coding agents / Skills / MCP sections above had no plain `[ ]` item left —
  every remaining entry there is `[done #N]` or a `[stranded cycle/...]` claim
  that a `git diff` against its branch showed was already fully researched
  and built, just unshipped by a session-limit-killed cycle (see
  `logs/last-health.md`). Increment: add a `ttl` keyword-only parameter to
  `place_breakpoints` (default unchanged, byte-identical marker); price the
  2x-vs-1.25x write with a `write_multiplier` field on `report.Saving` instead
  of the hardcoded constant; read `usage.cache_creation`'s nested
  `ephemeral_5m_input_tokens`/`ephemeral_1h_input_tokens` to *prove* a
  `ttl="1h"` request actually billed at 1h rather than assuming the request
  shape was enough. Offline tests extend the existing 23+17 assertions in
  `test_placement.py`/`test_report.py` (no key, no network); one cheap live
  run captures a second dated transcript next to the existing 2026-08-31 one
  so the README shows both real TTL tradeoffs side by side. See
  `research/2026-09-16-prompt-caching-1h-ttl.md`.
- [done #60] The Message Batches API for an eval run at batch pricing. Every billed
  run in the lab is synchronous. Increment: submit a small fixed prompt set as
  one batch, poll until it ends, and join the results back to their inputs by
  `custom_id`, since results are not guaranteed to come back in submission
  order. The polling decision and the results join are pure functions
  tested offline against a recorded results file, including an errored and an
  expired entry. The live submit is billed and opted out. Confirm the endpoints,
  result-type names and current discount against the `claude-api` skill.

## Pipeline & repo hygiene
- [done #41] Teach the health check to run
  `examples/readme-transcript-check/check_transcript.py` over every example
  README instead of spot-checking transcripts by hand — the follow-up the
  2026-08-11 note deferred because a repo-wide sweep needs per-example venvs,
  which the health check already builds. Two things to settle inside the cycle:
  an explicit opt-out marker for blocks that cannot be reproduced offline
  (`mcp-connect-claude-code` has two, one billed and live, and the checker
  currently refuses with `AmbiguousTranscript`), and whether the other
  transcripts are in fact deterministic — only two were ever verified. Stays
  report-only; the health check never fixes and never blocks.
- [done #28] Reconcile orphaned backlog claims left behind by a failed cycle.
  `knowledge/pipeline-claim-lifecycle.md` documents it as failure 1:
  `snapshot_dirty_main` + `reset_to_clean_main` carry finished work off to a
  `cycle/<date>-unshipped-*` branch and restore a `BACKLOG.md` where the item
  reads `[ ]` again, so the next researcher rebuilds the same topic from
  scratch — and the researcher's `gh pr list` guard cannot see it, because a
  snapshot branch is not a PR. There is a live instance in this repo right now:
  `cycle/2026-08-12-unshipped-213702-1` holds a built server-side-compaction
  increment while its backlog item sits unclaimed above. Increment: a sourceable
  reconciler in `.pipeline/` that maps unshipped branches to the claims they
  hold and surfaces them before the loop claims anything, with an offline test
  in the style of `.pipeline/test_backlog.sh` (injected side effects, bash 3.2,
  no network, no key).
- [ ] Cross-model review. Build and review both run opus, so the reviewer is an
  isolated session but the same model as the author. The 2026-08-16 survey
  (`research/2026-08-16-agent-architecture-discourse-vs-agentlab.md`, claim 4)
  cites a 31.7% silent self-endorsement rate and names "a different model or an
  isolated session" as the fix; only the second half is in place. Increment:
  make the review phase's model a separate setting from the build phase's, and
  measure the choice instead of assuming it. Run `nightloop bench` (#108) with
  the reviewer on opus and on the alternative, and report catch rate and
  false-positive rate for each, with their intervals, before changing the
  default. The bench is billed (21 calls per arm), so the cycle ships the
  setting and the comparison command; the live run is a human step. Fix the
  bench's two loose-pattern fixtures first (#108's known limits), or the
  comparison measures the fixtures.
- [ ] Held-out acceptance tests. The builder writes the increment and its own
  tests, and the reviewer re-runs that same suite (survey claim 6: agents
  optimise for the tests they can see; SpecBench's visible/held-out gap grows
  with code size). Increment: the researcher writes a small held-out test file
  for each build proposal to a path the build phase's permission rules deny it
  (see `.pipeline/phase_tools.sh`; anchor the rule to the repo root, as in
  #94), and the verify gate runs it after the build and before review. A
  failing held-out test is a verify FAIL, so the night's one fix round applies.
  Offline tests: a builder that tries to read the held-out path is denied, and
  a build that passes its own tests but fails the held-out one does not reach
  review.
- [done #112] Trim `CLAUDE.md` to the conventions agents would not otherwise follow.
  Every phase loads it, and most of it is general engineering doctrine that
  `~/.claude/CLAUDE.md` already carries (survey claim 7: general context files
  added >20% cost and did not raise task success; explicit non-standard
  conventions were followed and did pay). Increment: keep the lab-specific
  rules (the `MODEL` constant, no drive-by refactors, expand/contract, never
  `""` in place of an error, the reporting format, and anything a past review
  cited), cut or point to the rest, and record what was cut and why in the
  research note. Check it with `nightloop report` per-phase tokens over the
  week before and after. The global file is the owner's, not part of this item.

## Hooks & plugins
- [done #63] A `PreToolUse` hook that guards Bash. Skills and MCP cover what the model
  *can* do; nothing in the lab shows Claude Code's deterministic veto over what
  it *does*. Increment: a hook script that reads the hook's JSON on stdin and
  blocks a short, named deny-list (recursive delete of `/` or `~`, force-push to
  `main`) while allowing everything else, with the block reason returned to the
  model. The classifier is a pure function; the offline test pipes recorded
  hook payloads in and asserts the exit code and output for each. Confirm the
  payload fields and the block-signalling contract against the current Claude
  Code hooks docs — do not guess them.
- [done #64] Package lab work as a Claude Code plugin. The skills under `examples/skill-*`
  and the server in `examples/mcp-hello-world/` are each installed by hand.
  Increment: one plugin that bundles an existing skill and the hello-world MCP
  server behind a single manifest, plus an offline check that the manifest
  parses and every path it names exists. Install once locally and record what
  Claude Code actually loads, following the docs-vs-reality approach in
  `knowledge/claude-code-mcp-connection.md`. Confirm the manifest schema
  against the current plugin docs.

- [done #68] Static compat scan for Anthropic API `2026-10-21` / Python SDK 2.x. Filed by
  the researcher 2026-10-29 (feature sections had no plain `[ ]` item). Increment:
  `examples/sdk2-compat-scan/` -- stdlib `ast` scanner flagging removed sampling params,
  `MessageParam(...)` calls, dual credentials, `models.list(betas=)`, `x-api-key` literals and
  unbounded `anthropic>=` pins; run over this lab. See `research/2026-10-29-sdk2-compat-scan.md`.

- [done #70] Agent SDK permission gate: `examples/agent-sdk-permission-gate/` -- one pure `decide()` policy wired into a `PreToolUse` hook and a `can_use_tool` callback, proving the callback is bypassed by `allowed_tools`/`acceptEdits`/`bypassPermissions` and the hook is not. Filed by the researcher 2026-11-03 (no plain `[ ]` feature item left). See `research/2026-11-03-agent-sdk-permission-gate.md`.

- [done #72] Programmatic tool calling loop: `examples/programmatic-tool-loop/` -- hand-written loop that pauses/resumes on caller-tagged `tool_use`, tool_result-only replies, container threading, per-tool timeout. Filed by the researcher 2026-11-05 (no plain `[ ]` feature item left). See `research/2026-11-05-programmatic-tool-calling-loop.md`.

## Server tools (filed 2026-11-30)
- [done #113] Web fetch tool: URL provenance and typed fetch outcomes. Filed by the researcher
  because the only plain `[ ]` feature items are stranded on unshipped branches. Increment:
  `examples/web-fetch-url-provenance/` -- tool-definition builder/validator, pure local model of
  the "URL must already be in context" rule, and a parser turning 200-with-error results into
  typed outcomes; offline, plus one optional live probe. See
  `research/2026-11-30-web-fetch-url-provenance.md`.

## Notes
- Prefer the latest Claude models and the current Anthropic SDK. Check the
  `claude-api` skill before writing any API code — do not guess model ids or params.
- Every build must actually run. No stubs, no placeholder TODOs left behind.

## Health-check findings
Filed automatically by `.pipeline/run.sh` from `logs/last-health.md`.
Full detail is in the dated `logs/lab-health-*.log` for that date.
- [done #44] fix (health 2026-09-02): run-2026-08-29_114701 — no "=== done"; log stops mid "cycle 2/2: review" with no verdict and no "Aborting." line. Cycle 1 was a clean review FAIL (mcp-prompts knowledge note not reconciled with the build); cycle 2 research h...
- [done by hand 2026-10-18] fix (health 2026-09-02): run-2026-08-30_114704 — "main has uncommitted changes to tracked files (likely a FAILed cycle awaiting a manual fix) — resolve manually before the next run. Aborting." Aborted at preflight; downstream of run-2026-08-29's t...
- [done #49] fix (health 2026-09-02): run-2026-08-31_114702 — "NETWORK UNREACHABLE (api.anthropic.com / github.com) — check VPN. Aborting." Sole line in the log; first occurrence since the PR #31 probe fix.
- [done by hand 2026-10-18] fix (health 2026-09-02): run-2026-09-01_134705 — shipped 0/2. Cycle 1 clean VERDICT: FAIL (no increment: researcher killed by the 600s ceiling, builder correctly refused to build). Cycle 2 verdict MISSING (same 600s researcher kill; review phase wro...
- [done #51] fix (health 2026-09-02): "Background tasks still running after 600s; terminating. Set CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 to wait indefinitely." — 2 nights: 2026-08-29 (cycle 2 research) and 2026-09-01 (cycle 1 research, cycle 2 research, and the pipeline-observer phase — 3 occurrences that night). Direct cause of run-2026-09-01 shipping 0/2 a...
- [done #42] fix (health 2026-09-02): BACKLOG.md:24 "Parallel specialist execution in the orchestrator" marked [building], shipped in PR #37 (merged 2026-09-02, branch cycle/2026-09-02-parallel-specialist-execution) — never advanced to [done #37]. Both maintain/auto-merge and the post-loop reconcile for that cycle have already run, so no remaining pipeline step will correct it. (researcher 2026-09-10: one increment resolves this and the PR #38 line below — see research/2026-09-10-backlog-mark-done-reconcile.md)
- [done #42] fix (health 2026-09-02): BACKLOG.md:36 "thinking blocks in the streaming accumulator" marked [building], shipped in PR #38 (merged 2026-09-02, branch cycle/2026-09-02-streaming-thinking-accumulator) — never advanced to [done #38]. Same as PR #37: both of tonight's cycles shipped without a mark-done, the 2026-08-16 PR #33 failure mode recurring on both cycles. (builder 2026-09-10: subject resolved by the increment claimed above — BACKLOG.md:36 now reads [done #38] and `reconcile_shipped_claim` makes the transition automatic. Left unclaimed rather than pre-marked with a PR number that does not exist yet; close it on sight.)
- [done #65] fix (health 2026-09-02): no run log for 2026-08-17 through 2026-08-28 — 12 consecutive scheduled nights with no logs/run-*.log present. logs/pause-resume.log records a manual pause/resume dated 2026-08-18/19; whether the nightly job ran on any of these dates cannot be det...
- [done by hand 2026-10-16] fix (health 2026-09-02): .pipeline/strays/2026-08-31-manual/ — 1 file (HANDOFF-2026-08-31.md, ~15 KB), ~2 days old (dir mtime 2026-08-31 03:43). Hand-named, not preflight's bare-timestamp format, so parked here manually; nothing ever revisits .pipeline/strays/.
- [done #42] fix (health 2026-09-13): BACKLOG.md:216 is still marked [building] ("fix (health 2026-09-02): BACKLOG.md:24 ... never advanced to [done #37]") but the work shipped and merged as PR #42 (cycle/2026-09-10-backlog-mark-done-reconcile, merged 2026-09-10) and its subject BACKLOG.md:24 now reads [done #37] — the line should read [done #42]. The reconcile helper that would have caught this shipped inside PR #42 itself, so it could not reconcile its own cycle, and later cycles only reconcile their own claim...
- [done #38] fix (health 2026-09-13): BACKLOG.md:217 is still marked [ ] ("fix (health 2026-09-02): BACKLOG.md:36 ... never advanced to [done #38]") but its subject is already resolved — BACKLOG.md:36 now reads [done #38] and PR #38 is MERGED. The line's own note says "close it on sight" and no cycle has closed it.
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-03_134704 — shipped 0/2, cycle 1 & 2 both 'exited non-zero' (review, research) on session limit
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-05_130001 — shipped 0/2, cycle 1 clean VERDICT: FAIL (real review), cycle 2 build exited non-zero on session limit
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-07_020001 — shipped 0/2, cycle 1 & 2 both exited non-zero (review, research) on session limit
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-08_020001 — shipped 0/2, cycle 1 & 2 both exited non-zero (review, research) on session limit; health also failed same cause
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-09_020001 — shipped 1/2, cycle 2 research exited non-zero on session limit; health and pipeline observer also failed same cause
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-10_020005 — cycle 1 shipped PR #42, cycle 2 research exited non-zero on session limit, then log silently stops mid post-cycle-2 reconcile with no "=== done" and no "Aborting." line
- [ ] fix (health 2026-09-15): run-2026-09-11_020004 — NETWORK UNREACHABLE (api.anthropic.com / github.com) — check VPN. Aborting.
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-12_020005 — shipped 1/2, cycle 2 build exited non-zero on session limit; health and pipeline observer also failed same cause
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-13_020004 — shipped 0/2, cycle 1 & 2 both "review verdict is MISSING" — research killed by the 600s background-task ceiling both times; pipeline observer also failed on session limit
- [done by hand 2026-11-09] fix (health 2026-09-15): run-2026-09-14_020002 — shipped 0/2, cycle 1 & 2 both clean VERDICT: FAIL, root-caused both times to research killed by the 600s background-task ceiling; pipeline observer hit the same 600s ceiling and never wrote its report
- [done by hand 2026-11-09] fix (health 2026-09-15): "You've hit your session limit" — 8x on 2026-09-03, 2026-09-05, 2026-09-07, 2026-09-08, 2026-09-09, 2026-09-10, 2026-09-12, 2026-09-13 — hit every phase type at least once (cycle review, cycle research, cycle build, health, pipeline...
- [done by hand 2026-11-09] fix (health 2026-09-15): "Background tasks still running after 600s; terminating" blocking a phase's artifact (not just printing) — 2x on 2026-09-13 (both cycles, review verdict MISSING) and 2026-09-14 (both cycles, clean VERDICT: FAIL; also hit pipeline observer same night) — named in the 09-13 log itself as "the fourth night t...
- [done by hand 2026-11-09] fix (health 2026-09-15): "its item is no longer in BACKLOG.md (reworded or removed) — a human needs to look" for cycle/2026-09-12-unshipped-024106-1 — 3x on 2026-09-12, 2026-09-13, 2026-09-14, printed by every reconcile-stranded-claims pass since, never acted on
- [done by hand 2026-11-09] fix (health 2026-09-15): phase 'cycle 2/2: research' exited non-zero — 5x: 2026-09-03, 2026-09-07, 2026-09-08, 2026-09-09, 2026-09-10 (all session-limit)
- [done by hand 2026-11-09] fix (health 2026-09-15): phase 'cycle 1/2: review' exited non-zero — 3x: 2026-09-03, 2026-09-07, 2026-09-08 (all session-limit)
- [done by hand 2026-11-09] fix (health 2026-09-15): phase 'health' exited non-zero — 3x: 2026-09-08, 2026-09-09, 2026-09-12 (all session-limit)
- [done by hand 2026-11-09] fix (health 2026-09-15): phase 'pipeline observer' exited non-zero — 3x: 2026-09-09, 2026-09-12, 2026-09-13 (all session-limit)
- [done by hand 2026-11-09] fix (health 2026-09-15): phase 'cycle 2/2: build' exited non-zero — 2x: 2026-09-05, 2026-09-12 (both session-limit)
- [done #42] fix (health 2026-09-15): BACKLOG.md:216 marked [building], shipped in PR #42 (merged 2026-09-10, branch cycle/2026-09-10-backlog-mark-done-reconcile) — never advanced to [done #42]. This line is itself a health finding about PR #37 that its own fix (PR #42) should have closed but couldn't reconcile in its own cycle; the 2026-09-13 health check alread...
- [done by hand 2026-11-09] fix (health 2026-09-15): no run log for 2026-09-04
- [done by hand 2026-11-09] fix (health 2026-09-15): no run log for 2026-09-06
- [done #53] fix (health 2026-09-21): examples/prompt-caching-tool-loop/ — README transcript drift: line 24: README has '', output has 'ok  the default TTL is the pre-TTL marker byte for byte, with no ttl key'
- [done #52] fix (health 2026-09-21): examples/readme-transcript-check/ — sweep.py command_script() returns scripts[-1], so on context-editing-preview's two-command run block it runs test_preview_thinking.py against test_preview.py's marked transcript and reports a false DR...
- [done by hand 2026-11-09] fix (health 2026-09-28): run-2026-09-15_020003 — shipped 0/2, cycle 1 clean VERDICT: FAIL (no increment, research killed by 600s ceiling), cycle 2 clean VERDICT: FAIL (same cause)
- [done by hand 2026-11-09] fix (health 2026-09-28): run-2026-09-16_020005 — shipped 0/2, cycle 1 clean VERDICT: FAIL (README left stale, 2 unmet acceptance criteria — real defect), cycle 2 build exited non-zero on session limit
- [done by hand 2026-11-09] fix (health 2026-09-28): run-2026-09-17_020005 — shipped 1/2 (PR #44), cycle 2 build exited non-zero on session limit
- [done by hand 2026-11-09] fix (health 2026-09-28): run-2026-09-18_020001 — shipped 1/2 (PR #45), cycle 2 build exited non-zero on session limit
- [done by hand 2026-11-09] fix (health 2026-09-28): run-2026-09-19_020002 — shipped 0/2, cycle 1 clean VERDICT: FAIL (no increment, research killed by 600s ceiling), cycle 2 clean VERDICT: FAIL (same cause)
- [done by hand 2026-11-09] fix (health 2026-09-28): run-2026-09-20_020002 — shipped 0/1, cycle 1 build exited non-zero on session limit; health also failed same cause
- [done by hand 2026-11-09] fix (health 2026-09-28): run-2026-09-21_020005 — shipped 0/1, cycle 1 build exited 0 but failed increment_built postcondition (STALE) — increment landed under .pipeline/, not examples/ or projects/
- [done by hand 2026-11-09] fix (health 2026-09-28): "Background tasks still running after 600s; terminating" blocking the research phase's artifact — 4x across 2 nights: 2026-09-15 (cycle 1 & 2), 2026-09-19 (cycle 1 & 2); both nights ended in a clean reviewer VERDICT: FAIL for "no increment produced," and PR #36 (the named fix) merged by 2026-09-20...
- [done by hand 2026-11-09] fix (health 2026-09-28): "You've hit your session limit · resets ... (America/Chicago)" aborting a phase mid-run — 5x across 4 nights: 2026-09-16 (cycle 2 build), 2026-09-17 (cycle 2 build), 2026-09-18 (cycle 2 build), 2026-09-20 (cycle 1 build, health)
- [done by hand 2026-11-09] fix (health 2026-09-28): phase 'cycle 1/1: build' exited non-zero — 1x: 2026-09-20 (session-limit)
- [done by hand 2026-11-09] fix (health 2026-09-28): phase 'cycle 1/1: build' (2026-09-21) exited 0 but failed the increment_built postcondition (STALE), not a literal exited-non-zero — the increment landed entirely under .pipeline/, the documented blind spot in PIPELINE.md for pipeline-only builds; 1x in-window, not yet recurring
- [done by hand 2026-11-09] fix (health 2026-09-28): no run log for 2026-09-22
- [done by hand 2026-11-09] fix (health 2026-09-28): no run log for 2026-09-23
- [done by hand 2026-11-09] fix (health 2026-09-28): no run log for 2026-09-24
- [done by hand 2026-11-09] fix (health 2026-09-28): no run log for 2026-09-25
- [done by hand 2026-11-09] fix (health 2026-09-28): no run log for 2026-09-26
- [done by hand 2026-11-09] fix (health 2026-09-28): no run log for 2026-09-27
- [done #56] fix (health 2026-10-16): run-2026-10-12_020001 — preflight: "main has uncommitted changes to tracked files (likely a FAILed cycle awaiting a manual fix) — resolve manually before the next run. Aborting."
- [done #56] fix (health 2026-10-16): run-2026-10-13_020001 — preflight: "main has uncommitted changes to tracked files (likely a FAILed cycle awaiting a manual fix) — resolve manually before the next run. Aborting."
- [done #56] fix (health 2026-10-16): run-2026-10-14_020001 — preflight: "main has uncommitted changes to tracked files (likely a FAILed cycle awaiting a manual fix) — resolve manually before the next run. Aborting."
- [done #56] fix (health 2026-10-16): run-2026-10-15_020002 — preflight: "main has uncommitted changes to tracked files (likely a FAILed cycle awaiting a manual fix) — resolve manually before the next run. Aborting."
- [done #56] fix (health 2026-10-16): main has uncommitted changes to tracked files at preflight — 4× on 2026-10-12, 2026-10-13, 2026-10-14, 2026-10-15 (consecutive nights; the 2026-10-16 run, excluded as in progress, got past preflight)
- [done by hand 2026-11-09] fix (health 2026-10-23): run-2026-10-19_145923 — external:tardyai opened 0/1, build phase hit "You've hit your session limit · resets 4:10pm (America/Chicago)" (not a reviewer FAIL)
- [done by hand 2026-11-09] fix (health 2026-10-23): run-2026-10-19_160319 — log ends at "--- phase: cycle 1/1: research (model: sonnet) ---" (13 lines), no abort message, no final line
- [done by hand 2026-11-09] fix (health 2026-10-23): run-2026-10-19_161057 — external:tardyai opened 0/1, build phase hit "You've hit your session limit · resets 8:10pm (America/Chicago)" (not a reviewer FAIL)
- [done by hand 2026-11-09] fix (health 2026-10-23): run-2026-10-21_020002 — external:tardyai opened 0/1, "VERIFY: FAIL (1): routes stay in corridors — cycle 1 does not ship" (gate working; reviewer not run)
- [done by hand 2026-11-09] fix (health 2026-10-23): run-2026-10-22_020001 — external:tardyai opened 0/1, "VERIFY: FAIL (1): routes stay in corridors — cycle 1 does not ship" (gate working; log says it is blocked on open TardyAI PR #6)
- [done by hand 2026-11-09] fix (health 2026-10-23): "You've hit your session limit" in build phase — 2× on 2026-10-19 (run-2026-10-19_145923, run-2026-10-19_161057)
- [done by hand 2026-11-09] fix (health 2026-10-23): "VERIFY: FAIL (1): routes stay in corridors" — 2× on 2026-10-21, 2026-10-22 (consecutive nights; the 10-22 log attributes it to a failure already present on TardyAI main and a fix in open TardyAI PR #6)
- [done by hand 2026-11-09] fix (health 2026-10-23): run-2026-10-19_145923 phase 'cycle 1/1: build' — exited non-zero (session limit)
- [done by hand 2026-11-09] fix (health 2026-10-23): run-2026-10-19_161057 phase 'cycle 1/1: build' — exited non-zero (session limit); same phase failed twice
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-27_020002 — shipped 0/1, cycle 1 (memory-tool handler) clean VERDICT: FAIL from reviewer (gate working correctly, not a malfunction); branch stranded as cycle/2026-10-27-unshipped-021126-1 and re-shipped as PR #6...
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-30_020144 — shipped 0/1, "Failed to authenticate: OAuth session expired and could not be refreshed" in research, health and pipeline observer phases
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-31_020001 — shipped 0/1, "Failed to authenticate: OAuth session expired and could not be refreshed" in research, health and pipeline observer phases
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-11-01_020001 — shipped 0/1, "Failed to authenticate: OAuth session expired and could not be refreshed" in research, health and pipeline observer phases
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-30_020144 phase 'cycle 1/1: research' exited non-zero — OAuth session expired
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-30_020144 phase 'health' exited non-zero — OAuth session expired
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-30_020144 phase 'pipeline observer' exited non-zero — OAuth session expired
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-31_020001 phase 'cycle 1/1: research' exited non-zero — OAuth session expired
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-31_020001 phase 'health' exited non-zero — OAuth session expired
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-10-31_020001 phase 'pipeline observer' exited non-zero — OAuth session expired
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-11-01_020001 phase 'cycle 1/1: research' exited non-zero — OAuth session expired
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-11-01_020001 phase 'health' exited non-zero — OAuth session expired
- [done by hand 2026-11-09] fix (health 2026-11-02): run-2026-11-01_020001 phase 'pipeline observer' exited non-zero — OAuth session expired

- [done #71] Tool search with `defer_loading` through a hand-written loop. Filed by the researcher
  on 2026-11-04 because the feature sections had no plain `[ ]` item left (only stale
  health findings and stranded claims). Increment: `examples/tool-search-catalog/` --
  pure toolset builder/validator, a local model of the regex search, block helpers that
  never answer a `srvtoolu_` id, a fake-client loop test, and a $0 `count_tokens`
  loaded-vs-deferred measurement. See `research/2026-11-04-tool-search-deferred-tools.md`.

- [done #73] Citations, and checking that a citation is true. Filed by the researcher on
  2026-11-06 because the feature sections had no plain `[ ]` item left (only stale health
  findings and stranded claims). Nothing in the lab grounds an answer in a source document.
  Increment: `examples/citation-verifier/` -- pure verifier that re-slices the source
  text for every `char_location` / `content_block_location` citation and compares it to
  `cited_text`, bounds-checks `document_index`, and reports `page_location` as
  unverifiable offline; a `citations_delta` accumulator; offline fixtures plus one
  cheap live call. See `research/2026-11-06-citations-verifier.md`.
- [ ] fix (health 2026-11-09): run-2026-11-07_020002 — NETWORK UNREACHABLE (api.anthropic.com / github.com) after 3 attempts — check VPN. Aborting. (last action: retry 2/3 of the reachability probe; no phase ran)
- [ ] fix (health 2026-11-16): knowledge/README.md:26 -> [[wikilink]] (no such file) — low severity: this is the literal syntax example in the Conventions text ("Link notes with `[[wikilink]]` syntax"), not a real cross-link. Counted as broken by the mechanical check; likely a false pos...
- [ ] fix (health 2026-11-16): run-2026-11-12_020002 — shipped 0/1, review verdict MISSING (permission rules refused 7 tool calls incl. "VERDICT: PASS"); work snapshotted to cycle/2026-11-12-unshipped-023955-1. Not a clean VERDICT: FAIL
- [ ] fix (health 2026-11-16): run-2026-11-13_020001 — shipped 0/1, review verdict MISSING (permission rules refused 6 tool calls incl. "VERDICT: PASS"); work snapshotted to cycle/2026-11-13-unshipped-022718-1. Not a clean VERDICT: FAIL
- [ ] fix (health 2026-11-16): run-2026-11-14_020000 — shipped 0/1, network unreachable mid-night: "write_research_context: 'gh pr list' failed" (api.github.com i/o timeout), then push failed "Could not resolve host: github.com" and "could not return to a...
- [ ] fix (health 2026-11-16): run-2026-11-15_020003 — shipped 0/1, review was VERDICT: PASS and spec check OK, but auto-merge stopped: "review record: the review text matches a credential pattern — NOT posted, PR #93 left open." PR #93 still OPEN
- [ ] fix (health 2026-11-16): review verdict MISSING after permission refusals on the review phase — 2× on 2026-11-12, 2026-11-13 (cycle did not ship; "VERDICT: PASS" listed among denied calls)
- [ ] fix (health 2026-11-16): 0/1 shipped on 4 consecutive nights 2026-11-12 through 2026-11-15 — 4 different stated causes (2× verdict missing, 1× network, 1× credential-pattern block); window too small to say if they are linked
- [ ] fix (health 2026-11-23): run-2026-11-16_020005 — shipped 0/1, cycle 1 clean review VERDICT: FAIL (gate working correctly; reviewer found a PLAN.md conflict with #93)
- [ ] fix (health 2026-11-23): run-2026-11-17_020001 — shipped 0/1, cycle 1 research phase hit "You've hit your 5-hour limit · resets 3:20am (America/Chicago)" and exited non-zero
- [ ] fix (health 2026-11-23): run-2026-11-20_020005 — shipped 0/1, review PASS and PR #104 opened, but auto-merge left it open: "CI is RED, and only GREEN auto-merges"
- [ ] fix (health 2026-11-23): run-2026-11-17_020001 phase 'cycle 1/1: research' exited non-zero — usage limit message (single occurrence in window)
- [ ] fix (health 2026-11-30): run-2026-11-26_020005 — USAGE LIMIT at the auth probe (resets 2:20am (America/Chicago) · out of usage credits) — no phase would get further. Aborting.
- [ ] fix (health 2026-11-30): run-2026-11-27_020004 — shipped 0/1, cycle 1 clean VERDICT: FAIL (spec criterion 9 had no test); gate working correctly, not a malfunction
- [ ] fix (health 2026-11-30): run-2026-11-28_020001 — shipped 0/1, cycle 1 build phase exited 0 but produced no artifact (increment_built -> STALE), treated as failed
- [ ] fix (health 2026-11-30): run-2026-11-28_020001 phase 'cycle 1/1: build' — exited 0 but produced no artifact (increment_built -> STALE), treated as failed

## Stranded work (unshipped branches)
Appended by `.pipeline/run.sh` when a failed cycle's claim names an item
that is not on main — the researcher wrote the topic and the claim in one
edit, so main never had it. The branch holds the work; salvaging it is a
human's call.
- [done #66] (stranded duplicate, resolved by hand 2026-11-09: shipped as #66 from the item marked done above; branch cycle/2026-09-12-unshipped-024106-1 deleted, kept in a local bundle) MCP's other transport: Streamable HTTP, not stdio. Every MCP example
  in the lab so far (`mcp-hello-world`, and the two stranded `mcp-prompts` /
  `mcp-resources-claude-code` items above) either uses stdio or bypasses the wire
  entirely via the SDK's in-memory `Client`; `mcp-hello-world/README.md` names
  "HTTP transports (streamable-http, sse)" explicitly out of scope. Increment: a
  server exposed over Streamable HTTP instead, proven at the actual wire level —
  session-ID issuance, JSON vs SSE response framing, the DNS-rebinding
  Host-header check — via `httpx2.ASGITransport` wired directly to
  `MCPServer.streamable_http_app()`, no real socket, no live network, no key.
  See `research/2026-09-12-mcp-streamable-http.md`.
- [stranded cycle/2026-09-16-unshipped-023645-2] Manifest formats beyond `requirements.txt`/`package.json` for the
  dependency-pin scanner. `examples/skill-script-execution/README.md` names this
  explicitly out of scope ("Manifest formats beyond requirements.txt/package.json
  (e.g. Cargo.toml, go.mod) — a natural follow-up, not this cycle's scope").
  Increment: teach `scan_dependencies.py` a `scan_cargo_toml` case (stdlib
  `tomllib`, Python ≥3.11, no new dependency) covering `[dependencies]`,
  `[dev-dependencies]`, `[build-dependencies]`; only an explicit `=`-prefixed
  exact requirement counts as pinned — a bare or `^`-prefixed version defaults
  to Cargo's caret range, the same "not actually pinned" trap `package.json`'s
  bare-semver case already covers for npm. `{ path = ... }`/`{ git = ... }`/
  `{ workspace = true }` table entries have no meaningful semver pin to
  evaluate and are skipped silently, same precedent as `requirements.txt`'s
  comment/`-r` lines. go.mod stays out of scope: Go's module file has no
  floating-range syntax, so the pinned-vs-unpinned question doesn't apply
  there. Offline self-test only, extending `test_scan_dependencies.py`'s
  existing pattern — no API key, no network. See
  `research/2026-09-16-cargo-toml-dependency-scan.md`.
- [done by hand 2026-10-18] fix (health 2026-09-02): run-2026-09-01_134705 — shipped 0/2. Cycle 1 clean VERDICT: FAIL (no increment: researcher killed by the 600s ceiling, builder correctly refused to build). Cycle 2 verdict MISSING (same 600s researcher kill; review phase wro... (builder 2026-09-20: the literal 600s-ceiling cause named here is already fixed on main by commit 832134b, merged earlier tonight; per research/2026-09-20-pipeline-run-log-classifier-wiring.md this claim is being spent on the gap that finding leads to instead — wiring .pipeline/run_log.sh's classifier into the pipeline-observer phase, the phase these health findings keep showing dying on its own token budget.)
- [done by hand 2026-10-18] fix (health 2026-09-02): "Background tasks still running after 600s; terminating. Set CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0 to wait indefinitely." — 2 nights: 2026-08-29 (cycle 2 research) and 2026-09-01 (cycle 1 research, cycle 2 research, and the pipeline-observer phase — 3 occurrences that night). Direct cause of run-2026-09-01 shipping 0/2 a... (researcher 2026-09-21: the named cause is already fixed on main by direct commit 832134b, 2026-09-20 — no PR, so `reconcile_shipped_claim` cannot ever close this line; see research/2026-09-21-backlog-direct-commit-reconcile.md, which spends this claim on that reconciliation gap instead — Failure 4 in knowledge/pipeline-claim-lifecycle.md)
- [done #67] The client-side memory tool (re-claimed 2026-10-28 from stranded cycle/2026-10-27-unshipped-021126-1; see research/2026-10-28-memory-tool-handler.md). Original text: The client-side memory tool (`memory_20250818`) with a path-safe handler.
  No example in the lab persists anything across conversations. Filed by the
  researcher on 2026-10-27 because the feature sections had no plain `[ ]` item
  left (only stale health findings and stranded claims). Increment:
  `examples/memory-tool-handler/` -- a pure command dispatcher over an injected
  store, with `/memories` path-traversal rejection, plus a thin tool loop. See
  `research/2026-10-27-memory-tool-handler.md`.
- [done #67] (stranded duplicate, resolved by hand 2026-11-09: shipped as #67 from the re-claimed item above; branch cycle/2026-10-27-unshipped-021126-1 deleted, kept in a local bundle) The client-side memory tool (`memory_20250818`) with a path-safe handler.
  No example in the lab persists anything across conversations. Filed by the
  researcher on 2026-10-27 because the feature sections had no plain `[ ]` item
  left (only stale health findings and stranded claims). Increment:
  `examples/memory-tool-handler/` -- a pure command dispatcher over an injected
  store, with `/memories` path-traversal rejection, plus a thin tool loop. See
  `research/2026-10-27-memory-tool-handler.md`.
- [stranded origin/cycle/2026-09-12-unshipped-024106-1] MCP's other transport: Streamable HTTP, not stdio. Every MCP example
  in the lab so far (`mcp-hello-world`, and the two stranded `mcp-prompts` /
  `mcp-resources-claude-code` items above) either uses stdio or bypasses the wire
  entirely via the SDK's in-memory `Client`; `mcp-hello-world/README.md` names
  "HTTP transports (streamable-http, sse)" explicitly out of scope. Increment: a
  server exposed over Streamable HTTP instead, proven at the actual wire level —
  session-ID issuance, JSON vs SSE response framing, the DNS-rebinding
  Host-header check — via `httpx2.ASGITransport` wired directly to
  `MCPServer.streamable_http_app()`, no real socket, no live network, no key.
  See `research/2026-09-12-mcp-streamable-http.md`.
- [stranded origin/cycle/2026-10-27-unshipped-021126-1] The client-side memory tool (`memory_20250818`) with a path-safe handler.
  No example in the lab persists anything across conversations. Filed by the
  researcher on 2026-10-27 because the feature sections had no plain `[ ]` item
  left (only stale health findings and stranded claims). Increment:
  `examples/memory-tool-handler/` -- a pure command dispatcher over an injected
  store, with `/memories` path-traversal rejection, plus a thin tool loop. See
  `research/2026-10-27-memory-tool-handler.md`.
- [stranded cycle/2026-11-27-unshipped-022347-1] Cross-model review (see `research/2026-11-27-cross-model-review.md`). Build and review both run opus, so the reviewer is an
- [stranded cycle/2026-11-28-unshipped-021054-1] Held-out acceptance tests (see `research/2026-11-28-held-out-acceptance-tests.md`). The builder writes the increment and its own
