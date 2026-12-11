"""bear2gdoc-sync turns the exporter's exit code and stderr into the status `list` shows and the log.

Pinned here for the LLM clean-up (11 Dec 2026): a refused clean-up shows as blocked (exit 4) with every
proposed drop in the log; an unreachable model shows on an otherwise successful run; a drop decided this
run is logged even when the doc is unchanged; and a dropped block whose text says "upload skipped" does
not make an upload look skipped. The exporter is not run: subprocess.run is replaced.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

WRAPPER = Path(__file__).resolve().parent.parent / "custom_bins" / "bear2gdoc-sync"
_loader = importlib.machinery.SourceFileLoader("bear2gdoc_sync", str(WRAPPER))
_spec = importlib.util.spec_from_loader("bear2gdoc_sync", _loader)
sync = importlib.util.module_from_spec(_spec)
sys.modules["bear2gdoc_sync"] = sync
_loader.exec_module(sync)


def run_once(monkeypatch, tmp_path, code: int, stderr: str, before: str = "uploaded"):
    notes = []
    monkeypatch.setattr(sync, "STATE", tmp_path)
    monkeypatch.setattr(sync, "notify", lambda title, note_id, body, e: notes.append(title))
    monkeypatch.setattr(sync.subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(a, code, "{}", stderr))
    e = {"doc_id": "DOC", "expires": "2099-01-01T00:00:00+00:00", "status": before}
    sync.sync_one("NOTE", e)
    return e, notes


def test_refused_clean_up_is_blocked_and_logs_every_proposal(monkeypatch, tmp_path, capsys):
    err = "".join(f"llm-clean proposed B{i}: 'block {i}' -- status\n" for i in range(20))
    err += "llm-clean REFUSED, nothing uploaded: drops 20 blocks, over the cap of 12\n"
    e, notes = run_once(monkeypatch, tmp_path, 4, err)
    assert e["status"].startswith("blocked (exit 4)") and notes
    out = capsys.readouterr().out
    assert "llm-clean proposed B0:" in out and "llm-clean proposed B19:" in out and "REFUSED" in out


def test_unavailable_model_shows_in_the_status(monkeypatch, tmp_path):
    err = "llm-clean unavailable: 3 new block(s) kept unjudged (rule filters only); HTTP 529\n"
    e, notes = run_once(monkeypatch, tmp_path, 0, err)
    assert e["status"].startswith("uploaded (LLM clean-up unavailable") and "last_upload" in e and notes


def test_fresh_drop_on_an_unchanged_doc_is_logged(monkeypatch, tmp_path, capsys):
    err = ("llm-clean dropped B3: '- Waiting.' -- status\n"
           "llm-clean dropped B9 (cached): '- Old.' -- status\n"
           "llm-clean: 2 dropped, 1 of 40 blocks sent, 100+10 tokens, $0.0001\n"
           "upload skipped: share copy unchanged since the last upload\n")
    e, _ = run_once(monkeypatch, tmp_path, 0, err)
    out = capsys.readouterr().out
    assert e["status"] == "unchanged"
    assert "llm-clean dropped B3:" in out and "B9 (cached)" not in out


def test_unchanged_run_with_only_cached_drops_logs_nothing_extra(monkeypatch, tmp_path, capsys):
    err = ("llm-clean dropped B9 (cached): '- Old.' -- status\n"
           "llm-clean: 1 dropped, 0 of 40 blocks sent, 0+0 tokens, $0.0000\n"
           "upload skipped: share copy unchanged since the last upload\n")
    e, _ = run_once(monkeypatch, tmp_path, 0, err)
    assert e["status"] == "unchanged" and "llm-clean" not in capsys.readouterr().out


def test_drop_text_saying_upload_skipped_does_not_fake_an_unchanged_run(monkeypatch, tmp_path, capsys):
    err = "llm-clean dropped B4: '- Investigate why upload skipped yesterday.' -- to-do\n"
    e, _ = run_once(monkeypatch, tmp_path, 0, err, before="unchanged")
    assert e["status"] == "uploaded" and "last_upload" in e
    assert "Investigate why upload skipped" in capsys.readouterr().out


@pytest.mark.parametrize("code,prefix", [(1, "blocked (exit 1)"), (3, "blocked (exit 3)"), (2, "failed (exit 2)")])
def test_other_exit_codes_keep_their_status(monkeypatch, tmp_path, code, prefix):
    e, _ = run_once(monkeypatch, tmp_path, code, "boom\n")
    assert e["status"].startswith(prefix)
