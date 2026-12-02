# Changelog

All notable changes to the Harness. The version in `AGENTS.md`, `VERSION`, and the newest entry here must match (`scripts/validate_harness.py` enforces it). Agents report the version in handoffs, so behavior can be compared across versions.

## [1.1.0] - 2026-12-02

### Added

- Approval gating in `guard.py --agent claude|codex|gemini`: commit, merge, rebase, push, revert, cherry-pick, pull requests, releases, package publishing, deployment CLIs, infrastructure changes, destructive SQL and migrations, and recursive deletion of non-rebuildable paths. Claude Code gets a permission prompt; Codex relies on `.codex/rules` prompts and the guard refuses forms those rules cannot see (`git -C`, `npx`, `sudo`); Gemini CLI and unknown agents fail closed.
- `.harness/hooks/quality.py`: formatter after edits (Claude PostToolUse, Codex PostToolUse, Gemini AfterTool), a stop check that sends the agent back when code changed without tests (Claude/Codex Stop, Gemini AfterAgent), and `run lint|test_fast` for pre-commit.
- `.harness/commands.json` generated empty by the installer; orientation and `new-project` fill it.
- Pre-commit local hooks `harness-lint` and `harness-tests`.
- Codex rules for commit, merge, revert, cherry-pick, deployment CLIs, database shells, and destructive migrations; a test checks every guard ask left to Codex really prompts (`codex execpolicy check`, skipped without Codex).
- Preflight requires the guard with its agent flag and both quality hooks for each agent.
- `docs/BRANCH-PROTECTION.md`: server-side protection for the default branch (prepared, not applied).

## [1.0.0] - 2026-12-02

### Added

- Cross-agent guard hook `.harness/hooks/guard.py`: one script for Claude Code (PreToolUse), Codex (PreToolUse), and Gemini CLI (BeforeTool). Blocks process termination by name, destructive Git, broad staging, secret file access and environment dumps, root-level recursive deletes, and piping downloads into a shell.
- `scripts/install_enforcement.py`: generates `.claude/settings.json` (permissions plus hook), `.codex/config.toml`, `.codex/hooks.json`, `.codex/rules/harness.rules`, `.gemini/settings.json`, `.pre-commit-config.yaml` (gitleaks), and the `.claude/skills` mirror.
- Skills `tdd`, `diagnose`, `code-review`, `security-review`, and `new-project` (with language quality baselines).
- Long-running work protocol: `docs/agent/PROGRESS.md` and `docs/agent/FEATURES.json` with templates.
- Contract sections: Source priority, Non-negotiables, Long-running work, Delegation and parallel agents, Environment (Windows), dependency and MCP hygiene, Context router.
- Validator rules: contract size budget, version consistency, required skills and sections.
- Preflight checks: router references inside `AGENTS.md`, guard and hook presence per agent, identical Claude skill mirror.

### Changed

- `AGENTS.md` is the single self-sufficient entry point and now contains the context router and source priority (previously in `README.md` and `.harness/START-HERE.md`).
- Duplicated TDD, commit, and review text consolidated: the contract states rules once, skills hold procedures, `CODE-QUALITY.md` holds standards.
- `POLICIES.md` reduced to product LLM, cost, durability, and release policy; security rules live only in `SECURITY.md`.
- Bootstrap installs enforcement and the skill mirror.

### Removed

- `.harness/START-HERE.md` (merged into `AGENTS.md`).
- `.harness/WORKFLOWS.md` (split into skills).

## [0.1.0]

Initial portable multi-agent harness, security constitution, code-quality gate, agent-entry preflight, and offline evaluation engine v0.1.
