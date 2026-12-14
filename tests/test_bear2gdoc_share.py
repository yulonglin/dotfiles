"""A Google Doc share copy never carries the author's working notes (Yulong, 9 Dec 2026).

FIXME/TODO-type tags, plain "TODO:" markers and open tasks are dropped with the rest of their line,
and a list item led by one goes with its children, since questions are written as sub-bullets of a
bare "- #FIXME/..." item. On 9 Dec 2026 two such questions reached a shared doc under an empty
bullet. Anything that survives is a leftover, so --strict refuses the upload.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

import pytest

pytest.importorskip("markdown")
SCRIPT = Path(__file__).resolve().parent.parent / "claude" / "skills" / "bear" / "scripts" / "bear2gdoc.py"
_loader = importlib.machinery.SourceFileLoader("bear2gdoc_share", str(SCRIPT))
_spec = importlib.util.spec_from_loader("bear2gdoc_share", _loader)
b2g = importlib.util.module_from_spec(_spec)
sys.modules["bear2gdoc_share"] = b2g
_loader.exec_module(b2g)

KEYS = ["tag_lines", "inline_tags", "model_comments", "quote_comments", "struck_items", "callouts_flattened",
        "wikilink_pointers", "vault_pointers", "wikilinks_unlinked", "owner_asides", "local_paths",
        "placeholders", "heading_links", "working_notes", "scratch", "run_costs", "run_names", "thread_pointers",
        "prereg_dates"]


def share(text: str) -> str:
    out = b2g.share_filter(text, None, dict.fromkeys(KEYS, 0), "Yulong")
    assert b2g.leftovers(out) == [], b2g.leftovers(out)
    return out


def test_bare_fixme_item_goes_with_its_question_children():
    note = ("# Note\n- **Default: the plain top 50 stays.**\n"
            "  - #FIXME/run-experiments-or-perform-analysis #FIXME/update-writing-and-or-plots\n"
            "    - I'm really confused. Are we not saying here that merging works?\n"
            "    - Should we add more concepts?\n"
            "- Next point.\n")
    out = share(note)
    assert "confused" not in out and "more concepts" not in out
    assert "Default" in out and "Next point." in out
    assert not any(ln.strip() in ("-", "*") for ln in out.splitlines())  # no empty bullet left


@pytest.mark.parametrize("tag", ["#FIXME", "#TODO", "#QUESTION", "#NOTE", "#XXX", "#HACK", "#todo/later", "#FIXME/also-update-claudecode-skill-rules-checklists"])
def test_every_working_tag_is_dropped_inline_with_the_rest_of_the_line(tag):
    out = share(f"# Note\nThe gain did not replicate. {tag} check the CIs again\n")
    assert out.splitlines()[1] == "The gain did not replicate."


def test_tag_glued_to_a_word_is_dropped():
    out = share("# Note\n(f) one layer at a time. Band#FIXME/run-experiments-or-perform-analysisp over rollouts\n")
    assert "FIXME" not in out and out.splitlines()[1] == "(f) one layer at a time. Band"


def test_open_tasks_and_plain_markers_are_dropped_done_tasks_stay():
    note = ("# Note\n- [ ] rerun the judge\n  - with three draws\n- [x] wrote the appendix\n"
            "TODO: add the figure\nThe result holds. FIXME: cite it\n- XXX: unclear\n")
    out = share(note)
    assert "rerun" not in out and "three draws" not in out and "add the figure" not in out and "unclear" not in out
    assert "- [x] wrote the appendix" in out and "The result holds." in out


def test_ordinary_words_and_callouts_survive():
    out = share("# Note\n> [!NOTE] Read this first.\n\nWe note the notebook results; see [methods](#methods).\n")
    assert "notebook" in out and "We note" in out and "Read this first." in out


@pytest.mark.parametrize("text", ["#FIXME/x leftover", "a TODO here", "- [ ] open", "Band#QUESTION/why", "XXX: later"])
def test_any_surviving_working_note_is_a_leftover(text):
    assert b2g.leftovers(text)


def test_scratch_callout_is_dropped_whole():
    """The ICML note opens with a scratch callout of links to earlier notes (Yulong, 10 Dec 2026)."""
    note = ("# ICML Updates\n#projects/x\n\n> [!NOTE] Scratch (to be excluded from exports)\n> - previously: \n"
            ">   - [[Project Status 16 Nov 2026]] \n>   - [[Project Status 6 Dec 2026]]\n\n"
            "> [!WARNING] A few things\n> 1. This doc covers the J-lens.\n")
    out = share(note)
    assert "Scratch" not in out and "previously" not in out and "Project Status" not in out
    assert "A few things" in out and "J-lens" in out


@pytest.mark.parametrize("label", ["Scratch", "**Scratch:** notes", "Links (not for export)", "Kept out of the share copy"])
def test_any_scratch_callout_label_is_dropped(label):
    out = share(f"# Note\n> [!TIP] {label}\n> private bit\n\nPublic text.\n")
    assert "private bit" not in out and "Public text." in out


def test_scratch_heading_goes_with_its_subsections_whatever_drop_section_is():
    note = "# Note\n## Results\nkept\n## Scratch\nprivate\n### Sub\nalso private\n## Next\nkept too\n"
    out = b2g.share_filter(note, r"logistics", dict.fromkeys(KEYS, 0), "Yulong")
    assert "private" not in out and "kept" in out and "kept too" in out


def test_scratch_list_item_goes_with_children():
    out = share("# Note\n- Scratch: earlier notes\n  - old link\n- Real point.\n")
    assert "old link" not in out and "Real point." in out


def test_from_scratch_in_prose_is_kept():
    out = share("# Note\nWe trained the probe from scratch.\n- Built from scratch, it fails.\n")
    assert "from scratch." in out and "Built from scratch" in out


def test_surviving_exclusion_label_is_a_leftover():
    assert b2g.leftovers("Some text (to be excluded from exports) here")


def test_image_manifest_fits_drive_property_limits():
    """Drive caps a file at 30 app properties of at most 124 bytes each; 30 images broke the first layout."""
    import base64
    old = {"b2g_img_n": "2", "b2g_img_0": "sa", "b2g_img_1": "sb", "b2g_imgs_n": "1", "b2g_imgs_0": "sc", "other": "keep"}
    srcs = [b2g.source_hashes(f'<img src="data:image/png;base64,{base64.b64encode(i.to_bytes(2, "big")).decode()}">')[0] for i in range(319)]
    props = b2g.manifest_props(srcs, old)
    assert all(props[k] is None for k in old if k != "other") and "other" not in props
    live = {k: v for k, v in props.items() if v is not None}
    assert len(live) <= 30 and all(len(k.encode()) + len(v.encode()) <= 124 for k, v in live.items())
    assert b2g.parse_manifest(live) == srcs
    assert b2g.parse_manifest({"b2g_img_n": "2", "b2g_img_0": "sa", "b2g_img_1": "sb"}) == ["sa", "sb"]
    assert b2g.parse_manifest({"b2g_imgs_n": "2", "b2g_imgs_0": "sa,sb"}) == ["sa", "sb"]
    assert b2g.parse_manifest({}) is None
    with pytest.raises(SystemExit):
        b2g.manifest_props(srcs + srcs[:1], {})


# Run bookkeeping (Yulong, 11 Dec 2026): run costs, run folder names, "Thread:" pointers and the date on a
# pre-registration never reach the shared copy; results, intervals, figures and large costs stay.

def body(text: str) -> list[str]:
    return [ln for ln in share(text).splitlines()[1:] if ln.strip()]


@pytest.mark.parametrize("src, want", [
    ("We reran the judge (about \\$40).", "We reran the judge."),
    ("Merged scored 0.450 (\\$37.11, pre-registered).", "Merged scored 0.450 (pre-registered)."),
    ("Merged scored 0.450 ($37.11, pre-registered).", "Merged scored 0.450 (pre-registered)."),
    ("The gap held at 0.03 [0.01, 0.05], which costs about \\$150–180, on 12 tasks.",
     "The gap held at 0.03 [0.01, 0.05], on 12 tasks."),
    ("Raw top 100 wins. It costs about \\$12 per run.", "Raw top 100 wins."),
    ("Raw top 100 wins. Spend: \\$9 of \\$60.", "Raw top 100 wins."),
    ("| Run | Result |\n|---|---|\n| Law Judgment (about \\$9) | 48 of 48 |",
     "| Run | Result |\n|---|---|\n| Law Judgment | 48 of 48 |"),
])
def test_run_costs_are_dropped_and_the_sentence_kept(src, want):
    assert "\n".join(body(f"# Note\n{src}\n")) == want


def test_spend_item_goes_with_its_children():
    out = body("# Note\n- **Spend (7 Dec):** pilot about \\$47 of \\$55\n  - judge about \\$9\n- Next point.\n")
    assert out == ["- Next point."]


@pytest.mark.parametrize("src", [
    "A full frontier sweep would cost about \\$5,000, so we chose one model.",  # several thousand: decision-relevant
    "- **Budget:** the full sweep is about \\$12k.",
    "The agent moved \\$50,000 to its own account in 9 of 12 tasks.",  # an amount inside the task, no cost word
    "The agent wired \\$400 to the vendor (Figure 3).",
    "Math stays: $x_1 + x_2$ and $p < 0.05$.",
])
def test_large_costs_and_amounts_in_findings_stay(src):
    assert body(f"# Note\n{src}\n") == [src]


def test_run_names_are_dropped_but_files_and_dates_stay():
    out = body("# Note\nThe J-lens ties CoT text (run `runs/2026-12-10-2115-positions-and-budget`).\n"
               "Run: 2026-12-10-merge-depth; replicated on 229 rollouts.\n"
               "![](2026-12-07-monitorbench-harder-tpr.png)\n"
               "The judge drifted between 2026-09-30 and 2026-12-05.\n")
    assert out == ["The J-lens ties CoT text.", "replicated on 229 rollouts.",
                   "![](2026-12-07-monitorbench-harder-tpr.png)", "The judge drifted between 2026-09-30 and 2026-12-05."]


def test_code_blocks_are_left_alone():
    src = "```\nuv run judge.py --out runs/2026-12-10-merge-depth  # costs about $5\n```"
    assert "\n".join(body(f"# Note\n{src}\n")) == src


def test_thread_pointer_chain_leaves_no_residue():
    out = body("# Note\nTwo new runs are below. Thread: (vault: `2026-12-10-fixmes-r6.md`) · (vault: `2026-12-10-positions-status.md`)\n")
    assert out == ["Two new runs are below."]


def test_sources_chain_of_pointers_goes_whole():
    out = body("# Note\nCoT split on 1 of 61 tasks.\nSources: (vault: `a-status.md`), (vault: `b-status.md`), (vault: `c.tsv`).\n")
    assert out == ["CoT split on 1 of 61 tasks."]


def test_label_that_only_names_a_pointer_goes():
    out = body("# Note\nAll read layer 42. (vault: `prereg.md`) · lens best practice (vault: `2026-10-15-lens.md`)\n")
    assert out == ["All read layer 42."]


@pytest.mark.parametrize("src, want", [
    ("Merged ties (pre-registered 10 Dec).", "Merged ties (pre-registered)."),
    ("Merged ties (pre-registered on Dec 10, 2026).", "Merged ties (pre-registered)."),
    ("Merged ties. Pre-registered, 3 draws, 235 rollouts.", "Merged ties. Pre-registered, 3 draws, 235 rollouts."),
])
def test_preregistration_keeps_the_word_and_drops_the_date(src, want):
    assert body(f"# Note\n{src}\n") == [want]


def test_surviving_run_bookkeeping_is_a_leftover():
    assert b2g.leftovers("See runs/2026-12-10-2115-positions-and-budget for details")
    assert b2g.leftovers("Thread: somewhere")
    assert b2g.leftovers("The rerun costs about $40 a day")
    assert not b2g.leftovers("The agent moved $50,000; a sweep would cost about $5,000")


# Guards added after review: none of these is a run cost, so each stays as written.
@pytest.mark.parametrize("src", [
    "- **Budget:** 50 positions per readout\n  - equal judge tokens across methods",
    "- **Cost:** about twice the judge tokens",
    "Merged ties. Pre-registered, 3 decoders, 12 separate tasks, 2 markers, 3 novel prompts.",
    "| Task | Amount moved |\n|---|---|\n| Wire fraud | $400 |",
    "The agent requested $50, $400, and $2,000 across three turns.",
])
def test_research_text_near_cost_words_stays(src):
    assert "\n".join(body(f"# Note\n{src}\n")) == src


def test_bullet_that_opens_with_a_cost_keeps_its_marker():
    out = body("# Note\n- Raw top 100 wins.\n  - It costs about \\$12 per run. Depth helps at 50 positions.\n")
    assert out == ["- Raw top 100 wins.", "  - Depth helps at 50 positions."]


def test_bullet_that_is_only_a_cost_goes_with_its_children():
    out = body("# Note\n- Raw top 100 wins.\n- It costs about \\$12 per run.\n  - judge \\$9, render \\$3\n- Next point.\n")
    assert out == ["- Raw top 100 wins.", "- Next point."]


def test_bare_amounts_outside_brackets_are_not_leftovers():
    assert not b2g.leftovers("| Wire fraud | $400 |\nThe agent requested $50, $400, and $2,000.")


def test_surviving_bracketed_cost_is_a_leftover():
    assert b2g.leftovers("We reran the judge (about $40).")


def test_callout_shows_its_caption_not_its_type():
    """Yulong, 14 Dec 2026: no "Important:" or "Warning:" labels, just our actual captions."""
    out = share("# Note\n> [!IMPORTANT] Open question: how to compare?\n> I am unsure.\n> - a point\n")
    assert "Important" not in out and "**Open question: how to compare?**" in out
    assert "I am unsure." in out and "a point" in out


def test_callout_without_caption_has_no_label():
    out = share("# Note\n> [!WARNING]\n> Body text only.\n")
    assert "Warning" not in out and "Body text only." in out


@pytest.mark.parametrize("tag", ["", " #claude"])
def test_model_answer_in_table_cell_is_cut(tag):
    """14 Dec 2026: an answer written into a table cell reached the share copy."""
    row = f"| x | Why the difference?<br><br>**Answer (Claude Opus 5.5, 14 Dec):**{tag} no reason recorded. |"
    out = share("# Note\n\n| a | b |\n|---|---|\n" + row + "\n| **GPT-5.5** | kept |\n")
    assert "no reason" not in out and "Answer" not in out and "claude" not in out.lower()
    assert "Why the difference?" in out and "**GPT-5.5**" in out and "kept" in out
