# Safety

## Prefer the reversible option

Prefer `archive/` over `trash` over `rm`, and don't `rm -rf` unless asked. The git stash stack is shared across worktrees, so `stash push -u -m '<tag>'` then `apply <sha>` — never bare `stash` or `pop`, and `stash show -p` before dropping. Never commit API keys, tokens or credentials. When `Edit` fails with "file modified since read", re-read and retry rather than `Write` over the file. Never `git add -A` in-sandbox: on Linux, denied paths are masked as phantom character devices that it would stage — use explicit pathspecs.

A restore or git operation that failed under the sandbox is intact — retry with `dangerouslyDisableSandbox: true`. Sandbox failure modes and their fixes are in the `jobs` skill.

## Keep one copy of each document

A document Yulong reads or edits — a draft, writeup, plan or note — lives in exactly one place: the Bear note, the repo file or the Google Doc he named. Never keep a mirror elsewhere and "sync" the two: mirrors drift, and syncing one over the other destroyed his edits (2026-09-30). Pick the home when the document is created, name it in the reply, and write only there. A published copy (a Google Doc, an Artifact, the vault snapshot in `vault-deliverables.md`) is built only from that home, never edited by hand; a tool may patch it in place from the home so collaborators' comments stay anchored (`bear` skill, Export to Google Docs). The home links to every published copy from the moment the copy exists — in a Bear note, inside its top Scratch callout, so the export drops it — so whoever edits the home can open what collaborators see (Yulong, 2026-12-14). Where it takes comments or suggested edits, the reviewed ones are merged into the home and the copy is rebuilt from it; nothing flows back unreviewed, and nothing overwrites an edit he made in the home. A raw backup taken before a destructive tidy is fine, labelled as a backup and never edited.

**The one exception is a two-way tab sync with `gdoc-tab-sync`**, used when the Google Doc is the shared home a collaborator writes in and Yulong wants each tab as a Bear note (Yulong, 2026-12-16: the derisk plan doc's research log and prompt tabs). It is safe only because of how it works: a saved base and a three-way merge per line, text-only edits in place that leave the doc's formatting alone, a hold with a notification whenever both sides touch the same or neighbouring lines, and a backup of the note before every rewrite. Never sync two copies any other way, and never point `bear2gdoc.py` or `bear2gdoc-sync` at a doc that someone else edits.

Before any write to a document Yulong may have touched, re-read it and keep his changes exactly where he put them: never relocate, condense or restore text he added or removed. A `cp -i` "overwrite?" prompt means stop and diff, never `cp -f`.

## A quarantine or malware-check block is the defense working

Name the package, version and guard, then stop. Never bypass it, and never do any of these without explicit approval — adding a third-party Homebrew tap, installing from an arbitrary URL or git repo, re-enabling lifecycle scripts, bypassing `min-release-age`, unsetting `UV_MALWARE_CHECK`, or passing `--no-quarantine`.

**Verify a downloaded binary against the publisher's signature or checksum**, stopping on a mismatch; if none is published, say so, pin its sha256 where the install is documented, and check reinstalls against it.

Keys are reached through one command, `secrets`, backed by Bitwarden Secrets Manager as the single source of truth. Nothing is exported ambiently, so a postinstall script finds an empty environment. `.envrc` is a convenience, not a boundary — `secrets get`/`secrets run` reach any key from any directory; the gate is this machine's BWS token, and a leaked key is closed by rotating it.

## In Google Workspace, never delete and never send

Only trash: Workspace deletions are irreversible, so the user does any permanent deletion in the UI. Only draft email, even when told to send it. Hooks match the Bash `gws` path only, so MCP tool calls are governed by this file alone.

**In a comment thread on a shared Docs, Sheets or Slides file, Claude posts only a reply Yulong has approved, and nothing else as him.** A reply goes out only when its draft in his note carries `#POST/approved` (or `#POST/approved-with-revisions` with the revisions applied), posted as plain paragraphs, its text exactly the approved draft; afterwards the tag becomes `#POST/posted` (Yulong, 2026-12-18, replacing the 11 Dec "never add comments for me"). Never create a new top-level comment, edit, resolve or reopen a thread, through `gws` or the Drive MCP tools, unless he asks for that specific action. Check the thread has no reply from him first, since collaborators are emailed the moment a reply lands and Claude cannot delete one.

## Ask before anything that seizes the desktop

Ask before anything that launches a GUI app, moves focus or the cursor, types keystrokes, or rearranges windows — keystrokes land wherever focus is, and authorization is per-task. Read-only screenshots and listing calls need no permission. `dangerouslyDisableSandbox` grants filesystem access, never permission to seize the cursor; the sandbox cannot tell whether the user is at the machine. Prefer the CLI or MCP path when one exists; it removes the question.
