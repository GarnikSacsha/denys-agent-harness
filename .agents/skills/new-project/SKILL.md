---
name: new-project
description: Prepare a new product or major subsystem through a proportionate documentation contract, a minimal foundation, and verified vertical slices. Use when starting a new repository, a large feature with real uncertainty, multiple roles or integrations, or a high cost of reversal.
---

# New project or major subsystem

Skip or compress phases that do not materially apply. A small bug needs none of this.

## Phase 0. Documentation contract

1. Create or update the project `AGENTS.md` from `.harness/templates/AGENTS.project.template.md` and name the sources of truth.
2. Define the product outcome, narrow MVP, non-goals, roles, permissions, and primary user journeys.
3. Define states, failure behavior, data ownership, integrations, and acceptance criteria.
4. Document the minimum useful architecture, data model, API contracts, security model, and UI direction.
5. Record consequential choices and rejected alternatives with `.harness/templates/DECISION.md`.
6. Review the documents together for contradictions, hidden product decisions, missing failure states, and unsupported complexity.
7. List remaining unknowns and the evidence or decision that resolves each.

When Phase 0 is agreed as documentation-only, create no application code, dependencies, or infrastructure. It is complete when the next slice can be built without silently making major product decisions.

## Phase 1. Minimal foundation

1. Create only the structure the first slice needs. Choose the stack with Denys; `references/quality-baselines.md` lists default tooling per language.
2. Record exact format, lint, typecheck, test, and build commands in the project `AGENTS.md`, and the format (by file glob), lint, and fast-test commands in `.harness/commands.json`.
3. Establish configuration and secret boundaries, a smoke check, and the smallest test foundation.
4. Make sure enforcement is active: `py -m scripts.install_enforcement --project <path>` from the Harness, or the bootstrap script.
5. For multi-feature builds, create `docs/agent/FEATURES.json` and `docs/agent/PROGRESS.md`.

## Phase 2. Vertical delivery

For each slice: acceptance criteria, then TDD (skill `tdd`), focused and adjacent checks, diff review (skill `code-review`), progress update, and one atomic commit when authorized.

Example history:

```text
docs: establish project rules and MVP scope
docs: define roles, flows, data and API contracts
chore: add minimal project scaffold
feat(backend): add application foundation
feat: deliver first end-to-end user path
```
