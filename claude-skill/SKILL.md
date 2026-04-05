---
name: hermes-chat
description: >
  Send and receive messages with a locally running Hermes Agent (Nous Research)
  via its OpenAI-compatible HTTP API at http://127.0.0.1:8642. Use this skill
  whenever the user wants to chat with Hermes, ask Hermes something, send a
  message to Hermes, or pull messages back from Hermes. Also trigger on phrases
  like "ask my local agent", "ask my local LLM", "talk to my agent", "what did
  my local agent say", "check the hermes inbox", or any reference to the
  hermes-agent running on their machine. Handles session continuity (so
  multi-turn chats chain properly), keeps a local transcript, and reads an
  async mailbox for messages Hermes pushes back unprompted.
---

# Hermes Chat

This skill talks to a **Hermes Agent** (https://github.com/NousResearch/hermes-agent)
running locally. Hermes exposes an OpenAI-compatible API on `http://127.0.0.1:8642`
when its gateway is running with the `api_server` platform enabled.

All interaction goes through a bundled helper script:
`~/.claude/skills/hermes-chat/scripts/hermes_chat.py`.

Use it directly from Bash. It handles session ids, transcripts, and the async
inbox so you don't have to hand-build curl requests or track state yourself.

## What the user probably wants

- **"ask hermes X"**, **"send X to hermes"**, **"chat with my local agent"** →
  `send` a message, print the reply.
- **"what did hermes say?"**, **"check hermes inbox"**, **"any messages?"** →
  `check` the async mailbox.
- **"show the hermes conversation"**, **"what have we been talking about"** →
  `history`.
- **"start a new chat with hermes"**, **"reset the conversation"** →
  `new-session`.

Default to stateful chat with session continuity (it's what the user wants 99% of
the time). Only use a new session when the user explicitly asks to reset or
switch topics cleanly.

## Quickstart

```bash
# Send a message (creates a session on first use, chains after that).
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py send "hey hermes, what's up?"

# Send another message — same session, Hermes remembers context.
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py send "and what did I just ask you?"

# Check for unsolicited messages Hermes pushed to the mailbox.
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py check

# Show recent turns in the current session.
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py history --last 5

# Start fresh.
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py new-session

# Sanity check: server reachable, key set, current session, etc.
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status
```

## Subcommands

| Command | What it does |
|---|---|
| `send <message>` | Send via `POST /v1/chat/completions` with `X-Hermes-Session-Id` header, append both sides to the local transcript, print Hermes's reply. |
| `check` | Print new lines from `~/.hermes-chat/inbox.jsonl` (async messages Hermes pushed). Advances a read cursor so repeated calls only show new entries. `--all` shows everything; `--peek` shows without advancing. |
| `history [--last N]` | Print local transcript for the current session. |
| `new-session [name]` | Start a fresh session (optional name; random id if omitted). |
| `session` | Print current session id. |
| `status` | Health check: is the server up? Is an API key set? Current session? |
| `models` | List models the Hermes API reports. |

Flags that work on any subcommand:
- `--base-url URL` — override server (defaults to `HERMES_BASE_URL` env var or `http://127.0.0.1:8642`).
- `--model NAME` — override model (defaults to `HERMES_MODEL` env var or `hermes`).

## How sessions and the transcript work

- The active session id lives at `~/.hermes-chat/current_session`.
- Each session gets its own transcript at `~/.hermes-chat/sessions/<id>.jsonl`,
  one line per turn with `{ts, role, content}`.
- The session id is also passed to Hermes as `X-Hermes-Session-Id` so Hermes
  keeps server-side conversation memory aligned with the local log.

If Hermes seems to have forgotten context, check `status` and verify the same
session id is being reused across calls.

## How the async inbox works (Hermes → Claude push)

Hermes writes JSONL entries to `~/.hermes-chat/inbox.jsonl`. The `check`
subcommand reads new entries since the last read (tracked via a cursor file).

Each entry looks like:
```json
{"ts": 1712300000, "from": "hermes", "platform": "telegram", "content": "..."}
```

There are **two ways** Hermes pushes to the inbox, both wired up on this
machine:

### 1. Gateway hook — captures all agent replies automatically

`~/.hermes/hooks/claude-inbox/` listens on the `agent:end` event. Every time
Hermes finishes replying to a message on any gateway platform (Telegram,
Discord, Signal, etc.), the reply gets mirrored to the inbox. The `api_server`
platform is filtered out because Claude already receives those replies
synchronously in the HTTP response — mirroring them would just duplicate.

### 2. Explicit `message-claude` skill — for deliberate pushes

Hermes has a `message-claude` skill that runs `~/.hermes-chat/bin/message-claude`.
Use this when you want Hermes to proactively send Claude something — e.g.,
"report back to me when the deploy finishes" becomes:
1. Claude sends: "run the deploy, then use message-claude to report the result"
2. Hermes runs the deploy autonomously
3. Hermes invokes message-claude with the result
4. Claude's next `check` shows the report

From Hermes's side:
```bash
~/.hermes-chat/bin/message-claude "deploy finished — 3 tests failed"
```

## Config & auth

- **Base URL**: defaults to `http://127.0.0.1:8642`. Override via
  `HERMES_BASE_URL` env var or `--base-url`.
- **API key**: if the Hermes server has `API_SERVER_KEY` set, export the
  matching key as `HERMES_API_KEY` (or `API_SERVER_KEY`) in your shell.
  Otherwise no auth header is sent (fine for localhost-only setups).
- **Model**: defaults to `hermes`. If that 404s, run the `models` subcommand
  to see what Hermes actually advertises and override with `--model` or
  `HERMES_MODEL`.
- **State dir**: defaults to `~/.hermes-chat/`. Override via
  `HERMES_CHAT_DIR` env var.

## Troubleshooting

**`status` reports server DOWN.** The gateway isn't running the API server.
Open another terminal and run:
```bash
hermes gateway
```
and confirm `api_server.enabled: true` in `~/.hermes/config.yaml`.

**`HTTP 401`**: API_SERVER_KEY is set on Hermes but `HERMES_API_KEY` isn't in
your env. Export it and retry.

**`HTTP 404` from `/v1/chat/completions`**: run `models` to see the real model
id and pass `--model <id>`.

**Hermes doesn't remember prior messages.** Sessions are per-invocation only
if you keep calling `new-session`. Check `session` — the same id should persist
across `send` calls.

**Async inbox is always empty.** The push side isn't wired up yet; see
"How the async inbox works" above. Until then, you can simulate a push by
manually appending a JSONL line to `~/.hermes-chat/inbox.jsonl`, which is
useful for testing the `check` path.
