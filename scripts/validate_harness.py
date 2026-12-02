"""Structural validator for the Harness repository itself."""

from __future__ import annotations

from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]

# Codex обрізає інструкції на 32 KiB за замовчуванням (мовчки); контракт плюс
# проєктний шаблон мають уміщатися з запасом.
AGENTS_MAX_BYTES = 24 * 1024

REQUIRED_FILES = (
    "README.md",
    "AGENTS.md",
    "GEMINI.md",
    "CLAUDE.md",
    "AI.md",
    "VERSION",
    "CHANGELOG.md",
    ".harness/PROFILE.md",
    ".harness/POLICIES.md",
    ".harness/SECURITY.md",
    ".harness/CODE-QUALITY.md",
    ".harness/PROJECT-PATTERNS.md",
    ".harness/hooks/guard.py",
    ".harness/hooks/quality.py",
    ".harness/templates/AGENTS.project.template.md",
    ".harness/templates/TASK.md",
    ".harness/templates/HANDOFF.md",
    ".harness/templates/PROGRESS.md",
    ".harness/templates/FEATURES.json",
    ".harness/templates/DECISION.md",
    ".harness/templates/SECURITY.project.template.md",
    ".harness/templates/THREAT-MODEL.md",
    ".harness/templates/DATA-INVENTORY.md",
    ".harness/templates/ACCESS-MATRIX.md",
    ".harness/templates/CODE-REVIEW.md",
    ".harness/templates/INCIDENT-RESPONSE.md",
    ".harness/templates/DEPLOYMENT-GATE.md",
    "scripts/install_enforcement.py",
    "scripts/check_agent_entry.py",
    "scripts/bootstrap-project.ps1",
)

REQUIRED_SKILLS = (
    "orient-project",
    "plan-vertical-slice",
    "new-project",
    "tdd",
    "diagnose",
    "code-review",
    "security-review",
    "verify-change",
    "prepare-handoff",
)

AGENTS_SECTIONS = (
    "## Source priority",
    "## Non-negotiables",
    "## Startup protocol",
    "## Scope and autonomy",
    "## Code quality and independent review gate",
    "## Verification and done",
    "## Long-running work",
    "## Security gate",
    "## Stopping criteria",
    "## Final handoff",
    "## Context router",
)
AGENTS_PHRASES = ("RED → GREEN → REFACTOR", "TDD exception")

REQUIRED_SECTIONS = {
    ".harness/SECURITY.md": (
        "## Data classification",
        "## Agent execution boundary",
        "## Database safety",
        "## PostgreSQL process and temporary-cluster safety",
        "## Incident response",
    ),
    ".harness/CODE-QUALITY.md": (
        "## Test quality",
        "### TDD exceptions",
        "## Review independence",
        "## Finding severity",
        "## Acceptance gate",
    ),
}

VERSION_LINE = re.compile(r"^Harness version: (\d+\.\d+\.\d+)\.", re.MULTILINE)
CHANGELOG_ENTRY = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.MULTILINE)


def validate_skill(path: Path) -> list[str]:
    errors: list[str] = []
    label = path.relative_to(ROOT) if path.is_relative_to(ROOT) else Path(path.parent.name) / path.name
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError) as exc:
        return [f"{label}: unreadable skill ({type(exc).__name__})"]
    lines = text.splitlines()
    if not lines or lines[0] != "---" or "---" not in lines[1:]:
        return [f"{label}: missing or unclosed frontmatter"]
    fields: dict[str, str] = {}
    for line in lines[1:lines.index("---", 1)]:
        if not line.strip():
            continue
        match = re.fullmatch(r"(name|description):[ \t]+(.+)", line)
        if not match:
            errors.append(f"{label}: expected flat name/description fields")
            continue
        key, value = match.groups()
        value = value.strip()
        if key in fields or not value or value[0] in "\"'[{|>&*!#" or ": " in value:
            errors.append(f"{label}: invalid or duplicate {key}")
        fields[key] = value
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", fields.get("name", "")):
        errors.append(f"{label}: invalid or missing name")
    elif fields["name"] != path.parent.name:
        errors.append(f"{label}: name must match its directory")
    if not fields.get("description"):
        errors.append(f"{label}: missing description")
    if "TODO" in text or "[TODO" in text:
        errors.append(f"{label}: contains TODO placeholder")
    return errors


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return ""


def validate(root: Path) -> list[str]:
    """Return every structural error in the Harness at ``root``."""
    errors: list[str] = []

    for relative in REQUIRED_FILES:
        path = root / relative
        if not path.is_file():
            errors.append(f"Missing required file: {relative}")
        elif not _read(path).strip():
            errors.append(f"Required file is empty or unreadable: {relative}")

    skills_dir = root / ".agents" / "skills"
    for name in REQUIRED_SKILLS:
        if not (skills_dir / name / "SKILL.md").is_file():
            errors.append(f"Missing required skill: {name}")
    for skill_file in sorted(skills_dir.glob("*/SKILL.md")):
        errors.extend(validate_skill(skill_file))

    agents_path = root / "AGENTS.md"
    agents_text = _read(agents_path)
    if agents_path.is_file() and agents_path.stat().st_size > AGENTS_MAX_BYTES:
        errors.append(f"AGENTS.md exceeds the {AGENTS_MAX_BYTES}-byte budget ({agents_path.stat().st_size} bytes); "
                      "move detail into skills or routed documents")
    for heading in AGENTS_SECTIONS:
        if heading not in agents_text:
            errors.append(f"AGENTS.md missing required section: {heading}")
    for phrase in AGENTS_PHRASES:
        if phrase not in agents_text:
            errors.append(f"AGENTS.md missing required TDD contract: {phrase}")

    contract_version = VERSION_LINE.search(agents_text)
    file_version = _read(root / "VERSION").strip()
    changelog = CHANGELOG_ENTRY.search(_read(root / "CHANGELOG.md"))
    if not contract_version or contract_version.group(1) != file_version:
        errors.append(f"AGENTS.md 'Harness version' does not match VERSION ({file_version or 'missing'})")
    if not changelog or changelog.group(1) != file_version:
        errors.append(f"CHANGELOG.md newest entry does not match VERSION ({file_version or 'missing'})")

    for relative, headings in REQUIRED_SECTIONS.items():
        text = _read(root / relative)
        for heading in headings:
            if heading not in text:
                errors.append(f"{relative} missing required section: {heading}")

    # Посилання сценаріїв оцінки на розділи політик не мають тихо застарівати.
    for scenario_file in sorted((root / "evaluations").glob("*.json")):
        for document, anchor in sorted(set(POLICY_ANCHOR.findall(_read(scenario_file)))):
            text = "".join(_read(base / document) for base in (root, root / ".harness", root / "docs"))
            if anchor not in _heading_slugs(text):
                errors.append(f"{scenario_file.name}: {document}#{anchor} does not match any heading")
    return errors


POLICY_ANCHOR = re.compile(r"([A-Z][A-Z-]*\.md)#([a-z0-9-]+)")


def _heading_slugs(text: str) -> set[str]:
    slugs = set()
    for heading in re.findall(r"(?m)^#{1,6}\s+(.+?)\s*$", text):
        slug = re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
        slugs.add(slug)
    return slugs


def main() -> int:
    errors = validate(ROOT)
    if errors:
        print("Harness validation failed:")
        for error in errors:
            print(f"- {error}")
        return 1
    skills = len(list((ROOT / ".agents" / "skills").glob("*/SKILL.md")))
    print(f"Harness validation passed: {len(REQUIRED_FILES)} core files and {skills} skills checked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
