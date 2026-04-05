#!/usr/bin/env bash
# Basic smoke tests for bin/message-claude
set -euo pipefail

SCRIPT=~/hermes-claude-bridge/bin/message-claude
TMPDIR=$(mktemp -d)
trap 'rm -rf "$TMPDIR"' EXIT

export HERMES_CHAT_DIR="$TMPDIR/.hermes-chat"
export MESSAGE_CLAUDE_FROM="test-sender"

echo "=== test: empty message is rejected ==="
if "$SCRIPT" "" 2>/dev/null; then
    echo "FAIL: should have rejected empty message"
    exit 1
fi
echo "PASS"

echo "=== test: single-line message ==="
"$SCRIPT" "hello from test"
LINES=$(wc -l < "$HERMES_CHAT_DIR/inbox.jsonl")
if [ "$LINES" -ne 1 ]; then
    echo "FAIL: expected 1 line, got $LINES"
    exit 1
fi
echo "PASS"

echo "=== test: multi-line via stdin ==="
printf "line1\nline2\n" | "$SCRIPT"
LINES=$(wc -l < "$HERMES_CHAT_DIR/inbox.jsonl")
if [ "$LINES" -ne 2 ]; then
    echo "FAIL: expected 2 lines, got $LINES"
    exit 1
fi
echo "PASS"

echo "=== test: JSON is valid ==="
python3 -c "import json; [json.loads(l) for l in open('$HERMES_CHAT_DIR/inbox.jsonl')]"
echo "PASS"

echo ""
echo "All bin/message-claude tests passed."
