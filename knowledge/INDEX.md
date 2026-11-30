# Knowledge index

Map of the knowledge base. The researcher keeps this current as notes are added.

## Coding agents
- [[context-files]] — what a CLAUDE.md/AGENTS.md should hold (arXiv 2602.11988):
  non-standard conventions yes, overviews/general doctrine no; cost >20%
- [[tool-use-loop]] — the hand-written Messages API tool loop + gotchas
- [[streaming-tool-use]] — the streaming sibling: SSE event flow
  (`message_start`/`content_block_start`/`_delta`/`_stop`/`message_delta`/
  `message_stop`), the text-delta-vs-`input_json_delta` asymmetry (`tool_use`
  input starts `{}` and arrives as raw JSON string fragments, parseable only
  at `content_block_stop`), source-verified Python SDK event attribute names,
  and the offline `SimpleNamespace`-event-replay testing trick
- [[thinking-blocks]] — the `thinking` / `redacted_thinking` round-trip
  contract: pass every block back complete, unmodified, in order within a
  tool-use turn or get a 400; `signature` byte-preservation; filtering by
  `type == "thinking"` silently drops `redacted_thinking`; the streaming shape
  (`thinking_delta` then one `signature_delta`; `display:"omitted"` sends no
  thinking text; `redacted_thinking` is delta-less); and manual-vs-adaptive
  model support (manual `budget_tokens` is 400 on 4.7+, event shapes identical
  across modes)
- [[typed-tool-registry]] — `@beta_tool` + `client.beta.messages.tool_runner`: typed schemas, validation, registry pattern
- [[claude-agent-sdk-python]] — `claude-agent-sdk`: bundled-CLI loop, `@tool` + in-process MCP server, `mcp__server__tool` naming, `allowed_tools` approves-not-restricts, `ResultMessage` subtypes
- [[orchestrator-workers]] — fan-out-to-specialists pattern; `client.messages.parse(output_format=...)` for the plan step; parallelizing the delegate step with `ThreadPoolExecutor.map` (input-order results, sharing one sync client across the pool, latency-not-token win, and the shared-prefix cache-killer); the three distinct "subagent" products and when each applies
- [[tool-failure-taxonomy]] — the three dispositions for a failing tool call
  (retry locally / report to the model with `is_error` / abort loudly), the
  `is_error` wire contract and what a good error message looks like, and
  `strict: true` as prevention for one whole error class
- [[strict-tool-use]] — the prevention half in full: `strict: true` is a
  top-level tool key, GA since 2026-01-29 with **no beta header**, supported on
  `claude-haiku-4-5` (matrix now published), the allowed/rejected JSON Schema
  subset (`additionalProperties: false` mandatory, no numeric/length/`pattern`
  constraints), 24h grammar cache keyed on schema structure + tool set, what it
  does *not* override (`refusal` / `max_tokens`), and the SDK path
  (`beta_tool(strict=True)` → `.to_dict()` → `tool_runner`, verified in
  `anthropic==1.3.0`)
- [[tool-search]] — `defer_loading` + `tool_search_tool_{regex,bm25}_20251119`: stable/no beta, deferred defs still sent each request, `server_tool_use`/`tool_search_tool_result` wire shape, never answer `srvtoolu_` ids, 200-with-error codes, cache-safe
- [[message-batches]] — Batches API: endpoints, status values, four result types, any-order results (join on `custom_id`), deferred validation, 50% pricing, unsupported params
- [[programmatic-tool-calling]] — `allowed_callers` + `code_execution_20260120`: caller-tagged `tool_use` pause/resume, tool_result-only replies, container id threading, ~270s timeout surfacing in stderr, incompatibilities, when it costs more
- [[web-fetch]] — `web_fetch` server tool: versions, errors as HTTP 200, URL-provenance rule and the echoing-tool `url_sources` gotcha
- [[citations]] — document `citations`, the three location shapes and their indexing, `citations_delta`, 400 with structured outputs, and the unverified exact-slice claim
- [[anthropic-python-sdk]] — SDK basics: client, `messages.create`, response shape
- [[sdk-retry-behavior]] — the *other* retry layer: source-verified SDK transport
  retry defaults, which statuses retry, `retry-after` handling and its ≤60s
  clamp, the wrong jitter comment, and the status → exception table
- [[anthropic-api-2026-10-21]] — the 2026-10-21 API version + Python SDK 2.x breaking changes (sampling params 400, `MessageParam(...)` TypeError, Bearer auth, one credential per client) and why open-ended `anthropic>=` pins are exposed
- [[anthropic-models]] — current model IDs and prices (re-check, don't guess)
- [[token-counting-gate]] — `count_tokens` as a pre-send budget gate for the tool loop: endpoint/response, estimate caveat, free + separate rate limits, tokenizer and no-cache gotchas
- [[context-editing]] — keeping a long tool loop inside the context budget
  server-side: the three `context_management` strategies and their two betas,
  the source-verified `clear_tool_uses_20250919` field shapes (including the
  two `trigger` forms and `clear_tool_inputs` being more than a bool), the
  all-or-nothing `clear_at_least` and cache-invalidation tradeoffs, and the
  free `count_tokens` preview path — plus the asymmetry that trips people up
  (`count_tokens` returns `original_input_tokens` only, never `applied_edits`);
  and the simpler `clear_thinking_20251015` sibling (`keep` only, no trigger,
  fires unconditionally, thinking-edit-first ordering) with its measurement
  gotcha — last-turn-only models strip prior thinking before counting, so
  preview it on a keep-all model like `claude-sonnet-5` or the saving reads ~0
- [[compaction]] — the *summarize* sibling: the `compact_20260112` edit's four
  fields and its 50k-token trigger floor, `pause_after_compaction` +
  `stop_reason: "compaction"`, the three ways to detect it (never
  `applied_edits`), the null-summary failure mode both vendors' example
  snippets crash on, `encrypted_content` round-tripping, why top-level
  `usage.input_tokens` under-reports the bill, and why Haiku can't run it
- [[memory-tool]] — the client-side `memory_20250818` tool: exact declaration (no
  beta header), the six commands and documented return strings, `create`-overwrites
  quirk, and why the handler (path containment on every path field) is the
  security boundary
- [[prompt-caching]] — where `cache_control` breakpoints go in a message list
  that grows every turn: the 4-breakpoint cap, the 20-block lookback, the
  tools/system/rolling/anchor layout for a hand-written tool loop, per-model
  minimum cacheable prefix (Haiku 4.5 wants 4,096), the
  `cache_creation_input_tokens` / `cache_read_input_tokens` / `input_tokens`
  identity and the 1.25×/0.10× multipliers, why `count_tokens` can't preview it
  for $0, the practitioner cache-killers (incl. parallel fan-out sharing a
  prefix — N writes, 0 reads), the direct tension with [[context-editing]],
  and the 1-hour TTL's `"5m"`/`"1h"` string wire form, 2× write multiplier,
  the nested `cache_creation.ephemeral_{5m,1h}_input_tokens` proof-not-pricing
  role, and the Claude-Code-CLI-default practitioner gotcha (re-verified
  2026-09-16, unchanged since 2026-08-29)

## Skills
- [[agent-skills]] — `SKILL.md` anatomy: progressive disclosure (3 load
  tiers), the documented/checkable frontmatter rules, the model-invocation
  trigger contract, Claude-Code-vs-API skill differences, what is/isn't
  offline-testable, the `${CLAUDE_SKILL_DIR}` + `allowed-tools` mechanism
  for a bundled script to run without a permission prompt (version-gate
  claim corrected 2026-08-16 — no longer documented — and a still-open bug
  report; **verified live 2026-08-16 on 2.1.221 — the single-token
  space-suffix form does suppress the prompt**, via headless mode's
  deterministic deny behavior, plus the captured `stream-json` shape of a
  denied tool call), and
  Level-3 reference files: the one-level-deep rule, TOC-for->100-lines as a
  soft/inconsistently-followed recommendation (verified against Anthropic's
  own shipped `pdf` skill), and the two reference-syntax styles seen in the
  wild (markdown links vs. bare filename mentions)

## MCP
- [[mcp-python-sdk]] — v2 `MCPServer`/`Client` API (v1's `FastMCP` import is
  gone), stdio-as-default-transport, the stdout-is-the-wire gotcha, in-memory
  `Client` testing, the tool-error-vs-protocol-error failure model, and
  `async def` tools + injecting `httpx.MockTransport` to test I/O-doing
  tools offline
- [[hn-algolia-api]] — live-verified endpoint/param/response reference for
  the Hacker News Algolia Search API, and its real gotcha: error bodies are
  sometimes HTML not JSON
- [[claude-code-mcp-connection]] — connecting a server to the real Claude
  Code host (not the SDK's in-memory `Client`): the three registration
  scopes, the `.mcp.json` pending-approval workflow and a settings-file
  reliability gap verified live in this repo, and the
  `--bare --strict-mcp-config --mcp-config ... --output-format
  stream-json --verbose` recipe for a scriptable end-to-end check,
  including the `mcp__<server>__<tool>` naming convention and the
  `stream-json` event shapes to assert on
- [[mcp-tool-annotations]] — the four behavioral hints, their spec defaults (unannotated = destructive + open-world), untrusted-advice status, and the SDK 2.x `ToolAnnotations` shape (unset = `None`)
- [[mcp-resources]] — resources vs tools: application-driven vs
  model-driven, separate list/read RPCs + resource templates, "listing never
  executes the function" (verified against SDK source), the opposite
  failure shape (resources raise `MCPError` on the client, tools don't), and
  how Claude Code actually surfaces resources today (`@`-mention +
  synthetic list/read tools, verified against current docs, not stale
  GitHub issues)
- [[mcp-mrtr]] — MCP 2026-07-28 stateless core + Multi Round-Trip Requests (`input_required` / `inputResponses`), headers, deprecations, and the SDK 2.3.0 surface (`Resolve`/`Elicit`, `Client(mode=)`)

## Cross-cutting patterns & gotchas
- Testing agent loops offline: inject a fake client (see [[tool-use-loop]]);
  for a streaming loop, the same trick applies one layer down — replay a
  scripted list of fake SSE events through a pure accumulator, and fake
  `client.messages.stream()`'s context-manager protocol for the full loop
  (see [[streaming-tool-use]])
- Testing retry/backoff logic offline: inject `sleep` and `jitter` as parameters
  and keep the policy a pure function, so the test is instant and deterministic
  (see [[tool-failure-taxonomy]])
- Testing typed tools offline: schema generation + Pydantic validation are pure
  local code, no fake client needed (see [[typed-tool-registry]])
- Verifying an API behaviour for $0: `count_tokens` is free, rate-limited
  independently of message creation, and accepts several of the same request
  params — so effects that show up in the input prefix (context editing, prompt
  size) can be measured for real without a billed generation
  (see [[context-editing]]) — but only for effects the endpoint reproduces:
  it applies existing compaction blocks and will **not** trigger new ones, so
  compaction cannot be previewed for $0 (see [[compaction]]); likewise it runs
  no caching logic and returns no cache fields, so prompt caching can't be
  previewed for $0 either (see [[prompt-caching]])
- Testing MCP servers offline: connect the SDK's in-memory `Client` straight
  to the server object, no subprocess/host needed (see [[mcp-python-sdk]]);
  for tools that do real outbound HTTP, that's only enough to test
  registration/schema — test the I/O-doing function itself by injecting an
  `httpx.MockTransport`-backed client (see [[mcp-python-sdk]], [[hn-algolia-api]])
- Testing an MCP server against the *real* Claude Code host (not the SDK
  client): the in-memory `Client` above can't prove this — it needs a real,
  billed `claude` CLI invocation with `--mcp-config`/`--strict-mcp-config`/
  `--bare` and parsing the `stream-json` transcript (see
  [[claude-code-mcp-connection]])
- [[bash-3.2-testable-scripts]] — the same inject-the-side-effect idea in shell:
  macOS ships only bash 3.2 (so no bash-4 syntax in pipeline scripts), passing a
  *function name* and calling it indirectly is what makes orchestration testable
  offline, why a fake must mutate real state rather than a counter, the
  `grep -c`-exits-1-on-zero-matches trap, and why plain bash beats adding `bats`

## Repo hygiene & self-verification
- [[pipeline-claim-lifecycle]] — how a `BACKLOG.md` claim moves through a night
  and the *three* places it is silently lost: a failed cycle's
  `snapshot_dirty_main` + `reset_to_clean_main` releases the claim with no PR
  for `gh pr list` to find (fixed by `reconcile_stranded_claims`); the
  replenishment gate is satisfied by the researcher's own empty-backlog
  fallback (so it has never once fired); and a *successful* cycle never
  rewrote its own `[building]` line to `[done #N]`, so a shipped item read as
  in-progress until a human caught it — five times, most recently PR #41
  (fixed 2026-09-10 by `reconcile_shipped_claim` + `backlog_mark_done`, the
  mirror of the stranded-claim fix, including why `git merge-base` cannot
  recover a *merged* PR's claim the way it recovers a stranded branch's).
  Plus the literal `^- \[ \]` counting contract, now consolidated to a single
  executable copy at `.pipeline/backlog.sh:39`, and why the surrounding
  `|| true` is load-bearing
- [[doc-transcript-drift]] — READMEs that paste program output rot silently;
  why diff-scoped nightly review structurally cannot catch an invariant
  spanning two files that are never edited together, the MATCH / DRIFT /
  **UNRUNNABLE** verdict taxonomy a transcript checker needs (a missing
  dependency is not drift), why exact-match-with-no-`--update`-flag is the
  point rather than a limitation (Go/doctest precedent), and the repo-wide
  sweep design (2026-09-09): the "last `*.py` token in the preceding fenced
  block" command rule, the `<!-- transcript-check: skip -->` opt-out directive
  for billed live transcripts, and how a DRIFT reaches the backlog through
  `health.sh`'s existing `- FAIL` parsing with no bash change
- [[health-finding-parsers]] — `health_findings`/`pipeline_findings`'s wire
  contract with the agents that write their input: a parser comment claiming
  "`(none)` needs no special case, it doesn't begin with `- `" was false
  against the pipeline-observer's own worked template (which bullets it),
  found live via a contentless `(none)` item filed to `BACKLOG.md` on
  2026-09-02; the exact-match-not-prefix fix; which sections are structurally
  immune by construction (`- FAIL `/`- ABORTED `/`- PARTIAL ` prefixes) versus
  exposed (the generic `- `-only sections); and why the test suite's own
  healthy-case fixtures made the identical narrow assumption the bug depended on
- [[pipeline-run-log-shapes]] — the OK / PARTIAL / ABORTED(-with-message) /
  ABORTED(-silent) taxonomy of how a `logs/run-*.log` actually ends, a real
  silent-death incident (`run-2026-08-29_114701.log`) that disproves the
  pipeline-observer's own "abort lines end with `Aborting.`" assumption, and
  the empirical result (bash 3.2, this machine) that a `trap` cannot fix the
  silent shape because bash defers a pending trap until the foreground child
  it's blocked on returns — and can never fire against a same-process-group
  `SIGKILL` at all
- [[print-mode-background-ceiling]] — `claude -p` 600s idle-wait ceiling on background tasks: exits 0 on kill, `=0` override, and why a grep for the `export` line is not proof (`env -i` allowlists and subshell exports drop it)
- [[network-preflight-retry]] — why `curl --retry`/`--retry-all-errors` don't
  fit the nightly network preflight's actual failure shape (DNS/connection
  failure, not an HTTP error code) and curl's own docs recommend scripting it
  instead; the bash port of `tool-error-policy`'s `backoff_delay` formula
  minus jitter (no peer callers to desynchronize from); reusing the
  inject-`check_reachable`-and-`sleep`-as-fakes idiom to test the retry loop
  offline; why enriching the abort message is safe given how the classifier
  actually reads a log (last line + `Aborting.` suffix, never the message
  text); and a second confirmed instance of "a log line can be about a
  different night" grepping `logs/run-*.log` directly
- [[backlog-health-finding-starvation]] - why 47 stale `[ ]` health findings keep the backlog looking stocked and the researcher on noise; marker choice for closing them
- [[npm-ci-peer-dep-lock-drift]] - why `npm ci` fails when a lock lacks peer deps, and the safe fix
- [[tardyai-external-project]] - TardyAI external target: router tests, directions, corridor graph, and (m5) Room Finder via NavRouter facts, (m6) doorway placement (injected `c3` global, coordinate spaces), (m7) re-probe stale premises, routeToRoom vs UI search path, resuming from unshipped cycle branches

## Hooks
- [[claude-code-hooks]] — PreToolUse contract: payload fields, exit 2 vs JSON deny, exit 1 fails open, silence is not approval
- [[claude-code-allowed-tools-rules]] — `--allowedTools` rule syntax gotchas: silently skipped unanchored globs, `:*` only at end, bare `Bash` = everything, tomllib 3.14-only error attrs
- [[claude-code-plugins]] — plugin manifest contract, path rules, validate command, cache-copy caveat
- [[claude-code-plugin-agents-hooks]] — what plugin agents cannot set (`permissionMode`/`hooks`/`mcpServers` ignored), `bin/` on PATH, hooks.json wrapper, `agent_type` in payload, unverified `-p` behaviour (nightloop m8)
- [[mcp-streamable-http]] — serving MCP over HTTP in SDK 2.x: `streamable_http_app()`, the localhost-only Host allowlist that 421s a first deploy, mounted-lifespan trap, sessionless vs legacy eras, `httpx2` client
- [[gates-port-python]] - verdict and freshness gate edge cases for the Python port (nightloop m2): line-split trap, no mtime truncation, STALE vs MISSING
- [[cycle-orchestration-gates]] - what a night loop must guarantee (nightloop m4): clear handoff files first, recover after every cycle to a unique branch, stop on usage limit by text on `CLI_ERROR` only
- [[shipping-a-cycle]] - push only your own branch, `branch -f main` after a pushed snapshot, ahead-of-origin leak, `gh pr create` flags, mergeable values unverified (nightloop m5)
- [[claude-p-phase-contract]] - what a runner may rely on from `claude -p --output-format json` (nightloop m3): success = rc 0 and not is_error, optional fields, prompt-before-variadic-flags, no `--bare` with hooks
- [[launchd-scheduling]] - StartCalendarInterval wildcards, missed-job coalescing, no power-state guarantee (Dark Wake), bootstrap/bootout status-5 idempotence, plistlib rendering (nightloop m9)
- [[github-actions-scheduling]] - cron is UTC/default-branch/can be dropped, API key outranks OAuth token in `claude -p`, GITHUB_TOKEN PRs don't trigger CI, fetch-depth 0, pin CLI + source SHA, job-time budget (nightloop m10)
- [[nightloop-gate-stats]] - deriving per-gate "ran / blocked" counts from metrics lines (nightloop m7): null state is not a block, NONE is ungated, print the window size, dry run = same argv, no runner
- [[nightloop-reviewer-benchmark]] - catch rate AND false-positive rate with Wilson intervals, right-reason patterns, UNGRADED trials, temp-repo trials, template-hash freshness (nightloop m11, researched)
- [[nightloop-docs-drift-guard]] - docs that can't drift (nightloop m12): derive tested facts from code, cite a source per incident or say "no recorded incident", state what isn't ported
- [[nightloop-claim-wiring]] - wiring claim reconciliation into a night (nightloop m7b): the shipped half needs a merged PR, pathspec-only backlog commit, step after each recovery
