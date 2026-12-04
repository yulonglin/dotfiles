#!/usr/bin/env zsh
# Tests for the `codex` function in config/aliases/claude.sh.
#
# A Codex started from inside Claude Code inherits CLAUDECODE and
# CLAUDE_CODE_ENTRYPOINT, passes them to plugin hooks, and security-guidance's
# Stop hook then prints a `metrics` field that Codex rejects with "hook returned
# invalid stop hook JSON output". The function strips both markers.
#
# Part 1 is hermetic: a fake `codex` on PATH reports what it received.
# Part 2 runs the real security-guidance Stop hook the way Codex does
# (PLUGIN_ROOT and CLAUDE_PLUGIN_ROOT added to the inherited environment) and
# checks stdout against Codex's Stop output schema. It is skipped when the
# plugin is not in the Codex plugin cache.

emulate -L zsh
setopt null_glob

SCRIPT_DIR=${0:A:h}
REPO=${SCRIPT_DIR:h}

pass=0
fail=0
skip=0
ok()   { print "  ok   $1"; (( pass += 1 )) }
bad()  { print "  FAIL $1\n     $2"; (( fail += 1 )) }
skp()  { print "  skip $1"; (( skip += 1 )) }

tmp=$(mktemp -d "${TMPDIR:-/tmp}/codex-env-scrub.XXXXXX")
trap 'rm -rf "$tmp"' EXIT

# Run "$@" in a clean zsh that has sourced the alias file, so `codex` is the
# function under test and PATH starts with $tmp/bin.
run_with_function() {
  CONFIG_DIR="$REPO/config" PATH="$tmp/bin:$PATH" zsh -f -c '
    source "$CONFIG_DIR/aliases/claude.sh" >/dev/null 2>&1
    "$@"' zsh "$@"
}

# --- Part 1: the function strips the markers and passes the rest -----------
print "codex function"
mkdir -p "$tmp/bin"
cat > "$tmp/bin/codex" <<'EOF'
#!/bin/sh
echo "CLAUDECODE=${CLAUDECODE-unset}"
echo "CLAUDE_CODE_ENTRYPOINT=${CLAUDE_CODE_ENTRYPOINT-unset}"
echo "KEEP=${KEEP-unset}"
for a in "$@"; do echo "arg=$a"; done
EOF
chmod +x "$tmp/bin/codex"

out=$(CLAUDECODE=1 CLAUDE_CODE_ENTRYPOINT=cli KEEP=yes run_with_function codex exec "two words")
[[ $out == *"CLAUDECODE=unset"* ]] && ok "CLAUDECODE removed" || bad "CLAUDECODE removed" "$out"
[[ $out == *"CLAUDE_CODE_ENTRYPOINT=unset"* ]] && ok "CLAUDE_CODE_ENTRYPOINT removed" || bad "CLAUDE_CODE_ENTRYPOINT removed" "$out"
[[ $out == *"KEEP=yes"* ]] && ok "other variables kept" || bad "other variables kept" "$out"
[[ $out == *$'arg=exec\narg=two words'* ]] && ok "arguments passed unchanged" || bad "arguments passed unchanged" "$out"

kind=$(run_with_function whence -w codex)
[[ $kind == "codex: function" ]] && ok "codex is a shell function" || bad "codex is a shell function" "$kind"

# --- Part 2: the real Stop hook output is valid for Codex -------------------
print "security-guidance Stop hook under Codex"

# Codex 0.172.0 StopCommandOutputWire (codex-rs/hooks/src/schema.rs): one JSON
# object, deny_unknown_fields, decision only "block". Empty stdout is accepted.
validate_stop() {
  python3 -c '
import json, sys
raw = sys.stdin.read().strip()
if not raw:
    sys.exit(0)
try:
    obj = json.loads(raw)
except ValueError as e:
    sys.exit(f"not one JSON value: {e}: {raw[:200]}")
if not isinstance(obj, dict):
    sys.exit("not an object")
allowed = {"continue", "stopReason", "suppressOutput", "systemMessage", "decision", "reason"}
extra = set(obj) - allowed
if extra:
    sys.exit(f"unknown fields {sorted(extra)}")
if "decision" in obj and obj["decision"] != "block":
    sys.exit("decision must be block")
'
}

sg_root=""
for d in "${CODEX_HOME:-$HOME/.codex}"/plugins/cache/claude-plugins-official/security-guidance/*(/On); do
  [[ -f $d/hooks/security_reminder_hook.py ]] && { sg_root=$d; break; }
done

if [[ -z $sg_root ]]; then
  skp "security-guidance not in the Codex plugin cache"
else
  # The fake codex plays Codex: it runs the plugin's Stop command with the
  # environment it was started with plus the plugin variables Codex adds
  # (codex-rs/hooks/src/engine/discovery.rs).
  cat > "$tmp/bin/codex" <<EOF
#!/bin/sh
cd "$tmp/work" || exit 1
echo '{"session_id":"s","turn_id":"t","cwd":"$tmp/work","hook_event_name":"Stop","model":"m","permission_mode":"default","stop_hook_active":false,"last_assistant_message":"done"}' |
  PLUGIN_ROOT="$sg_root" CLAUDE_PLUGIN_ROOT="$sg_root" \\
  PLUGIN_DATA="$tmp/data" CLAUDE_PLUGIN_DATA="$tmp/data" \\
  SECURITY_WARNINGS_STATE_DIR="$tmp/state" \\
  bash "$sg_root/hooks/sg-python.sh" "$sg_root/hooks/security_reminder_hook.py"
EOF
  chmod +x "$tmp/bin/codex"
  mkdir -p "$tmp/work" "$tmp/data" "$tmp/state"

  # Control: without the function the markers reach the hook and Codex
  # would reject its output. If this stops failing, the plugin changed.
  raw=$(CLAUDECODE=1 CLAUDE_CODE_ENTRYPOINT=cli PATH="$tmp/bin:$PATH" codex 2>/dev/null)
  if err=$(print -r -- "$raw" | validate_stop 2>&1); then
    print "  note control output is now valid without the function: $raw"
  else
    ok "control: inherited markers give invalid output ($err)"
  fi

  out=$(CLAUDECODE=1 CLAUDE_CODE_ENTRYPOINT=cli run_with_function codex 2>/dev/null)
  if err=$(print -r -- "$out" | validate_stop 2>&1); then
    ok "through the function the output is valid ($out)"
  else
    bad "through the function the output is valid" "$err"
  fi
fi

print "\n$pass passed, $fail failed, $skip skipped"
(( fail == 0 ))
