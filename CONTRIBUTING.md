# Contributing to Hermes-Claude Bridge

Thank you for your interest in contributing.

## Ground Rules

- **Zero new dependencies.** The project ships on Python stdlib only. If you need a library, it's a sign to reconsider the approach.
- **Keep it small.** The entire bridge fits comfortably in a single PR. If your change grows the codebase significantly, open an issue first to discuss.
- **Test your change manually.** The project has a `tests/` directory — see below.
- **Do not break `install.sh`.** It must continue to work with `--dry-run` and `--link` modes on macOS and Linux.

## Development Setup

```bash
git clone https://github.com/DevvGwardo/hermes-claude-bridge.git
cd hermes-claude-bridge

# Link into your local installs (dev mode — edits reflect immediately)
./install.sh --link
```

Restart `hermes gateway` after each install to pick up hook changes.

## Running Tests

```bash
cd ~/hermes-claude-bridge
python3 -m pytest tests/ -v
```

Tests are stdlib-only (`unittest`/`pytest` discovery from `tests/`). If `pytest` is not installed:

```bash
python3 -m unittest discover tests/
```

## Project Structure

```
hermes-claude-bridge/
├── bin/
│   └── message-claude           # Bash CLI — appends to inbox.jsonl
├── claude-skill/
│   ├── SKILL.md                 # Claude-side skill metadata & docs
│   └── scripts/
│       └── hermes_chat.py      # Main Python client
├── hermes-hook/
│   ├── HOOK.yaml                # Hook registration
│   └── handler.py               # Async event handler (agent:end)
├── hermes-skill/
│   └── SKILL.md                 # Hermes-side skill docs
├── install.sh                   # Installer
├── CHANGELOG.md
└── README.md
```

## Adding a New Subcommand to hermes_chat.py

1. Add a `cmd_<name>` function (follow the existing pattern — accepts `argparse.Namespace`, returns `int` exit code).
2. Register it in `build_parser()` under the subparsers block.
3. Add a test in `tests/test_hermes_chat.py`.
4. Update `SKILL.md` (claude-skill) with the new command.

## Commit Conventions

Prefix commits with the affected component:

- `hermes_chat:` — changes to the Python client
- `hook:` — changes to the gateway hook
- `cli:` — changes to `bin/message-claude`
- `install:` — changes to `install.sh`
- `docs:` — README, SKILL.md, CHANGELOG, CONTRIBUTING
- `test:` — test files only
- `ci:` — GitHub Actions workflows

Format: `component: short description` (imperative mood, no trailing period).

## Pull Request Checklist

- [ ] `bash -n install.sh` passes (shellcheck if available)
- [ ] `python3 -m pytest tests/` passes
- [ ] `install.sh --dry-run` runs without error
- [ ] README / SKILL.md updated if behavior changed
- [ ] CHANGELOG entry added under `[Unreleased]`

## Reporting Issues

Include:
- Hermes version (`hermes --version`)
- Claude Code version (`claude --version` or `claude --info`)
- Output of `python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status`
- Steps to reproduce
