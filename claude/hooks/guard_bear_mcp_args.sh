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
(( $+commands[jq] )) || exit 0

MAX=10
MAX_CONTENT=3
HOOK_PATH='claude/hooks/guard_bear_mcp_args.sh'

# Line-granular writes (Yulong, 2026-12-14: agent writes "might override some
# manual edits ... usually a line"). A write that carries a span of his text back
# in can erase a line he typed since the agent's read. A transcript sweep of
# 7-14 Dec 2026 found 34 overwrite_note calls, 8 shell `bearcli overwrite` calls
# and 233 edit_note replace/delete edits whose find spanned several lines, all
# against a skill rule that said not to. So writes are held to one line:
#   overwrite_note                  blocked
#   edit_note replace / delete      find may span one line (one trailing newline ok)
#   Bash `bearcli overwrite`        blocked
# Inserts (insertAfter / insertBefore, append_to_note) are never limited.
# Pass: when Yulong asks for a rewrite of one note, `touch $ALLOW_DIR/allow-<note-id>`
# lifts these checks for that note for ALLOW_TTL seconds.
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

Yulong edits Bear notes while agents write to them. A write that carries a span of his text back in can erase a line he typed after your read, so agent writes to a note are one line at a time.

Do this:
- Add text with insertAfter / insertBefore on a short anchor; those are never limited.
- Change text one line at a time: one edit per line, every edit in the edits array of ONE edit_note call, each find a single line. Re-read the section right before the call.
- To remove a block Claude wrote, delete it line by line in that one call.
- Only if Yulong asked in this conversation for a rewrite or restructure of this note: touch $ALLOW_DIR/allow-$id (lifts this check for that note for $(( ALLOW_TTL / 60 )) minutes), then retry. overwrite_note must pass the note's id, not its title."
    exit 2
}

tool=$(print -r -- "$input" | jq -r '.tool_name // ""' 2>/dev/null) || exit 0

if [[ $tool == Bash ]]; then
    cmd=$(print -r -- "$input" | jq -r '.tool_input.command // ""' 2>/dev/null) || exit 0
    [[ $cmd =~ 'bearcli[[:space:]]+overwrite' ]] || exit 0
    for id in ${(f)"$(print -r -- "$cmd" | grep -oE '[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}')"}; do
        rewrite_allowed $id && exit 0
    done
    block_rewrite "bearcli overwrite replaces a whole note or section" ""
fi

[[ $tool == mcp__*[Bb]ear__* ]] || exit 0
name=${tool##*__}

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
(( $+ALLOWED[$name] )) || exit 0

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
        edit_note)
            wide=$(print -r -- "$input" | jq -r '
                [.tool_input.edits[]?
                 | select(has("replace") or .delete == true)
                 | (.find // "") | sub("\n$"; "") | select(test("\n"))] | length' 2>/dev/null) || exit 0
            (( wide > 0 )) && ! rewrite_allowed $note_id &&
                block_rewrite "edit_note has $wide replace/delete edit(s) whose find spans more than one line" "$note_id" ;;
    esac
    exit 0
fi

print -u2 -r -- "Blocked: $tool (${(j:; :)reasons}).

Bear silently ignores an argument it does not know, so a guessed name turns a section read into a whole-note read, or a section edit into a whole-note edit. An unlimited search returns metadata for every matching note.

Do this:
- Load the schema before the first call: ToolSearch \"select:$tool\". Load the \`bear\` skill too (Read playbook: get_note for size, read_note_outline, then read_note_content with address=).
- Find a note by name with search_notes(query=\"@title \\\"exact words\\\"\", limit=5), not loose common words.
- If Bear has really added this argument, add it to ALLOWED in $HOOK_PATH."
exit 2
