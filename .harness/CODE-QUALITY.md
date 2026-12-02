# AI-generated code quality standard

AI-generated code is untrusted implementation until it has been understood, tested, reviewed, and accepted through the real project path. The TDD procedure lives in skill `tdd`; the review procedure in skill `code-review`. This file defines the standard they apply.

## Quality definition

Good code is:

- correct for the stated user behavior;
- safe at trust and data boundaries;
- understandable by the next engineer without chat history;
- proportionate to the current stage;
- testable through meaningful public behavior;
- operable, with useful logs, bounded failure, and rollback;
- consistent with the existing architecture and conventions;
- free of unnecessary dependencies, abstraction, duplication, and speculative scale.

Passing tests alone does not prove these properties.

## Authoring rules

- Trace the existing path before editing; preserve current contracts unless the change is intentional.
- Implement one coherent vertical outcome at a time.
- Use explicit types and schemas at system boundaries.
- Prefer small named functions and modules with one responsibility over large mixed files.
- Handle expected errors deliberately. No broad catch-all that hides failure.
- Bound network calls with timeouts, retries with backoff, cancellation, size limits, and classified errors as appropriate.
- No hardcoded secrets, environment-specific URLs, magic business values, silent fallbacks, debug output, fake success, or placeholders presented as complete.
- Update existing documentation when a contract, decision, command, or deployed behavior changes.

## Comments and language

- Programmatic identifiers and machine-readable contracts are in English unless the project defines otherwise.
- Explanatory comments, docstrings, Javadoc, and TSDoc are in Ukrainian by default. A closer project instruction or established convention may override this; do not mix languages arbitrarily within a project.
- Comment the reason, invariant, business rule, compatibility constraint, or non-obvious failure behavior, never the next line of syntax. Move long reasoning to a decision record.
- Public API documentation follows its consumers' language; do not silently translate an established external contract.

Good:

```python
# Не активуємо працівника автоматично:
# адміністратор має окремо підтвердити Activation.
membership.status = MembershipStatus.PENDING
```

Avoid:

```python
# Встановлюємо статус membership у pending.
membership.status = MembershipStatus.PENDING
```

## Test quality

Tests prove behavior, not implementation trivia. Use a risk-proportionate set of:

- focused unit tests for deterministic logic;
- contract and schema tests at boundaries;
- integration tests for database and provider adapters;
- authorization and cross-tenant denial tests;
- negative tests for malformed input, timeout, partial failure, retry, and unavailable dependencies;
- regression tests for fixed bugs;
- one real-path end-to-end or staging scenario when usefulness must be judged.

Reject false-green tests that mock away the production route, assert only that no exception occurred, duplicate implementation logic, or freeze incorrect behavior.

### TDD exceptions

An exception is declared before implementation, with alternative verification, and is limited to: documentation-only edits; a time-boxed spike whose output is evidence; external configuration without a testable contract; purely visual adjustment verified in the browser; emergency containment followed by a regression test. "The change is small", "the code is obvious", or "tests take longer" are not exceptions.

## Review independence

Self-review is required but is not independent evidence. Require an independent reviewer or a fresh separated review pass for:

- commercial delivery;
- authentication, authorization, secrets, payments, customer data, uploads, databases, migrations, infrastructure, deployment, and production;
- broad refactors or architectural changes;
- concurrency, retries, queues, background jobs, caching, and data lifecycle;
- large or hard-to-reason-about diffs.

The reviewer starts from the task, contracts, and diff, not from the author's claim that it works.

## Finding severity

| Severity | Meaning | Gate |
|---|---|---|
| Critical | credible data loss, secret exposure, auth bypass, remote compromise, destructive production effect | block immediately |
| High | likely correctness or security failure on an important path, or a missing control before release | block acceptance |
| Medium | maintainability, resilience, test, performance, or edge-case risk needing an explicit decision | fix or record owner and rationale |
| Low | limited improvement with low present risk | may defer explicitly |

Avoid style-only noise unless it materially affects clarity or maintenance.

## Acceptance gate

A material stage is complete only when:

1. acceptance criteria are met through the real path;
2. RED and GREEN evidence exists for behavior-changing code, or a valid pre-declared exception and alternative verification are recorded;
3. relevant automated and manual checks passed;
4. the final diff contains no unrelated changes, secrets, or runtime data;
5. the required security review passed;
6. critical and high findings are resolved;
7. documentation and handoff match the verified state;
8. remaining unknowns and debt are explicit.
