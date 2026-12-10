"""Patch a Google Doc in place so it matches a freshly imported copy, keeping comment anchors.

bear2gdoc imports the new HTML as a scratch doc (Drive does the HTML conversion), then this module
changes only the spans of the live doc that differ from the scratch doc. A full re-upload would
replace the whole body and detach every comment; a patch leaves untouched text, and the comments
anchored to it, where they are.

How a patch is built:
  1. Both docs are flattened into containers (the body, and each table cell) of characters, each
     character keyed by its text style (link targets compared separately). Images are one character
     keyed by a content hash; a table is one item keyed by its shape and contents.
  2. Structure pass: tables are aligned with difflib over the body items. A table that gained or lost
     rows or columns gets just those inserted or deleted (the rest keep their comments; rows first,
     then columns in a second pass); a new table is inserted empty beside the paragraph next to its
     place, and a removed one is deleted. After this the live doc has the new doc's tables in count,
     order and shape, and the passes below fill and fix them like any other cell.
  3. Per container, paragraphs are aligned with difflib; each changed run of paragraphs becomes one
     region, trimmed to its common prefix and suffix, so only the changed middle is deleted and
     re-inserted (with explicit text styles and links). Regions are applied from the end backwards.
  4. A second pass, on the re-fetched doc (now aligned one to one), fixes paragraph styles, bullets
     and nesting, stray text styles, link targets (an in-doc link to a heading is rewritten to that
     heading's id, so a renamed heading or a retargeted link is fixed in place), and table cell
     styles, column widths and pinned header rows.
  5. verify() compares the result with the scratch doc; any remaining difference is reported.

What it still cannot patch raises NeedRebuild and leaves the doc as it was: a nested table, a column
change in a table with merged cells (Markdown tables have none), and an inserted horizontal rule (the
Docs API has no request that inserts one).

Stdlib only; talks to the Docs API through `gws`.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import os
import sys
import re
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

OBJ, RULE, OTHER = "￼", "￻", "￺"
TS_FIELDS = ["bold", "italic", "underline", "strikethrough", "smallCaps", "baselineOffset",
             "fontSize", "weightedFontFamily", "foregroundColor", "backgroundColor"]
PS_FIELDS = ["alignment", "spaceAbove", "spaceBelow", "indentStart", "indentFirstLine", "lineSpacing"]
INDENT_FIELDS = {"indentStart", "indentFirstLine"}  # a list item's indent comes from its bullet


def wanted_pstyle(b: "Para") -> dict:
    """The paragraph style fields a patched paragraph must match: spacing for every paragraph,
    indents only off lists."""
    want = {"namedStyleType": b.pstyle.get("namedStyleType", "NORMAL_TEXT")}
    want.update({f: b.pstyle[f] for f in PS_FIELDS if f in b.pstyle and not (b.bullet and f in INDENT_FIELDS)})
    if not b.bullet:  # an import omits a zero indent, but a live paragraph may still carry an old one
        want.update({f: ZERO_PT for f in INDENT_FIELDS if not want.get(f, {}).get("magnitude")})
    return want


ZERO_PT = {"magnitude": 0, "unit": "PT"}


def same_pstyle(f: str, have, want) -> bool:
    """A zero indent reads back as absent, {"unit": "PT"} or magnitude 0; all mean the same."""
    if f in INDENT_FIELDS:
        return ((have or {}).get("magnitude") or 0) == ((want or {}).get("magnitude") or 0)
    return have == want


def u16(ch: str) -> int:
    """Length of one character in the Docs API's UTF-16 index units."""
    return 2 if ord(ch) > 0xFFFF else 1


class NeedRebuild(Exception):
    """The difference cannot be patched in place."""


class DocChanged(Exception):
    """The live doc changed after the rehearsal copy was taken, so the rehearsal no longer vouches for it."""


def gws(*args: str, body: dict | None = None) -> dict:
    cmd = ["gws", *args] + (["--json", json.dumps(body)] if body is not None else [])
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"gws {' '.join(args[:3])} failed: {r.stderr[-600:] or r.stdout[-600:]}")
    out = r.stdout[r.stdout.find("{"):] if "{" in r.stdout else "{}"
    return json.loads(out)


def get_doc(doc_id: str) -> dict:
    return gws("docs", "documents", "get", "--params", json.dumps({"documentId": doc_id}))


WARNINGS: list[str] = []


CHUNK_BYTES = 400_000  # gws takes the body as one argument; macOS caps all arguments at 1 MiB


def batch(doc_id: str, requests: list[dict], revision: str | None = None) -> None:
    """batchUpdate, split into chunks small enough for one command line. The requests are already in
    application order, so consecutive chunks mean the same as one batch. Each chunk requires the
    revision the previous one left, so a collaborator's edit between chunks is refused, not overwritten."""
    chunk: list[dict] = []
    size = 0
    for r in requests:
        n = len(json.dumps(r))
        if chunk and size + n > CHUNK_BYTES:
            revision = _batch(doc_id, chunk, revision)
            chunk, size = [], 0
        chunk.append(r)
        size += n
    _batch(doc_id, chunk, revision)


def _batch(doc_id: str, requests: list[dict], revision: str | None = None) -> str | None:
    """One atomic batchUpdate; returns the revision it left. The API cannot list bookmarks, so a link
    to a bookmark that no longer exists (its paragraph was deleted) is found only when the batch is
    refused: that link is dropped, a warning recorded, and the batch retried."""
    if not requests:
        return revision
    for _ in range(100):
        body: dict = {"requests": requests}
        if revision:
            body["writeControl"] = {"requiredRevisionId": revision}
        try:
            resp = gws("docs", "documents", "batchUpdate", "--params", json.dumps({"documentId": doc_id}), body=body)
            return (resp.get("writeControl") or {}).get("requiredRevisionId")
        except RuntimeError as e:
            m = re.search(r"requests\[(\d+)\]\.updateTextStyle: Cannot link to an invalid bookmark", str(e))
            if not m:
                raise
            req = requests[int(m.group(1))]["updateTextStyle"]
            req["textStyle"].pop("link", None)
            WARNINGS.append(f"link at index {req['range']['startIndex']} left unlinked: its bookmark target is gone")
    raise RuntimeError("too many invalid bookmark links")


# ---------------------------------------------------------------- flattening

@dataclass
class Para:
    start: int
    end: int
    chars: list[str] = field(default_factory=list)
    keys: list[str] = field(default_factory=list)
    idx: list[int] = field(default_factory=list)      # doc index of each char
    styles: list[dict] = field(default_factory=list)  # raw textStyle of each char
    objs: list[str | None] = field(default_factory=list)  # inline object id per char
    pstyle: dict = field(default_factory=dict)
    bullet: dict | None = None
    heading_id: str | None = None

    @property
    def text(self) -> str:
        return "".join(self.chars)

    def key(self) -> tuple:
        return (self.text, tuple(self.keys))


@dataclass
class Table:
    start: int
    shape: tuple
    cells: list[list[list[Para]]]
    end: int = 0

    def key(self) -> tuple:
        return ("table", self.shape, tuple(p.key() for row in self.cells for c in row for p in c))


def style_key(ts: dict) -> str:
    d = {k: ts[k] for k in TS_FIELDS if ts.get(k) not in (None, False, {}, "")}
    # Docs' own defaults, which the API stores as absent when written explicitly
    if d.get("baselineOffset") == "NONE":
        del d["baselineOffset"]
    wff = d.get("weightedFontFamily") or {}
    if wff.get("fontFamily") == "Arial" and wff.get("weight", 400) == 400:
        del d["weightedFontFamily"]
    link = ts.get("link") or {}
    if "url" in link:
        d["link"] = link["url"]
    return json.dumps(d, sort_keys=True)


def flatten(content: list[dict], img_key: dict[str, str]) -> list:
    items: list = []
    for e in content:
        if "paragraph" in e:
            pg = e["paragraph"]
            p = Para(e["startIndex"], e["endIndex"], pstyle=pg.get("paragraphStyle", {}),
                     bullet=pg.get("bullet"), heading_id=pg.get("paragraphStyle", {}).get("headingId"))
            for x in pg["elements"]:
                ts = x.get("textRun", {}).get("textStyle", {})
                if "textRun" in x:
                    off = 0  # indices are UTF-16 code units: an emoji takes two
                    for ch in x["textRun"]["content"]:
                        p.chars.append(ch); p.keys.append(style_key(ts)); p.idx.append(x["startIndex"] + off)
                        p.styles.append(ts); p.objs.append(None)
                        off += u16(ch)
                elif "inlineObjectElement" in x:
                    oid = x["inlineObjectElement"]["inlineObjectId"]
                    p.chars.append(OBJ); p.keys.append("img:" + img_key.get(oid, oid)); p.idx.append(x["startIndex"])
                    p.styles.append({}); p.objs.append(oid)
                else:
                    kind = next((k for k in x if k not in ("startIndex", "endIndex")), "other")
                    for k in range(x["endIndex"] - x["startIndex"]):
                        p.chars.append(RULE if kind == "horizontalRule" else OTHER); p.keys.append(kind)
                        p.idx.append(x["startIndex"] + k); p.styles.append({}); p.objs.append(None)
            items.append(p)
        elif "table" in e:
            t = e["table"]
            cells = [[flatten(c["content"], img_key) for c in r["tableCells"]] for r in t["tableRows"]]
            if any(not isinstance(x, Para) for row in cells for c in row for x in c):
                raise NeedRebuild("nested table")
            items.append(Table(e["startIndex"], (t["rows"], t["columns"]), cells, e["endIndex"]))
        # sectionBreak / tableOfContents: not editable content
    return items


def image_keys(doc: dict, manifest: list[str] | None) -> dict[str, str]:
    """Identity per inline object: the manifest's source hash by position when it fits, else a hash
    of the bytes Google serves (identical for identical uploads)."""
    order = []

    def walk(content):
        for e in content:
            for x in e.get("paragraph", {}).get("elements", []):
                if "inlineObjectElement" in x:
                    order.append(x["inlineObjectElement"]["inlineObjectId"])
            for r in e.get("table", {}).get("tableRows", []):
                for c in r["tableCells"]:
                    walk(c["content"])

    walk(doc["body"]["content"])
    if manifest is not None and len(manifest) == len(order):
        return dict(zip(order, manifest))
    keys = {}
    for oid in order:
        uri = doc["inlineObjects"][oid]["inlineObjectProperties"]["embeddedObject"]["imageProperties"]["contentUri"]
        keys[oid] = "b" + hashlib.sha1(fetch(uri)).hexdigest()[:15]
    return keys


def fetch(uri: str, tries: int = 5) -> bytes:
    for k in range(tries):
        try:
            return urllib.request.urlopen(uri, timeout=60).read()
        except (OSError, urllib.error.URLError):  # HTTPError is a URLError; 5xx from the image host is transient
            if k == tries - 1:
                raise
            time.sleep(2 * (k + 1))
    raise AssertionError


# ---------------------------------------------------------------- links

class Links:
    """Resolve in-doc link targets. Scratch links map to the HTML hrefs by order; a live bookmark
    is known only where it was seen on an unchanged run beside a scratch link."""

    def __init__(self, scratch_items: list, hrefs: list[str], targets: dict[str, str], moved: set[str] = frozenset()):
        self.targets = targets            # href -> heading text (headings only)
        self.moved = set(moved)           # hrefs that a link label now points at instead of an older target
        self.scratch: dict[str, str] = {}  # scratch bookmark/heading id -> href
        runs = []
        prev = None
        for p in iter_paras(scratch_items):
            for ts in p.styles:
                link = ts.get("link") or {}
                tid = link.get("bookmarkId") or link.get("headingId") or (link.get("bookmark") or {}).get("id") or (link.get("heading") or {}).get("id")
                if tid and tid != prev:
                    runs.append(tid)
                prev = tid
        self.ok = len(runs) == len(hrefs)
        if self.ok:
            for tid, h in zip(runs, hrefs):
                self.scratch.setdefault(tid, h)
        self.live_bm: dict[str, str] = {}   # href -> live bookmark id
        self.live_heading: dict[str, str] = {}  # heading text -> live headingId

    def learn_live(self, live_items: list) -> None:
        self.live_heading = {}  # rebuilt each time: a patch renames headings
        for p in iter_paras(live_items):
            if p.heading_id:
                self.live_heading.setdefault(p.text.strip().lower(), p.heading_id)

    def pair(self, live_style: dict, scratch_style: dict) -> None:
        ll, sl = live_style.get("link") or {}, scratch_style.get("link") or {}
        href = self.href(sl)
        if href and ll.get("bookmarkId"):
            self.live_bm.setdefault(href, ll["bookmarkId"])

    @staticmethod
    def tid(link: dict) -> str | None:
        return link.get("bookmarkId") or link.get("headingId") or (link.get("bookmark") or {}).get("id") or (link.get("heading") or {}).get("id")

    def href(self, link: dict) -> str | None:
        t = self.tid(link)
        return self.scratch.get(t) if t else None

    def live_link(self, scratch_link: dict) -> dict | None:
        """The link to write in the live doc for a scratch link, or None to leave the text unlinked."""
        if not scratch_link:
            return None
        if "url" in scratch_link:
            return {"url": scratch_link["url"]}
        text = self.targets.get(self.href(scratch_link) or "")
        if text and text.lower() in self.live_heading:
            return {"headingId": self.live_heading[text.lower()]}
        # Drive's HTML import makes bookmarks the API will not link to (measured 2026-12-09:
        # "Cannot link to an invalid bookmark ID" even on a fresh import's own bookmark ids)
        return None

    def same(self, live_link: dict, scratch_link: dict) -> bool | str | None:
        """True/False when the targets can be compared, None when the live target is unknown,
        "lost" when the new version has an in-doc link the live text lacks (it cannot be written)."""
        if scratch_link and not live_link and "url" not in scratch_link:
            return "lost"
        if bool(live_link) != bool(scratch_link):
            return False
        if not live_link:
            return True
        if "url" in live_link or "url" in scratch_link:
            return live_link.get("url") == scratch_link.get("url")
        # a link to a heading the live doc can name is right only as a link to that heading's id;
        # an older bookmark link, or one to another heading, is rewritten in place
        want = self.live_link(scratch_link)
        if want:
            return live_link.get("headingId") == want["headingId"]
        href = self.href(scratch_link)
        if not href:
            return None
        if href in self.moved:  # its label now points elsewhere, and that target cannot be written
            return False
        if live_link.get("headingId"):
            text = self.targets.get(href)
            return None if text is None else self.live_heading.get(text.lower()) == live_link["headingId"]
        if live_link.get("bookmarkId"):
            known = self.live_bm.get(href)
            return None if known is None else known == live_link["bookmarkId"]
        return None


def iter_paras(items: list):
    for it in items:
        if isinstance(it, Para):
            yield it
        else:
            for row in it.cells:
                for c in row:
                    yield from c


# ---------------------------------------------------------------- structure pass: tables

def _cell_loc(t: Table, row: int, col: int = 0) -> dict:
    return {"tableStartLocation": {"index": t.start}, "rowIndex": row, "columnIndex": col}


def row_ops(a: Table, b: Table) -> list[tuple[tuple, dict]]:
    """Row inserts and deletes that give live table a the rows of b. When the column count changed
    too, rows are compared on the leading columns both have, and column_ops follows in the next
    structure pass."""
    w = min(a.shape[1], b.shape[1])
    ka = [tuple(p.key() for c in row[:w] for p in c) for row in a.cells]
    kb = [tuple(p.key() for c in row[:w] for p in c) for row in b.cells]
    return _line_ops(a, ka, kb, lambda r: _cell_loc(a, r),
                     lambda loc, after: {"insertTableRow": {"tableCellLocation": loc, "insertBelow": after}},
                     lambda loc: {"deleteTableRow": {"tableCellLocation": loc}})


def column_ops(a: Table, b: Table) -> list[tuple[tuple, dict]]:
    """Column inserts and deletes that give live table a the columns of b (same row count)."""
    if any(len(row) != t.shape[1] for t in (a, b) for row in t.cells):
        raise NeedRebuild("a column changed in a table with merged cells")
    ka = [tuple(p.key() for row in a.cells for p in row[c]) for c in range(a.shape[1])]
    kb = [tuple(p.key() for row in b.cells for p in row[c]) for c in range(b.shape[1])]
    return _line_ops(a, ka, kb, lambda c: _cell_loc(a, 0, c),
                     lambda loc, after: {"insertTableColumn": {"tableCellLocation": loc, "insertRight": after}},
                     lambda loc: {"deleteTableColumn": {"tableCellLocation": loc}})


def _line_ops(a: Table, ka: list, kb: list, loc, ins_req, del_req) -> list[tuple[tuple, dict]]:
    """Inserts and deletes of rows (or columns) of live table a, aligned by content, so an unchanged
    line, and the comments in it, stays put; inserted lines are empty (Docs copies the neighbour's
    cell style, which the style pass corrects) and the cell pass fills them. Keys sort descending:
    last line first, and at one line the insert after it before its own delete, so every index
    still means the original line."""
    dele: set[int] = set()
    ins: dict[int, int] = {}  # live line n -> lines to insert after it (-1: before line 0)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=ka, b=kb, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        paired = min(i2 - i1, j2 - j1)  # a replaced run: pair lines by position, the cell pass rewrites them
        dele.update(range(i1 + paired, i2))
        if j2 - j1 > paired:
            after = i1 + paired - 1
            ins[after] = ins.get(after, 0) + (j2 - j1 - paired)
    ops: list[tuple[tuple, dict]] = []
    for n in range(len(ka) - 1, -2, -1):
        for _ in range(ins.get(n, 0)):
            ops.append(((a.start, n, 1), ins_req(loc(max(n, 0)), n >= 0)))
        if n in dele:
            ops.append(((a.start, n, 0), del_req(loc(n))))
    return ops


def plan_structure(live_items: list, new_items: list) -> list[dict]:
    """Requests that give the live body the new body's tables, in count, order and shape, touching
    no table that is unchanged. Text around and inside the tables is left to the text pass.

    Tables are matched through a difflib alignment of all body items (a table keyed by its full
    contents), so an unchanged table anchors the match. In each changed run, tables are paired by
    position: a different row count gets row_ops (none when only cell text changed), else a
    different column count gets column_ops; when both changed, patch() runs this again and the
    columns follow in the second pass. An unpaired live table is deleted. An unpaired new table is
    inserted, empty, at the end of the live paragraph before its place (Docs leaves a new empty
    paragraph after it, which the text pass removes or reuses). Where that live paragraph belongs
    after the new table instead (it follows a table, or reads more like the paragraph after the new
    table than the one before), the table goes in at its start, so that paragraph, and the comments
    on it, stay put (Docs then adds the empty paragraph before the table)."""
    ops: list[tuple[tuple, dict]] = []  # (sort key, request); applied in descending key order

    def insert(anchor: int, b: Table, order: int, at_start: bool = False) -> None:
        p = live_items[anchor]
        at = p.start if at_start else p.end - 1
        ops.append(((at, -1, order), {"insertTable": {"rows": b.shape[0], "columns": b.shape[1],
                                                       "location": {"index": at}}}))

    def delete(a: Table) -> None:
        ops.append(((a.start, len(a.cells), 2), {"deleteContentRange": {"range": {"startIndex": a.start, "endIndex": a.end}}}))

    def text_near(j: int) -> str | None:
        return new_items[j].text if 0 <= j < len(new_items) and isinstance(new_items[j], Para) else None

    def belongs_after(p: Para, j: int) -> bool:
        """Does live paragraph p match the paragraph after new table j better than the one before?"""
        before, after = text_near(j - 1), text_near(j + 1)
        if after is None:
            return False
        def sim(t: str | None) -> float:
            return difflib.SequenceMatcher(a=p.text, b=t or "", autojunk=False).ratio()

        return sim(after) > sim(before)

    sm = difflib.SequenceMatcher(a=[x.key() for x in live_items], b=[x.key() for x in new_items], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        lt = [i for i in range(i1, i2) if isinstance(live_items[i], Table)]
        nt = [j for j in range(j1, j2) if isinstance(new_items[j], Table)]
        for k in range(max(len(lt), len(nt))):
            if k < len(lt) and k < len(nt):
                a, b = live_items[lt[k]], new_items[nt[k]]
                if a.shape[0] != b.shape[0] or a.shape[1] == b.shape[1]:
                    ops += row_ops(a, b)  # rows aligned by content; none when only cell text changed
                else:
                    ops += column_ops(a, b)
            elif k < len(lt):
                delete(live_items[lt[k]])
            else:
                # after every live table of this run (they pair with earlier new tables), and at the
                # live item matching the new table's predecessor where the run lines up that far
                c = max(i1 + (nt[k] - j1) - 1, (lt[-1] + 1) if lt else i1 - 1, 0)
                c = min(c, max(i2 - 1, i1 - 1, 0))
                if isinstance(live_items[c], Table):
                    # the paragraph Docs keeps after a table belongs after the new table too
                    insert(c + 1, new_items[nt[k]], nt[k], at_start=True)
                else:
                    # only a paragraph of this changed run can belong after; one before the run
                    # matched a paragraph before the table exactly
                    insert(c, new_items[nt[k]], nt[k], at_start=i1 <= c < i2 and belongs_after(live_items[c], nt[k]))
    return [r for _, r in sorted(ops, key=lambda t: t[0], reverse=True)]


# cell style fields the API lets us write (rowSpan and columnSpan are read-only)
CELL_FIELDS = ["backgroundColor", "borderLeft", "borderRight", "borderTop", "borderBottom",
               "paddingLeft", "paddingRight", "paddingTop", "paddingBottom", "contentAlignment"]


def norm(v):
    """A style value with the API's spellings of "nothing" removed, so a readback compares equal:
    an empty dict, a dimension with no magnitude, and colour floats beyond three places."""
    if isinstance(v, dict):
        if "rgbColor" in v:  # an absent channel is 0: {"rgbColor": {}} is black, not "no colour"
            return {"rgbColor": {c: round(v["rgbColor"].get(c, 0), 3) for c in ("red", "green", "blue")}}
        out = {k: norm(x) for k, x in v.items()}
        out = {k: x for k, x in out.items() if x not in (None, {}, [])}
        if set(out) <= {"unit"}:
            return None
        return out
    if isinstance(v, float):
        return round(v, 3)
    return v


def cell_value(style: dict, f: str):
    """A cell style field for comparison. Docs reads back its default alignment, TOP, as absent once
    written through the API, though an HTML import spells it out (measured 9 Dec 2026)."""
    v = norm(style.get(f))
    return None if f == "contentAlignment" and v == "TOP" else v


def _tables(doc: dict) -> list[dict]:
    return [e for e in doc["body"]["content"] if "table" in e]


def _header_rows(t: dict) -> int:
    n = 0
    for r in t["tableRows"]:
        if not r.get("tableRowStyle", {}).get("tableHeader"):
            break
        n += 1
    return n


def _columns(t: dict) -> list:
    return [norm({k: c.get(k) for k in ("widthType", "width")}) for c in t.get("tableStyle", {}).get("tableColumnProperties", [])]


def table_style_diffs(live: dict, scratch: dict) -> list[tuple[str, dict, dict, tuple]]:
    """(kind, live table element, scratch table element, where) per table style difference: a cell
    style, a column width, or the pinned header row count. Tables pair by position (the structure
    pass made them line up)."""
    out = []
    for le, se in zip(_tables(live), _tables(scratch)):
        lt, st = le["table"], se["table"]
        if (lt["rows"], lt["columns"]) != (st["rows"], st["columns"]):
            continue
        lc, sc = _columns(lt), _columns(st)
        for n, (x, y) in enumerate(zip(lc, sc)):
            if x != y:
                out.append(("column", le, se, (n,)))
        if _header_rows(lt) != _header_rows(st):
            out.append(("header", le, se, ()))
        for r, (lr, sr) in enumerate(zip(lt["tableRows"], st["tableRows"])):
            for c, (lcell, scell) in enumerate(zip(lr["tableCells"], sr["tableCells"])):
                ls, ss = lcell.get("tableCellStyle", {}), scell.get("tableCellStyle", {})
                if any(cell_value(ls, f) != cell_value(ss, f) for f in CELL_FIELDS):
                    out.append(("cell", le, se, (r, c)))
    return out


def table_style_requests(live: dict, scratch: dict) -> list[dict]:
    """Copy each differing cell style, column width and header pin from the scratch doc. None of
    these move text, so comments stay put."""
    reqs = []
    for kind, le, se, where in table_style_diffs(live, scratch):
        start = {"index": le["startIndex"]}
        st = se["table"]
        if kind == "column":
            props = st["tableStyle"]["tableColumnProperties"][where[0]]
            props = {k: props[k] for k in ("widthType", "width") if k in props}
            reqs.append({"updateTableColumnProperties": {"tableStartLocation": start, "columnIndices": [where[0]],
                                                         "tableColumnProperties": props, "fields": "widthType,width"}})
        elif kind == "header":
            reqs.append({"pinTableHeaderRows": {"tableStartLocation": start, "pinnedHeaderRowsCount": _header_rows(st)}})
        else:
            r, c = where
            src = st["tableRows"][r]["tableCells"][c].get("tableCellStyle", {})
            style = {f: src[f] for f in CELL_FIELDS if f in src}
            reqs.append({"updateTableCellStyle": {
                "tableRange": {"tableCellLocation": {"tableStartLocation": start, "rowIndex": r, "columnIndex": c},
                               "rowSpan": 1, "columnSpan": 1},
                "tableCellStyle": style, "fields": ",".join(CELL_FIELDS)}})
    return reqs


# ---------------------------------------------------------------- pass 1: text

def text_style_req(start: int, end: int, ts: dict, link: dict | None) -> dict:
    style = {k: ts[k] for k in TS_FIELDS if k in ts}
    fields = list(TS_FIELDS) + ["link"]
    if link:
        style["link"] = link
    return {"updateTextStyle": {"range": {"startIndex": start, "endIndex": end},
                                "textStyle": style, "fields": ",".join(fields)}}


def container_regions(live: list[Para], new: list[Para], at_end: bool) -> list[tuple]:
    """(live paras, new paras) runs that differ, each widened by one equal neighbour when it is a
    pure insertion or deletion, so the patch lands inside an existing paragraph."""
    sm = difflib.SequenceMatcher(a=[p.key() for p in live], b=[p.key() for p in new], autojunk=False)
    out = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if i1 == i2 or j1 == j2:
            if i1 > 0 and j1 > 0:
                i1, j1 = i1 - 1, j1 - 1
            elif i2 < len(live) and j2 < len(new):
                i2, j2 = i2 + 1, j2 + 1
            else:
                raise NeedRebuild("insertion with no neighbouring paragraph")
        out.append((live[i1:i2], new[j1:j2], at_end and i2 == len(live)))
    # widening can make neighbours overlap; merge them
    merged: list[tuple] = []
    for lv, nw, end in out:
        if merged and lv and merged[-1][0] and lv[0].start < merged[-1][0][-1].end:
            plv, pnw, _ = merged[-1]
            lv2 = plv + [p for p in lv if p.start >= plv[-1].end]
            nw2 = pnw + [p for p in nw if all(p is not q for q in pnw)]
            merged[-1] = (lv2, nw2, end)
        else:
            merged.append((lv, nw, end))
    return merged


def tokens(chars: list[tuple]) -> list[tuple[int, int, tuple]]:
    """Word-level tokens over a char list: (start, end, identity). A figure is its own token,
    identified by its hash, so a changed figure differs while an unchanged one matches."""
    out, k = [], 0
    while k < len(chars):
        j = k + 1
        if chars[k][0].isalnum() or chars[k][0] == "_":
            while j < len(chars) and (chars[j][0].isalnum() or chars[j][0] == "_"):
                j += 1
        ident = tuple(c[0] if c[0] != OBJ else c[1] for c in chars[k:j])
        out.append((k, j, ident))
        k = j
    return out


def edit_requests(at: int, ldel: list[tuple], nins: list[tuple], links: Links, scratch: dict) -> list[dict]:
    """Delete ldel, then insert nins at `at` with explicit styles and links."""
    reqs: list[dict] = []
    if ldel:
        reqs.append({"deleteContentRange": {"range": {"startIndex": ldel[0][2], "endIndex": ldel[-1][2] + u16(ldel[-1][0])}}})
    pieces: list[tuple[str, object]] = []
    for ch, _k, _i, _ts, oid in nins:
        if ch == OBJ:
            pieces.append(("img", oid))
        elif ch in (RULE, OTHER):
            raise NeedRebuild("cannot insert a horizontal rule or special element")
        elif pieces and pieces[-1][0] == "text":
            pieces[-1] = ("text", pieces[-1][1] + ch)
        else:
            pieces.append(("text", ch))
    for kind, val in reversed(pieces):  # back to front at the same index
        if kind == "text":
            reqs.append({"insertText": {"location": {"index": at}, "text": val}})
        else:
            emb = scratch["inlineObjects"][val]["inlineObjectProperties"]["embeddedObject"]
            reqs.append({"insertInlineImage": {"location": {"index": at},
                                               "uri": emb["imageProperties"]["contentUri"],
                                               "objectSize": emb["size"]}})
    pos, k = at, 0
    while k < len(nins):  # one style request per run of inserted text
        j = k
        while j + 1 < len(nins) and nins[j + 1][1] == nins[k][1] and nins[j + 1][0] != OBJ and nins[k][0] != OBJ \
                and links.tid(nins[j + 1][3].get("link") or {}) == links.tid(nins[k][3].get("link") or {}):
            j += 1
        width = sum(u16(c[0]) for c in nins[k:j + 1])
        if nins[k][0] != OBJ:
            reqs.append(text_style_req(pos, pos + width, nins[k][3], links.live_link(nins[k][3].get("link") or {})))
        pos += width
        k = j + 1
    return reqs


def region_requests(lv: list[Para], nw: list[Para], links: Links, scratch: dict) -> list[tuple[int, list[dict]]]:
    """Edits that turn the live paragraphs lv into nw, as (index, requests) per changed run of words.
    Only changed words are rewritten: text between two edits, and comments on it, stay put. Text is
    compared without styles; a style-only difference is left to the style pass."""
    lc = [c for p in lv for c in zip(p.chars, p.keys, p.idx, p.styles, p.objs)]
    nc = [c for p in nw for c in zip(p.chars, p.keys, p.idx, p.styles, p.objs)]
    lt, nt = tokens(lc), tokens(nc)
    # the final newline of the region stays matched, so every edit lands inside a paragraph
    if not lt or not nt or lt[-1][2] != ("\n",) or nt[-1][2] != ("\n",):
        raise NeedRebuild("region does not end in a newline")
    sm = difflib.SequenceMatcher(a=[t[2] for t in lt[:-1]], b=[t[2] for t in nt[:-1]], autojunk=False)
    out: list[tuple[int, list[dict]]] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for (a1, a2, _), (b1, b2, _) in zip(lt[i1:i2], nt[j1:j2]):
                for a, b in zip(lc[a1:a2], nc[b1:b2]):
                    links.pair(a[3], b[3])
            continue
        a1, a2 = (lt[i1][0], lt[i2 - 1][1]) if i2 > i1 else (lt[i1][0], lt[i1][0])
        b1, b2 = (nt[j1][0], nt[j2 - 1][1]) if j2 > j1 else (0, 0)
        ldel, nins = lc[a1:a2], nc[b1:b2]
        at = lc[a1][2]
        if os.environ.get("B2G_DEBUG"):  # B2G_DEBUG=1 traces each edit
            print(f"edit at {at}: delete {''.join(c[0] for c in ldel)[:100]!r} insert {''.join(c[0] for c in nins)[:100]!r}", file=sys.stderr)
        out.append((at, edit_requests(at, ldel, nins, links, scratch)))
    return out


def plan_text(live_items: list, new_items: list, links: Links, scratch: dict) -> list[tuple[int, list[dict]]]:
    plans: list[tuple[int, list[dict]]] = []

    def container(lv: list[Para], nw: list[Para]):
        for rl, rn, _ in container_regions(lv, nw, True):
            plans.extend(region_requests(rl, rn, links, scratch))
        # pair links on fully equal paragraphs too
        sm = difflib.SequenceMatcher(a=[p.key() for p in lv], b=[p.key() for p in nw], autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                for a, b in zip(lv[i1:i2], nw[j1:j2]):
                    for x, y in zip(a.styles, b.styles):
                        links.pair(x, y)

    # body: split at tables, which must line up one to one
    lt = [i for i, x in enumerate(live_items) if isinstance(x, Table)]
    nt = [i for i, x in enumerate(new_items) if isinstance(x, Table)]
    if len(lt) != len(nt):
        raise NeedRebuild(f"table count changed ({len(lt)} -> {len(nt)})")
    lb, nb = [-1] + lt + [len(live_items)], [-1] + nt + [len(new_items)]
    for s in range(len(lb) - 1):
        container(live_items[lb[s] + 1:lb[s + 1]], new_items[nb[s] + 1:nb[s + 1]])
        if s < len(lt):
            a, b = live_items[lt[s]], new_items[nt[s]]
            if a.shape != b.shape:
                raise NeedRebuild(f"table {s + 1} changed shape {a.shape} -> {b.shape}")
            for ra, rb in zip(a.cells, b.cells):
                for ca, cb in zip(ra, rb):
                    container(ca, cb)
    return plans


# ---------------------------------------------------------------- pass 2: paragraphs, styles, links

def list_kind(doc: dict, bullet: dict | None) -> tuple | None:
    if not bullet:
        return None
    level = bullet.get("nestingLevel", 0)
    lvl = doc["lists"][bullet["listId"]]["listProperties"]["nestingLevels"][level]
    ordered = lvl.get("glyphType") not in (None, "GLYPH_TYPE_UNSPECIFIED", "NONE")
    return (ordered, level)


def fix_requests(live: dict, scratch: dict, links: Links, img_live: dict, img_new: dict) -> list[dict]:
    li, ni = flatten(live["body"]["content"], img_live), flatten(scratch["body"]["content"], img_new)
    lp, np_ = list(iter_paras(li)), list(iter_paras(ni))
    if [p.text for p in lp] != [p.text for p in np_]:
        raise NeedRebuild("text still differs after the text pass")
    links.learn_live(li)
    tail: list[tuple[int, dict]] = []  # (index, request), text styles
    ptail: list[tuple[int, dict]] = []  # paragraph styles, applied first: namedStyleType resets text styles
    # paragraph style: send only the fields that differ, since sending namedStyleType resets every text
    # style in the paragraph, and a run whose style was already right would otherwise lose it (seen
    # 9 Dec 2026: an indent fix wiped a highlight). Where namedStyleType does change, restyle every run.
    restyle: set[int] = set()
    for n, (a, b) in enumerate(zip(lp, np_)):
        want = wanted_pstyle(b)
        diff = {f: v for f, v in want.items() if not same_pstyle(f, a.pstyle.get(f), v)}
        if "namedStyleType" in diff:
            diff = want  # a named style resets the other fields too, so send them all
        if diff:
            ptail.append((a.start, {"updateParagraphStyle": {"range": {"startIndex": a.start, "endIndex": a.end},
                                                            "paragraphStyle": diff, "fields": ",".join(diff)}}))
            if "namedStyleType" in diff:
                restyle.add(n)
    # text styles and links, per char run
    for n, (a, b) in enumerate(zip(lp, np_)):
        k = 0
        while k < len(a.chars):
            if a.chars[k] == OBJ:
                k += 1
                continue
            sl, ll = b.styles[k].get("link") or {}, a.styles[k].get("link") or {}
            verdict = links.same(ll, sl)
            # a lost link to a heading can be written once that heading has an id (ensure_heading_ids);
            # one to a figure caption cannot, since the API cannot create the bookmark it needs
            relink = verdict == "lost" and links.live_link(sl) is not None
            if verdict == "lost" and not relink and (k == 0 or links.same(a.styles[k - 1].get("link") or {}, b.styles[k - 1].get("link") or {}) != "lost"):
                end = k
                while end < len(b.chars) and links.same(a.styles[end].get("link") or {}, b.styles[end].get("link") or {}) == "lost":
                    end += 1
                WARNINGS.append(f"in-doc link left as plain text: {b.text[k:end]!r} in {b.text[:50]!r}")
            if verdict is False and sl and "url" not in sl and links.live_link(sl) is None \
                    and (k == 0 or links.same(a.styles[k - 1].get("link") or {}, b.styles[k - 1].get("link") or {}) is not False):
                WARNINGS.append(f"in-doc link unlinked, its new target cannot be written: {b.text[k:k + 30]!r} in {b.text[:50]!r}")
            bad = a.keys[k] != b.keys[k] or verdict is False or n in restyle or relink
            if not bad:
                k += 1
                continue
            j = k
            while j + 1 < len(a.chars) and a.chars[j + 1] != OBJ and b.keys[j + 1] == b.keys[k] \
                    and links.tid(b.styles[j + 1].get("link") or {}) == links.tid(sl):
                j += 1
            tail.append((a.idx[k], text_style_req(a.idx[k], a.idx[j] + u16(a.chars[j]), b.styles[k], links.live_link(sl))))
            k = j + 1
    reqs = [r for _, r in sorted(ptail, key=lambda t: -t[0])] + [r for _, r in sorted(tail, key=lambda t: -t[0])] \
        + table_style_requests(live, scratch)
    # bullets: rebuild each maximal run of list paragraphs that holds a mismatch
    bullet_reqs: list[tuple[int, list[dict]]] = []
    i = 0
    while i < len(lp):
        if list_kind(live, lp[i].bullet) == list_kind(scratch, np_[i].bullet):
            i += 1
            continue
        j = i
        while j + 1 < len(lp) and (np_[j + 1].bullet or lp[j + 1].bullet) \
                and same_container(lp[j], lp[j + 1]):
            j += 1
        # a new list's first item cannot be nested, so start the run at the list paragraphs before it
        while i > 0 and (np_[i - 1].bullet or lp[i - 1].bullet) and same_container(lp[i - 1], lp[i]):
            i -= 1
        r: list[dict] = [{"deleteParagraphBullets": {"range": {"startIndex": lp[i].start, "endIndex": lp[j].end}}},
                         # deleting bullets keeps their indent, which createParagraphBullets would add a level for
                         {"updateParagraphStyle": {"range": {"startIndex": lp[i].start, "endIndex": lp[j].end},
                                                   "paragraphStyle": {"indentStart": {"magnitude": 0, "unit": "PT"},
                                                                      "indentFirstLine": {"magnitude": 0, "unit": "PT"}},
                                                   "fields": "indentStart,indentFirstLine"}}]
        # tabs give nesting; createParagraphBullets turns leading tabs into levels and removes them
        shift = 0
        runs: list[tuple[int, int, bool]] = []  # (first, last, ordered) runs of scratch-bulleted paras
        for k in range(i, j + 1):
            kind = list_kind(scratch, np_[k].bullet)
            if kind:
                if kind[1]:
                    r.append({"insertText": {"location": {"index": lp[k].start + shift}, "text": "\t" * kind[1]}})
                if runs and runs[-1][1] == k - 1 and runs[-1][2] == kind[0]:
                    runs[-1] = (runs[-1][0], k, kind[0])
                else:
                    runs.append((k, k, kind[0]))
                shift += kind[1]
        # positions after the tab inserts
        off = {}
        acc = 0
        for k in range(i, j + 1):
            off[k] = acc
            kind = list_kind(scratch, np_[k].bullet)
            acc += kind[1] if kind else 0
        for first, last, ordered in reversed(runs):  # back to front: each removes its own tabs
            r.append({"createParagraphBullets": {
                "range": {"startIndex": lp[first].start + off[first], "endIndex": lp[last].end + off[last] + (list_kind(scratch, np_[last].bullet) or (0, 0))[1]},
                "bulletPreset": "NUMBERED_DECIMAL_ALPHA_ROMAN" if ordered else "BULLET_DISC_CIRCLE_SQUARE"}})
        # the zeroing above also hit paragraphs that are no longer list items (a quote or callout
        # inserted after a list inherits its bullet); give them back their own indent. The tabs are
        # gone again by now, so the original indices hold.
        for k in range(i, j + 1):
            if not list_kind(scratch, np_[k].bullet):
                ind = {f: v for f, v in wanted_pstyle(np_[k]).items() if f in INDENT_FIELDS and (v or {}).get("magnitude")}
                if ind:
                    r.append({"updateParagraphStyle": {"range": {"startIndex": lp[k].start, "endIndex": lp[k].end},
                                                       "paragraphStyle": ind, "fields": ",".join(ind)}})
        bullet_reqs.append((lp[i].start, r))
        i = j + 1
    return reqs, [x for _, x in sorted(bullet_reqs, key=lambda t: -t[0])]


def same_container(a: Para, b: Para) -> bool:
    return a.end == b.start


# ---------------------------------------------------------------- verify and entry point

def verify(live: dict, scratch: dict, links: Links, img_live: dict, img_new: dict, fresh: set[str]) -> list[str]:
    li, ni = flatten(live["body"]["content"], img_live), flatten(scratch["body"]["content"], img_new)
    shapes = ([x.shape for x in li if isinstance(x, Table)], [x.shape for x in ni if isinstance(x, Table)])
    probs = [] if shapes[0] == shapes[1] else [f"table shapes {shapes[0]} vs {shapes[1]}"]
    probs += [f"table at {le['startIndex']} {kind} style differs {where}" for kind, le, _, where in table_style_diffs(live, scratch)]
    lp, np_ = list(iter_paras(li)), list(iter_paras(ni))
    if len(lp) != len(np_):
        probs.append(f"paragraph count {len(lp)} vs {len(np_)}")
    links.learn_live(li)
    for n, (a, b) in enumerate(zip(lp, np_)):
        if a.text != b.text:
            probs.append(f"para {n} text: {a.text[:60]!r} vs {b.text[:60]!r}")
            continue
        for k, (ka, kb) in enumerate(zip(a.keys, b.keys)):
            if a.chars[k] == OBJ:
                if a.objs[k] not in fresh and ka != kb:
                    probs.append(f"para {n} image differs")
            elif ka != kb:
                probs.append(f"para {n} char {k} style: {ka} vs {kb} in {a.text[:50]!r}")
                break
            elif links.same(a.styles[k].get("link") or {}, b.styles[k].get("link") or {}) is False:  # "lost" is a warning
                probs.append(f"para {n} link target differs at {a.text[max(0, k - 10):k + 20]!r}")
                break
        if list_kind(live, a.bullet) != list_kind(scratch, b.bullet):
            probs.append(f"para {n} bullet {list_kind(live, a.bullet)} vs {list_kind(scratch, b.bullet)}: {a.text[:50]!r}")
        want = wanted_pstyle(b)
        have = {f: a.pstyle.get(f) for f in want}
        diff = {f: (have[f], want[f]) for f in want if not same_pstyle(f, have[f], want[f])}
        if diff:
            probs.append(f"para {n} paragraph style {diff}: {a.text[:40]!r}")
    return probs


def ensure_heading_ids(doc_id: str, live: dict, targets: dict[str, str]) -> bool:
    """Give every heading that an in-doc link targets a heading id. Drive's HTML import leaves
    headings without one, so nothing can link to them; setting the named style again makes Docs
    assign one (measured 9 Dec 2026), and a link to {"headingId": ...} is then accepted. The text
    and its comments stay put; fix_requests restores any heading style the reset changed."""
    want = {t.strip().lower() for t in targets.values()}
    reqs = []
    for e in live["body"]["content"]:
        p = e.get("paragraph")
        if not p:
            continue
        ps = p.get("paragraphStyle", {})
        name = ps.get("namedStyleType", "")
        text = "".join(x.get("textRun", {}).get("content", "") for x in p["elements"]).strip().lower()
        if name.startswith("HEADING") and not ps.get("headingId") and text in want:
            rng = {"startIndex": e["startIndex"], "endIndex": e["endIndex"]}
            reqs += [{"updateParagraphStyle": {"range": rng, "paragraphStyle": {"namedStyleType": "NORMAL_TEXT"}, "fields": "namedStyleType"}},
                     {"updateParagraphStyle": {"range": rng, "paragraphStyle": {"namedStyleType": name}, "fields": "namedStyleType"}}]
    if reqs:
        batch(doc_id, reqs)
    return bool(reqs)


def patch(doc_id: str, scratch_id: str, hrefs: list[str], targets: dict[str, str],
          manifest: list[str] | None, source_hashes: list[str] | None, moved: set[str] = frozenset(),
          required_revision: str | None = None) -> dict:
    """Make doc_id match scratch_id. Returns a report. Raises NeedRebuild when the difference cannot
    be patched; the caller runs this on a throwaway copy first, so the live doc is never left half done.
    `moved`: hrefs that an unchanged link label now points at (bear2gdoc's link_retargets).
    `required_revision`: the live revision the rehearsal copy was taken at. Any other revision raises
    DocChanged before writing; the first write carries the revision it was planned on, so a change in
    between is refused by the API too."""
    live, scratch = get_doc(doc_id), get_doc(scratch_id)
    if required_revision and live["revisionId"] != required_revision:
        raise DocChanged(f"{doc_id} is at revision {live['revisionId']}, rehearsed at {required_revision}")
    use_manifest = manifest is not None and source_hashes is not None
    img_live = image_keys(live, manifest if use_manifest else None)
    if use_manifest and len(manifest) != len(img_live):
        # A stale manifest (a run that patched but failed to write it, 10 Dec 2026): the live side
        # fell back to Google's image bytes, so the new side must too, or every figure looks changed.
        WARNINGS.append(f"manifest lists {len(manifest)} figures but the doc has {len(img_live)}; comparing image bytes")
        use_manifest = False
    img_new = image_keys(scratch, source_hashes if use_manifest else None)
    li, ni = flatten(live["body"]["content"], img_live), flatten(scratch["body"]["content"], img_new)
    structure: list[dict] = []
    for _ in range(3):  # a table whose rows and columns both changed takes two passes
        step = plan_structure(li, ni)
        if not step:
            break
        structure += step
        batch(doc_id, step, live["revisionId"])
        live = get_doc(doc_id)
        img_live = {o: k for o, k in img_live.items() if o in live.get("inlineObjects", {})}  # ids survive edits
        li = flatten(live["body"]["content"], img_live)
    links = Links(ni, hrefs, targets, moved)
    links.learn_live(li)
    plans = plan_text(li, ni, links, scratch)
    before_objs = set(live.get("inlineObjects", {}))
    text_reqs = [r for _, rs in sorted(plans, key=lambda t: -t[0]) for r in rs]
    batch(doc_id, text_reqs, live["revisionId"])
    live = get_doc(doc_id)
    if ensure_heading_ids(doc_id, live, targets):
        live = get_doc(doc_id)
    fresh = set(live.get("inlineObjects", {})) - before_objs
    img_live = {**{o: img_live[o] for o in img_live if o in live.get("inlineObjects", {})}, **{o: "fresh" for o in fresh}}
    # Two rounds. A paragraph the text pass left un-headed is made a heading again by round one, and
    # Docs gives it a new heading id only then, after round one's links were computed; round two
    # links to it (seen 9 Dec 2026: a renamed "4.4" heading's two links were unlinked). Round two
    # normally sends nothing; only its warnings are kept, since it re-emits whatever is still true.
    style_reqs, bullet_runs = [], []
    first_mark = len(WARNINGS)
    for rnd in range(2):
        mark = len(WARNINGS)
        reqs, runs = fix_requests(live, scratch, links, img_live, img_new)
        if rnd == 1:
            del WARNINGS[first_mark:mark]
        first_mark = mark
        style_reqs += reqs
        bullet_runs += runs
        batch(doc_id, reqs, live["revisionId"])
        for r in runs:
            batch(doc_id, r)
        if rnd == 0:
            live = get_doc(doc_id)
            if ensure_heading_ids(doc_id, live, targets):
                live = get_doc(doc_id)
    live = get_doc(doc_id)
    probs = verify(live, scratch, links, {**img_live}, img_new, fresh)
    return {"structure_requests": len(structure), "regions": sum(1 for _, rs in plans if rs), "text_requests": len(text_reqs),
            "style_requests": len(style_reqs), "bullet_runs": len(bullet_runs),
            "links_mapped": links.ok, "warnings": list(WARNINGS), "problems": probs}
