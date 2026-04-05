<p align="center">
  <img src="https://img.shields.io/badge/Status-Active-brightgreen.svg" alt="Status">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/Claude%20Code-Integrated-purple.svg" alt="Claude Code">
  <img src="https://img.shields.io/badge/Hermes%20Agent-v0.6.0%2B-orange.svg" alt="Hermes Agent">
</p>

<h1 align="center">🌉 Hermes-Claude Bridge</h1>
<p align="center">Bidirectional chat bridge between Claude Code and Hermes Agent (Nous Research)</p>

---

## 🔗 Overview

The Hermes-Claude Bridge creates a seamless communication channel between **[Claude Code](https://claude.com/claude-code)** and a local **[Hermes Agent](https://github.com/NousResearch/hermes-agent)** (Nous Research). This enables:

- **Claude → Hermes**: Synchronous HTTP via Hermes's OpenAI-compatible API with session continuity
- **Hermes → Claude**: Asynchronous JSONL mailbox for automatic and explicit message passing

---

## 🏗️ Architecture

```mermaid
flowchart TD
    subgraph Claude_Code[Claude Code Environment]
        direction TB
        HermesChat[hermes-chat Skill] -->|HTTP POST| HermesAPI[Hermes API Server]
        HermesChat <-- HTTP Response --> HermesAPI
        HermesChat -->|Reads/Writes| LocalState[~/.hermes-chat/]
    end
    
    subgraph Hermes_Agent[Hermes Agent Environment]
        direction TB
        Gateway[Hermes Gateway] -->|agent:end event| ClaudeInboxHook[claude-inbox Hook]
        Gateway -->|Explicit trigger| MessageClaudeSkill[message-claude Skill]
        ClaudeInboxHook -->|Writes| LocalState
        MessageClaudeSkill -->|Writes| LocalState
    end
    
    subgraph Shared_State[Shared State (~/.hermes-chat/)]
        direction TB
        CurrentSession[current_session] -->|Active Session ID| SessionsDir[sessions/]
        SessionsDir -->|Transcripts| SessionFiles[<session-id>.jsonl]
        Inbox[inbox.jsonl] -->|Async Messages| Cursor[inbox.cursor]
        Bin[bin/message-claude] -->|Execution| MessageClaudeSkill
    end
    
    ClaudeChat[Claude Code Session] -->|Triggers| HermesChat
    HermesExternal[External Platforms<br>(Telegram/Discord/etc.)] -->|Messages| Gateway
    Gateway -->|Responses| HermesExternal
```

---

## ⚙️ How It Works

### Sync Path (Claude → Hermes)
1. Claude's `hermes-chat` skill POSTs to Hermes's OpenAI-compatible endpoint
2. Includes `X-Hermes-Session-Id` header for session continuity
3. Hermes replies in the HTTP response
4. Claude appends both turns to local transcript

### Async Path 1 (Hermes → Claude, Automatic)
- Gateway hook (`claude-inbox`) fires on every `agent:end` event
- Mirrors replies from non-`api_server` platforms into `~/.hermes-chat/inbox.jsonl`
- Filters out `api_server` platform to avoid duplication with sync responses

### Async Path 2 (Hermes → Claude, Explicit)
- Hermes has a `message-claude` skill that runs `~/.hermes-chat/bin/message-claude`
- Used when user asks Hermes to "tell Claude" or "report back when done"
- Appends JSONL entries to inbox for Claude to consume

---

## 📦 Installation

### Prerequisites
- **Claude Code** installed (`claude` CLI)
- **Hermes Agent** installed (`hermes` CLI) with `api_server` platform enabled
- Python 3.10+ (stdlib only — no pip install required)

### One-liner Setup
```bash
git clone https://github.com/DevvGwardo/hermes-claude-bridge.git
cd hermes-claude-bridge
./install.sh
```

### Post-Installation Steps
1. Ensure `~/.hermes/config.yaml` has:
   ```yaml
   platforms:
     api_server:
       enabled: true
   ```
2. Restart `hermes gateway` - you should see:
   ```
   [hooks] Loaded hook 'claude-inbox' for events: ['agent:end']
   ```
3. Verify from Claude Code:
   ```bash
   python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status
   ```
4. Try: `ask hermes hello` in a new Claude Code session

---

## 🚀 Usage

### Verify Setup
```bash
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status
```
Expected output: `server: ok ({'status': 'ok', 'platform': 'hermes-agent'})`

### From Claude Code
The `hermes-chat` skill triggers automatically on phrases like:
- `ask hermes X`
- `chat with hermes`
- `send to hermes`
- `ask my local agent / my local LLM`
- `check hermes inbox`
- `what did hermes say`
- `start a new chat with hermes`

Or use directly:
```bash
# Send a message
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py send "hello hermes"

# Check for async messages
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py check

# View conversation history
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py history --last 5

# Start fresh session
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py new-session

# Health check
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status
```

### From Hermes
Say to Hermes (via CLI, Telegram, Discord, etc.):
- `tell Claude the deploy finished`
- `message Claude with the summary`
- `let Claude know when you're done`

Or from any shell:
```bash
~/.hermes-chat/bin/message-claude "heads up: disk at 90%"
tail -n 20 ~/deploy.log | ~/.hermes-chat/bin/message-claude
```

---

## ⚙️ Configuration

All settings via environment variables with sensible defaults:

| Environment Variable | Default | Purpose |
|----------------------|---------|---------|
| `HERMES_BASE_URL` | `http://127.0.0.1:8642` | Hermes API server URL |
| `HERMES_MODEL` | `hermes-agent` | Model name Hermes advertises |
| `HERMES_API_KEY` or `API_SERVER_KEY` | _(unset)_ | Bearer token if Hermes has API_SERVER_KEY set |
| `HERMES_CHAT_DIR` | `~/.hermes-chat` | Where state lives |

---

## 📁 State Files Structure

```
~/.hermes-chat/
├── current_session          # Active session ID (one line)
├── sessions/
│   └── <session-id>.jsonl   # Per-session transcript (one turn per line)
├── inbox.jsonl              # Async messages from Hermes
├── inbox.cursor             # Byte offset of last-read position
└── bin/
    └── message-claude       # Script Hermes uses to push messages
```

---

## 📝 Design Notes

- **Why JSONL mailbox instead of polling?** Claude Code doesn't host a persistent server. JSONL is simpler, inspectable, diffable, and survives Claude session restarts.
- **Why filter `api_server` in the hook?** When Claude POSTs to Hermes, the reply comes back in the HTTP response — mirroring it would duplicate. The hook captures non-Claude traffic so Claude can observe Hermes's other conversations without noise.
- **Why both hook and skill?** The hook gives passive visibility into Hermes's activity. The skill gives Hermes a deliberate, semantic push mechanism ("tell Claude this matters"). Different use cases.
- **Why local transcript when Hermes has session state?** Claude can read its transcript without a round trip. Hermes session memory is useful but complementary — if the gateway restarts, local history remains.

---

## 🔧 Troubleshooting

| Issue | Solution |
|-------|----------|
| `status` reports server DOWN | Run `hermes gateway` in another terminal. Confirm `platforms.api_server.enabled: true` in `~/.hermes/config.yaml` |
| Hook didn't load after restart | Check gateway output for `[hooks] Loaded hook 'claude-inbox'`. Verify `~/.hermes/hooks/claude-inbox/HOOK.yaml` and `handler.py` exist |
| `HTTP 404` on `/v1/chat/completions` | Run `models` subcommand to see what model name Hermes actually advertises and pass `--model <id>` or set `HERMES_MODEL` |
| Hermes doesn't remember prior turns | Check `session` subcommand. The ID should persist across `send` calls unless you ran `new-session` |
| Inbox always empty | No non-`api_server` platform is actively producing messages, and no one has asked Hermes to use the `message-claude` skill. Try: `~/.hermes-chat/bin/message-claude "manual test"` then `python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py check` |

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

---

<p align="center">
  Made with ❤️ by <a href="https://github.com/DevvGwardo">DevvGwardo</a>
</p>