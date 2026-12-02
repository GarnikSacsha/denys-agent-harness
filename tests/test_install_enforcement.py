"""Tests for generating per-agent enforcement configuration in a project."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

from scripts.install_enforcement import install

ROOT = Path(__file__).resolve().parents[1]
PYTHON = f'"{Path(sys.executable).as_posix()}"'


class TestInstallEnforcement(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory(prefix="harness-enforce-test-")
        self.project = Path(self.tempdir.name)
        shutil.copytree(ROOT / ".harness" / "hooks", self.project / ".harness" / "hooks")
        skill = self.project / ".agents" / "skills" / "example"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: example\ndescription: test\n---\nBody\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def run_hook(self, command: str, payload: dict) -> int:
        return subprocess.run(command, shell=True, input=json.dumps(payload), text=True,
                              capture_output=True, check=False).returncode

    def test_generates_all_agent_configs(self) -> None:
        report = install(self.project, python=PYTHON)
        for relative in (".claude/settings.json", ".codex/config.toml", ".codex/hooks.json",
                         ".codex/rules/harness.rules", ".gemini/settings.json",
                         ".pre-commit-config.yaml", ".claude/skills/example/SKILL.md",
                         ".harness/commands.json"):
            with self.subTest(path=relative):
                self.assertTrue((self.project / relative).is_file())
                self.assertIn(relative, report["written"])

    def test_every_agent_gets_quality_hooks(self) -> None:
        install(self.project, python=PYTHON)
        claude = json.loads((self.project / ".claude/settings.json").read_text(encoding="utf-8"))
        codex = json.loads((self.project / ".codex/hooks.json").read_text(encoding="utf-8"))
        gemini = json.loads((self.project / ".gemini/settings.json").read_text(encoding="utf-8"))
        expected = {
            "claude": (claude, {"PostToolUse": "after-edit", "Stop": "stop"}),
            "codex": (codex, {"PostToolUse": "after-edit", "Stop": "stop"}),
            "gemini": (gemini, {"AfterTool": "after-edit", "AfterAgent": "stop"}),
        }
        for agent, (config, events) in expected.items():
            for event, subcommand in events.items():
                with self.subTest(agent=agent, event=event):
                    handler = config["hooks"][event][0]["hooks"][0]
                    text = " ".join([handler["command"], *handler.get("args", [])])
                    self.assertIn(".harness/hooks/quality.py", text)
                    self.assertTrue(text.endswith(subcommand))

    def test_guard_knows_which_agent_calls_it(self) -> None:
        install(self.project, python=PYTHON)
        claude = json.loads((self.project / ".claude/settings.json").read_text(encoding="utf-8"))
        self.assertEqual(claude["hooks"]["PreToolUse"][0]["hooks"][0]["args"][-2:], ["--agent", "claude"])
        codex = json.loads((self.project / ".codex/hooks.json").read_text(encoding="utf-8"))
        self.assertTrue(codex["hooks"]["PreToolUse"][0]["hooks"][0]["command"].endswith("--agent codex"))
        gemini = json.loads((self.project / ".gemini/settings.json").read_text(encoding="utf-8"))
        self.assertTrue(gemini["hooks"]["BeforeTool"][0]["hooks"][0]["command"].endswith("--agent gemini"))

    def test_approval_rules_cover_commit_merge_and_deploy(self) -> None:
        install(self.project, python=PYTHON)
        ask = json.loads((self.project / ".claude/settings.json").read_text(encoding="utf-8"))["permissions"]["ask"]
        for rule in ("Bash(git commit *)", "Bash(git merge *)", "PowerShell(git merge *)", "Bash(vercel *)"):
            with self.subTest(rule=rule):
                self.assertIn(rule, ask)
        rules = (self.project / ".codex/rules/harness.rules").read_text(encoding="utf-8")
        for fragment in ('"commit"', '"merge"', '"vercel"', '"psql"'):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, rules)

    @unittest.skipUnless(shutil.which("codex"), "codex CLI not installed")
    def test_guard_leaves_to_codex_only_what_rules_prompt(self) -> None:
        # Якщо guard віддає ask правилам Codex, а правила його не ловлять, дія пройде без апруву.
        from tests.test_guard import ASK_COMMANDS, load_guard
        guard = load_guard()
        install(self.project, python=PYTHON)
        rules = str(self.project / ".codex/rules/harness.rules")
        for command in ASK_COMMANDS:
            decision, _, covered = guard._classify(command)
            if decision != "ask" or not covered:
                continue
            with self.subTest(command=command):
                argv = shlex.split(command)
                result = subprocess.run(["codex", "execpolicy", "check", "--rules", rules, "--", *argv],
                                        capture_output=True, text=True, check=False, shell=os.name == "nt")
                self.assertEqual(json.loads(result.stdout).get("decision"), "prompt", result.stdout)

    def test_pre_commit_runs_project_lint_and_fast_tests(self) -> None:
        install(self.project, python=PYTHON)
        config = (self.project / ".pre-commit-config.yaml").read_text(encoding="utf-8")
        self.assertIn("quality.py run lint", config)
        self.assertIn("quality.py run test_fast", config)
        self.assertIn("gitleaks", config)

    def test_claude_settings_hook_is_portable_and_denies_secrets(self) -> None:
        install(self.project, python=PYTHON)
        settings = json.loads((self.project / ".claude/settings.json").read_text(encoding="utf-8"))
        group = settings["hooks"]["PreToolUse"][0]
        self.assertIn("PowerShell", group["matcher"].split("|"))
        self.assertIn("Bash", group["matcher"].split("|"))
        handler = group["hooks"][0]
        self.assertIn("${CLAUDE_PROJECT_DIR}/.harness/hooks/guard.py", handler["args"])
        self.assertIn("Read(**/.env)", settings["permissions"]["deny"])
        self.assertIn("Bash(git push *)", settings["permissions"]["ask"])

    def test_codex_config_is_sandboxed_toml(self) -> None:
        install(self.project, python=PYTHON)
        config = tomllib.loads((self.project / ".codex/config.toml").read_text(encoding="utf-8"))
        self.assertEqual(config["sandbox_mode"], "workspace-write")
        self.assertEqual(config["approval_policy"], "on-request")
        self.assertFalse(config["sandbox_workspace_write"]["network_access"])

    def test_codex_and_gemini_hook_commands_really_block(self) -> None:
        install(self.project, python=PYTHON)
        codex = json.loads((self.project / ".codex/hooks.json").read_text(encoding="utf-8"))
        gemini = json.loads((self.project / ".gemini/settings.json").read_text(encoding="utf-8"))
        commands = {
            "codex": (codex["hooks"]["PreToolUse"][0]["hooks"][0]["command"], "shell"),
            "gemini": (gemini["hooks"]["BeforeTool"][0]["hooks"][0]["command"], "run_shell_command"),
        }
        for agent, (command, tool) in commands.items():
            with self.subTest(agent=agent):
                blocked = {"tool_name": tool, "tool_input": {"command": "git reset --hard"}}
                allowed = {"tool_name": tool, "tool_input": {"command": "git status"}}
                self.assertEqual(self.run_hook(command, blocked), 2)
                self.assertEqual(self.run_hook(command, allowed), 0)

    def test_existing_files_are_preserved_without_force(self) -> None:
        settings = self.project / ".claude" / "settings.json"
        settings.parent.mkdir()
        settings.write_text('{"user": true}', encoding="utf-8")
        report = install(self.project, python=PYTHON)
        self.assertEqual(settings.read_text(encoding="utf-8"), '{"user": true}')
        self.assertIn(".claude/settings.json", report["skipped"])
        install(self.project, python=PYTHON, force=True)
        self.assertIn("hooks", json.loads(settings.read_text(encoding="utf-8")))

    def test_skill_mirror_matches_source(self) -> None:
        install(self.project, python=PYTHON)
        source = self.project / ".agents/skills/example/SKILL.md"
        mirror = self.project / ".claude/skills/example/SKILL.md"
        self.assertEqual(source.read_bytes(), mirror.read_bytes())

    def test_missing_guard_is_refused_before_writes(self) -> None:
        shutil.rmtree(self.project / ".harness")
        with self.assertRaises(FileNotFoundError):
            install(self.project, python=PYTHON)
        self.assertFalse((self.project / ".claude").exists())

    def test_cli_reports_written_files(self) -> None:
        process = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "install_enforcement.py"),
             "--project", str(self.project), "--python", PYTHON],
            capture_output=True, text=True, check=False)
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn(".codex/hooks.json", process.stdout)


if __name__ == "__main__":
    unittest.main()
