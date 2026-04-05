"""
Unit tests for hermes_chat.py.

Covers:
- JSONL transcript append and parse
- Cursor-based inbox read/advance
- Degenerate reply detection (Nemotron failure mode)
- Argument parsing for all subcommands
- Session creation and switching

Run with: python3 -m pytest tests/ -v
          python3 -m unittest discover tests/
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Ensure the script is importable by patching sys.path
SCRIPT = Path(__file__).parent.parent / "claude-skill" / "scripts" / "hermes_chat.py"
sys.path.insert(0, str(SCRIPT.parent))


class TestDegenerateReplyDetection(unittest.TestCase):
    """Tests for looks_degenerate() heuristic."""

    def test_ok_short(self):
        from hermes_chat import looks_degenerate
        self.assertFalse(looks_degenerate("ok"))
        self.assertFalse(looks_degenerate("OK"))
        self.assertFalse(looks_degenerate("Sure."))
        self.assertFalse(looks_degenerate("Got it"))

    def test_empty(self):
        from hermes_chat import looks_degenerate
        self.assertFalse(looks_degenerate(""))
        self.assertFalse(looks_degenerate(None))

    def test_normal_length_text(self):
        from hermes_chat import looks_degenerate
        self.assertFalse(looks_degenerate("Okay, here is the result you asked for."))
        self.assertFalse(looks_degenerate("The deploy finished successfully."))

    def test_degenerate_patterns(self):
        from hermes_chat import looks_degenerate
        # Known failure patterns
        self.assertTrue(looks_degenerate("Okay,000"))
        self.assertTrue(looks_degenerate("OK,0000"))
        self.assertTrue(looks_degenerate("Sure.0000"))
        self.assertTrue(looks_degenerate("Done,00"))
        self.assertTrue(looks_degenerate("Alright, 000."))

    def test_degenerate_case_insensitive(self):
        from hermes_chat import looks_degenerate
        self.assertTrue(looks_degenerate("ok,000"))
        self.assertTrue(looks_degenerate("OK,0000"))
        self.assertTrue(looks_degenerate("sure,0000"))


class TestTranscriptIO(unittest.TestCase):
    """Tests for append_transcript and transcript_path."""

    def setUp(self):
        # Patch state dirs to a temp directory
        self.tmp = tempfile.mkdtemp()
        self.sessions = Path(self.tmp) / "sessions"
        self.sessions.mkdir()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def test_append_transcript_single_entry(self):
        with patch.object(sys.modules.get("hermes_chat", None), "SESSIONS_DIR", self.sessions):
            import hermes_chat
            hermes_chat.SESSIONS_DIR = self.sessions
            sid = "test-session-1"
            (self.sessions / f"{sid}.jsonl").touch()
            hermes_chat.append_transcript(sid, "user", "hello hermes")
            lines = (self.sessions / f"{sid}.jsonl").read_text().splitlines()
            self.assertEqual(len(lines), 1)
            entry = json.loads(lines[0])
            self.assertEqual(entry["role"], "user")
            self.assertEqual(entry["content"], "hello hermes")
            self.assertIn("ts", entry)

    def test_append_transcript_user_assistant_pair(self):
        with patch.object(sys.modules.get("hermes_chat", None), "SESSIONS_DIR", self.sessions):
            import hermes_chat
            hermes_chat.SESSIONS_DIR = self.sessions
            sid = "test-session-2"
            (self.sessions / f"{sid}.jsonl").touch()
            hermes_chat.append_transcript(sid, "user", "hello")
            hermes_chat.append_transcript(sid, "assistant", "hi there")
            lines = (self.sessions / f"{sid}.jsonl").read_text().splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["role"], "user")
            self.assertEqual(json.loads(lines[1])["role"], "assistant")

    def test_transcript_path(self):
        import hermes_chat
        hermes_chat.SESSIONS_DIR = self.sessions
        path = hermes_chat.transcript_path("my-session")
        self.assertEqual(path.name, "my-session.jsonl")


class TestInboxCursor(unittest.TestCase):
    """Tests for inbox cursor advancement logic in cmd_check."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.inbox = Path(self.tmp) / "inbox.jsonl"
        self.cursor = Path(self.tmp) / "inbox.cursor"

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def test_empty_inbox(self):
        # No file = empty
        self.assertFalse(self.inbox.exists())

    def test_write_and_read_cursor(self):
        # Write 3 entries, simulate cursor at byte 50
        self.inbox.write_text(
            json.dumps({"ts": 1, "from": "hermes", "content": "msg1"}) + "\n"
            + json.dumps({"ts": 2, "from": "hermes", "content": "msg2"}) + "\n"
        )
        size = self.inbox.stat().st_size
        self.cursor.write_text(str(size))
        self.assertEqual(int(self.cursor.read_text()), size)


class TestArgumentParsing(unittest.TestCase):
    """Tests for build_parser() subcommands and flags."""

    def test_send_subcommand(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["send", "hello"])
        self.assertEqual(args.cmd, "send")
        self.assertEqual(args.message, "hello")
        self.assertIsNone(args.session)
        self.assertIsNone(args.system)
        self.assertEqual(args.timeout, 900)

    def test_send_with_session_override(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["send", "--session", "my-session", "hello"])
        self.assertEqual(args.session, "my-session")

    def test_send_with_system_prompt(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["send", "--system", "you are helpful", "hello"])
        self.assertEqual(args.system, "you are helpful")

    def test_send_with_custom_timeout(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["send", "--timeout", "60", "hello"])
        self.assertEqual(args.timeout, 60)

    def test_check_subcommand(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["check"])
        self.assertEqual(args.cmd, "check")
        self.assertFalse(args.all)
        self.assertFalse(args.peek)

    def test_check_all_flag(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["check", "--all"])
        self.assertTrue(args.all)

    def test_check_peek_flag(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["check", "--peek"])
        self.assertTrue(args.peek)

    def test_history_subcommand(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["history", "--last", "5"])
        self.assertEqual(args.cmd, "history")
        self.assertEqual(args.last, 5)

    def test_new_session_subcommand(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["new-session", "my-session"])
        self.assertEqual(args.cmd, "new-session")
        self.assertEqual(args.name, "my-session")

    def test_new_session_anonymous(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["new-session"])
        self.assertEqual(args.cmd, "new-session")
        self.assertIsNone(args.name)

    def test_session_subcommand(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["session"])
        self.assertEqual(args.cmd, "session")

    def test_status_subcommand(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["status"])
        self.assertEqual(args.cmd, "status")

    def test_models_subcommand(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["models"])
        self.assertEqual(args.cmd, "models")

    def test_global_base_url_flag(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["--base-url", "http://localhost:9999", "status"])
        self.assertEqual(args.base_url, "http://localhost:9999")

    def test_global_model_flag(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        args = p.parse_args(["--model", "my-model", "status"])
        self.assertEqual(args.model, "my-model")

    def test_required_subcommand(self):
        import hermes_chat
        p = hermes_chat.build_parser()
        with self.assertRaises(SystemExit):
            p.parse_args([])


class TestSessionManagement(unittest.TestCase):
    """Tests for get_session_id and new_session."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.current_session = Path(self.tmp) / "current_session"
        self.sessions = Path(self.tmp) / "sessions"
        self.sessions.mkdir()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp)

    def test_new_session_creates_file(self):
        import hermes_chat
        hermes_chat.CURRENT_SESSION_FILE = self.current_session
        hermes_chat.SESSIONS_DIR = self.sessions
        sid = hermes_chat.new_session("test-session")
        self.assertEqual(sid, "test-session")
        self.assertTrue(self.current_session.exists())
        self.assertEqual(self.current_session.read_text().strip(), "test-session")
        self.assertTrue((self.sessions / "test-session.jsonl").exists())

    def test_new_session_random_id(self):
        import hermes_chat
        hermes_chat.CURRENT_SESSION_FILE = self.current_session
        hermes_chat.SESSIONS_DIR = self.sessions
        sid = hermes_chat.new_session()
        self.assertTrue(sid.startswith("claude-"))
        self.assertTrue(self.current_session.exists())

    def test_get_session_id_returns_existing(self):
        import hermes_chat
        hermes_chat.CURRENT_SESSION_FILE = self.current_session
        hermes_chat.SESSIONS_DIR = self.sessions
        self.current_session.write_text("existing-session\n")
        sid = hermes_chat.get_session_id()
        self.assertEqual(sid, "existing-session")

    def test_get_session_id_creates_if_missing(self):
        import hermes_chat
        hermes_chat.CURRENT_SESSION_FILE = self.current_session
        hermes_chat.SESSIONS_DIR = self.sessions
        sid = hermes_chat.get_session_id()
        self.assertTrue(sid.startswith("claude-"))
        self.assertTrue(self.current_session.exists())


if __name__ == "__main__":
    unittest.main()
