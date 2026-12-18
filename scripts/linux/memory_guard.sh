#!/usr/bin/env zsh
# Keep one user's runaway jobs from starving the whole Linux box.
#
# On 2026-12-10 five uncapped python jobs (12-23 GB each, outside the
# experiments/agents slices) drove the 32 GB hetzner box, which has no swap,
# into a global OOM. A global OOM can pick any process, including sshd,
# tailscaled and journald. This script sets two guards, both idempotent:
#
#   1. A ceiling on user-<uid>.slice at MemTotal minus a reserve, so the
#      user's processes are OOM-killed inside their own cgroup and system
#      services keep their headroom.
#   2. A small swapfile (only when none exists and the disk has room), so
#      short spikes are absorbed instead of killing a job.
#
# Usage: sudo memory_guard.sh [--check] [--user NAME]
#   --check   print what would change and exit 1 if anything would
#   --user    user whose slice to cap (default: $SUDO_USER, else uid 1000)
#
# Tunables (env, else config/resources.conf): USER_MEMORY_RESERVE_G (4),
# SWAP_SIZE_G (4, 0 disables), SWAP_MIN_FREE_G (20).

emulate -L zsh
setopt err_exit pipe_fail no_unset

check_only=false
target_user="${SUDO_USER:-}"
while (( $# )); do
  case "$1" in
    --check) check_only=true ;;
    --user) shift; target_user="$1" ;;
    -h|--help) sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) print -u2 "unknown option: $1"; exit 2 ;;
  esac
  shift
done

if [[ "$(uname -s)" != Linux ]]; then
  print "memory_guard: not Linux, nothing to do"; exit 0
fi

script_dir="${0:A:h}"
resources_conf="${script_dir:h:h}/config/resources.conf"
[[ -f "$resources_conf" ]] && source "$resources_conf"
reserve_g="${USER_MEMORY_RESERVE_G:-4}"
swap_g="${SWAP_SIZE_G:-4}"
swap_min_free_g="${SWAP_MIN_FREE_G:-20}"

if [[ -n "$target_user" ]]; then
  uid=$(id -u "$target_user")
else
  uid=1000
fi
slice="user-${uid}.slice"

mem_total_g=$(( $(awk '/^MemTotal:/ {print $2}' /proc/meminfo) / 1048576 ))
max_g=$(( mem_total_g - reserve_g ))
high_g=$(( max_g - 2 ))
if (( max_g < 4 )); then
  print -u2 "memory_guard: ${mem_total_g}G RAM minus ${reserve_g}G reserve is too small to cap"; exit 1
fi
want_max=$(( max_g * 1073741824 ))

pending=0

current_max=$(systemctl show "$slice" -p MemoryMax --value 2>/dev/null || print infinity)
if [[ "$current_max" == "$want_max" ]]; then
  print "ok: $slice MemoryMax=${max_g}G"
else
  pending=1
  print "change: $slice MemoryMax ${current_max} -> ${max_g}G (MemoryHigh ${high_g}G), RAM ${mem_total_g}G"
  if ! $check_only; then
    # set-property without --runtime persists as a drop-in under
    # /etc/systemd/system.control/, so it survives reboots.
    systemctl set-property "$slice" MemoryMax="${max_g}G" MemoryHigh="${high_g}G"
    print "done: $slice capped"
  fi
fi

if (( swap_g > 0 )); then
  if [[ -n "$(swapon --noheadings --show 2>/dev/null)" ]]; then
    print "ok: swap already active"
  else
    free_g=$(( $(df --output=avail -k / | tail -1) / 1048576 ))
    if (( free_g < swap_min_free_g )); then
      print "skip: swap, only ${free_g}G free on / (need ${swap_min_free_g}G)"
    elif [[ -e /swapfile ]]; then
      print -u2 "skip: /swapfile exists but is not active; inspect it by hand"
    else
      pending=1
      print "change: create ${swap_g}G /swapfile, vm.swappiness=10"
      if ! $check_only; then
        fallocate -l "${swap_g}G" /swapfile
        chmod 600 /swapfile
        mkswap /swapfile >/dev/null
        swapon /swapfile
        grep -q '^/swapfile ' /etc/fstab || print '/swapfile none swap sw 0 0' >> /etc/fstab
        print 'vm.swappiness=10' > /etc/sysctl.d/90-memory-guard.conf
        sysctl -q -p /etc/sysctl.d/90-memory-guard.conf
        print "done: swap active"
      fi
    fi
  fi
fi

if $check_only && (( pending )); then exit 1; fi
exit 0
