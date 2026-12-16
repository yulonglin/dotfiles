"""Offline tests for custom_bins/gdoc-tab-sync: Markdown round trip, three-way merge, and edit planning.

The live path (Docs API + Bear) was checked end to end on a Drive copy of a real doc on 16 Dec 2026;
these tests pin the pure parts on a synthetic tab.
"""

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "custom_bins" / "gdoc-tab-sync"
loader = importlib.machinery.SourceFileLoader("gdoc_tab_sync", str(SCRIPT))
spec = importlib.util.spec_from_loader("gdoc_tab_sync", loader)
m = importlib.util.module_from_spec(spec)
sys.modules["gdoc_tab_sync"] = m  # dataclasses look the module up
loader.exec_module(m)

TAB = "t.test"


def para(start, runs, style="NORMAL_TEXT", bullet=None):
    """runs: list of (text, textStyle) or ('@person', None) for a person chip."""
    els, i = [], start
    for text, st in runs:
        if text.startswith("@"):
            els.append({"startIndex": i, "endIndex": i + 1, "person": {"personProperties": {"name": text[1:]}}})
            i += 1
        else:
            els.append({"startIndex": i, "endIndex": i + m.u16(text), "textRun": {"content": text, "textStyle": st or {}}})
            i += m.u16(text)
    if "textRun" in els[-1]:
        els[-1]["textRun"]["content"] += "\n"
        els[-1]["endIndex"] += 1
    else:
        els.append({"startIndex": i, "endIndex": i + 1, "textRun": {"content": "\n", "textStyle": {}}})
    p = {"elements": els, "paragraphStyle": {"namedStyleType": style}}
    if bullet is not None:
        p["bullet"] = {"listId": "L", "nestingLevel": bullet} if bullet else {"listId": "L"}
    return {"startIndex": start, "endIndex": i + 1, "paragraph": p}


def make_tab():
    content, i = [], 1
    for runs, style, bullet in [
        ([("Results", None)], "HEADING_2", None),
        ([("Plain #tag-like *stars* and ", None), ("bold", {"bold": True}), (" and ", None), ("a link", {"link": {"url": "https://x.org"}})], "NORMAL_TEXT", None),
        ([("first bullet", None)], "NORMAL_TEXT", 0),
        ([("second bullet with ", None), ("@Wen", None)], "NORMAL_TEXT", 0),
        ([("closing line", None)], "NORMAL_TEXT", None),
    ]:
        p = para(i, runs, style, bullet)
        content.append(p)
        i = p["endIndex"]
    return {"tabProperties": {"tabId": TAB, "title": "test"},
            "documentTab": {"body": {"content": content}, "lists": {"L": {"listProperties": {"nestingLevels": [{"glyphType": "GLYPH_TYPE_UNSPECIFIED"}]}}}}}


def test_render_round_trips_to_doc_text():
    units = m.render_tab(make_tab())
    assert [u.md for u in units] == [
        "## Results",
        "Plain \\#tag-like \\*stars\\* and **bold** and [a link](https://x.org)",
        "- first bullet",
        "- second bullet with ⟦@Wen⟧",
        "closing line",
    ]
    for u in units:
        pre, rest = m.split_prefix(u.md)
        plain, _ = m.parse_inline(rest)
        assert plain == u.paras[0].plain
        assert pre == m.para_prefix(u.paras[0])


def test_no_edits_plan_nothing():
    units = m.render_tab(make_tab())
    lines = m.lines_of(units)
    hunks, expected = m.merge(lines, lines, lines)
    assert hunks == [] and expected == lines
    assert m.plan(units, hunks, TAB) == []


def test_word_edit_is_a_minimal_text_replace_with_tab_id():
    units = m.render_tab(make_tab())
    lines = m.lines_of(units)
    local = list(lines)
    local[4] = "closing sentence"
    hunks, expected = m.merge(lines, lines, local)
    reqs = m.plan(units, hunks, TAB)
    kinds = [next(iter(r)) for r in reqs]
    assert "deleteContentRange" in kinds and "insertText" in kinds
    assert all(r[k].get("range", r[k].get("location", {})).get("tabId") == TAB for r in reqs for k in r)
    ins = next(r["insertText"] for r in reqs if "insertText" in r)
    assert ins["text"] == "sentenc"  # only the changed span ("lin" -> "sentenc"; the shared "e" stays)
    assert not any("updateParagraphStyle" in r for r in reqs)


def test_bold_added_in_bear_becomes_a_style_update_only():
    units = m.render_tab(make_tab())
    lines = m.lines_of(units)
    local = list(lines)
    local[2] = "- **first** bullet"
    reqs = m.plan(units, m.merge(lines, lines, local)[0], TAB)
    assert [next(iter(r)) for r in reqs] == ["updateTextStyle"]
    assert reqs[0]["updateTextStyle"]["textStyle"]["bold"] is True


def test_inserted_bullet_after_bullet_keeps_list():
    units = m.render_tab(make_tab())
    lines = m.lines_of(units)
    local = lines[:3] + ["- new bullet"] + lines[3:]
    reqs = m.plan(units, m.merge(lines, lines, local)[0], TAB)
    assert reqs[0]["insertText"]["text"] == "\nnew bullet"
    assert not any("createParagraphBullets" in r or "deleteParagraphBullets" in r for r in reqs)


def test_edit_touching_a_person_chip_is_held():
    units = m.render_tab(make_tab())
    lines = m.lines_of(units)
    local = list(lines)
    local[3] = "- second bullet with ⟦@Someone⟧"
    with pytest.raises(m.Hold):
        m.plan(units, m.merge(lines, lines, local)[0], TAB)


def test_deleting_the_last_paragraph_takes_the_preceding_newline():
    units = m.render_tab(make_tab())
    lines = m.lines_of(units)
    reqs = m.plan(units, m.merge(lines, lines, lines[:4])[0], TAB)
    last = units[4].paras[0]
    assert reqs == [{"deleteContentRange": {"range": {"startIndex": last.start - 1, "endIndex": last.end - 1, "tabId": TAB}}}]


def test_merge_disjoint_edits_and_hold_on_overlap():
    base = ["a", "b", "c", "d", "e"]
    remote = ["a", "B", "c", "d", "e"]
    local = ["a", "b", "c", "d", "E"]
    hunks, expected = m.merge(base, remote, local)
    assert expected == ["a", "B", "c", "d", "E"] and hunks == [(4, 5, ["E"])]
    with pytest.raises(m.Hold):
        m.merge(base, remote, ["a", "b2", "c", "d", "e"])
    with pytest.raises(m.Hold):  # neighbouring lines count as a clash
        m.merge(base, remote, ["a", "b", "C", "d", "e"])


def test_empty_bullet_prefix_survives_rstrip():
    assert m.split_prefix("1.") == ("1. ", "")
    assert m.split_prefix("##") == ("## ", "")
    assert m.split_prefix("1.000") == ("", "1.000")


# ---- regressions from the 16 Dec 2026 review


def test_url_with_parentheses_parses_whole():
    plain, attrs = m.parse_inline("[Foo](https://en.wikipedia.org/wiki/Foo_(bar)) after")
    assert plain == "Foo after"
    assert attrs[0][3] == "https://en.wikipedia.org/wiki/Foo_(bar)"


def test_unclosed_markers_stay_literal():
    assert m.parse_inline("5 * 3 = 15")[0] == "5 * 3 = 15"
    assert m.parse_inline("see [1] and [docs](https://x.org)")[0] == "see [1] and docs"
    assert m.parse_inline("snake_case")[0] == "snake_case"


def test_shortened_paragraph_restyle_stays_in_its_paragraph():
    units = m.render_tab(make_tab())
    lines = m.lines_of(units)
    local = list(lines)
    local[4] = "# c"
    reqs = m.plan(units, m.merge(lines, lines, local)[0], TAB)
    p = units[4].paras[0]
    style = next(r["updateParagraphStyle"] for r in reqs if "updateParagraphStyle" in r)
    assert style["range"]["startIndex"] == p.start and style["range"]["endIndex"] == p.start + 1


def test_unequal_hunk_pairs_by_similarity_not_position():
    assert m.pair_lines(["# Alpha", "Beta gamma delta"], ["Inserted", "# Alpha2", "Beta gamma delta!"]) == [(0, 1), (1, 2)]


def test_numbered_vs_bulleted_change_holds():
    units = m.render_tab(make_tab())
    lines = m.lines_of(units)
    local = list(lines)
    local[2] = "1. first bullet"
    with pytest.raises(m.Hold):
        m.plan(units, m.merge(lines, lines, local)[0], TAB)


def test_canon_ignores_markdown_spelling():
    assert m.canon(["2. two", "a \\[1\\] b"]) == m.canon(["1. two", "a [1] b"])
    assert m.canon(["a *b*"]) != m.canon(["a b"])
