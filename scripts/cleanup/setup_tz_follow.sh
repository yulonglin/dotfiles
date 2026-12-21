#!/usr/bin/env zsh
# Install the watcher that makes time-of-day jobs follow travel (`dotjobs follow`).
#
# macOS: launchd agent com.user.tz-follow runs `dotjobs follow` whenever
#   /etc/localtime changes and every 15 minutes. Once a new zone has held for 10
#   minutes it re-arms the loaded time-of-day jobs and records the zone with
#   claude-tz, which pushes it to dotfiles-personal for other machines.
# Linux: systemd user units dotjob-tz-follow.{path,service} run `dotjobs follow`
#   whenever the zone file changes (dotfiles-personal/config/local-tz, pulled by
#   the daily dotfiles-sync, or ~/.config/claude/local-tz), rewriting the zone
#   on every dotjob-*.timer, with an hourly backstop timer. Without a systemd user manager it does nothing:
#   cron cannot run jobs in another zone.
#
#   setup_tz_follow.sh               install (or reinstall) and run once
#   setup_tz_follow.sh --uninstall   remove it
#
# Environment for tests: TZF_LABEL, TZF_LAUNCHCTL, TZF_ALLOW_WORKTREE=1,
# SCHED_SYSTEMD_USER_DIR.
emulate -L zsh
setopt err_exit no_unset pipe_fail

DOT_DIR=${0:A:h:h:h}
DOTJOBS=$DOT_DIR/custom_bins/dotjobs
PERSONAL=${DOTFILES_PERSONAL_DIR:-$HOME/code/dotfiles-personal}

uninstall_only=0
case ${1:-} in
    --uninstall) uninstall_only=1 ;;
    -h|--help) sed -n '2,/^emulate/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; exit 0 ;;
    "") ;;
    *) print -u2 "unknown option: $1"; exit 2 ;;
esac

if (( ! uninstall_only )) && [[ $DOT_DIR == */worktrees/* && ${TZF_ALLOW_WORKTREE:-0} != 1 ]]; then
    print -u2 "refusing to install from a worktree copy ($DOT_DIR); run the main checkout's script"
    exit 1
fi

if [[ $OSTYPE == darwin* ]]; then
    LABEL=${TZF_LABEL:-com.user.tz-follow}
    LAUNCHCTL=${TZF_LAUNCHCTL:-/bin/launchctl}
    PLIST=$HOME/Library/LaunchAgents/$LABEL.plist
    LOG=$HOME/Library/Logs/$LABEL.log
    "$LAUNCHCTL" bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
    # bootout returns before the job is gone; bootstrap would then fail.
    for _ in {1..20}; do
        "$LAUNCHCTL" print "gui/$(id -u)/$LABEL" >/dev/null 2>&1 || break
        sleep 0.25
    done
    if (( uninstall_only )); then rm -f "$PLIST"; print "tz-follow removed."; exit 0; fi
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
        <string>$DOTJOBS</string>
        <string>follow</string>
    </array>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
    <key>WatchPaths</key>
    <array>
        <string>/etc/localtime</string>
    </array>
    <key>StartInterval</key>
    <integer>900</integer>
    <key>RunAtLoad</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$LOG</string>
    <key>StandardErrorPath</key>
    <string>$LOG</string>
</dict>
</plist>
EOF
    /usr/bin/plutil -lint -s "$PLIST"
    "$LAUNCHCTL" bootstrap "gui/$(id -u)" "$PLIST"
    print "tz-follow installed ($LABEL): time-of-day jobs follow the Mac's zone. Log: $LOG"
    exit 0
fi

UNIT_DIR=${SCHED_SYSTEMD_USER_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user}
if ! { command -v systemctl >/dev/null && systemctl --user show-environment >/dev/null 2>&1 }; then
    print "No systemd user manager here; cron jobs stay in the system zone. Skipping."
    exit 0
fi
systemctl --user disable --now dotjob-tz-follow.path dotjob-tz-follow.timer >/dev/null 2>&1 || true
if (( uninstall_only )); then
    rm -f "$UNIT_DIR"/dotjob-tz-follow.{path,service,timer}
    systemctl --user daemon-reload
    print "tz-follow removed."
    exit 0
fi
mkdir -p "$UNIT_DIR" "${XDG_CONFIG_HOME:-$HOME/.config}/claude"
cat > "$UNIT_DIR/dotjob-tz-follow.service" <<EOF
# Written by scripts/cleanup/setup_tz_follow.sh
[Unit]
Description=Re-zone dotfiles time-of-day timers (dotjobs follow)

[Service]
Type=oneshot
Environment=PATH=$HOME/.local/bin:/home/linuxbrew/.linuxbrew/bin:/usr/local/bin:/usr/bin:/bin
Environment=XDG_CONFIG_HOME=${XDG_CONFIG_HOME:-$HOME/.config}
Environment=DOTFILES_PERSONAL_DIR=$PERSONAL
ExecStart=$DOTJOBS follow
EOF
cat > "$UNIT_DIR/dotjob-tz-follow.path" <<EOF
# Written by scripts/cleanup/setup_tz_follow.sh
[Unit]
Description=Watch the reader's zone file for dotfiles timers

[Path]
PathChanged=$PERSONAL/config/local-tz
PathChanged=${XDG_CONFIG_HOME:-$HOME/.config}/claude/local-tz
Unit=dotjob-tz-follow.service

[Install]
WantedBy=default.target
EOF
# Backstop: whether a git checkout of the zone file trips PathChanged depends on
# how git replaces it, so also check hourly. `dotjobs follow` is a no-op when
# nothing changed.
cat > "$UNIT_DIR/dotjob-tz-follow.timer" <<EOF
# Written by scripts/cleanup/setup_tz_follow.sh
[Unit]
Description=Hourly backstop for dotjob-tz-follow

[Timer]
OnCalendar=hourly
Unit=dotjob-tz-follow.service

[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now dotjob-tz-follow.path dotjob-tz-follow.timer >/dev/null
systemctl --user start dotjob-tz-follow.service || true
print "tz-follow installed: dotjob-*.timer zones follow $PERSONAL/config/local-tz."
