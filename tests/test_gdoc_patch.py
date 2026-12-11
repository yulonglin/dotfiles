"""The Bear -> Google Doc patcher must express every ordinary note edit as an in-place patch.

A full rebuild detaches collaborators' comments, so the scheduled sync never rebuilds (Yulong,
9 Dec 2026). These tests pin the cases that used to stop with "rerun with --rebuild": a table
added, removed or reshaped, a table inserted between two tables, and an in-doc link whose label
stayed while its target changed. Docs JSON is built by hand with the index layout measured on a
real doc (9 Dec 2026): a table at s has its first row at s+1, first cell at s+2, cell text at s+3,
and ends one past its last cell's text.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "claude" / "skills" / "bear" / "scripts"


def _load(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    loader.exec_module(mod)
    return mod


gp = _load("gdoc_patch", SCRIPTS / "gdoc_patch.py")


# ---------------------------------------------------------------- a tiny Docs JSON builder

def _para(text: str, start: int, heading_id: str | None = None, link: dict | None = None) -> dict:
    content = text + "\n"
    style = {"namedStyleType": "HEADING_2" if heading_id else "NORMAL_TEXT"}
    if heading_id:
        style["headingId"] = heading_id
    ts = {"link": link} if link else {}
    return {"startIndex": start, "endIndex": start + len(content),
            "paragraph": {"elements": [{"startIndex": start, "endIndex": start + len(content),
                                        "textRun": {"content": content, "textStyle": ts}}],
                          "paragraphStyle": style}}


def _table(rows: list[list[str]], start: int, header: bool = False) -> dict:
    pos = start + 1
    trows = []
    for r, row in enumerate(rows):
        rstart, pos = pos, pos + 1
        cells = []
        for text in row:
            cstart, pos = pos, pos + 1
            p = _para(text, pos)
            pos = p["endIndex"]
            cells.append({"startIndex": cstart, "endIndex": pos, "content": [p], "tableCellStyle": {}})
        trows.append({"startIndex": rstart, "endIndex": pos, "tableCells": cells,
                      "tableRowStyle": {"tableHeader": True} if header and r == 0 else {}})
    return {"startIndex": start, "endIndex": pos + 1,
            "table": {"rows": len(rows), "columns": len(rows[0]), "tableRows": trows, "tableStyle": {}}}


def build(items: list) -> dict:
    """items: a str is a paragraph, a list of lists of str is a table."""
    content, pos = [], 1
    for it in items:
        e = _para(it, pos) if isinstance(it, str) else _table(it, pos)
        content.append(e)
        pos = e["endIndex"]
    return {"body": {"content": content}, "lists": {}, "inlineObjects": {}, "revisionId": "r1"}


def flat(doc: dict) -> list:
    return gp.flatten(doc["body"]["content"], {})


@pytest.fixture(autouse=True)
def _clear_warnings():
    gp.WARNINGS.clear()
    yield
    gp.WARNINGS.clear()


# ---------------------------------------------------------------- tables

def test_unchanged_tables_need_no_structure_requests():
    doc = build(["Title", [["a", "b"]], "End"])
    assert gp.plan_structure(flat(doc), flat(build(["Title", [["a", "b"]], "End"]))) == []


def test_changed_cell_text_is_left_to_the_cell_pass():
    live, new = build(["Title", [["a", "b"]], "End"]), build(["Title", [["a", "B!"]], "End"])
    assert gp.plan_structure(flat(live), flat(new)) == []


def test_added_table_is_inserted_empty_at_the_end_of_the_paragraph_before_it():
    live = build(["Title", "Intro", "Outro"])
    new = build(["Title", "Intro", [["a", "b"], ["c", "d"]], "Outro"])
    intro = live["body"]["content"][1]
    assert gp.plan_structure(flat(live), flat(new)) == [
        {"insertTable": {"rows": 2, "columns": 2, "location": {"index": intro["endIndex"] - 1}}}]


def test_removed_table_is_deleted_whole():
    live = build(["Title", "Intro", [["a", "b"]], "Outro"])
    t = live["body"]["content"][2]
    assert gp.plan_structure(flat(live), flat(build(["Title", "Intro", "Outro"]))) == [
        {"deleteContentRange": {"range": {"startIndex": t["startIndex"], "endIndex": t["endIndex"]}}}]


def test_table_inserted_between_two_tables_anchors_on_the_paragraph_between_them():
    # Docs keeps an empty paragraph between adjacent tables (probed 9 Dec 2026)
    live = build(["Title", [["a"]], "", [["b"]], "End"])
    new = build(["Title", [["a"]], "", [["c", "c2"]], "", [["b"]], "End"])
    between = live["body"]["content"][2]
    assert gp.plan_structure(flat(live), flat(new)) == [
        {"insertTable": {"rows": 1, "columns": 2, "location": {"index": between["endIndex"] - 1}}}]


def test_added_row_inserts_one_row_and_keeps_the_others():
    live = build(["Title", [["h", "h2"], ["a", "1"], ["c", "3"]], "End"])
    new = build(["Title", [["h", "h2"], ["a", "1"], ["b", "2"], ["c", "3"]], "End"])
    t = live["body"]["content"][1]["startIndex"]
    assert gp.plan_structure(flat(live), flat(new)) == [
        {"insertTableRow": {"tableCellLocation": {"tableStartLocation": {"index": t}, "rowIndex": 1, "columnIndex": 0},
                            "insertBelow": True}}]


def test_row_ops_run_bottom_up_so_each_row_index_means_the_original_row():
    live = build(["Title", [["A"], ["B"], ["C"]], "End"])
    new = build(["Title", [["X"], ["A"], ["C"]], "End"])
    t = live["body"]["content"][1]["startIndex"]
    def loc(r):
        return {"tableStartLocation": {"index": t}, "rowIndex": r, "columnIndex": 0}

    assert gp.plan_structure(flat(live), flat(new)) == [
        {"deleteTableRow": {"tableCellLocation": loc(1)}},
        {"insertTableRow": {"tableCellLocation": loc(0), "insertBelow": False}}]


def test_appended_column_inserts_one_column_and_keeps_the_others():
    live = build(["Title", [["Task", "Status"], ["a", "done"]], "End"])
    new = build(["Title", [["Task", "Status", "Owner"], ["a", "done", "Wen"]], "End"])
    t = live["body"]["content"][1]["startIndex"]
    assert gp.plan_structure(flat(live), flat(new)) == [
        {"insertTableColumn": {"tableCellLocation": {"tableStartLocation": {"index": t}, "rowIndex": 0, "columnIndex": 1},
                               "insertRight": True}}]
    assert gp.WARNINGS == []


def test_removed_middle_column_is_deleted_alone():
    live = build(["Title", [["A", "B", "C"], ["1", "2", "3"]], "End"])
    new = build(["Title", [["A", "C"], ["1", "3"]], "End"])
    t = live["body"]["content"][1]["startIndex"]
    assert gp.plan_structure(flat(live), flat(new)) == [
        {"deleteTableColumn": {"tableCellLocation": {"tableStartLocation": {"index": t}, "rowIndex": 0, "columnIndex": 1}}}]


def test_changed_rows_and_columns_take_rows_first_and_never_replace_the_table():
    # rows are aligned on the columns both versions have; patch() runs the pass again for columns
    live = build(["Title", "Intro", [["a", "b"]], "End"])
    new = build(["Title", "Intro", [["a", "b", "c"], ["d", "e", "f"]], "End"])
    t = live["body"]["content"][2]["startIndex"]
    assert gp.plan_structure(flat(live), flat(new)) == [
        {"insertTableRow": {"tableCellLocation": {"tableStartLocation": {"index": t}, "rowIndex": 0, "columnIndex": 0},
                            "insertBelow": True}}]
    after_rows = build(["Title", "Intro", [["a", "b"], ["", ""]], "End"])
    assert [next(iter(r)) for r in gp.plan_structure(flat(after_rows), flat(new))] == ["insertTableColumn"]


def test_column_change_in_a_table_with_merged_cells_is_refused_not_crashed():
    live = build(["Title", [["a", "b"], ["c", "d"]], "End"])
    new = build(["Title", [["a", "b", "x"], ["c", "d", "y"]], "End"])
    li = flat(live)
    li[1].cells[0] = li[1].cells[0][:1]  # a header row with one merged cell spanning both columns
    with pytest.raises(gp.NeedRebuild):
        gp.plan_structure(li, flat(new))


def test_table_added_after_a_paragraph_that_also_changed_goes_before_it():
    live = build(["Title", [["a"]], "Signed by Jo"])
    new = build(["Title", [["a"]], "", [["b"]], "Signed by Jo!"])
    signed = live["body"]["content"][2]
    assert gp.plan_structure(flat(live), flat(new)) == [
        {"insertTable": {"rows": 1, "columns": 1, "location": {"index": signed["startIndex"]}}}]


def test_table_added_right_after_a_table_goes_before_the_next_paragraph_not_after_it():
    # inserting at the end of "Signed" would leave it above the new table, so the text pass would
    # rewrite it and detach a comment on it; at its start, "Signed" stays where it is
    live = build(["Title", [["a"]], "Signed"])
    new = build(["Title", [["a"]], "", [["b"]], "Signed"])
    signed = live["body"]["content"][2]
    assert gp.plan_structure(flat(live), flat(new)) == [
        {"insertTable": {"rows": 1, "columns": 1, "location": {"index": signed["startIndex"]}}}]


def test_two_new_tables_at_one_anchor_are_inserted_later_one_first():
    live = build(["Title", "Intro", "End"])
    new = build(["Title", "Intro", [["a"]], "", [["b", "b2"]], "End"])
    reqs = gp.plan_structure(flat(live), flat(new))
    # same index, applied back to front: the later table first, so the earlier one lands above it
    assert [r["insertTable"]["columns"] for r in reqs] == [2, 1]


def test_paragraph_inserted_between_two_tables_is_a_text_edit():
    live = build(["Title", [["a"]], "", [["b"]], "End"])
    new = build(["Title", [["a"]], "New text", [["b"]], "End"])
    plans = gp.plan_text(flat(live), flat(new), gp.Links([], [], {}), new)
    reqs = [r for _, rs in plans for r in rs]
    empty = live["body"]["content"][2]["startIndex"]
    assert {"insertText": {"location": {"index": empty}, "text": "New text"}} in reqs


# ---------------------------------------------------------------- table styles

def _styled(bg: bool, header: bool) -> dict:
    doc = build(["Title", [["h"], ["a"]], "End"])
    t = doc["body"]["content"][1]["table"]
    if bg:
        t["tableRows"][0]["tableCells"][0]["tableCellStyle"]["backgroundColor"] = {"color": {"rgbColor": {"red": 0.9098039}}}
    if header:
        t["tableRows"][0]["tableRowStyle"] = {"tableHeader": True}
    return doc


def test_table_styles_are_copied_where_they_differ():
    reqs = gp.table_style_requests(_styled(False, False), _styled(True, True))
    kinds = sorted(next(iter(r)) for r in reqs)
    assert kinds == ["pinTableHeaderRows", "updateTableCellStyle"]
    cell = next(r["updateTableCellStyle"] for r in reqs if "updateTableCellStyle" in r)
    assert cell["tableRange"]["tableCellLocation"]["rowIndex"] == 0
    assert cell["tableCellStyle"]["backgroundColor"]["color"]["rgbColor"]["red"] == pytest.approx(0.9098039)


def test_equal_table_styles_need_nothing_even_when_spelled_differently():
    a, b = _styled(True, True), _styled(True, True)
    cell = b["body"]["content"][1]["table"]["tableRows"][1]["tableCells"][0]["tableCellStyle"]
    cell["paddingTop"] = {"unit": "PT"}  # how the API reads back a zero
    cell["backgroundColor"] = {}
    cell["contentAlignment"] = "TOP"  # an import spells out the default; an API write reads back without it
    assert gp.table_style_requests(a, b) == []
    assert gp.table_style_diffs(a, b) == []


def test_black_shading_is_not_mistaken_for_no_shading():
    a, b = _styled(False, False), _styled(False, False)
    b["body"]["content"][1]["table"]["tableRows"][1]["tableCells"][0]["tableCellStyle"]["backgroundColor"] = {"color": {"rgbColor": {}}}
    assert [d[0] for d in gp.table_style_diffs(a, b)] == ["cell"]


# ---------------------------------------------------------------- writes

def test_large_batches_are_split_and_each_chunk_requires_the_revision_the_last_left(monkeypatch):
    sent = []

    def gws(*a, body=None):
        sent.append(body)
        return {"writeControl": {"requiredRevisionId": f"rev{len(sent) + 1}"}}

    monkeypatch.setattr(gp, "gws", gws)
    monkeypatch.setattr(gp, "CHUNK_BYTES", 200)
    reqs = [{"insertText": {"location": {"index": i}, "text": "x" * 50}} for i in range(10, 0, -1)]
    gp.batch("DOC", reqs, "rev1")
    assert len(sent) > 1
    assert [r for b in sent for r in b["requests"]] == reqs  # same order, nothing lost
    assert [b["writeControl"]["requiredRevisionId"] for b in sent] == [f"rev{n + 1}" for n in range(len(sent))]


def test_patch_writes_nothing_when_the_live_doc_moved_past_the_rehearsal(monkeypatch):
    docs = {"LIVE": build(["Title", "Body"]), "SCRATCH": build(["Title", [["new"]], "Body"])}
    docs["LIVE"]["revisionId"] = "rev2"
    monkeypatch.setattr(gp, "get_doc", lambda d: docs[d])
    monkeypatch.setattr(gp, "batch", lambda *a, **kw: pytest.fail("wrote to a doc the rehearsal did not cover"))
    with pytest.raises(gp.DocChanged):
        gp.patch("LIVE", "SCRATCH", [], {}, None, None, required_revision="rev1")


# ---------------------------------------------------------------- in-doc links

def _links(targets: dict[str, str], live_headings: list[tuple[str, str]], scratch: dict[str, str], moved=()):
    links = gp.Links([], [], targets, set(moved))
    links.scratch = scratch  # scratch bookmark id -> href
    doc = build([])
    pos = 1
    for text, hid in live_headings:
        p = _para(text, pos, heading_id=hid)
        doc["body"]["content"].append(p)
        pos = p["endIndex"]
    links.learn_live(flat(doc))
    return links


def test_renamed_heading_keeps_a_link_already_on_its_heading_id():
    # the 9 Dec block: "4.1" heading retitled, so its slug changed, but the link targets the same heading
    links = _links({"h-4-1-new-title": "4.1 New title"}, [("4.1 New title", "h.abc")], {"bm1": "h-4-1-new-title"},
                   moved={"h-4-1-new-title"})
    assert links.same({"headingId": "h.abc"}, {"bookmarkId": "bm1"}) is True


def test_link_on_an_old_bookmark_or_another_heading_is_rewritten_to_the_heading_id():
    links = _links({"h-b": "B"}, [("A", "h.a"), ("B", "h.b")], {"bm1": "h-b"})
    assert links.same({"bookmarkId": "kix.old"}, {"bookmarkId": "bm1"}) is False
    assert links.same({"headingId": "h.a"}, {"bookmarkId": "bm1"}) is False
    assert links.live_link({"bookmarkId": "bm1"}) == {"headingId": "h.b"}


def test_retargeted_figure_link_is_unlinked_not_left_on_the_old_figure():
    links = _links({}, [], {"bm1": "fig-4"}, moved={"fig-4"})
    assert links.same({"bookmarkId": "kix.fig3"}, {"bookmarkId": "bm1"}) is False
    assert links.live_link({"bookmarkId": "bm1"}) is None  # so the style pass writes no link


def test_unknown_figure_link_that_did_not_move_is_left_alone():
    links = _links({}, [], {"bm1": "fig-4"})
    assert links.same({"bookmarkId": "kix.fig4"}, {"bookmarkId": "bm1"}) is None


def test_learn_live_forgets_a_heading_renamed_by_the_patch():
    links = _links({}, [("Old", "h.1")], {})
    links.learn_live(flat({"body": {"content": [_para("New", 1, heading_id="h.1")]}}))
    assert links.live_heading == {"new": "h.1"}


# ---------------------------------------------------------------- bear2gdoc: always patch

b2g = pytest.importorskip("markdown") and _load("bear2gdoc_cli", SCRIPTS / "bear2gdoc.py")


def _run_main(monkeypatch, tmp_path, argv: list[str], comments: list[str]):
    calls = []
    monkeypatch.setattr(b2g, "run", lambda cmd, **kw: type("R", (), {"stdout": "# Note\n\nBody text.\n"})())
    monkeypatch.setattr(b2g, "open_comments", lambda doc_id: comments)
    monkeypatch.setattr(b2g, "patch_in_place", lambda *a, **kw: calls.append("patch") or 0)

    def upload(*a, **kw):
        calls.append("rebuild")
        return type("R", (), {"returncode": 0, "stdout": "{}"})()

    monkeypatch.setattr(b2g, "upload", upload)
    monkeypatch.setattr(b2g, "box_pass", lambda doc_id: None)
    monkeypatch.setattr(b2g, "write_manifest", lambda doc_id, s: None)
    # --no-llm-clean: the LLM clean-up would fetch an API key and call the API (tests/test_bear2gdoc_llm_clean.py covers it)
    monkeypatch.setattr(sys, "argv", ["bear2gdoc.py", "NOTE", "--out", str(tmp_path), "--doc-id", "DOC", "--no-llm-clean", *argv])
    assert b2g.main() == 0
    return calls


@pytest.mark.parametrize("comments", [[], ["Wen on 'Judge': 'is this the ground truth judge?'"]])
def test_doc_update_patches_by_default_with_or_without_comments(monkeypatch, tmp_path, comments):
    assert _run_main(monkeypatch, tmp_path, [], comments) == ["patch"]


def test_only_explicit_rebuild_replaces_the_body(monkeypatch, tmp_path):
    assert _run_main(monkeypatch, tmp_path, ["--rebuild"], []) == ["rebuild"]


def test_link_retargets_reports_old_and_new_targets():
    old = '<p><a href="#h-4-1-old">Section 4.1</a> and <a href="#fig-2">Figure 2</a></p>'
    new = '<p><a href="#h-4-1-new">Section 4.1</a> and <a href="#fig-2">Figure 2</a></p>'
    assert b2g.link_retargets(old, new) == {"Section 4.1": (["h-4-1-old"], ["h-4-1-new"])}


def test_a_retargeted_link_never_unlinks_a_target_an_unchanged_label_still_uses(capsys):
    page = '<p><a href="#fig-2">details</a> and <a href="#fig-2">Figure 2</a> and <a href="#fig-5">more</a></p>'
    retargets = {"details": (["fig-1"], ["fig-2"]), "more": (["fig-4"], ["fig-5"])}
    assert b2g.moved_targets(retargets, page) == {"fig-5"}
    assert "fig-2" in capsys.readouterr().err
