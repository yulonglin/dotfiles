#!/usr/bin/env bash
# shellcheck shell=bash
# The BWS token is stored encrypted (token.enc); the plaintext file is only a
# legacy fallback. Uses a fake token, temp paths and a throwaway Keychain
# service, so the real token and Keychain item are never touched.
set -euo pipefail

DOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
SECRETS="$DOT_DIR/custom_bins/secrets"
HELPER_LIB="$DOT_DIR/scripts/helpers/dotfiles_secrets.sh"

if [[ "$(uname -s)" != Darwin ]]; then
    echo "skip: the Keychain path needs macOS (the Linux passphrase path is not covered here)"
    exit 0
fi

TEST_DIR=$(mktemp -d "${TMPDIR:-/tmp}/token-at-rest.XXXXXX")
SERVICE="dotfiles-secrets-test-$$"
# shellcheck disable=SC2317  # invoked by the EXIT trap
cleanup() {
    security delete-generic-password -s "$SERVICE" -a bws-token-key >/dev/null 2>&1 || true
    rm -r "$TEST_DIR"
}
trap cleanup EXIT

export BWS_TOKEN_FILE="$TEST_DIR/token" BWS_TOKEN_ENC_FILE="$TEST_DIR/token.enc"
export DOTFILES_SECRETS_KEYCHAIN_SERVICE="$SERVICE"
unset BWS_ACCESS_TOKEN
FAKE="FAKE-0.test-token-abc"

pass=0
fail=0
check() {
    if [[ "$3" == "$2" ]]; then
        printf '  ok  %s\n' "$1"; pass=$((pass + 1))
    else
        printf '  FAIL %s\n    expected: %q\n    actual:   %q\n' "$1" "$2" "$3"; fail=$((fail + 1))
    fi
}
read_token() {
    # shellcheck source=/dev/null
    (source "$HELPER_LIB"; dotfiles_secrets_read_token 2>&1)
}
mode() {
    # shellcheck source=/dev/null
    (source "$HELPER_LIB"; dotfiles_secrets_token_mode)
}

printf '== legacy plaintext ==\n'
( umask 077; printf '%s\n' "$FAKE" > "$BWS_TOKEN_FILE" )
check "mode is plaintext" "plaintext" "$(mode)"
check "plaintext still reads" "$FAKE" "$(read_token)"

printf '== encrypt-token ==\n'
"$SECRETS" encrypt-token >"$TEST_DIR/out" 2>&1 || true
check "encrypt-token succeeds" "yes" "$([[ -f "$BWS_TOKEN_ENC_FILE" ]] && echo yes)"
check "plaintext removed" "no" "$([[ -f "$BWS_TOKEN_FILE" ]] && echo yes || echo no)"
check "mode is keychain" "keychain" "$(mode)"
check "header line" "dfs-token-v1 keychain" "$(head -n1 "$BWS_TOKEN_ENC_FILE")"
check "no plaintext in token.enc" "0" "$(grep -c -e FAKE -e test-token "$BWS_TOKEN_ENC_FILE" || true)"
check "token.enc is private" "600" "$(stat -f %Lp "$BWS_TOKEN_ENC_FILE")"
check "encrypted token reads back" "$FAKE" "$(read_token)"
check "env token wins" "from-env" "$(BWS_ACCESS_TOKEN=from-env read_token)"

printf '== failure modes ==\n'
check "second encrypt-token refuses (no plaintext)" "1" "$("$SECRETS" encrypt-token >/dev/null 2>&1; echo $?)"
security delete-generic-password -s "$SERVICE" -a bws-token-key >/dev/null 2>&1
check "missing Keychain key fails loudly" "1" "$(read_token >/dev/null; (source "$HELPER_LIB"; dotfiles_secrets_read_token >/dev/null 2>&1); echo $?)"
check "and says why" "1" "$(read_token | grep -c 'login Keychain' || true)"

printf '\nPassed: %d  Failed: %d\n' "$pass" "$fail"
exit "$fail"
