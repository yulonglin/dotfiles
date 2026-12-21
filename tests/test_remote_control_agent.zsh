#!/usr/bin/env zsh
# Tests custom_bins/claude-rc-serve and scripts/cleanup/setup_remote_control.sh
# with a fake claude, a stub launchctl and a temporary HOME, so nothing here
# starts a real Remote Control server or touches a live launchd job.
# Run: zsh tests/test_remote_control_agent.zsh
emulate -L zsh
setopt no_unset no_bg_nice

[[ $OSTYPE == darwin* ]] || { print "skip - macOS-only"; exit 77 }

ROOT=${0:A:h:h}
SERVE=$ROOT/custom_bins/claude-rc-serve
SETUP=$ROOT/scripts/cleanup/setup_remote_control.sh
WORK=$(mktemp -d "${TMPDIR:-/tmp}/rc-agent-test.XXXXXX")
trap '/bin/rm -rf "$WORK"' EXIT
PASS=0 FAIL=0
ok()  { (( PASS++ )); print "ok   - $1" }
bad() { (( FAIL++ )); print -u2 "FAIL - $1" }
check() { if eval "$2"; then ok "$1"; else bad "$1"; fi }

# Fake claude: `auth status` prints $FAKE_STATUS; anything else records its
# argv and cwd, which is what exec hands over.
FAKE=$WORK/claude
cat > $FAKE <<'EOF'
#!/bin/zsh
if [[ $1 == auth ]]; then cat "$FAKE_STATUS"; exit 0; fi
print -r -- "argv=$* cwd=$PWD key=${ANTHROPIC_API_KEY:-unset} oauth=${CLAUDE_CODE_OAUTH_TOKEN:-unset}" > "$FAKE_OUT"
EOF
chmod +x $FAKE
mkdir -p $WORK/serve $WORK/managed
export FAKE_OUT=$WORK/out FAKE_STATUS=$WORK/status
print '{"loggedIn": true, "orgName": "Personal Org"}' > $FAKE_STATUS
run_serve() { env RC_CLAUDE_BIN=$FAKE RC_DIR=$WORK/serve RC_MANAGED_DIR=$WORK/managed "$@" $SERVE > $WORK/log 2>&1 }

# 1. Happy path, no proxy configured: exec with the right args, cwd and env.
run_serve ANTHROPIC_API_KEY=sk-test CLAUDE_CODE_OAUTH_TOKEN=tok-test RC_PROXY=none; rc=$?
check "serve execs claude (rc=$rc)" '(( rc == 0 ))'
check "remote-control same-dir" '[[ $(<$FAKE_OUT) == "argv=remote-control --spawn same-dir cwd=$WORK/serve key=unset oauth=unset" ]]'
check "logs the org, not a token" 'grep -q "as Personal Org" $WORK/log'

# 2. Proxy configured but closed: bounded wait, then 75 for launchd to retry.
rm -f $FAKE_OUT
port=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')
SECONDS=0
run_serve RC_PROXY=127.0.0.1:$port RC_WAIT_SECS=2; rc=$?
check "closed proxy exits 75 (rc=$rc)" '(( rc == 75 ))'
check "closed proxy wait is bounded (${SECONDS}s)" '(( SECONDS < 10 ))'
check "closed proxy never execs" '[[ ! -e $FAKE_OUT ]]'

# 3. Proxy read from a managed drop-in, and listening: exec goes ahead.
python3 -c '
import socket,sys,time
s=socket.socket();s.bind(("127.0.0.1",0));s.listen(5)
open(sys.argv[1],"w").write(str(s.getsockname()[1]))
time.sleep(15)' $WORK/port &
lpid=$!
for i in {1..50}; do [[ -s $WORK/port ]] && break; sleep 0.1; done
print "{\"env\": {\"HTTPS_PROXY\": \"http://127.0.0.1:$(<$WORK/port)\"}}" > $WORK/managed/50-model-router.json
run_serve RC_WAIT_SECS=5; rc=$?
kill $lpid 2>/dev/null
check "open proxy from drop-in lets it exec (rc=$rc)" '(( rc == 0 )) && [[ -e $FAKE_OUT ]]'
rm -f $WORK/managed/*.json

# 4. Logged out: 75, no exec.
rm -f $FAKE_OUT
print '{"loggedIn": false}' > $FAKE_STATUS
run_serve RC_PROXY=none; rc=$?
check "logged out exits 75 (rc=$rc)" '(( rc == 75 )) && [[ ! -e $FAKE_OUT ]]'

# 5. Setup script with a stub launchctl in a temporary HOME.
STUB=$WORK/launchctl
# Stateful stub: bootstrap loads, bootout unloads (unless STUB_STUCK is set),
# print succeeds only while loaded, and bootstrap fails when STUB_FAIL_BOOT is set.
cat > $STUB <<'EOF'
#!/bin/sh
echo "$*" >> "$STUB_LOG"
case $1 in
  print) [ -e "$STUB_STATE" ] ;;
  bootstrap) [ -n "${STUB_FAIL_BOOT:-}" ] && exit 5; touch "$STUB_STATE" ;;
  bootout) [ -n "${STUB_STUCK:-}" ] || rm -f "$STUB_STATE" ;;
esac
EOF
chmod +x $STUB
export STUB_STATE=$WORK/loaded
export STUB_LOG=$WORK/launchctl.log
H=$WORK/home; mkdir -p $H
LABEL=com.user.remote-control-test
PL=$H/Library/LaunchAgents/$LABEL.plist
env HOME=$H RC_LABEL=$LABEL RC_LAUNCHCTL=$STUB RC_ALLOW_WORKTREE=1 $SETUP > /dev/null; rc=$?
check "setup installs (rc=$rc)" '(( rc == 0 )) && [[ -f $PL ]]'
check "plist lints" '/usr/bin/plutil -lint -s $PL'
check "plist runs claude-rc-serve" '[[ $(/usr/bin/plutil -extract ProgramArguments.0 raw -o - $PL) == $SERVE ]]'
check "plist KeepAlive + RunAtLoad" '[[ $(/usr/bin/plutil -extract KeepAlive raw -o - $PL) == true && $(/usr/bin/plutil -extract RunAtLoad raw -o - $PL) == true ]]'
check "setup bootstraps gui domain" 'grep -q "^bootstrap gui/$(id -u) $PL" $STUB_LOG'

if [[ $ROOT == */worktrees/* ]]; then
    env HOME=$H RC_LABEL=$LABEL RC_LAUNCHCTL=$STUB $SETUP > /dev/null 2>&1; rc=$?
    check "setup refuses a worktree copy (rc=$rc)" '(( rc == 1 ))'
fi

# A failed FIRST install must leave no plist for RunAtLoad to start at login.
H2=$WORK/home2; mkdir -p $H2
PL2=$H2/Library/LaunchAgents/$LABEL.plist
mv $STUB_STATE $WORK/loaded.saved
env HOME=$H2 RC_LABEL=$LABEL RC_LAUNCHCTL=$STUB RC_ALLOW_WORKTREE=1 STUB_FAIL_BOOT=1 $SETUP > /dev/null 2>&1; rc=$?
check "failed first install exits 1 and leaves no plist (rc=$rc)" '(( rc == 1 )) && [[ ! -e $PL2 ]]'
mv $WORK/loaded.saved $STUB_STATE

# A redeploy with an identical plist while loaded must not restart the server.
: > $STUB_LOG
env HOME=$H RC_LABEL=$LABEL RC_LAUNCHCTL=$STUB RC_ALLOW_WORKTREE=1 $SETUP > $WORK/redeploy 2>&1; rc=$?
check "unchanged redeploy is a no-op (rc=$rc)" '(( rc == 0 )) && ! grep -q bootout $STUB_LOG && grep -q unchanged $WORK/redeploy'

# A failed bootstrap restores the previous agent and reports failure.
print '<!-- old -->' >> $PL
: > $STUB_LOG
env HOME=$H RC_LABEL=$LABEL RC_LAUNCHCTL=$STUB RC_ALLOW_WORKTREE=1 STUB_FAIL_BOOT=1 $SETUP > /dev/null 2>&1; rc=$?
check "failed bootstrap exits non-zero (rc=$rc)" '(( rc == 1 ))'
check "failed bootstrap restores the previous plist" 'grep -q "<!-- old -->" $PL'

# Rollback must not start a previous agent that was not running.
rm -f $STUB_STATE; : > $STUB_LOG
env HOME=$H RC_LABEL=$LABEL RC_LAUNCHCTL=$STUB RC_ALLOW_WORKTREE=1 STUB_FAIL_BOOT=1 $SETUP > /dev/null 2>&1; rc=$?
check "rollback of a stopped agent bootstraps once only (rc=$rc)" '(( rc == 1 )) && (( $(grep -c ^bootstrap $STUB_LOG) == 1 )) && grep -q "<!-- old -->" $PL'
touch $STUB_STATE

# Uninstall must not delete the plist while launchd still has the job.
env HOME=$H RC_LABEL=$LABEL RC_LAUNCHCTL=$STUB STUB_STUCK=1 $SETUP --uninstall > /dev/null 2>&1; rc=$?
check "stuck job: uninstall fails (rc=$rc)" '(( rc == 1 ))'
check "stuck job: plist kept" '[[ -f $PL ]]'

env HOME=$H RC_LABEL=$LABEL RC_LAUNCHCTL=$STUB $SETUP --uninstall > /dev/null; rc=$?
check "uninstall removes plist (rc=$rc)" '(( rc == 0 )) && [[ ! -e $PL ]]'
check "uninstall boots out" 'grep -q "^bootout gui/$(id -u)/$LABEL" $STUB_LOG'
check "uninstall leaves it unloaded" '[[ ! -e $STUB_STATE ]]'

print "\n$PASS passed, $FAIL failed"
(( FAIL == 0 ))
