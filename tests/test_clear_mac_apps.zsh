#!/usr/bin/env zsh
# Runs custom_bins/clear-mac-apps end to end with osascript stubbed, the way
# tests/test_hide_idle_apps.zsh does. Same reasoning: System Events needs a
# window server, which CI and sandboxes don't have.
#
# The scripts under test are HARDLINKED into the fake tree, never copied: they
# resolve config and helper paths from ${0:A:h}, and :A resolves symlinks back
# to the real repo. A hardlink is the same inode, so what runs here cannot
# drift from what ships.
set -uo pipefail

REPO="${0:A:h:h}"
# Under the repo's gitignored tmp/, not $TMPDIR: agent sandboxes commonly allow
# only one level below their temp root, and this tree is several deep.
mkdir -p "$REPO/tmp" || { print -ru2 -- "FATAL: cannot create $REPO/tmp"; exit 1 }
WORK="$(mktemp -d "$REPO/tmp/clear-mac-test.XXXXXX")" \
    || { print -ru2 -- "FATAL: mktemp -d under $REPO/tmp failed"; exit 1 }
# set -u does NOT catch a failed mktemp: WORK ends up set-but-EMPTY, and ROOT
# below is derived from it, so ROOT would become /root - the stub writes and
# the cleanup rm would land outside the repo entirely. Validate before
# deriving anything and before arming the trap: an `rm -rf` trap must never be
# installed on a variable we have not checked.
[[ -n "$WORK" && -d "$WORK" && "$WORK" == "$REPO/tmp/"* ]] \
    || { print -ru2 -- "FATAL: work dir not under $REPO/tmp: ${WORK:-<empty>}"; exit 1 }
ROOT="$WORK/root"
trap 'rm -rf "${WORK:?}"' EXIT   # only the temp tree this script just created
PASS=0 FAIL=0

check() {  # check <label> <haystack> <needle>
    if [[ "$2" == *"$3"* ]]; then
        print -r -- "  ok   $1"; (( PASS++ ))
    else
        print -r -- "  FAIL $1 -- expected to find: $3"; (( FAIL++ ))
    fi
}
check_not() {
    if [[ "$2" != *"$3"* ]]; then
        print -r -- "  ok   $1"; (( PASS++ ))
    else
        print -r -- "  FAIL $1 -- should NOT contain: $3"; (( FAIL++ ))
    fi
}
check_eq() {  # check_eq <label> <actual> <expected>
    if [[ "$2" == "$3" ]]; then
        print -r -- "  ok   $1"; (( PASS++ ))
    else
        print -r -- "  FAIL $1"; (( FAIL++ ))
        # Real files, not process substitution: /dev/fd is not readable under
        # the agent sandbox and diff would fail instead of showing the diff.
        print -r -- "$3" > "$WORK/expected"; print -r -- "$2" > "$WORK/actual"
        diff "$WORK/expected" "$WORK/actual" | sed 's/^/       /'
    fi
}

# --- fake tree -------------------------------------------------------------
mkdir -p "$ROOT/custom_bins" "$ROOT/config" "$ROOT/bin"
ln "$REPO/custom_bins/clear-mac-apps"       "$ROOT/custom_bins/clear-mac-apps"
ln "$REPO/custom_bins/app-lifecycle-config" "$ROOT/custom_bins/app-lifecycle-config"
CMA="$ROOT/custom_bins/clear-mac-apps"

# Stands in for osascript. The app list and Chrome's tabs both arrive here; the
# Chrome query comes in on stdin (heredoc), everything else as arguments.
cat > "$ROOT/bin/osascript" <<'STUB'
#!/usr/bin/env zsh
script="$*"
[[ -z "$script" ]] && script="$(cat)"
# Answering by pattern never parses the AppleScript, so a script that cannot
# compile passes here and fails on every real run: the AX close script named a
# variable `before`, a reserved word, from 2026-07-28 to 2026-10-24, and every
# app it met was branded keystroke-only. Compile each System Events script where
# osacompile exists - those carry the logic. Others are left out: a fixture's
# fake bundle id cannot resolve, and Standard Additions such as `display
# notification` do not load under an agent sandbox, so both fail for reasons
# that are not bugs.
if [[ -n "${STUB_COMPILE_ERR:-}" && "$script" == *'"System Events"'* ]] \
        && command -v osacompile >/dev/null 2>&1; then
    src="$script"
    [[ "${1:-}" == -e ]] && src="$2"   # the source, without osascript's own flag
    osacompile -o "${STUB_COMPILE_ERR:h}/compiled.$$.scpt" -e "$src" 2>>"$STUB_COMPILE_ERR" \
        || print -r -- "  in: ${src[1,160]//$'\n'/ }" >> "$STUB_COMPILE_ERR"
fi
# The close paths come first: their scripts name the process too, so a Chrome
# close would otherwise be answered with Chrome's tab list.
case "$script" in
    *"background only of every process"*)
        # get_running_apps, first: its agent pass contains "to count windows".
        # Regular apps first, then the menu-bar agents that
        # have a window, as the real script returns them. The agent names it
        # was asked about arrive as osascript arguments after the script, one
        # per line in the log, so a test can read exactly which were asked.
        if [[ -n "${STUB_AGENT_LOG:-}" ]]; then
            shift 2; [[ "${1:-}" == -- ]] && shift
            print -rl -- "$@" >> "$STUB_AGENT_LOG"
        fi
        # STUB_INVENTORY_FAILS: how many calls fail before one succeeds, so a
        # test can tell a retried inventory from one that gives up.
        if [[ -n "${STUB_INVENTORY_CALLS:-}" ]]; then
            print -rn -- x >> "$STUB_INVENTORY_CALLS"
            calls="$(cat "$STUB_INVENTORY_CALLS")"
            if (( ${#calls} <= ${STUB_INVENTORY_FAILS:-0} )); then
                print -ru2 -- "execution error: process list changed during inventory (-2700)"
                exit 1
            fi
        fi
        print -rn -- "${STUB_APP_LIST:-}"
        print -rn -- "${STUB_AGENT_LIST:-}" ;;
    *AXCloseButton*)
        [[ -n "${STUB_AX_LOG:-}" ]] && print -r -- "$script" >> "$STUB_AX_LOG"
        (( ${STUB_AX_RC:-0} != 0 )) && exit "${STUB_AX_RC}"
        print -r -- 0 ;;
    *AXMinimized*)
        # minimise_app. Settable for the same reason as STUB_HIDE_RC below: it
        # runs in a background job whose status is the thing under test.
        [[ -n "${STUB_MINIMISE_LOG:-}" ]] && print -r -- "$script" >> "$STUB_MINIMISE_LOG"
        (( ${STUB_MINIMISE_RC:-0} != 0 )) && exit "${STUB_MINIMISE_RC}"
        : ;;
    *keystroke*)
        [[ -n "${STUB_KEY_LOG:-}" ]] && print -r -- "$script" >> "$STUB_KEY_LOG" ;;
    *"display notification"*)
        [[ -n "${STUB_NOTIFY_LOG:-}" ]] && print -r -- "$script" >> "$STUB_NOTIFY_LOG"
        : ;;
    *"set visible"*)
        # hide_app. Settable, because the hide bucket runs its osascript in a
        # background job and `wait` with no arguments would discard exactly
        # this status - which is the thing the test using it is checking.
        (( ${STUB_HIDE_RC:-0} != 0 )) && exit "${STUB_HIDE_RC}"
        : ;;
    *" to quit"*)
        # quit_app. Logged so a test can read WHICH app was addressed: the
        # script sends a bundle id where it has one, and that is the only part
        # of the quit that distinguishes two processes sharing a name.
        [[ -n "${STUB_QUIT_LOG:-}" ]] && print -r -- "$script" >> "$STUB_QUIT_LOG"
        : ;;
    *"to count windows"*)         print -r -- "${STUB_WINDOW_COUNT:-2}" ;;
    *"Google Chrome"*)
        # Chrome's tabs are read twice in a real run: once to classify it, and
        # again inside close_app_selectively. STUB_CHROME_TABS_2 makes the
        # protected tab vanish between the two - the exact race that decides
        # whether a capped run can still reach a quit.
        if [[ -n "${STUB_CHROME_CALLS:-}" ]]; then
            print -rn -- x >> "$STUB_CHROME_CALLS"
            calls="$(cat "$STUB_CHROME_CALLS")"
            # Read 3 is pass 2's post-close verification. Reads 2 and 3 answering
            # alike would make a closed target indistinguishable from a stuck one,
            # so the verification could never be observed to pass.
            if [[ -n "${STUB_CHROME_TABS_3:-}" && ${#calls} -ge 3 ]]; then
                print -rn -- "$STUB_CHROME_TABS_3"
                exit 0
            fi
            if [[ -n "${STUB_CHROME_TABS_2:-}" && "$calls" != x ]]; then
                print -rn -- "$STUB_CHROME_TABS_2"
                exit 0
            fi
        fi
        print -rn -- "${STUB_CHROME_TABS:-}" ;;
    *"on run pids"*)
        # get_window_titles: "<pid><TAB><title>" per line, canned per test.
        print -rn -- "${STUB_WINDOW_TITLES:-}" ;;
    *)                            : ;;   # anything else: nothing to report
esac
STUB
chmod +x "$ROOT/bin/osascript"

if [[ "$CMA" -ef "$REPO/custom_bins/clear-mac-apps" ]]; then
    print -r -- "  ok   script under test is the real file (same inode)"; (( PASS++ ))
else
    print -r -- "  FAIL script under test is a copy, not the real file"; (( FAIL++ ))
fi

# --- canned inputs ---------------------------------------------------------
# One app per bucket the old config produced, plus one it never mentioned.
# Three fields, as the real inventory emits: name|bundle id|unix id. The ids are
# arbitrary but distinct, so every rung below addresses a process the way a real
# run does rather than through the name fallback.
export STUB_COMPILE_ERR="$WORK/compile-errors.log"
export STUB_APP_LIST="Ghostty|com.mitchellh.ghostty|101
Bear|net.shinyfrog.bear|102
Mouseless|com.sinusoid.mouseless|103
Spark Desktop|com.readdle.smartemail|104
Safari|com.apple.Safari|105
Google Chrome|com.google.Chrome|106
"
export STUB_CHROME_TABS="1|Inbox (3) - Gmail
2|Google Meet - standup
"

AXCAP="$ROOT/home/.cache/hide-idle-apps/ax-capability.v2"

run() {  # run [args...]; sets OUT / ERR / RC
    [[ -n "${STUB_AX_LOG:-}" ]]     && : > "$STUB_AX_LOG"
    [[ -n "${STUB_KEY_LOG:-}" ]]    && : > "$STUB_KEY_LOG"
    [[ -n "${STUB_QUIT_LOG:-}" ]]     && : > "$STUB_QUIT_LOG"
    [[ -n "${STUB_MINIMISE_LOG:-}" ]] && : > "$STUB_MINIMISE_LOG"
    [[ -n "${STUB_NOTIFY_LOG:-}" ]] && : > "$STUB_NOTIFY_LOG"
    [[ -n "${STUB_CHROME_CALLS:-}" ]] && : > "$STUB_CHROME_CALLS"
    # HOME is faked because the close path remembers which apps cannot be closed
    # by clicking, under ~/.cache - a real run must not write to the real one.
    OUT=$(PATH="$ROOT/bin:$PATH" HOME="$ROOT/home" "$CMA" "$@" 2>"$WORK/err")
    RC=$?
    # cat, not $(<file): zsh evaluates the read-file form even under `zsh -n`,
    # where these variables are unset, so a syntax check would print errors.
    ERR=$(cat "$WORK/err" 2>/dev/null)
    # Surface stderr from any run that failed. Without this a script that dies
    # early just produces empty output and every later check fails for reasons
    # the log never explains.
    (( RC == 0 )) || print -r -- "  note (rc=$RC): $ERR"
}

# --- 1. migration preserves behaviour exactly ------------------------------
# The golden file was captured from the LAST PRE-MIGRATION clear-mac-apps run
# against this same stubbed app list. Migrating the old config and running the
# new script must reproduce it byte for byte - that is the whole claim the
# migration makes, and the only way to be sure the config swap changed nothing.
print -r -- "1. migrating the old config changes no behaviour"
"$CMA" --migrate-config "$REPO/tests/fixtures/clear_mac_apps.conf" \
    > "$ROOT/config/app-lifecycle.yaml" 2>"$WORK/err"
# On RC, not on empty stderr: every string contains the empty string, so a
# `check ... ""` would pass no matter what happened.
check "migration succeeds" "$?" "0"
run --dry-run
check_eq "dry run is byte-identical to pre-migration" \
         "$OUT" "$(cat "$REPO/tests/fixtures/clear_mac_apps.dry-run.txt")"

# Criteria 3-6 hold against the migrated config, where Bear is still close and
# Ghostty still skip - so they test the flags, not the later hand edits.
# --- 3. --only narrows to one app ------------------------------------------
print -r -- "3. --only reports just that app"
run --only Bear --dry-run
check     "Bear still closes its windows"  "$OUT" "Would CLOSE WINDOWS (1):
  - Bear"
check_not "no other app is reported"       "$OUT" "- Safari"
check     "quit bucket is empty"           "$OUT" "Would QUIT (0):"

# --- 4. --only cannot override the config ----------------------------------
print -r -- "4. --only on a skipped app still skips it"
run --only Ghostty --dry-run
check     "Ghostty lands in no-touch"      "$OUT" "Would SKIP (no-touch):
  - Ghostty"
check     "nothing would be quit"          "$OUT" "Would QUIT (0):"
check     "nothing would be closed"        "$OUT" "Would CLOSE WINDOWS (0):"

# --- 4b. --except leaves the named apps out of the run ----------------------
print -r -- "4b. --except Safari and Chrome leaves both alone, case-insensitively"
run --except safari --except "Google Chrome" --dry-run
check_not "Safari is not acted on"         "$OUT" "- Safari
"
check_not "Chrome is not acted on"         "$OUT" "- Google Chrome"
check     "Bear still closes its windows"  "$OUT" "- Bear"

print -r -- "4c. --except-browsers leaves Safari and Chrome alone too"
run --except-browsers --dry-run
check_not "Safari is not acted on"         "$OUT" "- Safari
"
check_not "Chrome is not acted on"         "$OUT" "- Google Chrome"
check     "Bear still closes its windows"  "$OUT" "- Bear"

# --- 5. a protected tab downgrades quit to selective-close -----------------
print -r -- "5. a Google Meet tab protects Chrome"
run --dry-run
check     "Chrome is selective-closed"     "$OUT" "Would SELECTIVE-CLOSE"
check     "and named"                      "$OUT" "- Google Chrome"
check_not "Chrome is never quit outright"  "$OUT" "Would QUIT (2):"

# --- 6. an app the config never mentions is quit ---------------------------
print -r -- "6. an unlisted app takes the quit default"
run --dry-run
check     "Safari is quit"                 "$OUT" "Would QUIT (1):
  - Safari"

# --- max-action caps the rung ----------------------------------------------
# Not in the spec's criteria, but load-bearing: the idle job reaches its close
# rung through this flag, and without the cap an app whose `manual:` is quit
# would be quit there, collapsing hide -> close -> quit into one step.
print -r -- "7. --max-action close downgrades quits, promotes nothing"
run --max-action close --dry-run
check     "nothing is quit"                "$OUT" "Would QUIT (0):"
check     "the quit app closes instead"    "$OUT" "- Safari"
check     "slow-quit is capped too"        "$OUT" "Would SLOW-QUIT (0):"
check     "skipped app stays skipped"      "$OUT" "Would SKIP (no-touch):
  - Ghostty"

# --- 2. an unlisted app quits, a listed close-app only closes --------------
# The four unlisted apps below stand in for anything the config never names;
# Bear and Spotify come from the fixture. This ran against the SHIPPED config
# until the fixture existed, and was named for the deliberate moves in it, so
# changing your mind about Granola failed a test about bucket dispatch.
print -r -- "2. an unlisted app quits while a listed close-app only closes"
cp "$REPO/tests/fixtures/app-lifecycle.yaml" "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Claude|com.anthropic.claudefordesktop
Granola|so.granola.app
Tailscale|io.tailscale.ipn.macsys
NordVPN|com.nordvpn.macos
Bear|net.shinyfrog.bear
Spotify|com.spotify.client
"
run --dry-run
check     "an unlisted app is quit"        "$OUT" "- Claude"
check     "and so is a second one"         "$OUT" "- Granola"
check     "all four unlisted apps quit"    "$OUT" "Would QUIT (4):"
check     "Bear only closes"               "$OUT" "Would CLOSE WINDOWS (2):"
check     "and so does Spotify"            "$OUT" "- Spotify"

# --- 2b. the shipped config, for validity and never for policy -------------
# Everything else in both suites runs against tests/fixtures/app-lifecycle.yaml
# so that editing real app policy cannot turn a test red. That leaves exactly
# one thing about the shipped file worth asserting, and it is not what any app
# is set to: that it PARSES. app-lifecycle-config validates every action
# against its own ACTIONS tuple and exits 78 on anything else, so a clean exit
# is proof that no entry says `manaul: close` or `manual: closs` - typos that
# otherwise resolve silently to the `quit` default, which is the harshest
# action, applied to the app you were trying to spare.
print -r -- "2b. the shipped config parses, whatever it happens to say"
SHIPPED_OUT=$("$REPO/custom_bins/app-lifecycle-config" --file "$REPO/config/app-lifecycle.yaml" 2>&1)
SHIPPED_RC=$?
check_eq  "it parses and validates"        "$SHIPPED_RC" "0"
check     "and it resolved some apps"      "$SHIPPED_OUT" "ALC_APP_KEYS=("

# --- the close path itself, not dry-run ------------------------------------
# Everything above stops at --dry-run, so none of it ever reaches the code that
# actually closes a window. These four run it for real against the stub. Bear is
# close-windows in the shipped config, so --only Bear reaches exactly that path
# and nothing else - no quits to wait on.
export STUB_AX_LOG="$WORK/ax.log" STUB_KEY_LOG="$WORK/key.log"

print -r -- "9. closing windows clicks the close button rather than typing"
export STUB_WINDOW_COUNT=2 STUB_AX_RC=0
run --only Bear
check    "Bear's windows are closed"        "$OUT" "Closing windows: Bear"
# The AppleScript sits in a zsh double-quoted string, so a backtick in one of
# its comments is command substitution: a note about `before` ran `before`.
check_not "and zsh ran nothing it shouldn't" "$OUT$ERR" "command not found"
check    "by clicking the close button"     "$(cat "$STUB_AX_LOG" 2>/dev/null)" "AXCloseButton"
check_eq "no keystroke, so no focus stolen" "$(cat "$STUB_KEY_LOG" 2>/dev/null)" ""
check_eq "and nothing is remembered"        "$(cat "$AXCAP" 2>/dev/null)" ""
RUNLOG="$ROOT/home/.cache/hide-idle-apps/last-run.log"
check    "the log says when the run started" "$(cat "$RUNLOG" 2>/dev/null)" "s to classify"
check    "and how long it took"              "$(cat "$RUNLOG" 2>/dev/null)" "done in "
check    "every run is kept, with its phases" "$(cat "${RUNLOG:h}/run-times.log" 2>/dev/null)" "--only Bear done in "
check    "including the inventory"           "$(cat "${RUNLOG:h}/run-times.log" 2>/dev/null)" " inventory="

# The keystroke fallback activates the app, so only the idle job - which closes
# only once the user has gone idle - is allowed it. Every run below that stands
# in for that job passes --allow-focus-steal, as escalate() in hide-idle-apps does.
print -r -- "10. an app with no close button falls back to keystrokes"
export STUB_AX_RC=1
run --only Bear --allow-focus-steal
check "the click is attempted first" "$(cat "$STUB_AX_LOG" 2>/dev/null)"  "AXCloseButton"
check "keystrokes take over"         "$(cat "$STUB_KEY_LOG" 2>/dev/null)" "keystroke"
check "and the app is remembered"    "$(cat "$AXCAP" 2>/dev/null)"        "Bear"

print -r -- "11. a remembered app gets one click, then the fallback"
run --only Bear --allow-focus-steal
check    "one stalled click is enough to give up" "$(cat "$STUB_AX_LOG" 2>/dev/null)" "if stalls >= 1 then"
check    "then keystrokes"        "$(cat "$STUB_KEY_LOG" 2>/dev/null)" "keystroke"
check_eq "recorded exactly once"  "$(grep -c $'^Bear\t' "$AXCAP")" "1"

# 2026-12-20: one failed probe on 2 Dec had ScreenZen hidden, its window still
# open, on every later run, though its close button works. A record must never
# stop the click from being tried.
print -r -- "11-bis. a wrongly remembered app is still closed by clicking"
export STUB_AX_RC=0
run --only Bear
check     "the click is tried"    "$(cat "$STUB_AX_LOG" 2>/dev/null)" "AXCloseButton"
check_not "and it is not hidden"  "$OUT" "hiding it instead"
export STUB_AX_RC=1

# The manual run is what you trigger while working in another app. Activating
# each keystroke-only app in turn cycled the desktop for several seconds, so
# without the flag the app is hidden instead - no focus needed.
print -r -- "11a. without the flag, a keystroke-only app is hidden instead of focused"
run --only Bear
check_eq "no keystroke, so no focus stolen" "$(cat "$STUB_KEY_LOG" 2>/dev/null)" ""
check    "says it hid the app instead"      "$OUT" "Bear: windows cannot be closed without taking focus - hiding it instead"
check    "and the run counts as clean"      "$(( RC == 0 ))" "1"

# The record is only consulted when there IS one, so without expiry nothing would
# ever revisit it: an app that gained a close button in an update would be typed
# at for the rest of the machine's life. A stale record must therefore re-probe.
print -r -- "11b. a record older than the TTL is probed again, and refreshed"
STALE_STAMP=$(( $(date +%s) - 40 * 86400 ))
print -r -- "Bear"$'\t'"$STALE_STAMP" > "$AXCAP"
run --only Bear
check    "the click is attempted again" "$(cat "$STUB_AX_LOG" 2>/dev/null)" "AXCloseButton"
check_eq "still exactly one record"     "$(grep -c $'^Bear\t' "$AXCAP")"   "1"
check_not "and the stale stamp is gone" "$(cat "$AXCAP")"                  "$STALE_STAMP"

# The format gained a timestamp column, so every record written before this
# change has none. Trusting those forever would exempt precisely the apps that
# have been branded longest - the ones most likely to have been updated since.
print -r -- "11c. a record with no timestamp is treated as expired"
print -r -- "Bear" > "$AXCAP"
run --only Bear
check "the legacy record does not suppress the probe" "$(cat "$STUB_AX_LOG" 2>/dev/null)" "AXCloseButton"
check "and it is rewritten with a stamp"              "$(cat "$AXCAP")"                    "Bear	"

# Criterion 20: a probe that fails for want of a window says nothing about
# whether the app supports clicking, so a windowless app must not be probed at
# all - and above all must not be branded keystroke-only on that evidence.
print -r -- "12. an app with no windows is left alone, and teaches us nothing"
export STUB_WINDOW_COUNT=0
run --only Spotify
check_eq  "no probe"                 "$(cat "$STUB_AX_LOG" 2>/dev/null)"  ""
check_eq  "no keystroke"             "$(cat "$STUB_KEY_LOG" 2>/dev/null)" ""
check_not "not recorded"             "$(cat "$AXCAP" 2>/dev/null)"        "Spotify"

# --- every value on the scale gets dispatched ------------------------------
# Nothing above exercises `manual: hide` on a running app, and no app pairs
# `close` with `slow`, so neither would be noticed going wrong there. Both did
# go wrong. With a bucket per value missing, `hide` fell through to the `quit`
# default. `slow` - which only says how a quit is AWAITED - was checked as
# though it were a bucket of its own, and outranked `close`. Either way the
# config asked for a gentler action and got the harshest one. The shipped
# config's Focusmate and Obsidian entries ride on the `hide` bucket, so test 13
# is what stands between them and being quit outright.
print -r -- "13. a hide-only app is hidden, not quit"
print -r -- 'defaults:
  manual: quit
  auto: quit
apps:
  Bear:          {manual: hide}
  Spark Desktop: {manual: close, slow: true}' > "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Bear|net.shinyfrog.bear
Spark Desktop|com.readdle.smartemail
Safari|com.apple.Safari
"
run --dry-run
check     "Bear is hidden"                 "$OUT" "Would HIDE (1):
  - Bear"
check_not "and never quit"                 "$OUT" "- Bear
  - Safari"
check     "the default app still quits"    "$OUT" "Would QUIT (1):
  - Safari"

print -r -- "14. slow modifies a quit, it does not create one"
check     "the close app still closes"     "$OUT" "Would CLOSE WINDOWS (1):
  - Spark Desktop"
check     "and is not slow-quit"           "$OUT" "Would SLOW-QUIT (0):"

# Codex P2: the cap was applied when the buckets were built, so an app already
# sorted into selective-close carried no memory of it. If the protected tab is
# gone by the time close_app_selectively re-checks, that function's "nothing
# worth keeping -> quit the app" branch fired and the idle job's CLOSE rung
# performed a quit.
print -r -- "15. --max-action close survives a protected tab vanishing mid-run"
cp "$REPO/tests/fixtures/app-lifecycle.yaml" "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Google Chrome|com.google.Chrome
"
export STUB_CHROME_CALLS="$WORK/chrome.calls"
export STUB_CHROME_TABS_2="1|Inbox (3) - Gmail
"
run --only "Google Chrome" --max-action close
check     "the quit is refused"            "$OUT" "capped at close"
check_not "and Chrome is not quit"         "$OUT" "Quitting Google Chrome"
unset STUB_CHROME_TABS_2 STUB_CHROME_CALLS

# The exit status is a contract with hide-idle-apps' escalate(), which gives an
# app its rung back on nonzero. main() used to end with `(( ${#slow_quit_set} >
# 0 )) && echo ...`, so the status reported whether the CONFIG listed a `slow:
# true` app - nothing to do with the run. That made the give-back a coin flip
# decided by one YAML line: with Spark Desktop present it was always 0 (a failed
# close still advanced to the quit rung), and without it always 1 (no app ever
# reached quit). test_hide_idle_apps.zsh's test 20 pins the give-back against a
# stub with a settable code, so only a check here can catch the real thing.
print -r -- "16. the exit status reports the run, not the config's shape"
export STUB_APP_LIST="Bear|net.shinyfrog.bear
"
# Earlier tests leave these set - window count at 0 (an app with no windows is
# closed by doing nothing, which would make the failure case below vacuous) and
# the AX return code at 1 (which would make the success cases fail). State that
# leaks between tests is exactly how a check stops testing what it claims to.
export STUB_WINDOW_COUNT=2 STUB_AX_RC=0
: > "$AXCAP"   # forget which apps were probed, so the AX path runs again
CONFIG_NO_SLOW="defaults:
  manual: quit
  auto: quit
apps:
  Bear: {manual: close}"
CONFIG_WITH_SLOW="$CONFIG_NO_SLOW
  Spark Desktop: {slow: true}"

print -r -- "$CONFIG_NO_SLOW" > "$ROOT/config/app-lifecycle.yaml"
run --only Bear
check "a clean close exits 0 with no slow app in the config" "$(( RC == 0 ))" "1"

print -r -- "$CONFIG_WITH_SLOW" > "$ROOT/config/app-lifecycle.yaml"
run --only Bear
check "and still exits 0 once a slow app is listed"          "$(( RC == 0 ))" "1"

# AX click fails, so it falls back to keystrokes; the stub answers those with
# nothing, which is not evidence the windows went away. Exported, because the
# stub reads it from the environment two processes down.
export STUB_AX_RC=1
run --only Bear --allow-focus-steal
check "a close that left windows behind exits non-zero"      "$(( RC != 0 ))" "1"
check "and says which app"                                   "$OUT" "Bear still has windows"

print -r -- "$CONFIG_NO_SLOW" > "$ROOT/config/app-lifecycle.yaml"
run --only Bear --allow-focus-steal
check "failure is reported without a slow app too"           "$(( RC != 0 ))" "1"
unset STUB_AX_RC

# The hide bucket is the one path that runs its action in a background job and
# then has to report it. `wait` with no arguments returns the status of the
# *shell's* last job bookkeeping, not the jobs', so a failed hide used to be
# indistinguishable from a clean run. Nothing else in this suite executes that
# loop - every other non-dry test lands in close or selective-close - so
# without this the PID collection and `local pid=""` are unexecuted code.
print -r -- "17. a failed hide is reported, not swallowed by bare `wait`"
export STUB_APP_LIST="Bear|net.shinyfrog.bear
"
print -r -- "defaults:
  manual: quit
  auto: quit
apps:
  Bear: {manual: hide}" > "$ROOT/config/app-lifecycle.yaml"

export STUB_HIDE_RC=0
run --only Bear
check     "the hide bucket is the one that ran"  "$OUT" "Hiding 1 apps in parallel"
check     "a hide that worked exits 0"           "$(( RC == 0 ))" "1"

export STUB_HIDE_RC=1
run --only Bear
check     "a hide that failed exits non-zero"    "$(( RC != 0 ))" "1"
unset STUB_HIDE_RC

# `minimise` sits beside `hide` on the scale and has the same failure shape: a
# gentle value that must not fall through to quit, run as a background job
# whose status has to be collected. Same two checks as 13 and 17, on its bucket.
print -r -- "17b. a minimise app has its windows minimised, not hidden or quit"
export STUB_APP_LIST="Bear|net.shinyfrog.bear
Safari|com.apple.Safari
"
print -r -- "defaults:
  manual: quit
  auto: quit
apps:
  Bear: {manual: minimise}" > "$ROOT/config/app-lifecycle.yaml"
run --dry-run
check     "Bear is minimised"                    "$OUT" "Would MINIMISE (1):
  - Bear"
check_not "and not hidden"                       "$OUT" "Would HIDE"
check_not "and never quit"                       "$OUT" "- Bear
  - Safari"
check     "the default app still quits"          "$OUT" "Would QUIT (1):
  - Safari"

export STUB_MINIMISE_RC=0
run --only Bear
check     "the minimise bucket is the one that ran" "$OUT" "Minimising 1 apps in parallel"
check     "a minimise that worked exits 0"          "$(( RC == 0 ))" "1"
export STUB_MINIMISE_RC=1
run --only Bear
check     "a minimise that failed exits non-zero"   "$(( RC != 0 ))" "1"
unset STUB_MINIMISE_RC
export STUB_APP_LIST="Bear|net.shinyfrog.bear
"

# The idle job has no minimise rung, so `auto: minimise` would have to mean
# either "hide" or "skip" - and the helper's rule is to reject, not guess.
print -r -- "17c. auto: minimise is rejected by name, not as a typo"
print -r -- "defaults:
  manual: quit
  auto: quit
apps:
  Bear: {auto: minimise}" > "$ROOT/config/app-lifecycle.yaml"
run --dry-run
check     "exits non-zero"                       "$(( RC != 0 ))" "1"
check     "says why"                             "$ERR" "auto: minimise is not supported"
check_not "acts on nothing"                      "$OUT" "Would QUIT"

# Codex, this round: with the run capped at close and the protected tab gone by
# the rescan, close_app_selectively called quit_app_capped, which refuses the
# quit and returns 0 - having closed nothing. escalate() reads 0 as "the close
# rung completed", keeps the `closed` phase it wrote before the call, and
# quit_after later quits an app whose windows are still open. A hidden app owns
# no onscreen window, so nothing ever drops it back a rung to self-heal.
#
# Test 15 asserted only that Chrome was not quit, which the false success also
# satisfies. The rung now does its actual job - close the windows - and reports
# whether that worked.
print -r -- "18. a capped selective-close closes, rather than reporting a refusal as success"
cp "$REPO/tests/fixtures/app-lifecycle.yaml" "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Google Chrome|com.google.Chrome|707
"
export STUB_CHROME_CALLS="$WORK/chrome.calls"
export STUB_CHROME_TABS_2="1|Inbox (3) - Gmail
"
export STUB_WINDOW_COUNT=2 STUB_AX_RC=0 STUB_AX_LOG="$WORK/ax18.log"
: > "$AXCAP"

run --only "Google Chrome" --max-action close
check     "it closes instead of refusing"        "$OUT" "closing its windows instead"
check_not "and still never quits"                "$OUT" "Quitting Google Chrome"
check     "a close that worked exits 0"          "$(( RC == 0 ))" "1"
# This branch reaches close_app_windows from inside close_app_selectively, which
# is a different call site from the close rung in main() - and it was the one
# left handing over a bare name after the buckets started carrying entries. The
# name still "worked" (it fell back to name addressing), so only an assertion
# about the address catches it.
check     "the capped close addresses Chrome by id" "$(cat "$STUB_AX_LOG" 2>/dev/null)" "unix id is 707"
check_not "not by its name"                         "$(cat "$STUB_AX_LOG" 2>/dev/null)" 'process "Google Chrome"'
unset STUB_AX_LOG

# Same path, but the close genuinely fails: AX click errors, the keystroke
# fallback tells us nothing, so the windows are still there.
export STUB_AX_RC=1
run --only "Google Chrome" --max-action close --allow-focus-steal
check     "a close that failed exits non-zero"   "$(( RC != 0 ))" "1"
unset STUB_AX_RC STUB_CHROME_TABS_2 STUB_CHROME_CALLS

# The two callers want the same failure reported two different ways. The idle
# job passes --only and reads the status - that is the give-back signal, so it
# must survive. A bare run is the macOS Shortcut, where "Run Shell Script"
# turns any nonzero status into an error dialog, which is far too loud for one
# app keeping a window. Notify there and exit clean.
print -r -- "19. a manual run notifies; only the idle job's --only run exits non-zero"
export STUB_APP_LIST="Bear|net.shinyfrog.bear
"
export STUB_NOTIFY_LOG="$WORK/notify.log"
# AX fails, keystrokes prove nothing, and the manual run's hide fallback fails too
export STUB_WINDOW_COUNT=2 STUB_AX_RC=1 STUB_HIDE_RC=1
: > "$AXCAP"
print -r -- "defaults:
  manual: quit
  auto: quit
apps:
  Bear: {manual: close}" > "$ROOT/config/app-lifecycle.yaml"

run
check     "a bare run exits 0 despite the failure" "$(( RC == 0 ))" "1"
check     "and posts a notification"               "$(cat "$STUB_NOTIFY_LOG")" "display notification"
check     "naming the rung and the app"            "$(cat "$STUB_NOTIFY_LOG")" "close: Bear"
check     "while still saying so on stdout"        "$OUT" "Failed actions: close: Bear"

run --only Bear --allow-focus-steal
check     "the idle job's run still exits non-zero" "$(( RC != 0 ))" "1"
check_not "and does not notify"                     "$(cat "$STUB_NOTIFY_LOG")" "display notification"
unset STUB_AX_RC STUB_HIDE_RC STUB_NOTIFY_LOG

# --- defaults.manual reaches apps the config never names -------------------
# Test 6 pins the `quit` default, which is also what an unlisted app got when
# the dispatch ignored defaults.manual entirely - so it cannot tell the two
# apart. These two configs can: under them, quitting Safari is the bug.
print -r -- "20. an unlisted app takes whatever defaults.manual says"
export STUB_APP_LIST="Ghostty|com.mitchellh.ghostty
Safari|com.apple.Safari
"
print -r -- "defaults:"$'\n'"  manual: close"$'\n'"apps:"$'\n'"  Ghostty: {manual: skip}" \
    > "$ROOT/config/app-lifecycle.yaml"
run --dry-run
check     "a close default closes it"      "$OUT" "Would CLOSE WINDOWS (1):
  - Safari"
check     "and quits nothing"              "$OUT" "Would QUIT (0):"
check     "a named app keeps its own value" "$OUT" "Would SKIP (no-touch):
  - Ghostty"

# The mirror of the bug above, and the one the first fix introduced. Only the
# skip/hide/close apps get their own bucket, so a listed app whose `manual:` is
# an explicit `quit` reaches the same fallback an unlisted app does - and reading
# defaults.manual there unconditionally let a gentler default overrule it.
print -r -- "defaults:"$'\n'"  manual: close"$'\n'"apps:"$'\n'"  Safari: {manual: quit}" \
    > "$ROOT/config/app-lifecycle.yaml"
run --dry-run
check     "an explicit quit outranks a gentler default" "$OUT" "Would QUIT (1):
  - Safari"
check     "and is not downgraded to close"              "$OUT" "Would CLOSE WINDOWS (1):
  - Ghostty"

print -r -- "defaults:"$'\n'"  manual: skip"$'\n'"protect_windows:"$'\n'"  - Google Meet" \
    > "$ROOT/config/app-lifecycle.yaml"
run --dry-run
check     "a skip default touches nothing" "$OUT" "Would QUIT (0):"
check     "not even to close"              "$OUT" "Would CLOSE WINDOWS (0):"
check     "both apps are skipped"          "$OUT" "Would SKIP (no-touch):
  - Ghostty
  - Safari"

# Test 18 covers the branch taken when NO window is worth keeping, which returns
# before pass 2 ever runs - so the ID-close itself went unchecked. It ended with a
# bare `|| true` and returned 0 whatever happened. The idle caller reads 0 as "the
# close rung completed" and keeps the `closed` phase it wrote before the call, so a
# window that never closed is quit by quit_after instead of being retried.
print -r -- "21. pass 2 reports whether the targeted windows actually closed"
cp "$REPO/tests/fixtures/app-lifecycle.yaml" "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Google Chrome|com.google.Chrome
"
export STUB_CHROME_CALLS="$WORK/chrome.calls"
# Both windows are still there at the rescan, so pass 2 runs for real: window 2 is
# protected, window 1 is the target. Test 15 drops the protected tab instead, which
# is why it lands in the other branch.
export STUB_CHROME_TABS_2="1|Inbox (3) - Gmail
2|Google Meet - standup
"
export STUB_CHROME_TABS_3="2|Google Meet - standup
"
run --only "Google Chrome" --max-action close
check     "a closed target exits 0"            "$(( RC == 0 ))" "1"
check_not "and the protected window survives"  "$OUT" "Quitting Google Chrome"

# Same path, target still open on the verification read.
export STUB_CHROME_TABS_3="$STUB_CHROME_TABS_2"
run --only "Google Chrome" --max-action close
check     "a target left open exits non-zero"  "$(( RC != 0 ))" "1"
unset STUB_CHROME_TABS_2 STUB_CHROME_TABS_3 STUB_CHROME_CALLS

# --- 22. two processes sharing a name get their own action -----------------
# Every Safari web app runs the one shared `Web App` binary, so they all report
# that same process NAME. The bundle id is the only thing that says which web
# app a process IS, and the unix id is the only thing that can address one of
# them. Before this, the buckets held names: Focusmate was correctly recognised
# and put in the minimise bucket, and then the quit aimed at the OTHER web app -
# same name - killed it anyway.
print -r -- "22. two same-named processes each get their own action"
cat > "$ROOT/config/app-lifecycle.yaml" <<'YAML'
defaults:
  manual: quit
apps:
  Focusmate (Safari):  {manual: minimise}
YAML
# The registry is what maps a config name onto a bundle id; without it the
# `Web App` process name matches nothing and both would take the default.
print -r -- "Focusmate (Safari)|com.apple.Safari.WebApp.FOCUS|/x/Focusmate.app" \
    > "$ROOT/config/safari_web_apps.local"
export STUB_APP_LIST="Web App|com.apple.Safari.WebApp.ARTIFACTS|501
Web App|com.apple.Safari.WebApp.FOCUS|502
"
run --dry-run
check "the unlisted web app is still quit"   "$OUT" "Would QUIT (1)"
check "the configured one is minimised"      "$OUT" "Would MINIMISE (1)"

# The classification above can be right while the action still lands on the
# wrong process, which is exactly what happened: both are named `Web App`.
export STUB_QUIT_LOG="$WORK/quit.log" STUB_MINIMISE_LOG="$WORK/minimise.log"
run
check     "the minimise addresses the configured process"  "$(cat "$STUB_MINIMISE_LOG" 2>/dev/null)" "unix id is 502"
check_not "and never the other one"                        "$(cat "$STUB_MINIMISE_LOG" 2>/dev/null)" "unix id is 501"
check     "the quit names the unlisted app's bundle id"    "$(cat "$STUB_QUIT_LOG" 2>/dev/null)"     "WebApp.ARTIFACTS"
check_not "and never the configured app's"                 "$(cat "$STUB_QUIT_LOG" 2>/dev/null)"     "WebApp.FOCUS"
check_not "and never addresses an app by the shared name"  "$(cat "$STUB_QUIT_LOG" 2>/dev/null)"     'application "Web App"'
unset STUB_QUIT_LOG STUB_MINIMISE_LOG
rm -f "$ROOT/config/safari_web_apps.local"

# --- 23. the inventory query must not store its whose-result ---------------
# Not reachable through the stub: the aliasing lives inside System Events, which
# the stub replaces, so no canned app list can reproduce it. Measured 2026-09-16
# against `lsappinfo` - reading a property per element off a STORED whose-result
# returns the FIRST same-named process every time, for `process` and for
# `application process`, by element and by index. Pinned at the source, which is
# the only place the property can be checked without a window server. Inline
# iteration avoids the aliasing but re-runs the whose-filter per property read,
# which took minutes with ~1300 processes (2026-09-23), so the bulk form it is.
# The reads are unfiltered since 2026-12-13: a `whose background only is false`
# filter cost ~0.3 s per read, and filtering the bulk lists by index gives the
# same list (checked live against the filtered form).
print -r -- "23. the inventory reads every property in bulk"
INVENTORY=$(sed -n '/^get_running_apps()/,/^}/p' "$REPO/custom_bins/clear-mac-apps")
check_not "no stored process list"   "$INVENTORY" "set procList to"
check_not "no per-element iteration" "$INVENTORY" "repeat with proc in"
check     "names read in bulk"       "$INVENTORY" "set nm to name of every process"
check     "background-only read in bulk" "$INVENTORY" "set bg to background only of every process"
check     "and the unix id is kept"  "$INVENTORY" "set ids to unix id of every process"
check     "ids re-read after"        "$INVENTORY" "set ids2 to unix id of every process"
check     "and misalignment fails by identity" "$INVENTORY" "if ids is not ids2 then error"
check     "an agent is checked by unix id around its count" "$INVENTORY" "if winCount > 0 and unix id of p is (item i of ids) then"

print -r -- "23b. a failed inventory is retried, and still fails closed"
cp "$REPO/tests/fixtures/app-lifecycle.yaml" "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Safari|com.apple.Safari|105
"
export STUB_INVENTORY_CALLS="$WORK/inventory.calls" STUB_INVENTORY_FAILS=2
: > "$STUB_INVENTORY_CALLS"
run --dry-run
check     "two failures then a success still runs" "$OUT" "Would QUIT (1):"
check_eq  "after exactly three reads"  "$(cat "$STUB_INVENTORY_CALLS")" "xxx"
: > "$STUB_INVENTORY_CALLS"
export STUB_INVENTORY_FAILS=3
export STUB_QUIT_LOG="$WORK/quit23b.log"
: > "$STUB_QUIT_LOG"
run --only Safari
check     "three failures do nothing"   "$ERR" "could not enumerate running applications"
check     "and the idle job is told so" "$(( RC != 0 ))" "1"
check_eq  "nothing is quit"             "$(cat "$STUB_QUIT_LOG")" ""
unset STUB_INVENTORY_CALLS STUB_INVENTORY_FAILS STUB_QUIT_LOG

# --- 24. a delimiter inside a process name cannot redirect an action -------
# The inventory is pipe-separated and entries are tab-joined, so either
# character inside a process NAME shifts a fragment of that name into the
# bundle-id field. That was harmless while actions were addressed by name - the
# bogus address simply matched nothing. It stopped being harmless once quit
# started addressing an app by bundle id: a name whose tail happens to equal
# another running app's bundle id sends the quit to THAT app, even one the
# config independently marks `skip`. Malformed records are dropped instead.
print -r -- "23c. a protected window title, read in one batch, spares a non-Chrome app"
cp "$REPO/tests/fixtures/app-lifecycle.yaml" "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Safari|com.apple.Safari|105
Arc|company.thebrowser.Browser|106
"
TAB=$'\t'
export STUB_WINDOW_TITLES="105${TAB}Google Meet - standup
106${TAB}Inbox
"
run --dry-run
check     "the app showing a protected title is spared" "$OUT" "Would SELECTIVE-CLOSE"
check     "and it is the right one"                     "${OUT#*SELECTIVE-CLOSE}" "- Safari"
check     "the other app still quits"                   "$OUT" "Would QUIT (1):
  - Arc"
unset STUB_WINDOW_TITLES

print -r -- "23d. parallel closes record every click-proof app, and hide them all"
cp "$REPO/tests/fixtures/app-lifecycle.yaml" "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Bear|net.shinyfrog.bear|102
Spotify|com.spotify.client|103
"
rm -f "$AXCAP"
export STUB_WINDOW_COUNT=2 STUB_AX_RC=1
run
check     "Bear is recorded"           "$(cat "$AXCAP" 2>/dev/null)" "Bear"
check     "and so is Spotify"        "$(cat "$AXCAP" 2>/dev/null)" "Spotify"
check     "both are hidden instead"    "$OUT" "Spotify: windows cannot be closed without taking focus - hiding it instead"
check_eq  "a clean run"                "$RC" "0"
unset STUB_AX_RC
rm -f "$AXCAP"

print -r -- "24. a delimiter in a process name cannot redirect a quit"
cat > "$ROOT/config/app-lifecycle.yaml" <<'YAML'
defaults:
  manual: quit
apps:
  Victim App:  {manual: skip}
YAML
# Line 1 hides the victim's bundle id after a TAB; line 2 after a PIPE. Line 3
# is the victim itself, running and configured skip, so a quit reaching it is
# unambiguously wrong rather than merely untidy.
# TAB via a variable: `$'\t'` inside double quotes is literal text, not a tab,
# and a fixture that only LOOKS malformed would pass against the broken code.
TAB=$'\t'
export STUB_APP_LIST="Bad${TAB}com.victim.app|com.evil.one|601
Bad|com.victim.app|com.evil.two|602
Victim App|com.victim.app|603
"
run --dry-run
check     "both malformed records are reported" "$ERR" "unreadable process record"
check     "and neither is acted on"             "$OUT" "Would QUIT (0)"
check     "the victim is still skipped"         "$OUT" "Victim App"

export STUB_QUIT_LOG="$WORK/quit24.log"
run
check_not "no quit is addressed at the skipped app" "$(cat "$STUB_QUIT_LOG" 2>/dev/null)" "com.victim.app"
check_not "nor at either malformed record's id"     "$(cat "$STUB_QUIT_LOG" 2>/dev/null)" "com.evil"
unset STUB_QUIT_LOG

# --- a broken config stops us dead -----------------------------------------
# The default action here is "quit", so a config we cannot read must abort
# rather than fall back to defaults and quit everything.
print -r -- "8. an unreadable config aborts instead of guessing"
print -r -- "defaults:"$'\n'"  close_after: abc" > "$ROOT/config/app-lifecycle.yaml"
run --dry-run
check     "exits non-zero"                 "$(( RC != 0 ))" "1"
check     "names the offending key"        "$ERR" "close_after"
check_not "acts on nothing"                "$OUT" "Would QUIT"

print -r -- "25. the config file is easy to find"
check_eq "--config prints the config path" "$("$CMA" --config)" "$ROOT/config/app-lifecycle.yaml"
check    "--help opens with the config path" "$("$CMA" --help | head -1)" "$ROOT/config/app-lifecycle.yaml"
check_eq "--edit opens it in \$EDITOR" "$(VISUAL= EDITOR=echo "$CMA" --edit)" "$ROOT/config/app-lifecycle.yaml"

print -r -- "26. menu-bar agents the config names gently are reached, others never"
# ScreenZen and Cold Turkey are LSUIElement-style agents: System Events lists
# them as background only, so the main inventory never sees them.
print -r -- 'defaults:
  manual: quit
apps:
  ScreenZen: {manual: close}
  NordVPN:   {manual: hide}
  Ghostty:   {manual: quit}
  Lettera:   {manual: skip}' > "$ROOT/config/app-lifecycle.yaml"
export STUB_APP_LIST="Ghostty|com.mitchellh.ghostty|101
"
export STUB_AGENT_LIST="ScreenZen|com.scottharvey.screenzenapp.ios|701
"
export STUB_AGENT_LOG="$WORK/agent26.log"
: > "$STUB_AGENT_LOG"
run --dry-run
AGENT_Q="$(cat "$STUB_AGENT_LOG")"
check     "the agent pass asks about ScreenZen"          "$AGENT_Q" "ScreenZen"
check     "and about a hide-listed agent"                "$AGENT_Q" "NordVPN"
check_not "never about a quit-listed app"                "$AGENT_Q" "Ghostty"
check_not "nor a skipped one"                            "$AGENT_Q" "Lettera"
check     "ScreenZen lands in the close bucket"          "$OUT" "Would CLOSE WINDOWS (1):"
check     "by name"                                      "$OUT" "ScreenZen"
check     "Ghostty is still quit"                        "$OUT" "Would QUIT (1):"
# A failed agent count cannot fail the inventory: each count sits in its own
# `try` inside the one script, pinned at the source because the stub replaces
# System Events and cannot make one agent's count fail on its own.
AGENT_TRY=$(sed -n '/^get_running_apps()/,/^}/p' "$REPO/custom_bins/clear-mac-apps")
check     "each agent count is inside a try"             "${AGENT_TRY#*else if agentNames contains}" "try
                    set p to process i"
# A name containing a quote reaches the script as an argument, so it neither
# breaks the script nor gets dropped from the question.
print -r -- 'defaults:
  manual: quit
apps:
  Odd "Agent": {manual: close}' > "$ROOT/config/app-lifecycle.yaml"
: > "$STUB_AGENT_LOG"
run --dry-run
check_eq  "a quoted name still runs"                     "$RC" "0"
check     "and is asked about, quote and all"           "$(cat "$STUB_AGENT_LOG")" 'Odd "Agent"'
unset STUB_AGENT_LIST STUB_AGENT_LOG

print -r -- "22. every AppleScript the suite sent compiles"
if command -v osacompile >/dev/null 2>&1; then
    check_eq "no compile errors" "$(cat "$STUB_COMPILE_ERR" 2>/dev/null)" ""
else
    print -r -- "  skip no osacompile on this platform"
fi

print -r -- ""
print -r -- "PASS=$PASS FAIL=$FAIL"
(( FAIL == 0 )) || exit 1
