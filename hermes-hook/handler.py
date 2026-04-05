"""claude-inbox hook — mirror Hermes agent replies to a local inbox file.

Fires on `agent:end`. Writes one JSONL entry per reply into
~/.hermes-chat/inbox.jsonl. Claude Code's hermes-chat skill reads this file
with `hermes_chat.py check`.

We skip replies that came in over the `api_server` platform, because those
are responses to Claude's own outbound HTTP calls — the reply is already
returned to Claude in the HTTP response body, so echoing it into the inbox
would just produce duplicates.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

logger = logging.getLogger("hooks.claude-inbox")

INBOX = Path.home() / ".hermes-chat" / "inbox.jsonl"

# Platforms whose replies should NOT be mirrored. `api_server` is Claude's
# outbound channel (would cause an echo). Add others here if they're noisy.
SKIP_PLATFORMS = {"api_server"}


async def handle(event_type: str, context: dict) -> None:
    platform = (context.get("platform") or "").strip()
    if platform in SKIP_PLATFORMS:
        return

    response = context.get("response") or ""
    if not response.strip():
        return

    entry = {
        "ts": int(time.time()),
        "from": "hermes",
        "platform": platform or "unknown",
        "session_id": context.get("session_id"),
        "user_id": context.get("user_id"),
        "user_message": context.get("message", ""),
        "content": response,
    }

    try:
        INBOX.parent.mkdir(parents=True, exist_ok=True)
        with INBOX.open("a") as f:
            f.write(json.dumps(entry) + "\n")
        logger.debug("mirrored Hermes reply to %s", INBOX)
    except Exception as e:
        logger.error("failed to write to %s: %s", INBOX, e)
