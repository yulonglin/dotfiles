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


@pytest.fixture(autouse=True)
def _no_live_probe(monkeypatch):
    """Tests never spend: the hidden-wallet 1-token probe answers 'not empty'."""
    monkeypatch.setattr(lb, "openrouter_wallet_empty", lambda key: False)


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


def test_same_day_topup_after_snapshot_counts():
    entries = [{"date": "2026-12-01", "kind": "snapshot", "amount": 100},
               {"date": "2026-12-01", "kind": "topup", "amount": 50}]
    assert lb.ledger_base(entries)[0] == 150.0


def test_future_entries_skipped():
    entries = [{"date": "2026-01-01", "kind": "snapshot", "amount": 100},
               {"date": "2999-01-01", "kind": "topup", "amount": 500}]
    assert lb.ledger_base(entries)[0] == 100.0


def test_missing_amount_is_placeholder_not_crash():
    amount, _, notes = lb.ledger_base([{"date": "2026-12-01", "kind": "snapshot"}])
    assert amount is None and notes


def test_openrouter_empty_credits_is_not_exact_zero(monkeypatch):
    monkeypatch.setattr(lb, "_secret", lambda name: "k")
    replies = {"https://openrouter.ai/api/v1/key": {"data": {"limit_remaining": 60.0, "limit": 100}},
               "https://openrouter.ai/api/v1/credits": {"data": {}}}
    monkeypatch.setattr(lb, "_get", lambda url, h, params=None, quiet=False: replies.get(url))
    row = lb.account_remaining({"id": "p", "provider": "openrouter", "key": "K"})
    assert row["kind"] == "key cap" and row["remaining"] == 60.0
    bal = lb.query_openrouter("k")
    assert bal["limit"] == 100 and bal["upper_bound"] is True


def test_openrouter_hidden_wallet_402_reports_empty(monkeypatch):
    monkeypatch.setattr(lb, "_secret", lambda name: "k")
    monkeypatch.setattr(lb, "openrouter_wallet_empty", lambda key: True)
    replies = {"https://openrouter.ai/api/v1/key": {"data": {"limit_remaining": 300.0}}}
    monkeypatch.setattr(lb, "_get", lambda url, h, params=None, quiet=False: replies.get(url))
    row = lb.account_remaining({"id": "m", "provider": "openrouter", "key": "K"})
    assert row["kind"] == "empty" and row["remaining"] == 0.0


def test_modal_mid_month_snapshot_is_upper_bound_and_skips_its_month(monkeypatch):
    seen = []
    monkeypatch.setattr(lb, "modal_spend_since", lambda tok, start: seen.append(start) or 0.0)
    acct = {"id": "m", "provider": "modal", "token": "t",
            "entries": [{"date": "2026-11-15", "kind": "snapshot", "amount": 100}]}
    row = lb.account_remaining(acct)
    assert seen == ["2026-12-01"] and row["kind"] == "upper bound" and row["remaining"] == 100.0
    acct["entries"][0]["date"] = "2026-11-01"
    assert lb.account_remaining(acct)["kind"] == "estimate"
