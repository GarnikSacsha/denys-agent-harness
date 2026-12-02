"""Quality hooks for the Denys Agent Harness.

Subcommands (hook payload JSON on stdin where relevant):

- ``after-edit``  PostToolUse (Claude, Codex) / AfterTool (Gemini): run the
  project formatter on edited files. Exit 2 reports a formatter failure to the agent.
- ``stop``        Stop (Claude, Codex) / AfterAgent (Gemini): if code changed but
  no test changed, exit 2 so the agent continues and adds tests or states a TDD
  exception. ``stop_hook_active`` prevents loops.
- ``run <key>``   pre-commit: run a configured project command (``lint``, ``test_fast``).

Commands live in ``.harness/commands.json`` of the project:

    {"format": {"*.py": "ruff format {file}", "*.ts,*.tsx": "npx prettier --write {file}"},
     "lint": "ruff check .", "test_fast": "py -m pytest -q -x"}

The project root is derived from this file's location (.harness/hooks/quality.py).
"""

from __future__ import annotations

import fnmatch
import json
from pathlib import Path
import re
import subprocess
import sys

PREFIX = "harness-quality"
ROOT = Path(__file__).resolve().parents[2]
COMMANDS = ROOT / ".harness" / "commands.json"
TIMEOUT_SECONDS = 300

CODE_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".java", ".kt", ".go", ".rs", ".cs",
    ".rb", ".php", ".swift", ".scala", ".vue", ".svelte",
}
_TEST_DIR = re.compile(r"(?:^|/)(?:tests?|__tests__|specs?)/", re.IGNORECASE)
_TEST_FILE = re.compile(r"(?:^test_.*|.*_test\..*|.*\.(?:test|spec)\..*|.*Tests?\.(?:java|kt|cs))$")
# Інфраструктура харнесса й агентів не є кодом продукту і не потребує тестів проєкту.
_AGENT_INFRASTRUCTURE = (".harness/", ".agents/", ".claude/", ".codex/", ".gemini/")
_PATCH_FILE =re.compile(r"^\*\*\* (?:Add|Update) File: (.+?)\s*$", re.MULTILINE)


def _load_commands() -> dict:
    try:
        data = json.loads(COMMANDS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _read_payload() -> dict:
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace") if not sys.stdin.isatty() else ""
    try:
        payload = json.loads(raw) if raw.strip() else {}
    except ValueError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _run(command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, shell=True, cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=TIMEOUT_SECONDS, check=False)


def _edited_paths(payload: dict) -> list[Path]:
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return []
    raw: list[str] = []
    for key in ("file_path", "absolute_path", "path", "notebook_path"):
        if isinstance(tool_input.get(key), str):
            raw.append(tool_input[key])
    for key in ("command", "patch", "input"):
        # Codex apply_patch передає текст патча, а не шлях до файлу.
        if isinstance(tool_input.get(key), str):
            raw.extend(_PATCH_FILE.findall(tool_input[key]))
    paths = []
    for item in raw:
        path = Path(item)
        paths.append(path if path.is_absolute() else ROOT / path)
    return paths


def after_edit(payload: dict) -> int:
    formatters = _load_commands().get("format")
    if not isinstance(formatters, dict):
        return 0
    failures = []
    for path in _edited_paths(payload):
        if not path.is_file():
            continue
        for patterns, command in formatters.items():
            if not isinstance(command, str):
                continue
            if any(fnmatch.fnmatch(path.name, p.strip()) for p in patterns.split(",")):
                result = _run(command.replace("{file}", f'"{path}"'))
                if result.returncode != 0:
                    tail = "\n".join((result.stdout + result.stderr).strip().splitlines()[-20:])
                    failures.append(f"{path.name}: `{command}` exited {result.returncode}\n{tail}")
                break
    if failures:
        print(f"{PREFIX}: formatter failed; fix the file before continuing:\n" + "\n".join(failures),
              file=sys.stderr)
        return 2
    return 0


def _changed_files() -> list[str] | None:
    try:
        result = subprocess.run(["git", "status", "--porcelain=v1", "-z", "-uall"], cwd=ROOT,
                                capture_output=True, check=False)
    except OSError:
        return None
    if result.returncode != 0:
        return None
    entries = result.stdout.decode("utf-8", errors="replace").split("\0")
    files, skip = [], False
    for entry in entries:
        if skip:
            skip = False
            continue
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        if "R" in status or "C" in status:
            skip = True  # наступний запис містить старий шлях перейменування
        if "D" not in status:
            files.append(path.replace("\\", "/"))
    return files


def _is_test(path: str) -> bool:
    return bool(_TEST_DIR.search(path) or _TEST_FILE.match(path.rsplit("/", 1)[-1]))


def stop(payload: dict) -> int:
    if payload.get("stop_hook_active"):
        return 0
    files = _changed_files()
    if not files:
        return 0
    code = [f for f in files if Path(f).suffix.lower() in CODE_EXTENSIONS and not _is_test(f)
            and not f.startswith(_AGENT_INFRASTRUCTURE)]
    tests = [f for f in files if _is_test(f)]
    if code and not tests:
        shown = ", ".join(code[:10]) + (" ..." if len(code) > 10 else "")
        print(f"{PREFIX}: code changed without test changes ({shown}). Per TDD, add or update tests "
              "and run them, or state the TDD exception and alternative verification in your final "
              "report. If these changes are not yours or this turn did not touch code, say so and finish.",
              file=sys.stderr)
        return 2
    return 0


def run(key: str) -> int:
    command = _load_commands().get(key)
    if not isinstance(command, str) or not command.strip():
        print(f"{PREFIX}: '{key}' not configured in .harness/commands.json; skipped")
        return 0
    result = _run(command)
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    return result.returncode


def main(argv: list[str]) -> int:
    # Агенти читають вивід хуків як UTF-8; консоль Windows за замовчуванням cp1251/cp866.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    if not argv:
        print(__doc__)
        return 1
    if argv[0] == "after-edit":
        return after_edit(_read_payload())
    if argv[0] == "stop":
        return stop(_read_payload())
    if argv[0] == "run" and len(argv) == 2:
        return run(argv[1])
    print(f"{PREFIX}: unknown arguments {argv}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
