---
name: tdd
description: Drive a behavior-changing code task with a RED, GREEN, REFACTOR cycle and record the evidence. Use whenever code behavior changes, for bug fixes with a regression test, or when deciding whether a TDD exception is valid.
---

# Test-driven change

1. Name one observable behavior. Find the closest existing test file and the project's real test command.
2. **RED.** Write the smallest test that expresses the behavior through public interfaces. Run it. It must fail because the behavior is missing or wrong. A failure from syntax, imports, fixtures, or environment is not RED: fix the setup and run again. A stub that exists only so the test can load is acceptable.
3. **GREEN.** Implement the minimum coherent code that makes the test pass. Run the target test.
4. **REFACTOR.** Improve names and structure without changing behavior; keep target and adjacent tests green.
5. Repeat per behavior. Do not accumulate one large unreviewed change.
6. Record for the handoff: test path, RED command and observed failure, GREEN command and result, adjacent checks.

Never weaken an assertion, delete a test, mock away the real path, or special-case test inputs to reach GREEN. If the test itself is wrong, say so and fix it explicitly.

## Exceptions

Valid only when declared before implementation, with an alternative verification:

- documentation-only work;
- a time-boxed spike whose output is evidence, not production behavior;
- external configuration without a test harness;
- a purely visual change, verified in the browser;
- emergency containment, followed by a regression test before the fix counts as done.

If behavior changes and no test harness exists, adding the smallest suitable harness is part of the task unless it needs an unapproved dependency.
