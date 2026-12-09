# aliases/agent-modes.sh — claude-<mode>: one Claude Code agent view per work mode
#
# `claude agents --cwd <path>` lists only sessions started under <path>, and it
# takes a single path (a second --cwd replaces the first), so each mode is one
# directory tree. The trees, chosen from a survey of 90 days of sessions
# (2026-12-03):
#
#   ~/code       tooling   dotfiles, attention-analyser
#   ~/Documents  life      admin, comms, health (av-life shows all three)
#   ~/projects   research  same path on the hn server
#
# Each alias first changes into its tree, because whether a session dispatched
# from a filtered view starts in that tree was not verified. Extra arguments
# pass through to `claude agents`, e.g. `claude-admin --json --all`.

_claude_mode_view() {
    local dir=$1
    shift
    if [[ ! -d $dir ]]; then
        print -u2 "claude-mode: $dir does not exist"
        return 1
    fi
    # `exec` replaces the subshell with claude, so the pane's foreground
    # process is claude itself rather than a forked zsh. Rex (and anything
    # else that reads the foreground process) then shows it as Claude Code,
    # not as a plain shell. Without it zsh keeps the subshell alive as the
    # process-group leader.
    (cd "$dir" && exec claude agents --cwd "$dir" "$@")
}

# claude-tools is taken (custom_bins/claude-tools), hence claude-tooling.
claude-tooling()  { _claude_mode_view "$HOME/code" "$@"; }
claude-life()     { _claude_mode_view "$HOME/Documents" "$@"; }
claude-admin()    { _claude_mode_view "$HOME/Documents/admin" "$@"; }
claude-comms()    { _claude_mode_view "$HOME/Documents/comms" --add-dir "$HOME/vault" "$@"; }
claude-health()   { _claude_mode_view "$HOME/Documents/health" "$@"; }
claude-research() { _claude_mode_view "$HOME/projects" --add-dir "$HOME/vault/research" "$@"; }
