# Denys Agent Harness

Portable operating rules **and enforcement** for AI coding agents working with Denys across local repositories. Version: see `VERSION` and `CHANGELOG.md`.

The Harness has three layers:

1. **Contract.** `AGENTS.md` is the one file every agent reads before work. It is self-sufficient: source priority, non-negotiables, permissions, Git, TDD, verification, long-running work, security, and a context router.
2. **Progressive context.** Skills in `.agents/skills/` hold procedures (TDD, diagnosis, review, security review, new project, handoff) and load only when relevant. Reference documents in `.harness/` hold standards.
3. **Enforcement.** One guard hook (`.harness/hooks/guard.py`) plus native agent configuration (permissions, sandbox, execpolicy rules, gitleaks) turn the most important rules into mechanical blocks. A prompt is not a security boundary.

No runtime, Docker, MCP server, or database is required. Python 3.11+ runs the scripts and the guard.

## Repository map

```text
AGENTS.md                          Mandatory contract and context router (single entry point)
CLAUDE.md / GEMINI.md / AI.md      Thin adapters that import or point to AGENTS.md
VERSION, CHANGELOG.md              Harness version (must match AGENTS.md)
.harness/PROFILE.md                Observed preferences and product taste
.harness/SECURITY.md               Security constitution (commercial baseline)
.harness/CODE-QUALITY.md           Code quality, test quality, review severity, acceptance gate
.harness/POLICIES.md               LLM product rules, cost, durability, release
.harness/PROJECT-PATTERNS.md       Reusable lessons from earlier projects
.harness/hooks/guard.py            Cross-agent pre-tool guard (Claude, Codex, Gemini)
.harness/templates/                Project files: AGENTS, TASK, PROGRESS, FEATURES, HANDOFF, security set
.agents/skills/                    Agent Skills (open standard; mirrored to .claude/skills on install)
scripts/bootstrap-project.ps1      Windows bootstrap: copies the Harness and installs enforcement
scripts/install_enforcement.py     Generates per-agent enforcement configuration
scripts/check_agent_entry.py       Static preflight of a Harness-enabled project
scripts/validate_harness.py        Structural validator for this repository
scripts/evaluate.py                Offline evaluator of recorded behavioral evidence
```

## What each agent gets

| Agent | Instructions | Skills | Enforcement |
|---|---|---|---|
| Codex | `AGENTS.md` (native) | `.agents/skills/` (native) | `.codex/config.toml` (workspace-write sandbox, no network, on-request approvals), `.codex/hooks.json` (guard), `.codex/rules/harness.rules` (execpolicy) |
| Claude Code | `CLAUDE.md` → `@./AGENTS.md` | `.claude/skills/` (mirror) | `.claude/settings.json`: deny and ask permissions, PreToolUse guard on Bash, PowerShell, Read, Edit, Write, Grep |
| Gemini CLI | `GEMINI.md` → `@./AGENTS.md` | `.agents/skills/` (native alias) | `.gemini/settings.json`: BeforeTool guard |
| Any other | `AI.md` → `AGENTS.md` | read on demand | pre-commit gitleaks only |

Every agent also gets `.pre-commit-config.yaml` with gitleaks secret scanning (activate once with `pre-commit install`).

Notes:

- Codex loads project `.codex/` config, hooks, and rules only after you trust the project; review hooks with `/hooks`.
- Gemini CLI asks before running a new or changed project hook. Antigravity uses a different skills path; there, `AGENTS.md` and the guard still apply but skills may need manual linking.
- Codex and Gemini hook commands contain the absolute guard path. Re-run the installer after moving a project.

## Install into a project

On Windows, from the Harness directory:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\bootstrap-project.ps1 -ProjectPath "C:\path\to\project"
```

The bootstrap copies the contract (merged with the project template into the project `AGENTS.md`), adapters, `.harness/`, and skills, then runs the enforcement installer. It never overwrites existing files unless `-Force` is supplied, and it rejects overlapping paths, symlinks, and junctions before writing.

On any OS, or to refresh enforcement only:

```powershell
py -m scripts.install_enforcement --project "C:\path\to\project"
```

Existing config files are skipped and reported; merge them manually or pass `--force`.

## Global use

- Codex: keep the contract at `~/.codex/AGENTS.md`.
- Claude Code: `~/.claude/CLAUDE.md` containing `@C:/path/to/denys-agent-harness/AGENTS.md`.
- Gemini CLI: `~/.gemini/GEMINI.md` with the same import.

Global use gives the contract but not the project hooks; prefer bootstrapping each project. Paths in `AGENTS.md` resolve against the directory that contains it.

## First run in a project

```text
Read the applicable Harness and project instructions. Work in orientation mode only:
find the real repository root, inspect Git state, identify entry points and real commands,
compare documentation with code, and report the current architecture and risks.
Report the Harness version you loaded. Do not modify files.
End with the smallest useful next vertical slice.
```

## Checks

```powershell
py -m scripts.validate_harness
py -m unittest discover -s tests -p "test_*.py" -v
py -m scripts.check_agent_entry --project "C:\path\to\project" --agent all
```

- `validate_harness` enforces required files, sections, and skills; the `AGENTS.md` size budget (24 KiB, because Codex silently truncates instructions at 32 KiB by default); version consistency across `AGENTS.md`, `VERSION`, and `CHANGELOG.md`; and that policy anchors used by evaluation scenarios still exist.
- `check_agent_entry` reports `static_ready` only when the contract, router references, skills, Claude skill mirror, guard, and each agent's hook configuration are in place. It is **not** proof that an agent loaded or obeyed them; complete the runtime handshake in [Agent integration](docs/AGENT-INTEGRATION.md).
- CI runs the validator, all tests, the offline evaluator, and a Windows bootstrap smoke test on Ubuntu and Windows.

## Offline behavioral evaluations

The [Evaluation Engine v0.1](docs/EVALUATION.md) scores recorded evidence for ten engineering and security scenarios and compares baseline and candidate runs. It never executes an agent or payload. The bundled fixtures are synthetic: they prove the evaluator, not live agent compliance.

## Changing the Harness

Change it only when a mistake repeats or a rule needs enforcement. Prefer a hook, test, or permission over another paragraph. Bump `VERSION`, the version line in `AGENTS.md`, and add a `CHANGELOG.md` entry; the validator fails otherwise.
