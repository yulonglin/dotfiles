"""Ledger arithmetic behind `llm-billing.py --credits` (docs/credit-ledger.md). No network."""

import importlib.util
from pathlib import Path

import pytest

pytest.importorskip("httpx")
pytest.importorskip("rich")
pytest.importorskip("dotenv")

_SRC = Path(__file__).resolve().parent.parent / "claude" / "agents" / "llm-billing.py"
_spec = importlib.util.spec_from_file_location("llm_billing", _SRC)
lb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lb)


def test_latest_snapshot_resets_and_later_topups_add():
    entries = [
        {"date": "2026-11-01", "kind": "topup", "amount": 999},
        {"date": "2026-12-01", "kind": "snapshot", "amount": 100},
        {"date": "2026-12-03", "kind": "topup", "amount": 50},
    ]
    assert lb.ledger_base(entries) == (150.0, "2026-12-01", [])


def test_topups_alone_sum_from_first():
    entries = [{"date": "2026-12-03", "kind": "topup", "amount": 50},
               {"date": "2026-11-20", "kind": "topup", "amount": 25}]
    assert lb.ledger_base(entries) == (75.0, "2026-11-20", [])


def test_placeholder_gives_unknown_never_zero():
    amount, since, notes = lb.ledger_base([{"date": "2026-12-06", "kind": "snapshot", "amount": "unknown"}])
    assert amount is None and since == "2026-12-06" and notes


def test_placeholder_before_latest_snapshot_is_ignored():
    entries = [{"date": "2026-11-01", "kind": "topup", "amount": "unknown"},
               {"date": "2026-12-01", "kind": "snapshot", "amount": 40}]
    assert lb.ledger_base(entries)[0] == 40.0


def test_openai_ledger_prints_as_upper_bound(monkeypatch):
    acct = {"id": "a", "provider": "openai", "key": "K",
            "entries": [{"date": "2026-12-01", "kind": "snapshot", "amount": 10}]}
    row = lb.account_remaining(acct)
    assert row["kind"] == "upper bound" and row["remaining"] == 10.0


def test_openrouter_takes_smaller_of_cap_and_account(monkeypatch):
    monkeypatch.setattr(lb, "_secret", lambda name: "k")
    replies = {
        "https://openrouter.ai/api/v1/key": {"data": {"limit_remaining": 250.0, "usage": 6.53}},
        "https://openrouter.ai/api/v1/credits": {"data": {"total_credits": 10, "total_usage": 6.53}},
    }
    monkeypatch.setattr(lb, "_get", lambda url, h, params=None, quiet=False: replies.get(url))
    row = lb.account_remaining({"id": "p", "provider": "openrouter", "key": "K"})
    assert row["kind"] == "exact" and row["remaining"] == pytest.approx(3.47)


def test_openrouter_hidden_account_uses_cap_or_lower_ledger(monkeypatch):
    monkeypatch.setattr(lb, "_secret", lambda name: "k")
    replies = {"https://openrouter.ai/api/v1/key": {"data": {"limit_remaining": 300.0}}}
    monkeypatch.setattr(lb, "_get", lambda url, h, params=None, quiet=False: replies.get(url))
    acct = {"id": "m", "provider": "openrouter", "key": "K"}
    assert lb.account_remaining(acct)["kind"] == "key cap"
    acct["entries"] = [{"date": "2026-12-05", "kind": "topup", "amount": 120}]
    row = lb.account_remaining(acct)
    assert row["kind"] == "upper bound" and row["remaining"] == 120.0
