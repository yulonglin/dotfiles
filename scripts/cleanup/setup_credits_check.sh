#!/bin/bash
# Install the weekly compute-credit check (macOS only).
#
# Bash, not zsh: it sources scripts/scheduler/scheduler.sh, a bash library that
# indexes arrays from 0 (zsh with `set -u` fails on `day_names[0]`).
#
# Every Thursday at 09:00, `credits-check --notify` snapshots the credit left on
# each billing account and posts a notification naming the accounts that need a
# top-up, so MATS compute requests go in before the weekend.
#
#   setup_credits_check.sh               install (or reinstall) the job
#   setup_credits_check.sh --uninstall   remove it; quiet if it is not there
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DOT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
BIN="$DOT_DIR/custom_bins/credits-check"
JOB_ID="credits-check"

[[ "$(uname -s)" == "Darwin" ]] || exit 0

# shellcheck disable=SC1091  # sourced library, checked on its own
source "$DOT_DIR/scripts/scheduler/scheduler.sh"

unschedule "$JOB_ID" >/dev/null 2>&1 || true

if [[ "${1:-}" == "--uninstall" ]]; then
    _sched_log_info "credits-check uninstalled."
    exit 0
fi

if [[ ! -x "$BIN" ]]; then
    _sched_log_warn "Binary not found at $BIN. Skipping."
    exit 1
fi

# Thursday (4) at 09:00, so top-up requests land before the weekend.
schedule_weekly "$JOB_ID" "$DOT_DIR/scripts/cleanup/credits_check_notify.sh" 4 9 0
