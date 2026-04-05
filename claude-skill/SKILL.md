---
name: hermes-chat
description: >
  Send messages to and receive replies from a locally running Hermes Agent
  (Nous Research). Supports synchronous chat via Hermes's OpenAI-compatible API,
  asynchronous inbox for background notifications pushed from Hermes, per-session
  transcript history, and multi-session management.
category: integration
triggers:
  - "ask hermes"
  - "ask my local agent"
  - "ask my local LLM"
  - "chat with hermes"
  - "chat to hermes"
  - "send to hermes"
  - "talk to hermes"
  - "check hermes inbox"
  - "what did hermes say"
  - "hermes inbox"
  - "new chat with hermes"
  - "start a new chat with hermes"
  - "hermes status"
  - "hermes models"
---

# hermes-chat

## What this skill does

Bridges Claude Code to a local Hermes Agent instance over HTTP. Provides:

- **Synchronous chat** — POST to Hermes's OpenAI-compatible API, get a reply in real time
- **Async inbox** — read messages Hermes pushed via the `claude-inbox` hook
- **Session continuity** — consecutive calls share the same session ID so Hermes retains context
- **Local transcript** — JSONL history file Claude can read without a round trip

## Prerequisites

- `hermes gateway` must be running with `api_server` platform enabled
- `hermes_chat.py status` must return `server: ok`

## Subcommands

| Command | Description |
|---------|-------------|
| `send <msg>` | Send message, print Hermes reply, append both turns to transcript |
| `check` | Print new inbox entries since last read (`--all` for everything, `--peek` to read without advancing cursor) |
| `history --last N` | Print last N turns from local transcript |
| `new-session [name]` | Start a fresh session (random ID if no name given) |
| `session` | Print current session ID |
| `status` | Health check: server reachable, API key status, current session |
| `models` | List models Hermes API reports as available |

## Environment variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `HERMES_BASE_URL` | `http://127.0.0.1:8642` | Hermes API address |
| `HERMES_MODEL` | `hermes-agent` | Model name Hermes advertises |
| `HERMES_API_KEY` / `API_SERVER_KEY` | _(unset)_ | Bearer token if Hermes requires auth |
| `HERMES_TIMEOUT` | `900` | HTTP timeout in seconds (15 min default for long tool chains) |
| `HERMES_CHAT_DIR` | `~/.hermes-chat` | State directory |

## Examples

```
ask hermes what's on my calendar today
chat with hermes about the new feature
check hermes inbox
what did hermes say
start a new chat with hermes called "debug-session"
```

## Health check

```bash
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status
```

Expected: `server: ok ({'status': 'ok', 'platform': 'hermes-agent'})`

If `server: DOWN` — confirm `hermes gateway` is running and `platforms.api_server.enabled: true` in `~/.hermes/config.yaml`.

## Troubleshooting

- **HTTP 401**: `API_SERVER_KEY` is set on Hermes. Export `HERMES_API_KEY` in your environment.
- **HTTP 404 on /v1/chat/completions**: Run `models` subcommand to find the correct model name, then `export HERMES_MODEL=<id>`.
- **Hermes doesn't remember prior turns**: Check `session` subcommand. Same ID must persist across calls unless you ran `new-session`.
- **Inbox always empty**: No non-`api_server` platform has produced messages. Test manually: `~/.hermes-chat/bin/message-claude "ping"` then `python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py check`.
