---
name: diagnose
description: Find the root cause of a bug or failure from the user-visible symptom with evidence, without guessing. Use for errors, regressions, flaky behavior, failed deployments, or when the request is diagnosis only.
---

# Diagnose

1. Start from the exact user-visible symptom, route, input, and environment.
2. Trace the real execution path until the first proven divergence. Read logs, configuration, and code on that path.
3. Reproduce minimally and safely. Never repeat a paid, destructive, or external failure just to see it again.
4. Separate root cause, excluded alternatives, and secondary issues.
5. If the request was diagnosis only, stop here and do not edit production code.
6. If a fix was requested, write a failing regression test first (skill `tdd`), apply the minimal fix, and verify the same route plus adjacent behavior.
7. After three cycles without new evidence, stop and report what was tried and which evidence would settle it.

Report:

- **Fact:** observed symptom and path.
- **Cause:** what code, logs, configuration, or reproduction proves.
- **Not the cause:** plausible alternatives the evidence excluded.
- **Minimal fix:** the smallest affected boundary, only if requested.
- **Verification:** how the fix is proven and adjacent behavior protected.
