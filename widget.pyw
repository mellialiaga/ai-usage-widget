"""Double-click (or run with pythonw) to open the widget without a console window."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_usage_widget.app import main  # noqa: E402

raise SystemExit(main())
