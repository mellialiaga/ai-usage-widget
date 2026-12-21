"""Set up the widget on this computer.

    python install.py              # hook Claude Code's status line + start with Windows
    python install.py --no-startup # only the Claude Code hook
    python install.py --status     # show what is set up
    python install.py --uninstall  # undo everything
"""

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(ROOT))

from ai_usage_widget import installer  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="AI Usage Widget setup")
    parser.add_argument("--uninstall", action="store_true", help="undo every change")
    parser.add_argument("--no-startup", action="store_true", help="do not start with Windows")
    parser.add_argument("--no-claude", action="store_true", help="do not touch Claude Code settings")
    parser.add_argument("--status", action="store_true", help="show what is installed")
    args = parser.parse_args()

    if args.status:
        print(installer.status())
        return 0
    if args.uninstall:
        print(installer.uninstall_claude_hook())
        print(installer.uninstall_startup())
        return 0
    if not args.no_claude:
        print(installer.install_claude_hook(ROOT))
    if not args.no_startup:
        print(installer.install_startup(ROOT))
    print("\nAbrí el widget con doble clic en widget.pyw (o: pythonw widget.pyw).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
