#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["markdown>=3.5"]
# ///
"""Export a Bear note to a Google Doc as a collaborator-facing copy.

The Bear note stays the single home; the Google Doc is built from it on every run, never edited
back. Updating with --doc-id keeps the same link and always patches the doc in place
(gdoc_patch.py), so collaborators' comments stay anchored. Only an explicit --rebuild replaces the
whole body, which detaches every comment; nothing runs it for you. A patch that cannot be made
leaves the doc unchanged and exits 3.

What the share copy does to the note (see the bear skill, "Export to Google Docs"):
  - drops tag lines, inline tags to end of line (#FIXME, #QUESTION, #projects/...) and FIXME comments
  - drops working markers: a #FIXME, #TODO, #QUESTION, #NOTE, #XXX or #HACK tag (nested forms such as
    #FIXME/run-experiments too, even glued to a word) with the rest of its line; a plain "TODO:",
    "FIXME:" or "XXX:" with the rest of its line; and a list item that starts with either, or is an
    unchecked "- [ ]" task, together with its children
  - drops comments: list items that quote another line ("- > ..."); block quotes, callouts and list
    items written by a model, as an update or as a proposal ("**Updated ...", "**Update ...",
    "**Proposed ...", "**Claude ...", "**Answer (Claude Opus ...):**"); and a list item whose
    first child is such a model answer
  - drops scratch: a callout, heading (with its subsections) or list item (with its children) whose
    label starts "Scratch" or says it is excluded from exports ("> [!NOTE] Scratch (to be excluded
    from exports)"), whatever --drop-section is
  - drops struck-through (cancelled) list items and sections matching --drop-section
  - wikilinks: a trailing pointer ("... text. [[note|Scoping]]") is removed; inline ones keep their
    alias text, unlinked, because collaborators cannot open Bear notes
  - drops asides addressed to the owner ("(proposed, Yulong to decide)")
  - drops code spans holding local paths (/Users/..., ~/...)
  - drops run bookkeeping: a run's dollar cost (under COST_KEEP_MIN, and only beside a cost word or as a
    bare bracketed amount), run folder names, "Thread:" labels, and the date on "(pre-registered 10 Dec)"
  - ==text== becomes a yellow highlight; ==🔴text== (🟡 🟢 🔵 🟣) that colour, dot removed;
    **bold**, *italic*, ~underline~ and ~~strike~~ carry over
  - other callouts become a shaded box per type (Note blue, Tip green, Important purple, Warning
    amber, Caution red) with a left bar; the caption on the marker line ("> [!NOTE] Open question")
    becomes a coloured bold label, and the type word ("Note:") never shows; box_pass() adds the box
  - a plain "> quote" becomes indented grey text with a grey left bar
  - images are embedded from the note's attachments (Drive's HTML import keeps data-URI images)

Then a deletion-only LLM clean-up (llm_clean(), skipped with --no-llm-clean) drops whole blocks of
internal working material the rules cannot see: status chatter, notes to the author or to Claude,
process bookkeeping, unresolved to-dos. The model returns block IDs only; verify() refuses (exit 4,
nothing uploaded) unless the output is the input minus whole paragraph or list-item blocks, with no
heading, table, figure, caption, callout or code dropped and no more than the cap. A proposed block that
holds a result or a link, or whose nested items were not all proposed, is kept. Every drop goes to stderr and DIR/dropped_spans.jsonl; decisions are cached per
block in DIR/llm-clean-cache.json, so an unchanged note sends nothing. If the model cannot be reached,
blocks it has not judged are kept (cached drops still apply), stderr says "llm-clean unavailable", and
the next run retries. DIR/share-copy.rules.md is the copy before this pass.

Usage:
  bear2gdoc.py NOTE_ID --out DIR [--doc-id ID [--rebuild]] [--title T] [--drop-section REGEX] [--dry-run] [--strict] [--if-changed] [--no-llm-clean]

--dry-run writes the files and prints the LLM clean-up's proposed drops ("llm-clean dropped ...") without
uploading.

--if-changed skips the upload when share-copy.html matches what the last successful upload or patch
from this --out dir left in the doc (DIR/uploaded-DOC_ID.html), so a scheduled patch adds no Drive
revision for an unchanged note. bear2gdoc-sync uses it.

Needs `bearcli` (outside the Claude Code sandbox), `gws` with Drive access, and for the clean-up an
ANTHROPIC_API_KEY (else read through custom_bins/dotfiles-secrets) and api.anthropic.com.
Exit codes: 0 ok, 1 leftover internal markup found (doc still written unless --strict) or a patch left
differences, 2 usage/tool error, 3 the patcher cannot express this change yet (doc left unchanged),
4 the LLM clean-up failed verification (nothing uploaded).
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import markdown

HL = {"🔴": "#ffcdd2", "🟡": "#fff59d", "🟢": "#c8e6c9", "🔵": "#bbdefb", "🟣": "#e1bee7"}
# (tint, accent) per callout type. Drive's HTML import drops paragraph shading and borders but keeps a
# text background, so a callout arrives as tinted, indented text; box_pass() then finds each paragraph
# by its tint and gives it a shaded box with a left bar. Tints must stay distinct from HL.
CALLOUT_COLOR = {"NOTE": ("#e8f0fe", "#1a73e8"), "TIP": ("#e6f4ea", "#188038"), "IMPORTANT": ("#f3e8fd", "#8430ce"),
                 "WARNING": ("#fef7e0", "#b06000"), "CAUTION": ("#fce8e6", "#c5221f")}
QUOTE_FG, QUOTE_BAR = "#5f6368", "#bdc1c6"  # a block quote: grey text, on which box_pass() keys its bar
# A model's comment leads with a bold label (bear skill, "Mark what Claude added"): an update or a
# proposal, a model's name, or a bracket that credits one ("**Answer (Claude Opus 5.5, 7 Dec):**").
# A bold lead that merely names a model it studies ("**GPT-5.5 monitor:**") is kept.
MODEL_MARK = re.compile(r"^\*\*(?:(?:Updated?|Proposed|Claude|GPT|Gemini)\b"
                        r"|[^*]{0,80}?\([^)]*\b(?:Claude|GPT|Gemini|Grok|Kimi|Muse)\b)")
TAG = r"(?<![\w&/])(?<!\]\()#[A-Za-z][\w/-]*#?"  # not a Markdown link target "](#methods)"
# A model comment inside a table cell runs from its bold label to the end of the cell. Narrower than
# MODEL_MARK, so a bold studied-model name in a cell ("**GPT-5.5**") stays (Yulong, 14 Dec 2026).
CELL_MODEL = re.compile(r"\*\*(?:(?:Answer|Updated?|Proposed)\b[^*]{0,80}"
                        r"|[^*]{0,80}\([^)]*\b(?:Claude|GPT|Gemini|Grok|Kimi|Muse)\b[^)]*\):?)\*\*")


def strip_cell_comments(row: str, log: dict) -> str:
    """Cut each model comment out of a table row's cells, keeping the author's text before it."""
    cells = re.split(r"(?<!\\)\|", row)
    for k, cell in enumerate(cells):
        m = CELL_MODEL.search(cell)
        if m:
            cells[k] = re.sub(r"(?:\s|<br\s*/?>)*$", "", cell[:m.start()]) + " "
            log["model_comments"] += 1
    return "|".join(cells)


# Working notes the author keeps for themself: never in a shared copy, even glued to a word
# ("Band#FIXME/run-experiments..." was in a note on 9 Dec 2026). Matched case-insensitively.
WORK_TAG = r"(?<!\]\()#(?:FIXME|TODO|QUESTION|NOTE|XXX|HACK)(?![A-Za-z0-9])[\w/-]*#?"
WORK_TEXT = r"\b(?:TODO|FIXME|XXX)\s*:"
WORK = rf"(?:{WORK_TAG}|{WORK_TEXT})"
# Scratch the author keeps in the note but never shares (Yulong, 10 Dec 2026): a callout, heading or
# list item labelled "Scratch", or one that says it stays out of exports. Matched on the label alone,
# so "from scratch" in prose is kept.
SCRATCH_RE = r"^[\W_]*scratch\b|\b(?:excluded?|kept|left) (?:out )?(?:from|of) (?:the )?(?:exports?|share cop(?:y|ies)|google docs?)\b|\bnot for (?:export|sharing)\b"
SCRATCH = re.compile(SCRATCH_RE, re.I)
# Run bookkeeping collaborators cannot use (Yulong, 11 Dec 2026; checklists/writing.md). A run's dollar
# cost goes unless it is several thousand dollars or more, which changes what the team can decide.
COST_KEEP_MIN = 3000
AMOUNT = (r"(?:(?:about|around|roughly|under|over|nearly|~|≈)\s*)?\\?\$\s?(\d[\d,]*(?:\.\d+)?)\s?([kK](?![A-Za-z]))?"
          r"(?:\s?(?:–|-|to)\s?\\?\$?(\d[\d,]*(?:\.\d+)?)\s?([kK](?![A-Za-z]))?)?")
# a dollar amount counts as a run cost only beside one of these words, so an amount inside a task or a
# finding ("the agent moved $50,000") stays
COST_CUE = re.compile(r"\b(?:costs?|costing|spend|spent|spending|budget(?:ed)?|caps?|capped|billed|bill|price[ds]?|"
                      r"API|compute|GPU|credits?)\b", re.I)
COST_LEAD = re.compile(r"(?:\*\*)?(?:Run )?(?:Spend|Spent|Costs?|Budget)\b[^:*\n]{0,40}:(?:\*\*)?", re.I)
# a run folder name: a date, an optional time, then a slug ("runs/2026-12-10-2115-positions-and-budget",
# "2026-12-10-merge-depth"); a plain date or a file name ("2026-12-07-tpr.png") is not one
RUN_NAME = (r"(?<![\w/.-])(?<!\]\()(?:runs/)?\d{4}-\d{2}-\d{2}(?:[-_]\d{2}(?:[-_:]?\d{2}){0,2})?"
            r"[-_][a-z][a-z0-9]*(?:[-_][a-z0-9]+)*/?(?![\w.-])")
RUN_REF = rf"(?:\b[Rr]un(?: folder| dir(?:ectory)?)?\s*:\s*|\b[Rr]un (?:folder|dir(?:ectory)?)\s+)?(`?){RUN_NAME}\1"
MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|"
         r"Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\b\.?")  # case-sensitive, so "3 decoders" is no date
VAULT = r"\(vault: `[^`]+`\)"
VAULT_CHAIN = rf"{VAULT}(?:\s*[·,;]\s*{VAULT})*"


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
    lines = text.splitlines()
    log["scratch"] += sum(1 for ln in lines if re.match(r"#{1,6}\s", ln) and SCRATCH.search(re.sub(r"^#+\s*", "", ln)))
    lines = strip_sections(lines, rf"^#{{1,6}}\s+(?:{SCRATCH_RE.replace('^', '', 1)})")
    lines = strip_sections(lines, drop_section)
    lines = [strip_cell_comments(ln, log) if ln.lstrip().startswith("|") else ln for ln in lines]
    out: list[str] = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        # working notes: an open task, or an item led by a FIXME/TODO-type marker, goes with its children
        # (questions are written as sub-bullets of a bare "- #FIXME/..." item); a paragraph led by one goes
        if is_item(ln) and re.match(rf"(?:\[ \]|(?:\[[xX]\]\s*)?{WORK})", item_body(ln), re.I):
            log["working_notes"] += 1
            i = drop_block(lines, i)
            continue
        if re.match(WORK, s, re.I):
            log["working_notes"] += 1
            i += 1
            continue
        # title line stays; tag-only or tag-led comment lines go
        if re.match(rf"^{TAG}", s) and not s.startswith("# "):
            log["tag_lines"] += 1
            i += 1
            continue
        # callouts
        m = re.match(r">\s*\[!(\w+)\]\s*(.*)", s)
        if m:
            j = i + 1
            caption = m.group(2).strip()
            body = [caption] if caption else []
            # a callout straight under another, with no blank line, starts a new callout
            while j < len(lines) and lines[j].lstrip().startswith(">") and not re.match(r"\s*>\s*\[!\w+\]", lines[j]):
                body.append(re.sub(r"^\s*>\s?", "", lines[j]))
                j += 1
            first = next((b for b in body if b.strip()), "")
            if SCRATCH.search(m.group(2) or first.strip()):
                log["scratch"] += 1
            elif MODEL_MARK.match(first.strip()):
                log["model_comments"] += 1
            else:
                # the caption on the marker line is the label; the type word ("Important:") never shows
                # (Yulong, 14 Dec 2026: "we should just have our actual captions")
                if caption:
                    body = body[1:]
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
                kind = m.group(1).upper() if m.group(1).upper() in CALLOUT_COLOR else "NOTE"
                if caption:
                    # its own paragraph, bold; to_html colours it. A "#hex" here would be stripped as a tag
                    block = [f"**{caption}**", "", *block]
                # markers on paragraphs of their own; to_html turns them into a tinted wrapper
                marker = f"⟦callout:{kind}:cap⟧" if caption else f"⟦callout:{kind}⟧"
                out.extend(["", marker, "", *block, "", "⟦/callout⟧", ""])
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
            if SCRATCH.search(re.sub(r"^\[[ xX]\]\s*", "", body).split(":")[0]):
                log["scratch"] += 1
                i = drop_block(lines, i)
                continue
            if re.fullmatch(r"(?:\[[ xX]\]\s*)?~~.*~~\s*", body):
                log["struck_items"] += 1
                i = drop_block(lines, i)
                continue
            # a run-cost item ("- **Spend (7 Dec):** ...") goes with its children, unless it names a cost of
            # several thousand dollars or more; then strip_costs() keeps just that clause
            if re.match(r"\*\*", body) and COST_LEAD.match(body):
                j = drop_block(lines, i)
                vals = amounts("\n".join(lines[i:j]))  # "**Budget:** 50 positions" has none and stays
                if vals and max(vals) < COST_KEEP_MIN:
                    log["run_costs"] += 1
                    i = j
                    continue
        out.append(ln)
        i += 1
    text = "\n".join(out)
    # a working marker mid-line, even glued to a word, and the rest of its line
    text, n = re.subn(rf"[ \t]*{WORK}.*$", "", text, flags=re.M | re.I)
    log["working_notes"] += n
    # inline tags and anything after them on the line (comments)
    text, n = re.subn(rf"\s*{TAG}.*$", "", text, flags=re.M)
    log["inline_tags"] += n
    # Bear links to a heading of this same note ([[/Heading]], [[Title/Heading]]) become in-doc links
    title = re.escape(lines[0].lstrip("# ").strip()) if lines else ""
    text, n = re.subn(rf"\[\[(?:{title})?/([^\]|]+?)(?:\\?\|([^\]]+))?\]\]",
                      lambda m: f"⟦xref:{m.group(1).strip()}¦{(m.group(2) or m.group(1)).strip()}⟧", text, flags=re.I)
    log["heading_links"] += n
    # vault-file pointers, "(vault: `file.md`)" (rules/vault-deliverables.md): private to the author.
    # A labelled chain ("Sources: (vault: a), (vault: b).", "Thread: (vault: a) · (vault: b)") goes whole,
    # and so does a short label that only names the pointer ("· lens best practice (vault: b)")
    text, n = re.subn(rf"\s*\b(?:Details|Source|Sources|See|Threads?)\s*:\s*{VAULT_CHAIN}(?:[^.\n|`(]*\.)?", "", text)
    log["vault_pointers"] += n
    text, n = re.subn(rf"[ \t]*·[ \t]*[^·.\n|()\[\]`*]{{1,60}}?[ \t]*{VAULT}", "", text)
    log["vault_pointers"] += n
    text, n = re.subn(rf"(?:\s*·)?\s*{VAULT}", "", text)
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
    return strip_bookkeeping(text, log)


def amounts(s: str) -> list[float]:
    """Dollar values in s; a range ("$150–180") gives both ends, "k" multiplies by 1000."""
    vals = []
    for m in re.finditer(AMOUNT, s):
        for num, k in ((m.group(1), m.group(2)), (m.group(3), m.group(4))):
            if num:
                vals.append(float(num.replace(",", "")) * (1000 if k else 1))
    return vals


def is_run_cost(clause: str, cued: bool = False, bracketed: bool = False) -> bool:
    """A clause naming a small dollar amount as what something cost. A bare amount in brackets
    ("about $40") counts on its own; anything else needs a cost word, here or in a lead ("Spend:"),
    so a table cell "$400" or a list of sums with no cost word stays."""
    vals = amounts(clause)
    if not vals or max(vals) >= COST_KEEP_MIN:
        return False
    bare = re.fullmatch(rf"\s*{AMOUNT}(?:\s+(?:per|a|each)\s+\w+|\s+(?:total|estimated|estimate|so far))?\s*", clause)
    return bool(cued or (bracketed and bare) or COST_CUE.search(clause))


def tidy(s: str) -> str:
    """Punctuation left behind where a clause or name was cut out of a line."""
    s = re.sub(r"\(\s*[,;·]?\s*\)", "", s)
    s = re.sub(r"\(\s*[,;·]\s*", "(", s)
    s = re.sub(r"\s*[,;·]\s*\)", ")", s)
    s = re.sub(r"\s*([,;])(?:\s*[,;·])+", r"\1", s)
    s = re.sub(r"\s*[,;·]\s*([.!?])(?=\s|$|\*)", r"\1", s)
    s = re.sub(r"^(\s*(?:[-*+]\s+|\d+\.\s+|>\s*)?)[,;·]\s*", r"\1", s)
    s = re.sub(r"(\S)[ \t]{2,}(?=\S)", r"\1 ", s)
    return s.rstrip()


def strip_costs(seg: str, log: dict) -> str:
    """Drop run costs from one line or table cell: a bracketed cost element ("($37.11, pre-registered)"
    keeps "(pre-registered)"), a clause that names a cost, or a sentence that is only about one."""
    def paren(m: re.Match) -> str:
        parts = re.split(r"\s*[,;]\s+", m.group(2))  # "$1,150" is one amount
        keep = [p for p in parts if not is_run_cost(p, bracketed=True)]
        if len(keep) == len(parts):
            return m.group(0)
        log["run_costs"] += len(parts) - len(keep)
        return f"{m.group(1)}({', '.join(keep)})" if keep else ""

    seg = re.sub(r"(\s*)\(([^()\n|]*\$[^()\n|]*)\)", paren, seg)
    item = re.match(r"\s*(?:(?:[-*+]|\d+\.)\s+(?:\[[ xX]\]\s+)?)?", seg).group(0)  # re-attached below
    seg = seg[len(item):]
    out = []
    for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z*(\[\\$])", seg):
        if not amounts(sent):
            out.append(sent)
            continue
        lead = COST_LEAD.match(sent)
        parts = re.split(r"(,\s+|;\s+|\s+—\s+)", sent)
        clauses, seps = parts[0::2], parts[1::2]
        drop = [is_run_cost(c, cued=bool(lead)) for c in clauses]
        if not any(drop):
            out.append(sent)
            continue
        log["run_costs"] += sum(drop)
        if (drop[0] and not lead) or all(drop):
            continue  # the sentence is about the cost, or opens with it
        end = re.search(r"[.!?]\**$", sent)
        # an opening "Spend:" clause that went keeps its label for the clauses that stay
        kept, after_lead = (lead.group(0), True) if drop[0] else ("", False)
        for i, c in enumerate(clauses):
            if drop[i]:
                continue
            if not kept:
                kept = c
            elif after_lead:
                kept, after_lead = kept + " " + c.lstrip(), False
            else:
                kept += seps[i - 1] + c
        if end and not kept.endswith(end.group(0)):
            kept = kept.rstrip(" ,;.") + end.group(0)
        out.append(kept)
    rest = " ".join(out)
    return item + rest if rest.strip() or not item.strip() else ""  # "" : a list item that was only a cost


def strip_bookkeeping(text: str, log: dict) -> str:
    """Drop run bookkeeping from the share copy: run costs, run folder names, "Thread:" labels and the
    date on "(pre-registered 10 Dec)". Code blocks are left alone; each changed line is tidied."""
    lines, out, fence, i = text.splitlines(), [], False, -1
    while i + 1 < len(lines):
        i += 1
        ln = lines[i]
        if ln.lstrip().startswith("```"):
            fence = not fence
        if fence or ln.lstrip().startswith("```"):
            out.append(ln)
            continue
        new = ln
        if "$" in new:
            cells = re.split(r"(?<!\\)(\|)", new) if new.lstrip().startswith("|") else [new]
            new = "".join(c if c == "|" else strip_costs(c, log) for c in cells)
            if is_item(ln) and not new.strip():
                i = drop_block(lines, i) - 1  # an item that was only a cost goes with its children
                continue
        new, n = re.subn(rf"\s*\(\s*(?:[Rr]uns?\s+)?{RUN_REF}\s*\)", "", new)
        log["run_names"] += n
        new, n = re.subn(rf"[ \t]*{RUN_REF}", "", new)
        log["run_names"] += n
        # a "Thread:" label whose pointer is gone, or that points at a link or code span
        new, n = re.subn(r"\s*\bThreads?\s*:\s*(?:\[[^\]]*\]\([^)]*\)|<?https?://\S+?>?|`[^`]*`)?\s*(?=$|\||·|[.;]\s|[.;]$)",
                         "", new)
        log["thread_pointers"] += n
        new, n = re.subn(rf"\b((?i:pre-?registered))(?:\s+on)?,?\s+(?:\d{{1,2}}\s+{MONTH}|{MONTH}\s+\d{{1,2}}\b|\d{{4}}-\d{{2}}-\d{{2}})(?:,?\s+\d{{4}})?",
                         r"\1", new)
        log["prereg_dates"] += n
        if new != ln:
            new = tidy(new)
            if not new.strip() or re.fullmatch(r"\s*(?:[-*+]|\d+\.)\s*", new):
                continue  # nothing left on the line, or an empty bullet
        out.append(new)
    return "\n".join(out) + ("\n" if text.endswith("\n") else "")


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
    # Bear underline, ~text~: outside code and link targets, and only hugging its text, so
    # "~5 MB to ~10" stays as typed
    parts = re.split(r"(```.*?```|`[^`\n]*`|\]\([^)\s]*\))", md, flags=re.S)
    md = "".join(x if k % 2 else re.sub(r"(?<![~\w/])~(?=[^\s~])([^~\n]*?[^\s~])~(?![~\w])", r"<u>\1</u>", x)
                 for k, x in enumerate(parts))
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
    # callouts: tint and indent each paragraph and list item between the markers (the import turns the
    # background into a text background); a wrapping <div> would import as an extra empty paragraph
    def callout(m: re.Match) -> str:
        tint, accent = CALLOUT_COLOR[m.group(1)]
        inner = re.sub(r"<p>", f'<p style="background-color:{tint};padding-left:12pt;margin:0 0 10pt 0">', m.group(3))
        inner = re.sub(r"<li>", f'<li style="background-color:{tint};margin:0 0 4pt 0">', inner)
        # only a caption is coloured; a callout without one keeps its bold text plain
        return re.sub(r"<strong>", f'<strong style="color:{accent}">', inner, count=1) if m.group(2) else inner

    body = re.sub(r"<p>⟦callout:(\w+)(:cap)?⟧</p>\s*(.*?)\s*<p>⟦/callout⟧</p>", callout, body, flags=re.S)
    # block quotes: the import keeps only inline styling of a <blockquote>, so indent and grey it here
    body = body.replace("<blockquote>", f'<blockquote style="margin:0;padding-left:12pt;color:{QUOTE_FG}">')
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
    checks = {"tag": r"(?<![\w&/])(?<!\]\()#[A-Za-z]", "wikilink": r"\[\[", "vault pointer": r"\(vault: `", "local path": r"/Users/|~/",
              "FIXME": r"(?i)FIXME", "TODO": r"(?i)\bTODO\b", "working tag": rf"(?i){WORK_TAG}", "working marker": rf"(?i){WORK_TEXT}",
              "open task": r"(?m)^\s*(?:[-*+]|\d+\.)\s+\[ \]", "callout": r"\[!\w+\]",
              "scratch": r"(?i)\b(?:excluded?|kept|left) (?:out )?(?:from|of) (?:the )?exports?\b",
              }
    found = [f"{k}: {m.group(0)!r} near {text[max(0, m.start() - 40):m.end() + 20]!r}" for k, p in checks.items() for m in re.finditer(p, text)]
    # run bookkeeping, outside code blocks as in strip_bookkeeping(); a run cost is judged clause by
    # clause with the same test the filter uses
    prose = re.sub(r"```.*?```", "", text, flags=re.S)
    for k, p in {"run name": RUN_NAME, "thread pointer": r"\bThreads?\s*:"}.items():
        found += [f"{k}: {m.group(0)!r} near {prose[max(0, m.start() - 40):m.end() + 20]!r}" for m in re.finditer(p, prose)]
    found += [f"run cost: {c.strip()[:80]!r}" for c in re.split(r"[,;]\s+|[()|\n]|(?<=[.!?])\s+|\s+—\s+", prose) if is_run_cost(c)]
    found += [f"run cost: ({p.strip()[:80]!r})" for m in re.finditer(r"\(([^()\n|]*)\)", prose)
              for p in re.split(r"\s*[,;]\s+", m.group(1)) if is_run_cost(p, bracketed=True)]
    return found


# ---------------------------------------------------------------- LLM clean-up (deletion only)
#
# After the rule-based filters, a cheap model picks whole blocks of internal working material to drop
# (status chatter, notes to the author or to Claude, process bookkeeping, unresolved to-dos). It sees
# block IDs and returns only IDs plus a reason; it never returns text. The script builds the output
# itself, then verify() re-splits it and refuses unless it is the input with whole blocks removed
# (Yulong, 11 Dec 2026: "Deletion-only LLM ... script verifies nothing was added or reworded, else
# blocks the upload; logs every dropped span. Runs only when the note changed.")

LLM_MODEL = "claude-haiku-5-5"
# $/MTok (input, output) for prompts up to 100,000 tokens, platform.claude.com/docs/en/about-claude/pricing,
# read 11 Dec 2026. Chunks stay far below that size, so the higher long-prompt price never applies.
LLM_PRICE = (0.10, 0.50)
LLM_PROMPT_VERSION = "4"  # bump when the rubric changes: it is part of every cache key
# No temperature: Haiku 5.5 rejects it ("`temperature` is deprecated for this model", 11 Dec 2026). The
# per-block cache is what keeps a decision stable from run to run.
LLM_CHUNK_CHARS = 40_000  # block text per request
LLM_TIMEOUT = 120
# Haiku 5.5 thinks before it answers, and max_tokens covers the thinking: on a 29k-token chunk of the
# 7 Dec note it spent 1,363 of 1,372 output tokens thinking (11 Dec 2026). 2,000 left too little room.
LLM_MAX_TOKENS = 8000
# Cap on drops (cached and new together) per document: 5% of the blocks offered, at least 3 and at most
# 12. The rule filters already remove everything tagged, so the model is a backstop for untagged
# chatter: on the 7 Dec ICML note (352 offerable blocks, cap 12) it proposed 1 block on the first run and
# 2 on a second, independent run. A run past the cap means the model misread the rubric or the note
# changed shape, and a person should look before a mentor-facing doc loses that much. The floor of 3
# keeps a short note from being blocked by its first stray status line.
LLM_CAP_BLOCKS = 12
LLM_CAP_FLOOR = 3
LLM_CAP_SHARE = 0.05
OFFERED_KINDS = ("para", "item")  # headings, tables, figures, captions, callouts, code and rules are never offered
# ...nor a paragraph or item holding a line Markdown would render as one of those: an image, a table row or
# delimiter, a callout marker, a code fence, a caption, or a setext heading underline (Bear has no setext
# headings, but python-markdown renders them)
LOCKED_LINE = re.compile(r"^\s*(?:!\[|\||⟦|```|\*{1,2}(?:Figure|Table)\s+\d)|^\s*(?:=+|-{2,})\s*$|^\s*\|?\s*:?-{3,}:?\s*\|", re.M)
# A block holding a result is kept even if the model proposes it: a value below 1 ("0.59", ".03"), a
# decimal ratio ("1.44×"), a percentage, "±", "k of n", a p-value, a bracketed interval, or a metric name
# followed by a number. Section numbers ("4.3", "section 5.1") and cross-reference targets are not
# results, so has_result() strips ⟦xref:...⟧ markers first and the decimal patterns skip "N.M".
RESULT_RE = re.compile(r"(?<![\w.])0?\.\d+(?![\w.])|\d+\.\d+\s*[×x](?!\w)|\d\s*%|±|\b\d+\s+of\s+\d+\b|\bp\s*[=<≤]\s*0?\.\d|"
                       r"\[\s*-?\d*\.?\d+\s*,\s*-?\d*\.?\d+\s*\]|"
                       r"\b(?:AUROC|AUC|TPR|TNR|FPR|accuracy|recall|precision|g-mean²?|kappa|κ)\b[^.\n]{0,20}\d", re.I)

LLM_SYSTEM = """You prepare a researcher's working note to be shared with collaborators (mentors and co-authors) as a Google Doc. You can only DELETE whole blocks. You never write, rewrite or shorten text.

You get the note's blocks, each with an id, the section it sits in, and for a nested list item its parent item. Return the ids of blocks that are purely internal working material, which a collaborator cannot use:
- status chatter about runs and jobs: that something is running, being launched, queued, waiting on something, or will be rerun soon, and nothing more
- notes addressed to the author or to an AI assistant ("remind me to ...", "Claude: ...", "ask X about ...")
- process bookkeeping: which machine, folder, session or log something lives in, when the author did a step
- unresolved to-do phrasing: "need to check ...", "should add ...", "fix this later"

Never drop:
- a result or finding, or any block with numbers, counts, intervals or p-values. A block that mixes a result with status chatter is KEPT whole.
- methods, definitions, settings, caveats, limitations, risks, mitigations, open questions, questions to the mentors or readers
- a sentence that says what is measured or reported, or points readers to a results page, paper, dataset or figure they can open
- plans and milestones written for collaborators: what will be done, in which order, with which gate or fallback. In a plan or "not done yet" section, drop an item only when it says nothing but that something is running or launching.
- anything you are unsure about. Dropping a useful block is worse than keeping a useless one, so most notes need few or no drops.

A nested item goes with its parent: propose a parent item only if every item nested under it also qualifies, and list those ids too.

"⟦xref:Heading¦label⟧" is a cross-reference to another section, shown to readers as "label".

Synthetic examples of the shapes to expect:
- DROP: "- **Evaluation on the second benchmark**, and through it on the follow-up task: running." Reason: run status only.
- KEEP: "- Status: the baseline classifier stayed below its pre-registered gate (score 0.4 against 0.6). The follow-up run is piloted and being launched." Reason: it holds a result, so the status sentence stays with it.
- KEEP: "- Not yet measured: the wall-clock cost of each method. Resolved by measured cost per method in ⟦xref:3.2 Milestones¦M2⟧." Reason: an open question and the plan that settles it.

Answer with one JSON object and nothing else:
{"drop": [{"id": "B12", "reason": "one short line"}]}
Use only ids from the input. Return {"drop": []} when nothing qualifies."""


def has_result(text: str) -> bool:
    return bool(RESULT_RE.search(re.sub(r"⟦xref:[^⟧]*⟧", "", text)))


def has_link(text: str) -> bool:
    """A web link is for readers (a results page, a paper); chatter rarely carries one. On the 7 Dec note
    the model once proposed the sentence that names the headline metric and links the results page."""
    return bool(re.search(r"https?://", text))


class CleanRefused(Exception):
    """The model's drops failed verification: nothing may be uploaded. .report says what was proposed."""

    def __init__(self, msg: str, report: dict):
        super().__init__(msg)
        self.report = report


class CleanUnavailable(Exception):
    """The model could not be reached or gave no usable answer."""


class Block:
    __slots__ = ("depth", "gap", "id", "kind", "lines", "parent", "section")

    def __init__(self, id: int, kind: str, lines: list[str], gap: list[str], depth: int, parent: int | None, section: str):
        self.id, self.kind, self.lines, self.gap = id, kind, lines, gap
        self.depth, self.parent, self.section = depth, parent, section

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


def split_blocks(text: str) -> tuple[list[Block], list[str]]:
    """Split the share copy into blocks and the blank lines after the last one. Each block keeps the
    blank lines before it (gap), so render(blocks, ...) with nothing dropped gives text back byte for
    byte. Kinds: heading, para, item (one list item with its continuation lines; children are blocks
    of their own, linked by parent), table, figure (an image line), caption ("**Figure N: ..."),
    callout (the whole ⟦callout⟧ region), code, rule."""
    lines = text.split("\n")
    blocks: list[Block] = []
    gap: list[str] = []
    heads: list[tuple[int, str]] = []  # (level, heading text) breadcrumb
    stack: list[tuple[int, int]] = []  # (indent, block id) of open list items
    i = 0

    def starts_block(ln: str) -> bool:
        s = ln.lstrip()
        return (not s or s.startswith(("```", "⟦callout:", "|", "![")) or bool(re.match(r"#{1,6}\s", ln))
                or is_item(ln) or bool(re.fullmatch(r"\s*(?:-{3,}|\*{3,}|_{3,})\s*", ln)))

    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            gap.append(ln)
            i += 1
            continue
        s = ln.lstrip()
        j = i + 1
        depth, parent = 0, None
        if s.startswith("```"):
            kind = "code"
            while j < len(lines) and not lines[j].lstrip().startswith("```"):
                j += 1
            j = min(j + 1, len(lines))
        elif s.startswith("⟦callout:"):
            kind = "callout"
            while j < len(lines) and lines[j].strip() != "⟦/callout⟧":
                j += 1
            j = min(j + 1, len(lines))
        elif m := re.match(r"(#{1,6})\s+(.*)", ln):
            kind = "heading"
            level = len(m.group(1))
            heads = [h for h in heads if h[0] < level] + [(level, m.group(2).strip())]
        elif s.startswith("|"):
            kind = "table"
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                j += 1
        elif s.startswith("!["):
            kind = "figure"
        elif re.fullmatch(r"\s*(?:-{3,}|\*{3,}|_{3,})\s*", ln):
            kind = "rule"
        elif is_item(ln):
            kind = "item"
            depth = indent_of(ln)
            # continuation lines: more indented than the item and not items themselves
            while j < len(lines) and lines[j].strip() and not is_item(lines[j]) and indent_of(lines[j]) > depth:
                j += 1
            while stack and stack[-1][0] >= depth:
                stack.pop()
            parent = stack[-1][1] if stack else None
        else:
            kind = "caption" if re.match(r"\*{1,2}(?:Figure|Table)\s+\d", s) else "para"
            while j < len(lines) and not starts_block(lines[j]):
                j += 1
        if kind == "item":
            stack.append((depth, len(blocks)))
        elif kind != "heading" and indent_of(ln) > 0 and stack:
            # an indented paragraph, image or table after a blank line still belongs to the list item above
            depth = indent_of(ln)
            while stack and stack[-1][0] >= depth:
                stack.pop()
            parent = stack[-1][1] if stack else None
            if parent is None:
                stack = []
        else:
            stack = []
        section = " > ".join(h[1] for h in heads) if kind != "heading" else ""
        blocks.append(Block(len(blocks), kind, lines[i:j], gap, depth, parent, section))
        gap = []
        i = j
    return blocks, gap


def descendants(blocks: list[Block], bid: int) -> list[int]:
    out, frontier = [], {bid}
    for b in blocks[bid + 1:]:
        if b.parent is None:  # back at the top level: nothing after this is nested under bid
            break
        if b.parent in frontier:
            out.append(b.id)
            frontier.add(b.id)
    return out


def offerable(blocks: list[Block], b: Block) -> bool:
    """A block the model may propose: a paragraph or list item with no figure, table, heading or code
    line in it, and not a paragraph that a following "---" would turn into a setext heading."""
    nxt = blocks[b.id + 1] if b.id + 1 < len(blocks) else None
    return (b.kind in OFFERED_KINDS and not LOCKED_LINE.search(b.text)
            and not (b.kind == "para" and nxt is not None and nxt.kind == "rule" and not nxt.gap))


def render(blocks: list[Block], tail: list[str], dropped: set[int]) -> str:
    """The blocks not in dropped, in order. Where blocks were removed, the widest gap in the removed
    stretch stands between the survivors, so a paragraph break is never lost; two paragraphs left with
    no gap get one blank line, or they would merge."""
    out: list[str] = []
    span: list[list[str]] = []
    prev: Block | None = None
    for b in blocks:
        span.append(b.gap)
        if b.id in dropped:
            continue
        gap = max(span, key=len)
        if prev is not None and not gap and prev.kind in ("para", "caption") and b.kind in ("para", "caption") and len(span) > 1:
            gap = [""]
        out += gap + b.lines
        span, prev = [], b
    out += max(span + [tail], key=len) if span else tail
    return "\n".join(out)


def cap_for(n_offered: int) -> int:
    return min(LLM_CAP_BLOCKS, max(LLM_CAP_FLOOR, int(n_offered * LLM_CAP_SHARE)))


def verify(original: str, output: str, dropped: set[int], offered: set[int]) -> list[str]:
    """Problems with output as a deletion-only clean-up of original; [] means it may be uploaded.
    The output is re-split independently, so any added, reworded or reordered text shows up as a
    block that is not the next surviving input block."""
    blocks, _ = split_blocks(original)
    out_blocks, _ = split_blocks(output)
    problems = []
    unknown = sorted(d for d in dropped if d not in offered)
    if unknown:
        problems.append(f"drops ids the model was not offered: {', '.join(f'B{d}' for d in unknown)}")
    for d in sorted(dropped):
        if 0 <= d < len(blocks) and not offerable(blocks, blocks[d]):
            what = blocks[d].kind if blocks[d].kind not in OFFERED_KINDS else f"{blocks[d].kind} holding a figure, table, heading or code line"
            problems.append(f"drops a {what}: B{d} {blocks[d].text[:60]!r}")
    for d in sorted(dropped):
        if 0 <= d < len(blocks):
            orphans = [c for c in descendants(blocks, d) if c not in dropped]
            if orphans:
                problems.append(f"drops B{d} but keeps its children {orphans}")
    n_offered = sum(1 for b in blocks if offerable(blocks, b))
    if len(dropped) > cap_for(n_offered):
        problems.append(f"drops {len(dropped)} blocks, over the cap of {cap_for(n_offered)} "
                        f"({LLM_CAP_SHARE:.0%} of {n_offered} offered, at least {LLM_CAP_FLOOR}, at most {LLM_CAP_BLOCKS})")
    want = [b.text for b in blocks if b.id not in dropped]
    got = [b.text for b in out_blocks]
    if got != want:
        texts = [b.text for b in blocks]
        k = next((n for n, (g, w) in enumerate(zip(got, want)) if g != w), min(len(got), len(want)))
        g = got[k] if k < len(got) else None
        if g is not None and g not in texts:
            problems.append(f"output block {k} is not in the input (added or reworded): {g[:80]!r}")
        elif not is_subsequence(got, texts):
            problems.append(f"output blocks are reordered against the input, first at output block {k}")
        else:
            problems.append(f"output is not the input minus exactly the dropped blocks (first difference at block {k})")
    return problems


def is_subsequence(sub: list[str], seq: list[str]) -> bool:
    it = iter(seq)
    return all(any(x == y for y in it) for x in sub)


def block_key(b: Block, blocks: list[Block]) -> str:
    """Model, prompt version, section, the chain of parent items, and the block's text: the same words
    under a different parent are a different decision."""
    chain, p = [], b.parent
    while p is not None:
        chain.append(blocks[p].text)
        p = blocks[p].parent
    ctx = "\0".join([LLM_MODEL, LLM_PROMPT_VERSION, b.section, *chain, b.text])
    return hashlib.sha256(ctx.encode()).hexdigest()[:24]


def api_key() -> str:
    """ANTHROPIC_API_KEY from the environment, else from dotfiles-secrets (the path the approval
    classifier uses), so the launchd sync, whose environment holds no key, still reaches the API."""
    import os

    if os.environ.get("ANTHROPIC_API_KEY"):
        return os.environ["ANTHROPIC_API_KEY"]
    helper = Path(__file__).resolve().parents[4] / "custom_bins" / "dotfiles-secrets"
    env = {**os.environ, "PATH": f"{helper.parent}:{Path.home() / '.local/bin'}:/opt/homebrew/bin:/usr/local/bin:{os.environ.get('PATH', '')}"}
    try:
        res = subprocess.run([str(helper), "get-value", "ANTHROPIC_API_KEY"], capture_output=True, text=True, timeout=30, env=env, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise CleanUnavailable(f"no API key: dotfiles-secrets did not run ({type(e).__name__})") from e
    key = res.stdout.strip()
    if res.returncode or not key:
        raise CleanUnavailable(f"no API key: dotfiles-secrets exited {res.returncode}: {res.stderr.strip()[-200:]}")
    os.environ["ANTHROPIC_API_KEY"] = key  # post_anthropic reads it from here
    return key


def ask_model(chunk: list[Block], blocks: list[Block]) -> tuple[list[dict], dict]:
    """One request: the chunk's blocks in, a list of {"id", "reason"} out. Raises CleanUnavailable on
    a transport or HTTP error, or an answer that is not the JSON asked for (after one retry)."""
    import urllib.error

    hooks = Path(__file__).resolve().parents[3] / "hooks"  # claude/hooks: the approval classifier's API path
    if str(hooks) not in sys.path:
        sys.path.insert(0, str(hooks))
    from approval_classifier import post_anthropic

    parts = []
    for b in chunk:
        attrs = f'id="B{b.id}" section="{html.escape(b.section, quote=True)}"'
        if b.parent is not None:
            attrs += f' parent="{html.escape(blocks[b.parent].text.strip()[:150], quote=True)}"'
        parts.append(f"<block {attrs}>\n{b.text}\n</block>")
    body = json.dumps({"model": LLM_MODEL, "max_tokens": LLM_MAX_TOKENS, "system": LLM_SYSTEM,
                       "messages": [{"role": "user", "content": "\n\n".join(parts)}]}).encode()
    usage = {"input_tokens": 0, "output_tokens": 0, "requests": 0}
    api_key()
    for attempt in range(2):
        try:
            raw = post_anthropic(body, timeout=LLM_TIMEOUT, remaining=lambda: float(LLM_TIMEOUT))
        except urllib.error.HTTPError as e:
            raise CleanUnavailable(f"HTTP {e.code} from the API: {e.read()[:300]!r}") from e
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise CleanUnavailable(f"API unreachable: {e}") from e
        try:
            resp = json.loads(raw)
        except ValueError as e:
            raise CleanUnavailable(f"the API answered with something that is not JSON: {raw[:200]!r}") from e
        usage["requests"] += 1
        for k in ("input_tokens", "output_tokens"):
            usage[k] += resp.get("usage", {}).get(k, 0)
        text = "".join(c.get("text", "") for c in resp.get("content", []) if c.get("type") == "text")
        try:
            ans = json.loads(text[text.find("{"):text.rfind("}") + 1])
            drops = ans["drop"]
            if not isinstance(drops, list) or not all(isinstance(d, dict) and isinstance(d.get("id"), str) for d in drops):
                raise ValueError("drop is not a list of {id, reason}")
            return [{"id": d["id"], "reason": str(d.get("reason", ""))[:200]} for d in drops], usage
        except (ValueError, KeyError, TypeError) as e:
            if attempt:
                raise CleanUnavailable(f"the model's answer is not the JSON asked for ({e}, stop_reason "
                                       f"{resp.get('stop_reason')}): {text[:200]!r}") from e
    raise AssertionError


def llm_clean(text: str, out: Path) -> tuple[str, dict]:
    """Drop internal working material from the share copy with the model, deletion only.

    Decisions are cached per block in out/llm-clean-cache.json, keyed by model, prompt version, section
    and block text, so an unchanged note sends nothing. Raises CleanRefused when the drops fail
    verify(). If the model is unavailable, the run keeps every block it could not judge (cached drops
    still apply) and reports "unavailable", so the doc gets the rule-filtered text for new blocks only."""
    from concurrent.futures import ThreadPoolExecutor

    blocks, tail = split_blocks(text)
    assert render(blocks, tail, set()) == text, "block split is not lossless"
    offered = [b for b in blocks if offerable(blocks, b)]
    cache_file = out / "llm-clean-cache.json"
    try:
        cache = json.loads(cache_file.read_text()).get("decisions", {}) if cache_file.exists() else {}
    except ValueError:
        cache = {}
    todo = [b for b in offered if block_key(b, blocks) not in cache]
    chunks, cur, size = [], [], 0
    for b in todo:
        if cur and size + len(b.text) > LLM_CHUNK_CHARS:
            chunks.append(cur)
            cur, size = [], 0
        cur.append(b)
        size += len(b.text)
    if cur:
        chunks.append(cur)
    usage = {"input_tokens": 0, "output_tokens": 0, "requests": 0}
    fresh: dict[str, dict] = {}
    unavailable: list[str] = []
    unjudged = 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [(c, pool.submit(ask_model, c, blocks)) for c in chunks]
        for chunk, fut in futures:
            try:
                drops, u = fut.result()
            except CleanUnavailable as e:
                unavailable.append(str(e))
                unjudged += len(chunk)
                continue
            for k in usage:
                usage[k] += u[k]
            ids = {f"B{b.id}": b for b in chunk}
            reasons = {}
            for d in drops:
                if d["id"] not in ids:  # an id outside this chunk: keep it for verify() to refuse
                    fresh[f"bad:{d['id']}"] = {"drop": True, "reason": d["reason"], "bad_id": d["id"]}
                    continue
                reasons[d["id"]] = d["reason"]
            for bid, b in ids.items():
                fresh[block_key(b, blocks)] = {"drop": bid in reasons, "reason": reasons.get(bid, "")}
    decisions = {**cache, **fresh}
    proposed: dict[int, tuple[str, bool]] = {}  # block id -> (reason, from cache)
    for b in offered:
        d = decisions.get(block_key(b, blocks))
        if d and d["drop"]:
            proposed[b.id] = (d["reason"], block_key(b, blocks) not in fresh)
    bad = sorted({v["bad_id"] for v in fresh.values() if "bad_id" in v})
    # Vetoes keep a proposed block: one that holds a result or a web link, or an item with a nested block that was not
    # itself proposed (a child added since the parent's cached decision, or a figure or table under it).
    # Deepest first, so a vetoed child also keeps its parent.
    vetoed = []
    for bid in sorted(proposed, reverse=True):
        kids = descendants(blocks, bid)
        why = ("holds a result" if has_result(blocks[bid].text) else
               "holds a link" if has_link(blocks[bid].text) else
               "a nested block was not proposed" if any(k not in proposed for k in kids) else None)
        if why:
            reason, cached = proposed.pop(bid)
            vetoed.append({"id": f"B{bid}", "text": blocks[bid].text.strip()[:120], "reason": reason, "kept_because": why, "cached": cached})
    vetoed.reverse()
    dropped = set(proposed)
    offered_ids = {b.id for b in offered}
    result = render(blocks, tail, dropped)
    problems = ([f"the model returned ids it was not sent: {', '.join(bad)}"] if bad else []) + verify(text, result, dropped, offered_ids)
    spans = [{"id": f"B{d}", "text": blocks[d].text.strip()[:120], "reason": proposed[d][0],
              "cached": proposed[d][1], "section": blocks[d].section} for d in sorted(dropped)]
    report = {"model": LLM_MODEL, "blocks": len(blocks), "offered": len(offered), "sent": len(todo) - unjudged,
              "unjudged": unjudged, "requests": usage["requests"], "input_tokens": usage["input_tokens"],
              "output_tokens": usage["output_tokens"],
              "cost_usd": round((usage["input_tokens"] * LLM_PRICE[0] + usage["output_tokens"] * LLM_PRICE[1]) / 1e6, 5),
              "dropped": spans, "vetoed": vetoed, "unavailable": unavailable, "problems": problems,
              "cap": cap_for(len(offered))}
    with open(out / "dropped_spans.jsonl", "w") as f:
        f.writelines(json.dumps(s, ensure_ascii=False) + "\n" for s in spans)
    if problems:
        raise CleanRefused("; ".join(problems), report)
    keep = {block_key(b, blocks) for b in offered}
    cache_file.write_text(json.dumps({"model": LLM_MODEL, "prompt_version": LLM_PROMPT_VERSION,
                                      "decisions": {k: v for k, v in decisions.items() if k in keep}}, indent=0))
    return result, report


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
    ap.add_argument("--patch", action="store_true", help="no-op: --doc-id always patches in place (kept for old commands)")
    ap.add_argument("--rebuild", action="store_true", help="with --doc-id: manual escape hatch; replace the whole body, detaching every open comment")
    ap.add_argument("--if-changed", action="store_true", help="skip the upload if share-copy.html matches the last upload from --out")
    ap.add_argument("--no-llm-clean", action="store_true", help="skip the deletion-only LLM clean-up pass (rule filters only)")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    try:
        raw = run(["bearcli", "cat", a.note_id], text=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError) as e:
        print(f"bearcli failed: {e}", file=sys.stderr)
        return 2
    (a.out / "note-snapshot.md").write_text(raw)
    log = dict.fromkeys(["tag_lines", "inline_tags", "model_comments", "quote_comments", "struck_items", "callouts_flattened", "wikilink_pointers", "vault_pointers", "wikilinks_unlinked", "owner_asides", "local_paths", "placeholders", "heading_links", "working_notes", "scratch", "run_costs", "run_names", "thread_pointers", "prereg_dates"], 0)
    shared = share_filter(raw, a.drop_section, log, a.owner)
    (a.out / "share-copy.rules.md").write_text(shared)  # after the rule filters, before the LLM pass
    clean: dict = {"skipped": "--no-llm-clean"}
    if not a.no_llm_clean:
        try:
            shared, clean = llm_clean(shared, a.out)
        except CleanRefused as e:
            print(json.dumps({"stripped": log, "llm_clean": e.report}, indent=1, ensure_ascii=False))
            for s in e.report["dropped"]:
                print(f"llm-clean proposed {s['id']}: {s['text'][:120]!r} -- {s['reason']}", file=sys.stderr)
            print(f"llm-clean REFUSED, nothing uploaded: {e}", file=sys.stderr)
            return 4
        for s in clean["dropped"]:
            print(f"llm-clean dropped {s['id']}{' (cached)' if s['cached'] else ''}: {s['text'][:120]!r} -- {s['reason']}", file=sys.stderr)
        for s in clean["vetoed"]:
            print(f"llm-clean kept {s['id']}{' (cached)' if s['cached'] else ''} though proposed ({s['kept_because']}): "
                  f"{s['text'][:120]!r} -- {s['reason']}", file=sys.stderr)
        if clean["unavailable"]:
            print(f"llm-clean unavailable: {clean['unjudged']} new block(s) kept unjudged (rule filters only); "
                  f"{'; '.join(clean['unavailable'])[:400]}", file=sys.stderr)
        print(f"llm-clean: {len(clean['dropped'])} dropped, {clean['sent']} of {clean['offered']} blocks sent, "
              f"{clean['input_tokens']}+{clean['output_tokens']} tokens, ${clean['cost_usd']:.4f}", file=sys.stderr)
    (a.out / "share-copy.md").write_text(shared)
    left = leftovers(shared)
    page = to_html(shared, a.note_id, a.out)
    (a.out / "share-copy.html").write_text(page)
    print(json.dumps({"stripped": log, "llm_clean": clean, "leftovers": left}, indent=1, ensure_ascii=False))
    if left and a.strict:
        return 1
    if a.dry_run:
        return 1 if left else 0
    held = a.out / f"uploaded-{a.doc_id}.html"  # written after every successful upload or patch
    if a.if_changed and a.doc_id and held.exists() and held.read_text() == page:
        print("upload skipped: share copy unchanged since the last upload", file=sys.stderr)
        return 0
    title = a.title or raw.splitlines()[0].lstrip("# ").strip()
    sources = source_hashes(page)
    if not a.doc_id:
        res = upload(a.out, None, title)
        if res.returncode == 0:
            new_id = json.loads(res.stdout[res.stdout.find("{"):])["id"]
            box_pass(new_id)
            write_manifest(new_id, sources)
            (a.out / f"uploaded-{new_id}.html").write_text(page)  # what the doc now holds, for link_retargets
        return 2 if res.returncode else (1 if left else 0)
    comments = open_comments(a.doc_id)
    if a.rebuild:
        if comments:
            print(f"--rebuild: replacing the whole body detaches {len(comments)} open comment(s):", file=sys.stderr)
            for c in comments:
                print("  " + c, file=sys.stderr)
        res = upload(a.out, a.doc_id, title)
        if res.returncode == 0:
            box_pass(a.doc_id)
            write_manifest(a.doc_id, sources)
            (a.out / f"uploaded-{a.doc_id}.html").write_text(page)
        return 2 if res.returncode else (1 if left else 0)
    return patch_in_place(a, page, title, sources, comments, left)


# ---------------------------------------------------------------- upload, patch, manifest

def gws_json(*args: str, body: dict | None = None) -> dict:
    cmd = ["gws", *args] + (["--json", json.dumps(body)] if body is not None else [])
    try:
        out = run(cmd, text=True).stdout
    except subprocess.CalledProcessError as e:  # put the API's own error in the log, not just the exit status
        print(f"gws {' '.join(args[:3])} failed: {(e.stdout or '')[-600:]}{(e.stderr or '')[-300:]}", file=sys.stderr)
        raise
    return json.loads(out[out.find("{"):]) if "{" in out else {}


TRANSIENT = ("error sending request", "connection reset", "connection error", "close_notify", "timed out")


def transient(res: subprocess.CompletedProcess) -> bool:
    """A transport failure (the request never completed), worth retrying; an API error is not."""
    text = f"{res.stdout}{res.stderr}".lower()
    return res.returncode != 0 and any(t in text for t in TRANSIENT)


def upload(out: Path, doc_id: str | None, title: str) -> subprocess.CompletedProcess:
    """Replace the whole body of doc_id (or create a doc) from share-copy.html. Detaches comments."""
    if doc_id:
        cmd = ["gws", "drive", "files", "update", "--params", json.dumps({"fileId": doc_id, "fields": "id,webViewLink"})]
    else:
        cmd = ["gws", "drive", "files", "create", "--params", json.dumps({"fields": "id,webViewLink"}),
               "--json", json.dumps({"name": title, "mimeType": "application/vnd.google-apps.document"})]
    cmd += ["--upload", "share-copy.html", "--upload-content-type", "text/html"]
    for wait in (5, 20, None):  # Drive's upload endpoint sometimes resets the connection: retry twice
        res = subprocess.run(cmd, cwd=out, capture_output=True, text=True)
        print(res.stdout[-400:], res.stderr[-400:] if res.returncode else "")
        if wait is None or not transient(res):
            return res
        print(f"upload connection failed; retrying in {wait}s", file=sys.stderr)
        time.sleep(wait)
    raise AssertionError


def open_comments(doc_id: str) -> list[str]:
    """Every open comment on the doc, all pages: a missed one would be detached by a full rebuild."""
    found, token = [], None
    while True:
        params = {"fileId": doc_id, "pageSize": 100,
                  "fields": "nextPageToken,comments(resolved,deleted,content,author/displayName,quotedFileContent/value)"}
        if token:
            params["pageToken"] = token
        d = gws_json("drive", "comments", "list", "--params", json.dumps(params))
        found += [f"{c.get('author', {}).get('displayName', '?')} on {(c.get('quotedFileContent') or {}).get('value', '')[:40]!r}: "
                  f"{c.get('content', '')[:80]!r}" for c in d.get("comments", []) if not c.get("resolved") and not c.get("deleted")]
        token = d.get("nextPageToken")
        if not token:
            return found


def source_hashes(page: str) -> list[str]:
    """Hash of each embedded figure in page order: the manifest that tells a changed figure from
    Google's re-encoding of an unchanged one."""
    return ["s" + hashlib.sha1(base64.b64decode(m)).hexdigest()[:15]
            for m in re.findall(r'<img src="data:[^;]+;base64,([^"]+)"', page)]


# Drive allows 30 app properties per file and 124 bytes per key plus value (probed 10 Dec 2026: the
# old one-key-per-image manifest broke at 30 images with propertyCountLimitExceeded). So each 60-bit
# hash is written as 10 base64 characters, 11 to a key with no separator: "b2gm0" .. "b2gm28" under a
# "b2gm_n" count, room for 319 images. Two older layouts are still read, and deleted on the next write.
B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
MANIFEST_PER_KEY = 11
MANIFEST_KEYS = 29


def pack_hash(h: str) -> str:
    v = int(h[1:], 16)  # "s" + 15 hex digits = 60 bits = 10 characters of 6 bits
    return "".join(B64[(v >> (6 * (9 - i))) & 63] for i in range(10))


def unpack_hash(c: str) -> str:
    v = 0
    for ch in c:
        v = (v << 6) | B64.index(ch)
    return "s%015x" % v


def read_manifest(doc_id: str) -> list[str] | None:
    props = gws_json("drive", "files", "get", "--params", json.dumps({"fileId": doc_id, "fields": "appProperties"})).get("appProperties", {})
    return parse_manifest(props)


def parse_manifest(props: dict) -> list[str] | None:
    if "b2gm_n" in props:
        n = int(props["b2gm_n"])
        packed = "".join(props.get(f"b2gm{k}", "") for k in range(-(-n // MANIFEST_PER_KEY)))
        hashes = [unpack_hash(packed[i:i + 10]) for i in range(0, len(packed) - 9, 10)]
        return (hashes + [""] * n)[:n]
    if "b2g_imgs_n" in props:  # 10 Dec 2026 layout: 6 comma-joined hashes per key
        n = int(props["b2g_imgs_n"])
        hashes = [h for k in range(-(-n // 6)) for h in props.get(f"b2g_imgs_{k}", "").split(",") if h]
        return (hashes + [""] * n)[:n]
    if "b2g_img_n" in props:  # the first layout, one key per image
        return [props.get(f"b2g_img_{i}", "") for i in range(int(props["b2g_img_n"]))]
    return None


def manifest_props(sources: list[str], old: dict) -> dict:
    if len(sources) > MANIFEST_PER_KEY * MANIFEST_KEYS:
        raise SystemExit(f"bear2gdoc: {len(sources)} figures exceed the {MANIFEST_PER_KEY * MANIFEST_KEYS} the Drive manifest holds")
    props: dict = {k: None for k in old if k.startswith(("b2g_img", "b2gm"))}  # null deletes a key
    props["b2gm_n"] = str(len(sources))
    packed = [pack_hash(h) for h in sources]
    for k in range(0, len(packed), MANIFEST_PER_KEY):
        props[f"b2gm{k // MANIFEST_PER_KEY}"] = "".join(packed[k:k + MANIFEST_PER_KEY])
    return props


def write_manifest(doc_id: str, sources: list[str]) -> None:
    old = gws_json("drive", "files", "get", "--params", json.dumps({"fileId": doc_id, "fields": "appProperties"})).get("appProperties", {})
    gws_json("drive", "files", "update", "--params", json.dumps({"fileId": doc_id, "fields": "id"}),
             body={"appProperties": manifest_props(sources, old)})


def box_pass(doc_id: str) -> None:
    """Give callouts a shaded box and quotes a left bar, which Drive's HTML import cannot carry.
    Each paragraph is recognised by the tint or grey that the import did keep, so the pass is
    idempotent: it runs after every create, rebuild and patch, and clears a box whose paragraph is
    no longer a callout or quote (patch inserts inherit their neighbour's paragraph style).
    A failure only warns: the doc is still correct, just flatter."""
    def rgb(h: str) -> dict:
        return {"color": {"rgbColor": {k: int(h[i:i + 2], 16) / 255 for k, i in (("red", 1), ("green", 3), ("blue", 5))}}}

    def hexof(c: dict | None) -> str:
        v = ((c or {}).get("color") or {}).get("rgbColor")
        return "#%02x%02x%02x" % tuple(round(v.get(k, 0) * 255) for k in ("red", "green", "blue")) if v is not None else ""

    def bar(color: str, width: float, pad: float) -> dict:
        return {"color": rgb(color), "width": {"magnitude": width, "unit": "PT"}, "padding": {"magnitude": pad, "unit": "PT"}, "dashStyle": "SOLID"}

    def left(ps: dict) -> float:
        return min((ps.get(f) or {}).get("magnitude") or 0 for f in ("indentStart", "indentFirstLine"))

    tints = {t: (t, a) for t, a in CALLOUT_COLOR.values()}
    try:
        doc = gws_json("docs", "documents", "get", "--params", json.dumps({"documentId": doc_id}))
        # (element, kind) per body paragraph; kind is a callout tint, "quote", or None
        paras = []
        for e in doc["body"]["content"]:
            p = e.get("paragraph")
            if not p:
                paras.append((None, None))  # a table or break ends a box
                continue
            runs = [x["textRun"].get("textStyle", {}) for x in p["elements"] if "textRun" in x and x["textRun"]["content"].strip()]
            tint = next((hexof(r.get("backgroundColor")) for r in runs if hexof(r.get("backgroundColor")) in tints), None)
            quote = not tint and any(hexof(r.get("foregroundColor")) == QUOTE_FG for r in runs)
            paras.append((e, tint or ("quote" if quote else None)))
        # Docs draws a paragraph's bar and shading from its own indent, so a nested list item would
        # push the box right. Pad each bar by the paragraph's extra indent over the box's shallowest
        # paragraph, so the bar and shading line up and only the text moves in.
        base: dict[int, float] = {}
        k = 0
        while k < len(paras):
            j = k
            while j + 1 < len(paras) and paras[k][1] and paras[j + 1][1] == paras[k][1]:
                j += 1
            if paras[k][1]:
                b = min(left(paras[n][0]["paragraph"]["paragraphStyle"]) for n in range(k, j + 1))
                base.update(dict.fromkeys(range(k, j + 1), b))
            k = j + 1
        reqs = []
        for n, (e, kind) in enumerate(paras):
            if e is None:
                continue
            ps = e["paragraph"]["paragraphStyle"]
            pad = 8 + left(ps) - base.get(n, 0)
            if kind == "quote":
                want = {"borderLeft": bar(QUOTE_BAR, 2.25, pad)}
            elif kind:
                want = {"shading": {"backgroundColor": rgb(kind)}, "borderLeft": bar(tints[kind][1], 3, pad)}
            else:
                want = {}
            has = {k: ps[k] for k in ("shading", "borderLeft")
                   if hexof(ps.get(k, {}).get("backgroundColor" if k == "shading" else "color")) or (ps.get(k, {}).get("width") or {}).get("magnitude")}
            if want or has:
                reqs.append({"updateParagraphStyle": {"range": {"startIndex": e["startIndex"], "endIndex": e["endIndex"]},
                                                      "paragraphStyle": want, "fields": "shading,borderLeft"}})
        if reqs:
            gws_json("docs", "documents", "batchUpdate", "--params", json.dumps({"documentId": doc_id}), body={"requests": reqs})
    except (subprocess.CalledProcessError, KeyError, ValueError) as ex:
        print(f"warning: callout/quote boxes not applied ({ex}); the doc keeps tinted text instead", file=sys.stderr)


def trash(doc_id: str) -> None:
    gws_json("drive", "files", "update", "--params", json.dumps({"fileId": doc_id, "fields": "id"}), body={"trashed": True})


def links_by_label(page: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for href, label in re.findall(r'<a href="#([^"]+)">(.*?)</a>', page, re.S):
        out.setdefault(re.sub(r"<[^>]+>", "", label).strip(), []).append(href)
    return out


def moved_targets(retargets: dict[str, tuple[list[str], list[str]]], page: str) -> set[str]:
    """The hrefs the patch may unlink when it cannot write them: new targets of a retargeted label,
    minus any that an unchanged label also points at, since unlinking works per target and would
    strip that valid link too (a figure bookmark cannot be written back)."""
    stable = {h for label, hs in links_by_label(page).items() if label not in retargets for h in hs}
    for h in sorted({h for _, new in retargets.values() for h in new} & stable):
        print(f"warning: a retargeted link to #{h} may keep its old target; another link to it is kept", file=sys.stderr)
    return {h for _, new in retargets.values() for h in new} - stable


def link_retargets(old_page: str, new_page: str) -> dict[str, tuple[list[str], list[str]]]:
    """In-doc links whose label stayed but whose target changed since the last upload, as
    {label: (old hrefs, new hrefs)}. A link to a heading is rewritten in place by the patch; one to a
    figure caption cannot be written, so the patch unlinks it rather than leave it on the old target."""
    old, new = links_by_label(old_page), links_by_label(new_page)
    # compare each label's targets as a multiset: reordering paragraphs that share a label is not a retarget
    return {label: (sorted(old[label]), sorted(new[label])) for label in new.keys() & old.keys()
            if len(new[label]) == len(old[label]) and sorted(new[label]) != sorted(old[label])}


def cannot_patch(reason: str, comments: list[str]) -> int:
    print(f"cannot patch in place: {reason}", file=sys.stderr)
    print(f"The doc was left unchanged, and its {len(comments)} open comment(s) are still anchored. This is a gap in "
          "gdoc_patch.py, to be fixed there; the next run retries.", file=sys.stderr)
    print("(Manual last resort only: bear2gdoc.py --rebuild replaces the whole body and detaches those comments.)", file=sys.stderr)
    return 3


def patch_in_place(a, page: str, title: str, sources: list[str], comments: list[str], left: list[str]) -> int:
    """Patch the live doc to match a fresh import, rehearsed first on a throwaway copy of it."""
    import gdoc_patch as gp  # beside this script; sys.path[0] is the script's directory

    last = a.out / f"uploaded-{a.doc_id}.html"
    retargets = link_retargets(last.read_text(), page) if last.exists() else {}
    for label, (old, new) in retargets.items():
        print(f"in-doc link {label!r} retargeted {old} -> {new}; patching it in place", file=sys.stderr)
    moved = moved_targets(retargets, page)

    hrefs = re.findall(r'<a href="#([^"]+)"', page)
    targets = {m.group(2): html.unescape(re.sub(r"<[^>]+>", "", m.group(3))).strip()
               for m in re.finditer(r'<h([1-6])[^>]*id="([^"]+)"[^>]*>(.*?)</h\1>', page, re.S)}
    manifest = read_manifest(a.doc_id)
    made = []
    try:
        res = upload(a.out, None, f"SCRATCH bear2gdoc import — {title}")
        if res.returncode:
            return 2
        scratch = json.loads(res.stdout[res.stdout.find("{"):])["id"]
        made.append(scratch)
        for attempt in range(2):  # a collaborator's edit between copy and patch voids the rehearsal: redo it once
            revision = gp.get_doc(a.doc_id)["revisionId"]
            rehearsal = gws_json("drive", "files", "copy", "--params", json.dumps({"fileId": a.doc_id, "fields": "id"}),
                                 body={"name": f"SCRATCH bear2gdoc rehearsal — {title}"})["id"]
            made.append(rehearsal)
            try:
                gp.WARNINGS.clear()
                rep = gp.patch(rehearsal, scratch, hrefs, targets, manifest, sources, moved)
                if rep["problems"]:
                    raise gp.NeedRebuild("rehearsal left differences: " + "; ".join(rep["problems"][:5]))
            except gp.NeedRebuild as e:
                return cannot_patch(str(e), comments)
            gp.WARNINGS.clear()
            try:
                rep = gp.patch(a.doc_id, scratch, hrefs, targets, manifest, sources, moved, required_revision=revision)
                break
            except gp.DocChanged as e:
                print(f"the doc changed during the rehearsal ({e}); nothing written", file=sys.stderr)
                if attempt:
                    print("it changed again; the next run retries", file=sys.stderr)
                    return 2
        print(json.dumps({"patched": rep, "open_comments_kept": len(comments)}, indent=1, ensure_ascii=False))
        box_pass(a.doc_id)
        if rep["problems"]:
            return 1
        write_manifest(a.doc_id, sources)
        last.write_text(page)
        return 1 if left else 0
    finally:
        for d in made:
            trash(d)


if __name__ == "__main__":
    sys.exit(main())
