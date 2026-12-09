#!/usr/bin/env bash
# SessionStart hook: say when the active Claude org should be switched.
#
# Reads ~/.local/state/claude-accounts/latest.json, written every 30 minutes by
# the launchd poll (scripts/cleanup/setup_claude_accounts.sh). Fires only when a
# machine's live org will run out before its window resets and another org has
# room; silent otherwise, and when the report is missing, unreadable or older
# than two hours (a stale "switch" would point the wrong way).
#
# NUDGE only -- never blocks, never exits non-zero.
#
# Feature flag: nudges.claude-accounts (features.conf). features.conf sets
# `nudges = off` wholesale, so this flag must be listed explicitly to run.

set -uo pipefail

cat >/dev/null 2>&1 || true

HOOK_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd) || exit 0
if [ -r "$HOOK_DIR/hook_feature.py" ] && \
   ! python3 "$HOOK_DIR/hook_feature.py" enabled nudges.claude-accounts 2>/dev/null; then
    exit 0
fi

# Overridable so the firing branch is testable without a real report.
REPORT="${CLAUDE_ACCOUNTS_REPORT:-$HOME/.local/state/claude-accounts/latest.json}"
[ -r "$REPORT" ] || exit 0
command -v python3 >/dev/null 2>&1 || exit 0

python3 - "$REPORT" <<'PY' 2>/dev/null
import json, sys
from datetime import datetime, timedelta, timezone

try:
    with open(sys.argv[1]) as fh:
        report = json.load(fh)
    checked = datetime.fromisoformat(report["checked_at"])
except (OSError, ValueError, KeyError):
    raise SystemExit(0)
if datetime.now(timezone.utc) - checked > timedelta(hours=2):
    raise SystemExit(0)
lines = report.get("recommendation_lines") or []
if not lines:
    raise SystemExit(0)
# systemMessage only: shown to Yulong, never added to model context, because
# the lines carry org names that come from outside this repo.
print(json.dumps({"systemMessage": "Claude usage: " + " | ".join(lines)}))
PY
exit 0
