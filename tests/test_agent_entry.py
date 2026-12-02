"""Deterministic checks for the static agent-integration preflight."""

from __future__ import annotations

from pathlib import Path
import json
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts.check_agent_entry import check_project
from scripts.install_enforcement import install

ROOT = Path(__file__).resolve().parents[1]
PYTHON = f'"{Path(sys.executable).as_posix()}"'
CONTRACT = (
    "# Contract\n## Startup protocol\nRead things.\n"
    "## Context router\n| Task | Read |\n|---|---|\n| Any | `.agents/skills/example/SKILL.md` |\n"
)


def status(root: Path, agent: str = "all") -> str:
    return check_project(root, agent)["status"]


class TestAgentEntry(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory(prefix="harness-entry-test-")
        self.root = Path(self.tempdir.name)
        shutil.copytree(ROOT / ".harness" / "hooks", self.root / ".harness" / "hooks")
        (self.root / ".agents" / "skills" / "example").mkdir(parents=True)
        (self.root / "AGENTS.md").write_text(CONTRACT, encoding="utf-8")
        (self.root / ".agents" / "skills" / "example" / "SKILL.md").write_text(
            "---\nname: example\ndescription: test\n---\n", encoding="utf-8"
        )
        for name in ("GEMINI.md", "CLAUDE.md"):
            (self.root / name).write_text("# Entry\n@./AGENTS.md\n", encoding="utf-8")
        (self.root / "AI.md").write_text("Read `AGENTS.md`.\n", encoding="utf-8")
        install(self.root, python=PYTHON)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_all_agents_static_ready_but_not_runtime_verified(self) -> None:
        report = check_project(self.root, "all")
        self.assertEqual(report["status"], "static_ready", report["checks"])
        self.assertFalse(report["runtime_loading_verified"])

    def test_missing_contract_blocks_entry(self) -> None:
        (self.root / "AGENTS.md").unlink()
        report = check_project(self.root, "codex")
        self.assertEqual(report["status"], "blocked")
        self.assertTrue(any(not item["passed"] for item in report["checks"]))

    def test_missing_skill_blocks_entry(self) -> None:
        (self.root / ".agents" / "skills" / "example" / "SKILL.md").unlink()
        self.assertEqual(status(self.root), "blocked")

    def test_missing_adapter_import_blocks_only_relevant_agent(self) -> None:
        (self.root / "GEMINI.md").write_text("Read AGENTS.md.\n", encoding="utf-8")
        self.assertEqual(status(self.root, "gemini"), "blocked")
        self.assertEqual(status(self.root, "claude"), "static_ready")

    def test_router_section_is_required(self) -> None:
        (self.root / "AGENTS.md").write_text("# Contract\n## Startup protocol\n", encoding="utf-8")
        self.assertEqual(status(self.root, "codex"), "blocked")

    def test_repository_bootstraps_to_a_valid_project(self) -> None:
        # The Harness itself must produce a valid Harness-enabled project.
        with tempfile.TemporaryDirectory(prefix="harness-self-test-") as name:
            project = Path(name)
            for entry in ("AGENTS.md", "GEMINI.md", "CLAUDE.md", "AI.md"):
                shutil.copy2(ROOT / entry, project / entry)
            for entry in (".harness", ".agents"):
                shutil.copytree(ROOT / entry, project / entry, ignore=shutil.ignore_patterns("__pycache__"))
            install(project, python=PYTHON)
            report = check_project(project, "all")
            self.assertEqual(report["status"], "static_ready",
                             [item for item in report["checks"] if not item["passed"]])

    def test_invalid_skill_blocks_even_when_another_skill_is_valid(self) -> None:
        bad = self.root / ".agents/skills/bad/SKILL.md"
        bad.parent.mkdir()
        for content in (b"", b"\xff", b"garbage", b"---\nname: bad\ndescription: test\n",
                        b"---\nname: bad\ndescription: \n---\n",
                        b"---\nname: bad\nname: duplicate\ndescription: test\n---\n"):
            with self.subTest(content=content):
                bad.write_bytes(content)
                self.assertEqual(status(self.root, "codex"), "blocked")

    def test_skill_must_be_a_file(self) -> None:
        path = self.root / ".agents/skills/example/SKILL.md"
        path.unlink()
        path.mkdir()
        self.assertEqual(status(self.root), "blocked")

    def test_wrong_relative_references_block(self) -> None:
        for path, content in (
            ("AGENTS.md", CONTRACT.replace("example/SKILL.md", "missing/SKILL.md")),
            ("GEMINI.md", "Read `missing/AGENTS.md`."),
            ("AI.md", "Read `wrong/AGENTS.md`."),
        ):
            with self.subTest(path=path):
                target = self.root / path
                original = target.read_bytes()
                target.write_text(content, encoding="utf-8")
                self.assertEqual(status(self.root), "blocked")
                target.write_bytes(original)

    def test_routed_context_must_be_readable_and_nonempty(self) -> None:
        (self.root / "AGENTS.md").write_text(CONTRACT + "| Security | `.harness/SECURITY.md` |\n", encoding="utf-8")
        target = self.root / ".harness/SECURITY.md"
        self.assertEqual(status(self.root), "blocked")
        for content in (b"", b"\xff"):
            target.write_bytes(content)
            self.assertEqual(status(self.root), "blocked")
        target.write_text("# Security\nRules\n", encoding="utf-8")
        self.assertEqual(status(self.root), "static_ready")

    def test_router_reference_cannot_escape_project(self) -> None:
        (self.root / "AGENTS.md").write_text(CONTRACT + "| Up | `../outside.md` |\n", encoding="utf-8")
        (self.root.parent / "outside.md").write_text("x", encoding="utf-8")
        try:
            self.assertEqual(status(self.root), "blocked")
        finally:
            (self.root.parent / "outside.md").unlink()

    def test_import_inside_example_or_comment_is_not_active(self) -> None:
        for content in ("```text\n@./AGENTS.md\n```", "<!--\n@./AGENTS.md\n-->"):
            with self.subTest(content=content):
                (self.root / "CLAUDE.md").write_text(content + "\n", encoding="utf-8")
                self.assertEqual(status(self.root, "claude"), "blocked")

    def test_claude_needs_an_identical_skill_mirror(self) -> None:
        mirror = self.root / ".claude/skills/example/SKILL.md"
        mirror.write_text("---\nname: example\ndescription: stale\n---\n", encoding="utf-8")
        self.assertEqual(status(self.root, "claude"), "blocked")
        mirror.unlink()
        self.assertEqual(status(self.root, "claude"), "blocked")
        self.assertEqual(status(self.root, "codex"), "static_ready")

    def test_missing_enforcement_blocks_only_that_agent(self) -> None:
        for relative, agent, other in ((".codex/hooks.json", "codex", "claude"),
                                       (".gemini/settings.json", "gemini", "codex"),
                                       (".claude/settings.json", "claude", "gemini")):
            with self.subTest(path=relative):
                target = self.root / relative
                original = target.read_bytes()
                target.unlink()
                self.assertEqual(status(self.root, agent), "blocked")
                self.assertEqual(status(self.root, other), "static_ready")
                target.write_bytes(original)

    def test_hook_must_invoke_the_guard(self) -> None:
        settings = self.root / ".claude/settings.json"
        data = json.loads(settings.read_text(encoding="utf-8"))
        data["hooks"]["PreToolUse"][0]["hooks"][0]["args"] = ["something-else.py"]
        settings.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(status(self.root, "claude"), "blocked")

    def test_quality_hooks_are_required_per_agent(self) -> None:
        for relative, agent, event in ((".claude/settings.json", "claude", "Stop"),
                                       (".claude/settings.json", "claude", "PostToolUse"),
                                       (".codex/hooks.json", "codex", "Stop"),
                                       (".gemini/settings.json", "gemini", "AfterTool"),
                                       (".gemini/settings.json", "gemini", "AfterAgent")):
            with self.subTest(agent=agent, event=event):
                target = self.root / relative
                original = target.read_bytes()
                data = json.loads(original)
                del data["hooks"][event]
                target.write_text(json.dumps(data), encoding="utf-8")
                self.assertEqual(status(self.root, agent), "blocked")
                target.write_bytes(original)
                self.assertEqual(status(self.root, agent), "static_ready")

    def test_guard_must_know_its_agent(self) -> None:
        settings = self.root / ".claude/settings.json"
        data = json.loads(settings.read_text(encoding="utf-8"))
        data["hooks"]["PreToolUse"][0]["hooks"][0]["args"] = ["${CLAUDE_PROJECT_DIR}/.harness/hooks/guard.py"]
        settings.write_text(json.dumps(data), encoding="utf-8")
        self.assertEqual(status(self.root, "claude"), "blocked")

    def test_missing_quality_script_blocks_every_agent(self) -> None:
        (self.root / ".harness/hooks/quality.py").unlink()
        self.assertEqual(status(self.root, "codex"), "blocked")

    def test_missing_guard_blocks_every_agent(self) -> None:
        (self.root / ".harness/hooks/guard.py").unlink()
        for agent in ("codex", "claude", "gemini", "generic"):
            with self.subTest(agent=agent):
                self.assertEqual(status(self.root, agent), "blocked")

    def test_cli_broken_skill_returns_blocked_json_and_failure(self) -> None:
        (self.root / ".agents/skills/example/SKILL.md").write_bytes(b"\xff")
        process = subprocess.run(
            [sys.executable, str(ROOT / "scripts/check_agent_entry.py"),
             "--project", str(self.root), "--json"], capture_output=True, text=True)
        self.assertEqual(process.returncode, 1, process.stderr)
        self.assertEqual(json.loads(process.stdout)["status"], "blocked")

    def test_cli_reports_runtime_unverified(self) -> None:
        process = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "check_agent_entry.py"),
             "--project", str(self.root), "--agent", "all", "--json"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(process.returncode, 0, process.stderr + process.stdout)
        self.assertIn('"runtime_loading_verified": false', process.stdout)


if __name__ == "__main__":
    unittest.main()
