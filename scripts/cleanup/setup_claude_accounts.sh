#!/bin/bash
# Install the 30-minute Claude account usage poll (macOS only).
#
# Bash, not zsh: it sources scripts/scheduler/scheduler.sh, a bash library that
# indexes arrays from 0.
#
# Every 30 minutes `claude-accounts status --notify --quiet` reads usage for each
# org it holds a token for, on this Mac and on the hosts in CLAUDE_ACCOUNTS_HOSTS
# (default hn) over ssh, writes ~/.local/state/claude-accounts/latest.json, and
# posts a notification when the switch recommendation changes. The session-start
# nudge (claude/hooks/nudge_claude_accounts.sh) reads the same file.
#
#   setup_claude_accounts.sh               install (or reinstall) the job
#   setup_claude_accounts.sh --uninstall   remove it; quiet if it is not there
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
BIN="$DOT_DIR/custom_bins/claude-accounts"
JOB_ID="claude-accounts"

[[ "$(uname -s)" == "Darwin" ]] || exit 0

# shellcheck disable=SC1091  # sourced library, checked on its own
source "$DOT_DIR/scripts/scheduler/scheduler.sh"

unschedule "$JOB_ID" >/dev/null 2>&1 || true

if [[ "${1:-}" == "--uninstall" ]]; then
    _sched_log_info "claude-accounts poll uninstalled."
    exit 0
fi

if [[ ! -x "$BIN" ]]; then
    _sched_log_warn "Binary not found at $BIN. Skipping."
    exit 1
fi

schedule_interval "$JOB_ID" "$BIN status --notify --quiet" 1800
