#!/usr/bin/env zsh
# PreToolUse hook for the Bear MCP: refuse a guessed argument, and an uncapped search.
#
# The Bear server ignores an argument it does not know instead of rejecting it.
# On 2026-10-08 an agent that had not loaded the schema passed `section=` to
# read_note_content three times; each call returned the whole 43 KB note.
# On edit_note the same slip would widen a find/replace from one section to the
# whole note. search_notes and list_notes with no `limit` returned 98 and 67
# notes of metadata for a lookup that needed three titles.
#
# Contract (same as block_bulky_mcp_search.sh): exit 0 = allow; exit 2 = block,
# reason on stderr.
#
# Checks:
#   every tool in ALLOWED   argument keys must be in its allowlist
#   search_notes, list_notes  limit set, 0..MAX; includeContent needs limit <= MAX_CONTENT
#
# The allowlists copy the bear-mcp schemas as of 2026-10-08. When Bear adds a
# parameter, add it here; a legitimate call blocked by a stale list says so.

input=$(cat)
# This hook also runs on every Bash call; leave at once when Bear is not named.
[[ $input == *[Bb]ear* ]] || exit 0
(( $+commands[jq] )) || exit 0

MAX=10
MAX_CONTENT=3
HOOK_PATH='claude/hooks/guard_bear_mcp_args.sh'

# No whole-note or whole-section rewrites (Yulong, 2026-12-14: agent writes
# "might override some manual edits ... usually a line"). An overwrite carries a
# snapshot of his text back in, so it erases what he typed after that snapshot
# was composed; baseHash catches only a hash older than his edit, not content
# composed from an older read. A transcript sweep of 7-14 Dec 2026 found 34
# overwrite_note calls and 8 shell `bearcli overwrite` calls against a skill rule
# that said not to. So:
#   overwrite_note             blocked
#   Bash `bearcli overwrite`   blocked (only bearcli in command position)
# edit_note is left alone: its find is compare-and-swap on the matched span, so
# it fails rather than clobbers when he typed inside that span after the read.
# Pass: when Yulong asks for a rewrite of one note, a fresh
# $ALLOW_DIR/allow-<note-id> lifts the block for that note for ALLOW_TTL seconds.
ALLOW_DIR=${BEAR_GUARD_ALLOW_DIR:-$HOME/.cache/bear-guard}
ALLOW_TTL=600
zmodload -F zsh/stat b:zstat 2>/dev/null
zmodload zsh/datetime 2>/dev/null

rewrite_allowed() {  # $1 = note id
    local f=$ALLOW_DIR/allow-$1 mtime
    [[ -n $1 && -f $f ]] || return 1
    mtime=$(zstat +mtime -- $f 2>/dev/null) || return 1
    (( EPOCHSECONDS - mtime < ALLOW_TTL ))
}

block_rewrite() {  # $1 = what was refused, $2 = note id or ""
    local id=${2:-<note-id>}
    print -u2 -r -- "Blocked: $1.

Yulong edits Bear notes while agents write to them. An overwrite carries a snapshot of his text back in, so it erases a line he typed after that snapshot.

Do this:
- Add text with edit_note insertAfter / insertBefore on a short anchor.
- Change or remove text with edit_note replace / delete, every edit for the change in ONE call's edits array, each find the smallest span that is still unique. Re-read the section right before the call.
- Only if Yulong asked in this conversation for a rewrite or restructure of this note: mkdir -p $ALLOW_DIR && touch $ALLOW_DIR/allow-$id (lifts this block for that note for $(( ALLOW_TTL / 60 )) minutes), then retry. Pass the note's id, not its title."
    exit 2
}

# Hold-off while Yulong is typing (Yulong, 2026-12-15: a hand-typed line goes
# missing when he is typing in the note at the moment an agent writes to it).
# Any write, even a one-line insert, makes Bear reload the open note, and a line
# still in his editor's unsaved buffer can be lost. So a write waits while the
# target note is the one open in Bear and was saved under HOLD seconds ago.
# `bearcli app get-selection` answers in ~45 ms; any failure lets the write go.
HOLD=${BEAR_GUARD_HOLD:-20}

typing_guard() {  # $1 = target id, $2 = target title, $3 = shell command ("" for MCP)
    local sel oid otitle omod saved age
    if [[ -n ${BEAR_GUARD_SELECTION_JSON+x} ]]; then
        sel=$BEAR_GUARD_SELECTION_JSON                 # tests inject the open note
    else
        (( $+commands[bearcli] )) || return 0
        sel=$(bearcli app get-selection --format json --fields id,title,modified 2>/dev/null) || return 0
    fi
    IFS=$'\t' read -r oid otitle omod < <(print -r -- "$sel" |
        jq -r '[.id // "", .title // "", .modified // ""] | @tsv' 2>/dev/null) || return 0
    [[ -n $oid && -n $omod ]] || return 0
    [[ ( -n $1 && $1 == $oid ) || ( -n $2 && $2 == $otitle ) || ( -n $3 && $3 == *$oid* ) ]] || return 0
    saved=$(export TZ=UTC; strftime -r '%Y-%m-%dT%H:%M:%SZ' "$omod" 2>/dev/null) || return 0
    age=$(( EPOCHSECONDS - saved ))
    (( age >= 0 && age < HOLD )) || return 0
    print -u2 -r -- "Blocked: Yulong is typing in this note right now (it is open in Bear and was saved ${age}s ago).

A write to the note open in Bear makes Bear reload it, and the line he is typing can be lost.

Do this:
- Wait until the note has had no save for ${HOLD}s, then re-read the section and retry. To wait, use Monitor with an until-loop on: bearcli show $oid --format json --fields modified
- Or do other work first and come back to this write."
    exit 2
}

tool=$(print -r -- "$input" | jq -r '.tool_name // ""' 2>/dev/null) || exit 0

if [[ $tool == Bash ]]; then
    cmd=$(print -r -- "$input" | jq -r '.tool_input.command // ""' 2>/dev/null) || exit 0
    # Only bearcli in command position (start, or after ; & | ( ` or a newline),
    # so a commit message or a grep that names the command is not refused.
    local_sep=$'[;&|(`\n]'
    pat="(^|${local_sep})[[:space:]]*([^[:space:];&|]*/)?bearcli[[:space:]]+overwrite([[:space:]]+([^[:space:];&|)]+))?"
    typeset -a ids
    rest=$cmd
    while [[ $rest =~ $pat ]]; do
        rest=${rest[MEND+1,-1]}
        [[ ${match[4]} == (-h|--help) ]] && continue   # a help lookup writes nothing
        ids+=("${match[4]}")
    done
    if (( $#ids )); then
        (( $#ids > 1 )) && block_rewrite "this command runs bearcli overwrite more than once" ""
        rewrite_allowed "${ids[1]}" || block_rewrite "bearcli overwrite replaces a whole note or section" "${ids[1]}"
    fi
    wpat="(^|${local_sep})[[:space:]]*([^[:space:];&|]*/)?bearcli[[:space:]]+(edit|append|overwrite|attachments[[:space:]]+(add|delete)|tags[[:space:]]+(add|remove))[[:space:]]+[^-]"
    [[ $cmd =~ $wpat ]] && typing_guard "" "" "$cmd"
    exit 0
fi

[[ $tool == mcp__*[Bb]ear__* ]] || exit 0
name=${tool##*__}

# Every tool that changes a note's text waits while Yulong is typing in it.
typeset -a WRITE_TOOLS=(edit_note overwrite_note append_to_note add_tags remove_tags
                        add_attachment_from_url delete_attachment)
if (( ${WRITE_TOOLS[(Ie)$name]} )); then
    target=$(print -r -- "$input" | jq -r '[.tool_input.id // "", .tool_input.title // ""] | @tsv' 2>/dev/null)
    write_id=${target%%$'\t'*} write_title=${target#*$'\t'}
fi

typeset -A ALLOWED=(
    get_note          'id title includeContent'
    read_note_content 'id title address offset limit'
    read_note_outline 'id title address'
    search_in_note    'id title address string context limit'
    search_notes      'query includeContent limit location offset sort'
    list_notes        'includeContent limit location offset sort tag'
    edit_note         'id title address edits expectedRemovedAttachments'
    overwrite_note    'id title address baseHash content expectedRemovedAttachments'
    append_to_note    'id title address content position'
    create_note       'title content tags ifNotExists'
)
if (( ! $+ALLOWED[$name] )); then
    [[ -n ${target+x} ]] && typing_guard "$write_id" "$write_title" ""
    exit 0
fi

allowed=${ALLOWED[$name]}
keys=$(print -r -- "$input" | jq -r '(.tool_input // {}) | keys[]' 2>/dev/null) || exit 0

typeset -a unknown reasons
for k in ${(f)keys}; do
    (( ${${=allowed}[(Ie)$k]} )) || unknown+=$k
done
(( $#unknown )) && reasons+="unknown argument(s) ${(j:, :)unknown}; $name takes only: ${allowed// /, }"

if [[ $name == search_notes || $name == list_notes ]]; then
    cap=$(print -r -- "$input" | jq -r --argjson max $MAX --argjson maxc $MAX_CONTENT '
        .tool_input.limit as $n
        | (.tool_input.includeContent == true) as $c
        | if $n == null then "limit is unset; pass limit <= \($max) (0 returns only the count)"
          elif ($n | type) != "number" or ($n | floor) != $n then "limit is \($n | tojson); pass an integer limit <= \($max)"
          elif $n < 0 or $n > $max then "limit is \($n); pass limit <= \($max)"
          elif $c and $n > $maxc then "includeContent with limit \($n); pass limit <= \($maxc) when pulling note bodies"
          else "" end' 2>/dev/null) || exit 0
    [[ -n $cap ]] && reasons+=$cap
fi

if (( ! $#reasons )); then
    note_id=$(print -r -- "$input" | jq -r '.tool_input.id // ""' 2>/dev/null)
    case $name in
        overwrite_note)
            rewrite_allowed $note_id || block_rewrite "overwrite_note replaces a whole note or section" "$note_id" ;;
    esac
    [[ -n ${target+x} ]] && typing_guard "$write_id" "$write_title" ""
    exit 0
fi

print -u2 -r -- "Blocked: $tool (${(j:; :)reasons}).

Bear silently ignores an argument it does not know, so a guessed name turns a section read into a whole-note read, or a section edit into a whole-note edit. An unlimited search returns metadata for every matching note.

Do this:
- Load the schema before the first call: ToolSearch \"select:$tool\". Load the \`bear\` skill too (Read playbook: get_note for size, read_note_outline, then read_note_content with address=).
- Find a note by name with search_notes(query=\"@title \\\"exact words\\\"\", limit=5), not loose common words.
- If Bear has really added this argument, add it to ALLOWED in $HOOK_PATH."
exit 2
