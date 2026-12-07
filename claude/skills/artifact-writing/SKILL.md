---
name: artifact-writing
description: The mechanics of publishing to the Artifact platform — md2artifact, native comments and how to answer them, rendering, republishing, and the viewer sandbox quirks. Use when publishing or updating any report, plan, spec, findings page, transcript view or dashboard as an Artifact, when running md2artifact, when answering comments on a page, when a republish is refused, or when a control works locally but not in the viewer.
---

# Artifact Writing

This skill is the **mechanics** of the Artifact platform and `md2artifact` — what the viewer does, what it refuses, and how comments on a page are answered. It carries no presentation or evidence standards: how a page should read lives in **`~/.claude/checklists/presentation.md`**, and what a results page must show lives in **`~/.claude/checklists/results-analysis.md`**. Read the relevant one alongside this file. Implementation detail lives in the docstrings of `custom_bins/md2artifact` and its tests, not here.

Yulong's primary reading surface is the Artifact, not terminal scrollback. For any substantive unit of work — an explanation of how something works, a design or audit, experiment results, a debugging postmortem — publish or update an Artifact and keep the chat reply to BLUF plus what changed plus the link. Inline chat text is for quick answers, status and decisions.

**Deliverables live in git first.** A page that exists only as a successful `Artifact` call is lost when publishing breaks, so write the source and the built HTML under `artifacts/<slug>/`, **commit both**, and let the publish be the last step — the layout and the commit-the-HTML rule are in `artifacts/README.md`.

## `md2artifact` builds the page; raw `.md` drops everything

**Markdown artifacts cannot carry JavaScript**, so publishing a spec, report or plan as raw `.md` silently drops the table of contents, the folding sections, the seen marks and the comment shortcuts. Anything meant to be reviewed goes through `md2artifact <file.md>` and is published as the resulting HTML. Raw `.md` is for pages nobody needs to comment on.

`md2artifact` takes the document's H1 as the `<title>`, so the H1 is the artifact's name in the gallery and the qualifying detail belongs in the `description` parameter and in the line below the H1. What the title should *say* is the heading standard in `presentation.md`.

**Raw HTML in the source stays escaped, except sanctioned passthroughs.** `md2artifact` parses with html off, so arbitrary tags render as visible literal text. The exceptions are the `PASSTHROUGHS` registry in `custom_bins/md2artifact`: mermaid (```mermaid fence or `<pre class="mermaid">`), `<details>`/`<summary>` collapsibles (tags on their own lines, plain-text summary), a ```svg fence, and a ```diff fence. A new viewer-native construct is preserved by adding one registry entry plus a guard test — not by enabling raw HTML.

**Charts go in a ```svg fence**, so a chart page goes through the pipeline instead of around it. The fence's info string is exactly `svg` and holds one complete `<svg>` element, emitted verbatim. Rules the author must follow:

- Well-formed XML: declare `xmlns` (and `xmlns:xlink` before an `xlink:` prefix), close every element, spell entities numerically (`&#160;`). No prefixed element names, no CDATA, no comments or other markup declarations.
- Elements come from an allowlist (`SVG_ALLOWED_ELEMENTS`): the shapes, text, `g`/`defs`/`use`/`symbol`/`a`/`style`/`title`/`desc`, markers, clipping, masks, gradients, patterns and the common filter primitives. `foreignObject`, `script`, `image`, `animate` and every HTML tag refuse.
- Styling comes from a second allowlist (`STYLE_PROPERTIES`, about 70 names), and every value is a hex colour, a number with an optional unit, a bare word, `url(#id)` or a numeric `rgb`/`hsl` function; a quoted string only in a font stack. A `<style>` element is a flat list of `selector { … }` rules. No `on*` handlers, no `ping`.
- A `<style>` inside the fence reaches the whole page, so give chart classes specific names.
- A refused fence renders as an escaped code block with a note naming the element or property. Add a genuinely needed name to the allowlist (with its test, `tests/test_md2artifact_svg.py`) rather than working around it. What the chart should *look* like is `dataviz` and `lib/plotting/tokens.json`.

## One topic, one living page

Update the existing artifact for the topic in place — same URL, passing `url` when the artifact came from an earlier session — rather than minting a new artifact per session. New URL only on a hard topic pivot.

**When the in-place update is refused**, most often an org mismatch (`org_mismatch`, "caller org does not match owner org", typically after the session's auth org changed), retry once. If it fails again, do **not** pass `contract: 'latest'` to force it — that silently changes the published page's runtime semantics to buy a cosmetic update.

**Then publish a new artifact in the current org — that is the default, not a question to raise** (Yulong, 2026-08-28). `cp` the built HTML to a new path (republishing the same path re-targets the unreachable URL) and publish it with no `url`. Put a supersedes note at the top: what it supersedes, the old link, and why the URL moved. Update every in-repo link. Keep the old page as archived — its comment threads are the user's work. The one exception is the user saying they will `/login` to recover the old URL.

**An answer to a comment goes into the page, not only into the thread** (Yulong, 2026-11-30). Yulong does not click through every reply, so an answer left only in a thread is effectively unread. When a comment asks a question or exposes a confusion:

- fold the answer into the page body where the confusion arose, or into a "Your questions, answered" section near the top for questions that cut across the page;
- rewrite the confusing passage itself when that is what caused the question;
- republish at the same URL;
- reply in the thread with one line saying where the answer now lives, and resolve it;
- give the same answer inline in the conversation, so it reaches Yulong without opening the page.

**Check every auto-posted comment reply before resolving its thread.** The platform's automatic reply answers from the page text alone, without the sources, and about half of one page's replies were wrong or stale (2026-11-30). Verify each against the sources, correct it in the thread, and fold the right answer into the page. A correction a comment prompts likewise fixes the page, not only the thread.

**Every republish marks what changed, so a returning reader doesn't reread the whole page** (Yulong, 2026-11-30):

- A **`> [!NEW] **What's new in version N (date, time)**`** callout at the top, under the intro, lists what was added and what is unchanged and names the sections.
- Each correction of an earlier claim goes in a **`> [!CORRECTED]`** callout giving the old claim and the new one.
- Each added bullet in an existing list starts with **`{new}`**, which renders as a "✨ NEW" pill (in a task item, after the box: `- [ ] {new} item`). An emoji such as 🆕 alone is too faint.
- `md2artifact` also renders GitHub/Bear alert syntax (`[!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]`, `[!CAUTION]`), so callouts survive a copy between Bear and a page; `NEW` and `CORRECTED` are md2artifact's own.
- At the next round, move the old "What's new" into a changelog at the bottom and drop its pills, so only the latest round stays marked.
- **Always publish a reviewable page with the capabilities `md2artifact --capabilities` prints**, so each H2 shows a per-reader New / Changed / Seen badge that syncs across devices.

## Comments are the viewer's own, and suggested edits ride on them

**md2artifact pages carry no comment store of their own** (removed 2026-11-30). Readers use the viewer's native comments, which anchor on selected text and reach a session through `ArtifactComments`. The page only opens the composer: a **Comment on this page** button under the title, and the **`c` key** on the selected text (or the nearest heading when nothing is selected).

**A suggested edit is a native comment that says `replace with: <new wording>`** (an empty one is a deletion). The session applies it to the source by judgment, as `spec-artifact` describes, then answers the thread as above.

**Pages built before 2026-11-30 still carry the old select-to-comment layer** until rebuilt; its comments live in that reader's browser and a rebuild loses them. If such a page may hold comments Yulong still needs, ask him to Copy all before republishing. The layer lives on only in `annotate-html`, for hand-built pages the `block_unannotated_artifact.sh` hook would otherwise refuse; its rules are in the docstring of `custom_bins/_annotation_layer.py`.

**A "This page" row offers Download HTML and Copy HTML**, so a reader can carry the page to someone the link does not reach. Download needs the `downloads` capability and works for the owner only; Copy HTML always works and is the route for anyone outside.

**Single-key shortcuts must not fire while the reader is typing.** Guard every single-key handler on `INPUT`, `TEXTAREA`, `SELECT` and `isContentEditable`, and test it by typing the shortcut letters into a real field.

## Checklist state persists in the reader's browser

- `- [ ] item` renders a real checkbox whose tick is stored per item in that browser and read back on load. This is the live-control case `communication.md` allows; a decorative `[ ]` in prose is still out.
- **A tick never reaches a session.** When a page needs a verdict from Yulong, ask for it in a native comment or in the chat.
- A tick the browser refuses to store shows a warning, never fails silently.
- `md2artifact --states approve,approve-pending-edits,deny` replaces the checkbox with a button cycling those states.
- The stored id is a slug of the item's label, so reordering keeps ticks but **rewording an item resets its tick**.

## Review pages fold, mark seen and rank by priority

Every page gets these, with or without capabilities (tests: `tests/test_md2artifact_review*.py`, `tests/test_md2artifact_diff.py`):

- **Diff fences** render as unified diffs, sign kept as text so colour is never the only cue, split per file for multi-file diffs.
- **Collapsible H2 sections**, open by default, each reader's fold state remembered; a contents link opens whatever hides its target.
- **Seen marks**: a per-reader New / Changed badge per H2, keyed by a hash of the section's content. Renaming an H2 resets its mark.
- **Priority tags**: a heading ending in ` {judgement}` gets a **Your call** badge; an H3 or lower ending in ` {lower}` moves into a folded **Lower priority** tray at the end of its H2.
- **Page-level comment** button, hidden when comments are unavailable.

Badge labels are CSS generated content, never text nodes, so a text-anchored comment is not broken when a badge changes.

**Publish with the capabilities `md2artifact --capabilities` prints**, or seen marks stay per-browser and the comment button never appears:

```json
{"db":{"rules":[{"path":"seen","read":"admin","write":"owner"},{"path":"seen/{self}","read":"interact","write":"interact"}]},"user":{},"comments":{"composer_only":true},"downloads":{}}
```

## The viewer sandbox refuses modals and plain downloads

**`confirm`, `alert` and `prompt` do not exist in the Artifact viewer.** The page runs in a sandboxed iframe without `allow-modals`, so `window.confirm` returns false without asking, and a destructive control that waits on it is a dead button. Guard destructive controls in the page: the button arms on the first click, says what the second click will destroy, and disarms on a timeout, Escape or re-render. Never stub `window.confirm` in a test — test inside `<iframe sandbox="allow-scripts allow-same-origin">`, which is what the viewer does.

A page-initiated file save (a blob URL on `<a download>`) is inert in the same sandbox; the `downloads` capability is the one working route.

**Every control on the page is exercised before publishing**, in a real browser, including the destructive ones: reset, delete-all, per-item delete, copy, and each filter and sort. A button that renders is not a button that works.

## Rendering mechanics

**Data files beside a page have two publisher limits, and neither is a reason to drop records.** The publisher refuses a text file holding a raw U+FFFD character, so write it as the JSON escape `�`. Each file is capped at 16 MB, so move overflow into a second file the page fetches on demand instead of dropping conditions; a page that silently drops records reads as complete (Yulong, 2026-10-14).

**Verify a page with data files in two steps, because a headless browser cannot open the viewer.** Serve the built page locally (`python -m http.server` outside the sandbox) and drive it with Playwright: switch every filter, open items, check every hash badge. Then read the published files back (`Artifact action: "read"` with `paths`) and compare their sha256 with the files tested. Ask the user to confirm the in-viewer render only after both pass.

**Transcripts.** The full text sits in a collapsed `<details>` beside the excerpt; inside it, mark the excerpt the prose is about (`<mark>`, a coloured left border or a boxed span) so expanding shows where it sits. Keep the role palette theme-aware. Long transcripts scroll inside their own container, never the page body.

**Enumerated instances.** Where a page lists many samples, episodes or runs, give each collapsed row a compact per-step strip — one cell per attempt, turn or epoch, coloured by outcome plus a label — so recovery and repeated failure show before anything opens.

**Style every `<pre>`, not just the one you looked at**: `white-space: pre-wrap`, `word-break: break-word`, `overflow-x: auto` and a bounded `max-height` on `pre` itself, then specialise. The same trap catches tables and images.

**Truncated embeds** state the cap and how much is missing, right where the content ends.

**Table of contents** fixed on the left for any page past a couple of screens, collapsing to a top bar or toggle on narrow viewports.

**Sortable, filterable tables.** Clicking a label sorts, again reverses, a third time restores the natural order; the caret opens the value menu. Sorting flattens grouping, and a page offering hand-ordering too must say they conflict. Provide one **Clear sort & filters** control. What the menu must contain is in `results-analysis.md`.

**Mermaid layout.** Favour vertical space: `flowchart TD` over `LR`; stack siblings at one rank with invisible `~~~` links and wrap long labels with `<br/>`. Keep each node's label on one source line with explicit spaces around joins, or words render concatenated. Each diagram gets its own point-stating heading and caption (`presentation.md`). `md2artifact` refuses a page whose diagram would render as an error box; where Chrome cannot start (including the sandbox) it warns and builds unchecked, and `--no-mermaid-check` skips it.

## Reach for a neighbour instead when

- the question is **what the page should say or show** — audience, headings, plots, terminology: `~/.claude/checklists/presentation.md`
- the page reports a **run**: evidence one click from every aggregate, provenance, the per-finding shape — `~/.claude/checklists/results-analysis.md`
- the numbers need **statistical machinery**: the `results-artifact` skill
- it is a **spec or plan**: the `spec-artifact` skill
- the draft is finished and the risk is being **misread**: the `reduce-ambiguity` skill
- the page is published and needs **recording** in `ARTIFACTS.md`: the `artifacts-sync` skill
- the sentences themselves are the problem: `~/.claude/checklists/writing.md`
- a chart is going on the page: the built-in `dataviz` skill (`house-plots` for papers and its quality pass)
