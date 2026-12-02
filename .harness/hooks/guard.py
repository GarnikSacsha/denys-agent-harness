"""Cross-agent pre-tool guard for the Denys Agent Harness.

One script serves Claude Code (PreToolUse), Codex (PreToolUse) and Gemini CLI
(BeforeTool). All three send a JSON object with ``tool_name`` and ``tool_input``
on stdin and treat exit code 2 as "block, stderr is the reason".

Two decision levels:

- block: never allowed for agents (exit 2 everywhere).
- ask: allowed only with Denys's approval. Claude Code gets a native permission
  prompt (``permissionDecision: "ask"``). Codex hooks cannot ask, so commands
  covered by ``.codex/rules/harness.rules`` pass here and Codex prompts; the
  rest fail closed. Gemini CLI hooks cannot ask either, so asks fail closed.

Usage: ``guard.py --agent claude|codex|gemini`` (default: fail closed).
Exit codes: 0 = allow (or Claude ask via JSON), 2 = block, 1 = unreadable input.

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


# Початок окремої команди: щоб `echo "deploy"` не вважався деплоєм.
_START = r"(?:^|[;&|(]\s*|\b(?:npx|sudo|pnpm\s+dlx|bunx)\s+)"

# (pattern, flags, reason, covered by .codex/rules/harness.rules)
_ASK_RULES: tuple[tuple[str, int, str, bool], ...] = (
    (_GIT + r"(?:commit|merge|rebase|push|revert|cherry-pick)(?=$|[\s;&|)])", 0,
     "commit, merge, rebase, revert and push change recorded or shared history", True),
    (r"\bgh\s+(?:pr\s+(?:create|merge|close|ready)|release\s+(?:create|delete|edit|upload)"
     r"|repo\s+(?:create|delete|edit|rename|archive))\b", 0,
     "this publishes to or changes GitHub", True),
    (_START + r"(?:(?:npm|pnpm|yarn|cargo)\s+publish|docker\s+push|twine\s+upload)\b", 0,
     "publishing a package or image is an external release", True),
    (_START + r"(?:vercel\b|netlify\s+deploy|(?:fly|flyctl)\s+deploy|railway\s+up|firebase\s+deploy"
     r"|wrangler\s+(?:deploy|publish)|(?:serverless|sls)\s+deploy|pulumi\s+(?:up|destroy))", _I,
     "deployment changes a running environment", True),
    (_START + r"(?:terraform\s+(?:apply|destroy|import)|kubectl\s+(?:apply|delete|create|replace|patch"
     r"|rollout|scale|drain)|helm\s+(?:install|upgrade|uninstall|rollback))\b", 0,
     "this changes infrastructure", True),
    (_START + r"(?:dropdb|prisma\s+migrate\s+reset|prisma\s+db\s+push|rails\s+db:(?:drop|reset)"
     r"|alembic\s+downgrade)\b", 0,
     "this destroys or rewrites database state", True),
    (r"\b(?:drop\s+(?:database|table|schema)|truncate(?:\s+table)?\s+[\w.\"`]+)", _I,
     "destructive SQL needs an approved backup and target check", False),
    (r"\bdelete\s+from\s+[\w.\"`]+(?![^;'\"]*\bwhere\b)", _I,
     "DELETE without WHERE removes every row", False),
)
_ASK_COMPILED = tuple((re.compile(p, f), reason, covered) for p, f, reason, covered in _ASK_RULES)

# Каталоги збірки та кешів можна видаляти без апруву: вони відтворюються.
_REBUILDABLE = {
    "node_modules", "dist", "build", "out", "target", "coverage", ".pytest_cache", "__pycache__",
    ".mypy_cache", ".ruff_cache", ".next", ".nuxt", ".turbo", ".cache", ".venv", "venv", "tmp", ".tmp",
}
_RECURSIVE_REASON = "recursive delete of source or data; only build and cache directories are routine"


def _recursive_delete_targets(command: str) -> list[str]:
    targets: list[str] = []
    for segment in re.split(r"[;&|\n]+", command):
        tokens = [token.strip("'\"") for token in segment.split()]
        while tokens and tokens[0].lower() in ("sudo", "command"):
            tokens.pop(0)
        if not tokens:
            continue
        name = tokens[0].lower()
        flags = [t for t in tokens[1:] if t.startswith("-") or (t.startswith("/") and len(t) == 2)]
        args = [t for t in tokens[1:] if t not in flags]
        unix = name == "rm" and any(
            t == "--recursive" or (not t.startswith("--") and "r" in t.lower()) for t in flags)
        windows = name in ("remove-item", "ri", "rm", "rmdir", "rd", "del", "erase") and any(
            t.lower() in ("-recurse", "-r", "/s") for t in flags)
        if unix or windows:
            targets.extend(args)
    return targets


def _needs_delete_approval(command: str) -> bool:
    for target in _recursive_delete_targets(command):
        name = re.split(r"[\\/]", re.sub(r"^\.[\\/]", "", target).rstrip("\\/"))[-1]
        if name not in _REBUILDABLE:
            return True
    return False


# Codex execpolicy зіставляє argv з початку, тож обгорнуті форми правила не бачать.
_WRAPPED = re.compile(r"\b(?:npx|sudo|bunx|pnpm\s+dlx)\s|\bgit\s+-[cC]\s")


def _classify(command: str) -> tuple[str | None, str | None, bool]:
    reason = check_command(command)
    if reason:
        return "block", reason, False
    for pattern, reason, covered in _ASK_COMPILED:
        if pattern.search(command):
            return "ask", reason, covered and not _WRAPPED.search(command)
    if _needs_delete_approval(command):
        return "ask", _RECURSIVE_REASON, False
    return None, None, False


def classify_command(command: str) -> tuple[str | None, str | None]:
    """Return ("block"|"ask"|None, reason) for a shell command."""
    decision, reason, _ = _classify(command)
    return decision, reason


def _strings(value: object) -> Iterable[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                yield item


def check_tool_call(payload: dict) -> tuple[str | None, str | None, bool]:
    """Inspect a hook payload from any supported agent: (decision, reason, codex_covered)."""
    tool_input = payload.get("tool_input")
    if not isinstance(tool_input, dict):
        return None, None, False
    for key, value in tool_input.items():
        if "path" in key.lower():
            for path in _strings(value):
                reason = check_path(path)
                if reason:
                    return "block", reason, False
    command = tool_input.get("command")
    if isinstance(command, list):
        # Codex може передати argv-масив: ["bash", "-lc", "<script>"].
        command = " ".join(str(part) for part in command)
    if isinstance(command, str):
        return _classify(command)
    return None, None, False


def _agent(argv: list[str]) -> str:
    if "--agent" in argv:
        index = argv.index("--agent")
        if index + 1 < len(argv):
            return argv[index + 1]
    return "generic"


def main(argv: list[str] | None = None) -> int:
    agent = _agent(sys.argv[1:] if argv is None else argv)
    # Агенти читають вивід хуків як UTF-8; консоль Windows за замовчуванням cp1251/cp866.
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    raw = sys.stdin.buffer.read().decode("utf-8", errors="replace")
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("payload is not an object")
    except ValueError as exc:
        print(f"{PREFIX}: unreadable hook input ({exc}); call not checked", file=sys.stderr)
        return 1
    decision, reason, codex_covered = check_tool_call(payload)
    if decision == "block":
        print(f"{PREFIX}: blocked: {reason}", file=sys.stderr)
        return 2
    if decision == "ask":
        if agent == "claude":
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": f"{PREFIX}: approval required: {reason}",
            }}))
            return 0
        if agent == "codex" and codex_covered:
            return 0  # .codex/rules/harness.rules покаже запит на підтвердження.
        # Агент не вміє запитати дозвіл через хук: безпечніше заблокувати.
        print(f"{PREFIX}: needs Denys's approval: {reason}. This agent cannot request approval "
              "through its hook: ask Denys in chat to run it or to approve another way.", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
