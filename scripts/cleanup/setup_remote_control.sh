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
#   setup_remote_control.sh               install, or reinstall and restart
#   setup_remote_control.sh --uninstall   stop it and remove the plist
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

uninstall() {
    "$LAUNCHCTL" bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    [[ -f $PLIST ]] && rm -f "$PLIST"
    return 0
}

case ${1:-} in
    --uninstall) uninstall; print "Remote Control agent removed."; exit 0 ;;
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

uninstall
mkdir -p "${PLIST:h}" "${LOG:h}"
cat > "$PLIST" <<EOF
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
/usr/bin/plutil -lint -s "$PLIST"
"$LAUNCHCTL" bootstrap "$DOMAIN" "$PLIST"
print "Remote Control agent installed ($LABEL): serves ~/code/dotfiles while this Mac is awake. Log: $LOG"
