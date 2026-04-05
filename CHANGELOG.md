# Changelog

All notable changes to Hermes-Claude Bridge are documented here.

## [1.0.0] — 2026-04-05

### Added

- **Bidirectional bridge** — Claude Code and Hermes Agent can now exchange messages in both directions
- **Sync path (Claude → Hermes)** — HTTP POST to Hermes's OpenAI-compatible `/v1/chat/completions` endpoint with `X-Hermes-Session-Id` for session continuity
- **Async path — hook (Hermes → Claude, automatic)** — `claude-inbox` gateway hook mirrors `agent:end` events to `~/.hermes-chat/inbox.jsonl`, filtered to exclude `api_server` platform to prevent duplicates
- **Async path — skill (Hermes → Claude, explicit)** — `message-claude` skill and CLI script for deliberate push notifications ("tell Claude the deploy finished")
- **Local transcript** — JSONL per-session transcript at `~/.hermes-chat/sessions/<id>.jsonl` so Claude can read history without a round trip
- **Cursor-based inbox** — `inbox.cursor` tracks read position so Claude only sees new messages on each `check` call
- **Degenerate reply detection** — `hermes_chat.py` detects and surfaces known Nemotron failure patterns ("Okay,000") so users can `new-session` or switch models
- **Configurable timeout** — 900s default (`HERMES_TIMEOUT`) accommodates long-running Hermes tool chains; override per-call with `--timeout`
- **CLI subcommands** — `send`, `check`, `history`, `new-session`, `session`, `status`, `models`; global `--base-url` and `--model` flags
- **Install script** — `install.sh` with `copy`, `--link` (dev mode), and `--dry-run` modes; backs up existing installs automatically
- **SKILL.md for both sides** — proper trigger metadata for Claude Code's skill loader and explicit usage docs for Hermes

### Components

| Component | Location | Lines | Purpose |
|-----------|----------|-------|---------|
| `hermes_chat.py` | `claude-skill/scripts/` | 365 | Main Python client, stdlib only |
| `handler.py` | `hermes-hook/` | 52 | Async gateway hook |
| `message-claude` | `bin/` | 47 | Bash CLI for pushing messages |
| `install.sh` | repo root | 103 | Installer |
| `SKILL.md` (Hermes) | `hermes-skill/` | 96 | Hermes-side skill docs |
| `SKILL.md` (Claude) | `claude-skill/` | ~180 | Claude-side skill docs (this release) |
