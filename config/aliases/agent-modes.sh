# aliases/agent-modes.sh — one Claude Code agent view per work mode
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
# pass through to `claude agents`, e.g. `av-admin --json --all`.

_av() {
    local dir=$1
    shift
    if [[ ! -d $dir ]]; then
        print -u2 "av: $dir does not exist"
        return 1
    fi
    (cd "$dir" && claude agents --cwd "$dir" "$@")
}

av-tools()    { _av "$HOME/code" "$@"; }
av-life()     { _av "$HOME/Documents" "$@"; }
av-admin()    { _av "$HOME/Documents/admin" "$@"; }
av-comms()    { _av "$HOME/Documents/comms" --add-dir "$HOME/vault" "$@"; }
av-health()   { _av "$HOME/Documents/health" "$@"; }
av-research() { _av "$HOME/projects" --add-dir "$HOME/vault/research" "$@"; }
