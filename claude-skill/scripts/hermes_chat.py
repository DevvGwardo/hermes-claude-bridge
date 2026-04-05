#!/usr/bin/env python3
"""
hermes_chat.py — thin client for a locally running Hermes Agent API server.

Exposes a few subcommands:
  send <message>        Send a message, print Hermes's reply. Appends both sides to
                        the local transcript and reuses the current session id.
  check                 Print any unread messages sitting in the inbox mailbox
                        (messages Hermes pushed asynchronously via a hook).
  history [--last N]    Print the current session's local transcript.
  new-session [name]    Start a fresh session. Prints the new id.
  session               Print the current session id.
  status                Health check: server up? api key set? current session?
  models                List models the Hermes API reports as available.

Why these three stores:
  - sessions/<id>.jsonl   Per-session transcript Claude can read without a round
                          trip. Hermes also holds server-side state via the
                          X-Hermes-Session-Id header, but a local copy is cheap
                          and makes "history" work even if the server restarts.
  - current_session       One-line file pointing at the active session id, so
                          consecutive `send` calls chain into the same thread.
  - inbox.jsonl           Mailbox Hermes writes to when it wants to push a
                          message at Claude unprompted (see hermes_hook_example.py).
                          Claude reads this with `check`; `inbox.cursor` tracks
                          what's been seen so we only surface new entries.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

DEFAULT_BASE_URL = os.environ.get("HERMES_BASE_URL", "http://127.0.0.1:8642")
DEFAULT_MODEL = os.environ.get("HERMES_MODEL", "hermes-agent")
API_KEY = os.environ.get("HERMES_API_KEY") or os.environ.get("API_SERVER_KEY")
# Hermes agent loops can run tool chains for many minutes. The HTTP request
# stays open until the agent loop finishes. 900s (15 min) gives room for
# multi-step tool work without false-failing on slow tasks. Override with
# HERMES_TIMEOUT.
DEFAULT_TIMEOUT = int(os.environ.get("HERMES_TIMEOUT", "900"))

STATE_DIR = Path(os.environ.get("HERMES_CHAT_DIR", str(Path.home() / ".hermes-chat")))
SESSIONS_DIR = STATE_DIR / "sessions"
CURRENT_SESSION_FILE = STATE_DIR / "current_session"
INBOX_FILE = STATE_DIR / "inbox.jsonl"
INBOX_CURSOR = STATE_DIR / "inbox.cursor"


def ensure_dirs() -> None:
    SESSIONS_DIR.mkdir(parents=True, exist_ok=True)


def get_session_id() -> str:
    """Return the active session id, creating one on first use."""
    ensure_dirs()
    if CURRENT_SESSION_FILE.exists():
        sid = CURRENT_SESSION_FILE.read_text().strip()
        if sid:
            return sid
    return new_session()


def new_session(name: str | None = None) -> str:
    ensure_dirs()
    sid = name.strip() if name else f"claude-{uuid.uuid4().hex[:8]}"
    CURRENT_SESSION_FILE.write_text(sid)
    # Touch the transcript file so `history` works immediately.
    (SESSIONS_DIR / f"{sid}.jsonl").touch()
    return sid


def transcript_path(session_id: str) -> Path:
    return SESSIONS_DIR / f"{session_id}.jsonl"


def append_transcript(session_id: str, role: str, content: str) -> None:
    entry = {"ts": time.time(), "role": role, "content": content}
    with transcript_path(session_id).open("a") as f:
        f.write(json.dumps(entry) + "\n")


def http_post_json(
    url: str, body: dict, extra_headers: dict | None = None,
    timeout: int = DEFAULT_TIMEOUT,
) -> dict:
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def http_get_json(url: str, timeout: int = 30) -> dict:
    headers = {}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def looks_degenerate(text: str) -> bool:
    """Cheap heuristic for a known Nemotron failure pattern: very short output
    consisting of a single-word acknowledgment with repeated digits / garbage.
    We keep this conservative so we never flag a legitimate short answer."""
    if not text:
        return False
    stripped = text.strip()
    if len(stripped) > 24:
        return False
    # patterns like "Okay,000", "OK,0000", "Sure.0000", "Done,00"
    import re
    return bool(re.fullmatch(
        r"(okay|ok|sure|done|yes|alright|got it)[.,]?\s*0{2,}\.?",
        stripped,
        re.IGNORECASE,
    ))


def cmd_send(args: argparse.Namespace) -> int:
    session_id = args.session or get_session_id()
    message = args.message
    if not message:
        print("error: message is empty", file=sys.stderr)
        return 2

    body = {
        "model": args.model,
        "messages": [{"role": "user", "content": message}],
    }
    if args.system:
        body["system"] = args.system

    url = f"{args.base_url}/v1/chat/completions"
    try:
        result = http_post_json(
            url, body,
            extra_headers={"X-Hermes-Session-Id": session_id},
            timeout=args.timeout,
        )
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        print(f"HTTP {e.code} from Hermes: {detail}", file=sys.stderr)
        return 1
    except urllib.error.URLError as e:
        # Timeout comes through here as a socket.timeout. Hermes's agent loop
        # may have kept running server-side even though our connection died —
        # telling the user so they can check the session instead of retrying.
        print(
            f"Could not reach Hermes at {args.base_url}: {e.reason}",
            file=sys.stderr,
        )
        if "timed out" in str(e.reason).lower():
            print(
                f"Hermes may still be working on this turn (timeout={args.timeout}s).\n"
                f"Check the session file at ~/.hermes/sessions/session_{session_id}.json\n"
                f"or raise --timeout / HERMES_TIMEOUT for next time.",
                file=sys.stderr,
            )
        else:
            print(
                "Is `hermes gateway` running with api_server enabled?",
                file=sys.stderr,
            )
        return 1

    try:
        reply = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        print(f"Unexpected response shape: {json.dumps(result)[:500]}", file=sys.stderr)
        return 1

    if looks_degenerate(reply):
        # Nemotron-class models sometimes collapse to "Okay,000"-style junk
        # under long/messy context. Surface this instead of returning silent
        # garbage so the caller knows to reset or switch models.
        print(
            f"warning: Hermes returned a degenerate-looking reply: {reply!r}\n"
            f"This is a known Nemotron failure mode under large tool-chain contexts.\n"
            f"Try `new-session` to clear context, or switch the model in ~/.hermes/config.yaml.",
            file=sys.stderr,
        )

    # Only record the turn after we know the reply came back — keeps the
    # transcript aligned with what Hermes actually saw/answered.
    append_transcript(session_id, "user", message)
    append_transcript(session_id, "assistant", reply)
    print(reply)
    if args.verbose:
        print(f"\n[session: {session_id}]", file=sys.stderr)
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    """Surface new entries from the async inbox mailbox."""
    ensure_dirs()
    if not INBOX_FILE.exists() or INBOX_FILE.stat().st_size == 0:
        print("(inbox empty)")
        return 0

    cursor = 0
    if INBOX_CURSOR.exists() and not args.all:
        try:
            cursor = int(INBOX_CURSOR.read_text().strip() or "0")
        except ValueError:
            cursor = 0

    with INBOX_FILE.open("rb") as f:
        f.seek(0, 2)
        end = f.tell()
        if cursor > end:  # file was rotated/truncated
            cursor = 0
        f.seek(cursor)
        chunk = f.read().decode(errors="replace")
        new_end = f.tell()

    lines = [ln for ln in chunk.splitlines() if ln.strip()]
    if not lines:
        print("(no new messages)")
    else:
        for line in lines:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                print(line)
                continue
            who = entry.get("from") or entry.get("role") or "hermes"
            text = entry.get("content") or entry.get("message") or json.dumps(entry)
            ts = entry.get("ts")
            prefix = f"[{who}]"
            if ts:
                prefix = f"[{who} @ {ts}]"
            print(f"{prefix} {text}")

    if not args.peek:
        INBOX_CURSOR.write_text(str(new_end))
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    session_id = args.session or get_session_id()
    path = transcript_path(session_id)
    if not path.exists():
        print(f"(no transcript for session {session_id})")
        return 0
    lines = path.read_text().splitlines()
    if args.last:
        lines = lines[-args.last * 2:]  # user+assistant pair per turn
    for line in lines:
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        role = entry.get("role", "?")
        content = entry.get("content", "")
        print(f"[{role}] {content}")
    return 0


def cmd_new_session(args: argparse.Namespace) -> int:
    sid = new_session(args.name)
    print(sid)
    return 0


def cmd_session(args: argparse.Namespace) -> int:
    print(get_session_id())
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    ensure_dirs()
    print(f"base_url:        {args.base_url}")
    print(f"model:           {args.model}")
    print(f"api_key:         {'set' if API_KEY else 'not set (localhost, no auth)'}")
    print(f"session:         {get_session_id()}")
    print(f"state_dir:       {STATE_DIR}")
    try:
        result = http_get_json(f"{args.base_url}/health")
        print(f"server:          ok ({result})")
    except Exception as e:
        print(f"server:          DOWN ({e})")
        print("Hint: run `hermes gateway` in another terminal.")
        return 1
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    try:
        result = http_get_json(f"{args.base_url}/v1/models")
    except Exception as e:
        print(f"Could not list models: {e}", file=sys.stderr)
        return 1
    data = result.get("data", result)
    for m in data:
        mid = m.get("id") if isinstance(m, dict) else m
        print(mid)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="hermes_chat", description=__doc__)
    p.add_argument("--base-url", default=DEFAULT_BASE_URL)
    p.add_argument("--model", default=DEFAULT_MODEL)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("send", help="Send a message, print the reply")
    s.add_argument("message")
    s.add_argument("--session", help="Override session id for this call")
    s.add_argument("--system", help="System prompt for this call")
    s.add_argument(
        "--timeout", type=int, default=DEFAULT_TIMEOUT,
        help=f"HTTP timeout in seconds (default {DEFAULT_TIMEOUT}, or $HERMES_TIMEOUT)",
    )
    s.add_argument("--verbose", "-v", action="store_true")
    s.set_defaults(func=cmd_send)

    c = sub.add_parser("check", help="Print new async messages in the inbox")
    c.add_argument("--all", action="store_true", help="Show entire inbox, not just new")
    c.add_argument("--peek", action="store_true", help="Do not advance the read cursor")
    c.set_defaults(func=cmd_check)

    h = sub.add_parser("history", help="Show local transcript for the session")
    h.add_argument("--session", help="Session id (defaults to current)")
    h.add_argument("--last", type=int, help="Only show last N turns")
    h.set_defaults(func=cmd_history)

    n = sub.add_parser("new-session", help="Start a fresh session")
    n.add_argument("name", nargs="?", help="Optional name; random if omitted")
    n.set_defaults(func=cmd_new_session)

    sess = sub.add_parser("session", help="Print current session id")
    sess.set_defaults(func=cmd_session)

    st = sub.add_parser("status", help="Server + config health check")
    st.set_defaults(func=cmd_status)

    m = sub.add_parser("models", help="List models from the Hermes API")
    m.set_defaults(func=cmd_models)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
