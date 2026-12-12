---
name: alfred-workflows
description: Build or change an Alfred workflow in this repo so it meets the basics — house-style icon, clear name and subtitles, a keyword that is quick to search and does not collide, Script Filter results with autocomplete, copy and an empty state, and logic in a testable script — then check it with alfred-workflow-check and hand Yulong the install command. Use when creating, editing, forking or reviewing an Alfred workflow, a Script Filter, or anything under config/alfred/workflows/.
---

# Alfred Workflows

Every Alfred workflow Yulong uses is versioned in `config/alfred/workflows/<slug>/` and copied into Alfred's preferences folder. A workflow is done when `alfred-workflow-check` passes, its script runs from the command line on real data, and Yulong has the install command.

## The basics

`alfred-workflow-check` (in `custom_bins/`, tested by `tests/test_alfred_workflow_check.py`) enforces these. ERROR fails; WARN is advice.

- **Icon.** `icon.png`, square, at least 256×256, in the house style: a flat-colour rounded square with a thick white glyph. Copy `make_icon.py` (next to this file), replace `glyph()`, pick a colour not already used, and run it with `uv run --script make_icon.py <dir>/icon.png --color R,G,B`. Look at the result with Read before committing. Alfred shows this icon on the workflow's result rows too, unless a row sets its own.
- **Metadata.** `name`, `description`, `createdby` and `readme` are not empty; `bundleid` starts with `com.yulong`; `readme` names its repo home `config/alfred/workflows/<slug>` (WARN).
- **Discoverable keyword.** Each typed input has a keyword, a `title` (or `text`) and a `subtext` that says what Return does. A keyword is short, comfortable to type and unique across all versioned workflows (the checker compares them, resolving `{var:…}` keywords to their user-configuration default). An input with no keyword is an internal step and is skipped.
- **Wiring.** Every object `uid` is an uppercase UUID from `uuidgen`, unique, and every connection points at a real object. Give each object a `uidata` position so the editor does not stack them (WARN).
- **Script Filter speed.** Set `queuedelayimmediatelyinitially` so results show on the first keystroke, and a `runningsubtext` (both WARN).
- **Scripts exist and parse.** Every `./file` a script object runs must be in the folder, and `.zsh` and `.sh` files must pass `zsh -n` or `bash -n`.

## Quick search: what a good Script Filter returns

The checker cannot see the JSON a script prints, so check these by running the script yourself.

- `title` and `subtitle` on every row; the subtitle says what Return does ("↵ Forget: …").
- `arg` for the action and `autocomplete` so Tab fills the query.
- `text.copy` and `text.largetype`, so ⌘C copies and ⌘L shows the value large. For a URL, also `quicklookurl` (⇧ previews it).
- An empty state: one row with `"valid": false` that says nothing matched, never an empty list.
- Leave `uid` out unless Alfred should learn the order from your picks. With `uid`, Alfred reorders results by use and writes rows to its knowledge database.
- If the script filters the query itself, set `alfredfiltersresults` to false. If Alfred filters, set it true and give each row a `match` string.

## Keep logic in a script, not in the plist

Put the logic in a file next to `info.plist` (`forget.zsh`, for example) and call it from the plist as `/bin/zsh ./name.zsh <mode> "$1"` with `scriptargtype` 1 (argv). Alfred runs it from the workflow folder and does not load Yulong's shell profile, so call tools by absolute path (`/usr/bin/sqlite3`) or use only what macOS ships. Use a zsh script for glue and Python for real logic, per `coding-conventions.md`.

Make the script testable from the command line: let an environment variable point it at a copy of its data (`ALFRED_DB_DIR` in `forget.zsh`), test on a copy of the real files, and pipe the output through `python3 -m json.tool` to see the rows. Quote any user text before it goes into SQL or a shell command.

## Install

Alfred reads workflows from its synced preferences folder: `/Users/yulong/Library/CloudStorage/Dropbox/config/Alfred.alfredpreferences/workflows/user.workflow.<UUID>/`. Find an installed workflow's folder by its `bundleid`: `grep -l <bundleid> <that folder>/*/info.plist`. Auto mode blocks Claude from writing there, so give Yulong the copy command, multiline:

```
cp \
  /Users/yulong/code/dotfiles/config/alfred/workflows/<slug>/* \
  "/Users/yulong/Library/CloudStorage/Dropbox/config/Alfred.alfredpreferences/workflows/user.workflow.<UUID>/"
```

For a new workflow, add a `mkdir -p` of that folder first, with a fresh `uuidgen` UUID. A change in the repo does nothing until it is copied again, so every hand-off that changes a workflow ends with this command.

## Verify

1. `alfred-workflow-check` exits 0.
2. The script runs from the command line on a copy of real data and prints the rows you expect, including the empty state.
3. Yulong tries it in Alfred after installing. Only that shows Alfred picked it up; say so in the hand-off rather than claiming it works.
