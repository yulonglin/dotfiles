# Vault Deliverables

**Notes Yulong reads and writes go in Bear by default**, not the vault: Bear has backlinks and search by title, and the vault has neither yet (Yulong, 2026-12-04). Extend the note that already covers the topic before creating a new one, and when two notes overlap, propose merging them; a pile of overlapping notes is the failure, not a missing note. The vault keeps what Bear cannot hold well: figures, PDFs, rendered pages, and agent-facing records such as run directories and raw sweep output.

**Every deliverable has one reader-facing home**; a second copy drifts and nobody can tell which is current. If it already lives where Yulong reads on his phone — a Bear note, an Artifact, a Google Doc, a PR — that is its only home: no copy in `~/vault`. If it would otherwise exist only on this machine or a server (a report, figure, rendered page or PDF), put it in `~/vault`, which Obsidian Sync carries to his phone and Mac, as part of delivering. Code, data, logs, `.eval` files and build trees never go in. Give the one path or link in the closing summary.

Place it where the layout hook allows: research under `research/<topic>/` in `specs/`, `plans/`, `docs/`, `runs/<YYYY-MM-DD-slug>/` or `assets/`; tool work under `tooling/<repo>/`. A batch of binaries gets an index note naming each file and its source path and commit.

**Every note's filename is unique across the vault and Bear**, because search, quick-open and wikilinks all resolve by name. Only files a tool loads by their exact name repeat (`CLAUDE.md`, `AGENTS.md`, `SKILL.md`, a repo's root `README.md`); everything else carries its topic and date, such as `2026-12-04-status-stocktake.md` or `status-stocktake-slack-index.md`, never `README.md`, `index.md`, `notes.md` or `STATUS.md` inside a folder.

**Links between notes are wikilinks** — `[[2026-12-04-status-stocktake]]`, `[[Note Title]]` or `[[Note Title|alias]]` — in vault files and Bear notes alike, because Obsidian and Bear resolve them and keep backlinks, while a relative Markdown link such as `[x](slack-index.md)` opens nothing on the phone. Links that leave the notes (a URL, an absolute path in a chat reply) keep their own form.

Sync carries only markdown, images and PDF, under ~5 MB per file. Copy, never symlink — a symlink inside a synced vault can read as a deletion and propagate it.
