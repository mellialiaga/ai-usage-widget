# Security policy

AI Usage Widget handles no credentials and makes no network requests, so the attack surface is small: the Claude Code status line bridge, the files it writes in `%LOCALAPPDATA%\AIUsageWidget`, and the changes `install.py` makes to `~/.claude/settings.json` and the Windows startup folder.

If you find a way this project could leak data, run unintended commands, or damage a Claude Code or Codex setup, please report it privately through GitHub's **Security → Report a vulnerability** on this repository rather than in a public issue. You will get a reply as soon as possible.
