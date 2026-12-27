---
name: zotero
description: Manage Yulong's Zotero library — add papers, attach PDFs for offline reading, merge duplicates, file into collections, tag and rank a reading list — through the Zotero web API, since the local API is read-only here. Use when asked to add or download papers into Zotero, build or rank a reading list ("for the flight"), deduplicate or clean up Zotero collections, or tag papers.
---

# Zotero

## How to reach the library

| Route | Reads | Writes | Notes |
|---|---|---|---|
| `zotero-cli` (`zotero-mcp-server` uv tool) | yes | no | `zotero-mcp authorize-local --status` reports "Write mode: none" until someone clicks *Always Allow* in Zotero; local API also needs Settings > Advanced > "Allow other applications" |
| Copy of `~/Zotero/zotero.sqlite` (+ `-wal`) in `$TMPDIR` | yes, fastest inventory | never | Never write the live database |
| Web API, `scripts/zapi.py` | yes | yes | User library `17403428`; key is `ZOTERO_API_KEY` in `secrets` (user library read/write/files, groups read-only). Changes sync down to the desktop app |

- `secrets get ZOTERO_API_KEY` reaches Bitwarden over TLS, which fails inside the sandbox (`OSStatus -26276`). Run the whole command unsandboxed with the key inlined as `ZOTERO_API_KEY=$(secrets get ZOTERO_API_KEY) python3 script.py`. Writing the key to a file is blocked by auto mode, so don't.
- The group library `sandbagging-detection` (libraryID 2) is shared and read-only to the key: report its duplicates, never touch it.

## Policy (Yulong, 16 Dec 2026)

- **One item per paper.** The arXiv record is the main item (`itemType: preprint`, `archiveID: arXiv:<id>`, DOI `10.48550/arXiv.<id>`, full arXiv authors and abstract). arXiv beats OpenReview or proceedings because it is updated later.
- **Attach, per paper:** the arXiv PDF (always — offline reading is the point), then linked-URL attachments for the Article (lab blog, LessWrong/AF post), Code (GitHub) and Website where they exist. Verify every URL by fetching it; never guess one.
- **Article-only items** (a LessWrong post, a Transformer Circuits page) get a PDF printed with headless Chrome. It runs without a window and gives a PDF the reader, phone and iPad can annotate:

  ```
  "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
    --headless=new --disable-gpu --no-pdf-header-footer \
    --user-data-dir=<scratch>/chrome-prof --virtual-time-budget=20000 \
    --print-to-pdf=<out>.pdf <url>
  ```

  It must run unsandboxed. Check the PDF with `pdftotext -l 1 <out>.pdf -`.
- **Tags stay few:** a project tag (`no-cot-monitoring`), one priority tag (`1-must-read`, `2-should-read`, `3-skim`, coloured red, orange and grey through `PUT /settings/tagColors`, so keys 1–3 toggle them), and topic tags that mirror the subcollections. Strip arXiv's automatic `Computer Science - …` tags.
- **Rank** goes on the first line of Extra as `Reading rank: 07 (P1)`, so sorting by the Extra column orders the list.

## Merging duplicates

1. Group by arXiv ID taken from the URL, Extra or archiveID; group non-arXiv items by normalised title. Stub copies made by an earlier agent often carry a lab or venue URL and a short title ("Activation Oracles", a `deepmind.google` page), so check for those by hand and map them to their arXiv ID.
2. Compare each copy's title with arXiv's. A title that is not on arXiv at all is a garbled copy; a different real paper must not be merged.
3. Keeper: the copy with a PDF child, else the one with the most creators. Rewrite it as the arXiv preprint and union the collections and tags onto it. Move the other copies' children to it (`PATCH parentItem`), turn their non-arXiv URLs into linked-URL attachments, then trash the copies with `PATCH {"deleted": 1}` (restorable). Never use a web-API `DELETE`.
4. Dry-run first and print the plan as JSON. Make writes retry on 429/5xx and proxy `504 Tunnel` errors, because a long run hits them. Re-runs must be idempotent: rebuild the plan from live state each time.

## File uploads

`scripts/zapi.py::upload_file` creates an `imported_url` attachment, then authorises the upload (`POST /items/<key>/file` with md5, filename, filesize and mtime), POSTs prefix + bytes + suffix to the returned S3 URL, and registers the `uploadKey`. Free Zotero storage is 300 MB, and this library filled it on 16 Dec 2026: the server answered `413 File would exceed quota (304.5 > 300)`. On a quota error, trash the empty attachment the failed upload left behind, then attach the file as `linkMode: linked_file` with an absolute `path` under `~/Zotero/linked-pdfs/` (`zapi.link_file`). It opens offline on this Mac but does not sync to the phone or iPad. More storage is a paid plan, Yulong's call. A file is offline only once the desktop app has synced it into `~/Zotero/storage/`, so check there before calling the work done.

## Verify

- Re-list the collection over the web API: no repeated arXiv IDs, every item a preprint with authors, and each one has a PDF child.
- Spot-check one item in `~/Zotero/storage/` after the desktop app syncs.
