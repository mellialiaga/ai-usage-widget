"""Filesystem locations. Every path can be overridden with an environment variable."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def app_home() -> Path:
    """Where the widget keeps its own small files (snapshot, config)."""
    override = os.environ.get("AI_USAGE_WIDGET_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "AIUsageWidget"
    return Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "ai-usage-widget"


def claude_snapshot_file() -> Path:
    return app_home() / "claude-rate-limits.json"


def config_file() -> Path:
    return app_home() / "config.json"


def claude_config_dir() -> Path:
    override = os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(override) if override else Path.home() / ".claude"


def codex_home() -> Path:
    override = os.environ.get("CODEX_HOME")
    return Path(override) if override else Path.home() / ".codex"
