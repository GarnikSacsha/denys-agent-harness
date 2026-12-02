"""Behavior of the formatter, test-reminder, and pre-commit command hooks."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PY = f'"{sys.executable}"'


class QualityHookCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory(prefix="harness-quality-test-")
        self.project = Path(self.tempdir.name)
        shutil.copytree(ROOT / ".harness" / "hooks", self.project / ".harness" / "hooks")
        self.hook = self.project / ".harness" / "hooks" / "quality.py"
        (self.project / "upper.py").write_text(
            "import pathlib, sys\np = pathlib.Path(sys.argv[1])\np.write_text(p.read_text().upper())\n",
            encoding="utf-8")
        (self.project / "fail.py").write_text("import sys\nprint('E501 line too long')\nsys.exit(3)\n",
                                              encoding="utf-8")

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def commands(self, data: dict) -> None:
        (self.project / ".harness" / "commands.json").write_text(json.dumps(data), encoding="utf-8")

    def run_hook(self, *args: str, payload: object | None = None, cwd: Path | None = None):
        return subprocess.run([sys.executable, str(self.hook), *args],
                              input=json.dumps(payload if payload is not None else {}),
                              capture_output=True, text=True, encoding="utf-8",
                              cwd=cwd or self.project, check=False)


class TestAfterEdit(QualityHookCase):
    def setUp(self) -> None:
        super().setUp()
        self.target = self.project / "notes.txt"
        self.target.write_text("hello\n", encoding="utf-8")

    def test_claude_write_formats_matching_file(self) -> None:
        self.commands({"format": {"*.txt": f"{PY} upper.py {{file}}"}})
        payload = {"tool_name": "Write", "tool_input": {"file_path": str(self.target)}}
        result = self.run_hook("after-edit", payload=payload)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "HELLO\n")

    def test_gemini_relative_path_is_resolved_against_project(self) -> None:
        self.commands({"format": {"*.md,*.txt": f"{PY} upper.py {{file}}"}})
        payload = {"tool_name": "write_file", "tool_input": {"file_path": "notes.txt"}}
        self.assertEqual(self.run_hook("after-edit", payload=payload).returncode, 0)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "HELLO\n")

    def test_codex_apply_patch_paths_are_formatted(self) -> None:
        self.commands({"format": {"*.txt": f"{PY} upper.py {{file}}"}})
        patch = "*** Begin Patch\n*** Update File: notes.txt\n@@\n-hi\n+hello\n*** End Patch\n"
        payload = {"tool_name": "apply_patch", "tool_input": {"command": patch}}
        self.assertEqual(self.run_hook("after-edit", payload=payload).returncode, 0)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "HELLO\n")

    def test_non_matching_files_are_untouched(self) -> None:
        self.commands({"format": {"*.py": f"{PY} upper.py {{file}}"}})
        payload = {"tool_name": "Edit", "tool_input": {"file_path": str(self.target)}}
        self.assertEqual(self.run_hook("after-edit", payload=payload).returncode, 0)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "hello\n")

    def test_formatter_failure_is_reported_to_the_agent(self) -> None:
        self.commands({"format": {"*.txt": f"{PY} fail.py {{file}}"}})
        payload = {"tool_name": "Write", "tool_input": {"file_path": str(self.target)}}
        result = self.run_hook("after-edit", payload=payload)
        self.assertEqual(result.returncode, 2)
        self.assertIn("E501", result.stderr)

    def test_without_configuration_nothing_runs(self) -> None:
        payload = {"tool_name": "Write", "tool_input": {"file_path": str(self.target)}}
        self.assertEqual(self.run_hook("after-edit", payload=payload).returncode, 0)


class TestStopCheck(QualityHookCase):
    def git(self, *args: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                       cwd=self.project, check=True, capture_output=True)

    def setUp(self) -> None:
        super().setUp()
        (self.project / "src").mkdir()
        (self.project / "tests").mkdir()
        (self.project / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
        (self.project / "tests" / "test_app.py").write_text("x = 1\n", encoding="utf-8")
        self.git("init", "-q")
        self.git("add", "src/app.py", "tests/test_app.py", "upper.py", "fail.py")
        self.git("commit", "-q", "-m", "init")

    def test_code_change_without_test_change_asks_agent_to_continue(self) -> None:
        (self.project / "src" / "app.py").write_text("x = 2\n", encoding="utf-8")
        result = self.run_hook("stop", payload={"stop_hook_active": False})
        self.assertEqual(result.returncode, 2)
        self.assertIn("src/app.py", result.stderr)
        self.assertIn("TDD", result.stderr)

    def test_new_untracked_code_file_counts(self) -> None:
        (self.project / "src" / "new.ts").write_text("export const a = 1\n", encoding="utf-8")
        self.assertEqual(self.run_hook("stop", payload={}).returncode, 2)

    def test_code_with_test_change_passes(self) -> None:
        (self.project / "src" / "app.py").write_text("x = 2\n", encoding="utf-8")
        (self.project / "tests" / "test_app.py").write_text("x = 2\n", encoding="utf-8")
        self.assertEqual(self.run_hook("stop", payload={}).returncode, 0)

    def test_documentation_only_change_passes(self) -> None:
        (self.project / "README.md").write_text("docs\n", encoding="utf-8")
        self.assertEqual(self.run_hook("stop", payload={}).returncode, 0)

    def test_agent_infrastructure_is_not_product_code(self) -> None:
        (self.project / ".claude" / "hooks").mkdir(parents=True)
        (self.project / ".claude" / "hooks" / "extra.py").write_text("x = 1\n", encoding="utf-8")
        self.assertEqual(self.run_hook("stop", payload={}).returncode, 0)

    def test_second_stop_in_a_row_never_loops(self) -> None:
        (self.project / "src" / "app.py").write_text("x = 2\n", encoding="utf-8")
        self.assertEqual(self.run_hook("stop", payload={"stop_hook_active": True}).returncode, 0)

    def test_outside_git_passes(self) -> None:
        shutil.rmtree(self.project / ".git", ignore_errors=True)
        self.assertEqual(self.run_hook("stop", payload={}).returncode, 0)


class TestRunCommand(QualityHookCase):
    def test_configured_command_exit_code_is_returned(self) -> None:
        self.commands({"lint": f"{PY} fail.py"})
        result = self.run_hook("run", "lint")
        self.assertEqual(result.returncode, 3)
        self.assertIn("E501", result.stdout + result.stderr)

    def test_missing_command_is_reported_as_skipped(self) -> None:
        self.commands({})
        result = self.run_hook("run", "test_fast")
        self.assertEqual(result.returncode, 0)
        self.assertIn("not configured", result.stdout)


if __name__ == "__main__":
    unittest.main()
