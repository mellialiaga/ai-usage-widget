<div align="center">

# AI Usage Widget

**Your Claude and ChatGPT (Codex) plan limits, always on screen.**

A tiny always-on-top Windows widget that shows the 5-hour session and the 7-day weekly limit of your Claude and ChatGPT plans, how much of each you have used, and when each resets. No sign-in, no cookies, no tokens.

[![CI](https://github.com/mellialiaga/ai-usage-widget/actions/workflows/ci.yml/badge.svg)](https://github.com/mellialiaga/ai-usage-widget/actions/workflows/ci.yml)
![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

<img src="docs/widget-full.png" alt="Full panel: Claude and ChatGPT (Codex) 5-hour and weekly usage with reset countdowns" width="318">
&nbsp;&nbsp;
<img src="docs/widget-compact.png" alt="Compact mode: one line per provider" width="252">

<sub>Demo data. The interface is in Spanish; code and docs are in English.</sub>

</div>

> **Unofficial.** This is a community project. It is not made, endorsed or supported by Anthropic or OpenAI. "Claude" and "ChatGPT" are trademarks of their owners.

---

## Contents

- [Why another usage tracker?](#why-another-usage-tracker)
- [Features](#features)
- [Quick start](#quick-start)
- [How it works](#how-it-works)
- [Privacy and security](#privacy-and-security)
- [Using the widget](#using-the-widget)
- [Configuration](#configuration)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Limitations](#limitations)
- [Development](#development)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## Why another usage tracker?

Hitting a usage limit in the middle of a long agent run is expensive. Most trackers avoid that by replaying a browser cookie or a subscription OAuth token against private endpoints. That approach is fragile, puts a live credential on disk in a third-party app, and for Claude it conflicts with Anthropic's published policy that third parties may not *"collect, store, or intermediate Claude.ai credentials or session tokens"* ([Claude Code legal and compliance](https://code.claude.com/docs/en/legal-and-compliance)).

AI Usage Widget takes the opposite approach: **it never reads, stores or sends a credential.** It only reads data that the official clients already write on your own machine.

## Features

- **Both providers in one panel:** Claude (5-hour session and 7-day week) and ChatGPT via Codex (5-hour and weekly windows).
- **Reset countdowns:** "Se reinicia en 2h 14m", "6d 18h".
- **Honest freshness:** every reading shows how old it is, turns grey when it is stale, and drops to 0% with a note once its reset time has passed.
- **Colour thresholds:** amber from 75%, red from 90%.
- **Always on top, out of the way:** frameless, draggable, remembers its position, compact one-line mode, single instance.
- **Keeps your terminal as it was:** if you already have a Claude Code status line, it is preserved and still runs.
- **Starts with Windows** (optional), and everything is reversible with `--uninstall`.
- **Zero dependencies:** Python standard library and Tk only. About 1,000 lines, 18 unit tests, CI on Windows and Ubuntu.

## Quick start

**Requirements:** Windows 10 or 11, Python 3.10+ ([python.org](https://www.python.org/downloads/) with *tcl/tk* ticked, the default, or the Microsoft Store), and a Claude Pro/Max/Ultra plan used through [Claude Code](https://code.claude.com/) and/or a ChatGPT plan used through Codex.

```powershell
git clone https://github.com/mellialiaga/ai-usage-widget.git
cd ai-usage-widget
python install.py
python widget.pyw
```

No Git? Use **Code → Download ZIP**, unzip it to a permanent folder (for example `C:\Tools\ai-usage-widget`) and run the last two commands there.

Then send one message in Claude Code (and/or Codex). The panel fills in within 30 seconds.

`install.py` does two things, both reversible:

1. Points Claude Code's `statusLine` at the bridge, after backing up `~/.claude/settings.json`.
2. Adds the widget to Windows startup.

| Command | What it does |
|---|---|
| `python install.py` | Claude Code hook and start with Windows |
| `python install.py --no-startup` | Claude Code hook only |
| `python install.py --no-claude` | Start with Windows only (ChatGPT/Codex only) |
| `python install.py --status` | Show what is set up and where the data lives |
| `python install.py --uninstall` | Restore your previous status line and remove the startup entry |

## How it works

```mermaid
flowchart LR
    CC[Claude Code] -- "status line JSON (stdin)" --> B[claude_statusline.py]
    B -- "rate_limits only" --> S[("claude-rate-limits.json")]
    B -- "your previous status line, if any" --> CC
    CX[Codex CLI / app] -- writes --> R[("~/.codex/sessions/**/rollout-*.jsonl")]
    S --> W[widget.pyw]
    R --> W
```

| Provider | Source | Official? | What it covers | Freshness |
|---|---|---|---|---|
| Claude | Claude Code's [status line JSON](https://code.claude.com/docs/en/statusline): `rate_limits.five_hour` and `rate_limits.seven_day` | Documented by Anthropic | Plan-wide 5-hour and weekly usage (claude.ai, Desktop, mobile and Claude Code all count toward it) | Updates whenever Claude Code talks to the API |
| ChatGPT | Codex session files, `token_count` events with `rate_limits` | Written by OpenAI's Codex clients; the format is not formally documented | Codex 5-hour and weekly limits of your ChatGPT plan | Updates whenever Codex talks to the API |
| ChatGPT chat | None | No public source | Message caps in the ChatGPT app are not exposed anywhere | Right-click → open the usage page on the web |

**The bridge** (`ai_usage_widget/bridge.py`) is registered as Claude Code's status line command. It keeps only the two documented rate-limit windows (the working directory, session id, transcript path and everything else are discarded), writes them atomically, and prints a status line. It is written so that it can never break Claude Code: every failure is swallowed and it always exits 0.

**The Codex reader** (`ai_usage_widget/sources.py`) tails the newest rollout files, takes the latest `rate_limits` snapshot, names windows by `window_minutes` rather than by position (which varies between accounts), supports both `resets_at` and the older `resets_in_seconds`, and ignores a half-written last line.

**The widget** (`ai_usage_widget/app.py`) is a frameless Tk window that polls both sources every 30 seconds. Reading two small local files is all it does.

## Privacy and security

- **No credentials.** The widget never asks for, reads, stores or sends passwords, cookies, session keys or OAuth tokens.
- **No network.** It makes no network requests. The only outbound action is opening a usage page in your own browser when you click that menu entry.
- **Minimal data.** The Claude snapshot holds four numbers and a timestamp. Nothing from your conversations, prompts or projects is read or stored.
- **Local only.** Files live in `%LOCALAPPDATA%\AIUsageWidget`. Delete the folder and nothing is left behind.
- **Reversible setup.** `settings.json` is backed up before every change, and `--uninstall` restores your previous status line.

Found a security issue? See [SECURITY.md](SECURITY.md).

## Using the widget

- **Move it:** drag the title bar.
- **Buttons:** ↻ refresh · ⊙ always on top · – compact/full · ✕ close.
- **Right-click** anywhere: open the Claude or ChatGPT usage page on the web, show or hide a provider, switch compact mode, quit.

## Configuration

Settings live in `%LOCALAPPDATA%\AIUsageWidget\config.json`. The widget writes it for you; edit it while the widget is closed.

| Key | Default | Meaning |
|---|---|---|
| `refresh_seconds` | `30` | How often the panel re-reads the sources |
| `stale_after_minutes` | `60` | When a reading is greyed out as old |
| `always_on_top` | `true` | Keep the panel above other windows |
| `compact` | `false` | Start in one-line mode |
| `show_claude`, `show_chatgpt` | `true` | Which providers to show |
| `claude_usage_url`, `chatgpt_usage_url` | official usage pages | Pages opened from the right-click menu |

Environment overrides: `AI_USAGE_WIDGET_HOME` (data folder), `CLAUDE_CONFIG_DIR` (default `~/.claude`), `CODEX_HOME` (default `~/.codex`).

## Troubleshooting

| Symptom | Fix |
|---|---|
| Double-clicking `widget.pyw` does nothing | Windows hides errors for `.pyw` files. Run `python widget.pyw` in PowerShell inside the folder to see the message. If `.pyw` is not linked to Python, right-click → Open with → `pythonw.exe`. |
| `No module named 'tkinter'` | Re-run the Python installer, choose **Modify** and tick **tcl/tk and IDLE**. |
| Claude says "Todavía sin dato" | Send a message in Claude Code, then wait up to 30 seconds. `python install.py --status` shows whether the bridge is installed. Claude Code only reports limits for Pro, Max and Ultra plans. |
| Claude Code's status line is blank or broken | Run `python install.py --uninstall`, then `python install.py` again. If your Python path has spaces and you use PowerShell instead of Git Bash, install Python to a path without spaces. |
| ChatGPT says "No encontré sesiones de Codex" | The widget reads Codex, not the ChatGPT chat app. Use Codex once, or hide the section with right-click → Ocultar ChatGPT. |
| Numbers look old | They move only when Claude Code or Codex sends a request. The age label tells you how old they are. |
| Nothing appears at startup | Run `python install.py --status`, and check that the startup entry exists. |

## FAQ

**Is this allowed?** The widget only reads what Claude Code and Codex already write on your machine, through Claude Code's documented status line feature. It does not log in on your behalf, call private endpoints or handle credentials.

**Does it count my claude.ai and mobile usage?** Yes. The percentages are plan-wide; they only *refresh* when Claude Code makes a request.

**Can it show the ChatGPT chat message cap?** No. OpenAI does not expose it, and this project will not scrape it.

**macOS or Linux?** The core works there and CI runs the tests on Ubuntu, but setup and startup are only built and tested for Windows today. Contributions welcome.

## Limitations

- Claude's numbers only move when Claude Code makes a request; heavy use of the claude.ai app in between shows up on the next one.
- Claude Code exposes `rate_limits` only for Pro, Max and Ultra subscribers.
- The Codex rollout format is OpenAI's internal format and may change. The reader is defensive and falls back to a clear "no data" message rather than wrong numbers.
- Message caps in the ChatGPT chat app cannot be read by any supported means.

## Development

```bash
python -m unittest discover -s tests -v
```

```
ai_usage_widget/
├── app.py        # Tk panel
├── bridge.py     # Claude Code status line bridge
├── sources.py    # Claude snapshot + Codex rollout readers, formatting
├── installer.py  # settings.json hook (with backup), Windows startup
├── config.py     # JSON config, atomic writes
└── paths.py      # file locations and environment overrides
```

CI runs the suite on Windows and Ubuntu with Python 3.10, 3.12 and 3.13. The Windows runners caught two real bugs before release (console code page and CRLF output), which is why both platforms stay in the matrix.

## Roadmap

- [ ] Tray icon with the current percentage
- [ ] Desktop notification when a window crosses 90%
- [ ] macOS menu bar and Linux autostart
- [ ] Packaged `.exe` so Python is not required
- [ ] English interface option

## Contributing

Issues and pull requests are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first. The one hard rule: no feature may read, store or send a credential.

## License

[MIT](LICENSE).
