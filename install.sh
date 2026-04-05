#!/usr/bin/env bash
# install.sh — wire the bridge into your Claude Code + Hermes install.
#
# Usage:
#   ./install.sh            # copy files into place
#   ./install.sh --link     # symlink instead of copying (dev mode)
#   ./install.sh --dry-run  # show what would happen, do nothing
#
# Targets:
#   claude-skill/  -> ~/.claude/skills/hermes-chat/
#   hermes-hook/   -> ~/.hermes/hooks/claude-inbox/
#   hermes-skill/  -> ~/.hermes/skills/message-claude/
#   bin/*          -> ~/.hermes-chat/bin/
#
# After install, restart `hermes gateway` so the new hook loads.
set -euo pipefail

MODE="copy"
for arg in "$@"; do
    case "$arg" in
        --link) MODE="link" ;;
        --dry-run) MODE="dry" ;;
        -h|--help)
            grep -E '^# ' "$0" | sed 's/^# //'
            exit 0
            ;;
        *) echo "unknown arg: $arg" >&2; exit 2 ;;
    esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

CLAUDE_SKILLS_DIR="${HOME}/.claude/skills/hermes-chat"
HERMES_HOOK_DIR="${HOME}/.hermes/hooks/claude-inbox"
HERMES_SKILL_DIR="${HOME}/.hermes/skills/message-claude"
BIN_DIR="${HOME}/.hermes-chat/bin"

install_dir() {
    local src="$1" dst="$2"
    if [ "$MODE" = "dry" ]; then
        echo "[dry-run] $src -> $dst"
        return
    fi
    mkdir -p "$(dirname "$dst")"
    if [ -e "$dst" ] || [ -L "$dst" ]; then
        echo "[warn]  $dst already exists — backing up to $dst.bak"
        rm -rf "$dst.bak"
        mv "$dst" "$dst.bak"
    fi
    if [ "$MODE" = "link" ]; then
        ln -s "$src" "$dst"
        echo "[link]  $src -> $dst"
    else
        cp -R "$src" "$dst"
        echo "[copy]  $src -> $dst"
    fi
}

install_file() {
    local src="$1" dst="$2"
    if [ "$MODE" = "dry" ]; then
        echo "[dry-run] $src -> $dst"
        return
    fi
    mkdir -p "$(dirname "$dst")"
    if [ -e "$dst" ] || [ -L "$dst" ]; then
        echo "[warn]  $dst already exists — backing up to $dst.bak"
        rm -f "$dst.bak"
        mv "$dst" "$dst.bak"
    fi
    if [ "$MODE" = "link" ]; then
        ln -s "$src" "$dst"
        echo "[link]  $src -> $dst"
    else
        cp "$src" "$dst"
        echo "[copy]  $src -> $dst"
    fi
    chmod +x "$dst" 2>/dev/null || true
}

echo "mode: $MODE"
echo ""

install_dir  "$REPO_ROOT/claude-skill"  "$CLAUDE_SKILLS_DIR"
install_dir  "$REPO_ROOT/hermes-hook"   "$HERMES_HOOK_DIR"
install_dir  "$REPO_ROOT/hermes-skill"  "$HERMES_SKILL_DIR"
install_file "$REPO_ROOT/bin/message-claude" "$BIN_DIR/message-claude"

if [ "$MODE" != "dry" ]; then
    echo ""
    echo "✓ installed"
    echo ""
    echo "next steps:"
    echo "  1. make sure ~/.hermes/config.yaml has:"
    echo "       platforms:"
    echo "         api_server:"
    echo "           enabled: true"
    echo "  2. restart hermes gateway — you should see:"
    echo "       [hooks] Loaded hook 'claude-inbox' for events: ['agent:end']"
    echo "  3. verify from claude code:"
    echo "       python3 ~/.claude/skills/hermes-chat/scripts/hermes_chat.py status"
    echo "  4. try: 'ask hermes hello' in a new claude code session"
fi
