---
name: bear
description: "Read and edit Bear notes via the Bear MCP (macOS only): search, create, edit, tag, archive, attach. Load before the first Bear MCP call in a session — it carries the size-then-outline read playbook and the search caps. Covers surgical edits and known failure modes."
---

# Bear Notes — Read/Edit playbook for coding agents

Bear is Yulong's note app. Treat its notes the way you'd treat source files. **Default to the Bear MCP** (`mcp__plugin_bear-mcp_bear__*`) — it has built-in destructive-action gating, mandatory `baseHash` on overwrite, and avoids the sandbox SIGABRT issue the CLI hits inside Claude Code.

**The server is `bearcli mcp-server`, from the `bear-mcp` plugin** (`productivity-tools` marketplace, enabled in `settings.json` since 2026-08-30 — before that it was configured but never actually enabled, so the tools were missing). It needs `bearcli` on PATH and Bear 2.8+, so it is macOS-only: on Linux the server will not start and `mcp__plugin_bear-mcp_bear__*` simply will not appear.

| Claude Code tool | Bear MCP equivalent | Notes |
|---|---|---|
| `Read` | `mcp__plugin_bear-mcp_bear__get_note` (metadata first), then `read_note_content` | `get_note` returns `length` in bytes; over ~15 KB, `read_note_outline` then `read_note_content(address=…)` — see **Read playbook** below. Content reads return the `hash` you pass as `baseHash` |
| `Edit` (find/replace, insert) | `mcp__plugin_bear-mcp_bear__edit_note` (with `edits: [...]`) | Each edit object: `find` + one of `replace`/`insertAfter`/`insertBefore`/`delete: true`. Per-edit flags: `all`, `ignoreCase`, `word`. Atomic — any unmatched `find` aborts the whole call |
| `Write` (full rewrite) | `mcp__plugin_bear-mcp_bear__overwrite_note` (with `baseHash`) | Whole note, or one section with `address`. MCP **mandates** `baseHash` — you cannot silently clobber |
| (new file) | `mcp__plugin_bear-mcp_bear__create_note` | Returns the note's metadata and stored content, but **no hash** — a hash comes only from `read_note_content` |

**One rule, agent-facing:** if you didn't capture a `hash` from `read_note_content` in this session, you didn't read the note — re-read before writing. `get_note` and `create_note` return no hash (checked live 2026-10-08).

## Before the first call: load the schemas

The Bear tools are deferred, so their parameter names are unknown until ToolSearch loads them — and **the Bear server ignores an argument it does not know instead of rejecting it.** A guessed `section=` on `read_note_content` returns the whole note; the same guess on `edit_note` runs the find/replace across the whole note instead of one section. On 2026-10-08 three parallel `section=` reads each returned the full 43 KB reflection note.

So, before the first Bear call in a session, load every tool you expect to use in one call — `ToolSearch("select:mcp__plugin_bear-mcp_bear__get_note,mcp__plugin_bear-mcp_bear__read_note_outline,mcp__plugin_bear-mcp_bear__read_note_content,mcp__plugin_bear-mcp_bear__search_notes")`, adding the write tools when you will edit. The section argument is `address`, never `section` or `heading`.

`claude/hooks/guard_bear_mcp_args.sh` enforces this: it refuses an argument outside the tool's schema, and a `search_notes` or `list_notes` call without `limit` <= 10 (<= 3 with `includeContent`). If Bear adds a parameter, add it to that hook's `ALLOWED` table.

Bear and bearcli ship in the same binary (Bear 2.8+). The MCP server is `bearcli mcp-server` under the hood. Both surfaces run **locally** against the Bear SQLite DB — no network, no telemetry. Encrypted notes show metadata but content is unreadable.

## When to use the CLI instead

Reach for `bearcli` only when:

- You're writing a shell script or cron job (MCP not available outside Claude Code)
- You need flags MCP doesn't expose (`--no-update-modified`, `--if-not-exists`, batch `--find/--replace` pairs in one transaction, `--all --word`)
- You're composing with `jq` / pipes
- The user explicitly asks for CLI

When that happens, load [`references/cli.md`](references/cli.md) — full playbooks (surgical edit, full rewrite, create, tags/pins, search, attachments, moving a block between notes) + CLI-only gotchas (sandbox SIGABRT, PATH in cron, stdin/escape). The MCP tool surface maps 1:1 to CLI subcommands, so the playbooks transfer directly.

## Read playbook: check size, then outline, then sections

**Never open with `get_note(includeContent=true)` on a note you haven't sized.** A tool result over roughly 25k tokens is not returned — it is dumped to a file you then have to `jq`, and the content hash with it (a 57 KB daily-log note hit this on 2026-09-03). Journals, running logs and inventories are routinely that big.

```
# 1. Size — metadata only, cheap; `length` is UTF-8 bytes
mcp__plugin_bear-mcp_bear__get_note(id=ID)
  → { id, title, length: 57184, tags: [...], attachments: [...], ... }

# 2a. Small note (under ~15 KB): read it whole; the hash is your baseHash
mcp__plugin_bear-mcp_bear__read_note_content(id=ID)
  → { content: "...", hash: "abc123" }

# 2b. Large note: outline first — every section's address, offset and length
mcp__plugin_bear-mcp_bear__read_note_outline(id=ID)
  → { outline: [{ address: "## Thu, 3 Sep 2026", offset: 25, length: 6228 }, ...] }

# 3. Read only the section you need; its hash covers that section
mcp__plugin_bear-mcp_bear__read_note_content(id=ID, address="## Thu, 3 Sep 2026")

# 4. Edit inside that section — `address` confines every `find` to it
mcp__plugin_bear-mcp_bear__edit_note(id=ID, address="### Schedule", edits=[...])
```

"First section", "today's entry", "the top of the note" are all outline questions: answer them from step 2b, not by reading the whole note. An `address` on `edit_note` also makes short `find` strings safe in a note where the same text recurs across dated entries.

**Live notes move under you.** If the user is editing in Bear while you work, a `find` that matched a minute ago can fail with `string_not_found` — that is the atomic guard working. Re-read the section (step 3), not the whole note, and retry with the current text; keep each `find` to the smallest span that is still unique, so an edit elsewhere in the section does not invalidate it.

## Every write to Yulong's note is one atomic, insert-only edit

Yulong edits his notes while agents write to them, so any write that carries his text back in can erase what he typed since your read (Yulong, 7 Dec 2026: "atomic when updating, rather than overwriting my stuff"). Rules for any note he wrote or may be editing:

- **One `edit_note` call per change**, with every edit for that change in its `edits` array, so all of it lands or none does. Never split one change across calls.
- **Insert, don't replace, around his text.** Use `insertAfter` / `insertBefore` on a short anchor. `replace` and `delete` only on text Claude wrote (for example its own `Proposed` callout), never on a span that contains his words, even one character of them.
- **Never read-modify-write the whole note or a section.** No `overwrite_note`, no `bearcli cat` → change → write back, no `append_to_note` of a rebuilt block, unless Yulong asks for that exact rewrite. These carry a snapshot of his text back in and erase anything he typed since the read; `baseHash` only catches it if the read was recent.
- **Read right before you write, not minutes earlier.** The anchor must come from a read in the same step; if `string_not_found`, re-read the section and retry, never widen the edit to force a match.
- **Attachments are two writes, so keep them back to back.** `bearcli attachments add` appends a link at the end of the note (one write). Move it with a single `edit_note` (delete the appended line and insert it at the target in the same `edits` array) immediately after, with no other work in between.
- **Check after writing.** `edit_note` reports the sections it touched and the changed length; if the length moved by more than your inserted text, he edited concurrently — re-read the section and confirm his lines are intact before the next write.

**A FIXME is a question to answer and a request to update the note.** Resolving one means changing the body text, figures and diagrams so they state the answer; the reply under the FIXME then shrinks to one labelled line that points at what changed. Replies never pile up in threads: move a settled thread verbatim to a record file in the run directory and leave one pointer line in its place. The insert-only rule above protects Yulong's concurrent edits; it is not a reason to leave stale body text, so editing his prose to resolve a FIXME is allowed, with one atomic `edit_note` per section, a snapshot of the section first, and a fresh read right before the write. Two tags narrow this: `#FIXME/question-only` means answer only, and `#FIXME/ask-before-editing` means propose the edit first. Why: on 9 Dec 2026, 8 FIXMEs drew long reply blocks while the body stayed stale, and Yulong called the result "lots of bloated points, with little to no update to the main text". The answer and the updated text follow three paragraphs of `~/.claude/checklists/writing.md`: "A reference explains itself where it appears", "Describe a check or a limit by what it is" and "A proposal or answer written into a note is readable cold". Each term, exclusion or caveat the text mentions gets a plain clause and a heading link, never a run date or a bare section number. Removing FIXME threads is only the first of five edits that a request to "clean up" a note asks for; the full definition is in `~/.claude/checklists/writing.md`, section "Clean up".

**Yulong's workflow tags are listed in the Bear note "Useful tags for interactive editing (e.g., with coding agents)"**; read it when a note carries a tag not described here, and treat a tag there as an instruction (Yulong, 2026-12-18). Meanings as used so far:

- `#POST/approved` on a draft (a reply he will post to a collaborator): every line under it is his to post, including asides he wrote inside it. Never move, reword or drop a line under an approved draft; put a fact-check or answer below the draft as a labelled `#claude` line. On 18 Dec 2026 two of his sentences were moved out of approved drafts as "not for Wen" asides, and had to be restored.
- `#POST/approved-with-revisions`: approved once the revisions asked for under it are applied; apply them, and say which in the reply.
- `#POST/wip`: still being drafted; leave the wording alone unless asked.
- `#POST/posted`: already posted to the Google Doc; the draft is now a record, so never edit it, and skip it when gathering replies to post.
- `#FIXME/run-experiments-or-perform-analysis`, `#FIXME/update-writing-and-or-plots`, `#FIXME/also-update-claude-config`: do that work, then update the body. The last means the lesson also goes into rules, skills or checklists.
- `#FIXME/discuss`: raise it with Yulong; do not resolve it alone.
- `#TODO/agent`: a task for an agent to pick up.
- `#claude`: follows the bold label on every comment Claude writes (see Bear-flavoured Markdown below).
- `#doc/exclude-from-exports` and `#doc/sync-url`: meanings not yet stated; ask before relying on them. Whether `bear2gdoc.py` drops more than the tag's own line is untested.

## Surgical-edit playbook (the default workflow)

This mirrors how `Edit` works on source files. Use this for almost every modification.

```
# 1. Read — size, outline if large, then the section; capture the hash
mcp__plugin_bear-mcp_bear__get_note(id=ID)                       # length, tags, attachments
mcp__plugin_bear-mcp_bear__read_note_content(id=ID, address=…)   # or whole note when small
  → { content: "...", hash: "abc123" }

# 2. Edit — anchored find/replace, must match a unique location
mcp__plugin_bear-mcp_bear__edit_note(
  id=ID,
  edits=[{
    find: "## Notes\n\n- old bullet",
    replace: "## Notes\n\n- new bullet",
  }],
)

# 3. Insert without replacing — anchor on an existing string
mcp__plugin_bear-mcp_bear__edit_note(id=ID, edits=[{ find: "## Tasks\n", insertAfter: "\n- [ ] new task\n" }])
mcp__plugin_bear-mcp_bear__edit_note(id=ID, edits=[{ find: "## Tasks",   insertBefore: "Intro paragraph.\n\n" }])

# 4. Batch atomic edits in one call — all-or-nothing
mcp__plugin_bear-mcp_bear__edit_note(id=ID, edits=[
  { find: "TODO", replace: "DONE" },
  { find: "v1",   replace: "v2"   },
])

# 5. Whole-word, all occurrences (the analogue of replace_all + \b)
mcp__plugin_bear-mcp_bear__edit_note(id=ID, edits=[{ find: "task", replace: "TASK", all: true, word: true }])
```

**Properties — same as Claude Code's `Edit`:**
- Default rejects ambiguous matches: error names N locations → add context to `find` or pass `all: true`.
- Default rejects missing matches: edit fails atomically, note untouched.
- Over MCP, put real newlines in the JSON strings (`\n` in JSON). The CLI's `--find`/`--replace`/`--insert-*` flags interpret `\n \t \r \\`; the MCP server does **not** — a JSON `"\\n"` (literal backslash-n) is stored as those two characters (probed 2026-10-08).
- `insertAfter` / `insertBefore` add no separator: inserting `"LINE1"` after `ANCHOR` gives `ANCHORLINE1`. Put the newline in the inserted text.
- The CLI names the section flag `--section`; over MCP it is `address`. Mixing them up is how a `section=` guess happens.
- `edit_note` returns only the metadata fields that changed — inspect the response to catch unintended drops (e.g. a tag).

**Locate before editing** when you're unsure: `mcp__plugin_bear-mcp_bear__search_in_note(id=ID, string="task")` returns offset + snippet for each hit.

## Full-rewrite playbook (when `edit_note` won't do)

Reach for `overwrite_note` only when the change is structural (reordering sections, generating from a template), and on a note Yulong writes in only when he asked for that rewrite — see **Every write to Yulong's note is one atomic, insert-only edit** above. Without `address` it replaces the entire note; with `address` it replaces one section — its heading and everything nested under it — so the content must start with a same-level heading (address the section's `preamble` to replace only the body). Either way:

```
# 1. Read — read_note_content returns the hash (get_note does not)
{ hash } = mcp__plugin_bear-mcp_bear__read_note_content(id=ID)            # whole note
{ hash } = mcp__plugin_bear-mcp_bear__read_note_content(id=ID, address=A) # one section

# 2. Write with baseHash — fails if the target changed since
mcp__plugin_bear-mcp_bear__overwrite_note(
  id=ID,
  baseHash=hash,
  content=f"# {title}\n\n{body}\n\n{inline_tags}",
)
mcp__plugin_bear-mcp_bear__overwrite_note(id=ID, address=A, baseHash=hash, content="## Tasks\n- [ ] new\n")
```

**Mandatory invariants when rebuilding content:**
- Keep the first `# Heading` line — Bear derives the title from it.
- Preserve inline `#hashtag` lines — they ARE the note's tags.
- Preserve any inline attachment links — dropping them removes attachments. If the change deliberately drops one, declare it via `expectedRemovedAttachments: ["photo.jpg"]`. Otherwise prefer the dedicated `delete_attachment` call.

MCP **requires** `baseHash` — you can't silently clobber. (The CLI lets you omit `--base`; never do.)

## Create a new note

```
# Returns metadata + stored content, but no hash
{ id } = mcp__plugin_bear-mcp_bear__create_note(
  title="Note title",
  content="Body",
  tags=["work", "draft"],
)

# Idempotent create — returns existing note if title already exists
mcp__plugin_bear-mcp_bear__create_note(title="Daily Log", ifNotExists=true)
```

Tags are inserted at Bear's configured top-or-bottom position; inline `#hashtag` lines in `content` also work but won't be deduped against `tags`.

## Organize: tag, pin, archive, trash

| Action | Tool |
|---|---|
| Add / remove / list / rename tags | `mcp__plugin_bear-mcp_bear__add_tags`, `remove_tags`, `list_tags`, `rename_tag` |
| Delete a tag globally | `mcp__plugin_bear-mcp_bear__delete_tag` |
| Pin / unpin / list pins | `mcp__plugin_bear-mcp_bear__add_pins`, `remove_pins`, `list_pins` |
| Archive (hide from active) | `mcp__plugin_bear-mcp_bear__archive_note` |
| Trash (soft-delete, restorable) | `mcp__plugin_bear-mcp_bear__trash_note` |
| Restore from trash/archive | `mcp__plugin_bear-mcp_bear__restore_note` |
| Open in Bear UI (steals focus — avoid unless user asked) | `mcp__plugin_bear-mcp_bear__app_open_note` |
| What the user has selected in Bear ("this", "what I highlighted") | `mcp__plugin_bear-mcp_bear__app_get_selection` — returns the selection plus the note's id and metadata |
| Append text to end of note | `mcp__plugin_bear-mcp_bear__append_to_note` |
| Attachments: list / delete / add from an HTTPS URL | `mcp__plugin_bear-mcp_bear__list_attachments`, `delete_attachment`, `add_attachment_from_url` — reading attachment bytes has no MCP tool; use `bearcli attachments save` ([`references/cli.md`](references/cli.md)) |

`rename_tag` with `force: true` MERGES tags irreversibly — check both populations first via `list_notes(tag=..., limit=0)` (counts only).

**Removing a parent tag also removes its nested tags.** On 2026-12-06, a note tagged `#debug`, `#debug/macos` and `#debug/bear` came back from `remove_tags(tags=["debug"])` with `tags: []`. Adding the nested tags alone leaves the literal `#debug` on the tag line. Two ways to swap a plain parent tag for nested ones: leave the parent where it is, or delete its literal text from the tag line with `edit_note` (untested). After any removal, read the tag line again and add back whatever was lost.

## Attachments playbook: replace a file in place

To swap an attachment for a newer version of the same filename (a refreshed CV PDF, say) and keep its position in the note — verified live 2026-10-12:

```
# 1. Back up the old bytes (CLI, outside the sandbox — see references/cli.md)
bearcli attachments save ID --filename cv.pdf > backup.pdf

# 2. Remove the old file and its link
mcp__plugin_bear-mcp_bear__delete_attachment(id=ID, filename="cv.pdf")

# 3. Add the new bytes — Bear appends the link at the END of the note
bearcli attachments add ID --filename cv.pdf < new.pdf

# 4. Move the link back with ONE edit_note call: delete the appended line, insert it at the target
mcp__plugin_bear-mcp_bear__edit_note(id=ID, edits=[
  { find: "\n[cv.pdf](cv.pdf)<!-- {\"embed\":\"true\", \"preview\":\"true\"} -->", delete: true },
  { find: "## CV\n", insertAfter: "[cv.pdf](cv.pdf)<!-- {\"embed\":\"true\", \"preview\":\"true\"} -->\n" },
])
```

- Delete before you add. If the old file is still there, Bear renames the new one to `cv 2.pdf`.
- Put the delete and the insert in one `edit_note` call. They apply together, so the link is never missing and the attachment-removal gate (failure mode 4) does not fire.
- The `<!-- {"embed":"true", "preview":"true"} -->` comment makes a PDF render inline as a preview. Keep it on the moved link.
- Verify: `list_attachments` shows the new size, and `bearcli attachments save` piped through `pdftotext` shows the new text.

## Search

`mcp__plugin_bear-mcp_bear__search_notes` accepts Bear's full app-search syntax. Returns notes with per-note match counts.

**Always pass `limit`** (at most 10; `limit: 0` returns only the count). Without it every match comes back: loose words like `working with me` matched 98 notes on 2026-10-08 when the lookup needed one title. **To find a note by name, search the title for an exact phrase** — `query="@title \"work-with-me\""` — not common words that recur in note bodies. A sweep across many notes belongs in a subagent (`rules/delegation.md`).

```
mcp__plugin_bear-mcp_bear__search_notes(query="@today @todo meeting -cancelled", limit=10)
mcp__plugin_bear-mcp_bear__search_notes(query="@title Mars", limit=5)
mcp__plugin_bear-mcp_bear__list_notes(tag="work", sort="modified:desc", limit=10)
```

Pass `includeContent: true` on either to also pull each note's raw Markdown body (excludes locked notes).

| Category | Operators |
|---|---|
| Text | `keyword`, `"exact phrase"`, `word1 or word2` (OR; a space means AND), `-negation`. Terms match substrings, so `or` also matches inside "ANCHOR" — test with a term that cannot occur |
| Tags | `#tag` (incl. children), `!#tag` (exact, no children), `#*/tag` (children only) |
| Modified | `@today`, `@yesterday`, `@lastNdays`, `@date(YYYY-MM-DD)`, `@date(<2026-01-01)` |
| Created | `@ctoday`, `@createdNdays`, `@cdate(YYYY-MM-DD)` |
| Tasks | `@todo` (has open), `@done` (all closed), `@task` (any) |
| Tag presence | `@tagged`, `@untagged` |
| Title-only | `@title <term>` |
| Pins | `@pinned` |
| Content kinds | `@images`, `@files`, `@attachments`, `@code` |
| State | `@locked`, `@readonly`, `@empty`, `@untitled` |
| Links | `@wikilinks`, `@backlinks` |
| Bear Pro | `@ocr` |

## Export to Google Docs: a share copy with `scripts/bear2gdoc.py`

**Keep anything private to the note in a Scratch block** — `> [!NOTE] Scratch` (or a `## Scratch` heading) — and every export drops it. The Bear note stays the one home; the Google Doc is a collaborator-facing copy built from it on every run and never edited back (`rules/safety.md`, one copy of each document). What may go into that copy is in `checklists/writing.md` ("A copy shared with collaborators carries only what they can use"); this section is the mechanics.

**Every exported note links its Google Doc from the first upload, timed sync or not** (Yulong, 2026-12-14: "It should always be if we're syncing over"). Right after the upload that creates the doc, add one line to the note's top `> [!NOTE] Scratch` callout (create the callout if there is none) with one `edit_note`: the doc's title as a link, who it is shared with, and whether a timed sync runs or it is updated by hand. A synced note's callout also carries the schedule, below.

**Before any export or `bear2gdoc-sync add`, turn bare internal references into Bear heading links.** Scan the note for section numbers ("4.3", often in table cells), "Appendix C.1", milestone labels ("M1") and figure numbers, and replace each with `[[/Heading|label]]` (write `\|` inside a table cell), taking the heading text from `read_note_outline` (Yulong, 2026-12-09: "check for things that should be internal links and add them! Before exporting").

```
# 1. Dry run: writes note-snapshot.md, share-copy.md and share-copy.html to --out, uploads nothing
claude/skills/bear/scripts/bear2gdoc.py NOTE_ID --out ~/scratch/<slug>-gdoc --dry-run

# 2. Read the JSON it prints ("stripped" counts, "leftovers"), and diff note-snapshot.md against share-copy.md

# 3. First upload creates the doc; later uploads pass --doc-id so the link stays the same
claude/skills/bear/scripts/bear2gdoc.py NOTE_ID --out ~/scratch/<slug>-gdoc [--doc-id DOC_ID] --strict

# 4. Sharing, once: anyone with the link can comment
gws drive permissions create --params '{"fileId":"DOC_ID"}' --json '{"type":"anyone","role":"commenter","allowFileDiscovery":false}'
```

**An update with `--doc-id` always patches the doc in place, so collaborators' comments stay anchored** (Yulong, 9 Dec 2026: "that should be the default, and what the sync does"). Replacing the whole body detaches every comment, since Google anchors each to a spot in the old body (seen 8 Dec 2026: Wen Xing's two comments came loose although the text they quoted was still there). The patch (`scripts/gdoc_patch.py`):

- It imports the new HTML as a scratch doc, aligns it with the live doc paragraph by paragraph, and rewrites only the changed span of each changed paragraph; text outside those spans, and the comments on it, stay put. A comment on text that did change still detaches.
- It rehearses on a throwaway copy of the live doc first and touches the live doc only when the copy then matches the fresh import exactly, cell styles included. Scratch and rehearsal docs go to the trash.
- **Tables are patched as units.** A table that gained or lost rows or columns gets just those inserted or deleted, so comments in the other cells stay. A new table is inserted empty at its place and filled; a removed table is deleted. Cell shading, borders, column widths and the pinned header row are copied from the fresh import (probed 9 Dec 2026).
- **A patch writes and restores in-doc links to headings.** Drive's import leaves headings without a heading ID, and the API refuses links to the import's bookmarks. So the patch re-applies the named style of each heading a link targets, which makes Docs assign an ID, then links the text to that ID. A renamed heading or a link whose target changed is rewritten the same way. Comments stay put because no text moves (probed 9 Dec 2026; restored 45 of 48 links on the shared ICML doc).
- A link to a figure caption ("Figure 8") needs a bookmark the API cannot create. So a newly written one stays plain text, and one whose target changed is unlinked rather than left on the old figure; both are listed under `warnings`. Figures are compared by a hash of the source image, because Google re-encodes an inserted image. The hashes are kept in the doc's hidden Drive properties, packed 11 to a `b2gm*` key, since Drive allows only 30 properties per app per file.
- Still unpatchable: an inserted horizontal rule (the API has no request for one), a nested table, and a column change in a table with merged cells (Markdown tables have none). Each exits 3 and leaves the doc unchanged, a gap to fix in `gdoc_patch.py`.
- If a collaborator edits the doc between the rehearsal copy and the live patch, the live patch writes nothing and rehearses once more; if the doc moves again, the next run retries.
- `--rebuild` is a manual escape hatch only: it replaces the whole body, detaches every open comment, and lists them first. Nothing runs it automatically. It is the only way back to figure-caption links.

**Keep the doc in sync on a timer with `bear2gdoc-sync`**, once the doc exists and a dry run shows no leftovers. A launchd agent patches each registered note's doc every 30 minutes until its expiry, then drops it; when no entry is left, the agent removes itself.

**A synced note opens with a Scratch callout that states the sync** (Yulong, 11 Dec 2026), so whoever edits the note knows a doc mirrors it: the doc's title and link, the schedule (every 30 minutes, until which local date and time), that the doc is built only from the note and never edited by hand, what the export drops, and how a blocked run shows (`bear2gdoc-sync list`). Put it inside the note's top `> [!NOTE] Scratch` callout, so the export drops it; add it at `bear2gdoc-sync add` time and update the expiry when it is extended.

```
bear2gdoc-sync add NOTE_ID --doc-id DOC_ID --expires 7d   # or 12h, or a local date such as 2026-12-16
bear2gdoc-sync list                                        # expiry, last run and its result
bear2gdoc-sync run --force                                 # sync now
bear2gdoc-sync remove NOTE_ID
```

Nobody reviews a scheduled run, so each run passes `--strict` (leftover internal markup blocks the upload, and `list` shows `blocked`) and `--if-changed` (an unchanged share copy is not patched again, so it adds no Drive revision). Every run patches in place as above and never rebuilds. If a change hits one of the unpatchable cases (exit 3), the run leaves the doc unchanged, `list` shows `blocked (exit 3)`, and the next run retries; the fix is in the patcher, not a rebuild. A refused LLM clean-up shows as `blocked (exit 4)`, and the log lists the drops it proposed. Note and doc IDs live in `~/.local/state/bear2gdoc-sync/`, not in this public repo; the log is `~/Library/Logs/bear2gdoc-sync.log`. Run `add` from the main checkout, outside the sandbox.

**After the rule filters, a deletion-only LLM pass drops internal working material the rules cannot see** (Yulong, 11 Dec 2026): status chatter ("running", "being launched", "waiting on"), notes to the author or to Claude, process bookkeeping and unresolved to-dos. Claude Haiku 5.5 (`LLM_MODEL`) sees the share copy as numbered blocks and returns only the IDs to drop, each with a reason; it never returns text. The script builds the output and re-splits it, and refuses with exit 4, uploading nothing, unless the output is the input minus whole paragraph or list-item blocks (a dropped item takes its children). It also refuses a drop of a heading, table, figure, caption, callout or code block, and more drops than the cap: 5% of the offered blocks, at least 3 and at most 12. A proposed block that holds a result (a value below 1, a percentage, "k of n", an interval, a p-value) or a web link is kept, and so is an item with a nested block the model did not also propose. Decisions are cached per block in the `--out` dir, so an unchanged note costs nothing and a changed one sends only its new blocks; a full pass over the 7 Dec ICML note (352 blocks, 2 requests) costs about $0.008, up to $0.012 when a malformed answer is retried. Every drop is listed on stderr, in the sync log and in `dropped_spans.jsonl`; `share-copy.rules.md` is the copy before the pass. If the API cannot be reached, blocks the model has not judged are kept and earlier drops still apply, so nothing reappears in the doc; `bear2gdoc-sync list` shows "LLM clean-up unavailable" and the next run retries. A refused run caches nothing, so the next run asks again; if the model keeps proposing the same bad drop, the block recurs every 30 minutes until the note changes. `--no-llm-clean` skips the pass; `--dry-run` prints the proposed drops without uploading.

It runs `bearcli`, so run it outside the sandbox; `gws` needs `www.googleapis.com`, and the clean-up needs `api.anthropic.com` and `ANTHROPIC_API_KEY` (read through `dotfiles-secrets` when the environment has none, as under launchd). How each piece of Bear markup lands (checked on 8 Dec 2026 against a live doc: 16 images, 5 tables, 188 bullets, highlights kept):

| Bear | Google Doc |
|---|---|
| `![](fig.png)` attachment | Embedded image, 620 px wide (Drive's HTML import keeps `data:` URI images) |
| `==text==` / `==🔴text==` | Yellow highlight / that colour's highlight, dot removed |
| `**bold**`, `*italic*`, `~underline~`, `~~strike~~` | The same text style (a `~` not hugging its text, as in "~5 MB", stays literal) |
| `> [!WARNING] Caption` callout | A shaded box with a left bar, coloured by type: Note blue, Tip green, Important purple, Warning amber, Caution red. The caption on the marker line becomes the box's coloured bold first line, and the type word ("Warning:") never shows; a callout with no caption has no label (Yulong, 14 Dec 2026: "we should just have our actual captions"). So write a caption that says what the box is (`> [!IMPORTANT] Open question: how should we compare readout methods fairly?`). Bullets inside stay in the box. A model's callout is dropped (see model comments below) |
| `> quote` | Indented grey text with a grey left bar |
| `[[note\|alias]]` | The alias as plain text; a trailing pointer (after a full stop, a `·`, or ending a table cell) or a `Details: [[note]]` sentence is dropped |
| `` (vault: `file.md`) `` pointer | Dropped, with a `·` before it, a short label that only names it (`· lens best practice (vault: …)`), and a labelled chain (`Details:`, `Sources:` or `Thread:` followed by one or more pointers) |
| Run costs: a small dollar amount beside a cost word (cost, spend, budget, cap, compute, …), a bare amount in brackets (`(about \$40)`), or an item led by `**Spend …:**` | Dropped: the bracketed element (`(\$37.11, pre-registered)` becomes `(pre-registered)`), the clause, or the sentence that is only about the cost; a `**Spend:**` item that names an amount, or a bullet that is only a cost, goes with its children. An amount of \$3,000 or more stays (`COST_KEEP_MIN`), and so does an amount with no cost word, such as a sum inside a task. A survivor is a leftover (Yulong, 11 Dec 2026; `checklists/writing.md`) |
| Run folder names (`runs/2026-12-10-2115-positions-and-budget`, `Run: 2026-12-10-merge-depth`), `Thread:` labels | Dropped with their label, brackets or code span. A plain date and a file name (`2026-12-07-tpr.png`) stay; a survivor is a leftover |
| `(pre-registered 10 Dec)` | `(pre-registered)`: the date goes, the word stays because it tells the reader the test was confirmatory |
| Model comments: a callout, block quote or list item whose bold lead is `**Updated …`, `**Update …`, `**Proposed …`, `**Claude …`, `**GPT …`, `**Gemini …`, or credits a model in brackets (`**Answer (Claude Opus 5.5, 7 Dec):**`) | Dropped with continuation lines and children, and so is a list item whose first child is one. A lead that only names a studied model (`**GPT-5.5 monitor:**`) is kept |
| `#tag` lines and inline tags | Dropped, with the rest of the line |
| Working notes: a `#FIXME`, `#TODO`, `#QUESTION`, `#NOTE`, `#XXX` or `#HACK` tag, nested forms (`#FIXME/run-experiments-or-perform-analysis`) too, inline, leading a list item, or glued to a word (`Band#FIXME/…`); a plain `TODO:`, `FIXME:` or `XXX:`; an unchecked `- [ ]` task | Dropped, with the rest of the line; a list item led by one goes with its sub-bullets, so questions written under a bare `- #FIXME/…` item go too. Any that survives is a leftover, and `--strict` blocks the upload (Yulong, 9 Dec 2026: the Google Doc never carries FIXMEs or TODOs) |
| Struck `- ~~item~~` and `- > quote` replies | Dropped with their children |
| Scratch: a callout, heading or list item labelled `Scratch`, or saying it is kept out of exports (`> [!NOTE] Scratch (to be excluded from exports)`, `## Scratch`, `- Scratch: …`, "(not for export)") | Dropped whole: the callout body, the heading with its subsections, the item with its children, whatever `--drop-section` is. "from scratch" in prose stays. A surviving "excluded from exports" label is a leftover (Yulong, 10 Dec 2026: scratch never goes into a Google Doc) |
| `(… Yulong to decide)` asides, `` `/Users/…` `` paths | Dropped |
| Headings matching `--drop-section` (default `logistics` or `(for <name>)`) | Dropped with their subsections |
| `\$` | `$` |
| "section 5", "(4.3)", "Appendix C.1", "Figure 8", and Bear heading links (`[[/Heading]]`, `[[Note/Heading]]`) | In-doc links to that heading or caption (an `<a href="#id">` imports as a Docs bookmark link) |
| Author placeholders ("source needed") | The sentence or parenthetical is dropped |
| Tables | Borders, cell padding, and a shaded bold header row |
| Paragraphs, bullets, headings | 10 pt after paragraphs, 4 pt after bullets, space around headings (Drive's import keeps only inline margins) |

**Drive's HTML import keeps text styles but drops paragraph shading, borders and `<blockquote>` (probed 9 Dec 2026).** So a callout is sent as tinted, indented text, and after every create, rebuild or patch `box_pass()` finds each paragraph by that tint (a quote by its grey) and sets the box and bar through the Docs API. A box whose paragraph is no longer a callout is cleared on the next run. If that pass fails, the export still succeeds with tinted text and prints a warning.

A figure taller than a page (about 650 pt at full width) overflows in Docs; split it into panels at the source rather than shrinking it.

Bear lets a table or a list start directly under a line of text; the script adds the blank line Markdown needs, or the table or list arrives as literal pipes and dashes. Any `[[`, tag, FIXME, callout marker or local path that survives is listed under `leftovers`, and `--strict` then refuses the upload.

## Two-way sync of Google Doc tabs: `gdoc-tab-sync`

Use it when the **Google Doc is the home** and someone else writes in it (a collaborator's research log, prompt tabs), and Yulong wants each tab as a Bear note he can read and edit. `bear2gdoc-sync` is the opposite case: Bear is the home and the doc is a copy, rebuilt from the note, which would overwrite a collaborator's edits and formatting. The exception is recorded in `rules/safety.md` ("Keep one copy").

```
gdoc-tab-sync tabs DOC_ID                                      # tab IDs and titles, [synced] marks
gdoc-tab-sync add DOC_ID --tab t.xxx --tab t.yyy [--follow-children]
gdoc-tab-sync list                                             # status per tab; a held tab says why
gdoc-tab-sync resolve t.xxx --keep doc|bear
gdoc-tab-sync remove t.xxx
```

- **One note per tab**, titled `<tab> · <doc title>`, tagged `#gdoc/synced`, with a Scratch callout naming the doc and how the sync works, then a `---` line. Everything below that line is the tab, one doc paragraph per line. Prompts kept in 1×1 tables become fenced code blocks; other tables become Markdown tables.
- **Every 5 minutes, with no expiry**, a launchd agent (`com.user.gdoc-tab-sync`) runs a three-way merge against the base saved at the last sync. A doc-only change rewrites the note body; the old note goes to `~/.local/state/gdoc-tab-sync/backups/`. A note-only change goes into the doc as text edits in place, with the tab ID on every request and `requiredRevisionId`, so it never lands in the wrong tab or over a concurrent edit. Changes on both sides, on lines that are not neighbours, are merged.
- **The doc's formatting is never rebuilt.** Untouched paragraphs keep every style (checked on 16 Dec 2026 on a copy of the derisk doc: no style change outside the edited paragraphs in five tabs). Changed text inherits its paragraph's font and colour and takes bold, italic, strikethrough and links from the Markdown line.
- **The sync holds a tab instead of guessing.** Nothing is written and a notification fires when both sides touched the same or neighbouring lines, or when a note edit needs the doc's structure: an image, a person, a date or a rich link (shown in `⟦⟧`), a table's shape, a code fence, or a bullet's nesting level. Make that change in the doc, then `resolve --keep doc`; or `--keep bear` to write the note's differences into the doc.
- `--follow-children` registers, on every run, any tab later added under the given tabs, so a new prompt tab under the research log gets its own note automatically.
- Like `bear2gdoc-sync`, it runs outside the sandbox and refuses to install its agent from a worktree. Registry, bases and backups live in `~/.local/state/gdoc-tab-sync/`; the log is `~/Library/Logs/gdoc-tab-sync.log`.

`bear2gdoc-sync add ... --expires never` keeps a one-way Bear → doc sync running until `remove`.

## Conventions

- **Todos and separate points are bullet lists, one item per line.** A task is its own `- [ ]` line so it can be ticked; sub-points nest two spaces under their parent. Never pack several items into one line with commas, semicolons or "then" — `- [ ] 19:30 session 2 — jobs 20m; then pings: A, B, C` becomes a `session 2` line with `jobs` and `pings` nested under it and A, B, C nested under `pings`. Match the marker the note already uses (`- [ ]` in a task list, `-` in a plain list).
- Identify a note by **ID** or title (case-insensitive). Prefer ID once you have one.
- Tags: `#single`, nested `#parent/child`. Surrounding `#` and whitespace are stripped from args. Spaces are allowed inside tag names.
- Timestamps: ISO 8601 UTC.
- Mutating tools (`edit_note`, `overwrite_note`, `append_to_note`, `add_tags`, …) return **only the metadata fields that changed** — inspect the response to catch unintended drops.
- For modification-date-preserving cleanups (e.g. tag-only bulk fixes), use the CLI's `--no-update-modified` flag — MCP doesn't expose this.
- Math (Bear 2.5+): `$...$` inline, `$$...$$` block — rendered live in the editor via MathJax. Escape literal dollar signs as `\$` so prices/amounts don't accidentally trigger math rendering.

## Failure modes (verified empirically)

| # | Failure | Mitigation |
|---|---|---|
| 1 | **Concurrent clobber risk** | MCP `overwrite_note` requires `baseHash` — pass the `hash` from a recent `read_note_content` (`get_note` returns none). Stale hash → call fails with "Note has changed since last read" |
| 2 | **Ambiguous `find`** | Add surrounding context, or pass `all: true` (+ `word: true` for whole-word) |
| 3 | **Find string missing** | `search_in_note` first to confirm presence |
| 4 | **Attachment-removal gate** | `edit_note`/`overwrite_note` refuses to drop inline attachment links. Preserve them, or declare the intended drops via `expectedRemovedAttachments: ["name.ext", ...]`. For pure deletes prefer `delete_attachment` |
| 5 | **`overwrite_note` strips title/tags** | Title regenerates from first `# heading`; missing inline `#tag` lines drop tags. Re-include both in new content |
| 6 | **Note lookup miss** | Resolve via `search_notes` if title fuzzy. Title lookup searches active notes only: for an archived or trashed note, `get_note`, `restore_note` and the rest fail with `note_not_found … use the note ID for trash/archive` — pass `id` (probed 2026-10-08). Find the id with `search_notes(query="@title \"…\"", location="trash", limit=5)` (or `location="archive"`) |
| 7 | **Encrypted note** | Reads return metadata only; edit/overwrite refuse. Filter `locked` from list results before bulk ops |
| 8 | **MCP tools missing from tool list** | They are deferred first: `ToolSearch("bear")` waits for a still-connecting server. If still absent, check `enabledPlugins` in `~/.claude/settings.json` has `"bear-mcp@productivity-tools": true`, then restart Claude Code. As a one-off, you can boot manually via `bearcli mcp-server` |
| 9 | **Full Disk Access** | Reads from a fresh terminal app fail opaquely. Grant Full Disk Access in System Settings → Privacy & Security |
| 11 | **Large note overflows the tool result** (`get_note(includeContent=true)` on a long journal comes back as "exceeds maximum allowed tokens" plus a dump file) | Size first with `get_note` (no content), then `read_note_outline` and `read_note_content(address=…)` — the **Read playbook** above. Don't `jq` the dump file; you'd still be holding a stale hash |
| 12 | **`find` matched a minute ago, now `string_not_found`** | The note changed under you (user editing live). Re-read only that section by `address`, retry with the current text, and shorten each `find` to the smallest unique span |
| 13 | **A guessed argument is silently ignored** (`section=` on `read_note_content` returned the whole 43 KB note, three times in parallel, 2026-10-08) | Load the schemas first — **Before the first call** above. The section argument is `address`. `guard_bear_mcp_args.sh` now refuses unknown keys |
| 14 | **Search returns every match** (`search_notes` with no `limit` returned 98 notes of metadata) | Pass `limit` <= 10, search `@title "exact phrase"`, and sweep in a subagent. The hook refuses a missing or larger `limit` |
| 15 | **`remove_tags` on a parent tag drops its nested tags** (`remove_tags(["debug"])` left a note tagged `#debug/macos #debug/bear` with no tags, 2026-12-06) | Don't call `remove_tags` on a parent tag. To drop its literal text, delete it from the tag line with `edit_note` (untested). After any removal, check the returned `tags` and add back the nested ones |
| 10 | **Dollar amounts render as garbled math** (e.g. `$5 ... $10` becomes math in the editor) | An unescaped `$`-pair triggered MathJax (Bear 2.5+, editor/reading view). Escape literal dollar signs as `\$` |

For CLI-specific failure modes (sandbox SIGABRT, PATH issues in cron, stdin/flag escaping), see [`references/cli.md`](references/cli.md).

## References

- Official CLI/MCP docs: <https://bear.app/faq/command-line-interface/>
- Bear 2.8 release (CLI + Claude connector + MCP): <https://blog.bear.app/2026/04/bear-2-8-bearcli-claude-connector-and-mcp-server/>
- Search syntax: <https://bear.app/faq/how-to-search-notes-in-bear/>
- CLI reference (for scripting/cron): [`references/cli.md`](references/cli.md)

## Bear-flavoured Markdown

Bear's own FAQ omits the colour encoding, so Yulong's copied-from-Bear examples are the source of truth: highlight is `==text==`, a coloured highlight is a coloured-dot emoji at the START of the span (`==🔴text==`, where 🔴 means flag this / verify before shipping; `==🟢proofread by Claude Fable 5.1, 8 Sep==`, where 🟢 means checked and clear), strikethrough is `~~text~~`, and underline is `~text~`. Don't use `==` or `~text~` in files that render as plain GitHub Markdown.

**Nothing separates the colour emoji from the text it marks** — `==🔴not recorded==`, never `==🔴 not recorded==`. The dot is a marker glued to the front of the span, not a word inside it, and a stray space renders as a gap in the highlight. This holds for every colour, not only 🔴.

**Callouts come in five types: `NOTE`, `TIP`, `IMPORTANT`, `WARNING` and `CAUTION`** (listed in the Bear MCP server's own instructions). A callout is a block quote whose first line is the type marker, and every following line carries its own `>`, because Bear disables lazy continuation:

```
> [!IMPORTANT]
> Merge PR 233 before installing the cron on hn.
```

Use them sparingly, for the one line a reader must not miss, not as a substitute for a highlight on a single phrase.

**Mark what changed when you edit a note Yulong has already read** (Yulong, 2026-11-30), so he doesn't reread the whole note:

- Put added material in a callout whose first line names the update, with an "Updated" label and the date and time. Bear has no NEW type, so use `IMPORTANT`:

  ```
  > [!IMPORTANT]
  > **Updated 30 Nov, 14:50:** what was added, in one line
  > - detail
  ```

- Put a correction of something the note said before in a `WARNING` callout, giving the old claim and the new one, led by the same **Updated** label.
- **Lead every comment, proposal or answer Claude writes into a note with a bold label**: `**Updated <date>, <time> (<exact model>):**`, `**Proposed (<date>):**`, or `**Answer (<exact model>, <date>):**`. `bear2gdoc.py` finds model comments only by that label, so unlabelled model text reaches the collaborators' Google Doc (Yulong, 2026-12-09: "model comments shouldn't be included"). **Follow the label with a `#claude` tag** (`**Answer (Claude Opus 5.5, 14 Dec):** #claude …`), so one tag search finds every comment Claude has left across the notes, as `#FIXME` finds Yulong's (Yulong, 2026-12-14). Start each comment on its own line, as a callout or a list item, never mid-paragraph: the exporter drops a tag with the rest of its line, so a mid-paragraph comment leaves its bold label behind in the shared copy (checked 14 Dec 2026). A list item whose first child is a model comment is dropped from the export with that comment, so answer a point of Yulong's as its last child, or below the list. In a table cell, the exporter cuts from the comment's bold label to the end of the cell and keeps the text before it (fixed 14 Dec 2026; before, a cell answer reached the shared copy).
- **Never name Yulong or write "you" in his own note**: write the decision or status itself ("Open: a second seed", "we waived"), and search the note for "Yulong" before finishing an edit. The rule and its examples: `~/.claude/checklists/writing.md`, paragraph "Never name the author in the author's own document".
- For a single changed phrase inside a line, a `==🟢…==` highlight is enough.
- At the next round of edits, fold the previous update callout back into the plain text, so only the latest round stands out. The folded text states the finding and drops the label and date: "Reverse test result, 8 Dec: models that evade…" becomes "Models that evade…" (`checklists/writing.md`, "State a finding, not its log entry").
- Artifact pages use the same alert syntax, plus their own `[!NEW]` and `[!CORRECTED]` (`artifact-writing`).

**Bear renders a ```` ```mermaid ```` fenced block as a diagram** (Yulong, 2026-11-18), on the Mac and the phone. So a flow, a state machine or a decision tree in a note is a Mermaid block, not ASCII art: the layout is automatic, a one-line edit redraws it, and box-drawing characters and emoji no longer drift out of line on a narrow screen. ASCII in a plain code block is still right where position carries the meaning (a timeline across the day, two columns side by side), which Mermaid lays out poorly. Keep Mermaid labels short and prefer `flowchart TD`, because the phone is narrow; the label and layout rules in `artifact-writing` (Mermaid layout) apply here too.

**Wikilinks are how the vault cross-references itself.** A link to another note is `[[Note Title]]`, and it resolves by **title**, not by ID — the same title lookup the rest of this skill uses, so it is case-insensitive and matches the note's first `# Heading` (Bear derives the title from that line). `search_notes(query="@wikilinks", limit=10)` finds notes that contain one and `@backlinks` finds notes that are linked to, so both are searchable state, not decoration.

Two consequences for editing:

- **`overwrite_note` that changes the first `# Heading` changes the note's title, and therefore what every inbound `[[...]]` was pointing at.** Before rewriting a heading, run `search_notes(query="@wikilinks \"Old Title\"", limit=10)` to see who links in. This skill does not document whether Bear repairs those links itself — check the affected notes rather than assuming either way.
- `[[Note Title]]` is a `find` anchor like any other string, so `edit_note` can retarget links in bulk (`{ find: "[[Old Title]]", replace: "[[New Title]]", all: true }`).

As with `==` and `~text~`, `[[...]]` does not link in files that render as plain GitHub Markdown.

**A wikilink in Bear reaches only Bear notes.** Pointing at a vault file with `[[file-name]]` links to nothing, and clicking it creates an empty Bear note with that title (seven such stubs on 8 Dec 2026). Write `` (vault: `file-name.md`) `` instead, with the basename or the shortest unique path suffix (`rules/vault-deliverables.md`). Before converting a note's links, look each target up in Bear by title: a match of under ~50 bytes is a stub from an earlier click, not a real note.

**Point at another part of the same note with a heading link, `[[/Heading text|label]]`**, not with bare "section 4.3" or "Appendix C.1" text (Yulong, 2026-12-08). Typing `[[` then `/` in Bear lists the note's headings, and that is the same syntax ([Bear FAQ](https://bear.app/faq/how-to-link-notes-together/)). The heading text must match exactly, `#` markers left out, so take it from `read_note_outline`. Inside a table cell the alias pipe is `\|`. A heading that contains `/` (such as `A.4 Controls/Baselines`) cannot be the target, because Bear may read the slash as a note/heading split; leave that reference as text, or rename the heading. `bear2gdoc.py` turns heading links into in-doc links in the Google Doc. Whether a click scrolls to a heading inside a list or a callout was not tested here; forum reports say it does not.

**A folded (collapsed) section is its heading line with `<!-- {"fold":true} -->` appended**, for example `#### Raw notes<!-- {"fold":true} -->`. Writing that line with `edit_note` gives a collapsed section (verified 2026-10-12). A folded heading hides everything up to the next heading of the same or higher level, so put content you want hidden at the END of its parent section. The comment is part of the heading's address — `### Bio\n#### Raw notes<!-- {"fold":true} -->` — so take addresses from `read_note_outline` rather than typing them.
