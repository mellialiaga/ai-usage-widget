"""Tiny JSON config with safe defaults. Holds no secrets, by design."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from . import paths

DEFAULTS: dict[str, Any] = {
    "refresh_seconds": 30,
    "always_on_top": True,
    "compact": False,
    "x": None,
    "y": None,
    "show_claude": True,
    "show_chatgpt": True,
    # Pages opened by the "see on the web" menu entries.
    "claude_usage_url": "https://claude.ai/settings/usage",
    "chatgpt_usage_url": "https://chatgpt.com/codex/settings/usage",
    # Snapshots older than this are greyed out as stale.
    "stale_after_minutes": 60,
}


def load(path: Path | None = None) -> dict[str, Any]:
    path = path or paths.config_file()
    data = dict(DEFAULTS)
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(stored, dict):
            data.update({k: v for k, v in stored.items() if k in DEFAULTS or k == "claude_statusline_chain"})
    except (OSError, ValueError):
        pass
    return data


def save(data: dict[str, Any], path: Path | None = None) -> None:
    path = path or paths.config_file()
    atomic_write_json(path, data)


def atomic_write_json(path: Path, data: Any) -> None:
    """Write JSON so a reader never sees a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name, suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
