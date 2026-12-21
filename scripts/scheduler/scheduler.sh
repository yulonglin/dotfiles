#!/bin/bash
# Cross-platform job scheduler abstraction
# Handles launchd (macOS) and cron (Linux)

# Color output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

_sched_log_info() { echo -e "${GREEN}[INFO]${NC} $1"; }
_sched_log_warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
_sched_log_error() { echo -e "${RED}[ERROR]${NC} $1"; }

# Validate job ID format (alphanumeric, underscore, hyphen only)
_validate_job_id() {
    local job_id="$1"
    if [[ ! "$job_id" =~ ^[a-zA-Z0-9_-]+$ ]]; then
        _sched_log_error "Invalid job_id: '$job_id' (only alphanumeric, underscore, hyphen allowed)"
        return 1
    fi
}

# Ensure cron is available on Linux
# Returns 0 if available, 1 if not (with install instructions)
ensure_cron() {
    [[ "$(uname -s)" == "Darwin" ]] && return 0
    command -v crontab &>/dev/null && return 0

    _sched_log_error "cron is not installed. Please install it:"
    if command -v apt-get &>/dev/null; then
        echo "  sudo apt-get install -y cron && sudo service cron start"
    elif command -v dnf &>/dev/null; then
        echo "  sudo dnf install -y cronie && sudo systemctl enable --now crond"
    elif command -v pacman &>/dev/null; then
        echo "  sudo pacman -S --noconfirm cronie && sudo systemctl enable --now cronie"
    else
        echo "  Install the 'cron' package for your distribution"
    fi
    return 1
}

# Add a cron job (Linux only, idempotent)
# Usage: add_cron_job "job_id" "schedule" "command"
# Example: add_cron_job "my-cleanup" "0 17 * * *" "/path/to/script"
# Deploy runs installers in parallel, and each crontab edit is read-modify-write,
# so two at once can restore a line the other removed. Serialise them.
_crontab_locked() {
    command -v flock &>/dev/null || { "$@"; return; }
    mkdir -p "${XDG_CACHE_HOME:-$HOME/.cache}"
    # fd form: flock FILE CMD would run CMD outside this shell, without our functions
    { flock 9; "$@"; } 9>"${XDG_CACHE_HOME:-$HOME/.cache}/dotfiles-crontab.lock"
}

add_cron_job() { _crontab_locked _add_cron_job "$@"; }
remove_cron_job() { _crontab_locked _remove_cron_job "$@"; }

_add_cron_job() {
    local job_id="$1"
    local schedule="$2"
    local command="$3"
    local log_file="${4:-$HOME/.$job_id.log}"

    [[ "$(uname -s)" != "Linux" ]] && return 0
    ensure_cron || return 1

    # Remove existing job with same ID (already under the lock)
    _remove_cron_job "$job_id" 2>/dev/null || true

    # Add new job
    ( (crontab -l 2>/dev/null || true); echo "$schedule $command >> $log_file 2>&1 # $job_id") | crontab -
}

# Remove a cron job by ID (Linux only)
# Matches: "# job_id" at end (new format) OR "/job_id " followed by >> (old format)
_remove_cron_job() {
    local job_id="$1"
    [[ "$(uname -s)" != "Linux" ]] && return 0

    if crontab -l 2>/dev/null | grep -qE "(# ${job_id}$|/${job_id} .*>>)"; then
        crontab -l 2>/dev/null | grep -vE "(# ${job_id}$|/${job_id} .*>>)" | crontab -
        return 0
    fi
    return 1
}

# ─── Linux: time-of-day jobs as systemd user timers that follow the zone ─────
# Debian/Ubuntu cron runs every job in the system zone (man 5 crontab: no
# per-user or per-job zone), and hn's system zone is UTC. So where a systemd
# user manager is available, daily and weekly jobs become dotjob-<id>.timer
# with the reader's zone on OnCalendar ("*-*-* 08:05:00 Australia/Sydney").
# `dotjobs follow` rewrites that zone when it changes, from the
# "# dotjob-calendar:" line. Hourly and interval jobs stay in cron: the zone
# does not move them. SCHED_FORCE_CRON=1 keeps everything in cron.

SYSTEMD_USER_DIR="${SCHED_SYSTEMD_USER_DIR:-${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user}"

_systemd_user_ok() {
    [[ "$(uname -s)" == "Linux" && "${SCHED_FORCE_CRON:-0}" != "1" ]] || return 1
    command -v systemctl &>/dev/null && systemctl --user show-environment &>/dev/null || return 1
    # Without lingering the user manager stops at the last logout, and its
    # timers with it; cron runs regardless, so keep cron there.
    [[ "${SCHED_ASSUME_LINGER:-0}" == "1" ]] && return 0
    [[ "$(loginctl show-user "$(id -un)" -p Linger --value 2>/dev/null)" == "yes" ]]
}

# The zone claude-tz resolves (dotfiles-personal first), or empty for the system zone.
_sched_zone() {
    local f z
    for f in "${DOTFILES_PERSONAL_DIR:-$HOME/code/dotfiles-personal}/config/local-tz" \
             "${XDG_CONFIG_HOME:-$HOME/.config}/claude/local-tz"; do
        [[ -r "$f" ]] || continue
        z=$(head -1 "$f" | tr -d '[:space:]')
        if [[ -n "$z" && "$z" != *..* && -f "/usr/share/zoneinfo/$z" ]]; then
            echo "$z"; return 0
        fi
    done
}

# Usage: install_systemd_timer "job_id" "command" "calendar" "log_file"
# Returns non-zero (and writes nothing) if the command is not one plain path,
# or if systemd refuses the timer, so the caller keeps the cron line.
install_systemd_timer() {
    local job_id="$1" command="$2" calendar="$3" log_file="$4"
    if [[ "$command" =~ [[:space:]\'\"\$\\] ]]; then
        _sched_log_warn "dotjob-$job_id: command is not a plain path; keeping cron" 2>/dev/null || true
        return 1
    fi
    local zone; zone="$(_sched_zone)"
    mkdir -p "$SYSTEMD_USER_DIR"
    cat > "$SYSTEMD_USER_DIR/dotjob-$job_id.service" <<EOF
# Written by scripts/scheduler/scheduler.sh; reinstall with the job's setup script.
[Unit]
Description=dotfiles job $job_id

[Service]
Type=oneshot
Environment=PATH=$HOME/.local/bin:/home/linuxbrew/.linuxbrew/bin:/usr/local/bin:/usr/bin:/bin
ExecStart=${command//%/%%}
StandardOutput=append:$log_file
StandardError=append:$log_file
EOF
    cat > "$SYSTEMD_USER_DIR/dotjob-$job_id.timer" <<EOF
# Written by scripts/scheduler/scheduler.sh. The zone on OnCalendar follows
# config/local-tz; \`dotjobs follow\` rewrites it from the next line.
# dotjob-calendar: $calendar
[Unit]
Description=dotfiles job $job_id (timer)

[Timer]
OnCalendar=$calendar${zone:+ $zone}

[Install]
WantedBy=timers.target
EOF
    systemctl --user daemon-reload || return 1
    systemctl --user enable --now "dotjob-$job_id.timer" >/dev/null 2>&1 || {
        rm -f "$SYSTEMD_USER_DIR/dotjob-$job_id.timer" "$SYSTEMD_USER_DIR/dotjob-$job_id.service"
        systemctl --user daemon-reload 2>/dev/null || true
        return 1
    }
}

remove_systemd_timer() {
    local job_id="$1"
    [[ -f "$SYSTEMD_USER_DIR/dotjob-$job_id.timer" ]] || return 0
    systemctl --user disable --now "dotjob-$job_id.timer" >/dev/null 2>&1 || return 1
    rm -f "$SYSTEMD_USER_DIR/dotjob-$job_id.timer" "$SYSTEMD_USER_DIR/dotjob-$job_id.service"
    systemctl --user daemon-reload 2>/dev/null || true
}

# Create a launchd plist (macOS only)
# Usage: create_launchd_plist "label" "command" "hour" "minute" "log_file"
create_launchd_plist() {
    local label="$1"
    local command="$2"
    local hour="${3:-17}"
    local minute="${4:-0}"
    local log_file="${5:-$HOME/Library/Logs/$label.log}"
    local plist_file="$HOME/Library/LaunchAgents/$label.plist"

    [[ "$(uname -s)" != "Darwin" ]] && return 0

    mkdir -p "$(dirname "$plist_file")"
    cat > "$plist_file" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$label</string>
    <key>ProgramArguments</key>
    <array>
        <string>$command</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>$hour</integer>
        <key>Minute</key>
        <integer>$minute</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>$log_file</string>
    <key>StandardErrorPath</key>
    <string>$log_file</string>
</dict>
</plist>
EOF
    echo "$plist_file"
}

# Load a launchd plist (macOS only)
load_launchd() {
    local plist_file="$1"
    [[ "$(uname -s)" != "Darwin" ]] && return 0
    launchctl unload "$plist_file" 2>/dev/null || true
    launchctl load "$plist_file"
}

# Unload and remove a launchd plist (macOS only)
remove_launchd() {
    local label="$1"
    local plist_file="$HOME/Library/LaunchAgents/$label.plist"
    [[ "$(uname -s)" != "Darwin" ]] && return 0
    [[ ! -f "$plist_file" ]] && return 0
    launchctl unload "$plist_file" 2>/dev/null || true
    rm -f "$plist_file"
}

# Schedule a daily job (cross-platform)
# Usage: schedule_daily "job_id" "command" "hour" [minute] [log_file]
schedule_daily() {
    local job_id="$1"
    local command="$2"
    local hour="${3:-17}"
    local minute="${4:-0}"
    local log_file="${5:-}"

    _validate_job_id "$job_id" || return 1

    if [[ "$(uname -s)" == "Darwin" ]]; then
        local label="com.user.$job_id"
        log_file="${log_file:-$HOME/Library/Logs/$label.log}"
        local plist
        plist=$(create_launchd_plist "$label" "$command" "$hour" "$minute" "$log_file")
        load_launchd "$plist"
        _sched_log_info "✅ Installed launchd agent (runs daily at $hour:$(printf '%02d' "$minute"))"
    else
        log_file="${log_file:-$HOME/.$job_id.log}"
        if _systemd_user_ok; then
            if ! install_systemd_timer "$job_id" "$command" "*-*-* $(printf '%02d:%02d' "$hour" "$minute"):00" "$log_file"; then
                add_cron_job "$job_id" "$minute $hour * * *" "$command" "$log_file" || return 1
                remove_systemd_timer "$job_id" || true
                _sched_log_info "⚠️  systemd timer failed; installed cron job (daily at $hour:$(printf '%02d' "$minute"), system zone)"
                return 0
            fi
            remove_cron_job "$job_id" 2>/dev/null || true
            _sched_log_info "✅ Installed systemd timer dotjob-$job_id (daily at $hour:$(printf '%02d' "$minute") $(_sched_zone || true))"
        else
            # Add cron before retiring the timer, so a failure leaves one schedule.
            add_cron_job "$job_id" "$minute $hour * * *" "$command" "$log_file" || return 1
            remove_systemd_timer "$job_id" || _sched_log_warn "dotjob-$job_id.timer still enabled; disable it by hand"
            _sched_log_info "✅ Installed cron job (runs daily at $hour:$(printf '%02d' "$minute"))"
        fi
    fi
}

# Create a launchd plist for hourly jobs (macOS only)
# Usage: create_launchd_plist_hourly "label" "command" "minute" "log_file"
# Omits the Hour key so it fires every hour at the given minute.
create_launchd_plist_hourly() {
    local label="$1"
    local command="$2"
    local minute="${3:-0}"
    local log_file="${4:-$HOME/Library/Logs/$label.log}"
    local plist_file="$HOME/Library/LaunchAgents/$label.plist"

    [[ "$(uname -s)" != "Darwin" ]] && return 0

    mkdir -p "$(dirname "$plist_file")"
    cat > "$plist_file" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$label</string>
    <key>ProgramArguments</key>
    <array>
        <string>$command</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Minute</key>
        <integer>$minute</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>$log_file</string>
    <key>StandardErrorPath</key>
    <string>$log_file</string>
</dict>
</plist>
EOF
    echo "$plist_file"
}

# Schedule an hourly job (cross-platform)
# Usage: schedule_hourly "job_id" "command" [minute] [log_file]
schedule_hourly() {
    local job_id="$1"
    local command="$2"
    local minute="${3:-0}"
    local log_file="${4:-}"

    _validate_job_id "$job_id" || return 1

    if [[ "$(uname -s)" == "Darwin" ]]; then
        local label="com.user.$job_id"
        log_file="${log_file:-$HOME/Library/Logs/$label.log}"
        local plist
        plist=$(create_launchd_plist_hourly "$label" "$command" "$minute" "$log_file")
        load_launchd "$plist"
        _sched_log_info "✅ Installed launchd agent (runs hourly at :$(printf '%02d' "$minute"))"
    else
        log_file="${log_file:-$HOME/.$job_id.log}"
        add_cron_job "$job_id" "$minute * * * *" "$command" "$log_file"
        _sched_log_info "✅ Installed cron job (runs hourly at :$(printf '%02d' "$minute"))"
    fi
}

# Create a launchd plist for interval (sub-hourly polling) jobs (macOS only)
# Usage: create_launchd_plist_interval "label" "command" "interval_seconds" "log_file"
# Uses StartInterval instead of StartCalendarInterval - fires every N seconds
# regardless of wall-clock alignment.
create_launchd_plist_interval() {
    local label="$1"
    local command="$2"
    local interval_seconds="${3:-60}"
    local log_file="${4:-$HOME/Library/Logs/$label.log}"
    local plist_file="$HOME/Library/LaunchAgents/$label.plist"

    [[ "$(uname -s)" != "Darwin" ]] && return 0

    mkdir -p "$(dirname "$plist_file")"
    cat > "$plist_file" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$label</string>
    <key>ProgramArguments</key>
    <array>
        <string>$command</string>
    </array>
    <key>StartInterval</key>
    <integer>$interval_seconds</integer>
    <key>StandardOutPath</key>
    <string>$log_file</string>
    <key>StandardErrorPath</key>
    <string>$log_file</string>
</dict>
</plist>
EOF
    echo "$plist_file"
}

# Schedule an interval (sub-hourly polling) job (cross-platform)
# Usage: schedule_interval "job_id" "command" "interval_seconds" [log_file]
# macOS: launchd StartInterval (second-granularity). Linux: cron only supports
# minute granularity, so interval_seconds is rounded up to whole minutes (min 1).
schedule_interval() {
    local job_id="$1"
    local command="$2"
    local interval_seconds="${3:-60}"
    local log_file="${4:-}"

    _validate_job_id "$job_id" || return 1

    if [[ "$(uname -s)" == "Darwin" ]]; then
        local label="com.user.$job_id"
        log_file="${log_file:-$HOME/Library/Logs/$label.log}"
        local plist
        plist=$(create_launchd_plist_interval "$label" "$command" "$interval_seconds" "$log_file")
        load_launchd "$plist"
        _sched_log_info "✅ Installed launchd agent (runs every ${interval_seconds}s)"
    else
        local interval_minutes=$(( (interval_seconds + 59) / 60 ))
        (( interval_minutes < 1 )) && interval_minutes=1
        log_file="${log_file:-$HOME/.$job_id.log}"
        add_cron_job "$job_id" "*/$interval_minutes * * * *" "$command" "$log_file"
        _sched_log_info "✅ Installed cron job (runs every ${interval_minutes}m — cron minute granularity)"
    fi
}

# Create a launchd plist for weekly jobs (macOS only)
# Usage: create_launchd_plist_weekly "label" "command" "weekday" "hour" "minute" "log_file"
create_launchd_plist_weekly() {
    local label="$1"
    local command="$2"
    local weekday="${3:-0}"  # 0=Sunday
    local hour="${4:-3}"
    local minute="${5:-0}"
    local log_file="${6:-$HOME/Library/Logs/$label.log}"
    local plist_file="$HOME/Library/LaunchAgents/$label.plist"

    [[ "$(uname -s)" != "Darwin" ]] && return 0

    mkdir -p "$(dirname "$plist_file")"
    cat > "$plist_file" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$label</string>
    <key>ProgramArguments</key>
    <array>
        <string>$command</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Weekday</key>
        <integer>$weekday</integer>
        <key>Hour</key>
        <integer>$hour</integer>
        <key>Minute</key>
        <integer>$minute</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>$log_file</string>
    <key>StandardErrorPath</key>
    <string>$log_file</string>
</dict>
</plist>
EOF
    echo "$plist_file"
}

# Schedule a weekly job (cross-platform)
# Usage: schedule_weekly "job_id" "command" "weekday" "hour" [minute] [log_file]
# weekday: 0=Sunday, 1=Monday, ..., 6=Saturday
schedule_weekly() {
    local job_id="$1"
    local command="$2"
    local weekday="${3:-0}"  # Default: Sunday
    local hour="${4:-3}"     # Default: 3am
    local minute="${5:-0}"
    local log_file="${6:-}"

    _validate_job_id "$job_id" || return 1

    local day_names=("Sunday" "Monday" "Tuesday" "Wednesday" "Thursday" "Friday" "Saturday")
    local day_name="${day_names[$weekday]}"

    if [[ "$(uname -s)" == "Darwin" ]]; then
        local label="com.user.$job_id"
        log_file="${log_file:-$HOME/Library/Logs/$label.log}"
        local plist
        plist=$(create_launchd_plist_weekly "$label" "$command" "$weekday" "$hour" "$minute" "$log_file")
        load_launchd "$plist"
        _sched_log_info "✅ Installed launchd agent (runs weekly on $day_name at $hour:$(printf '%02d' "$minute"))"
    else
        log_file="${log_file:-$HOME/.$job_id.log}"
        if _systemd_user_ok; then
            local dow=("Sun" "Mon" "Tue" "Wed" "Thu" "Fri" "Sat")
            if ! install_systemd_timer "$job_id" "$command" "${dow[$weekday]} *-*-* $(printf '%02d:%02d' "$hour" "$minute"):00" "$log_file"; then
                add_cron_job "$job_id" "$minute $hour * * $weekday" "$command" "$log_file" || return 1
                remove_systemd_timer "$job_id" || true
                _sched_log_info "⚠️  systemd timer failed; installed cron job (weekly on $day_name, system zone)"
                return 0
            fi
            remove_cron_job "$job_id" 2>/dev/null || true
            _sched_log_info "✅ Installed systemd timer dotjob-$job_id (weekly on $day_name at $hour:$(printf '%02d' "$minute") $(_sched_zone || true))"
        else
            add_cron_job "$job_id" "$minute $hour * * $weekday" "$command" "$log_file" || return 1
            remove_systemd_timer "$job_id" || _sched_log_warn "dotjob-$job_id.timer still enabled; disable it by hand"
            _sched_log_info "✅ Installed cron job (runs weekly on $day_name at $hour:$(printf '%02d' "$minute"))"
        fi
    fi
}

# Unschedule a job (cross-platform)
unschedule() {
    local job_id="$1"
    if [[ "$(uname -s)" == "Darwin" ]]; then
        remove_launchd "com.user.$job_id"
    else
        remove_systemd_timer "$job_id" || return 1
        if crontab -l 2>/dev/null | grep -qE "(# ${job_id}$|/${job_id} .*>>)"; then
            remove_cron_job "$job_id" || return 1
        fi
    fi
}
