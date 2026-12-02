---
name: verify-change
description: Verify a focused code or product change through the real execution path before calling it done. Use after implementation, before handoff or commit, when tests are green but user behavior is uncertain, or when deciding whether a stage is truly complete.
---

# Verify a change

1. Re-read the requested user behavior and the changed execution path.
2. Run the smallest targeted check, then adjacent tests, typecheck, lint, or build proportionate to risk.
3. For UI, open the real interface in a browser and check the changed states, including mobile and error states.
4. Inspect the final diff for unrelated files, secrets, runtime data, generated output, and accidental behavior changes.
5. Verify a controlled real or staging scenario only when separately authorized.
6. Update `docs/agent/PROGRESS.md` (and `docs/agent/FEATURES.json` if used) with verified results only.
7. Report technical completion and user usefulness separately. List every check that did not run and why. Never claim an unrun check passed.
