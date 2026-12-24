# aliases/claude.sh — Claude Code launcher, worktree helpers, AI CLI tool management

# Helper: activate .venv from current dir or git repo root
# Note: no underscore prefix - Claude Code shell snapshots filter out _-prefixed functions
activate_venv() {
    if [ -f ".venv/bin/activate" ]; then
        # shellcheck disable=SC1091
        source .venv/bin/activate
    elif git rev-parse --is-inside-work-tree &>/dev/null; then
        local repo_root
        repo_root="$(git rev-parse --show-toplevel)"
        if [ -f "$repo_root/.venv/bin/activate" ]; then
            # shellcheck disable=SC1091
            source "$repo_root/.venv/bin/activate"
        fi
    fi
}

_claude_prepare_telegram_state() {
    local state_dir="$1"
    local secret_name="$2"

    if [[ -z "$state_dir" || -z "$secret_name" ]]; then
        echo "claude: TELEGRAM_STATE_DIR and DOTFILES_TELEGRAM_BOT_SECRET must both be set" >&2
        return 1
    fi

    if [[ ! -x "$DOT_DIR/custom_bins/dotfiles-secrets" ]]; then
        echo "claude: $DOT_DIR/custom_bins/dotfiles-secrets not found" >&2
        return 1
    fi

    if ! "$DOT_DIR/custom_bins/dotfiles-secrets" write-telegram-env "$secret_name" "$state_dir" >/dev/null; then
        echo "claude: failed to materialize Telegram token from $secret_name" >&2
        return 1
    fi
}

claude() {
    # Use tmpfs for Claude Code temp files (faster, avoids disk I/O)
    # Only on Linux where /run/user/<uid> exists (systemd tmpfs)
    if [[ "$OSTYPE" == linux* ]] && [[ -d "/run/user/$(id -u)" ]]; then
        export CLAUDE_CODE_TMPDIR="/run/user/$(id -u)"
    fi

    # Parse -t/--task argument for custom task name
    local args=() task_name=""
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --)
                # Everything after `--` is the caller's, not ours. Without this
                # a seed prompt of exactly `-t` was parsed as OUR task flag; no
                # value followed, the `shift 2` below failed without consuming
                # anything, and the loop spun forever instead of launching.
                args+=("$@")
                break
                ;;
            -t|--task)
                # Refuse rather than continue with an empty task name. `yn` is
                # `yolo -t`, i.e. `claude --dangerously-skip-permissions -t`, so
                # a bare `yn` reaches here with no value — and carrying on would
                # launch a skip-permissions session that the user never
                # completed the command for. (Before this guard existed the same
                # input hung instead: `shift 2` with one argument left shifts
                # nothing and returns non-zero, spinning the loop forever.)
                if [[ $# -lt 2 ]]; then
                    echo "claude: $1 requires a task name" >&2
                    return 2
                fi
                task_name="$2"
                shift 2
                ;;
            *)
                args+=("$1")
                shift
                ;;
        esac
    done

    # Auto-cd to git root so plansDirectory: "plans" resolves correctly
    # Must happen before task ID generation so auto-name reflects git root, not subdir
    # Use realpath to resolve symlinks — git rev-parse --show-toplevel returns physical paths
    local git_root physical_cwd
    git_root=$(git rev-parse --show-toplevel 2>/dev/null)
    physical_cwd=$(realpath "$PWD" 2>/dev/null || pwd -P)
    if [[ -n "$git_root" && "$physical_cwd" != "$git_root" ]]; then
        echo "claude: moving to git root: $git_root"
        cd "$git_root" || true
    fi

    # Task list ID generation moved to just before the launch (see below), so
    # no early return can leave a half-configured export behind.

    # --channels only applies to session mode, not subcommands (doctor, auth, etc.).
    # Derive subcommand list from `claude --help`, cached per version to avoid 200ms/call.
    local _is_session=true
    # Find first positional arg, skipping flags and their values.
    # Known value-consuming flags are skipped so e.g. `claude --model sonnet doctor`
    # correctly identifies `doctor` (not `sonnet`) as the first positional.
    local _first_positional="" _skip_next=false
    for _a in "${args[@]}"; do
        if [[ "$_skip_next" == true ]]; then _skip_next=false; continue; fi
        # Everything after `--` is prompt text, never a subcommand name. Without
        # this the scan skipped the terminator as just another dash-argument and
        # then read the seed itself: a spawned session seeded with exactly
        # "doctor" was classified as `claude doctor`, so --channels was dropped
        # and the session came up unable to receive messages.
        if [[ "$_a" == "--" ]]; then
            _first_positional=""
            break
        fi
        case "$_a" in
            --model|--agent|--agents|--resume|-r|--permission-mode|--settings| \
            --system-prompt|--system-prompt-file|--append-system-prompt|--append-system-prompt-file| \
            --effort|--mcp-config|--output-format|--input-format|--max-budget-usd| \
            --json-schema|--fallback-model|--debug-file|-n|--name|-d|--debug| \
            --add-dir|--allowedTools|--allowed-tools|--disallowedTools|--disallowed-tools| \
            --betas|--file|--plugin-dir|--from-pr)
                _skip_next=true; continue ;;
            -*) continue ;;
        esac
        _first_positional="$_a"; break
    done
    if [[ -n "$_first_positional" ]]; then
        local _cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/claude-wrapper"
        local _version; _version=$(claude --version 2>/dev/null | head -1)
        if [[ -n "$_version" ]]; then
            local _cache_file="$_cache_dir/subcommands-${_version//[^a-zA-Z0-9.]/_}"
            local _subcmds
            if [[ -f "$_cache_file" ]]; then
                _subcmds=$(<"$_cache_file")
            else
                # Extract subcommands, handling aliases (plugin|plugins) and hyphens (setup-token)
                _subcmds=$(claude --help 2>&1 | grep -E '^\s+[a-z][a-z|_-]*\s' | awk '{print $1}' | grep -v '^prompt$' | tr '|' '\n' | tr '\n' '|')
                if [[ -n "$_subcmds" ]]; then
                    mkdir -p "$_cache_dir" && printf '%s' "$_subcmds" > "$_cache_file" 2>/dev/null
                fi
            fi
            # HIDDEN subcommands: real, but absent from `claude --help`, so the
            # scrape above cannot find them and they get misclassified as
            # session prompts — which prepends --settings and makes the
            # top-level parser reject their own flags. Measured 2026-08-28:
            # `claude daemon stop --any` died with "unknown option '--any'"
            # purely because --settings was injected ahead of `daemon`.
            # Appended AFTER the cache read, not inside it: the cache is keyed
            # on CLI version and may predate this list, so folding these in at
            # write time would leave warm caches broken.
            _subcmds="${_subcmds}daemon|"
            # Check if first positional matches a known subcommand
            if [[ -n "$_subcmds" && "|${_subcmds}" == *"|${_first_positional}|"* ]]; then
                _is_session=false
            fi
        fi
    fi

    # Per-project channels: auto-detect and enable (session mode only)
    if [[ "$_is_session" == true ]]; then
        local channels=()
        if [[ -n "${DOTFILES_TELEGRAM_BOT_SECRET:-}" ]]; then
            export TELEGRAM_STATE_DIR="${TELEGRAM_STATE_DIR:-$PWD/.claude/channels/telegram}"
            if ! _claude_prepare_telegram_state "$TELEGRAM_STATE_DIR" "$DOTFILES_TELEGRAM_BOT_SECRET"; then
                return 1
            fi
            channels+=(plugin:telegram@claude-plugins-official)
        elif [[ -f ".claude/channels/telegram/.env" ]]; then
            export TELEGRAM_STATE_DIR="${TELEGRAM_STATE_DIR:-$PWD/.claude/channels/telegram}"
            channels+=(plugin:telegram@claude-plugins-official)
        else
            unset TELEGRAM_STATE_DIR
            unset DOTFILES_TELEGRAM_BOT_SECRET
        fi
        if [[ -f ".claude/channels/imessage/access.json" ]]; then
            export IMESSAGE_STATE_DIR="${IMESSAGE_STATE_DIR:-$PWD/.claude/channels/imessage}"
            channels+=(plugin:imessage@claude-plugins-official)
        elif command -v imessage-mcp &>/dev/null; then
            # No project-local channel — use global default
            unset IMESSAGE_STATE_DIR
            channels+=(plugin:imessage@claude-plugins-official)
        fi
        local -a _chan_args
        if [[ ${#channels[@]} -gt 0 ]]; then
            _chan_args+=(--channels "${channels[@]}")
        fi
        # Signal channel (tools/signal-channel): opt-in per session via
        # claude-signal, since it reaches the owner's personal account.
        # CLAUDE_SIGNAL is stripped from the launched process (_strip_env), so a
        # `claude -p` or claude-spawn child of this session never loads the
        # server and steals its channel; print mode ignores channels anyway.
        local _sig_print=false _sig_a
        for _sig_a in "${args[@]}"; do
            [[ "$_sig_a" == "--" ]] && break
            [[ "$_sig_a" == "-p" || "$_sig_a" == "--print" ]] && _sig_print=true
        done
        if [[ "${CLAUDE_SIGNAL:-}" == 1 && "$_sig_print" == false ]]; then
            # One argument per line; this file is also sourced by bash, so no zsh-only expansions.
            local _sig_out _sig_l
            _sig_out=$(signal-channel launch-args) || return 1
            while IFS= read -r _sig_l; do
                [[ -n "$_sig_l" ]] && _chan_args+=("$_sig_l")
            done <<< "$_sig_out"
        fi
        if [[ ${#_chan_args[@]} -gt 0 ]]; then
            # Insert BEFORE a `--` terminator when the caller supplied one.
            # Appending unconditionally put these flags AFTER `--`, where they
            # stop being options and become prompt text — silently: the session
            # came up with no channel and the extra words glued onto the prompt.
            # claude-spawn passes `--` so that a dash-leading seed prompt cannot
            # turn into a flag, and any other caller doing the same is entitled
            # to the same handling.
            local -a _pre _post
            local _seen_term=false _a
            for _a in "${args[@]}"; do
                if [[ "$_seen_term" == false && "$_a" == "--" ]]; then
                    _seen_term=true
                fi
                if [[ "$_seen_term" == true ]]; then
                    _post+=("$_a")
                else
                    _pre+=("$_a")
                fi
            done
            args=("${_pre[@]}" "${_chan_args[@]}" "${_post[@]}")
        fi
    fi

    # Remote Control requires api.anthropic.com: the model-router's global
    # ANTHROPIC_BASE_URL redirect disables it, and Claude Code exempts
    # _CLAUDE_CODE_ASSUME_FIRST_PARTY_BASE_URL from Remote Control. A CLI
    # --settings file outranks the user-settings env block, so
    # rc-direct-settings.json blanks the redirect for a session that wants
    # Remote Control instead of the gateway. Since 2026-09-06 (Option C of the
    # model-routing decision spec) the gateway is the default and Remote
    # Control is off by design, so the override is OPT-IN: a session gets it
    # only under CLAUDE_RC_OVERRIDE=1, or when the subcommand is
    # `remote-control`/`rc` (that launcher cannot work on a redirected base
    # URL; CLAUDE_RC_OVERRIDE=0 still opts it out). It was the default before,
    # which un-gated every interactive session and made a routed model such
    # as gpt-6-astra fail on its first turn with "issue with the selected
    # model". `agents` no longer gets it either: its --settings reaches the
    # sessions it dispatches, which must go through the gateway too.
    # Even when opted in it is skipped for print mode and other subcommands
    # (no RC there), when the caller brought their own --settings, for
    # --version/--help (the subcommand probe above calls `claude --version`
    # recursively, and a prepended flag must not shift what that probe's stub
    # or binary sees first), and when the file is not deployed — which is
    # now the normal state: the file lives in archive/2026-09-06_rc-direct-
    # settings/ and is copied back only for the Remote Control experiment.
    # Archiving it (not just flipping this default) is what stopped shells
    # started before the flip from un-gating sessions. Under the override,
    # routed models are unavailable — main model and subagents.
    # PREPENDED, never appended: a caller-supplied `--` terminator would
    # strand an appended option as prompt text — the same trap --channels
    # fell into.
    local _rc_subcmd=false
    if [[ "$_first_positional" == "remote-control" || "$_first_positional" == "rc" ]]; then
        _rc_subcmd=true
    fi
    local _rc_wanted=false
    if [[ "$_rc_subcmd" == true && "${CLAUDE_RC_OVERRIDE:-1}" != "0" ]]; then
        _rc_wanted=true
    elif [[ "$_is_session" == true && "${CLAUDE_RC_OVERRIDE:-0}" == "1" ]]; then
        _rc_wanted=true
    fi
    if [[ "$_rc_wanted" == true ]]; then
        local _rc_settings="$HOME/.claude/rc-direct-settings.json"
        # Missing file → skip silently: non-deployed machines must not break.
        if [[ -f "$_rc_settings" ]]; then
            local _add_rc=true _rc_prev="" _b
            for _b in "${args[@]}"; do
                if [[ "$_rc_prev" == "--model" ]]; then
                    _rc_prev=""
                    continue
                fi
                case "$_b" in
                    --) break ;;
                    -p|--print) _add_rc=false; break ;;
                    -v|--version|-h|--help)
                        if [[ "$_rc_subcmd" == false ]]; then _add_rc=false; break; fi ;;
                    --settings|--settings=*) _add_rc=false; break ;;
                    --model) _rc_prev="--model" ;;
                esac
            done
            if [[ "$_add_rc" == true ]]; then
                args=(--settings="$_rc_settings" "${args[@]}")
            fi
        fi
    fi

    # Task lists: the wrapper does NOT auto-generate an ID, deliberately.
    #
    # Claude Code already gives every session its own list when
    # CLAUDE_CODE_TASK_LIST_ID is unset — measured on 2026-08-28 from
    # ~/.claude/tasks/: 683 `session-<id>` lists it created itself, against 11
    # `<ts>_UTC_<dir>` lists from ~2 months of this wrapper auto-generating.
    # So the auto-generated ID bought nothing the platform wasn't already
    # doing, and cost a leak that no wrapper can close: the ID has to be
    # exported into the claude process for Claude Code to read it, and every
    # session that process spawns — the `claude agents` view included —
    # inherits its environment. That is a different path from the shell leak
    # fixed in 3359daf/57145e5, and it is not reachable from here.
    #
    # `-t <name>` is the ONE way to set a list deliberately. Anything else
    # inherited is removed from the child's environment, unconditionally.
    #
    # There is no "is this deliberate?" marker any more, because there is no
    # longer anything that could legitimately pass an ID in: `-t` sets its own,
    # and the claude-new/with/last helpers are gone. Every other inherited
    # value is residue — `source ~/.zshrc` cannot unset what an older wrapper
    # exported, so contaminated shells keep theirs until they die, and honoring
    # it is how the original cross-repo leak survived a re-source (2026-08-28).
    #
    # `env -u`, not `local +x` or `unset`: the value must be absent from the
    # CHILD's environment, and `local +x` does not shadow a globally exported
    # variable under bash (measured; deploy.sh sources these aliases into
    # ~/.bashrc, so bash is a real target). `env -u` removes it from the child
    # in both shells and leaves the calling shell untouched.
    #
    # NOTE this cannot reach sessions spawned by `claude daemon run` — those
    # inherit the daemon's environment, captured once when it started. See
    # claude/skills/spawn-session/SKILL.md for the diagnostic and the restart.
    #
    # ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN are stripped the same way, always.
    # An inherited key (typically a repo .envrc binding, e.g. the dotfiles
    # checkout's own) makes Claude Code prefer API-key auth over the claude.ai
    # login, which silently disables every claude.ai connector (Gmail, Drive,
    # Slack, Calendar) in that session and in everything it spawns — observed
    # 2026-09-02 on a daemon started from the dotfiles dir. Nothing the wrapper
    # launches needs the key in its environment: the approval classifier and
    # SessionStart probe resolve it themselves from config/secrets-global.conf
    # (claude/hooks/with-anthropic-key.sh). The model-router path (--model
    # gpt-5.6-sol) was not exercised with the key stripped; rc-direct sessions
    # blank the base URL anyway, so RC sessions never touched the router.
    local -a _strip_env=(-u CLAUDE_CODE_TASK_LIST_ID -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN -u CLAUDE_SIGNAL)
    if [[ -n "$task_name" ]]; then
        local _tl_timestamp
        _tl_timestamp=$(date -u +%Y%m%d_%H%M%S)
        # Function-local, so zsh and bash both unwind it on every exit
        # including a Ctrl-C mid-launch; nothing is left for the next launch.
        local -x CLAUDE_CODE_TASK_LIST_ID="${_tl_timestamp}_UTC_${task_name}"
        _strip_env=(-u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN -u CLAUDE_SIGNAL)
    fi
    local -a _tl_launch=(env "${_strip_env[@]}")

    # Coordinator mode is set here, per-invocation, rather than in the global
    # settings env block: there it was inherited by every `claude -p` child,
    # which then came up with no Read/Bash/Write at all. Prefixed rather than
    # exported so it does not leak into the calling shell's later processes.
    local _coord=1 _c
    if [[ "$_is_session" != true ]]; then
        _coord=0
    else
        for _c in "${args[@]}"; do
            case "$_c" in
                --) break ;;
                -p|--print) _coord=0; break ;;
            esac
        done
    fi

    activate_venv
    # Last command in each branch, so its exit status is the function's —
    # nothing to restore. `env` execs the binary from PATH, so this does not
    # re-enter this function.
    if [[ "$_coord" == 1 ]]; then
        CLAUDE_CODE_COORDINATOR_MODE=1 "${_tl_launch[@]}" claude "${args[@]}"
    else
        "${_tl_launch[@]}" claude "${args[@]}"
    fi
}
# Claude Code with the Signal channel: Note to Self plus paired contacts reach this
# session. Setup, unlock after reboot, pairing: `signal-channel --help`.
claude-signal() {
    signal-channel ping \
        || echo "claude-signal: the Signal daemon is not answering; run \`signal-channel unlock\` (starting anyway)" >&2
    CLAUDE_SIGNAL=1 claude "$@"
}
# Shadows /usr/bin/cc only when typed interactively; make and build scripts
# still find the C compiler on PATH. Use `command cc` for the compiler by hand.
alias cc='claude'
# Canonical skip-permissions launcher. ccy/ccd are kept as back-compat shims.
alias yolo='claude --dangerously-skip-permissions'
alias resume='claude --resume'
# NOT aliasing `continue` — it's a shell keyword; zsh expands aliases in command
# position even inside interactively-typed loops, so the alias would hijack them.
alias cont='claude --continue'
alias yn='yolo -t'  # yn <name>: yolo with task name
alias cad='claude agents --allow-dangerously-skip-permissions'

# Artifact dirs checked across worktree commands (port, remove, clean)
_CW_ARTIFACT_DIRS=(out logs data results experiments)

# Print "PID<TAB>command" for every process whose cwd is at or under $1.
#
# Removing a worktree does NOT kill processes running in it: they keep the
# deleted directory as their cwd and carry on. In 2026-08 a vLLM health-check
# poller outlived its worktree by 16 days and held a Modal H100 warm the whole
# time, $96/day, because nothing ever looked. Best effort -- a process owned by
# another user is invisible here, and that is fine: this is a warning, not a
# security boundary.
_cw_live_procs() {
  local target="${1:?_cw_live_procs: need a path}" pid cwd
  if [[ -d /proc/1 ]]; then
    for pid in /proc/[0-9]*; do
      cwd=$(readlink "$pid/cwd" 2>/dev/null) || continue
      # A process whose dir is already gone reads as "/path (deleted)".
      cwd="${cwd% (deleted)}"
      case "$cwd" in
        "$target"|"$target"/*)
          printf '%s\t%s\n' "${pid##*/}" \
            "$(tr '\0' ' ' <"$pid/cmdline" 2>/dev/null | cut -c1-70)" ;;
      esac
    done
  else
    # macOS/BSD: lsof is the only portable way to read another process's cwd.
    lsof -a -d cwd -Fpn 2>/dev/null | awk -v t="$target" '
      /^p/ { pid = substr($0, 2) }
      /^n/ { d = substr($0, 2); if (d == t || index(d, t "/") == 1) print pid }
    ' | while read -r pid; do
      printf '%s\t%s\n' "$pid" "$(ps -o args= -p "$pid" 2>/dev/null | cut -c1-70)"
    done
  fi
}

# worktree commands
_cw_launch() {
  # Shared implementation for cw/cwy — idempotent worktree launcher
  # Usage: _cw_launch [--yolo] [name] [extra args...]
  local yolo=false
  if [[ "$1" == "--yolo" ]]; then yolo=true; shift; fi

  local name=""
  if [[ $# -gt 0 && "$1" != -* ]]; then
    name="$1"; shift
  fi

  local extra=("$@")
  $yolo && extra=("--dangerously-skip-permissions" "${extra[@]}")

  # Resume existing worktree if it exists
  if [[ -n "$name" ]]; then
    local git_root
    git_root=$(git rev-parse --show-toplevel 2>/dev/null)
    if [[ -z "$git_root" ]]; then
      echo "cw: not in a git repository" >&2
      return 1
    fi
    local wt_path="$git_root/.claude/worktrees/$name"

    if [[ -d "$wt_path" ]]; then
      local session="worktree-$name"

      # Case 1: tmux session alive → attach/switch
      # Use = prefix for exact session name match (prevents prefix matching)
      if tmux has-session -t "=$session" 2>/dev/null; then
        echo "Attaching to session: $session"
        if [[ -n "$TMUX" ]]; then
          tmux switch-client -t "=$session"
        else
          tmux attach -t "=$session"
        fi
        return
      fi

      # Case 2: worktree exists, no tmux → create session, run claude (no --tmux)
      echo "Resuming worktree: $name"
      local cmd="claude"
      for arg in "${extra[@]}"; do
        cmd+=" $(printf '%q' "$arg")"
      done
      # `zsh -ic`, not a bare command string: tmux runs command strings under a
      # NON-interactive shell, which sources no aliases, so a bare `claude`
      # resolves to the raw binary and skips the claude() wrapper entirely —
      # no venv, no git-root cd, no channels, and no task-list scoping. Same
      # trap documented in claude/skills/spawn-session/SKILL.md.
      # UNSET, not blanked. The wrapper no longer regenerates from an empty
      # value, so `-e VAR=` would hand the session a literal empty list name
      # instead of letting Claude Code assign its own per-session list. Unset
      # inside the command is the only way to guarantee absence — tmux's `-e`
      # can set a variable but not remove one.
      local inner="unset CLAUDE_CODE_TASK_LIST_ID CLAUDE_CODE_TASK_LIST_PIN; $cmd; exec \$SHELL"
      # An interactive shell that can read this repo's aliases. zsh is the
      # normal case; bash is the fallback on bash-default hosts, where
      # deploy.sh has sourced config/aliases/*.sh into ~/.bashrc. Without this
      # guard, cw on a zsh-less host failed with no diagnostic.
      local login_sh=""
      if command -v zsh >/dev/null 2>&1; then login_sh=zsh
      elif command -v bash >/dev/null 2>&1; then login_sh=bash
      else
        echo "cw: neither zsh nor bash found — cannot launch through the claude() wrapper" >&2
        return 1
      fi
      # POSIX single-quote escaping, NOT printf '%q': tmux hands this string to
      # /bin/sh, which is dash on Debian/Ubuntu, and zsh's %q emits $'\t' for a
      # control character — which dash does not understand (measured: a tab in
      # an argument arrived as the literal characters "$tb"). Per-arg %q above
      # is fine because that layer is parsed by the inner zsh, not by sh.
      local shell_cmd sq_rep="'\\''"
      shell_cmd="$login_sh -ic '${inner//\'/$sq_rep}'"
      if [[ -n "$TMUX" ]]; then
        tmux new-session -d -s "$session" -c "$wt_path" "$shell_cmd"
        tmux switch-client -t "=$session"
      else
        tmux new-session -s "$session" -c "$wt_path" "$shell_cmd"
      fi
      return
    fi
  fi

  # Case 3: no existing worktree → create new (original behavior)
  local wt_args=("--worktree")
  [[ -n "$name" ]] && wt_args+=("$name")
  claude "${wt_args[@]}" --tmux "${extra[@]}"
}

cw() { _cw_launch "$@"; }
cwy() { _cw_launch --yolo "$@"; }

alias cwl='git worktree list'

cwport() {
  # Port gitignored artifacts from a worktree to main tree
  # Usage: cwport <name> [dirs...]
  #   cwport refactor-auth              # ports default dirs
  #   cwport refactor-auth out logs     # ports specific dirs
  local name="$1"
  if [[ -z "$name" ]]; then
    echo "Usage: cwport <worktree-name> [dirs...]"
    return 1
  fi
  shift

  local git_root
  git_root=$(git rev-parse --show-toplevel 2>/dev/null)
  if [[ -z "$git_root" ]]; then
    echo "cwport: not in a git repository" >&2
    return 1
  fi
  local wt_path="$git_root/.claude/worktrees/$name"
  if [[ ! -d "$wt_path" ]]; then
    echo "cwport: worktree not found: $wt_path" >&2
    return 1
  fi

  local dirs
  if [[ $# -gt 0 ]]; then
    dirs=("$@")
  else
    dirs=("${_CW_ARTIFACT_DIRS[@]}")
  fi
  local dest
  dest="$git_root/out/worktree-${name}-$(date -u +%Y%m%d_%H%M%S)"
  local ported=0

  for dir in "${dirs[@]}"; do
    if [[ -d "$wt_path/$dir" ]]; then
      mkdir -p "$dest"
      echo "Porting $dir/ → $dest/$dir/"
      cp -r "$wt_path/$dir" "$dest/$dir"
      ported=$(( ported + 1 ))
    fi
  done

  if [[ $ported -eq 0 ]]; then
    echo "No artifacts found in: ${dirs[*]}"
  else
    echo "Ported $ported dir(s) to $dest"
  fi
}

cwmerge() {
  # Merge a worktree branch into the parent branch
  # Works from main tree OR from inside a worktree (auto-detects)
  # Auto-aborts on conflict, suggests /merge-worktree skill for AI resolution
  # Usage: cwmerge [worktree-name]  (name optional when inside a worktree)
  local name="$1"
  local merge_dir=""

  # Auto-detect if we're inside a worktree
  local git_dir common_dir
  git_dir=$(git rev-parse --git-dir 2>/dev/null)
  common_dir=$(git rev-parse --git-common-dir 2>/dev/null)

  if [[ "$git_dir" != "$common_dir" ]]; then
    # We're inside a worktree — infer name from branch, merge into main tree
    if [[ -z "$name" ]]; then
      local current_branch
      current_branch=$(git rev-parse --abbrev-ref HEAD)
      name="${current_branch#worktree-}"
      if [[ "$name" == "$current_branch" ]]; then
        # Branch doesn't have worktree- prefix, use directory name
        name=$(basename "$(git rev-parse --show-toplevel)")
      fi
    fi
    # Find main worktree path (first entry in worktree list)
    merge_dir=$(git worktree list --porcelain | head -1 | sed 's/^worktree //')
    echo "Inside worktree — merging into main tree at $merge_dir"
  fi

  if [[ -z "$name" ]]; then
    echo "Usage: cwmerge <worktree-name>"
    echo "  (or run from inside a worktree to auto-detect)"
    return 1
  fi

  local branch="worktree-$name"
  if ! git rev-parse --verify "$branch" &>/dev/null; then
    echo "cwmerge: branch not found: $branch" >&2
    return 1
  fi

  # Determine target branch and merge directory
  local target_branch
  if [[ -n "$merge_dir" ]]; then
    target_branch=$(git -C "$merge_dir" rev-parse --abbrev-ref HEAD)
  else
    merge_dir=$(git rev-parse --show-toplevel)
    target_branch=$(git rev-parse --abbrev-ref HEAD)
  fi

  local ahead
  ahead=$(git rev-list --count "$target_branch..$branch" 2>/dev/null || echo 0)

  if [[ "$ahead" -eq 0 ]]; then
    echo "Already up to date ($branch has no new commits vs $target_branch)."
    return 0
  fi

  echo "Merging $branch ($ahead commit(s)) into $target_branch..."
  if git -C "$merge_dir" merge --no-edit "$branch"; then
    echo "Merged successfully."
  else
    git -C "$merge_dir" merge --abort
    echo "Conflict — merge aborted (repo is clean). Conflicting files:"
    git diff --name-only "$target_branch" "$branch"
    echo ""
    echo "To resolve with Claude:  /merge-worktree"
    echo "To resolve manually:     git -C $merge_dir merge worktree-$name"
    echo "To accept worktree version: git -C $merge_dir merge -X theirs worktree-$name"
    return 1
  fi
}

cwrm() {
  # Remove a Claude-created worktree: merge branch → remove dir → delete branch
  # Merges into current branch by default (use --no-merge to skip)
  # Warns if gitignored artifacts exist (use cwport first or --force)
  local force=false no_merge=false ignore_procs=false
  # ${1:-} throughout: a bare `cwrm` must reach its usage message, not die on
  # an unset parameter under `setopt no_unset`.
  while [[ "${1:-}" == --* ]]; do
    case "$1" in
      --force) force=true; shift ;;
      --no-merge) no_merge=true; shift ;;
      --ignore-procs) ignore_procs=true; shift ;;
      *) break ;;
    esac
  done

  local name="${1:-}"
  if [[ -z "$name" ]]; then
    echo "Usage: cwrm [--force] [--no-merge] [--ignore-procs] <worktree-name>"
    echo ""; cwl; return 1
  fi

  local git_root
  git_root=$(git rev-parse --show-toplevel 2>/dev/null)
  if [[ -z "$git_root" ]]; then
    echo "cwrm: not in a git repository" >&2
    return 1
  fi
  local wt_path="$git_root/.claude/worktrees/$name"
  if [[ ! -d "$wt_path" ]]; then
    echo "cwrm: worktree not found: $wt_path" >&2
    cwl; return 1
  fi

  # Check for gitignored artifacts
  if ! $force; then
    local artifacts=()
    for dir in "${_CW_ARTIFACT_DIRS[@]}"; do
      [[ -d "$wt_path/$dir" ]] && artifacts+=("$dir/")
    done
    if [[ ${#artifacts[@]} -gt 0 ]]; then
      echo "Warning: worktree has artifacts: ${artifacts[*]}"
      echo "  Port first: cwport $name"
      echo "  Or force:   cwrm --force $name"
      return 1
    fi
  fi

  # Live processes running inside the worktree. Deliberately NOT covered by
  # --force: that flag is about gitignored artifacts, which you lose on
  # purpose, whereas orphaning a running process is a different hazard and the
  # expensive one -- removal leaves it running against a deleted cwd where
  # nobody will look for it again. --ignore-procs is the explicit opt-out.
  if ! $ignore_procs; then
    local procs
    procs=$(_cw_live_procs "$wt_path")
    if [[ -n "$procs" ]]; then
      echo "Refusing to remove: processes are running in this worktree" >&2
      printf '%s\n' "$procs" | while IFS=$'\t' read -r pid cmd; do
        printf '  %-8s %s\n' "$pid" "$cmd" >&2
      done
      echo "  Stop them first, or: cwrm --ignore-procs $name" >&2
      return 1
    fi
  fi

  # Merge worktree branch into current branch (default)
  if ! $no_merge; then
    cwmerge "$name" || return 1
  fi

  echo "Removing worktree: $wt_path"
  if $force; then
    git worktree remove --force "$wt_path" && echo "Worktree removed."
  else
    git worktree remove "$wt_path" && echo "Worktree removed."
  fi

  local branch="worktree-$name"
  if git rev-parse --verify "$branch" &>/dev/null; then
    echo "Deleting branch: $branch"
    git branch -D "$branch"
  fi
}

cwclean() {
  # Remove clean worktrees (no uncommitted changes, no artifacts)
  # Usage: cwclean [--dry-run]
  local dry_run=false
  [[ "${1:-}" == "--dry-run" ]] && dry_run=true

  git worktree prune  # clean up metadata for deleted dirs

  local git_root
  git_root=$(git rev-parse --show-toplevel 2>/dev/null)
  if [[ -z "$git_root" ]]; then
    echo "cwclean: not in a git repository" >&2
    return 1
  fi
  local wt_dir="$git_root/.claude/worktrees"

  if [[ ! -d "$wt_dir" ]] || [[ -z "$(ls -A "$wt_dir" 2>/dev/null)" ]]; then
    echo "No Claude worktrees found."
    return 0
  fi

  local cleaned=0 skipped=0 name wt_status has_artifacts has_procs wt_path_nc
  for wt in "$wt_dir"/*/; do
    [[ ! -d "$wt" ]] && continue
    name=$(basename "$wt")
    wt_status="active"

    # Check if tmux session for this worktree is alive (= for exact match)
    if ! tmux has-session -t "=worktree-$name" 2>/dev/null; then
      if git -C "$wt" diff --quiet HEAD 2>/dev/null && \
         [[ -z "$(git -C "$wt" status --porcelain 2>/dev/null)" ]]; then
        wt_status="clean"
      else
        wt_status="dirty"
      fi
    fi

    has_artifacts=""
    for dir in "${_CW_ARTIFACT_DIRS[@]}"; do
      [[ -d "$wt/$dir" ]] && has_artifacts=" +artifacts"
    done

    # A worktree with something running in it is never "clean". Checked here
    # as well as in cwrm because cwclean calls `cwrm --force`, and a bare
    # refusal mid-loop would read as an error rather than a deliberate keep.
    # The glob gives a trailing slash; _cw_live_procs compares paths exactly.
    wt_path_nc="${wt%/}"
    has_procs=""
    [[ -n "$(_cw_live_procs "$wt_path_nc")" ]] && has_procs=" +procs"

    if [[ "$wt_status" == "clean" ]] && [[ -z "$has_artifacts$has_procs" ]]; then
      if $dry_run; then
        printf "  %-30s [would remove]\n" "$name"
      else
        cwrm --force --no-merge "$name"
      fi
      cleaned=$(( cleaned + 1 ))
    else
      printf "  %-30s [%s%s%s] — kept\n" "$name" "$wt_status" "$has_artifacts" "$has_procs"
      skipped=$(( skipped + 1 ))
    fi
  done

  if $dry_run; then
    echo "Would remove $cleaned worktree(s), keep $skipped."
  elif [[ $cleaned -gt 0 || $skipped -gt 0 ]]; then
    echo "Removed $cleaned, kept $skipped (dirty/active/has artifacts)."
  fi
}

# -------------------------------------------------------------------
# AI CLI Tools
# -------------------------------------------------------------------
# Health check for all AI CLI tools
alias ai-check='echo "Checking AI CLI tools..." && claude --version 2>/dev/null && gemini --version 2>/dev/null && codex --version 2>/dev/null'

# Start Codex without Claude Code's identity markers. A Codex started from inside
# a Claude Code session (`!codex`, a Bash tool call, or a terminal or tmux pane
# whose environment came from one) inherits CLAUDECODE and CLAUDE_CODE_ENTRYPOINT.
# Codex hands its own process environment to plugin hooks: `shell_environment_policy`
# reaches only the shell tool (codex-rs/hooks/src/registry.rs, rust-v0.172.0). So
# security-guidance's Stop hook then takes itself to be in Claude Code, prints a
# `metrics` field that Codex's closed Stop schema rejects, and every turn ends with
# "hook returned invalid stop hook JSON output". Without the markers it detects
# Codex through PLUGIN_ROOT and prints only standard fields. `env` resolves the
# real binary on PATH, not this function. Test: tests/test_codex_env_scrub.zsh
codex() {
  env -u CLAUDECODE -u CLAUDE_CODE_ENTRYPOINT codex "$@"
}

# Log sandbox denials for a command (macOS/Linux)
codex-denials() {
  if [ "$#" -eq 0 ]; then
    echo "Usage: codex-denials <command> [args...]"
    echo "Example: codex-denials git commit -m \"message\""
    return 1
  fi

  if [[ "$OSTYPE" == darwin* ]]; then
    local tmpdir=""
    if [ -w "$PWD" ]; then
      tmpdir="${PWD}/tmp/codex"
      mkdir -p "$tmpdir"
    fi
    TMPDIR="${tmpdir:-${TMPDIR:-/tmp}}" TEMP="${tmpdir:-${TEMP:-/tmp}}" TMP="${tmpdir:-${TMP:-/tmp}}" \
      command codex sandbox macos --full-auto --log-denials -- "$@"
  else
    command codex sandbox linux --log-denials -- "$@"
  fi
}

# claude-new / claude-last / claude-with / claude-tasks-list were removed on
# 2026-08-28. Claude Code gives every session its own task list already, so the
# helpers only existed to make two sessions share one — which zsh history says
# never actually happened (0 uses of claude-new/claude-last/`-t`, and the single
# claude-with was a bare invocation that just printed its usage). Meanwhile they
# were the last code able to set CLAUDE_CODE_TASK_LIST_ID, i.e. the only
# remaining way to reintroduce the cross-repo shared-list bug. `claude -t <name>`
# survives as the one deliberate spelling; it sets its own ID, which is why the
# CLAUDE_CODE_TASK_LIST_PIN marker could go too.

# Switch Claude Code account (full logout + login, not just restart)
alias claude-switch='claude auth logout && claude auth login'


ccusage() {
  if command -v bunx >/dev/null 2>&1; then
    bunx ccusage@latest "$@"
  elif command -v npx >/dev/null 2>&1; then
    npx ccusage@latest "$@"
  else
    echo "Error: Neither 'bunx' nor 'npx' is installed. Please install one to run 'ccusage'."
    return 1
  fi
}

# Update all AI CLI tools (delegates to update-ai-tools script)
alias ai-update='update-ai-tools'

# System package update + upgrade + cleanup (delegates to update-packages script)
# Detects: brew (macOS), apt/dnf/pacman (Linux)
alias pkg-update='update-packages'

# Auto-agent guard controls
alias auto-guard='auto-agent-guardctl status'
alias auto-approve='auto-agent-guardctl approve'
alias auto-disable='auto-agent-guardctl disable'
alias auto-enable='auto-agent-guardctl enable'
alias auto-trace='auto-agent-guardctl trace'

# Clean duplicate skills from Claude Code (plugin symlinks cause 2x entries)
alias clean-skill-dupes='"$DOT_DIR/scripts/cleanup/clean_plugin_symlinks.sh"'
