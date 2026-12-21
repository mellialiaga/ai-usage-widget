"""Entry point Claude Code calls as its status line command (see install.py)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_usage_widget.bridge import main  # noqa: E402

raise SystemExit(main())
