---
name: code-review
description: Review a diff or completed stage for correctness, failure behavior, security, architecture fit, and test quality, with findings ordered by severity. Use after implementation and tests and before commit, merge, release, or handoff, or when asked to review someone else's change.
---

# Code review

Assume the change is wrong until the evidence says otherwise. Do not rewrite code while reviewing; report findings first.

1. Read the task contract, acceptance criteria, project instructions, and the final diff (`git diff` or `git diff --staged`).
2. Trace the real execution path; do not review from filenames or the author's summary.
3. Review in this order:
   - correctness and user-visible behavior;
   - error, empty, retry, timeout, concurrency, and partial-failure behavior;
   - authorization, tenant isolation, secrets, injection, external side effects;
   - architecture fit, duplication, coupling, migration safety;
   - readability, naming, dead code, unnecessary abstraction, comment quality;
   - tests: negative cases, real-path coverage, false-green risk (mocked routes, assertions that prove nothing);
   - observability, cost, latency, resource bounds, rollback.
4. Search specifically for placeholders presented as done, hardcoded values, broad exception handling, swallowed errors, unsafe defaults, debug output, secrets, stale flags, and unrelated changes.
5. Classify each finding by severity (`.harness/CODE-QUALITY.md`) with file and line, evidence, consequence, and minimal correction.

For an independent review, work in a fresh context or subagent that receives only the task contract and diff, not the author's reasoning.

## Output

```text
Scope reviewed
Checks and evidence examined
Findings (critical to low), each with path, evidence, consequence, fix
Unverified areas
Required fixes before acceptance
Deferred items with owner and rationale
Gate: pass / pass with recorded debt / blocked
```

No findings means no actionable issue within the stated scope, not perfection.
