#!/usr/bin/env bash
# Global PreToolUse hook for the Artifact tool: BLOCKS publishing an HTML page
# that lacks the comment layer.
#
# the `artifact-writing` skill: comments on a page Yulong reviews must be
# exportable. Pages are commented on with the viewer's native comments. An
# md2artifact page passes on its own marker. A hand-built page gets the
# copy-comments layer from `comment-export page <file>`; without it the publish
# is refused. The older select-to-comment layer (`annotate-html`) still passes.
#
# Gated: only `action` absent or "publish", and only a `file_path` ending in
# .html. Markdown publishes and every other action (read, list, comments,
# reply, watch, upload_asset, ...) pass through untouched.
#
# Feature flag: guards.annotation-layer (features.conf; missing = on), read
# via `hook_feature.py enabled`. NOT via `hook_feature.sh run`: that launcher
# is fail-open by design (any non-zero exit becomes 0), which would turn this
# block into a no-op. Registered directly in settings.json:
#   bash $HOME/.claude/hooks/block_unannotated_artifact.sh
#
# The check itself is `annotate-html --check`; when that CLI cannot be found
# the hook falls back to grepping for the layer marker, so a missing PATH
# entry never turns into a silent allow.
#
# Reads the hook JSON from stdin. Exit 0 = allow, exit 2 = block.

set -uo pipefail

INPUT=$(cat)

HOOK_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
if [ -r "$HOOK_DIR/hook_feature.py" ] && \
   ! python3 "$HOOK_DIR/hook_feature.py" enabled guards.annotation-layer; then
    exit 0
fi

# One line: "<verdict>\t<file_path>", verdict in {skip, check}.
DECISION=$(printf '%s' "$INPUT" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
    if not isinstance(d, dict):
        raise ValueError
    name = d.get("tool_name")
    if name is not None and name != "Artifact":
        print("skip\t"); sys.exit(0)
    inp = d.get("tool_input") or {}
    if not isinstance(inp, dict):
        inp = {}
    action = inp.get("action") or "publish"
    path = inp.get("file_path") or ""
    if action != "publish" or not isinstance(path, str) or not path.lower().endswith(".html"):
        print("skip\t"); sys.exit(0)
    print("check\t" + path)
except Exception:
    print("skip\t")
' 2>/dev/null)

VERDICT="${DECISION%%$'\t'*}"
FILE="${DECISION#*$'\t'}"
[ "$VERDICT" = "check" ] && [ -n "$FILE" ] || exit 0

# A path that does not exist yet fails at publish time on its own; not ours.
[ -f "$FILE" ] || exit 0

# A debrief page (the `debrief` skill, rendered by `hive debrief render` into
# its data dir) is reviewed through the platform's own artifact comments, so it
# carries no select-to-comment layer by design. The check is on layout, not
# provenance: the fully resolved file (symlinks followed) must be a page.html
# inside the data dir with a manifest.json beside it, which is what the
# renderer writes. Anything placed there by hand in that shape also passes.
if python3 - "$FILE" "${DEBRIEF_DATA_DIR:-$HOME/.cache/debrief}" <<'PY' 2>/dev/null
import os, sys
page, root = os.path.realpath(sys.argv[1]), os.path.realpath(sys.argv[2])
inside = os.path.commonpath([page, root]) == root and page != root
manifest = os.path.join(os.path.dirname(page), "manifest.json")
ok = inside and os.path.basename(page) == "page.html" and os.path.isfile(manifest) \
    and os.path.commonpath([os.path.realpath(manifest), root]) == root
sys.exit(0 if ok else 1)
PY
then
    exit 0
fi

# An md2artifact page is reviewed through the viewer's native comments and
# carries no select-to-comment layer since 2026-11-30.
# The marker is md2artifact's real root start tag, class and version and key
# together, so the words `data-md2a` in prose (escaped there as &lt;div) don't
# pass.
if grep -qE '<div class="md2a-page" data-md2a="v[0-9]+" data-key="[^"]*">' "$FILE"; then
    exit 0
fi

# The copy-comments layer. The marker is its root start tag, so prose about it
# (escaped there) does not pass.
if grep -qE '<div data-comment-export="v[0-9]+"' "$FILE"; then
    exit 0
fi

CHECKER=""
if command -v annotate-html >/dev/null 2>&1; then
    CHECKER=$(command -v annotate-html)
elif [ -x "$HOOK_DIR/../../custom_bins/annotate-html" ]; then
    CHECKER="$HOOK_DIR/../../custom_bins/annotate-html"
elif [ -x "$HOME/code/dotfiles/custom_bins/annotate-html" ]; then
    CHECKER="$HOME/code/dotfiles/custom_bins/annotate-html"
fi

if [ -n "$CHECKER" ]; then
    python3 "$CHECKER" "$FILE" --check >/dev/null 2>&1
    RC=$?
    if [ "$RC" -eq 0 ]; then exit 0; fi
    if [ "$RC" -ne 2 ]; then
        # Checker errored (unreadable file, etc.): fall through to the grep.
        CHECKER=""
    fi
fi

if [ -z "$CHECKER" ]; then
    if grep -qE '<!--[[:space:]]*annotation-layer([[:space:]]+v[0-9]+)?[[:space:]]*-->|data-annotation-layer=' "$FILE"; then
        exit 0
    fi
fi

printf 'BLOCKED: Artifact page lacks the comment layer — run: comment-export page %s\n' "$FILE" >&2
printf 'Comments on a reviewable page must be exportable (the artifact-writing skill). Markdown sources go through md2artifact instead.\n' >&2
exit 2
