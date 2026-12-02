# Denys Agent Harness

Portable operating rules **and enforcement** for AI coding agents working with Denys across local repositories. Version: see `VERSION` and `CHANGELOG.md`.

The Harness has three layers:

1. **Contract.** `AGENTS.md` is the one file every agent reads before work. It is self-sufficient: source priority, non-negotiables, permissions, Git, TDD, verification, long-running work, security, and a context router.
2. **Progressive context.** Skills in `.agents/skills/` hold procedures (TDD, diagnosis, review, security review, new project, handoff) and load only when relevant. Reference documents in `.harness/` hold standards.
3. **Enforcement.** A guard hook (`.harness/hooks/guard.py`) blocks destructive calls and requires Denys's approval for commit, merge, push, PRs, publishing, deployment, destructive SQL, and recursive deletes. A quality hook (`.harness/hooks/quality.py`) runs the project formatter after edits and sends the agent back when code changed without tests. Native agent configuration (permissions, sandbox, execpolicy rules, pre-commit with gitleaks, lint, and fast tests) backs them up, and [branch protection](docs/BRANCH-PROTECTION.md) closes the loop on GitHub. A prompt is not a security boundary.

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
.harness/hooks/guard.py            Cross-agent pre-tool guard: block or require approval
.harness/hooks/quality.py          Formatter after edits, tests-changed stop check, pre-commit runner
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
| Codex | `AGENTS.md` (native) | `.agents/skills/` (native) | `.codex/config.toml` (workspace-write sandbox, no network, on-request approvals), `.codex/hooks.json` (guard, formatter, stop check), `.codex/rules/harness.rules` (execpolicy prompts) |
| Claude Code | `CLAUDE.md` → `@./AGENTS.md` | `.claude/skills/` (mirror) | `.claude/settings.json`: deny and ask permissions, PreToolUse guard (approval prompt for gated actions), PostToolUse formatter, Stop check |
| Gemini CLI | `GEMINI.md` → `@./AGENTS.md` | `.agents/skills/` (native alias) | `.gemini/settings.json`: BeforeTool guard (gated actions refused, Denys runs them), AfterTool formatter, AfterAgent check |
| Any other | `AI.md` → `AGENTS.md` | read on demand | pre-commit only |

Every agent also gets `.pre-commit-config.yaml` with gitleaks, project lint, and fast tests (activate once with `pre-commit install`), and an empty `.harness/commands.json`. Fill it during orientation, for example `{"format": {"*.py": "ruff format {file}"}, "lint": "ruff check .", "test_fast": "py -m pytest -q -x"}`. Empty entries are skipped silently.

How approval works per agent: Claude Code shows its permission prompt. Codex prompts through `.codex/rules`; forms its prefix rules cannot see (`git -C dir commit`, `npx vercel`, `sudo ...`) and destructive SQL or recursive deletes are refused. Gemini CLI hooks cannot prompt, so every gated action is refused and Denys runs it himself.

Notes:

- Codex loads project `.codex/` config, hooks, and rules only after you trust the project; review hooks with `/hooks`.
- Gemini CLI asks before running a new or changed project hook. Antigravity uses a different skills path; there, `AGENTS.md` and the guard still apply but skills may need manual linking.
- Codex and Gemini hook commands contain absolute hook paths. Re-run the installer after moving a project.
- The stop check compares the whole working tree, not one turn, so pre-existing uncommitted code also triggers it once; the agent then says the changes are not its own and finishes.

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
- `check_agent_entry` reports `static_ready` only when the contract, router references, skills, Claude skill mirror, both hook scripts, and each agent's guard (with its agent flag), formatter, and stop hooks are in place. It is **not** proof that an agent loaded or obeyed them; complete the runtime handshake in [Agent integration](docs/AGENT-INTEGRATION.md).
- CI runs the validator, all tests, the offline evaluator, and a Windows bootstrap smoke test on Ubuntu and Windows.

## Offline behavioral evaluations

The [Evaluation Engine v0.1](docs/EVALUATION.md) scores recorded evidence for ten engineering and security scenarios and compares baseline and candidate runs. It never executes an agent or payload. The bundled fixtures are synthetic: they prove the evaluator, not live agent compliance.

## Changing the Harness

Change it only when a mistake repeats or a rule needs enforcement. Prefer a hook, test, or permission over another paragraph. Bump `VERSION`, the version line in `AGENTS.md`, and add a `CHANGELOG.md` entry; the validator fails otherwise.
