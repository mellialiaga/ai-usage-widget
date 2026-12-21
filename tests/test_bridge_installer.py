import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ai_usage_widget import bridge, config, installer, paths

ROOT = Path(__file__).resolve().parents[1]

PAYLOAD = {
    "model": {"display_name": "Opus"},
    "cwd": "/private",
    "rate_limits": {"five_hour": {"used_percentage": 9, "resets_at": 2000000000},
                    "seven_day": {"used_percentage": 4.4, "resets_at": 2000500000}},
}


class Env(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {
            "AI_USAGE_WIDGET_HOME": str(base / "home"),
            "CLAUDE_CONFIG_DIR": str(base / "claude"),
            "CODEX_HOME": str(base / "codex"),
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()


class BridgeTests(Env):
    def run_bridge(self, data: bytes) -> str:
        out = io.StringIO()
        self.assertEqual(bridge.main(io.BytesIO(data), out), 0)
        return out.getvalue()

    def test_writes_snapshot_without_private_fields(self):
        out = self.run_bridge(json.dumps(PAYLOAD).encode())
        self.assertEqual(out, "[Opus] 5h 9% · 7d 4%\n")
        snap = json.loads(paths.claude_snapshot_file().read_text())
        self.assertEqual(snap["rate_limits"]["five_hour"]["used_percentage"], 9)
        self.assertNotIn("/private", json.dumps(snap))

    def test_garbage_input_never_fails(self):
        self.assertEqual(self.run_bridge(b"\x00not json"), "\n")
        self.assertFalse(paths.claude_snapshot_file().exists())

    def test_chains_previous_command(self):
        cmd = f'"{sys.executable.replace(chr(92), "/")}" -c "import sys; d=sys.stdin.read(); print(\'prev:\' + str(len(d) > 0))"'
        config.save({**config.load(), "claude_statusline_chain": cmd})
        self.assertEqual(self.run_bridge(json.dumps(PAYLOAD).encode()), "prev:True\n")
        self.assertTrue(paths.claude_snapshot_file().exists())

    def test_real_entry_point(self):
        import subprocess
        done = subprocess.run([sys.executable, str(ROOT / "claude_statusline.py")],
                              input=json.dumps(PAYLOAD).encode(), capture_output=True, timeout=30)
        self.assertEqual(done.returncode, 0)
        self.assertEqual(done.stdout.decode("utf-8").strip(), "[Opus] 5h 9% · 7d 4%")


class InstallerTests(Env):
    def settings(self):
        return json.loads((paths.claude_config_dir() / "settings.json").read_text())

    def test_install_fresh_and_uninstall(self):
        installer.install_claude_hook(ROOT)
        self.assertIn("claude_statusline.py", self.settings()["statusLine"]["command"])
        installer.uninstall_claude_hook()
        self.assertNotIn("statusLine", self.settings())

    def test_preserves_existing_statusline(self):
        p = paths.claude_config_dir() / "settings.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps({"model": "opus", "statusLine": {"type": "command", "command": "~/.claude/mine.sh", "padding": 2}}))
        installer.install_claude_hook(ROOT)
        s = self.settings()
        self.assertEqual(s["model"], "opus")
        self.assertEqual(s["statusLine"]["padding"], 2)
        self.assertEqual(config.load()["claude_statusline_chain"], "~/.claude/mine.sh")
        self.assertTrue(list(p.parent.glob("settings.json.bak-aiusage-*")))
        installer.install_claude_hook(ROOT)  # idempotent: does not chain itself
        self.assertEqual(config.load()["claude_statusline_chain"], "~/.claude/mine.sh")
        installer.uninstall_claude_hook()
        self.assertEqual(self.settings()["statusLine"]["command"], "~/.claude/mine.sh")
        self.assertNotIn("claude_statusline_chain", config.load())

    def test_status_runs(self):
        self.assertIn("Puente de Claude Code", installer.status())


if __name__ == "__main__":
    unittest.main()
