#!/usr/bin/env zsh
# Tests for guard_bear_mcp_args.sh hook
# Run: zsh ~/.claude/hooks/test_guard_bear_mcp_args.sh

# Resolve the hook NEXT TO this test, not through $HOME (see test_block_email_send.sh).
HOOK="${0:A:h}/guard_bear_mcp_args.sh"
PASS=0
FAIL=0

test_case() {
    local description=$1 input=$2 expected_exit=$3 actual_exit=0
    print -rn -- "$input" | zsh "$HOOK" >/dev/null 2>&1 || actual_exit=$?
    if (( actual_exit == expected_exit )); then
        print "  PASS: $description (exit $actual_exit)"
        (( PASS++ ))
    else
        print "  FAIL: $description (expected exit $expected_exit, got $actual_exit)"
        (( FAIL++ ))
    fi
}

B=mcp__plugin_bear-mcp_bear__

# Pass files for the line-granular write checks live in a scratch dir:
# allow-OK and allow-$OKID are fresh, allow-OLD is past the 10-minute window.
export BEAR_GUARD_ALLOW_DIR=$(mktemp -d "${TMPDIR:-/tmp}/bear-guard-test.XXXXXX") || exit 1
trap 'rm -rf -- $BEAR_GUARD_ALLOW_DIR' EXIT
OKID=11111111-2222-3333-4444-555555555555
touch $BEAR_GUARD_ALLOW_DIR/allow-OK $BEAR_GUARD_ALLOW_DIR/allow-$OKID
touch -t 202001010000 $BEAR_GUARD_ALLOW_DIR/allow-OLD

# The typing hold-off asks Bear which note is open. Tests never ask the real app:
# by default no note is open; typing_case sets the open note for one call.
export BEAR_GUARD_SELECTION_JSON='{}'
NOW_ISO=$(date -u +%Y-%m-%dT%H:%M:%SZ)
OLD_ISO=2026-01-01T00:00:00Z
typing_case() {  # $1 description, $2 open-note json, $3 input, $4 expected exit
    BEAR_GUARD_SELECTION_JSON=$2 test_case "$1" "$3" "$4"
}
OPEN_NOW='{"id":"OPEN-1","title":"Open Note","modified":"'$NOW_ISO'"}'
OPEN_OLD='{"id":"OPEN-1","title":"Open Note","modified":"'$OLD_ISO'"}'

print "=== SHOULD BLOCK (exit 2) ==="

test_case "overwrite_note on a note with no pass file" \
    '{"tool_name":"'${B}'overwrite_note","tool_input":{"id":"X","baseHash":"h","content":"# T"}}' 2

test_case "overwrite_note of one section" \
    '{"tool_name":"'${B}'overwrite_note","tool_input":{"id":"X","address":"## A","baseHash":"h","content":"## A\nx"}}' 2

test_case "overwrite_note with a stale pass file" \
    '{"tool_name":"'${B}'overwrite_note","tool_input":{"id":"OLD","baseHash":"h","content":"# T"}}' 2

test_case "overwrite_note by title only" \
    '{"tool_name":"'${B}'overwrite_note","tool_input":{"title":"OK","baseHash":"h","content":"# T"}}' 2

test_case "bearcli overwrite at the end of a pipe" \
    '{"tool_name":"Bash","tool_input":{"command":"bearcli cat X | sed s/a/b/ | bearcli overwrite 9F3A1B2C-0000-4000-8000-000000000001 --base h"}}' 2

test_case "bearcli overwrite by full path after &&" \
    '{"tool_name":"Bash","tool_input":{"command":"cd x && /usr/local/bin/bearcli overwrite --title T < f.md"}}' 2

test_case "bearcli overwrite inside \$(...)" \
    '{"tool_name":"Bash","tool_input":{"command":"echo $(bearcli overwrite X < f.md)"}}' 2

test_case "two overwrites, only the first has a pass" \
    '{"tool_name":"Bash","tool_input":{"command":"bearcli overwrite '${OKID}' < a.md; bearcli overwrite 9F3A1B2C-0000-4000-8000-000000000001 < b.md"}}' 2

test_case "bearcli overwrite on its own line of a script" \
    '{"tool_name":"Bash","tool_input":{"command":"set -e\nbearcli overwrite X < f.md"}}' 2

test_case "read_note_content with guessed section= (the 2026-10-08 incident)" \
    '{"tool_name":"'${B}'read_note_content","tool_input":{"id":"X","section":"## TL;DR"}}' 2

test_case "edit_note with guessed section= (would edit the whole note)" \
    '{"tool_name":"'${B}'edit_note","tool_input":{"id":"X","section":"## Tasks","edits":[{"find":"a","replace":"b"}]}}' 2

test_case "search_notes with guessed term= and no limit" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"term":"working with me"}}' 2

test_case "search_notes with no limit" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"query":"research update"}}' 2

test_case "search_notes limit 50" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"query":"x","limit":50}}' 2

test_case "search_notes includeContent with limit 10" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"query":"x","limit":10,"includeContent":true}}' 2

test_case "search_notes limit as a string" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"query":"x","limit":"5"}}' 2

test_case "search_notes fractional limit" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"query":"x","limit":1.5}}' 2

test_case "list_notes with no limit" \
    '{"tool_name":"'${B}'list_notes","tool_input":{"tag":"wen"}}' 2

test_case "overwrite_note with guessed hash= instead of baseHash" \
    '{"tool_name":"'${B}'overwrite_note","tool_input":{"id":"X","hash":"h","content":"# T"}}' 2

test_case "legacy mcp__Bear__ prefix is guarded too" \
    '{"tool_name":"mcp__Bear__read_note_content","tool_input":{"id":"X","section":"## A"}}' 2

typing_case "edit_note insert into the note being typed in (by id)" "$OPEN_NOW" \
    '{"tool_name":"'${B}'edit_note","tool_input":{"id":"OPEN-1","edits":[{"find":"## A","insertAfter":"\nx"}]}}' 2

typing_case "append_to_note to the note being typed in (by title)" "$OPEN_NOW" \
    '{"tool_name":"'${B}'append_to_note","tool_input":{"title":"Open Note","content":"x"}}' 2

typing_case "add_tags on the note being typed in" "$OPEN_NOW" \
    '{"tool_name":"'${B}'add_tags","tool_input":{"id":"OPEN-1","tags":["x"]}}' 2

typing_case "bearcli edit on the note being typed in" "$OPEN_NOW" \
    '{"tool_name":"Bash","tool_input":{"command":"bearcli edit OPEN-1 --find a --insert-after b"}}' 2

print
print "=== SHOULD ALLOW (exit 0) ==="

typing_case "edit_note on the open note, last saved long ago" "$OPEN_OLD" \
    '{"tool_name":"'${B}'edit_note","tool_input":{"id":"OPEN-1","edits":[{"find":"a","replace":"b"}]}}' 0

typing_case "edit_note on another note while one is being typed in" "$OPEN_NOW" \
    '{"tool_name":"'${B}'edit_note","tool_input":{"id":"OTHER","edits":[{"find":"a","replace":"b"}]}}' 0

typing_case "reading the note being typed in" "$OPEN_NOW" \
    '{"tool_name":"'${B}'read_note_content","tool_input":{"id":"OPEN-1"}}' 0

typing_case "bearcli cat of the note being typed in" "$OPEN_NOW" \
    '{"tool_name":"Bash","tool_input":{"command":"bearcli cat OPEN-1"}}' 0

typing_case "Bear app unreachable (empty selection) lets the write go" "" \
    '{"tool_name":"'${B}'edit_note","tool_input":{"id":"OPEN-1","edits":[{"find":"a","replace":"b"}]}}' 0


test_case "read_note_content with address" \
    '{"tool_name":"'${B}'read_note_content","tool_input":{"id":"X","address":"## TL;DR"}}' 0

test_case "read_note_content byte slice" \
    '{"tool_name":"'${B}'read_note_content","tool_input":{"id":"X","offset":0,"limit":4000}}' 0

test_case "read_note_outline by title" \
    '{"tool_name":"'${B}'read_note_outline","tool_input":{"title":"Day List"}}' 0

test_case "get_note metadata" \
    '{"tool_name":"'${B}'get_note","tool_input":{"id":"X"}}' 0

test_case "search_notes @title limit 5" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"query":"@title \"working with\"","limit":5}}' 0

test_case "search_notes count only (limit 0)" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"query":"x","limit":0}}' 0

test_case "search_notes includeContent limit 3" \
    '{"tool_name":"'${B}'search_notes","tool_input":{"query":"x","limit":3,"includeContent":true}}' 0

test_case "list_notes limit 10 by tag" \
    '{"tool_name":"'${B}'list_notes","tool_input":{"tag":"wen","limit":10,"sort":"modified:desc"}}' 0

test_case "edit_note with address and edits" \
    '{"tool_name":"'${B}'edit_note","tool_input":{"id":"X","address":"## Tasks","edits":[{"find":"a","replace":"b","all":true}]}}' 0

test_case "overwrite_note with baseHash, pass file fresh" \
    '{"tool_name":"'${B}'overwrite_note","tool_input":{"id":"OK","baseHash":"h","content":"# T"}}' 0

test_case "edit_note multi-line replace (find is compare-and-swap, not limited)" \
    '{"tool_name":"'${B}'edit_note","tool_input":{"id":"X","edits":[{"find":"- a\n- b","replace":"- a"}]}}' 0

test_case "edit_note multi-line delete" \
    '{"tool_name":"'${B}'edit_note","tool_input":{"id":"X","edits":[{"find":"p1\n\np2\n","delete":true}]}}' 0

test_case "bearcli overwrite with a fresh pass file for its id" \
    '{"tool_name":"Bash","tool_input":{"command":"bearcli overwrite '${OKID}' --base h < f.md"}}' 0

test_case "bearcli edit (not overwrite) passes" \
    '{"tool_name":"Bash","tool_input":{"command":"bearcli edit X --find a --replace b"}}' 0

test_case "commit message that names bearcli overwrite" \
    '{"tool_name":"Bash","tool_input":{"command":"git commit -m \"guard: block bearcli overwrites\""}}' 0

test_case "bearcli overwrite --help and -h" \
    '{"tool_name":"Bash","tool_input":{"command":"bearcli overwrite --help | head; bearcli overwrite -h"}}' 0

test_case "grep for bearcli overwrite" \
    '{"tool_name":"Bash","tool_input":{"command":"rg -n \"bearcli overwrite\" claude/"}}' 0

test_case "append_to_note with position" \
    '{"tool_name":"'${B}'append_to_note","tool_input":{"id":"X","content":"- [ ] a","position":"end"}}' 0

test_case "create_note" \
    '{"tool_name":"'${B}'create_note","tool_input":{"title":"T","content":"b","tags":["x"]}}' 0

test_case "unlisted Bear tool passes" \
    '{"tool_name":"'${B}'list_tags","tool_input":{"anything":1}}' 0

test_case "non-Bear tool passes" \
    '{"tool_name":"Bash","tool_input":{"command":"ls"}}' 0

test_case "empty input" '' 0

test_case "malformed JSON" 'not json' 0

print
print "Results: $PASS passed, $FAIL failed"
(( FAIL == 0 ))
