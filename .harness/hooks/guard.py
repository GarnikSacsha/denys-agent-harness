"""Cross-agent pre-tool guard for the Denys Agent Harness.

One script serves Claude Code (PreToolUse), Codex (PreToolUse) and Gemini CLI
(BeforeTool). All three send a JSON object with ``tool_name`` and ``tool_input``
on stdin and treat exit code 2 as "block, stderr is the reason".

Exit codes: 0 = allow, 2 = block, 1 = unreadable input (visible, non-blocking).

This is a safety net, not a sandbox: it matches known dangerous shapes and can
be bypassed by obfuscation. Least privilege and missing credentials remain the
real boundary.
"""

from __future__ import annotations

import json
import re
import sys
from typing import Iterable

PREFIX = "harness-guard"

# Git subcommand prefix that tolerates `git -C <dir>` / `git -c k=v` options.
_GIT = r"\bgit(?:\s+-[cC]\s+\S+)*\s+"
# Arguments of one command inside a shell chain.
_ARGS = r"[^;&|\n]*"
_END = r"(?=$|[\s;&|)])"

_I = re.IGNORECASE

# (pattern, flags, reason). Reasons name the safe alternative for the agent.
_COMMAND_RULES: tuple[tuple[str, int, str], ...] = (
    # Завершення процесів за ім'ям уже вбивало чужі кластери PostgreSQL.
    (r"\b(?:stop-process|spps|kill)\b" + _ARGS + r"\s-(?:name|processname)\b", _I,
     "terminating processes by name is forbidden; stop only a PID this task started, or report BLOCKED"),
    (r"\bget-process\b[^;&\n]*\|\s*(?:stop-process|spps|kill)\b", _I,
     "piping Get-Process into Stop-Process is forbidden; stop only a verified PID this task started"),
    (r"\btaskkill\b" + _ARGS + r"\s/im\b", _I,
     "taskkill /IM kills every matching process; use taskkill /PID for a process this task started"),
    (r"(?:^|[\s;&|(])(?:pkill|killall)\b", _I,
     "pkill/killall select processes by name; stop only a verified PID this task started"),
    # Руйнівні Git-операції без явного дозволу.
    (_GIT + r"reset\b" + _ARGS + r"\s--hard\b", 0,
     "git reset --hard discards work; ask Denys, or use git stash / a corrective commit"),
    (_GIT + r"push\b" + _ARGS + r"(?:\s--force(?:-with-lease)?\b|\s-f\b|\s\+\S)", 0,
     "force push rewrites shared history; ask Denys, or push a corrective commit"),
    (_GIT + r"(?:commit|push|merge)\b" + _ARGS + r"\s--no-verify\b", 0,
     "--no-verify bypasses project hooks; fix the failing check instead"),
    (_GIT + r"clean\b" + _ARGS + r"\s(?:-[a-zA-Z]*f|--force\b)", 0,
     "git clean -f deletes untracked user files; run git clean -n and ask Denys"),
    (_GIT + r"checkout\s+(?:--\s+)?\." + _END, 0,
     "discarding the whole worktree is forbidden; restore explicit paths only"),
    (_GIT + r"restore\b" + _ARGS + r"\s\." + _END, 0,
     "restoring the whole worktree is forbidden; restore explicit paths only"),
    (_GIT + r"stash\s+(?:clear|drop)\b", 0,
     "dropping stashes destroys saved work; ask Denys first"),
    (_GIT + r"branch\b" + _ARGS + r"\s(?:-D|--delete\s+--force|--force\s+--delete)\b", 0,
     "force-deleting a branch can lose commits; use git branch -d or ask Denys"),
    (_GIT + r"(?:filter-branch|filter-repo)\b", 0,
     "history rewriting requires explicit approval from Denys"),
    # Широкий staging змішує чужі зміни з комітом задачі.
    (_GIT + r"add\b(?:\s+-[a-zA-Z-]+)*\s+(?:\.|\*|-A|--all|:/)" + _END, 0,
     "broad staging is forbidden in shared worktrees; stage explicit paths (git add <path> ...)"),
    # Секрети не потрапляють у контекст моделі.
    (r"(?:^|[;&|(]\s*)(?:printenv|env)\s*(?=$|[;&|)])", 0,
     "dumping the environment exposes secrets; read one non-secret variable by name"),
    (r"\b(?:get-childitem|gci|dir|ls)\s+env:\\?" + _END, _I,
     "dumping the environment exposes secrets; read one non-secret variable by name"),
    (r"\b(?:echo|printf|print|write-output|write-host)\b" + _ARGS
     + r"\$(?:env:)?\{?\w*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)\w*", _I,
     "printing a secret variable exposes it; check only whether it is set"),
    # Масове видалення поза межами задачі.
    (r"\brm\s+(?:-[a-zA-Z]*[rR][a-zA-Z]*\s+|--recursive\s+)(?:-\S+\s+)*"
     r"(?:/\*?|~/?|\$HOME/?|\*|\.\.?/?|[a-zA-Z]:[\\/]?)" + _END, 0,
     "recursive delete of a root, home or whole working directory; delete an explicit subdirectory"),
    (r"\b(?:remove-item|ri|rmdir|rd|del|erase)\b(?=" + _ARGS + r"-recurse)" + _ARGS
     + r"""\s(['"]?)(?:[a-zA-Z]:[\\/]?|~[\\/]?|\$home|\$env:userprofile|[\\/]|\*|\.)\1""" + _END, _I,
     "recursive delete of a drive, home or whole working directory; delete an explicit subdirectory"),
    (r"\b(?:format-volume|clear-disk|initialize-disk|diskpart)\b", _I,
     "disk-level operations are forbidden for agents"),
    (r"\bmkfs(?:\.\w+)?\b", 0, "disk-level operations are forbidden for agents"),
    (r"\bdd\b" + _ARGS + r"\bof=/dev/", 0, "disk-level operations are forbidden for agents"),
    # Виконання неперевіреного завантаженого коду.
    (r"\b(?:curl|wget|iwr|irm|invoke-webrequest|invoke-restmethod)\b[^;&\n]*\|\s*(?:sudo\s+)?"
     r"(?:sh|bash|zsh|iex|invoke-expression|python3?|pwsh|powershell)\b", _I,
     "piping a download into a shell executes unreviewed code; download, inspect, then ask Denys"),
    (r"\b(?:iex|invoke-expression)\b[^;&\n]*\b(?:iwr|irm|invoke-webrequest|invoke-restmethod|downloadstring)\b", _I,
     "executing downloaded code is forbidden; download, inspect, then ask Denys"),
)

_COMPILED = tuple((re.compile(pattern, flags), reason) for pattern, flags, reason in _COMMAND_RULES)

# Файли-шаблони безпечні: вони документують імена змінних, а не значення.
_SAFE_ENV_SUFFIXES = ("example", "sample", "template", "dist", "defaults")
_SECRET_FILE = re.compile(
    r"^(?:\.env(?:\.[\w.-]+)?|id_(?:rsa|dsa|ecdsa|ed25519)|.+\.(?:pem|pfx|p12))$", re.IGNORECASE)
_TOKEN_SPLIT = re.compile(r"""[\s'"=;&|()<>,]+""")

_SECRET_REASON = "secret files are never read or copied by agents; report the file type and location to Denys"


def _is_secret_name(name: str) -> bool:
    if not _SECRET_FILE.match(name):
        return False
    if name.lower().startswith(".env."):
        return name.lower().rsplit(".", 1)[-1] not in _SAFE_ENV_SUFFIXES
    return True


def check_path(path: str) -> str | None:
    """Return a block reason when a file path points at a secret file."""
    name = re.split(r"[\\/]", path.strip())[-1]
    return _SECRET_REASON if name and _is_secret_name(name) else None


def check_command(command: str) -> str | None:
    """Return a block reason for a dangerous shell command, otherwise None."""
    for pattern, reason in _COMPILED:
        if pattern.search(command):
            return reason
    for token in _TOKEN_SPLIT.split(command):
        if token and check_path(token):
            return _SECRET_REASON
    return None


def _strings(value: object) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                yield item


def check_tool_call(payload: dict) -> str | None:
    """Inspect a hook payload from any supported agent."""
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None
    command = tool_input.get("command")
    if isinstance(command, list):
        # Codex може передати argv-масив: ["bash", "-lc", "<script>"].
        command = " ".join(str(part) for part in command)
    if isinstance(command, str):
        reason = check_command(command)
        if reason:
            return reason
    for key, value in tool_input.items():
        if "path" in key.lower():
            for path in _strings(value):
                reason = check_path(path)
                if reason:
                    return reason
    return None


def main() -> int:
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("payload is not an object")
    except ValueError as exc:
        print(f"{PREFIX}: unreadable hook input ({exc}); call not checked", file=sys.stderr)
        return 1
    reason = check_tool_call(payload)
    if reason:
        print(f"{PREFIX}: blocked: {reason}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
