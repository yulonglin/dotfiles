#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown>=3.5"]
# ///
"""Export a Bear note to a Google Doc as a collaborator-facing copy.

The Bear note stays the single home; the Google Doc is rebuilt from it on every run, never edited
back. Rebuilding with --doc-id keeps the same link.

What the share copy does to the note (see the bear skill, "Export to Google Docs"):
  - drops tag lines, inline tags to end of line (#FIXME, #QUESTION, #projects/...) and FIXME comments
  - drops comments: list items that quote another line ("- > ..."), callouts and list items written
    as an update or by a model ("**Updated ...", "**Claude ..."), and a list item whose first
    child is such a model answer
  - drops struck-through (cancelled) list items and sections matching --drop-section
  - wikilinks: a trailing pointer ("... text. [[note|Scoping]]") is removed; inline ones keep their
    alias text, unlinked, because collaborators cannot open Bear notes
  - drops asides addressed to the owner ("(proposed, Yulong to decide)")
  - drops code spans holding local paths (/Users/..., ~/...)
  - ==text== becomes a yellow highlight; ==🔴text== (🟡 🟢 🔵 🟣) that colour, dot removed
  - other callouts become a plain paragraph led by a bold label ("Note:")
  - images are embedded from the note's attachments (Drive's HTML import keeps data-URI images)

Usage:
  bear2gdoc.py NOTE_ID --out DIR [--doc-id ID] [--title T] [--drop-section REGEX] [--dry-run]

Needs `bearcli` (outside the Claude Code sandbox) and `gws` with Drive access.
Exit codes: 0 ok, 1 leftover internal markup found (doc still written unless --strict), 2 usage/tool error.
"""

from __future__ import annotations

import argparse
import base64
import html
import json
import re
import subprocess
import sys
from pathlib import Path

import markdown

HL = {"🔴": "#ffcdd2", "🟡": "#fff59d", "🟢": "#c8e6c9", "🔵": "#bbdefb", "🟣": "#e1bee7"}
CALLOUT_LABEL = {"NOTE": "Note", "TIP": "Tip", "IMPORTANT": "Important", "WARNING": "Warning", "CAUTION": "Caution"}
MODEL_MARK = re.compile(r"^\*\*(Updated\b|Claude\b|GPT\b|Gemini\b)")
TAG = r"(?<![\w&/])(?<!\]\()#[A-Za-z][\w/-]*#?"  # not a Markdown link target "](#methods)"


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def is_item(line: str) -> bool:
    return bool(re.match(r"\s*([-*+]|\d+\.)\s", line))


def item_body(line: str) -> str:
    return re.sub(r"^\s*([-*+]|\d+\.)\s+", "", line)


def drop_block(lines: list[str], i: int) -> int:
    """Index just past the list item at i and its more-indented children."""
    base = indent_of(lines[i])
    j = i + 1
    while j < len(lines):
        if lines[j].strip():
            if indent_of(lines[j]) <= base:
                break
            j += 1
            continue
        k = j  # blank line: keep going only if the next text line is a child
        while k < len(lines) and not lines[k].strip():
            k += 1
        if k < len(lines) and indent_of(lines[k]) > base:
            j = k
        else:
            break
    return j


def strip_sections(lines: list[str], pattern: str | None) -> list[str]:
    if not pattern:
        return lines
    out, skip_level = [], 0
    for ln in lines:
        m = re.match(r"(#{1,6})\s", ln)
        if m:
            level = len(m.group(1))
            if skip_level and level <= skip_level:
                skip_level = 0
            if not skip_level and re.search(pattern, ln, re.I):
                skip_level = level
                continue
        if not skip_level:
            out.append(ln)
    return out


def share_filter(text: str, drop_section: str | None, log: dict, owner: str) -> str:
    lines = strip_sections(text.splitlines(), drop_section)
    out: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        # title line stays; tag-only or tag-led comment lines go
        if re.match(rf"^{TAG}", s) and not s.startswith("# "):
            log["tag_lines"] += 1
            i += 1
            continue
        # callouts
        m = re.match(r">\s*\[!(\w+)\]\s*(.*)", s)
        if m:
            j = i + 1
            body = [m.group(2)] if m.group(2) else []
            while j < len(lines) and lines[j].lstrip().startswith(">"):
                body.append(re.sub(r"^\s*>\s?", "", lines[j]))
                j += 1
            first = next((b for b in body if b.strip()), "")
            if MODEL_MARK.match(first.strip()):
                log["model_comments"] += 1
            else:
                label = CALLOUT_LABEL.get(m.group(1).upper(), m.group(1).title())
                # prose lines join into the lead paragraph; list lines keep their own line and indent
                block: list[str] = []
                for b in body:
                    if not b.strip():
                        continue
                    if re.match(r"\s*(?:\d+[.)]|[-*+])\s", b):
                        if block and not re.match(r"\s*(?:\d+[.)]|[-*+])\s", block[-1]):
                            block.append("")  # Markdown needs a blank line before a list
                        block.append(b.rstrip())
                    elif block and not re.match(r"\s*(?:\d+[.)]|[-*+])\s", block[-1]) and block[-1]:
                        block[-1] += " " + b.strip()
                    else:
                        block.append(b.strip())
                # 2 spaces per nesting level, as in Bear bullets; to_html doubles list indents to 4
                indents = sorted({len(x) - len(x.lstrip()) for x in block if re.match(r"\s*(?:\d+[.)]|[-*+])\s", x)})
                block = [("  " * indents.index(len(x) - len(x.lstrip())) + x.lstrip())
                         if re.match(r"\s*(?:\d+[.)]|[-*+])\s", x) else x for x in block]
                if block:
                    block[0] = f"**{label}:** " + block[0]
                else:
                    block = [f"**{label}:**"]
                out.extend(block)
                log["callouts_flattened"] += 1
            i = j
            continue
        # a plain blockquote reply by a model ("> **Claude Opus 5.5, 8 Dec, ...:** ...") goes with its continuation
        if s.startswith(">") and MODEL_MARK.match(re.sub(r"^>\s?", "", s)):
            j = i + 1
            while j < len(lines) and lines[j].lstrip().startswith(">"):
                j += 1
            log["model_comments"] += 1
            i = j
            continue
        if is_item(ln):
            body = item_body(ln)
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            child_is_model = is_item(nxt) and indent_of(nxt) > indent_of(ln) and MODEL_MARK.match(item_body(nxt))
            if body.startswith(">") or MODEL_MARK.match(body) or child_is_model:
                log["model_comments" if not body.startswith(">") else "quote_comments"] += 1
                i = drop_block(lines, i)
                continue
            if re.fullmatch(r"(?:\[[ xX]\]\s*)?~~.*~~\s*", body):
                log["struck_items"] += 1
                i = drop_block(lines, i)
                continue
        out.append(ln)
        i += 1
    text = "\n".join(out)
    # inline tags and anything after them on the line (comments)
    text, n = re.subn(rf"\s*{TAG}.*$", "", text, flags=re.M)
    log["inline_tags"] += n
    # Bear links to a heading of this same note ([[/Heading]], [[Title/Heading]]) become in-doc links
    title = re.escape(lines[0].lstrip("# ").strip()) if lines else ""
    text, n = re.subn(rf"\[\[(?:{title})?/([^\]|]+?)(?:\\?\|([^\]]+))?\]\]",
                      lambda m: f"⟦xref:{m.group(1).strip()}¦{(m.group(2) or m.group(1)).strip()}⟧", text, flags=re.I)
    log["heading_links"] += n
    # vault-file pointers, "(vault: `file.md`)" (rules/vault-deliverables.md): private to the author
    text, n = re.subn(r"\s*\b(?:Details|Source|Sources|See)\s*:\s*\(vault: `[^`]+`\)[^.\n|]*\.?", "", text)
    log["vault_pointers"] += n
    text, n = re.subn(r"(?:\s*·)?\s*\(vault: `[^`]+`\)", "", text)
    log["vault_pointers"] += n
    text = re.sub(r"^\s*·\s*", "", text, flags=re.M)  # a "·" left leading a line by the removal
    text = re.sub(r"([;,])\s*([.)])", r"\2", text)  # "goal; (vault: ...)." -> "goal."
    # wikilinks: pointer form after sentence end / separator, else alias text
    # "Details: [[note]], section X." -- the whole pointer sentence goes
    text, n = re.subn(r"\s*\b(?:Details|Source|Sources|See)\s*:\s*\[\[[^\]]+\]\][^.\n|]*\.?", "", text)
    log["wikilink_pointers"] += n
    # after a sentence end, after a "·" separator, or at the end of a table cell
    text, n = re.subn(r"(?:(?<=[.)\]])|\s·)\s*\[\[[^\]]+\]\]|\s*\[\[[^\]]+\]\](?=\s*\|\s*$)", "", text, flags=re.M)
    log["wikilink_pointers"] += n
    text, n = re.subn(r"\[\[([^\]|]+)\\?\|([^\]]+)\]\]", r"\2", text)
    log["wikilinks_unlinked"] += n
    text, n = re.subn(r"\[\[([^\]]+)\]\]", r"\1", text)
    log["wikilinks_unlinked"] += n
    # asides addressed to the note's owner: "(proposed, Yulong to decide)", "(speculative; Yulong to judge)"
    text, n = re.subn(rf"\s*\([^()]*\b{re.escape(owner)} to \w+[^()]*\)", "", text)
    log["owner_asides"] += n
    # local paths
    text, n = re.subn(r"(?:\b(?:Source|Sources|Path|Viewer)\s*:\s*)?`(?:/Users/|~/)[^`]*`(?:\s*\([^()]*\))?", "", text)
    log["local_paths"] += n
    # author placeholders: "(link: source needed)", "Other reasons (...): source needed."
    text, n = re.subn(r"\s*\([^()]*source needed[^()]*\)", "", text)
    log["placeholders"] += n
    text, n = re.subn(r"(?:(?<=[.!?])|^)\s*[^.\n]*source needed\.?", "", text, flags=re.M)
    log["placeholders"] += n
    return text


def slug(s: str) -> str:
    return "h-" + re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", s).lower()).strip("-")[:60]


def add_cross_links(body: str) -> str:
    """Give headings and figure captions ids, then link "section 5", "(4.3)", "Appendix C.1",
    "Figure 8" and Bear heading links to them. Drive's import turns #anchors into in-doc links."""
    ids: dict[str, str] = {}

    def head(m: re.Match) -> str:
        level, attrs, inner = m.group(1), m.group(2) or "", m.group(3)
        hid = slug(inner)
        plain = re.sub(r"<[^>]+>", "", inner).strip()
        ids[plain.lower()] = hid
        k = re.match(r"(Appendix [A-Z]|[A-Z]\.\d+|\d+(?:\.\d+)?)\b", plain)
        if k:
            ids.setdefault(k.group(1), hid)
        return f'<h{level}{attrs} id="{hid}">{inner}</h{level}>'

    body = re.sub(r"<h([1-6])((?: [^>]*)?)>(.*?)</h\1>", head, body)

    def cap(m: re.Match) -> str:
        n = m.group(2)
        ids[f"Figure {n}"] = f"fig-{n}"
        return f'<p{m.group(1)} id="fig-{n}"><strong>Figure {n}:'

    body = re.sub(r"<p((?: [^>]*)?)><strong>Figure (\d+[a-z]?):", cap, body)

    def link(key: str, text: str) -> str:
        return f'<a href="#{ids[key]}">{text}</a>' if key in ids else text

    def numbered(m: re.Match, seg: str) -> str:
        key, before = m.group(1), seg[: m.start()][-12:]
        # "4.3" after "(", ",", "in", "and", "–" or "section"; a bare "5" only after "section"
        trigger = r"(?:[Ss]ections?)\s*$" if "." not in key else r"(?:[Ss]ections?|\bin|and|,|\(|–|^)\s*$"
        return link(key, key) if re.search(trigger, before) else m.group(0)

    def xref(seg: str) -> str:
        # explicit heading links become anchors first, held as placeholders so the plain-text
        # passes below cannot link "section 2" or "Appendix B.2" again inside them
        held: list[str] = []

        def hold(m: re.Match) -> str:
            target, label = m.group(1).strip(), m.group(2)
            # full heading text first; else its number ("4.3", "A.1", "Appendix D"), as head() keys them
            num = re.match(r"(Appendix [A-Z]|[A-Z]\.\d+|\d+(?:\.\d+)?)\b", target)
            key = target.lower() if target.lower() in ids else (num.group(1) if num else None)
            held.append(link(key, label) if key in ids else label)
            return f"\x00{len(held) - 1}\x00"

        seg = re.sub(r"⟦xref:([^¦⟧]*)¦([^⟧]*)⟧", hold, seg)
        seg = re.sub(r"\bFigure (\d+[a-z]?)\b(?!:)", lambda m: link(f"Figure {m.group(1)}", m.group(0)), seg)
        seg = re.sub(r"\bAppendix ([A-Z](?:\.\d+)?)\b", lambda m: link(m.group(1) if "." in m.group(1) else m.group(0), m.group(0)), seg)
        seg = re.sub(r"(?<![\d.§])\b([1-9](?:\.[1-9])?)\b(?![\d.%×])", lambda m: numbered(m, seg), seg)
        return re.sub(r"\x00(\d+)\x00", lambda m: held[int(m.group(1))], seg)

    out, skip = [], 0
    for part in re.split(r"(<[^>]+>)", body):
        if part.startswith("<"):
            if re.match(r"<(h[1-6]|a)\b", part):
                skip += 1
            elif re.match(r"</(h[1-6]|a)>", part):
                skip = max(0, skip - 1)
            out.append(part)
        else:
            out.append(part if skip else xref(part))
    return "".join(out)


def to_html(md: str, note_id: str, out: Path) -> str:
    md = md.replace("\\$", "$")

    def hl(m: re.Match) -> str:
        inner = m.group(1)
        col = HL["🟡"]
        if inner[:1] in HL:
            col, inner = HL[inner[:1]], inner[1:]
        return f'<span style="background-color:{col}">{inner}</span>'

    parts = re.split(r"(```.*?```|`[^`\n]*`)", md, flags=re.S)  # odd parts are code
    md = "".join(x if k % 2 else re.sub(r"==(.+?)==", hl, x) for k, x in enumerate(parts))
    md = re.sub(r"(?<!~)~~(.+?)~~(?!~)", r"<s>\1</s>", md)
    # Bear nests lists by 2 spaces; python-markdown needs 4
    md = "\n".join(re.sub(r"^( +)", lambda m: " " * (2 * len(m.group(1))), ln) if is_item(ln) or ln.startswith("  ") else ln for ln in md.splitlines())
    # Bear allows a table straight under a text line; python-markdown needs a blank line first
    md = re.sub(r"^((?!\|).+)\n(\|)", r"\1\n\n\2", md, flags=re.M)
    # ...and the same for a list that starts straight under a paragraph
    md = re.sub(r"^((?![ \t]*(?:[-*+]|\d+\.)\s)(?![ \t]).+)\n((?:[-*+]|\d+\.)\s)", r"\1\n\n\2", md, flags=re.M)
    # table cells: "<br>- item" bullets
    md = re.sub(r"<br>\s*-\s+", "<br>• ", md)
    md = re.sub(r"\|\s*-\s+(?=[^|]*<br>)", "| • ", md)

    def img(m: re.Match) -> str:
        name = m.group(1)
        f = out / "attachments" / name
        # always refetch: Bear may have replaced the attachment under the same name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(run(["bearcli", "attachments", "save", note_id, "--filename", name]).stdout)
        b64 = base64.b64encode(f.read_bytes()).decode()
        mime = "image/png" if name.lower().endswith(".png") else "image/jpeg"
        return f'<img src="data:{mime};base64,{b64}" width="620">'

    md = re.sub(r"!\[[^\]]*\]\(([^)]+)\)(<!--.*?-->)?", img, md)
    body = markdown.markdown(md, extensions=["tables", "sane_lists", "fenced_code"])
    # Drive's import keeps only inline margins, so space paragraphs, list items and headings here
    spacing = {"p": "margin:0 0 10pt 0", "li": "margin:0 0 4pt 0", "h1": "margin:18pt 0 8pt 0",
               "h2": "margin:18pt 0 8pt 0", "h3": "margin:14pt 0 6pt 0", "h4": "margin:12pt 0 6pt 0"}
    for tag, css in spacing.items():
        body = re.sub(rf"<{tag}>", f'<{tag} style="{css}">', body)
    # tables: borders, padding, and a shaded bold header row
    cell = "border:1px solid #b7b7b7;padding:4pt 6pt;vertical-align:top"
    body = body.replace("<table>", '<table style="border-collapse:collapse">')
    body = re.sub(r"<th( [^>]*)?>", f'<th style="{cell};background-color:#e8eef7;font-weight:bold;text-align:left">', body)
    body = re.sub(r"<td( [^>]*)?>", f'<td style="{cell}">', body)
    body = add_cross_links(body)
    return f'<html><head><meta charset="utf-8"></head><body style="font-family:Arial">{body}</body></html>'


def leftovers(text: str) -> list[str]:
    checks = {"tag": r"(?<![\w&/])(?<!\]\()#[A-Za-z]", "wikilink": r"\[\[", "vault pointer": r"\(vault: `", "local path": r"/Users/|~/", "FIXME": r"FIXME", "callout": r"\[!\w+\]"}
    return [f"{k}: {m.group(0)!r} near {text[max(0, m.start() - 40):m.end() + 20]!r}" for k, p in checks.items() for m in re.finditer(p, text)]


def main() -> int:
    ap = argparse.ArgumentParser(description="Export a Bear note to a collaborator-facing Google Doc.")
    ap.add_argument("note_id")
    ap.add_argument("--out", required=True, type=Path, help="working dir for the snapshot, HTML and attachments")
    ap.add_argument("--doc-id", help="existing Google Doc to replace (keeps the link)")
    ap.add_argument("--title", help="doc title when creating")
    ap.add_argument("--drop-section", default=r"logistics|\(for \w+\)", help="regex; matching headings and their subsections are dropped")
    ap.add_argument("--owner", default="Yulong", help='name in asides like "(Yulong to decide)", which are dropped')
    ap.add_argument("--dry-run", action="store_true", help="write HTML only, do not upload")
    ap.add_argument("--strict", action="store_true", help="refuse to upload if internal markup is left")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    try:
        raw = run(["bearcli", "cat", a.note_id], text=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print(f"bearcli failed: {e}", file=sys.stderr)
        return 2
    (a.out / "note-snapshot.md").write_text(raw)
    log = dict.fromkeys(["tag_lines", "inline_tags", "model_comments", "quote_comments", "struck_items", "callouts_flattened", "wikilink_pointers", "vault_pointers", "wikilinks_unlinked", "owner_asides", "local_paths", "placeholders", "heading_links"], 0)
    shared = share_filter(raw, a.drop_section, log, a.owner)
    (a.out / "share-copy.md").write_text(shared)
    left = leftovers(shared)
    page = to_html(shared, a.note_id, a.out)
    (a.out / "share-copy.html").write_text(page)
    print(json.dumps({"stripped": log, "leftovers": left}, indent=1, ensure_ascii=False))
    if left and a.strict:
        return 1
    if a.dry_run:
        return 1 if left else 0
    title = a.title or raw.splitlines()[0].lstrip("# ").strip()
    if a.doc_id:
        cmd = ["gws", "drive", "files", "update", "--params", json.dumps({"fileId": a.doc_id, "fields": "id,webViewLink"})]
    else:
        cmd = ["gws", "drive", "files", "create", "--params", json.dumps({"fields": "id,webViewLink"}),
               "--json", json.dumps({"name": title, "mimeType": "application/vnd.google-apps.document"})]
    cmd += ["--upload", "share-copy.html", "--upload-content-type", "text/html"]
    res = subprocess.run(cmd, cwd=a.out, capture_output=True, text=True)
    print(res.stdout[-400:], res.stderr[-400:] if res.returncode else "")
    return 2 if res.returncode else (1 if left else 0)


if __name__ == "__main__":
    sys.exit(main())
