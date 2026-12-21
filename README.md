# AI Usage Widget

A small, always-on-top desktop panel that keeps your **Claude** and **ChatGPT (Codex)** plan limits in view: the 5-hour session, the 7-day week, how much of each you have used, and when each resets.

<p>
  <img src="docs/widget-full.png" alt="Full panel: Claude and ChatGPT (Codex) 5-hour and weekly usage with reset countdowns" width="318">
  &nbsp;
  <img src="docs/widget-compact.png" alt="Compact mode: one line per provider" width="252">
</p>

*Demo data. UI strings are in Spanish (Rioplatense); code and docs are in English.*

## Why this design

Most usage trackers get their numbers by replaying a browser cookie or a subscription OAuth token against private endpoints. That is fragile, and for Claude it conflicts with Anthropic's published policy that third parties may not *"collect, store, or intermediate Claude.ai credentials or session tokens"* ([Claude Code legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)).

This widget takes the opposite approach: **it never reads, stores or sends a credential**. It only reads data that the official clients already write on your own machine.

| Provider | Source | Official? | What it covers | Freshness |
|---|---|---|---|---|
| Claude | Claude Code's [status line JSON](https://code.claude.com/docs/en/statusline) (`rate_limits.five_hour`, `rate_limits.seven_day`) | Documented by Anthropic | Plan-wide 5-hour and weekly usage (claude.ai, Desktop, mobile and Claude Code all count toward it) | Updates whenever Claude Code talks to the API |
| ChatGPT | Codex session files (`~/.codex/sessions/**/rollout-*.jsonl`, `token_count` events) | Written by OpenAI's Codex clients; the format is not formally documented | Codex 5-hour and weekly limits of your ChatGPT plan | Updates whenever Codex talks to the API |
| ChatGPT chat | — | No public source | Message caps in the ChatGPT app are not exposed anywhere | Use the "see on the web" menu entry |

Trade-off, stated plainly: the numbers are as fresh as your last Claude Code or Codex request. Every reading shows its age ("hace 12m") and is greyed out after `stale_after_minutes`. When a reset time passes, the window drops to 0% and says so until a new reading arrives.

## How it works

```
Claude Code ──stdin JSON──▶ claude_statusline.py ──▶ %LOCALAPPDATA%\AIUsageWidget\claude-rate-limits.json ─┐
                              (keeps rate_limits only;                                                     ├──▶ widget.pyw (Tk, polls every 30 s)
                               chains your previous status line)                                           │
Codex CLI / app ──writes──▶ ~/.codex/sessions/**/rollout-*.jsonl ──────────────────────────────────────────┘
```

- **Bridge** (`ai_usage_widget/bridge.py`): registered as Claude Code's `statusLine` command. It extracts only the two documented rate-limit windows (cwd, session id, transcript path and everything else are dropped), writes them atomically, and prints a status line. If you already had a status line, the installer keeps it and the bridge runs it with the same input, so your terminal looks exactly as before.
- **Codex reader** (`ai_usage_widget/sources.py`): tails the newest rollout files, takes the latest `rate_limits` snapshot, names windows by `window_minutes` (not by position, which varies by account), and supports both `resets_at` and the older `resets_in_seconds`. Half-written last lines are ignored.
- **Widget** (`ai_usage_widget/app.py`): frameless Tk window, draggable, remembers its position, single instance, DPI-aware on Windows. Thresholds: amber at 75%, red at 90%.

Zero third-party dependencies: Python's standard library only.

## Install (Windows 10/11)

1. Install Python 3.10+ from python.org (keep **tcl/tk** ticked, it is on by default) or from the Microsoft Store.
2. Download this repository (Code → Download ZIP) and unzip it somewhere permanent, e.g. `C:\Tools\ai-usage-widget`.
3. In that folder, run:

   ```powershell
   python install.py
   ```

   This hooks Claude Code's status line (backing up `~/.claude/settings.json` first) and adds the widget to Windows startup.
4. Double-click `widget.pyw`.
5. Send one message in Claude Code (and/or Codex). The panel fills in within 30 seconds.

Options: `python install.py --status`, `--no-startup`, `--no-claude`, `--uninstall` (restores your previous status line and removes the startup entry).

## Using it

- Drag by the title. Buttons: ↻ refresh · ⊙ always on top · – compact/full · ✕ close.
- Right-click for: open the usage pages on the web, show/hide a provider, toggle compact mode.
- Settings live in `%LOCALAPPDATA%\AIUsageWidget\config.json` (refresh interval, stale threshold, usage page URLs). No secrets are ever stored there.

## Environment overrides

| Variable | Default |
|---|---|
| `AI_USAGE_WIDGET_HOME` | `%LOCALAPPDATA%\AIUsageWidget` (Windows), `~/.local/state/ai-usage-widget` elsewhere |
| `CLAUDE_CONFIG_DIR` | `~/.claude` |
| `CODEX_HOME` | `~/.codex` |

## Development

```bash
python -m unittest discover -s tests -v
```

CI runs the suite on Windows and Ubuntu across Python 3.10, 3.12 and 3.13.

## Known limits

- Claude's numbers only move when Claude Code makes a request; heavy use in the claude.ai app between Claude Code messages shows up on the next one.
- Claude Code exposes `rate_limits` only for Pro, Max and Ultra subscribers.
- The Codex rollout format is OpenAI's internal format and may change; the reader is defensive and fails to a clear "no data" message rather than wrong numbers.
- Message caps in the ChatGPT chat app are not readable by any supported means.
