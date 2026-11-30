# Web fetch: URL provenance and typed fetch outcomes

The Claude API's `web_fetch` server tool fetches a page during the request.
Two things in its contract are easy to get wrong in code:

1. **Failures arrive inside an HTTP 200.** A fetch that failed is a
   `web_fetch_tool_result` whose content is a `web_fetch_tool_result_error`
   with an `error_code`. Claude sees the error and carries on, so a caller
   that checks only the status code never notices.
2. **Claude can only fetch URLs that are already in the conversation.** That
   means URLs in user messages, client tool results, or earlier web search or
   fetch results. A URL that appears only in Claude's own output, the system
   prompt, or a code execution/MCP/tool search result is refused. By default a
   client tool that echoes Claude's text (a `run_code` tool printing its input)
   still counts as a source, so the exfiltration guard has a hole unless you
   set `url_sources`.

This example makes both checkable offline. It has a typed parser that turns
response content into one `Fetched` or `FetchFailed` per call, a pure local
model of the provenance rule, and a tool-definition builder that rejects
invalid combinations before the API sees them.

From the research note:
[`research/2026-11-30-web-fetch-url-provenance.md`](../../research/2026-11-30-web-fetch-url-provenance.md).
Knowledge entry: [`knowledge/web-fetch.md`](../../knowledge/web-fetch.md).
Docs: <https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-fetch-tool>
(re-read for this build on 2026-11-30, for the exact `url_sources` and result shapes).

> **The local provenance model is an approximation, not the server's
> validator.** The URL extraction, the exact-match rule, the credential
> heuristic and the order of checks are all guesses. The docs describe the rule
> but not its implementation. Domain filtering is not modelled. Use it to
> reason about a conversation's shape, not to predict the server byte for byte.

## Design (layers 1-3)

- **Intent:** model the web_fetch contract as pure functions so that a
  200-with-error can't pass as success, an unfetchable URL can be spotted
  before the request, and a bad tool definition fails locally. Out of scope:
  dynamic filtering internals, `pause_turn` resumption
  ([`../programmatic-tool-loop/`](../programmatic-tool-loop/)), citation
  verification ([`../citation-verifier/`](../citation-verifier/)), domain
  filtering in the provenance model, and checking that `url_sources` tool
  names match the request's `tools` array.
- **Spec:** the research note's acceptance criteria C1-C6. Every test's
  docstring starts with the criterion it checks. Failure modes are listed in
  each public function's docstring.
- **Interfaces:**
  - `tooldef.build_web_fetch_tool(version=LATEST, *, max_uses, allowed_domains, blocked_domains, url_sources: UrlSources, citations: bool, max_content_tokens, use_cache: bool, response_inclusion) -> dict`
  - `url_sources.UrlSources(user_input: All|Nothing|None, client_tool_results: SourceFilter|None, server_tool_results: SourceFilter|None)`, with `SourceFilter = All | Nothing | Only(tools) | Except(tools)`, `.from_param(dict)`, `.to_param() -> dict`
  - `provenance.fetchable(url, history, *, system_prompt="", url_sources=UrlSources()) -> Allowed(via) | Refused(code, reason)`
  - `outcomes.parse_fetches(content) -> list[Fetched(url, retrieved_at, media_type, chars) | FetchFailed(url, error_code: FetchError)]`

| File | One job |
|------|---------|
| `tooldef.py` | Builds a web_fetch tool definition, rejecting combinations the API refuses. Pure. |
| `url_sources.py` | The typed form of the `url_sources` parameter, converted to and from JSON. Pure. |
| `sightings.py` | Lists where each URL appears in a conversation history. Pure. |
| `provenance.py` | Decides locally whether web_fetch would accept a URL. Pure. |
| `outcomes.py` | Turns response content into one typed outcome per web_fetch call. Pure. |
| `run_live.py` | Live shell: reads the key, holds `MODEL`, sends two probes, prints the outcomes. |
| `run_tests.py` | Runs the `test_*.py` files and prints one stable line per test. |

## Run the self-test (no API key, no network, stdlib only)

```bash
cd examples/web-fetch-url-provenance
python3 run_tests.py
```

Expected output:

```
ok  C1 no arguments gives exactly {type: web_fetch_20260318, name: web_fetch}
ok  C1 the docs' basic-version example definition is reproduced key for key
ok  C1 each argument adds exactly its own key and nothing else
ok  C1 both domain lists, use_cache before 20260309, response_inclusion before 20260318, max_uses < 1 all raise
ok  C1 an unknown version string raises instead of being sent
ok  C1 use_cache is accepted from 20260309 and response_inclusion from 20260318 (boundaries)
ok  C1 True as max_uses, a bare string as a domain list, and bad enum values raise
ok  url_sources: all/none/only/except admit exactly the tools they should
ok  url_sources: the docs' 'except run_code' example parses and serialises back unchanged
ok  url_sources: a tool filter on user_input, foreign server names, empty or malformed filters raise
ok  url_sources: an unset key reads as 'all' and is not serialised
ok  C2 image blocks next to the URL, in user content or a tool_result, are skipped without error
ok  C2 a URL that is only a prefix of a sighted URL is not in context; trailing punctuation is trimmed
ok  C2 a URL in a user message is allowed, via user_input
ok  C2 a URL only in Claude's tool_use input is not a source (it is Claude's output)
ok  C2 a URL only in Claude's own text is url_not_in_prior_context
ok  C2 a URL only in a code_execution, MCP or tool_search result is url_not_in_prior_context
ok  C2 a URL only in the system prompt is url_not_in_prior_context
ok  C2 url_sources user_input none makes a user-message URL url_not_in_prior_context
ok  C3 a URL only in a client tool_result is allowed by default and refused under client_tool_results none
ok  C3 URLs in earlier web_fetch/web_search results are allowed; server_tool_results except web_fetch refuses one
ok  C3 a run_code tool echoing Claude's own URL makes it fetchable by default (the hole)
ok  C3 except run_code refuses the echoed URL but still admits another tool's result
ok  C4 a credential provided in the system prompt lets a tool-result URL carrying it through
ok  C4 the same ?api_key= URL is allowed when the user message contains it
ok  C4 a ?api_key= URL only in a tool result is url_not_allowed
ok  C4 token=, password= and user:pass@ in a tool-result URL are each url_not_allowed
ok  input: a system-role message, an unknown block type or an unmatched tool_result raises ValueError
ok  input: ftp://, a relative path and a broken IPv6 host are invalid_tool_input
ok  input: a 251-character URL is url_too_long even when the user typed it; 250 is fine
ok  C5 a web_fetch call with no result is FetchFailed(url, missing_result)
ok  C5 all ten documented error codes parse to FetchFailed; an unknown or the local-only code raises
ok  C5 an unknown content type, a missing document, a duplicate id or a call without a url raises
ok  C5 web_search calls and results produce no outcomes and do not count as orphans
ok  C5 results are paired by tool_use_id, so reordered results still land on their calls
ok  C5 a result whose tool_use_id matches no web_fetch call raises ValueError
ok  C5 success text, success PDF, url_not_accessible give Fetched, Fetched, FetchFailed in order
ok  C6 a missing usage.server_tool_use is reported as 'absent', never as 0
ok  C6 the local model predicts probe 1 allowed and probe 2 url_not_in_prior_context
ok  C6 without ANTHROPIC_API_KEY the live probe prints a skip note and exits 0
ok  C6 a probe is clean only with end_turn, one Fetched and web_fetch_requests == 1

All 41 self-tests passed.
```

`python3 -m unittest` runs the same 41 tests. It writes to stderr and adds a
timing line, which is why the README transcribes `run_tests.py` instead.

**Mutation check (by hand, during the build).** 13 bugs were injected one at a
time into a scratch copy. Two survived the first suite: `web_fetch_requests`
returning 0 instead of `None` for a missing counter, and image blocks raising
instead of being skipped. Both now have tests, and all 13 fail the suite:

- treating assistant text as a source
- skipping the credential check
- `Except` admitting everything
- ignoring orphan results
- disabling the version gates
- substring instead of whole-URL matching
- counting code execution results as a source
- the counter defaulting to 0
- a `>=` off-by-one on the 250-character limit
- `chars` always 0
- image blocks raising
- allowing both domain lists
- ignoring credentials given in the system prompt

## Run it live (optional, needs a key, billed: two short Haiku calls)

```bash
cd examples/web-fetch-url-provenance
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...
python3 run_live.py
```

It sends two requests with `web_fetch_20250910` and `max_uses: 1`. Each prints
the local model's prediction beside what the API actually did:

1. `https://example.com/` in the user message. It exits 1 unless the result is
   `stop_reason: end_turn`, exactly one `Fetched`, and
   `usage.server_tool_use.web_fetch_requests == 1`.
2. The same URL only in the system prompt. This one is reported, not judged.
   The docs don't say whether Claude tries the fetch and gets
   `url_not_in_prior_context` or doesn't try at all, and either is a
   legitimate answer.

The basic version is used on purpose. With dynamic filtering (`20260209` and
later), Claude may fetch from inside code execution, and that result shape was
not in the docs as fetched (see Known limits).

**Not run live for this build.** No `ANTHROPIC_API_KEY` was available. Criterion
6 (the real behaviour of probe 2) is still open, and `knowledge/web-fetch.md`
is unchanged. Two things were run:

- the no-key path (`skip: ...`, exit 0), which is also a test;
- `run_live.main()` through the real `anthropic==2.6.0` SDK against a local
  fake HTTP server (`ANTHROPIC_BASE_URL` pointed at it). That server returned
  the docs' response shapes. The SDK sent
  `[{'type': 'web_fetch_20250910', 'name': 'web_fetch', 'max_uses': 1}]` and
  sent the system prompt only for probe 2. `model_dump()` kept
  `server_tool_use`, `web_fetch_tool_result` and
  `usage.server_tool_use.web_fetch_requests` intact, so `parse_fetches` got
  what it expects, and the run exited 0. This proves the plumbing, not the
  server's behaviour. The fake server was a scratch script and is not part of
  the example.

**Transcript sweep.** There is no live transcript in this README, so there is
nothing to opt out of. The only block marked as expected output is the offline
one. [`readme-transcript-check`](../readme-transcript-check/)'s sweep picks the
`*.py` token from the block just above that one, which is `run_tests.py`, so it
can never select the billed `run_live.py`. If someone later adds a live
transcript, it needs a `transcript-check: skip` directive, and the README can
then have only one marked block.

## Decisions and assumptions

- **`url_sources` is a type, not a dict.** `user_input` accepts only
  `All`/`Nothing`. `Only`/`Except` need a non-empty set of names. A
  `server_tool_results` filter may name only `web_search`/`web_fetch`. Each of
  these limits comes from the docs, and a value that breaks one cannot be
  constructed. An unset key is `None` and is left out of the JSON, so the
  docs' examples round-trip exactly.
- **Order of checks:** malformed input, then length, then provenance, then
  credentials. The docs give no order. A URL that fails two checks gets the
  first code in this order. The server might report the other one.
- **Matching is whole-URL and exact**, after trimming trailing `.,;:!?`. No
  normalization: trailing slashes, case, percent-encoding and redirects are
  not modelled. `https://example.com/a` is not "in context" just because
  `https://example.com/article` is.
- **Credential heuristic:** a non-empty value for query key `key`, `api_key`,
  `apikey`, `token`, `access_token`, `password`, `secret` or `client_secret`
  (case-insensitive), or a password in `user:pass@`. It counts as "provided"
  if it appears in the system prompt or in user text. Tool results don't
  count, as the docs say. User text is read for credentials even when
  `url_sources` turns `user_input` off. The docs don't cover that case.
- **Earlier web_fetch results** contribute their `url` and any URL in a text
  document's body. Base64 PDFs contribute only their `url`. Web search results
  contribute each item's `url`. Error results contribute nothing.
- **Unknown blocks raise.** `sightings` knows the user blocks `text`,
  `tool_result` and `image`, and the assistant blocks that are Claude's own
  output (`text`, `thinking`, `tool_use`, `server_tool_use`, ...). It also
  knows the server results the docs list. Anything else, including a user
  `document` block, raises `ValueError`. Treating an unknown block as "no URLs
  here" would quietly make the model stricter than the server.
- **`FetchFailed.url` is the URL Claude asked for**, because an error result
  carries no URL. `Fetched.url` is the URL in the result.
  `Fetched.chars` is `len(source.data)`: characters for text, base64
  characters for a PDF.
- **`missing_result` is local.** It is the one `FetchError` member that is not
  an API code. A response that sends it as an `error_code` is rejected.
  Unknown error codes raise too, so a new server code fails loudly. That is a
  deliberate trade against forward compatibility.
- **Model.** `MODEL = "claude-haiku-4-5"`, the cheapest model this repo
  already uses. The docs page lists `claude-haiku-4-5-20251001` as supported.
  The `claude-api` skill is not installed on this runner, so the id was not
  checked against it.

## Known limits

- **Not the real validator.** See the box at the top. The open questions in
  the research note (redirects, normalization, trailing slashes) are still
  open.
- **Dynamic filtering results.** With `20260209`+ Claude can call web_fetch
  from code execution. `parse_fetches` treats every `server_tool_use` named
  `web_fetch` the same way. If nested calls are shaped differently (a `caller`
  field, results inside the code execution block), they are either counted as
  direct calls or missed. That shape was not in the docs as fetched.
- **Domain filtering, org settings, robots.txt and private addresses** also
  produce `url_not_allowed` on the server. None of them is modelled.
- **The builder checks one tool.** The docs say `url_sources` names must match
  the request's `tools` array. That needs the whole request, and it isn't
  checked here.
