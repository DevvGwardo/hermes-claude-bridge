# hermes-claude-bridge

Bidirectional chat between **[Claude Code](https://claude.com/claude-code)** and a
local **[Hermes Agent](https://github.com/NousResearch/hermes-agent)** (Nous Research).

- **Claude → Hermes**: synchronous HTTP via Hermes's OpenAI-compatible API, with
  session continuity so multi-turn conversations chain cleanly.
- **Hermes → Claude**: async JSONL mailbox that Hermes writes to either
  automatically (for replies it makes on other platforms like Telegram/Discord)
  or deliberately (via a `message-claude` skill it gets taught).

Claude Code gets a `hermes-chat` skill; Hermes gets a `message-claude` skill
plus a gateway hook. Both ends are small, the state lives in `~/.hermes-chat/`.

## How it works

```
             ┌─────────────────────────────────────────┐
             │              ~/.hermes-chat/            │
             │   sessions/  current_session            │
             │   inbox.jsonl  inbox.cursor             │
             └────────────────┬────────────────────────┘
                              │
   ┌──────────────┐           │          ┌────────────────────┐
   │  Claude Code │           │          │   Hermes Gateway   │
   │              │           │          │                    │
   │ hermes-chat  │           │          │  api_server :8642  │
   │    skill     ├──HTTP POST┼─────────▶│  /v1/chat/...      │
   │              │◀──HTTP────┼──────────┤                    │
   │              │           │          │                    │
   │              │◀──reads───┤          │  claude-inbox hook │
   │              │  inbox    │◀─writes──┤  (agent:end event) │
   │              │           │          │                    │
   │              │◀──reads───┤          │  message-claude    │
   │              │  inbox    │◀─writes──┤  skill + bash      │
   └──────────────┘           │          └────────────────────┘
                              │
                              ▼
                         shared state
```

**Sync path** (Claude→Hermes): Claude's skill POSTs to Hermes's OpenAI-compatible
endpoint with an `X-Hermes-Session-Id` header. Hermes replies in the HTTP
response. Claude appends both turns to a local transcript.

**Async path 1** (Hermes→Claude, automatic): A gateway hook (`claude-inbox`)
fires on every `agent:end` event. It mirrors replies from non-`api_server`
platforms into `~/.hermes-chat/inbox.jsonl`. So if someone pings Hermes on
Telegram and Hermes responds, Claude can see the exchange.

**Async path 2** (Hermes→Claude, explicit): Hermes has a `message-claude`
skill that runs a bash script to append to the inbox. When a user asks Hermes
to "tell Claude" or "report back to Claude when done", Hermes invokes this
skill.

## Install

### Prerequisites

- **Claude Code** installed (`claude` CLI)
- **Hermes Agent** installed (`hermes` CLI), with `api_server` platform enabled
  in `~/.hermes/config.yaml`
- Python 3.10+ (stdlib only — no pip install required)

### One-liner

```bash
git clone https://github.com/DevvGwardo/hermes-claude-bridge.git
cd hermes-claude-bridge
./install.sh
```

Then **restart `hermes gateway`** so the new hook loads. You should see:
```
[hooks] Loaded hook 'claude-inbox' for events: ['agent:end']
```

### What install.sh does

Copies (or symlinks with `--link`) four things:

| Source | Destination |
|---|---|
| `claude-skill/` | `~/.claude/skills/hermes-chat/` |
| `hermes-hook/` | `~/.hermes/hooks/claude-inbox/` |
| `hermes-skill/` | `~/.hermes/skills/message-claude/` |
| `bin/message-claude` | `~/.hermes-chat/bin/message-claude` |

It does not touch your `~/.hermes/config.yaml` — you need `api_server` enabled
there yourself.

## Usage

### Verify setup

```bash
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status
```

You should see `server: ok ({'status': 'ok', 'platform': 'hermes-agent'})`.

### From Claude Code

The `hermes-chat` skill triggers automatically on phrases like:
- "ask hermes X"
- "chat with hermes"
- "send to hermes"
- "ask my local agent / my local LLM"
- "check hermes inbox"
- "what did hermes say"
- "start a new chat with hermes"

Or directly:
```bash
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py send "hello hermes"
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py check
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py history --last 5
```

### From Hermes

Say to Hermes (via CLI, Telegram, Discord, etc.):
- "tell Claude the deploy finished"
- "message Claude with the summary"
- "let Claude know when you're done"

Or from any shell:
```bash
~/.hermes-chat/bin/message-claude "heads up: disk at 90%"
tail -n 20 ~/deploy.log | ~/.hermes-chat/bin/message-claude
```

## Configuration

All settings are env vars; defaults work for a standard localhost setup.

| Env var | Default | Purpose |
|---|---|---|
| `HERMES_BASE_URL` | `http://127.0.0.1:8642` | Hermes API server URL |
| `HERMES_MODEL` | `hermes-agent` | Model name Hermes advertises |
| `HERMES_API_KEY` (or `API_SERVER_KEY`) | _(unset)_ | Bearer token if Hermes has `API_SERVER_KEY` set |
| `HERMES_CHAT_DIR` | `~/.hermes-chat` | Where state lives |

## State files

```
~/.hermes-chat/
├── current_session          # one line: active session id
├── sessions/
│   └── <session-id>.jsonl   # per-session transcript, one turn per line
├── inbox.jsonl              # async messages from Hermes
├── inbox.cursor             # byte offset of last-read position
└── bin/
    └── message-claude       # script Hermes uses to push messages
```

## Design notes

- **Why not have Hermes poll an endpoint Claude hosts?** Claude Code doesn't
  host a persistent server. A JSONL file is simpler, inspectable, diffable,
  and survives Claude session restarts.
- **Why filter `api_server` in the hook?** When Claude POSTs to Hermes, the
  reply comes back in the HTTP response — mirroring it to the inbox would
  duplicate. The hook captures non-Claude traffic so Claude can observe
  Hermes's other conversations without noise.
- **Why both a hook and a skill?** The hook gives passive visibility into
  Hermes's activity. The skill gives Hermes a deliberate, semantic push
  mechanism ("tell Claude this matters"). Different use cases.
- **Why store a local transcript when Hermes keeps session state?** Claude
  can read its transcript without a round trip. Hermes session memory is also
  useful but complementary — if the gateway restarts, your local history is
  still there.

## Troubleshooting

**`status` reports server DOWN**: run `hermes gateway` in another terminal.
Confirm `platforms.api_server.enabled: true` in `~/.hermes/config.yaml`.

**Hook didn't load after restart**: check gateway output for a `[hooks]
Loaded hook 'claude-inbox'` line. If missing, verify
`~/.hermes/hooks/claude-inbox/HOOK.yaml` and `handler.py` exist.

**`HTTP 404` on `/v1/chat/completions`**: run the `models` subcommand to see
what model name Hermes actually advertises and pass `--model <id>` or set
`HERMES_MODEL`.

**Hermes doesn't remember prior turns**: check `session` subcommand. The id
should persist across `send` calls unless you ran `new-session`.

**Inbox always empty**: no non-`api_server` platform is actively producing
messages, and no one has asked Hermes to use the `message-claude` skill. Try:
```bash
~/.hermes-chat/bin/message-claude "manual test"
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py check
```

## License

MIT — see [LICENSE](LICENSE).
