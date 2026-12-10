# Annotation layer (retired)

The custom select-to-comment layer that `md2artifact` and `annotate-html` injected into Artifact pages: comments and suggested edits in `localStorage`, a Highlights toggle, a Copy-all Markdown export and an unload guard.

Retired because the Artifact platform now has built-in comments, read and answered with the `ArtifactComments` tool (Yulong, 26 Nov 2026). It went in two steps:

- `md2artifact` stopped injecting it on 2026-11-30 (PR #424). The pieces worth keeping moved into md2artifact's own page script: checklist state (`--states`), the refused-write warning and the Download/Copy HTML row.
- `annotate-html`, the layer itself and the PreToolUse hook that blocked publishing a hand-built page without it (`claude/hooks/block_unannotated_artifact.sh`) were retired on 2026-12-10 (PR #411), so hand-built pages now take native comments like any other page. The hook, its test and the layer's browser suite (`tests/test_annotation_layer_browser.py`) were deleted; git history keeps them.

Files:

- `_annotation_layer.py` — the shared CSS + HTML + JS block, formerly `custom_bins/_annotation_layer.py`. Its docstring keeps the hard-won rules for select-driven controls on touch devices.
- `annotate-html` — CLI that injected the layer into a hand-built page, formerly `custom_bins/annotate-html`
- `test_annotate_html.py` — its tests, formerly `tests/test_annotate_html.py`

Pages published before 2026-11-30 still carry a frozen copy of the layer. Rebuilding with the current `md2artifact` drops it.
