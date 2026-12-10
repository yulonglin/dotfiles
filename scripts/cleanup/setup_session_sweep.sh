#!/bin/bash
# Install the daily session sweep (macOS only; servers have no agent view to sweep).
#
# Bash, not zsh: it sources scripts/scheduler/scheduler.sh, a bash library.
#
# Every day at 09:30 local time, custom_bins/session-sweep-daily starts a
# background Claude Code job that runs the `session-sweep` skill: it finishes,
# lands and closes the sessions that are done, and asks one bundle of questions
# about the rest. 09:30 so the questions wait at the start of the working day.
# clear-claude-code (17:00) only kills orphaned processes; this closes sessions.
#
#   setup_session_sweep.sh               install (or reinstall) the job
#   setup_session_sweep.sh --uninstall   remove it; quiet if it is not there
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
BIN="$DOT_DIR/custom_bins/session-sweep-daily"
JOB_ID="session-sweep"

[[ "$(uname -s)" == "Darwin" ]] || exit 0

# shellcheck disable=SC1091  # sourced library, checked on its own
source "$DOT_DIR/scripts/scheduler/scheduler.sh"

unschedule "$JOB_ID" >/dev/null 2>&1 || true

if [[ "${1:-}" == "--uninstall" ]]; then
    _sched_log_info "session-sweep uninstalled."
    exit 0
fi

if [[ ! -x "$BIN" ]]; then
    _sched_log_warn "Binary not found at $BIN. Skipping."
    exit 1
fi

schedule_daily "$JOB_ID" "$BIN" 9 30
