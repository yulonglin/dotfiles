#!/usr/bin/env zsh
# Install the always-on Claude Remote Control server as a launchd agent (macOS).
#
# The agent runs custom_bins/claude-rc-serve, which serves ~/code/dotfiles with
# `claude remote-control --spawn same-dir`. RunAtLoad starts it at login;
# KeepAlive restarts it whenever it exits, at most once a minute
# (ThrottleInterval). It works only while the Mac is awake and online: nothing
# here keeps the Mac awake (an always-on caffeinate was tried and removed, see
# docs/mosh-from-phone.md).
#
#   setup_remote_control.sh               install; a no-op when the running agent
#                                         already matches, so a redeploy does not
#                                         cut off a live session
#   setup_remote_control.sh --uninstall   stop it and remove the plist; fails, and
#                                         keeps the plist, if launchd still has it
#   setup_remote_control.sh --status      print launchd's view of the job
#
# Environment for tests: RC_LABEL (default com.user.remote-control),
# RC_LAUNCHCTL (default /bin/launchctl), RC_ALLOW_WORKTREE=1 to install from a
# worktree copy (the plist would point into the worktree, so never for real).
emulate -L zsh
setopt err_exit no_unset pipe_fail

DOT_DIR=${0:A:h:h:h}
LABEL=${RC_LABEL:-com.user.remote-control}
LAUNCHCTL=${RC_LAUNCHCTL:-/bin/launchctl}
PLIST=$HOME/Library/LaunchAgents/$LABEL.plist
LOG=$HOME/Library/Logs/$LABEL.log
BIN=$DOT_DIR/custom_bins/claude-rc-serve
DOMAIN=gui/$(id -u)

[[ $OSTYPE == darwin* ]] || { print "Remote Control agent is macOS-only. Skipping."; exit 0 }

loaded() { "$LAUNCHCTL" print "$DOMAIN/$LABEL" >/dev/null 2>&1 }

# bootout returns before the job is gone, so wait (bounded) until launchd no
# longer lists it. Fails, leaving the plist in place, if it is still loaded.
stop_job() {
    loaded || return 0
    "$LAUNCHCTL" bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    local i
    for i in {1..20}; do loaded || return 0; sleep 0.25; done
    print -u2 "$LABEL is still loaded after bootout; leaving $PLIST in place"
    return 1
}

uninstall() {
    stop_job || return 1
    rm -f "$PLIST"
}

render_plist() {
    cat <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$BIN</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>ThrottleInterval</key>
    <integer>60</integer>
    <key>ProcessType</key>
    <string>Standard</string>
    <key>StandardOutPath</key>
    <string>$LOG</string>
    <key>StandardErrorPath</key>
    <string>$LOG</string>
</dict>
</plist>
EOF
}

case ${1:-} in
    --uninstall) uninstall || exit 1; print "Remote Control agent removed."; exit 0 ;;
    --status) "$LAUNCHCTL" print "$DOMAIN/$LABEL" 2>/dev/null | grep -E '^\s*(state|pid|runs|last exit code) =' || print "$LABEL is not loaded"; exit 0 ;;
    -h|--help) sed -n '2,/^emulate/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; exit 0 ;;
    "") ;;
    *) print -u2 "unknown option: $1"; exit 2 ;;
esac

if [[ $DOT_DIR == */worktrees/* && ${RC_ALLOW_WORKTREE:-0} != 1 ]]; then
    print -u2 "refusing to install from a worktree copy ($DOT_DIR); run the main checkout's script"
    exit 1
fi
[[ -x $BIN ]] || { print -u2 "missing $BIN"; exit 1 }

mkdir -p "${PLIST:h}" "${LOG:h}"
candidate=$(mktemp "${TMPDIR:-/tmp}/$LABEL.XXXXXX")
trap 'rm -f "$candidate" "$candidate.prev"' EXIT
render_plist > "$candidate"
/usr/bin/plutil -lint -s "$candidate"

# A redeploy with nothing changed must not cut off a live phone session.
if loaded && [[ -f $PLIST ]] && cmp -s "$candidate" "$PLIST"; then
    print "Remote Control agent unchanged and running ($LABEL)."
    exit 0
fi

was_loaded=0
loaded && was_loaded=1
stop_job
[[ -f $PLIST ]] && /bin/cp -p "$PLIST" "$candidate.prev"
/bin/cp "$candidate" "$PLIST"
if ! "$LAUNCHCTL" bootstrap "$DOMAIN" "$PLIST"; then
    if [[ -f $candidate.prev ]]; then
        # Put the old plist back, and start it again only if it was running.
        /bin/cp "$candidate.prev" "$PLIST"
        if (( was_loaded )) && "$LAUNCHCTL" bootstrap "$DOMAIN" "$PLIST" 2>/dev/null; then
            print -u2 "bootstrap failed; restored the previous agent"
        fi
    else
        # First install: leave nothing that RunAtLoad would start at next login.
        rm -f "$PLIST"
    fi
    print -u2 "launchctl bootstrap failed for $LABEL"
    exit 1
fi
print "Remote Control agent installed ($LABEL): serves ~/code/dotfiles while this Mac is awake. Log: $LOG"
