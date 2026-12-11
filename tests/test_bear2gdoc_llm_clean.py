"""The LLM clean-up of a Google Doc share copy may only delete whole blocks (Yulong, 11 Dec 2026).

The model returns block IDs, never text; the script builds the output and verify() re-splits it. These
tests pin the verifier: added, reworded or reordered text, a dropped heading, table, figure or caption,
an ID the model was not offered, an orphaned child item, and a drop count over the cap all refuse the
upload. They also pin the fallback (an unreachable model keeps every block it could not judge) and the
cache (an unchanged note sends nothing). No network: ask_model is replaced.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

pytest.importorskip("markdown")
SCRIPT = Path(__file__).resolve().parent.parent / "claude" / "skills" / "bear" / "scripts" / "bear2gdoc.py"
_loader = importlib.machinery.SourceFileLoader("bear2gdoc_llm_clean", str(SCRIPT))
_spec = importlib.util.spec_from_loader("bear2gdoc_llm_clean", _loader)
b2g = importlib.util.module_from_spec(_spec)
sys.modules["bear2gdoc_llm_clean"] = b2g
_loader.exec_module(b2g)

NOTE = """# Note title



## 1. Results

On the main dataset no readout beats CoT text (g-mean² 0.81 against 0.83).
The gap is inside the interval.

- **Finding one.** Decoders catch 2 more positives.
  - Child detail with a caveat.
  - Second child.
- The sweep is running on the cluster.
- Another finding with no numbers.

![](fig.png)

**Figure 1: Each dot is one method.** Error bars are 95% bootstrap intervals.

| Method | TPR |
|---|---|
| CoT | 0.9 |

⟦callout:NOTE⟧

**Note:** A callout body.

⟦/callout⟧

## 2. Plan

Waiting on the cluster before the next step.
- Run the rerun.

```
code stays
```
"""


def ids(blocks, kind=None, startswith=None):
    return [b.id for b in blocks if (kind is None or b.kind == kind) and (startswith is None or b.text.lstrip().startswith(startswith))]


def offered(blocks):
    return {b.id for b in blocks if b.kind in b2g.OFFERED_KINDS}


@pytest.fixture
def note():
    blocks, tail = b2g.split_blocks(NOTE)
    return blocks, tail


def test_split_is_lossless_and_kinds_are_right(note):
    blocks, tail = note
    assert b2g.render(blocks, tail, set()) == NOTE
    kinds = [b.kind for b in blocks]
    assert kinds.count("heading") == 3 and "table" in kinds and "figure" in kinds and "caption" in kinds
    assert "callout" in kinds and "code" in kinds
    finding = ids(blocks, "item", "- **Finding one")[0]
    assert b2g.descendants(blocks, finding) == [finding + 1, finding + 2]


def test_clean_deletion_passes(note):
    blocks, tail = note
    drop = {ids(blocks, "item", "- The sweep is running")[0], ids(blocks, "para", "Waiting on")[0]}
    out = b2g.render(blocks, tail, drop)
    assert "running on the cluster" not in out and "Waiting on" not in out
    assert b2g.verify(NOTE, out, drop, offered(blocks)) == []


def test_added_text_is_refused(note):
    blocks, tail = note
    drop = {ids(blocks, "item", "- The sweep is running")[0]}
    out = b2g.render(blocks, tail, drop).replace("## 2. Plan\n", "## 2. Plan\n\nA sentence the model wrote.\n")
    assert any("added or reworded" in p for p in b2g.verify(NOTE, out, drop, offered(blocks)))


def test_reworded_text_is_refused(note):
    blocks, tail = note
    drop = {ids(blocks, "item", "- The sweep is running")[0]}
    out = b2g.render(blocks, tail, drop).replace("Another finding with no numbers.", "Another finding.")
    assert any("added or reworded" in p for p in b2g.verify(NOTE, out, drop, offered(blocks)))


def test_reordered_blocks_are_refused(note):
    blocks, _ = note
    out = NOTE.replace("- The sweep is running on the cluster.\n- Another finding with no numbers.\n",
                       "- Another finding with no numbers.\n- The sweep is running on the cluster.\n")
    problems = b2g.verify(NOTE, out, set(), offered(blocks))
    assert any("reordered" in p for p in problems), problems


@pytest.mark.parametrize("kind", ["heading", "table", "figure", "caption", "callout", "code"])
def test_dropping_a_protected_block_is_refused(note, kind):
    blocks, tail = note
    drop = {ids(blocks, kind)[-1]}
    out = b2g.render(blocks, tail, drop)
    problems = b2g.verify(NOTE, out, drop, offered(blocks) | drop)  # even if it had been offered
    assert any(f"drops a {kind}" in p for p in problems), problems


def test_id_not_offered_is_refused(note):
    blocks, _ = note
    problems = b2g.verify(NOTE, NOTE, {999}, offered(blocks))
    assert any("not offered" in p for p in problems)


def test_parent_dropped_without_its_children_is_refused(note):
    blocks, tail = note
    drop = {ids(blocks, "item", "- **Finding one")[0]}
    out = b2g.render(blocks, tail, drop)
    assert any("keeps its children" in p for p in b2g.verify(NOTE, out, drop, offered(blocks)))


def test_over_cap_is_refused():
    body = "# T\n\n## S\n\n" + "".join(f"- Item {i} is running.\n" for i in range(40))
    blocks, tail = b2g.split_blocks(body)
    items = ids(blocks, "item")
    assert b2g.cap_for(len(items)) == 3  # 5% of 40 is 2, raised to the floor of 3
    ok, over = set(items[:3]), set(items[:4])
    assert b2g.verify(body, b2g.render(blocks, tail, ok), ok, offered(blocks)) == []
    assert any("over the cap" in p for p in b2g.verify(body, b2g.render(blocks, tail, over), over, offered(blocks)))
    assert b2g.cap_for(10_000) == b2g.LLM_CAP_BLOCKS
    assert b2g.cap_for(352) == 12  # the 7 Dec ICML note


def test_removing_a_tight_item_does_not_merge_paragraphs():
    text = "# T\n\nFirst paragraph.\n- an item\nSecond paragraph.\n"
    blocks, tail = b2g.split_blocks(text)
    assert b2g.render(blocks, tail, set()) == text
    drop = set(ids(blocks, "item"))
    out = b2g.render(blocks, tail, drop)
    assert out == "# T\n\nFirst paragraph.\n\nSecond paragraph.\n"
    assert b2g.verify(text, out, drop, offered(blocks)) == []


@pytest.mark.parametrize("text,result", [
    ("- Status: the probe stayed below its gate (AUROC 0.59 against 0.70).", True),
    ("- It acts on its goal on 18 of 20 prompts.", True),
    ("- TNR rises by about .03 at no recall cost.", True),
    ("- Readouts on the organism (⟦xref:5.1 Signs of life¦5.1⟧): running.", False),
    ("- CoT monitor in the reward on the larger Qwen3.6-27B: being launched.", False),
    ("- See section 4.3 for the plan.", False),
])
def test_result_guard(text, result):
    assert b2g.has_result(text) is result


# ------------------------------------------------------------------ llm_clean with a fake model

def fake_model(answer):
    calls = []

    def ask(chunk, blocks):
        calls.append([b.id for b in chunk])
        if isinstance(answer, Exception):
            raise answer
        return answer(chunk), {"input_tokens": 100, "output_tokens": 10, "requests": 1}
    return ask, calls


def test_llm_clean_drops_logs_and_caches(tmp_path, monkeypatch):
    def answer(chunk):
        return [{"id": f"B{b.id}", "reason": "run status"} for b in chunk if "running on the cluster" in b.text]
    ask, calls = fake_model(answer)
    monkeypatch.setattr(b2g, "ask_model", ask)
    out, rep = b2g.llm_clean(NOTE, tmp_path)
    assert "running on the cluster" not in out and rep["problems"] == [] and len(calls) == 1
    spans = [json.loads(x) for x in (tmp_path / "dropped_spans.jsonl").read_text().splitlines()]
    assert len(spans) == 1 and spans[0]["reason"] == "run status" and spans[0]["text"].startswith("- The sweep")
    # unchanged note: everything is cached, so nothing is sent and the output is identical
    ask2, calls2 = fake_model(lambda chunk: [])
    monkeypatch.setattr(b2g, "ask_model", ask2)
    out2, rep2 = b2g.llm_clean(NOTE, tmp_path)
    assert calls2 == [] and out2 == out and rep2["dropped"][0]["cached"] is True


def test_proposed_result_is_vetoed(tmp_path, monkeypatch):
    ask, _ = fake_model(lambda chunk: [{"id": f"B{b.id}", "reason": "x"} for b in chunk if b.text.startswith("On the main")])
    monkeypatch.setattr(b2g, "ask_model", ask)
    out, rep = b2g.llm_clean(NOTE, tmp_path)
    assert out == NOTE and rep["dropped"] == [] and len(rep["vetoed_results"]) == 1


def test_bad_id_refuses_and_caches_nothing(tmp_path, monkeypatch):
    blocks, _ = b2g.split_blocks(NOTE)
    heading = ids(blocks, "heading")[1]
    ask, _ = fake_model(lambda chunk: [{"id": f"B{heading}", "reason": "x"}])
    monkeypatch.setattr(b2g, "ask_model", ask)
    with pytest.raises(b2g.CleanRefused) as e:
        b2g.llm_clean(NOTE, tmp_path)
    assert "drops a heading" in str(e.value) or "not offered" in str(e.value)
    assert not (tmp_path / "llm-clean-cache.json").exists()


def test_unavailable_model_keeps_unjudged_blocks_but_applies_cached_drops(tmp_path, monkeypatch):
    ask, _ = fake_model(lambda chunk: [{"id": f"B{b.id}", "reason": "status"} for b in chunk if "running on" in b.text])
    monkeypatch.setattr(b2g, "ask_model", ask)
    b2g.llm_clean(NOTE, tmp_path)
    changed = NOTE.replace("Waiting on the cluster", "Still waiting on the cluster")  # one new block
    ask2, calls2 = fake_model(b2g.CleanUnavailable("HTTP 529"))
    monkeypatch.setattr(b2g, "ask_model", ask2)
    out, rep = b2g.llm_clean(changed, tmp_path)
    assert len(calls2) == 1 and len(calls2[0]) == 1  # only the changed block was sent
    assert rep["unavailable"] and rep["unjudged"] == 1
    assert "Still waiting on the cluster" in out and "running on the cluster" not in out
