# Web fetch server tool

Facts from the official docs (fetched 2026-11-30; re-check before relying on them):

- `web_fetch` is a server tool. See [[programmatic-tool-calling]] for the `srvtoolu_` ids you must never answer, and [[tool-search]] for another server tool.
- Versions: `web_fetch_20250910`, `_20260209` (dynamic filtering), `_20260309` (`use_cache`), `_20260318` (`response_inclusion`). No beta header shown.
- Failures come back as **HTTP 200** with a `web_fetch_tool_result_error` block and an `error_code`. Check the block, not the status. Taxonomy context: [[tool-failure-taxonomy]].
- Provenance rule: only URLs already in user messages, client tool results, or earlier search/fetch results are fetchable. Not assistant output, not the system prompt, not code-execution/MCP/tool-search results. Credential-looking URLs are refused unless the credential is in the system prompt or a user message.
- Gotcha: client tool results count even when they echo Claude's own text, so an echoing tool is an exfiltration channel unless `url_sources` is set.
- Citations are off by default (unlike web search); see [[citations]]. No extra price beyond tokens.

Built in `examples/web-fetch-url-provenance/` (once shipped). The local provenance model there is an approximation, not the server's validator.
