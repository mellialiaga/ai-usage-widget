"""Install / uninstall helpers: the Claude Code status line hook and the Windows startup entry.

Every change is reversible: ``settings.json`` is backed up before it is touched,
a previous status line command is preserved and chained, and ``--uninstall``
puts it back.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from . import config, paths

MARKER = "claude_statusline.py"
STARTUP_NAME = "AI Usage Widget.pyw"


# --------------------------------------------------------------------------- command building


def _short_path(path: Path) -> str:
    """On Windows, use the 8.3 short path so the command needs no quotes.

    Claude Code runs the status line through Git Bash or PowerShell, and the two
    quote paths differently; a path without spaces works in both.
    """
    text = str(path)
    if sys.platform == "win32":
        try:
            import ctypes

            buf = ctypes.create_unicode_buffer(1024)
            if ctypes.windll.kernel32.GetShortPathNameW(text, buf, 1024):  # type: ignore[attr-defined]
                text = buf.value
        except Exception:  # noqa: BLE001
            pass
    return text.replace("\\", "/")


def console_python() -> Path:
    """The console interpreter (python.exe), even when launched from pythonw.exe."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        candidate = exe.with_name("python.exe")
        if candidate.exists():
            return candidate
    return exe


def bridge_command(repo_root: Path) -> str:
    py = _short_path(console_python())
    script = _short_path(repo_root / MARKER)
    if " " in py or " " in script:
        # Fallback that works in Git Bash; PowerShell users need a path without spaces.
        return f'"{py}" "{script}"'
    return f"{py} {script}"


# --------------------------------------------------------------------------- Claude Code settings


def _settings_path() -> Path:
    return paths.claude_config_dir() / "settings.json"


def _read_settings(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} is not a JSON object")
    return data


def _backup(path: Path) -> Path | None:
    if not path.exists():
        return None
    dest = path.with_name(f"{path.name}.bak-aiusage-{time.strftime('%Y%m%d-%H%M%S')}")
    shutil.copy2(path, dest)
    return dest


def install_claude_hook(repo_root: Path) -> str:
    path = _settings_path()
    settings = _read_settings(path)
    current = settings.get("statusLine")
    cfg = config.load()
    messages = []
    if isinstance(current, dict) and MARKER in str(current.get("command", "")):
        messages.append("Claude Code ya usa el puente; lo actualizo.")
    elif isinstance(current, dict) and current.get("command"):
        cfg["claude_statusline_chain"] = current["command"]
        config.save(cfg)
        messages.append("Tu barra de estado anterior se conserva: el puente la sigue ejecutando.")
    backup = _backup(path)
    if backup:
        messages.append(f"Copia de seguridad: {backup}")
    new_line = dict(current) if isinstance(current, dict) else {}
    new_line.update({"type": "command", "command": bridge_command(repo_root)})
    settings["statusLine"] = new_line
    config.atomic_write_json(path, settings)
    messages.append(f"Listo: {path}")
    return "\n".join(messages)


def uninstall_claude_hook() -> str:
    path = _settings_path()
    settings = _read_settings(path)
    current = settings.get("statusLine")
    if not (isinstance(current, dict) and MARKER in str(current.get("command", ""))):
        return "Claude Code no tiene el puente instalado; no cambio nada."
    _backup(path)
    cfg = config.load()
    chain = cfg.pop("claude_statusline_chain", None)
    if chain:
        current["command"] = chain
        settings["statusLine"] = current
        msg = "Volví a poner tu barra de estado anterior."
    else:
        settings.pop("statusLine", None)
        msg = "Saqué el puente de la barra de estado."
    config.atomic_write_json(path, settings)
    config.save(cfg)
    return msg


# --------------------------------------------------------------------------- Windows startup


def startup_dir() -> Path | None:
    if sys.platform != "win32":
        return None
    appdata = os.environ.get("APPDATA")
    if not appdata:
        return None
    return Path(appdata) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"


def install_startup(repo_root: Path) -> str:
    folder = startup_dir()
    if folder is None:
        return "El inicio automático solo existe en Windows; lo salteo."
    folder.mkdir(parents=True, exist_ok=True)
    launcher = folder / STARTUP_NAME
    launcher.write_text(
        "import runpy, sys\n"
        f"sys.path.insert(0, {str(repo_root)!r})\n"
        f"runpy.run_path({str(repo_root / 'widget.pyw')!r}, run_name='__main__')\n",
        encoding="utf-8",
    )
    return f"Se abrirá solo al iniciar Windows ({launcher})."


def uninstall_startup() -> str:
    folder = startup_dir()
    if folder is None:
        return "Sin inicio automático que quitar."
    launcher = folder / STARTUP_NAME
    if launcher.exists():
        launcher.unlink()
        return "Quité el inicio automático."
    return "No estaba en el inicio automático."


def status() -> str:
    lines = []
    try:
        cur = _read_settings(_settings_path()).get("statusLine")
    except (OSError, ValueError) as exc:
        cur = None
        lines.append(f"No pude leer settings.json de Claude Code: {exc}")
    hooked = isinstance(cur, dict) and MARKER in str(cur.get("command", ""))
    lines.append(f"Puente de Claude Code: {'instalado' if hooked else 'no instalado'}")
    snap = paths.claude_snapshot_file()
    lines.append(f"Último dato de Claude: {'sí' if snap.exists() else 'todavía ninguno'} ({snap})")
    sessions = paths.codex_home() / "sessions"
    lines.append(f"Sesiones de Codex: {'encontradas' if sessions.is_dir() else 'no encontradas'} ({sessions})")
    folder = startup_dir()
    if folder is not None:
        lines.append(f"Inicio automático: {'sí' if (folder / STARTUP_NAME).exists() else 'no'}")
    return "\n".join(lines)
