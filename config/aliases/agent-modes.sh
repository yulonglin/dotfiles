# aliases/agent-modes.sh — claude-<mode>: one Claude Code agent view per work mode
#
# `claude agents --cwd <path>` lists only sessions started under <path>, and it
# takes a single path (a second --cwd replaces the first), so each mode is one
# directory tree. The trees, chosen from a survey of 90 days of sessions
# (2026-12-03):
#
#   ~/code       tooling   dotfiles, attention-analyser
#   ~/Documents  life      admin, comms, health (av-life shows all three)
#   ~/vault/research  research  write-ups and notes; ~/projects (data, runs)
#                               joins as an extra dir. A machine without the
#                               vault (the hn server) uses ~/projects instead.
#
# Assumed, not yet verified: a session dispatched from the view starts in the
# shell's directory (check: run claude-research from a subfolder of the vault
# and see where the new session lands). Run from
# inside the tree, the alias stays put, so new sessions start where you are;
# run from outside it, the alias moves into the tree first, since a session
# started elsewhere would not show in the filtered view. Extra arguments pass
# through to `claude agents`, e.g. `claude-admin --json --all`.

_claude_mode_view() {
    local dir=$1
    shift
    if [[ ! -d $dir ]]; then
        print -u2 "claude-mode: $dir does not exist"
        return 1
    fi
    # No ( ... ) subshell: a forked zsh became the pane's foreground process,
    # so Rex showed the tab as a plain shell instead of Claude Code. Running in
    # the current shell lets the claude() wrapper (config/aliases/claude.sh)
    # launch the binary directly as the foreground job. `exec claude` in the
    # subshell was tried first (#455) and dropped: exec skips that wrapper and
    # with it the ANTHROPIC_API_KEY strip. cd back afterwards, since the
    # subshell no longer contains it.
    local prev=$PWD rc
    if [[ $PWD != "$dir" && $PWD != "$dir"/* ]]; then
        builtin cd "$dir" || return
    fi
    claude agents --cwd "$dir" "$@"
    rc=$?
    builtin cd "$prev"
    return $rc
}

# claude-tools is taken (custom_bins/claude-tools), hence claude-tooling.
# The trailing comment on each line is what `claude-aliases` prints for it.
claude-tooling()  { _claude_mode_view "$HOME/code" "$@"; }  # dotfiles and tool repos (~/code)
claude-dotfiles() { _claude_mode_view "${DOT_DIR:-$HOME/code/dotfiles}" "$@"; }  # this dotfiles repo only, worktrees included
claude-life()     { _claude_mode_view "$HOME/Documents" "$@"; }  # all life admin: admin, comms, health (~/Documents)
claude-admin()    { _claude_mode_view "$HOME/Documents/admin" "$@"; }  # taxes, bills, forms, official paperwork (~/Documents/admin)
claude-comms()    { _claude_mode_view "$HOME/Documents/comms" --add-dir "$HOME/vault" "$@"; }  # emails and messages (~/Documents/comms)
claude-health()   { _claude_mode_view "$HOME/Documents/health" "$@"; }  # health and medical (~/Documents/health)
claude-research() { _claude_research_view "$@"; }  # experiments, write-ups, Bear notes (~/vault/research)

_claude_research_view() {
    local home=$HOME/vault/research extra=$HOME/projects
    if [[ ! -d $home ]]; then
        home=$HOME/projects extra=
    fi
    _claude_mode_view "$home" ${extra:+--add-dir} ${extra:+$extra} "$@"
}

_CLAUDE_MODES_FILE=${${(%):-%x}:A}

# claude-aliases — print every claude-* shortcut with what it is for, read
# from the sources themselves so the list cannot drift: the mode views above
# (their trailing comments), claude-* shell aliases, and the header comment of
# each custom_bins/claude-* command.
claude-aliases() {
    # Section headers bold magenta, names bold cyan, folders blue, notes dim.
    # Emoji mark the headers only, so the name columns stay aligned.
    local h='' n='' p='' d='' r=''
    if [[ -t 1 && -z ${NO_COLOR:-} ]]; then
        h=$'\e[1;35m' n=$'\e[1;36m' p=$'\e[34m' d=$'\e[2m' r=$'\e[0m'
    fi
    local line name desc dir f

    print "🗂️  ${h}Agent views by work mode${r}  ${d}open the session list for one kind of work${r}"
    while IFS= read -r line; do
        name=${line%%\(*}
        desc=${line##*\#[[:space:]]}
        dir=
        if [[ $desc == *' ('*')' ]]; then
            dir=${${desc##* \(}%\)}
            desc=${desc% \(*}
        fi
        printf '  %s%-18s%s %s  %s%s%s\n' "$n" "$name" "$r" "$desc" "$p" "$dir" "$r"
    done < <(grep -E '^claude-[a-z-]+\(\).*# ' "$_CLAUDE_MODES_FILE")

    print "\n⌨️  ${h}Shell aliases${r}"
    for name in ${(ok)aliases[(I)claude-*]}; do
        printf '  %s%-18s%s %s%s%s\n' "$n" "$name" "$r" "$d" "${aliases[$name]}" "$r"
    done

    print "\n🛠️  ${h}Commands${r}  ${d}custom_bins; run one with --help for detail${r}"
    for f in "$DOT_DIR"/custom_bins/claude-*(N); do
        name=${f:t}
        [[ $name == *-(darwin|linux)-* ]] && continue
        desc=$(sed -n '2,8p' "$f" | grep -m1 -E '^[[:space:]]*(#|""")' )
        desc=${desc#*(\#|\"\"\")}
        desc=${desc#"${desc%%[![:space:]]*}"}
        desc=${desc#$name — }
        desc=${desc%.}
        printf '  %s%-24s%s %s\n' "$n" "$name" "$r" "$desc"
    done
}
