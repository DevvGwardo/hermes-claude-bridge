<p align="center">
  <img src="https://img.shields.io/badge/Status-Active-brightgreen.svg" alt="Status">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License">
  <img src="https://img.shields.io/badge/Python-3.10%2B-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/Claude%20Code-Integrated-purple.svg" alt="Claude Code">
  <img src="https://img.shields.io/badge/Hermes%20Agent-v0.6.0%2B-orange.svg" alt="Hermes Agent">
  <img src="https://img.shields.io/github/stars/DevvGwardo/hermes-claude-bridge?style=social" alt="Stars">
  <img src="https://img.shields.io/github/last-commit/DevvGwardo/hermes-claude-bridge" alt="Last Updated">
</p>

<h1 align="center">Hermes-Claude Bridge</h1>

<p align="center">
  <strong>Let your AI agents talk to each other.</strong>
</p>

<p align="center">
  A bidirectional communication bridge between <a href="https://claude.com/claude-code">Claude Code</a> and <a href="https://github.com/NousResearch/hermes-agent">Hermes Agent</a> (Nous Research) &mdash;<br>
  synchronous HTTP for real-time chat, asynchronous JSONL mailbox for background notifications.
</p>

---

<h2 align="center">&#9670; Why This Exists</h2>

<p align="center">
  Claude Code is an extraordinary coding assistant. Hermes Agent is a powerful autonomous agent<br>
  with gateway integrations across Telegram, Discord, Signal, and more. Alone, they cannot speak to<br>
  each other. This bridge changes that &mdash; giving you a unified workflow where Claude can delegate<br>
  tasks to Hermes, and Hermes can report results back without human intervention.
</p>

<br>

<table align="center">
  <tr>
    <td align="center"><strong>Claude &rarr; Hermes</strong></td>
    <td>Synchronous HTTP via Hermes's OpenAI-compatible API with session continuity</td>
  </tr>
  <tr>
    <td align="center"><strong>Hermes &rarr; Claude</strong></td>
    <td>Asynchronous JSONL mailbox &mdash; automatic hook mirroring + explicit push skill</td>
  </tr>
</table>

---

<h2 align="center">&#9881; Architecture</h2>

```mermaid
flowchart LR
    subgraph Claude["Claude Code"]
        Skill["hermes-chat\nSkill"]
        Inbox["inbox.jsonl\nMailbox Reader"]
    end

    subgraph State["~/.hermes-chat/"]
        Sessions["sessions/*.jsonl"]
        InboxFile["inbox.jsonl"]
        Cursor["inbox.cursor"]
    end

    subgraph Hermes["Hermes Agent"]
        API["API Server\n:8642"]
        Hook["claude-inbox\nHook"]
        MsgSkill["message-claude\nSkill"]
        GW["Gateway\nTelegram / Discord / Signal / ..."]
    end

    Skill -- "POST /v1/chat/completions\n+ X-Hermes-Session-Id" --> API
    API -- "HTTP response" --> Skill
    Skill -- "append transcript" --> Sessions

    GW -- "agent:end event" --> Hook
    Hook -- "mirror reply" --> InboxFile
    MsgSkill -- "explicit push" --> InboxFile

    Inbox -- "read new entries" --> InboxFile
    Inbox -- "advance" --> Cursor
```

<br>

<table align="center">
  <tr>
    <th>Path</th>
    <th>Direction</th>
    <th>Mechanism</th>
    <th>Use Case</th>
  </tr>
  <tr>
    <td><strong>Sync</strong></td>
    <td>Claude &rarr; Hermes</td>
    <td>HTTP POST to <code>/v1/chat/completions</code></td>
    <td>Real-time conversation with session memory</td>
  </tr>
  <tr>
    <td><strong>Async (auto)</strong></td>
    <td>Hermes &rarr; Claude</td>
    <td>Gateway hook mirrors <code>agent:end</code> events</td>
    <td>Passive visibility into Hermes's other chats</td>
  </tr>
  <tr>
    <td><strong>Async (explicit)</strong></td>
    <td>Hermes &rarr; Claude</td>
    <td><code>message-claude</code> skill / CLI script</td>
    <td>Deliberate reports: "tell Claude the deploy finished"</td>
  </tr>
</table>

---

<h2 align="center">&#10022; Quick Start</h2>

<h3 align="center">Prerequisites</h3>

<p align="center">
  <strong>Claude Code</strong> installed (<code>claude</code> CLI)<br>
  <strong>Hermes Agent</strong> installed (<code>hermes</code> CLI) with <code>api_server</code> platform enabled<br>
  <strong>Python 3.10+</strong> &mdash; stdlib only, no pip install required
</p>

<h3 align="center">Installation</h3>

```bash
git clone https://github.com/DevvGwardo/hermes-claude-bridge.git
cd hermes-claude-bridge
./install.sh
```

<p align="center">The installer copies four components into place:</p>

<table align="center">
  <tr>
    <th>Source</th>
    <th>Destination</th>
    <th>Purpose</th>
  </tr>
  <tr>
    <td><code>claude-skill/</code></td>
    <td><code>~/.claude/skills/hermes-chat/</code></td>
    <td>Claude Code skill for talking to Hermes</td>
  </tr>
  <tr>
    <td><code>hermes-hook/</code></td>
    <td><code>~/.hermes/hooks/claude-inbox/</code></td>
    <td>Gateway hook that mirrors replies to the mailbox</td>
  </tr>
  <tr>
    <td><code>hermes-skill/</code></td>
    <td><code>~/.hermes/skills/message-claude/</code></td>
    <td>Hermes skill for explicit pushes to Claude</td>
  </tr>
  <tr>
    <td><code>bin/message-claude</code></td>
    <td><code>~/.hermes-chat/bin/message-claude</code></td>
    <td>Standalone CLI script for pushing messages</td>
  </tr>
</table>

<br>

<p align="center">
  Use <code>./install.sh --link</code> for symlinks (dev mode) or <code>./install.sh --dry-run</code> to preview.
</p>

<h3 align="center">Post-Installation</h3>

1. **Confirm** your Hermes config at `~/.hermes/config.yaml` includes:
   ```yaml
   platforms:
     api_server:
       enabled: true
   ```

2. **Restart** the Hermes gateway &mdash; you should see:
   ```
   [hooks] Loaded hook 'claude-inbox' for events: ['agent:end']
   ```

3. **Verify** the connection from Claude Code:
   ```bash
   python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status
   ```
   Expected: `server: ok ({'status': 'ok', 'platform': 'hermes-agent'})`

4. **Try it** &mdash; open a Claude Code session and type: `ask hermes hello`

---

<h2 align="center">&#9674; Usage</h2>

<h3 align="center">From Claude Code</h3>

<p align="center">
  The <code>hermes-chat</code> skill triggers automatically on natural language:
</p>

<table align="center">
  <tr>
    <th>Say this to Claude</th>
    <th>What happens</th>
  </tr>
  <tr>
    <td><code>ask hermes ...</code></td>
    <td>Sends a message, prints the reply</td>
  </tr>
  <tr>
    <td><code>chat with hermes</code></td>
    <td>Opens a conversational session</td>
  </tr>
  <tr>
    <td><code>check hermes inbox</code></td>
    <td>Shows new async messages from Hermes</td>
  </tr>
  <tr>
    <td><code>what did hermes say?</code></td>
    <td>Reads inbox entries</td>
  </tr>
  <tr>
    <td><code>start a new chat with hermes</code></td>
    <td>Resets the session for a fresh conversation</td>
  </tr>
</table>

<br>

<p align="center">Or use the CLI directly:</p>

```bash
# Send a message (session persists across calls)
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py send "hello hermes"

# Check for async messages Hermes pushed to the mailbox
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py check

# View recent conversation history
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py history --last 5

# Start a fresh session
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py new-session

# Health check
python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status
```

<h3 align="center">From Hermes</h3>

<p align="center">
  Say to Hermes on any platform (CLI, Telegram, Discord, etc.):
</p>

<table align="center">
  <tr>
    <th>Say this to Hermes</th>
    <th>What happens</th>
  </tr>
  <tr>
    <td><code>tell Claude the deploy finished</code></td>
    <td>Hermes invokes <code>message-claude</code>, entry lands in inbox</td>
  </tr>
  <tr>
    <td><code>message Claude with the summary</code></td>
    <td>Same &mdash; explicit push to Claude's mailbox</td>
  </tr>
  <tr>
    <td><code>let Claude know when you're done</code></td>
    <td>Hermes completes the task, then pushes the result</td>
  </tr>
</table>

<br>

<p align="center">Or push directly from any shell:</p>

```bash
# Simple message
~/.hermes-chat/bin/message-claude "heads up: disk at 90%"

# Pipe output
tail -n 20 ~/deploy.log | ~/.hermes-chat/bin/message-claude

# Multi-line
~/.hermes-chat/bin/message-claude <<'EOF'
Morning report:
- Overnight cron passed
- Issue #482 needs triage
- /var at 87% capacity
EOF
```

---

<h2 align="center">&#9678; Subcommands</h2>

<p align="center">
  All commands run through <code>hermes_chat.py</code>. Global flags: <code>--base-url URL</code>, <code>--model NAME</code>.
</p>

<table align="center">
  <tr>
    <th>Command</th>
    <th>Description</th>
  </tr>
  <tr>
    <td><code>send &lt;message&gt;</code></td>
    <td>POST to Hermes with session header, append both turns to transcript, print reply</td>
  </tr>
  <tr>
    <td><code>check</code></td>
    <td>Print new inbox entries since last read. <code>--all</code> shows everything; <code>--peek</code> reads without advancing</td>
  </tr>
  <tr>
    <td><code>history [--last N]</code></td>
    <td>Print local transcript for the current session</td>
  </tr>
  <tr>
    <td><code>new-session [name]</code></td>
    <td>Start a fresh session (optional name, random ID if omitted)</td>
  </tr>
  <tr>
    <td><code>session</code></td>
    <td>Print the current session ID</td>
  </tr>
  <tr>
    <td><code>status</code></td>
    <td>Health check: server reachable, API key set, current session</td>
  </tr>
  <tr>
    <td><code>models</code></td>
    <td>List models the Hermes API reports</td>
  </tr>
</table>

---

<h2 align="center">&#9881; Configuration</h2>

<p align="center">
  All settings via environment variables with sensible defaults:
</p>

<table align="center">
  <tr>
    <th>Variable</th>
    <th>Default</th>
    <th>Purpose</th>
  </tr>
  <tr>
    <td><code>HERMES_BASE_URL</code></td>
    <td><code>http://127.0.0.1:8642</code></td>
    <td>Hermes API server address</td>
  </tr>
  <tr>
    <td><code>HERMES_MODEL</code></td>
    <td><code>hermes-agent</code></td>
    <td>Model name Hermes advertises</td>
  </tr>
  <tr>
    <td><code>HERMES_API_KEY</code> / <code>API_SERVER_KEY</code></td>
    <td><em>unset</em></td>
    <td>Bearer token if Hermes has <code>API_SERVER_KEY</code> configured</td>
  </tr>
  <tr>
    <td><code>HERMES_CHAT_DIR</code></td>
    <td><code>~/.hermes-chat</code></td>
    <td>State directory for sessions, inbox, and transcripts</td>
  </tr>
  <tr>
    <td><code>MESSAGE_CLAUDE_FROM</code></td>
    <td><code>hermes</code></td>
    <td>Sender label shown in Claude's inbox entries</td>
  </tr>
</table>

---

<h2 align="center">&#9662; State Files</h2>

```
~/.hermes-chat/
  current_session            Active session ID (single line)
  sessions/
    <session-id>.jsonl       Per-session transcript (one JSON line per turn)
  inbox.jsonl                Async messages from Hermes
  inbox.cursor               Byte offset of last-read position
  bin/
    message-claude           Script Hermes uses to push messages
```

---

<h2 align="center">&#9672; Design Rationale</h2>

<table align="center">
  <tr>
    <th>Decision</th>
    <th>Rationale</th>
  </tr>
  <tr>
    <td><strong>JSONL mailbox over polling</strong></td>
    <td>Claude Code doesn't host a persistent server. JSONL is simpler, inspectable, diffable, and survives session restarts.</td>
  </tr>
  <tr>
    <td><strong>Filter <code>api_server</code> in hook</strong></td>
    <td>Claude's own outbound calls return replies in the HTTP response. Mirroring them would produce duplicates.</td>
  </tr>
  <tr>
    <td><strong>Both hook and skill</strong></td>
    <td>The hook gives passive visibility. The skill gives Hermes a deliberate push mechanism. Different use cases.</td>
  </tr>
  <tr>
    <td><strong>Local transcript alongside Hermes state</strong></td>
    <td>Claude can read history without a round trip. If the gateway restarts, local history remains intact.</td>
  </tr>
  <tr>
    <td><strong>Stdlib only (no pip)</strong></td>
    <td>Zero-dependency install. Python 3.10+ ships with everything needed &mdash; no virtualenv, no conflicts.</td>
  </tr>
</table>

---

<h2 align="center">&#9888; Troubleshooting</h2>

<table align="center">
  <tr>
    <th>Issue</th>
    <th>Solution</th>
  </tr>
  <tr>
    <td><code>status</code> reports server DOWN</td>
    <td>Run <code>hermes gateway</code> in another terminal. Confirm <code>platforms.api_server.enabled: true</code> in <code>~/.hermes/config.yaml</code>.</td>
  </tr>
  <tr>
    <td>Hook didn't load after restart</td>
    <td>Check gateway output for <code>[hooks] Loaded hook 'claude-inbox'</code>. Verify <code>~/.hermes/hooks/claude-inbox/HOOK.yaml</code> and <code>handler.py</code> exist.</td>
  </tr>
  <tr>
    <td><code>HTTP 401</code> on API calls</td>
    <td><code>API_SERVER_KEY</code> is set on Hermes but <code>HERMES_API_KEY</code> isn't in your env. Export it and retry.</td>
  </tr>
  <tr>
    <td><code>HTTP 404</code> on <code>/v1/chat/completions</code></td>
    <td>Run <code>models</code> subcommand to see the actual model name. Override with <code>--model &lt;id&gt;</code> or set <code>HERMES_MODEL</code>.</td>
  </tr>
  <tr>
    <td>Hermes doesn't remember prior turns</td>
    <td>Check <code>session</code> subcommand. The same ID should persist across <code>send</code> calls unless you ran <code>new-session</code>.</td>
  </tr>
  <tr>
    <td>Inbox always empty</td>
    <td>No non-<code>api_server</code> platform is producing messages. Test manually: <code>~/.hermes-chat/bin/message-claude "test"</code> then <code>check</code>.</td>
  </tr>
</table>

---

<h2 align="center">&#9826; Contributing</h2>

<p align="center">
  Contributions are welcome. Open an issue to discuss large changes before submitting a PR.<br>
  The codebase is intentionally small &mdash; the entire bridge is under 500 lines of Python and Bash.
</p>

---

<h2 align="center">&#9671; License</h2>

<p align="center">
  MIT License &mdash; see <a href="LICENSE">LICENSE</a> for details.
</p>

---

<p align="center">
  Built by <a href="https://github.com/DevvGwardo">DevvGwardo</a>
</p>
