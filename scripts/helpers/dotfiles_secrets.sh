#!/bin/bash
# shellcheck shell=bash
# Shared path helpers for the private dotfiles secrets store.
# Safe to source from bash or zsh.

dotfiles_secrets_dir() {
    printf '%s\n' "${DOTFILES_SECRETS_DIR:-$HOME/.config/dotfiles-secrets}"
}

dotfiles_secrets_bws_token_file() {
    printf '%s\n' "${BWS_TOKEN_FILE:-$HOME/.config/bws/token}"
}

# ─── BWS token at rest ───────────────────────────────────────────────────────
# The BWS machine token unlocks every secret, so it is stored encrypted:
#   token.enc   line 1 "dfs-token-v1 <mode>", line 2 base64 AES-256-CBC
#               ciphertext (openssl enc, PBKDF2-SHA256).
#   mode keychain    macOS. The AES key is a random 256-bit value in the login
#                    Keychain (service dotfiles-secrets, account bws-token-key).
#                    No prompt; readable by this user's processes while the
#                    login keychain is unlocked.
#   mode passphrase  Linux. The AES key is a passphrase. `secrets unlock` asks
#                    for it once and keeps the decrypted token in the kernel
#                    user keyring (keyctl) for 12 h, so it is never on disk.
# AES-256 has no public-key step, so it is already post-quantum safe.
# The plaintext `token` file is still read when no token.enc exists, so a
# machine that has not run `secrets encrypt-token` keeps working.
DOTFILES_SECRETS_KEYCHAIN_SERVICE="${DOTFILES_SECRETS_KEYCHAIN_SERVICE:-dotfiles-secrets}"
DOTFILES_SECRETS_KEYCHAIN_ACCOUNT="bws-token-key"
DOTFILES_SECRETS_KEYRING_NAME="dotfiles-bws-token"
DOTFILES_SECRETS_TOKEN_TTL="${DOTFILES_SECRETS_TOKEN_TTL:-43200}"

dotfiles_secrets_bws_token_enc_file() {
    printf '%s\n' "${BWS_TOKEN_ENC_FILE:-$HOME/.config/bws/token.enc}"
}

# True when some token source exists (env, encrypted file or plaintext file).
# It does not decrypt, so backend detection stays cheap.
dotfiles_secrets_has_token() {
    [[ -n "${BWS_ACCESS_TOKEN:-}" ]] \
        || [[ -f "$(dotfiles_secrets_bws_token_enc_file)" ]] \
        || [[ -f "$(dotfiles_secrets_bws_token_file)" ]]
}

dotfiles_secrets_token_mode() {
    local enc header
    enc=$(dotfiles_secrets_bws_token_enc_file)
    if [[ -f "$enc" ]]; then
        IFS= read -r header < "$enc" || true
        printf '%s\n' "${header#dfs-token-v1 }"
    elif [[ -f "$(dotfiles_secrets_bws_token_file)" ]]; then
        printf 'plaintext\n'
    else
        printf 'none\n'
    fi
}

_dotfiles_secrets_iter() {
    # A random 256-bit key needs no key stretching; a passphrase does.
    if [[ "$1" == passphrase ]]; then printf '600000\n'; else printf '10000\n'; fi
}

# Decrypt token.enc with KEY (from the environment variable _DFS_TOKEN_KEY).
_dotfiles_secrets_decrypt_enc() {
    local enc="$1" mode="$2"
    sed -n '2p' "$enc" | openssl enc -d -aes-256-cbc -md sha256 -pbkdf2 -iter "$(_dotfiles_secrets_iter "$mode")" \
        -a -A -pass env:_DFS_TOKEN_KEY 2>/dev/null
}

# Print the BWS token on stdout. On failure print why on stderr and return 1.
dotfiles_secrets_read_token() {
    if [[ -n "${BWS_ACCESS_TOKEN:-}" ]]; then
        printf '%s\n' "$BWS_ACCESS_TOKEN"
        return 0
    fi
    local enc plain mode key token kid
    enc=$(dotfiles_secrets_bws_token_enc_file)
    plain=$(dotfiles_secrets_bws_token_file)
    if [[ -f "$enc" ]]; then
        mode=$(dotfiles_secrets_token_mode)
        case "$mode" in
            keychain)
                key=$(security find-generic-password -s "$DOTFILES_SECRETS_KEYCHAIN_SERVICE" \
                        -a "$DOTFILES_SECRETS_KEYCHAIN_ACCOUNT" -w 2>/dev/null) \
                    || { echo "BWS token key not readable from the login Keychain (locked, or item missing). Re-run: secrets init" >&2; return 1; }
                token=$(_DFS_TOKEN_KEY="$key" _dotfiles_secrets_decrypt_enc "$enc" "$mode") \
                    || { echo "Could not decrypt $enc with the Keychain key. Re-run: secrets init" >&2; return 1; }
                ;;
            passphrase)
                command -v keyctl >/dev/null 2>&1 \
                    || { echo "BWS token is passphrase-encrypted but keyctl is missing (install keyutils)" >&2; return 1; }
                kid=$(keyctl search @u user "$DOTFILES_SECRETS_KEYRING_NAME" 2>/dev/null) \
                    && token=$(keyctl pipe "$kid" 2>/dev/null) \
                    || { echo "BWS token is locked. Run: secrets unlock" >&2; return 1; }
                ;;
            *)
                echo "Unknown token format in $enc ($mode)" >&2
                return 1
                ;;
        esac
        [[ -n "$token" ]] || { echo "Decrypted BWS token is empty ($enc)" >&2; return 1; }
        printf '%s\n' "$token"
        return 0
    fi
    if [[ -f "$plain" ]]; then
        cat "$plain"
        return 0
    fi
    echo "No BWS token. Run: secrets init" >&2
    return 1
}

# Keep a decrypted token in the kernel user keyring (Linux). Token on stdin.
_dotfiles_secrets_keyring_store() {
    local kid
    kid=$(keyctl padd user "$DOTFILES_SECRETS_KEYRING_NAME" @u) || return 1
    keyctl timeout "$kid" "$DOTFILES_SECRETS_TOKEN_TTL" >/dev/null 2>&1 || true
}

# Encrypt the token read from stdin into token.enc. macOS stores a random key
# in the Keychain; elsewhere the user types a passphrase twice. Atomic write,
# mode 600. The token and key never appear on a command line.
dotfiles_secrets_write_encrypted_token() {
    local token enc mode key confirm tmp check
    IFS= read -r token || [[ -n "$token" ]]
    [[ -n "$token" ]] || { echo "empty token" >&2; return 1; }
    command -v openssl >/dev/null 2>&1 || { echo "openssl is required to encrypt the token" >&2; return 1; }
    enc=$(dotfiles_secrets_bws_token_enc_file)
    if [[ "$(uname -s)" == Darwin ]] && command -v security >/dev/null 2>&1; then
        mode=keychain
        key=$(openssl rand -hex 32) || return 1
    else
        mode=passphrase
        command -v keyctl >/dev/null 2>&1 \
            || { echo "Linux token encryption needs keyctl (install keyutils)" >&2; return 1; }
        [[ -r /dev/tty ]] || { echo "A passphrase is needed and there is no terminal" >&2; return 1; }
        printf "Passphrase for the BWS token: " >&2; IFS= read -rs key < /dev/tty; echo >&2
        printf "Repeat passphrase: " >&2; IFS= read -rs confirm < /dev/tty; echo >&2
        [[ -n "$key" && "$key" == "$confirm" ]] || { echo "Passphrases are empty or differ" >&2; return 1; }
    fi
    mkdir -p "$(dirname "$enc")" && chmod 700 "$(dirname "$enc")"
    tmp=$(umask 077; mktemp "$(dirname "$enc")/.token.enc.XXXXXX") || return 1
    {
        printf 'dfs-token-v1 %s\n' "$mode"
        printf '%s' "$token" | _DFS_TOKEN_KEY="$key" openssl enc -aes-256-cbc -md sha256 -pbkdf2 \
            -iter "$(_dotfiles_secrets_iter "$mode")" -salt -a -A -pass env:_DFS_TOKEN_KEY
        printf '\n'
    } > "$tmp" || { rm -f "$tmp"; return 1; }
    # Read the new file back BEFORE anything replaces the old key or file, so a
    # failure here leaves the previous token.enc and Keychain key working.
    check=$(_DFS_TOKEN_KEY="$key" _dotfiles_secrets_decrypt_enc "$tmp" "$mode")
    if [[ "$check" != "$token" ]]; then
        rm -f "$tmp"
        echo "The encrypted token did not read back; nothing was changed" >&2
        return 1
    fi
    if [[ "$mode" == keychain ]]; then
        # `security -i` reads the command from stdin, so the key stays off argv.
        printf 'add-generic-password -U -s %s -a %s -w %s\n' \
            "$DOTFILES_SECRETS_KEYCHAIN_SERVICE" "$DOTFILES_SECRETS_KEYCHAIN_ACCOUNT" "$key" \
            | security -i >/dev/null 2>&1 \
            || { rm -f "$tmp"; echo "Could not store the token key in the login Keychain; nothing was changed" >&2; return 1; }
    fi
    chmod 600 "$tmp" && mv -f "$tmp" "$enc"
    if [[ "$mode" == passphrase ]]; then
        printf '%s' "$token" | _dotfiles_secrets_keyring_store \
            || echo "Encrypted, but could not cache the token in the keyring. Run: secrets unlock" >&2
    fi
}

# Linux: decrypt token.enc with a typed passphrase into the kernel keyring.
dotfiles_secrets_unlock() {
    local enc mode key token
    enc=$(dotfiles_secrets_bws_token_enc_file)
    mode=$(dotfiles_secrets_token_mode)
    [[ "$mode" == passphrase ]] || { echo "Nothing to unlock: token mode is $mode" >&2; return 0; }
    command -v keyctl >/dev/null 2>&1 || { echo "keyctl is missing (install keyutils)" >&2; return 1; }
    printf "Passphrase for the BWS token: " >&2; IFS= read -rs key < /dev/tty; echo >&2
    token=$(_DFS_TOKEN_KEY="$key" _dotfiles_secrets_decrypt_enc "$enc" "$mode") && [[ -n "$token" ]] \
        || { echo "Wrong passphrase" >&2; return 1; }
    printf '%s' "$token" | _dotfiles_secrets_keyring_store || { echo "keyctl could not store the token" >&2; return 1; }
    echo "Unlocked for $((DOTFILES_SECRETS_TOKEN_TTL / 3600)) h" >&2
}

dotfiles_secrets_backend() {
    local explicit="${DOTFILES_SECRETS_BACKEND:-}"
    if [[ -n "$explicit" ]]; then
        printf '%s\n' "$explicit"
        return
    fi
    # Auto-detect: bws if BOTH a token source exists AND bws CLI is installed
    if dotfiles_secrets_has_token && command -v bws >/dev/null 2>&1; then
        printf 'bws\n'
    else
        printf 'none\n'
    fi
}

dotfiles_secrets_harden_permissions() {
    local secrets_dir

    secrets_dir=$(dotfiles_secrets_dir)

    if [[ -d "$secrets_dir" ]]; then chmod 700 "$secrets_dir" 2>/dev/null || true; fi

    local bws_token
    bws_token=$(dotfiles_secrets_bws_token_file)
    if [[ -f "$bws_token" ]]; then chmod 600 "$bws_token" 2>/dev/null || true; fi
    local bws_token_enc
    bws_token_enc=$(dotfiles_secrets_bws_token_enc_file)
    if [[ -f "$bws_token_enc" ]]; then chmod 600 "$bws_token_enc" 2>/dev/null || true; fi
    if [[ -d "$(dirname "$bws_token")" ]]; then chmod 700 "$(dirname "$bws_token")" 2>/dev/null || true; fi
}

telegram_state_harden_permissions() {
    local state_dir="$1"

    [[ -n "$state_dir" ]] || return 0
    if [[ -d "$state_dir" ]]; then chmod 700 "$state_dir" 2>/dev/null || true; fi
    if [[ -f "$state_dir/.env" ]]; then chmod 600 "$state_dir/.env" 2>/dev/null || true; fi
    if [[ -f "$state_dir/access.json" ]]; then chmod 600 "$state_dir/access.json" 2>/dev/null || true; fi

    if [[ -d "$state_dir/approved" ]]; then
        chmod 700 "$state_dir/approved" 2>/dev/null || true
        find "$state_dir/approved" -type f -exec chmod 600 {} + 2>/dev/null || true
    fi
}

project_secret_harden_permissions() {
    local project_root="${1:-.}"
    local envrc="$project_root/.envrc"
    local env_file

    if [[ -f "$envrc" ]]; then chmod 600 "$envrc" 2>/dev/null || true; fi

    while IFS= read -r env_file; do
        [[ -n "$env_file" ]] || continue
        chmod 600 "$env_file" 2>/dev/null || true
    done < <(
        find "$project_root" \
            \( \
                -path "$project_root/.git" -o \
                -path "$project_root/.direnv" -o \
                -path "$project_root/node_modules" -o \
                -path "$project_root/.venv" -o \
                -path "$project_root/venv" -o \
                -path "$project_root/build" -o \
                -path "$project_root/dist" -o \
                -path "$project_root/claude/plugins/cache" -o \
                -path "$project_root/claude/plugins/plugins.bak" -o \
                -path "$project_root/codex/.tmp" \
            \) -prune -o \
            -type f -name '.env' -print
    )

    if [[ -d "$project_root/.claude/channels/telegram" ]]; then
        telegram_state_harden_permissions "$project_root/.claude/channels/telegram"
    fi
}

# ─── check-only permission queries ───────────────────────────────────────────
# The *_harden_permissions functions above chmod as a side effect. A status
# readout must not: typing `secrets` should never silently change a file mode.
# These two report what the hardening pair WOULD change, one path per line,
# and touch nothing. `secrets doctor` remains the one command that applies.

_dotfiles_secrets_mode_is() {
    local path="$1" want="$2" mode
    mode=$(stat -c '%a' "$path" 2>/dev/null || stat -f '%Lp' "$path" 2>/dev/null) || return 1
    [[ "$mode" == "$want" ]]
}

dotfiles_secrets_permission_issues() {
    local secrets_dir token_path token_dir

    secrets_dir=$(dotfiles_secrets_dir)
    if [[ -d "$secrets_dir" ]] && ! _dotfiles_secrets_mode_is "$secrets_dir" 700; then
        printf '%s (want 700)\n' "$secrets_dir"
    fi

    token_path=$(dotfiles_secrets_bws_token_file)
    token_dir=$(dirname "$token_path")
    if [[ -f "$token_path" ]] && ! _dotfiles_secrets_mode_is "$token_path" 600; then
        printf '%s (want 600)\n' "$token_path"
    fi
    token_path=$(dotfiles_secrets_bws_token_enc_file)
    if [[ -f "$token_path" ]] && ! _dotfiles_secrets_mode_is "$token_path" 600; then
        printf '%s (want 600)\n' "$token_path"
    fi
    if [[ -d "$token_dir" ]] && ! _dotfiles_secrets_mode_is "$token_dir" 700; then
        printf '%s (want 700)\n' "$token_dir"
    fi
}

project_secret_permission_issues() {
    local project_root="${1:-.}"
    local envrc="$project_root/.envrc"
    local env_file telegram_dir

    if [[ -f "$envrc" ]] && ! _dotfiles_secrets_mode_is "$envrc" 600; then
        printf '%s (want 600)\n' "$envrc"
    fi

    while IFS= read -r env_file; do
        [[ -n "$env_file" ]] || continue
        _dotfiles_secrets_mode_is "$env_file" 600 || printf '%s (want 600)\n' "$env_file"
    done < <(
        find "$project_root" \
            \( \
                -path "$project_root/.git" -o \
                -path "$project_root/.direnv" -o \
                -path "$project_root/node_modules" -o \
                -path "$project_root/.venv" -o \
                -path "$project_root/venv" -o \
                -path "$project_root/build" -o \
                -path "$project_root/dist" -o \
                -path "$project_root/claude/plugins/cache" -o \
                -path "$project_root/claude/plugins/plugins.bak" -o \
                -path "$project_root/codex/.tmp" \
            \) -prune -o \
            -type f -name '.env' -print 2>/dev/null
    )

    telegram_dir="$project_root/.claude/channels/telegram"
    if [[ -d "$telegram_dir" ]]; then
        _dotfiles_secrets_mode_is "$telegram_dir" 700 || printf '%s (want 700)\n' "$telegram_dir"
        for env_file in "$telegram_dir/.env" "$telegram_dir/access.json"; do
            [[ -f "$env_file" ]] || continue
            _dotfiles_secrets_mode_is "$env_file" 600 || printf '%s (want 600)\n' "$env_file"
        done
        if [[ -d "$telegram_dir/approved" ]]; then
            _dotfiles_secrets_mode_is "$telegram_dir/approved" 700 \
                || printf '%s (want 700)\n' "$telegram_dir/approved"
            while IFS= read -r env_file; do
                [[ -n "$env_file" ]] || continue
                _dotfiles_secrets_mode_is "$env_file" 600 || printf '%s (want 600)\n' "$env_file"
            done < <(find "$telegram_dir/approved" -type f -print 2>/dev/null)
        fi
    fi
}
