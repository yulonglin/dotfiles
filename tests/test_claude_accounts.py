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

import pytest


REAL_STOP_RC = ca.stop_remote_control  # kept before the autouse fixture stubs it


@pytest.fixture(autouse=True)
def _no_real_launchctl(monkeypatch):
    # use_local stops and restarts the Remote Control agent; never touch launchd.
    monkeypatch.setattr(ca, "stop_remote_control", lambda m: False)
    monkeypatch.setattr(ca, "start_remote_control", lambda m: True)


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


def test_carried_reading_never_counts_as_room():
    # A stored login that stopped refreshing: last-known, reset passed -> reads as 0%.
    o = dict(
        org(PERSONAL, "personal", [win("5h", "session", 80, -timedelta(hours=1))]),
        carried=True,
    )
    assert ca.assess_org(o, NOW)["room"] is False
    assert ca.assess_org(org(PERSONAL, "personal", []), NOW)["room"] is False


# --- credential swap, with the Keychain and ~/.claude.json faked -------------


class FakeMac:
    """Stands in for the Keychain item and ~/.claude.json; records security argv."""

    def __init__(self, blob, account):
        self.blob, self.account, self.calls = blob, account, []

    def run(self, argv, input=None, **kw):
        self.calls.append((argv, input))
        if argv[:2] == ["security", "add-generic-password"]:
            self.blob = json.loads(argv[argv.index("-w") + 1])
        elif argv == ["security", "-i"]:
            hexdata = input.split(" -X ")[1].strip()
            self.blob = json.loads(bytes.fromhex(hexdata))
        return subprocess.CompletedProcess(argv, 0, "", "")


def install_fake(monkeypatch, tmp_path, fake):
    monkeypatch.setattr(ca, "IS_MAC", True)
    monkeypatch.setattr(ca.subprocess, "run", fake.run)
    monkeypatch.setattr(ca, "keychain_account", lambda: "yulong")
    monkeypatch.setattr(ca, "read_live_blob", lambda: json.loads(json.dumps(fake.blob)))
    monkeypatch.setattr(ca, "read_oauth_account", lambda: fake.account)
    monkeypatch.setattr(
        ca, "write_oauth_account", lambda a: setattr(fake, "account", a)
    )
    monkeypatch.setattr(ca, "LOGINS", tmp_path / "logins")
    monkeypatch.setattr(ca, "STATE", tmp_path)


def live(org_uuid, extra=0):
    return {
        "claudeAiOauth": {
            "organizationUuid": org_uuid,
            "accessToken": "a",
            "refreshToken": "r",
            "expiresAt": 9e15,
        },
        "mcpOAuth": {"pad": "z" * extra},
    }


def test_large_credential_goes_through_argv_not_the_4k_stdin_line(
    monkeypatch, tmp_path
):
    fake = FakeMac(live(MATS, extra=25000), None)
    install_fake(monkeypatch, tmp_path, fake)
    assert ca.write_live_blob(live(PERSONAL, extra=25000)) is True
    assert fake.calls[-1][0][:2] == ["security", "add-generic-password"]
    small = FakeMac(live(MATS), None)
    install_fake(monkeypatch, tmp_path, small)
    assert ca.write_live_blob(live(PERSONAL)) is True
    assert small.calls[-1][0] == ["security", "-i"]


def test_use_restores_and_keeps_the_stored_login_when_readback_fails(
    monkeypatch, tmp_path
):
    before = live(MATS, extra=25000)
    fake = FakeMac(
        before, {"organizationUuid": MATS, "organizationName": "MATS Fellows Team Plan"}
    )
    install_fake(monkeypatch, tmp_path, fake)
    target = {
        "org_uuid": PERSONAL,
        "label": "personal",
        "org_name": "p",
        "claudeAiOauth": live(PERSONAL)["claudeAiOauth"],
        "oauthAccount": {"organizationUuid": PERSONAL},
    }
    ca.save_login(target)
    real_write = ca.write_live_blob
    first = {"done": False}

    def flaky(blob):
        if not first["done"]:
            first["done"] = True
            return False  # the new login did not read back
        return real_write(blob)

    monkeypatch.setattr(ca, "write_live_blob", flaky)
    try:
        ca.use_local("personal")
    except SystemExit:
        pass
    assert fake.blob == before
    assert fake.account["organizationUuid"] == MATS
    assert ca.login_path(PERSONAL).exists()


def test_use_decides_already_on_by_org_id_not_the_stale_profile(
    monkeypatch, tmp_path, capsys
):
    # hn: token MATS, profile still personal. `use personal` must switch, not say "already on".
    fake = FakeMac(
        live(MATS),
        {"organizationUuid": PERSONAL, "organizationName": "x's Organization"},
    )
    install_fake(monkeypatch, tmp_path, fake)
    target = {
        "org_uuid": PERSONAL,
        "label": "personal",
        "org_name": "x's Organization",
        "claudeAiOauth": live(PERSONAL)["claudeAiOauth"],
        "oauthAccount": {
            "organizationUuid": PERSONAL,
            "organizationName": "x's Organization",
        },
    }
    ca.save_login(target)
    assert ca.use_local("personal") == 0
    assert fake.blob["claudeAiOauth"]["organizationUuid"] == PERSONAL
    assert "mcpOAuth" in fake.blob
    parked = json.loads(ca.login_path(MATS).read_text())
    assert parked["origin"] == "parked by use"
    assert (
        parked["oauthAccount"] is None
    )  # the stale personal profile is not filed under MATS
    assert not ca.login_path(PERSONAL).exists()


def test_use_stops_remote_control_before_reading_the_login_and_restarts_it(
    monkeypatch, tmp_path
):
    # The always-on Remote Control server holds the live login; it must be down
    # before the outgoing login is read and parked, and up again afterwards even
    # when the switch fails.
    fake = FakeMac(live(MATS), {"organizationUuid": MATS})
    install_fake(monkeypatch, tmp_path, fake)
    target = {
        "org_uuid": PERSONAL,
        "label": "personal",
        "org_name": "p",
        "claudeAiOauth": live(PERSONAL)["claudeAiOauth"],
        "oauthAccount": {"organizationUuid": PERSONAL},
    }
    ca.save_login(target)
    events = []
    real_read = ca.read_live_blob
    monkeypatch.setattr(ca, "read_live_blob", lambda: events.append("read") or real_read())
    monkeypatch.setattr(ca, "stop_remote_control", lambda m: events.append("stop") or True)
    monkeypatch.setattr(ca, "start_remote_control", lambda m: events.append("start") or True)

    assert ca.use_local("personal") == 0
    stop = events.index("stop")
    assert "read" in events[stop:], "the login switched must be read after the stop"
    assert events[-1] == "start"

    # Failure path: the stored login has expired, the agent still comes back.
    events.clear()
    fake.blob = live(MATS)
    target["claudeAiOauth"]["refreshTokenExpiresAt"] = 1
    ca.save_login(target)
    with pytest.raises(SystemExit):
        ca.use_local("personal")
    assert fake.blob == live(MATS)
    assert ca.login_path(PERSONAL).exists()
    assert events[-1] == "start"


def test_use_already_on_leaves_remote_control_running(monkeypatch, tmp_path):
    fake = FakeMac(live(PERSONAL), {"organizationUuid": PERSONAL})
    install_fake(monkeypatch, tmp_path, fake)
    ca.save_login({"org_uuid": PERSONAL, "label": "personal", "org_name": "p",
                   "claudeAiOauth": live(PERSONAL)["claudeAiOauth"]})
    monkeypatch.setattr(ca, "stop_remote_control", lambda m: (_ for _ in ()).throw(AssertionError("stopped")))
    assert ca.use_local("personal") == 0


def test_loaded_agent_without_plist_blocks_the_switch(monkeypatch, tmp_path):
    # A loaded agent whose plist is gone could not be restarted; refuse to switch.
    monkeypatch.setattr(ca, "IS_MAC", True)
    monkeypatch.setattr(ca, "_rc_loaded", lambda: True)
    monkeypatch.setattr(ca, "RC_PLIST", tmp_path / "missing.plist")
    calls = []
    monkeypatch.setattr(ca.subprocess, "run", lambda *a, **k: calls.append(a) or None)
    with pytest.raises(SystemExit):
        REAL_STOP_RC("m")
    assert calls == [], "must not boot out an agent it cannot restart"


def test_use_installs_a_login_whose_access_token_has_expired(monkeypatch, tmp_path):
    # 2026-12-27: `use` renewed first, the endpoint answered 403 and a good login
    # was unusable. Claude Code renews it on its next run, so `use` makes no request.
    fake = FakeMac(live(MATS), {"organizationUuid": MATS})
    install_fake(monkeypatch, tmp_path, fake)

    def no_network(*a, **k):
        raise AssertionError("use must not make a request")

    monkeypatch.setattr(ca.urllib.request, "urlopen", no_network)
    oauth = live(PERSONAL)["claudeAiOauth"] | {"expiresAt": 1}
    ca.save_login(
        {"org_uuid": PERSONAL, "label": "personal", "org_name": "p", "claudeAiOauth": oauth}
    )
    assert ca.use_local("personal") == 0
    assert fake.blob["claudeAiOauth"] == oauth


def test_state_file_is_the_one_claude_code_uses(monkeypatch, tmp_path):
    monkeypatch.setattr(ca.Path, "home", lambda: tmp_path)
    (tmp_path / ".claude").mkdir()
    old, legacy = tmp_path / ".claude.json", tmp_path / ".claude/.config.json"
    old.write_text('{"oauthAccount": {"organizationUuid": "stale"}}')
    assert ca.claude_json_path() == old
    legacy.write_text('{"oauthAccount": {"organizationUuid": "x"}, "numStartups": 3}')
    ca.write_oauth_account({"organizationUuid": MATS})
    assert json.loads(legacy.read_text()) == {
        "oauthAccount": {"organizationUuid": MATS},
        "numStartups": 3,
    }
    assert "stale" in old.read_text()


def test_poll_never_renews_a_stored_login(monkeypatch, tmp_path):
    install_fake(monkeypatch, tmp_path, FakeMac(live(MATS), None))
    reads = []
    monkeypatch.setattr(
        ca, "fetch_usage", lambda token: reads.append(token) or {"limits": []}
    )
    stored = live(PERSONAL)["claudeAiOauth"] | {"accessToken": "stored", "expiresAt": 1}
    rec = {"org_uuid": PERSONAL, "label": "personal", "claudeAiOauth": stored}
    ca.save_login(rec)
    assert ca.collect_local()["errors"] == []
    assert reads == ["a"]  # only the live login was read
    stored["refreshTokenExpiresAt"] = 1
    ca.save_login(rec)
    assert "has expired" in ca.collect_local()["errors"][0]


def personal_login():
    return {
        "org_uuid": PERSONAL,
        "label": "personal",
        "claudeAiOauth": live(PERSONAL)["claudeAiOauth"],
    }


@pytest.mark.parametrize("stale", [{"refreshToken": "dead"}, None])
def test_use_saves_the_live_login_over_any_stored_copy(monkeypatch, tmp_path, stale):
    # The live login works; a stored copy may be dead whatever its expiry says.
    fake = FakeMac(live(MATS), {"organizationUuid": MATS})
    install_fake(monkeypatch, tmp_path, fake)
    old = stale and live(MATS)["claudeAiOauth"] | stale
    ca.save_login({"org_uuid": MATS, "label": "mats", "claudeAiOauth": old})
    ca.save_login(personal_login())
    assert ca.use_local("personal") == 0
    kept = json.loads(ca.login_path(MATS).read_text())
    assert kept["claudeAiOauth"]["refreshToken"] == "r"


def test_use_saves_a_live_login_that_names_its_org_only_in_the_profile(monkeypatch, tmp_path):
    blob = live(MATS)
    del blob["claudeAiOauth"]["organizationUuid"]
    install_fake(monkeypatch, tmp_path, FakeMac(blob, {"organizationUuid": MATS}))
    ca.save_login(personal_login())
    assert ca.use_local("personal") == 0
    assert ca.login_path(MATS).exists()


def test_nothing_is_switched_when_the_outgoing_login_cannot_be_saved(monkeypatch, tmp_path):
    fake = FakeMac(live(MATS), {"organizationUuid": MATS})
    install_fake(monkeypatch, tmp_path, fake)
    ca.save_login(personal_login())

    def full(rec):
        raise OSError("disk full")

    monkeypatch.setattr(ca, "save_login", full)
    with pytest.raises(SystemExit):
        ca.use_local("personal")
    assert fake.blob == live(MATS)
    assert ca.login_path(PERSONAL).exists()


def test_outgoing_login_survives_when_the_rollback_also_fails(monkeypatch, tmp_path):
    install_fake(monkeypatch, tmp_path, FakeMac(live(MATS), {"organizationUuid": MATS}))
    ca.save_login(personal_login())

    def full(blob):
        raise OSError("disk full")

    monkeypatch.setattr(ca, "write_live_blob", full)
    with pytest.raises(SystemExit):
        ca.use_local("personal")
    assert ca.login_path(MATS).exists()
    assert ca.login_path(PERSONAL).exists()


def test_use_refuses_a_stored_record_without_credentials(monkeypatch, tmp_path):
    fake = FakeMac(live(MATS), {"organizationUuid": MATS})
    install_fake(monkeypatch, tmp_path, fake)
    ca.save_login({"org_uuid": PERSONAL, "label": "personal"})
    with pytest.raises(SystemExit):
        ca.use_local("personal")
    assert fake.blob == live(MATS)


def test_poll_survives_a_stored_record_without_credentials(monkeypatch, tmp_path):
    install_fake(monkeypatch, tmp_path, FakeMac(live(MATS), None))
    monkeypatch.setattr(ca, "fetch_usage", lambda token: {"limits": []})
    ca.save_login({"org_uuid": PERSONAL, "label": "personal"})
    assert len(ca.collect_local()["readings"]) == 1


def test_a_custom_label_survives_a_round_trip(monkeypatch, tmp_path, capsys):
    fake = FakeMac(live(MATS), {"organizationUuid": MATS, "organizationName": "MATS Team"})
    install_fake(monkeypatch, tmp_path, fake)
    ca.save_login(personal_login() | {"label": "home", "oauthAccount": {"organizationUuid": PERSONAL}})
    assert ca.use_local("home") == 0
    assert ca.use_local("home") == 0  # repeating it is not an error
    assert "already on home" in capsys.readouterr().out
    fake.account = None  # a missing profile must not lose the name either
    assert ca.use_local("mats") == 0
    assert ca.use_local("home") == 0
    assert fake.account == {"organizationUuid": PERSONAL}


@pytest.mark.parametrize("raises", [False, True])
def test_add_keeps_the_old_login_when_it_cannot_be_put_back(monkeypatch, tmp_path, raises):
    fake = FakeMac(live(MATS), {"organizationUuid": MATS, "organizationName": "MATS Team"})
    install_fake(monkeypatch, tmp_path, fake)
    monkeypatch.setattr(ca, "IS_MAC", False)
    monkeypatch.setattr(ca.shutil, "which", lambda _: "claude")

    def login(*a, **k):  # Claude Code writes the new login over the live one
        fake.blob = live(PERSONAL)
        return subprocess.CompletedProcess(a, 0, "", "")

    monkeypatch.setattr(ca.subprocess, "run", login)
    monkeypatch.setattr(ca, "read_live_blob", lambda: fake.blob)

    def fail(blob):
        if raises:
            raise OSError("disk full")
        return False

    monkeypatch.setattr(ca, "write_live_blob", fail)
    monkeypatch.setattr(ca, "read_one", lambda *a: {"windows": []})
    ca.cmd_add(ca.argparse.Namespace(email=None, label=None))
    saved = {r["org_uuid"]: r for r in ca.stored_logins()}
    assert saved[MATS]["claudeAiOauth"] == live(MATS)["claudeAiOauth"]
    assert PERSONAL in saved


def test_unreadable_live_login_blocks_the_switch(monkeypatch, tmp_path):
    install_fake(monkeypatch, tmp_path, FakeMac(None, None))
    ca.save_login(personal_login())
    with pytest.raises(SystemExit):
        ca.use_local("personal")
    assert ca.login_path(PERSONAL).exists()


def test_expired_live_login_does_not_replace_a_stored_one(monkeypatch, tmp_path):
    blob = live(MATS)
    blob["claudeAiOauth"] |= {"refreshTokenExpiresAt": 1}
    install_fake(monkeypatch, tmp_path, FakeMac(blob, {"organizationUuid": MATS}))
    fresh = live(MATS)["claudeAiOauth"] | {"refreshToken": "fresh"}
    ca.save_login({"org_uuid": MATS, "label": "mats", "claudeAiOauth": fresh})
    ca.save_login(personal_login())
    assert ca.use_local("personal") == 0
    kept = json.loads(ca.login_path(MATS).read_text())
    assert kept["claudeAiOauth"]["refreshToken"] == "fresh"


# --- reconnect ---------------------------------------------------------------


def test_prompt_text():
    assert ca.prompt_text("❯ old message\n────\n❯\xa0\n────\n  status") == ""
    assert ca.prompt_text("❯\xa0ma\n────") == "ma"
    assert ca.prompt_text("❯\xa0\n  second line\n────") == "\n  second line"
    assert ca.prompt_text("❯\xa0\n  \n────") != ""  # blank lines are a draft
    assert ca.prompt_text("❯ 1. Yes\n  2. No") is None
    assert ca.prompt_text("loading") is None


def fake_tmux(monkeypatch, panes):
    """Replays panes (the last repeats) and records every key sent."""
    keys, panes = [], list(panes)

    def run(argv, **kw):
        out = ""
        if "send-keys" in argv:
            keys.append(argv[argv.index("-t") + 2 :])
        elif "capture-pane" in argv:
            out = panes.pop(0) if len(panes) > 1 else panes[0]
        return subprocess.CompletedProcess(argv, 0, out, "")

    monkeypatch.setattr(ca.subprocess, "run", run)
    monkeypatch.setattr(ca.time, "sleep", lambda s: None)
    return keys


def test_reconnect_never_types_over_unsent_text(monkeypatch):
    # 2026-12-27: a real session held "ma"; typing would have sent "ma/remote-control".
    keys = fake_tmux(monkeypatch, ["❯\xa0ma\n────"])
    assert "unsent text" in ca.send_remote_control({"id": "x"})
    assert keys == []


def test_reconnect_removes_its_text_when_someone_else_is_typing(monkeypatch):
    keys = fake_tmux(monkeypatch, ["❯\xa0\n────", "❯ hello/remote-control\n────"])
    assert "someone is typing" in ca.send_remote_control({"id": "x"})
    assert ["Enter"] not in keys
    assert "BSpace" in keys[-1]


def test_reconnect_reports_a_claude_code_too_old_for_the_command(monkeypatch):
    fake_tmux(monkeypatch, ["❯\xa0\n────", "❯ /remote-control\n────", "Unknown command: /remote-control"])
    monkeypatch.setattr(ca, "background_sessions", lambda: [{"id": "x"}])
    assert ca.send_remote_control({"id": "x"}) == "needs a restart: claude respawn x"


def test_reconnect_only_types_into_idle_or_busy_disconnected_sessions(monkeypatch, capsys):
    monkeypatch.setattr(ca, "read_live_blob", lambda: live(PERSONAL))
    monkeypatch.setattr(ca.shutil, "which", lambda n: "/usr/bin/tmux")
    base = {"bridgeSessionId": None, "owner": MATS, "status": "idle"}
    sessions = [
        base | {"id": "gone"},
        base | {"id": "asks", "status": "waiting"},
        base | {"id": "fine", "bridgeSessionId": "s", "owner": PERSONAL},
        base | {"id": "old", "bridgeSessionId": "s"},
    ]
    monkeypatch.setattr(ca, "background_sessions", lambda: sessions)
    sent = []
    monkeypatch.setattr(ca, "send_remote_control", lambda s: sent.append(s["id"]) or "connected")
    assert ca.reconnect() == 1
    assert sent == ["gone"]
    out = capsys.readouterr().out
    assert "waiting for an answer" in out and "old account" in out and "fine" not in out
