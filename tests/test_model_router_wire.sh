#!/usr/bin/env bash
# Pins the two-phase wiring in custom_bins/model-router-wire.
#
# The gateway keys live in a root-owned managed drop-in, so `apply` cannot
# install them itself. It stages the file, prints the sudo line, and only
# strips the keys from the user settings file once the managed copy matches
# the staged one -- otherwise every session between the two steps would run
# without the gateway. Everything here runs against temp paths with a stub
# bootstrap, so no router, no sudo and no live settings file are touched.
# The token in the fixture is synthetic; never paste a live one here.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WIRE="$REPO_ROOT/custom_bins/model-router-wire"
# Under the repo's gitignored tmp/, not $TMPDIR: the Claude Code sandbox refuses
# to execute a script written under /var/folders, and the stub bootstrap must run.
mkdir -p "$REPO_ROOT/tmp"
WORK="$(mktemp -d "$REPO_ROOT/tmp/wire-test.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

fail() { echo "FAIL: $*" >&2; exit 1; }
has_key() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if sys.argv[2] in d.get("env",{}) else 1)' "$1" "$2"; }
has_top() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if sys.argv[2] in d else 1)' "$1" "$2"; }

cat >"$WORK/bootstrap.sh" <<'EOF'
#!/usr/bin/env bash
case "${1:-}" in
  doctor) echo '{"base_url":"http://127.0.0.1:8787/t/0123456789abcdef0123456789abcdef","version":"test","checks":[{"name":"router","ok":true}]}' ;;
  settings) if [ "${CA_UNTRUSTED:-}" = 1 ]; then echo '{"canApply":false,"needed":true,"untrusted":true,"reason":"untrusted"}'; else echo '{"canApply":true,"needed":true,"wiring":"none"}'; fi ;;
  *) exit 0 ;;
esac
EOF
chmod +x "$WORK/bootstrap.sh"
mkdir -p "$WORK/agents"
# The pre-migration shape: the user file carries the gateway keys and picker rows.
cat >"$WORK/settings.json" <<'EOF'
{"env":{"ANTHROPIC_BASE_URL":"http://127.0.0.1:8787/t/0123456789abcdef0123456789abcdef","_CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL":"1","ENABLE_TOOL_SEARCH":"1","TMPDIR":"/tmp/claude"},"modelPicker":{"options":[{"model":"old","label":"Old"}]},"statusLine":{},"hooks":{},"permissions":{}}
EOF

# The two-phase sequence below is pinned on the base-url wiring (the one that
# carries the token); the proxy wiring has its own section at the end. The real
# source says `wiring = "proxy"`, so pin a copy.
sed 's/^wiring = .*/wiring = "base-url"/' "$REPO_ROOT/config/model-router.toml" >"$WORK/source.toml"
grep -q '^wiring = "base-url"' "$WORK/source.toml" || fail "could not pin wiring in the source copy"
export MODEL_ROUTER_SOURCE="$WORK/source.toml"
export MODEL_ROUTER_BOOTSTRAP="$WORK/bootstrap.sh"
export CLAUDE_SETTINGS="$WORK/settings.json"
export MODEL_ROUTER_CONFIG="$WORK/config.toml"
export MODEL_ROUTER_MANAGED="$WORK/managed.d/50-model-router.json"
export MODEL_ROUTER_STAGED="$WORK/staged.json"
export MODEL_ROUTER_AGENTS="$WORK/agents"
# Off macOS the proxy drop-in names the router's CA in NODE_EXTRA_CA_CERTS.
export MODEL_ROUTER_CA="$WORK/mitm/ca.pem"
mkdir -p "$WORK/mitm" && printf 'fake CA\n' >"$MODEL_ROUTER_CA"

# --- Phase 1: stage, print the sudo line, keep the gateway keys in the user file ---
out="$("$WIRE" apply --no-restart)"
[ -f "$MODEL_ROUTER_STAGED" ] || fail "apply did not stage $MODEL_ROUTER_STAGED"
# GNU stat -f means "filesystem status" and SUCCEEDS while printing the wrong
# thing, so the GNU form has to come first or the BSD branch always wins here
mode="$(stat -c '%a' "$MODEL_ROUTER_STAGED" 2>/dev/null || stat -f '%Lp' "$MODEL_ROUTER_STAGED")"
[ "$mode" = "600" ] || fail "staged file mode is $mode, expected 600"
has_key "$MODEL_ROUTER_STAGED" ANTHROPIC_BASE_URL || fail "staged file lacks ANTHROPIC_BASE_URL"
has_key "$MODEL_ROUTER_STAGED" _CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL || fail "staged file lacks the first-party flag"
has_top "$MODEL_ROUTER_STAGED" modelPicker && fail "staged file carries modelPicker (the rows stay in the user file)"
has_key "$MODEL_ROUTER_STAGED" ENABLE_TOOL_SEARCH && fail "staged file carries ENABLE_TOOL_SEARCH (it stays in the user file)"
has_key "$MODEL_ROUTER_STAGED" CLAUDE_CODE_MAX_CONTEXT_TOKENS && fail "staged file carries the context-window key (it stays in the user file)"
has_top "$MODEL_ROUTER_STAGED" permissions && fail "staged file carries a personal key (permissions)"
printf '%s' "$out" | grep -q 'sudo install -d -m 0755' || fail "apply did not print the sudo install line: $out"
printf '%s' "$out" | grep -q -- "-o root -g" || fail "sudo line does not set root ownership: $out"
# shellcheck disable=SC2016  # the backticks are literal text in the tool's output
printf '%s' "$out" | grep -q 'rerun `model-router-wire apply`' || fail "apply did not say to rerun after the sudo step"
has_key "$CLAUDE_SETTINGS" ANTHROPIC_BASE_URL || fail "phase 1 stripped the user file before the managed drop-in existed"
has_top "$CLAUDE_SETTINGS" modelPicker || fail "phase 1 removed modelPicker from the user file (the rows belong there)"
python3 -c 'import json,sys; rows=[o["model"] for o in json.load(open(sys.argv[1])).get("modelPicker",{}).get("options",[])]; sys.exit(0 if rows and "old" not in rows else 1)' "$CLAUDE_SETTINGS" \
  || fail "phase 1 did not re-render the picker rows into the user file"
# The picker follows picker-replace-built-in (false in the source: the built-in
# lineup stays, so the flag is absent), and every row's second line names who bills for it.
python3 - "$CLAUDE_SETTINGS" <<'PY' || fail "picker rows carry replaceBuiltInOptions or lack a billing description"
import json, sys
p = json.load(open(sys.argv[1]))["modelPicker"]
assert "replaceBuiltInOptions" not in p, p
desc = {o["model"]: o.get("description") for o in p["options"]}
assert desc["astra"] == "ChatGPT subscription (Codex)", desc
assert desc["glm"] == "OpenRouter, pay per token", desc
assert desc["claude-opus-5-5"] == "Claude subscription", desc
assert [o["model"] for o in p["options"]][:3] == ["claude-opus-5-5", "claude-fable-5-2", "claude-sonnet-5-5"], p
PY
# Each routing ID compacts at its own window; usage scaling is gone from the router config.
python3 - "$CLAUDE_SETTINGS" "$MODEL_ROUTER_CONFIG" "$REPO_ROOT/config/model-router.toml" <<'PY' || fail "per-route compaction windows missing, scaling still rendered, or a pass-through table not copied"
import json, sys
s = json.load(open(sys.argv[1]))
ms = s["modelSettings"]
assert ms["kimi"] == {"autoCompactWindow": 250000}, ms.get("kimi")
assert ms["astra"] == {"autoCompactWindow": 258400}, ms.get("astra")
# The router's -fast twins of GPT routes get the base route's window, not the 1M ceiling.
assert ms["astra-fast"] == {"autoCompactWindow": 258400}, ms.get("astra-fast")
assert "kimi-fast" not in ms, "a non-GPT route got a -fast twin window"
assert all(100000 <= v["autoCompactWindow"] <= 1000000 for v in ms.values()), ms
assert not any(k.startswith("claude-") for k in ms), "passthrough Claude rows got a routed window"
assert s["env"]["CLAUDE_CODE_MAX_CONTEXT_TOKENS"] == "1000000", s["env"]
router = open(sys.argv[2]).read()
assert "context-window-scaling" not in router and "declared-context-window" not in router
import tomllib
src = tomllib.load(open(sys.argv[3], "rb"))
rendered = tomllib.loads(router)
for table in ("auto-mode-classifier",):
    assert rendered.get(table) == src.get(table), (table, rendered.get(table), src.get(table))
PY
# An effort level /effort saved for a routed model survives the next apply; only
# the compaction window is the script's, and a stale window-only entry goes.
python3 - "$CLAUDE_SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]; s = json.load(open(p))
s["modelSettings"]["astra"]["effortLevel"] = "medium"
s["modelSettings"]["gone-route"] = {"autoCompactWindow": 200000}
s["modelSettings"]["gone-picked"] = {"autoCompactWindow": 200000, "effortLevel": "low"}
json.dump(s, open(p, "w"))
PY
"$WIRE" apply --no-restart >/dev/null
python3 - "$CLAUDE_SETTINGS" <<'PY' || fail "apply dropped an /effort level saved for a routed model, or kept a stale window"
import json, sys
ms = json.load(open(sys.argv[1]))["modelSettings"]
assert ms["astra"] == {"effortLevel": "medium", "autoCompactWindow": 258400}, ms["astra"]
assert ms["kimi"] == {"autoCompactWindow": 250000}, ms["kimi"]
assert "gone-route" not in ms, ms.get("gone-route")
assert ms["gone-picked"] == {"effortLevel": "low"}, ms.get("gone-picked")
PY
# Generated GPT agents carry no fixed effort: the Agent call or the saved level picks it.
grep -l '^effort:' "$MODEL_ROUTER_AGENTS"/*.md 2>/dev/null && fail "a generated agent bakes in an effort level"
[ -f "$MODEL_ROUTER_AGENTS/sol.md" ] || fail "no bare sol agent generated"
"$WIRE" status | grep -q 'not wired' && fail "status calls the gateway off while the user file carries it"
[ -f "$MODEL_ROUTER_CONFIG" ] || fail "router config not rendered"
[ -f "$MODEL_ROUTER_MANAGED" ] && fail "apply wrote the managed path itself (it must go through sudo)"

# --check reports the missing drop-in as drift
if "$WIRE" apply --check >"$WORK/check1.txt" 2>&1; then fail "--check passed with no managed drop-in installed"; fi
grep -q 'not installed' "$WORK/check1.txt" || fail "--check did not name the missing drop-in: $(cat "$WORK/check1.txt")"

# --- Phase 2: the sudo step (simulated), then apply strips the user file -----
mkdir -p "$(dirname "$MODEL_ROUTER_MANAGED")"
cp "$MODEL_ROUTER_STAGED" "$MODEL_ROUTER_MANAGED"
out="$("$WIRE" apply --no-restart)"
printf '%s' "$out" | grep -q 'committable again' || fail "phase 2 did not report the strip: $out"
has_key "$CLAUDE_SETTINGS" ANTHROPIC_BASE_URL && fail "phase 2 left ANTHROPIC_BASE_URL in the user file"
has_key "$CLAUDE_SETTINGS" _CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL && fail "phase 2 left the first-party flag in the user file"
has_top "$CLAUDE_SETTINGS" modelPicker || fail "phase 2 removed modelPicker from the user file (the rows belong there)"
has_key "$CLAUDE_SETTINGS" CLAUDE_CODE_MAX_CONTEXT_TOKENS || fail "phase 2 removed the context-window key, which the user file owns"
has_key "$CLAUDE_SETTINGS" TMPDIR || fail "phase 2 removed an unrelated env key"
has_key "$CLAUDE_SETTINGS" ENABLE_TOOL_SEARCH || fail "phase 2 removed ENABLE_TOOL_SEARCH, which the committed user file legitimately carries"
has_top "$CLAUDE_SETTINGS" statusLine || fail "phase 2 removed a top-level user key"
"$WIRE" apply --check >/dev/null 2>&1 || fail "--check fails after both phases: $("$WIRE" apply --check 2>&1)"
"$WIRE" status | grep -q 'WARNING' && fail "status warns after a clean migration"
"$WIRE" status | grep -q 'installed; staged copy present' || fail "status does not report the installed drop-in"

# A second apply is a no-op on the user file
before="$(cat "$CLAUDE_SETTINGS")"
"$WIRE" apply --no-restart >/dev/null
[ "$before" = "$(cat "$CLAUDE_SETTINGS")" ] || fail "a repeat apply changed the user file"

# --- Tampered drop-in is drift, not silently accepted -----------------------
python3 - "$MODEL_ROUTER_MANAGED" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d["env"]["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:1/t/stale"; json.dump(d, open(p, "w"))
PY
if "$WIRE" apply --check >"$WORK/check2.txt" 2>&1; then fail "--check passed with a drop-in that differs from the render"; fi
grep -q 'differs' "$WORK/check2.txt" || fail "--check did not say the drop-in differs: $(cat "$WORK/check2.txt")"
cp "$MODEL_ROUTER_STAGED" "$MODEL_ROUTER_MANAGED"

# --- off: strip the user file, drop the staged copy, print the sudo rm ------
python3 - "$CLAUDE_SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d["env"]["ANTHROPIC_BASE_URL"] = "http://127.0.0.1:8787/t/0123456789abcdef0123456789abcdef"; json.dump(d, open(p, "w"))
PY
out="$("$WIRE" off)"
has_key "$CLAUDE_SETTINGS" ANTHROPIC_BASE_URL && fail "off left ANTHROPIC_BASE_URL in the user file"
has_top "$CLAUDE_SETTINGS" modelPicker && fail "off left the picker rows in the user file"
[ -f "$MODEL_ROUTER_STAGED" ] && fail "off left the staged file"
printf '%s' "$out" | grep -q 'sudo rm -f' || fail "off did not print the sudo rm line while the drop-in exists: $out"
[ -f "$MODEL_ROUTER_MANAGED" ] || fail "off removed the managed path itself"

# --- apply --install: one command installs the drop-in and strips the user file ---
# The stub stands in for sudo: it logs its argv and runs the install without the
# root ownership flags, which a non-root test cannot satisfy.
cat >"$WORK/sudo" <<'EOF'
#!/usr/bin/env bash
echo "$*" >>"$SUDO_LOG"
[ "${SUDO_FAIL:-}" = 1 ] && exit 1
[ "$1" = -n ] && shift
args=()
while [ $# -gt 0 ]; do case "$1" in -o|-g) shift 2 ;; *) args+=("$1"); shift ;; esac; done
exec "${args[@]}"
EOF
chmod +x "$WORK/sudo"
export MODEL_ROUTER_SUDO="$WORK/sudo" SUDO_LOG="$WORK/sudo.log"
rm -rf "$(dirname "$MODEL_ROUTER_MANAGED")"
python3 - "$CLAUDE_SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d["env"].update({"ANTHROPIC_BASE_URL": "http://127.0.0.1:8787/t/0123456789abcdef0123456789abcdef", "_CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL": "1"}); json.dump(d, open(p, "w"))
PY
if "$WIRE" apply --check --install >"$WORK/check3.txt" 2>&1; then fail "--check --install was accepted"; fi
grep -q 'cannot run with --check' "$WORK/check3.txt" || fail "--check --install did not explain the refusal: $(cat "$WORK/check3.txt")"

# A failed sudo fails closed: nonzero exit, and the user file keeps the gateway
# it already carried but is never given one it did not have.
if out="$(SUDO_FAIL=1 "$WIRE" apply --install --no-restart </dev/null)"; then fail "a failed --install exited 0"; fi
printf '%s' "$out" | grep -q -- '--install: .* failed' || fail "a failed sudo step was not reported: $out"
has_key "$CLAUDE_SETTINGS" ANTHROPIC_BASE_URL || fail "a failed --install stripped the user file anyway"
[ -f "$MODEL_ROUTER_MANAGED" ] && fail "a failed sudo step left a drop-in behind"
cp "$CLAUDE_SETTINGS" "$WORK/carrying.json"
python3 - "$CLAUDE_SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for k in ("ANTHROPIC_BASE_URL", "_CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL"): d["env"].pop(k, None)
json.dump(d, open(p, "w"))
PY
if SUDO_FAIL=1 "$WIRE" apply --install --no-restart </dev/null >/dev/null; then fail "a failed --install on a clean user file exited 0"; fi
has_key "$CLAUDE_SETTINGS" ANTHROPIC_BASE_URL && fail "a failed --install wrote the router token into a clean user file"
has_key "$CLAUDE_SETTINGS" _CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL && fail "a failed --install wrote the first-party flag into a clean user file"
cp "$WORK/carrying.json" "$CLAUDE_SETTINGS"

: >"$SUDO_LOG"
out="$("$WIRE" apply --install --no-restart </dev/null)"
grep -q '^-n install -d -m 0755 ' "$SUDO_LOG" || fail "--install without a terminal did not use sudo -n: $(cat "$SUDO_LOG")"
grep -q -- '-o root -g ' "$SUDO_LOG" || fail "--install did not ask for root ownership: $(cat "$SUDO_LOG")"
cmp -s "$MODEL_ROUTER_STAGED" "$MODEL_ROUTER_MANAGED" || fail "--install did not install the staged file"
printf '%s' "$out" | grep -q 'committable again' || fail "--install did not strip the user file in the same pass: $out"
has_key "$CLAUDE_SETTINGS" ANTHROPIC_BASE_URL && fail "--install left ANTHROPIC_BASE_URL in the user file"
"$WIRE" apply --check >/dev/null 2>&1 || fail "--check fails after --install: $("$WIRE" apply --check 2>&1)"
# Once current, --install does not touch sudo again.
: >"$SUDO_LOG"
"$WIRE" apply --install --no-restart </dev/null >/dev/null
[ -s "$SUDO_LOG" ] && fail "--install ran sudo with the drop-in already current"

# --- picker: toggles rewrite only `picker =` lines and the built-in flag, then render ---
cp "$REPO_ROOT/config/model-router.toml" "$WORK/source.toml"
export MODEL_ROUTER_SOURCE="$WORK/source.toml"
"$WIRE" picker --off glm --on claude-haiku-5-5 --built-in off </dev/null >/dev/null || fail "picker with flags failed"
python3 - "$CLAUDE_SETTINGS" "$WORK/source.toml" <<'PY' || fail "picker toggles did not reach the source or the rendered rows"
import json, sys, tomllib
p = json.load(open(sys.argv[1]))["modelPicker"]
rows = [o["model"] for o in p["options"]]
assert p.get("replaceBuiltInOptions") is True, p
assert "glm" not in rows and "claude-haiku-5-5" in rows, rows
src = tomllib.load(open(sys.argv[2], "rb"))
by = {m["id"]: m for m in src["models"]}
assert by["glm-5.3"].get("picker") is False and by["claude-haiku-5-5"].get("picker", True) is True
PY
# Toggling back restores every line except the dated `off /model` comments.
"$WIRE" picker --on glm --off claude-haiku-5-5 --built-in on --no-apply </dev/null >/dev/null
grep -v 'off /model' "$REPO_ROOT/config/model-router.toml" >"$WORK/want.txt"
grep -v 'off /model' "$WORK/source.toml" >"$WORK/got.txt"
cmp -s "$WORK/want.txt" "$WORK/got.txt" || fail "picker round trip changed other lines: $(diff "$WORK/want.txt" "$WORK/got.txt")"
if out="$("$WIRE" picker --off no-such-model </dev/null 2>&1)"; then fail "picker accepted an unknown id"; fi
printf '%s' "$out" | grep -q 'not an enabled model' || fail "picker did not name the unknown id: $out"
if "$WIRE" picker </dev/null >/dev/null 2>&1; then fail "picker opened a menu without a terminal"; fi
unset MODEL_ROUTER_SOURCE

# --- proxy wiring: migrate a base-url drop-in to HTTPS_PROXY + proxyAuthHelper ---
# Starting point is this Mac's real one: a base-url drop-in installed, a clean
# user file, plus a proxy the user set themselves that must survive untouched.
sed 's/^wiring = .*/wiring = "proxy"/' "$REPO_ROOT/config/model-router.toml" >"$WORK/source.toml"
export MODEL_ROUTER_SOURCE="$WORK/source.toml"
export MODEL_ROUTER_LAUNCHER="$WORK/launcher/bootstrap.sh"
mkdir -p "$WORK/launcher" && cp "$WORK/bootstrap.sh" "$MODEL_ROUTER_LAUNCHER"
python3 - "$CLAUDE_SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for k in ("ANTHROPIC_BASE_URL", "_CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL"): d["env"].pop(k, None)
d["env"]["HTTP_PROXY"] = "http://corp.example:3128"
json.dump(d, open(p, "w"))
PY
st="$("$WIRE" status || true)"  # exits 1 here: the base-url drop-in is drift under wiring = proxy
printf '%s' "$st" | grep -q 'base URL .*no Remote Control' || fail "status does not name the base-url drop-in: $st"

# Readiness gate: a working base-url Mac is never swapped to a proxy that cannot
# work, even by the unattended `apply --install` deploy.sh runs. Each blocker
# keeps the installed base-url drop-in byte for byte and says why.
cp "$MODEL_ROUTER_MANAGED" "$WORK/managed.base-url.json"
cp "$CLAUDE_SETTINGS" "$WORK/settings.pre-proxy.json"
: >"$SUDO_LOG"
out="$(CA_UNTRUSTED=1 "$WIRE" apply --install --no-restart </dev/null)"
printf '%s' "$out" | grep -q 'NOT proxy: .*trust-ca' || fail "an untrusted CA did not hold the proxy back: $out"
cmp -s "$WORK/managed.base-url.json" "$MODEL_ROUTER_MANAGED" || fail "an untrusted CA still replaced the base-url drop-in"
has_key "$CLAUDE_SETTINGS" HTTPS_PROXY && fail "an untrusted CA still staged HTTPS_PROXY in the user file"
mv "$MODEL_ROUTER_LAUNCHER" "$WORK/launcher.away"
out="$("$WIRE" apply --install --no-restart </dev/null)"
printf '%s' "$out" | grep -q 'NOT proxy: proxy helper .* is missing' || fail "a missing helper did not hold the proxy back: $out"
cmp -s "$WORK/managed.base-url.json" "$MODEL_ROUTER_MANAGED" || fail "a missing helper still replaced the base-url drop-in"
mv "$WORK/launcher.away" "$MODEL_ROUTER_LAUNCHER"
if [ "$(uname -s)" != Darwin ]; then
  mv "$MODEL_ROUTER_CA" "$WORK/ca.away"
  out="$("$WIRE" apply --install --no-restart </dev/null)"
  printf '%s' "$out" | grep -q "NOT proxy: the router's CA .* does not exist yet" || fail "a missing CA did not hold the proxy back: $out"
  cmp -s "$WORK/managed.base-url.json" "$MODEL_ROUTER_MANAGED" || fail "a missing CA still replaced the base-url drop-in"
  mv "$WORK/ca.away" "$MODEL_ROUTER_CA"
fi
# A proxy the user set themselves survives: no staging over it, no swap.
python3 - "$CLAUDE_SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d["env"]["HTTPS_PROXY"] = "http://corp.example:3128"; json.dump(d, open(p, "w"))
PY
out="$("$WIRE" apply --install --no-restart </dev/null)"
printf '%s' "$out" | grep -q 'NOT proxy: .*sets its own HTTPS_PROXY' || fail "a user HTTPS_PROXY did not hold the proxy back: $out"
python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))["env"]["HTTPS_PROXY"]=="http://corp.example:3128" else 1)' "$CLAUDE_SETTINGS" \
  || fail "apply overwrote the user's own HTTPS_PROXY"
cmp -s "$WORK/managed.base-url.json" "$MODEL_ROUTER_MANAGED" || fail "a user HTTPS_PROXY still let the drop-in swap"
cp "$WORK/settings.pre-proxy.json" "$CLAUDE_SETTINGS"
unset MODEL_ROUTER_SUDO
out="$("$WIRE" apply --no-restart)"
printf '%s' "$out" | grep -q 'wiring:  proxy' || fail "apply did not report the proxy wiring: $out"
python3 - "$MODEL_ROUTER_STAGED" "$MODEL_ROUTER_LAUNCHER" "$MODEL_ROUTER_CA" <<'PY' || fail "staged proxy drop-in has the wrong keys"
import json, platform, sys
d = json.load(open(sys.argv[1]))
want = {"HTTPS_PROXY": "http://127.0.0.1:8787", "CLAUDE_CODE_ENABLE_PROXY_AUTH_HELPER": "1", "CLAUDE_CODE_GATEWAY_HINT_HEADERS": "1"}
if platform.system() != "Darwin":
    want["NODE_EXTRA_CA_CERTS"] = sys.argv[3]
assert d["env"] == want, d
assert d["proxyAuthHelper"] == f"{sys.argv[2]} proxy-authorization", d
assert set(d) == {"env", "proxyAuthHelper"}, d
assert "0123456789abcdef" not in json.dumps(d), "the proxy drop-in carries the ingress token"
PY
# Phase 1: the old drop-in still differs, so the user file carries the proxy keys meanwhile.
has_key "$CLAUDE_SETTINGS" HTTPS_PROXY || fail "proxy phase 1 did not put HTTPS_PROXY in the user file"
has_top "$CLAUDE_SETTINGS" proxyAuthHelper || fail "proxy phase 1 did not put proxyAuthHelper in the user file"
has_key "$CLAUDE_SETTINGS" ANTHROPIC_BASE_URL && fail "proxy phase 1 wrote a base URL into the user file"
if "$WIRE" apply --check >/dev/null 2>&1; then fail "--check passed with the base-url drop-in still installed"; fi
# Phase 2: install, then the user file sheds every router key and keeps the user's own proxy.
cp "$MODEL_ROUTER_STAGED" "$MODEL_ROUTER_MANAGED"
out="$("$WIRE" apply --no-restart)"
printf '%s' "$out" | grep -q 'committable again' || fail "proxy phase 2 did not report the strip: $out"
for k in HTTPS_PROXY CLAUDE_CODE_ENABLE_PROXY_AUTH_HELPER CLAUDE_CODE_GATEWAY_HINT_HEADERS NODE_EXTRA_CA_CERTS ANTHROPIC_BASE_URL; do
  has_key "$CLAUDE_SETTINGS" "$k" && fail "proxy phase 2 left $k in the user file"
done
has_top "$CLAUDE_SETTINGS" proxyAuthHelper && fail "proxy phase 2 left proxyAuthHelper in the user file"
has_key "$CLAUDE_SETTINGS" HTTP_PROXY || fail "proxy phase 2 removed the user's own HTTP_PROXY"
"$WIRE" apply --check >/dev/null 2>&1 || fail "--check fails after the proxy migration: $("$WIRE" apply --check 2>&1)"
if [ "$(uname -s)" != Darwin ]; then
  # An installed proxy drop-in does not excuse a missing CA: --check must flag it.
  mv "$MODEL_ROUTER_CA" "$WORK/ca.away"
  if "$WIRE" apply --check >/dev/null 2>&1; then fail "--check passed with the proxy drop-in installed but the router CA gone"; fi
  mv "$WORK/ca.away" "$MODEL_ROUTER_CA"
fi
"$WIRE" status | grep -q 'HTTPS proxy http://127.0.0.1:8787 (Remote Control works) (from managed drop-in)' || fail "status does not report the proxy drop-in: $("$WIRE" status)"
# A user-set (non-loopback) HTTPS_PROXY is never stripped or counted as the gateway.
python3 - "$CLAUDE_SETTINGS" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d["env"]["HTTPS_PROXY"] = "http://corp.example:3128"; json.dump(d, open(p, "w"))
PY
"$WIRE" off >/dev/null
has_key "$CLAUDE_SETTINGS" HTTPS_PROXY || fail "off stripped a user-set, non-loopback HTTPS_PROXY"

echo "PASS: model-router-wire stages the gateway keys (base-url or proxy), keeps the rows and the rest in the user file, waits for the sudo step, then strips only the router's keys, and --install does both steps in one pass"
