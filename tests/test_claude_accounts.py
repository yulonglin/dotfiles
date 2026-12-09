"""Tests for custom_bins/claude-accounts and its session-start nudge.

The switch rule, the merge of per-machine readings, the stale-profile guard and
the statusline feed are pure functions over the usage endpoint's shape, so they
run on synthetic readings. The live read itself was checked by hand on
2026-12-09 against the Mac and hn (both on the MATS org).
"""

import importlib.machinery
import importlib.util
import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BIN = REPO / "custom_bins" / "claude-accounts"
HOOK = REPO / "claude" / "hooks" / "nudge_claude_accounts.sh"

_loader = importlib.machinery.SourceFileLoader("claude_accounts", str(BIN))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
ca = importlib.util.module_from_spec(_spec)
_loader.exec_module(ca)

NOW = datetime(2026, 12, 9, 19, 0, tzinfo=UTC)
MATS = "c7023a16-0000-0000-0000-000000000000"
PERSONAL = "3dc5d7ab-0000-0000-0000-000000000000"


def win(name, group, pct, resets_in):
    return {
        "name": name,
        "group": group,
        "pct": pct,
        "resets_at": (NOW + resets_in).isoformat(),
    }


def org(uuid, label, windows, fetched_ago=timedelta(minutes=5)):
    return {
        "org_uuid": uuid,
        "org_name": label,
        "label": label,
        "windows": windows,
        "fetched_at": (NOW - fetched_ago).isoformat(),
        "source": "live",
        "machine": "mac",
    }


def view_of(*orgs, machines):
    assessed = {o["org_uuid"]: ca.assess_org(o, NOW) for o in orgs}
    return {"orgs": assessed, "machines": machines}


def test_weekly_pace_past_reset_is_hot_and_names_the_org_with_room():
    # Half the week gone, 60% used: on pace for 120% before reset.
    hot = org(
        MATS,
        "mats",
        [
            win("5h", "session", 20, timedelta(hours=2)),
            win("week", "weekly", 60, timedelta(days=3.5)),
        ],
    )
    cool = org(
        PERSONAL,
        "personal",
        [
            win("5h", "session", 5, timedelta(hours=4)),
            win("week", "weekly", 10, timedelta(days=3.5)),
        ],
    )
    view = view_of(
        hot, cool, machines={"mac": {"live_org": MATS}, "hn": {"live_org": MATS}}
    )
    recs = ca.recommend(view)
    assert [(r["machine"], r["from"], r["to"]) for r in recs] == [
        ("mac", "mats", "personal"),
        ("hn", "mats", "personal"),
    ]
    assert "on pace for 120%" in recs[0]["why"][0]


def test_early_week_small_pct_does_not_trigger_on_projection_alone():
    # 6% of the week gone, 5% used projects to 83%... and 15% used would project
    # past 100%, but stays under the minimum pct that makes a projection trustworthy.
    early = org(MATS, "mats", [win("week", "weekly", 15, timedelta(days=6.6))])
    assert ca.assess_org(early, NOW)["hot"] == []


def test_session_window_at_threshold_is_hot():
    o = ca.assess_org(
        org(MATS, "mats", [win("5h", "session", 86, timedelta(hours=1))]), NOW
    )
    assert o["hot"] == ["5h at 86%"]
    assert o["room"] is False


def test_hot_with_no_room_elsewhere_says_so():
    a = org(MATS, "mats", [win("5h", "session", 90, timedelta(hours=1))])
    b = org(PERSONAL, "personal", [win("5h", "session", 70, timedelta(hours=1))])
    recs = ca.recommend(view_of(a, b, machines={"mac": {"live_org": MATS}}))
    assert recs[0]["to"] is None
    assert "no other org has room" in ca.recommendation_text(recs)[0]


def test_passed_reset_counts_as_empty():
    o = ca.assess_org(
        org(PERSONAL, "personal", [win("5h", "session", 99, -timedelta(minutes=1))]),
        NOW,
    )
    assert o["windows"][0]["pct"] == 0.0
    assert o["room"] is True


def test_stale_profile_is_ignored_when_its_org_differs_from_the_credential():
    # hn on 2026-12-09: credential MATS, cached oauthAccount still personal.
    oauth = {"organizationUuid": MATS}
    profile = {"organizationUuid": PERSONAL, "organizationName": "x's Organization"}
    assert ca.matching_account(oauth, profile) is None
    assert ca.matching_account(oauth, dict(profile, organizationUuid=MATS)) is not None


def test_merge_keeps_last_known_for_an_org_no_machine_can_read_now():
    previous = {
        "orgs": {
            PERSONAL: org(
                PERSONAL, "personal", [win("5h", "session", 40, timedelta(hours=1))]
            )
        }
    }
    hosts = [
        {
            "machine": "mac",
            "live_org": MATS,
            "readings": [
                org(MATS, None, [win("5h", "session", 10, timedelta(hours=1))])
            ],
        }
    ]
    merged = ca.merge(hosts, previous)
    assert merged["orgs"][PERSONAL]["carried"] is True
    assert merged["orgs"][MATS].get("carried") is None


def test_merge_fills_a_nameless_reading_from_a_named_one():
    named = org(MATS, "mats", [win("5h", "session", 10, timedelta(hours=1))])
    named["org_name"] = "MATS Fellows Team Plan"
    nameless = dict(
        named,
        org_name=None,
        label="c7023a16",
        fetched_at=(NOW - timedelta(minutes=1)).isoformat(),
    )
    merged = ca.merge(
        [
            {"machine": "hn", "readings": [nameless]},
            {"machine": "mac", "readings": [named]},
        ],
        {},
    )
    assert merged["orgs"][MATS]["org_name"] == "MATS Fellows Team Plan"
    assert merged["orgs"][MATS]["label"] == "mats"


def test_org_label():
    assert ca.org_label("lin.yulong@gmail.com's Organization", PERSONAL) == "personal"
    assert ca.org_label("MATS Fellows Team Plan", MATS) == "mats"
    assert ca.org_label(None, MATS) == "c7023a16"


def test_statusline_feed_writes_org_keys_and_drops_email_keys(tmp_path, monkeypatch):
    cache = tmp_path / "accounts.json"
    cache.write_text(json.dumps({"someone@example.com": {"five_hour_pct": 3}}))
    monkeypatch.setattr(ca, "STATUSLINE_ACCOUNTS", cache)
    o = org(
        PERSONAL,
        "personal",
        [
            win("5h", "session", 12.4, timedelta(hours=1)),
            win("Fable wk", "weekly", 7, timedelta(days=2)),
        ],
    )
    carried = dict(
        org(MATS, "mats", [win("5h", "session", 50, timedelta(hours=1))]), carried=True
    )
    ca.feed_statusline({"orgs": {PERSONAL: o, MATS: carried}})
    out = json.loads(cache.read_text())
    assert list(out) == [PERSONAL]
    assert out[PERSONAL]["five_hour_pct"] == 12
    assert out[PERSONAL]["weekly_scoped"]["Fable"]["pct"] == 7


def run_hook(report: Path):
    env = dict(os.environ, CLAUDE_ACCOUNTS_REPORT=str(report))
    return subprocess.run(
        ["bash", str(HOOK)],
        input="{}",
        capture_output=True,
        text=True,
        env=env,
        timeout=20,
    )


def test_nudge_fires_on_a_fresh_recommendation(tmp_path):
    report = tmp_path / "latest.json"
    report.write_text(
        json.dumps(
            {
                "checked_at": datetime.now(UTC).isoformat(),
                "recommendation_lines": ["mac: mats is running hot"],
            }
        )
    )
    out = run_hook(report)
    assert out.returncode == 0
    assert "mats is running hot" in json.loads(out.stdout)["systemMessage"]


def test_nudge_is_silent_when_clean_or_stale(tmp_path):
    report = tmp_path / "latest.json"
    report.write_text(
        json.dumps(
            {
                "checked_at": datetime.now(UTC).isoformat(),
                "recommendation_lines": [],
            }
        )
    )
    assert run_hook(report).stdout == ""
    old = (datetime.now(UTC) - timedelta(hours=3)).isoformat()
    report.write_text(
        json.dumps(
            {"checked_at": old, "recommendation_lines": ["mac: mats is running hot"]}
        )
    )
    assert run_hook(report).stdout == ""
