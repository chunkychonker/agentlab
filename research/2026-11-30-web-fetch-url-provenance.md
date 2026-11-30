# Web fetch tool: URL provenance and typed fetch outcomes (2026-11-30)

## Backlog selection

The only plain `[ ]` feature items were "Cross-model review" and "Held-out acceptance
tests". Both are stranded: `cycle/2026-11-27-unshipped-022347-1` and
`cycle/2026-11-28-unshipped-021054-1` already hold their research and builds, awaiting a
human merge decision. Re-researching them would repeat the PR #5/#6 mistake. No open PRs.
The remaining `[ ]` items are health findings, not features. So, as earlier cycles did, I
filed a new item (`BACKLOG.md`, "Server tools") and claimed it as `[researching]`.
The knowledge base has no coverage of the server-side `web_fetch` tool.

## Question

What does the Claude API `web_fetch` server tool guarantee about which URLs it will fetch
and how failures are reported, and can the lab model both offline as pure functions?

## Findings

Source: the official web fetch tool docs,
<https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-fetch-tool>
(fetched 2026-11-30; status "stable", anthropic-version `2026-10-21`).

- **Server tool.** The API fetches during the request. You return no `tool_result`.
  Exception: if Claude calls web fetch and a client tool in the same parallel group, the
  response comes back `stop_reason: "tool_use"` before the fetch has run, and the fetch runs
  when you send back the client `tool_result`s. Long turns can also end in `pause_turn`.
- **Versions.** `web_fetch_20250910` (basic), `web_fetch_20260209` (dynamic filtering),
  `web_fetch_20260309` (adds `use_cache`), `web_fetch_20260318` (adds `response_inclusion`).
  Dynamic filtering needs Claude 4.6 or later and runs on code execution, which the API
  enables automatically. It is not ZDR/HIPAA eligible. No beta header appears in the docs.
- **Parameters:** `max_uses` (no default; failed fetches count; spans a `pause_turn` turn),
  `allowed_domains` XOR `blocked_domains`, `citations: {enabled}` (off by default, unlike
  web search), `max_content_tokens` (approximate; text only, not PDFs),
  `url_sources`, `use_cache` (>= 20260309), `response_inclusion: "full"|"excluded"` (>= 20260318).
- **Errors arrive as HTTP 200.** The result block is
  `web_fetch_tool_result` with `content.type == "web_fetch_tool_result_error"` and an
  `error_code`: `invalid_tool_input`, `url_too_long` (250 chars), `url_not_allowed`,
  `url_not_in_prior_context`, `url_not_accessible`, `too_many_requests`,
  `unsupported_content_type` (text, HTML, PDF only), `content_too_large`,
  `max_uses_exceeded`, `unavailable`. Claude sees the error and continues, so a caller
  that only checks the status code never notices. Success is
  `web_fetch_result` with `url`, `retrieved_at`, and a `document` block (`text/plain`, or
  base64 `application/pdf`).
- **URL provenance rule (the interesting part).** Claude can fetch only URLs that already
  appeared in: user messages, client-side tool results, or earlier web search/fetch results.
  Not fetchable: URLs only in Claude's own output, only in the system prompt, or only in
  results of other server tools (code execution, MCP connector, tool search). URLs that
  look like they contain a credential are refused (`url_not_allowed`) unless the credential
  is in the system prompt or user message text. A credential only in a tool result does
  not count. `url_sources` (keys `user_input`, `client_tool_results`, `server_tool_results`;
  types `all`/`none`, plus `only`/`except` with `tool_reference` names for the tool-result
  keys) can narrow this. It works on every version. Excluded-only URLs give
  `url_not_in_prior_context`. A subtle default: client tool results count even when they
  merely echo text Claude wrote (a `run_code` tool printing its input), so the exfiltration
  guard has a hole unless you set `url_sources` yourself.
- **Security stance.** The docs warn of data exfiltration when untrusted input meets
  sensitive data, and recommend `max_uses`, `allowed_domains` and `url_sources`.
- **Cost.** No extra charge, only tokens: roughly 2.5k tokens for a 10 kB page, 25k for
  100 kB, 125k for a 500 kB PDF.
- Not checked: model ids. This builds nothing that needs one in the offline part. The live
  step must take the id from the `claude-api` skill rather than from this note (the docs
  page lists `claude-sonnet-5-5` and `claude-haiku-5-5` as supported).

## Build proposal

**Increment:** `examples/web-fetch-url-provenance/` (no existing or in-flight directory
with this name).

**Intent.** Make the web-fetch contract checkable: a pure local model of the URL
provenance rule, a typed parser that turns a response's `content` into per-fetch outcomes
(so a 200 with an embedded error cannot be mistaken for success), and a tool-definition
builder that rejects invalid parameter combinations before the API does. Out of scope:
dynamic filtering internals, `pause_turn` resumption (see `examples/programmatic-tool-loop/`),
citations verification (see `examples/citation-verifier/`), and any claim that the local
model equals the server's real validator.

**Files (small, one concern each).**
- `tooldef.py`: `build_web_fetch_tool(version, *, max_uses, allowed_domains, blocked_domains, url_sources, citations, max_content_tokens, use_cache, response_inclusion) -> dict`. Raises `ValueError` for: both domain lists set; `use_cache` with a version older than `20260309`; `response_inclusion` with a version older than `20260318`; `max_uses < 1`; unknown version. Version constants are named once and compared by date suffix.
- `provenance.py`: pure `fetchable(url, history, system_prompt, url_sources) -> Verdict` where `Verdict` is a frozen dataclass or enum: `ALLOWED` or `Refused(code)` using the docs' codes (`url_not_in_prior_context`, `url_not_allowed` for credential-looking URLs, `url_too_long` over 250 characters, `invalid_tool_input` for a non-http(s) scheme). `history` is a list of message dicts. The model extracts URLs from user text, `tool_result` blocks, and `web_fetch_tool_result`/web search results. It deliberately ignores assistant text, the system prompt, and results of `code_execution`/MCP/tool-search server tools. Credential heuristic: query keys such as `key`, `token`, `password`, `api_key`, `secret`. State in the README that this is an approximation.
- `outcomes.py`: pure `parse_fetches(content: list[dict]) -> list[FetchOutcome]` pairing each `server_tool_use` (name `web_fetch`) with its `web_fetch_tool_result` by `tool_use_id`. `FetchOutcome` is a sum type, `Fetched(url, retrieved_at, media_type, chars)` or `FetchFailed(url, error_code)`. A `server_tool_use` with no result is `FetchFailed(url, "missing_result")`. It raises `ValueError` on a result whose id matches no call, or on an unknown content type. It never returns a default.
- `run_live.py`: opt-in shell, needs `ANTHROPIC_API_KEY`, prints outcomes for one request containing one URL in the user message and `max_uses: 1`. Pin the model by a `MODEL` constant read from the `claude-api` skill. It is billed (cents, since the page is small) and must be marked opted out of the README transcript sweep (`examples/readme-transcript-check/`).
- `test_*.py`: stdlib `unittest`, no key, no network.

**Acceptance criteria (offline, checkable).**
1. `build_web_fetch_tool` returns exactly `{"type": "web_fetch_20260318", "name": "web_fetch"}` plus only the keys passed, and each of the four invalid combinations above raises `ValueError`.
2. A URL in a user message is allowed. The same URL appearing only in assistant text, only in the system prompt, or only in a `code_execution` server result is refused with `url_not_in_prior_context`.
3. A URL appearing only in a client `tool_result` is allowed by default, and refused when `url_sources={"client_tool_results": {"type": "none"}}`. A fixture where a `run_code` tool echoes Claude's URL shows the default hole, and `except` on `run_code` closes it.
4. A URL with `?api_key=...` is refused with `url_not_allowed` unless the same string is in a user message.
5. `parse_fetches` on three hand-built fixtures (success text, success PDF base64, error `url_not_accessible`) yields `Fetched`, `Fetched`, `FetchFailed` respectively, in order. An orphan `server_tool_use` yields `missing_result`. An orphan result raises.
6. Live step (human-run, optional): one fetch of a stable public URL shows `Fetched` with `server_tool_use.web_fetch_requests == 1` in usage. A second request with the URL moved to the system prompt only should be reported as observed (probably `url_not_in_prior_context`). Record the real behaviour in the README and correct `knowledge/web-fetch.md` if it differs.

**Failure domain.** Offline code only; the live script is read-only against the API. A wrong local model would only mislead readers, hence the README caveat and criterion 6.

## Open questions

- Whether the local provenance model matches the server on edge cases (redirects, URL normalization, trailing slashes). The docs do not say. The live probe covers only two cases.
- Exact `web_fetch_tool_result` shape when dynamic filtering is on and the fetch ran inside code execution. It is not shown in the page as fetched, so the parser rejects or ignores nested results, and the README should say so.
- The docs page lists `claude-fable-*`/`claude-mythos-*` ids I could not verify elsewhere. Use the `claude-api` skill for the live model id.
- Anything embedded in the fetched page is untrusted. No fetched page told me to run anything.
