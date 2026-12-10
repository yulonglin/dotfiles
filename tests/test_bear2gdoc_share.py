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
        "placeholders", "heading_links", "working_notes"]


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
