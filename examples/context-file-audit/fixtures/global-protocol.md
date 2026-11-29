<!-- Fixture: the "Engineering Protocol" section of the owner's global
     ~/.claude/CLAUDE.md, copied verbatim on 2026-11-29 (lines 5-end; the
     tool-specific lines above it are omitted). Tests use this copy and never
     read the home file. It will drift from the live file; re-copy to refresh. -->

# Engineering Protocol

These rules apply to all code work unless the repo's own CLAUDE.md overrides them.

## 0. Before writing code

Work down these layers. Do not skip to implementation. For anything larger than a
single-function change, write layers 1-3 and **stop for review before layer 4**.

1. **Intent** — one paragraph: the problem, and what is explicitly out of scope.
2. **Behavioral spec** — inputs, outputs, invariants, failure modes, and
   acceptance criteria as concrete checkable statements.
3. **Interfaces** — type signatures / function stubs / schemas. No bodies.
4. **Implementation.**
5. **Tests** — written against the layer-2 criteria, not against layer-4 internals.

For trivial changes, state layers 1-3 in two or three lines inline and continue.
The point is that they exist and are auditable, not that they are long.

If the request is ambiguous at layer 1 or 2, ask instead of guessing. A wrong
assumption at layer 1 wastes every layer below it.

## 1. Separation of concerns

- Every module must be describable in one sentence containing no "and."
  If you cannot, split it.
- The test is *reasons to change*: two independent reasons to edit a file means
  two concerns. Business rules, persistence, transport, and presentation are
  always separate reasons.
- Prefer more small files with clear names over fewer large ones.

## 2. Coupling and surface area

- Export the minimum. Everything not part of the contract is private.
- Prefer narrow, explicit function signatures over wide config objects,
  mutable shared state, or inheritance hooks.
- Rank and minimize coupling in this order (worst last):
  name → type → position → meaning → timing/order.
  Never require callers to invoke things in a particular order without
  enforcing it in the type system or the API shape.
- Magic values are coupling-by-meaning. Use enums or named constants defined once.
- Coupling that crosses a process, network, or team boundary must be versioned
  and explicit. Coupling inside one file is acceptable.

## 3. Dependency direction

- Core logic never imports I/O. Database, HTTP, filesystem, model APIs, and
  clocks live at the edges behind interfaces that the core defines.
- Dependencies point inward. If the core needs an external capability, the core
  declares the interface and the edge implements it.
- Pure functions where possible; push side effects to the outermost layer
  ("functional core, imperative shell").
- No I/O, env var reads, or global state access inside business logic.

## 4. Correctness posture

- Make illegal states unrepresentable. Prefer a type that cannot hold a bad
  value over a validator that must be remembered.
- Validate at the boundary, once. Interior code assumes valid input.
- Fail fast and loudly. Never swallow an exception to keep something running.
  Never return a default in place of an error unless the spec says so.
- Every function that can fail must have its failure modes stated in its
  docstring, including behavior on partial failure.

## 5. Infrastructure and operations

- Every operation is idempotent and safe to retry. If it cannot be, say so
  explicitly and explain why.
- Declare desired state; reconcile toward it. Avoid imperative one-shot
  provisioning scripts that cannot be re-run.
- Treat deployed artifacts as immutable. Replace, don't mutate in place.
- Config is data, injected at the edge. One place parses the environment;
  everything else receives typed values.
- Never hardcode secrets, credentials, or endpoints. Never log them.
- Pin dependency versions. Builds must be reproducible.
- Structured logs and metrics at module boundaries, not scattered through
  internals. Log the contract crossing, not every line.
- Design for blast radius: state the failure domain of anything new and what
  breaks if it goes down.

## 6. Change discipline

- One intent per change. No drive-by refactors bundled with features, no
  reformatting files you were not asked to touch.
- Any change with an existing consumer follows expand/contract: add new, dual
  support, migrate, then remove old. Never a breaking change in one commit.
- Do not delete or rewrite code you do not understand. Ask.
- Do not add dependencies without saying what it costs and what the
  alternative is.
- If you notice unrelated problems, list them at the end. Do not fix them.

## 7. Testing

- Tests assert acceptance criteria from the spec, not implementation details.
- Test at the seams: contract tests where modules meet, unit tests for the
  pure core, a thin layer of end-to-end tests.
- Every bug fix starts with a failing test that reproduces it.
- Never write a test that passes trivially or asserts on a mock you configured
  in the same test.

## 8. Reporting back

End substantive changes with:
- what changed and why, in two or three lines
- assumptions made where the spec was silent
- what is not covered, and known failure modes
- anything you noticed but deliberately left alone

Say plainly when you are unsure. Do not present a guess as a finding.
