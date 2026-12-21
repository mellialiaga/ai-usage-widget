"""Readers for each usage source.

Design rule: every reader only *reads local files* written by the official
clients (Claude Code, Codex CLI). Nothing here touches credentials, cookies or
private web endpoints.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from . import paths

FIVE_HOURS = 300
SEVEN_DAYS = 10080


@dataclass
class Window:
    """One rate-limit window (e.g. the 5-hour session or the 7-day week)."""

    minutes: int | None
    used_percent: float | None
    resets_at: float | None  # Unix epoch seconds

    def has_reset(self, now: float) -> bool:
        return self.resets_at is not None and now >= self.resets_at

    def effective_percent(self, now: float) -> float | None:
        """Usage to show now: once the reset time has passed, the window starts again at 0."""
        if self.has_reset(now):
            return 0.0
        return self.used_percent


@dataclass
class Reading:
    """What one provider reported, and when."""

    provider: str  # "claude" | "chatgpt"
    windows: list[Window] = field(default_factory=list)
    captured_at: float | None = None
    source: str = ""
    problem: str | None = None  # human-readable reason when there is no data

    @property
    def ok(self) -> bool:
        return self.problem is None and bool(self.windows)


# --------------------------------------------------------------------------- Claude


def _num(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return None
    return None


def extract_claude_rate_limits(statusline_input: dict[str, Any]) -> dict[str, dict[str, float]]:
    """Pick only the documented rate-limit fields out of Claude Code's status line JSON.

    See https://code.claude.com/docs/en/statusline (``rate_limits.five_hour`` /
    ``rate_limits.seven_day`` with ``used_percentage`` and ``resets_at``).
    Everything else in the payload (cwd, session id, transcript path...) is dropped.
    """
    out: dict[str, dict[str, float]] = {}
    rate = statusline_input.get("rate_limits")
    if not isinstance(rate, dict):
        return out
    for key in ("five_hour", "seven_day"):
        win = rate.get(key)
        if not isinstance(win, dict):
            continue
        pct = _num(win.get("used_percentage"))
        reset = _num(win.get("resets_at"))
        if pct is None and reset is None:
            continue
        entry: dict[str, float] = {}
        if pct is not None:
            entry["used_percentage"] = pct
        if reset is not None:
            entry["resets_at"] = reset
        out[key] = entry
    return out


def merge_claude_snapshot(previous: dict[str, Any] | None, fresh: dict[str, dict[str, float]], now: float) -> dict[str, Any]:
    """Keep a window from the previous snapshot when the fresh payload omits it.

    Claude Code drops a window from its JSON once that window resets; the
    reader then shows it as reset instead of losing it.
    """
    windows: dict[str, Any] = {}
    if previous and isinstance(previous.get("rate_limits"), dict):
        windows.update(previous["rate_limits"])
    windows.update(fresh)
    return {
        "schema": 1,
        "source": "claude-code-statusline",
        "captured_at": now,
        "rate_limits": windows,
    }


def read_claude(snapshot_path: Path | None = None) -> Reading:
    path = snapshot_path or paths.claude_snapshot_file()
    reading = Reading(provider="claude", source="Claude Code")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        reading.problem = "no-claude-snapshot"
        return reading
    except (OSError, ValueError):
        reading.problem = "unreadable"
        return reading
    rate = data.get("rate_limits") if isinstance(data, dict) else None
    if not isinstance(rate, dict) or not rate:
        reading.problem = "no-claude-snapshot"
        return reading
    for key, minutes in (("five_hour", FIVE_HOURS), ("seven_day", SEVEN_DAYS)):
        win = rate.get(key)
        if isinstance(win, dict):
            reading.windows.append(Window(minutes, _num(win.get("used_percentage")), _num(win.get("resets_at"))))
    reading.captured_at = _num(data.get("captured_at"))
    if not reading.windows:
        reading.problem = "no-claude-snapshot"
    return reading


# --------------------------------------------------------------------------- ChatGPT / Codex


def _parse_iso(ts: Any) -> float | None:
    if not isinstance(ts, str):
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _codex_window(raw: Any, line_time: float | None) -> Window | None:
    if not isinstance(raw, dict):
        return None
    pct = _num(raw.get("used_percent"))
    minutes = _num(raw.get("window_minutes"))
    reset = _num(raw.get("resets_at"))
    if reset is None:
        # Older Codex builds wrote a relative countdown instead of an absolute time.
        rel = _num(raw.get("resets_in_seconds"))
        if rel is not None and line_time is not None:
            reset = line_time + rel
    if pct is None:
        return None
    return Window(int(minutes) if minutes is not None else None, pct, reset)


def parse_codex_line(line: str) -> tuple[float | None, list[Window]] | None:
    """Return (timestamp, windows) when the line is a token_count event with rate limits."""
    try:
        obj = json.loads(line)
    except ValueError:
        return None
    if not isinstance(obj, dict) or obj.get("type") != "event_msg":
        return None
    payload = obj.get("payload")
    if not isinstance(payload, dict) or payload.get("type") != "token_count":
        return None
    limits = payload.get("rate_limits")
    if not isinstance(limits, dict):
        return None
    when = _parse_iso(obj.get("timestamp"))
    windows = [w for w in (_codex_window(limits.get(k), when) for k in ("primary", "secondary")) if w]
    if not windows:
        return None
    # Name windows by length, never by position: on some accounts "primary" is the weekly one.
    windows.sort(key=lambda w: (w.minutes is None, w.minutes or 0))
    return when, windows


def _tail_lines(path: Path, max_bytes: int = 1_000_000) -> list[str]:
    with path.open("rb") as fh:
        fh.seek(0, os.SEEK_END)
        size = fh.tell()
        start = max(0, size - max_bytes)
        fh.seek(start)
        chunk = fh.read()
    text = chunk.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if start > 0 and lines:
        lines = lines[1:]  # first line is probably cut in half
    if lines and not text.endswith("\n"):
        lines = lines[:-1]  # last line may still be being written
    return lines


def _rollout_files(root: Path) -> Iterable[Path]:
    for sub in ("sessions", "archived_sessions"):
        base = root / sub
        if base.is_dir():
            yield from base.rglob("rollout-*.jsonl")


def read_chatgpt(codex_root: Path | None = None, newest_files: int = 8) -> Reading:
    root = codex_root or paths.codex_home()
    reading = Reading(provider="chatgpt", source="Codex")
    files: list[tuple[float, Path]] = []
    for f in _rollout_files(root):
        try:
            files.append((f.stat().st_mtime, f))
        except OSError:
            continue
    if not files:
        reading.problem = "no-codex-sessions"
        return reading
    files.sort(reverse=True)
    best: tuple[float, list[Window]] | None = None
    for mtime, f in files[:newest_files]:
        if best and mtime < best[0]:
            break  # older files cannot hold a newer reading
        try:
            lines = _tail_lines(f)
        except OSError:
            continue
        for line in reversed(lines):
            parsed = parse_codex_line(line)
            if parsed:
                when = parsed[0] if parsed[0] is not None else mtime
                if best is None or when > best[0]:
                    best = (when, parsed[1])
                break
    if best is None:
        reading.problem = "no-codex-limits"
        return reading
    reading.captured_at, reading.windows = best
    return reading


def read_all(cfg: dict[str, Any]) -> list[Reading]:
    out: list[Reading] = []
    if cfg.get("show_claude", True):
        out.append(read_claude())
    if cfg.get("show_chatgpt", True):
        out.append(read_chatgpt())
    return out


# --------------------------------------------------------------------------- formatting helpers


def window_label(minutes: int | None) -> str:
    if minutes == FIVE_HOURS:
        return "Sesión (5 horas)"
    if minutes == SEVEN_DAYS:
        return "Semana (7 días)"
    if minutes is None:
        return "Límite"
    if minutes % 1440 == 0:
        days = minutes // 1440
        return f"Ventana ({days} días)"
    if minutes % 60 == 0:
        return f"Ventana ({minutes // 60} horas)"
    return f"Ventana ({minutes} min)"


def short_label(minutes: int | None) -> str:
    if minutes == FIVE_HOURS:
        return "5h"
    if minutes == SEVEN_DAYS:
        return "7d"
    if minutes and minutes % 1440 == 0:
        return f"{minutes // 1440}d"
    if minutes and minutes % 60 == 0:
        return f"{minutes // 60}h"
    return "lím."


def human_duration(seconds: float) -> str:
    seconds = max(0, int(seconds))
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{max(minutes, 1)}m"


def reset_text(win: Window, now: float | None = None) -> str:
    now = time.time() if now is None else now
    if win.resets_at is None:
        return "Sin hora de reinicio"
    if win.has_reset(now):
        return "Se reinició · esperando dato nuevo"
    return f"Se reinicia en {human_duration(win.resets_at - now)}"


def age_text(captured_at: float | None, now: float | None = None) -> str:
    if captured_at is None:
        return ""
    now = time.time() if now is None else now
    secs = now - captured_at
    if secs < 90:
        return "recién"
    return f"hace {human_duration(secs)}"
