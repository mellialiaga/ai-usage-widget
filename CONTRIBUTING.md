# Contributing

Thanks for helping. A few ground rules keep this project small and trustworthy.

## Principles

1. **No credentials, ever.** No feature may read, store or send passwords, cookies, session keys or OAuth tokens, or call private web endpoints. Data comes only from files the official clients already write locally.
2. **Zero runtime dependencies.** Standard library and Tk only.
3. **Never break the host.** The Claude Code bridge must always exit 0 and print something, whatever input it gets.
4. **Honest numbers.** When data is missing or old, say so; never guess.

## Workflow

1. Open an issue describing the problem or idea.
2. Fork, create a branch, make the change with tests.
3. Run `python -m unittest discover -s tests -v`.
4. Open a pull request. CI must pass on Windows and Ubuntu.

Code is English; interface strings are currently Spanish and live in `app.py` and `sources.py`.
