"""Tests for generating per-agent enforcement configuration in a project."""

from __future__ import annotations

import json
from pathlib import Path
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
                         ".pre-commit-config.yaml", ".claude/skills/example/SKILL.md"):
            with self.subTest(path=relative):
                self.assertTrue((self.project / relative).is_file())
                self.assertIn(relative, report["written"])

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
