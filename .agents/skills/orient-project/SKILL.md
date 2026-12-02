---
name: orient-project
description: Inspect an existing repository without editing it. Use when starting work in a project, entering a new chat, locating the real repository root, reconstructing architecture, checking current state, or when project context may be stale.
---

# Orient project

Read-only. Do not create scaffolding or edit files.

1. Resolve the real repository root, branch, worktree, and uncommitted changes (`git status`, `git log --oneline -15`).
2. Read the closest project instructions and, if present, `docs/agent/PROGRESS.md`.
3. Identify entry points, runtime, persistence, integrations, tests, and the real commands from configuration files. Do not guess commands. Record verified format, lint, and fast-test commands in `.harness/commands.json` so the hooks and pre-commit use them; report any left empty.
4. Compare documentation with code and observable behavior; note where they disagree.
5. Report:
   - the user-visible product path that works today;
   - architecture and data flow in a few lines;
   - proven facts versus assumptions;
   - risks and stale or conflicting documents;
   - the smallest useful next vertical slice.
