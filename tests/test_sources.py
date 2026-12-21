import json
import os
import tempfile
import time
import unittest
from pathlib import Path

from ai_usage_widget import sources


def codex_line(ts, primary, secondary=None, kind="token_count"):
    limits = {"primary": primary}
    if secondary is not None:
        limits["secondary"] = secondary
    return json.dumps({"timestamp": ts, "type": "event_msg", "payload": {"type": kind, "rate_limits": limits}})


class ClaudeTests(unittest.TestCase):
    def test_extract_keeps_only_rate_limits(self):
        payload = {
            "cwd": "/secret/project",
            "session_id": "abc",
            "rate_limits": {
                "five_hour": {"used_percentage": 9.2, "resets_at": 1738425600},
                "seven_day": {"used_percentage": 4, "resets_at": 1738857600},
                "spend_limit": {"used_percentage": 10},
            },
        }
        out = sources.extract_claude_rate_limits(payload)
        self.assertEqual(set(out), {"five_hour", "seven_day"})
        self.assertEqual(out["five_hour"]["used_percentage"], 9.2)

    def test_extract_absent(self):
        self.assertEqual(sources.extract_claude_rate_limits({}), {})
        self.assertEqual(sources.extract_claude_rate_limits({"rate_limits": None}), {})

    def test_merge_keeps_dropped_window(self):
        prev = {"rate_limits": {"five_hour": {"used_percentage": 50, "resets_at": 1}, "seven_day": {"used_percentage": 20, "resets_at": 99}}}
        merged = sources.merge_claude_snapshot(prev, {"seven_day": {"used_percentage": 21, "resets_at": 99}}, 10)
        self.assertEqual(merged["rate_limits"]["five_hour"]["used_percentage"], 50)
        self.assertEqual(merged["rate_limits"]["seven_day"]["used_percentage"], 21)

    def test_read_and_reset(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "snap.json"
            now = time.time()
            p.write_text(json.dumps(sources.merge_claude_snapshot(None, {
                "five_hour": {"used_percentage": 80, "resets_at": now - 5},
                "seven_day": {"used_percentage": 30, "resets_at": now + 3600},
            }, now - 100)))
            r = sources.read_claude(p)
            self.assertTrue(r.ok)
            five, week = r.windows
            self.assertEqual(five.effective_percent(now), 0.0)
            self.assertEqual(week.effective_percent(now), 30)
            self.assertIn("Se reinició", sources.reset_text(five, now))
            self.assertEqual(sources.reset_text(week, now), "Se reinicia en 1h 0m")

    def test_missing_snapshot(self):
        r = sources.read_claude(Path("/nonexistent/x.json"))
        self.assertFalse(r.ok)
        self.assertEqual(r.problem, "no-claude-snapshot")


class CodexTests(unittest.TestCase):
    def test_parse_orders_by_window_length(self):
        line = codex_line("2026-12-20T10:00:00Z",
                          {"used_percent": 93.0, "window_minutes": 10080, "resets_at": 1792383934},
                          {"used_percent": 12.0, "window_minutes": 300, "resets_at": 1792000000})
        when, wins = sources.parse_codex_line(line)
        self.assertEqual([w.minutes for w in wins], [300, 10080])
        self.assertEqual(wins[1].used_percent, 93.0)

    def test_relative_reset(self):
        line = codex_line("2026-12-20T10:00:00+00:00", {"used_percent": 5, "window_minutes": 300, "resets_in_seconds": 600})
        when, wins = sources.parse_codex_line(line)
        self.assertAlmostEqual(wins[0].resets_at, when + 600)

    def test_ignores_other_lines(self):
        self.assertIsNone(sources.parse_codex_line("{not json"))
        self.assertIsNone(sources.parse_codex_line(json.dumps({"type": "response_item", "payload": {}})))
        self.assertIsNone(sources.parse_codex_line(json.dumps({"type": "event_msg", "payload": {"type": "token_count", "rate_limits": None}})))

    def test_reads_newest_reading_across_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            older = root / "sessions/2026/12/19/rollout-a.jsonl"
            newer = root / "sessions/2026/12/20/rollout-b.jsonl"
            older.parent.mkdir(parents=True)
            newer.parent.mkdir(parents=True)
            older.write_text(codex_line("2026-12-19T10:00:00Z", {"used_percent": 1, "window_minutes": 300, "resets_at": 1}) + "\n")
            newer.write_text(
                codex_line("2026-12-20T09:00:00Z", {"used_percent": 10, "window_minutes": 300, "resets_at": 2}) + "\n"
                + codex_line("2026-12-20T11:00:00Z", {"used_percent": 42, "window_minutes": 300, "resets_at": 3}) + "\n"
                + '{"type":"event_msg","payload":{"type":"token_cou'  # half-written last line
            )
            os.utime(older, (1, 1))
            r = sources.read_chatgpt(root)
            self.assertTrue(r.ok)
            self.assertEqual(r.windows[0].used_percent, 42)

    def test_no_sessions(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(sources.read_chatgpt(Path(d)).problem, "no-codex-sessions")


class FormatTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(sources.window_label(300), "Sesión (5 horas)")
        self.assertEqual(sources.window_label(10080), "Semana (7 días)")
        self.assertEqual(sources.window_label(43200), "Ventana (30 días)")
        self.assertEqual(sources.human_duration(6 * 86400 + 18 * 3600), "6d 18h")
        self.assertEqual(sources.human_duration(15 * 60), "15m")


if __name__ == "__main__":
    unittest.main()
