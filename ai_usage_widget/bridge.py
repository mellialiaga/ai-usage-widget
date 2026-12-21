"""Claude Code status line bridge.

Claude Code runs this command and pipes its documented status line JSON to
stdin (https://code.claude.com/docs/en/statusline). The bridge:

1. keeps only ``rate_limits.five_hour`` / ``rate_limits.seven_day`` and writes
   them to a local snapshot the widget reads;
2. runs the user's previous status line command, if there was one, with the
   same input, so their existing status line keeps working;
3. otherwise prints a compact line such as ``5h 9% · 7d 4%``.

It must never break Claude Code, so every failure is swallowed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from typing import Any

from . import config, paths
from .sources import extract_claude_rate_limits, merge_claude_snapshot


def write_snapshot(payload: dict[str, Any], now: float | None = None) -> bool:
    fresh = extract_claude_rate_limits(payload)
    if not fresh:
        return False
    now = time.time() if now is None else now
    target = paths.claude_snapshot_file()
    previous = None
    try:
        previous = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    config.atomic_write_json(target, merge_claude_snapshot(previous, fresh, now))
    return True


def compact_line(payload: dict[str, Any]) -> str:
    fresh = extract_claude_rate_limits(payload)
    parts = []
    for key, short in (("five_hour", "5h"), ("seven_day", "7d")):
        pct = fresh.get(key, {}).get("used_percentage")
        if pct is not None:
            parts.append(f"{short} {pct:.0f}%")
    model = payload.get("model", {}).get("display_name") if isinstance(payload.get("model"), dict) else None
    line = " · ".join(parts)
    if model:
        line = f"[{model}] {line}".strip()
    return line


def _windows_shell(command: str) -> list[str]:
    """Run a chained command the way Claude Code does on Windows: Git Bash if present, else PowerShell."""
    candidates = [shutil.which("bash")]
    for env in ("ProgramFiles", "ProgramW6432", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            candidates.append(os.path.join(base, "Git", "bin", "bash.exe"))
            candidates.append(os.path.join(base, "Programs", "Git", "bin", "bash.exe"))
    for bash in candidates:
        # Skip WSL's bash.exe in System32: it would run in Linux, not in Git Bash.
        if bash and os.path.isfile(bash) and "system32" not in bash.lower():
            return [bash, "-c", command]
    return ["powershell", "-NoProfile", "-Command", command]


def run_chain(command: str, raw: bytes) -> str | None:
    try:
        if sys.platform == "win32":
            done = subprocess.run(_windows_shell(command), input=raw, capture_output=True, timeout=5)
        else:
            done = subprocess.run(command, input=raw, capture_output=True, shell=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    # Normalise Windows line endings so the chained line looks the same in Claude Code.
    return done.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n").rstrip("\n")


def main(stdin: Any = None, stdout: Any = None) -> int:
    stdin = stdin if stdin is not None else sys.stdin.buffer
    if stdout is None:
        # Claude Code reads the status line as UTF-8; Windows consoles default to cp1252.
        try:
            sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        except (AttributeError, ValueError):
            pass
        stdout = sys.stdout
    try:
        raw = stdin.read()
    except Exception:  # noqa: BLE001 - never break the host
        return 0
    try:
        payload = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
        if not isinstance(payload, dict):
            payload = {}
    except Exception:  # noqa: BLE001
        payload = {}
    try:
        write_snapshot(payload)
    except Exception:  # noqa: BLE001
        pass
    out = None
    try:
        chain = config.load().get("claude_statusline_chain")
        if isinstance(chain, str) and chain.strip():
            out = run_chain(chain, raw if isinstance(raw, bytes) else raw.encode("utf-8"))
    except Exception:  # noqa: BLE001
        out = None
    if out is None:
        try:
            out = compact_line(payload)
        except Exception:  # noqa: BLE001
            out = ""
    try:
        stdout.write(out + "\n")
        stdout.flush()
    except Exception:  # noqa: BLE001
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
