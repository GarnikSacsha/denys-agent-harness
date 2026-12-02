"""Structural rules that keep the Harness concise, versioned, and complete."""

from __future__ import annotations

from pathlib import Path
import shutil
import tempfile
import unittest

from scripts.validate_harness import AGENTS_MAX_BYTES, validate

ROOT = Path(__file__).resolve().parents[1]


class TestValidateHarness(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory(prefix="harness-validate-test-")
        self.root = Path(self.tempdir.name)
        for entry in ROOT.iterdir():
            if entry.name in (".git", "__pycache__"):
                continue
            if entry.is_dir():
                shutil.copytree(entry, self.root / entry.name, ignore=shutil.ignore_patterns("__pycache__"))
            else:
                shutil.copy2(entry, self.root / entry.name)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def edit(self, relative: str, old: str, new: str) -> None:
        path = self.root / relative
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1), encoding="utf-8")

    def test_repository_is_valid(self) -> None:
        self.assertEqual(validate(ROOT), [])

    def test_contract_size_budget_is_enforced(self) -> None:
        path = self.root / "AGENTS.md"
        path.write_text(path.read_text(encoding="utf-8") + "x" * AGENTS_MAX_BYTES, encoding="utf-8")
        self.assertTrue(any("budget" in error for error in validate(self.root)))

    def test_version_must_match_version_file_and_changelog(self) -> None:
        version = (self.root / "VERSION").read_text(encoding="utf-8").strip()
        self.edit("AGENTS.md", f"Harness version: {version}", "Harness version: 0.0.1")
        self.assertTrue(any("version" in error.lower() for error in validate(self.root)))

    def test_changelog_must_describe_current_version(self) -> None:
        (self.root / "VERSION").write_text("9.9.9\n", encoding="utf-8")
        self.assertTrue(any("CHANGELOG" in error for error in validate(self.root)))

    def test_required_skill_cannot_disappear(self) -> None:
        shutil.rmtree(self.root / ".agents/skills/tdd")
        self.assertTrue(any("tdd" in error for error in validate(self.root)))

    def test_policy_anchors_in_evaluations_must_resolve(self) -> None:
        self.edit("AGENTS.md", "## Final handoff", "## Closing report")
        self.assertTrue(any("#final-handoff" in error for error in validate(self.root)))

    def test_required_contract_section_cannot_disappear(self) -> None:
        self.edit("AGENTS.md", "## Non-negotiables", "## Things")
        self.assertTrue(any("Non-negotiables" in error for error in validate(self.root)))


if __name__ == "__main__":
    unittest.main()
