"""Tests for custom_bins/dotjobs, config/jobs.toml and the scheduler's zoned timers.

launchctl and systemctl are stubbed; nothing touches a live launchd or systemd
job. Run: uv run --with pytest python -m pytest -q tests/test_jobs.py
"""

import importlib.machinery
import importlib.util
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
BIN = REPO / "custom_bins" / "dotjobs"
MANIFEST = REPO / "config" / "jobs.toml"

_loader = importlib.machinery.SourceFileLoader("jobs_tool", str(BIN))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
jt = importlib.util.module_from_spec(_spec)
sys.modules[_loader.name] = jt  # dataclasses look the module up while it loads
_loader.exec_module(jt)


def test_manifest_is_consistent():
    jobs = tomllib.loads(MANIFEST.read_text())["job"]
    ids = [j["id"] for j in jobs]
    assert len(ids) == len(set(ids))
    labels = [j["mac"] for j in jobs if j.get("mac")]
    assert len(labels) == len(set(labels))
    for j in jobs:
        assert j["what"].endswith("."), j["id"]
        assert set(j["platforms"]) <= {"macos", "linux"}, j["id"]
        first = j["installer"].split()[0]
        if "/" in first:
            assert (REPO / first).exists(), f"{j['id']}: installer {first} missing"
        jt.Job(**j)  # every field is one the tool knows


STUB = """#!/bin/sh
# print succeeds for labels listed in $STUB_LOADED (label=pid|label=exit:N)
echo "$*" >> "$STUB_LOG"
case $1 in
print)
  label=${2##*/}
  for e in $STUB_LOADED; do
    case $e in
      "$label=pid") printf '\\tstate = running\\n\\tpid = 42\\n\\truns = 3\\n'; exit 0 ;;
      "$label=exit:"*) printf '\\tstate = not running\\n\\truns = 2\\n\\tlast exit code = %s\\n' "${e##*:}"; exit 0 ;;
    esac
  done
  exit 113 ;;
esac
exit 0
"""


@pytest.fixture
def mac_env(tmp_path):
    stub = tmp_path / "launchctl"
    stub.write_text(STUB)
    stub.chmod(0o755)
    home = tmp_path / "home"
    (home / "Library/LaunchAgents").mkdir(parents=True)
    man = tmp_path / "jobs.toml"
    man.write_text(
        "\n".join(
            f'[[job]]\nid = "{i}"\nwhat = "x."\nwhen = "daily 08:00"\nplatforms = ["macos"]\n'
            f'installer = "x"\nmac = "com.user.{i}"\ntimed = true\n'
            for i in ("good", "bad", "gone", "busy")
        )
    )
    env = dict(os.environ, HOME=str(home), JOBS_LAUNCHCTL=str(stub), JOBS_MANIFESTS=str(man),
               STUB_LOG=str(tmp_path / "log"), JOBS_STATE_DIR=str(tmp_path / "state"),
               JOBS_DAEMON_DIR=str(tmp_path / "daemons"),
               STUB_LOADED="com.user.good=exit:0 com.user.bad=exit:78 com.user.busy=pid")
    return env, home, tmp_path


@pytest.mark.skipif(not jt.IS_MAC, reason="macOS status path")
def test_status_classifies_jobs(mac_env):
    env, home, _ = mac_env
    (home / "Library/LaunchAgents/com.user.stray.plist").write_text("<plist/>")
    r = subprocess.run([str(BIN), "status", "--json"], env=env, capture_output=True, text=True)
    import json

    states = {row["id"]: row["state"] for row in json.loads(r.stdout)}
    assert states == {"good": "ok", "bad": "failing", "gone": "missing", "busy": "ok",
                      "com.user.stray": "unlisted"}
    assert r.returncode == 1  # a failing job


def _follow(monkeypatch, tmp_path, zone, now, calls):
    monkeypatch.setattr(jt, "mac_zone", lambda: zone)
    monkeypatch.setattr(jt, "valid_zone", lambda z: bool(z))
    monkeypatch.setattr(jt, "now", lambda: now)
    monkeypatch.setattr(jt, "STATE", tmp_path / "state")
    return jt.follow_mac(dry=False)


def test_follow_mac_waits_for_the_zone_to_settle_then_rearms(monkeypatch, tmp_path):
    jobs = [jt.Job(id=i, what="x.", when="w", platforms=["macos"], installer="x", mac=f"com.user.{i}", timed=t)
            for i, t in (("daily", True), ("busy", True), ("poll", False))]
    monkeypatch.setattr(jt, "load_jobs", lambda: jobs)
    home = tmp_path / "home"
    (home / "Library/LaunchAgents").mkdir(parents=True)
    for j in jobs:
        (home / f"Library/LaunchAgents/{j.mac}.plist").write_text("<plist/>")
    monkeypatch.setattr(jt, "HOME", home)
    loaded = {"com.user.daily": {"last exit code": "0"}, "com.user.busy": {"pid": "7"},
              "com.user.poll": {"last exit code": "0"}}
    calls = []

    def fake_info(label, domain):
        if any(c[:2] == ["bootout", f"gui/{os.getuid()}/{label}"] for c in calls[-1:]):
            return None
        return loaded.get(label)

    monkeypatch.setattr(jt, "launchd_info", fake_info)
    monkeypatch.setattr(jt, "run", lambda cmd: calls.append(cmd[1:]) or subprocess.CompletedProcess(cmd, 0, "", ""))

    assert _follow(monkeypatch, tmp_path, "America/New_York", 0, calls) == 0  # first run: adopt
    assert _follow(monkeypatch, tmp_path, "Australia/Sydney", 100, calls) == 0  # pending
    assert _follow(monkeypatch, tmp_path, "Australia/Sydney", 400, calls) == 0  # not settled
    assert calls == []
    # enforce-timezone flipped it back meanwhile: the pending change is dropped
    assert _follow(monkeypatch, tmp_path, "America/New_York", 500, calls) == 0
    assert _follow(monkeypatch, tmp_path, "Australia/Sydney", 600, calls) == 0
    assert _follow(monkeypatch, tmp_path, "Australia/Sydney", 1300, calls) == 0  # held 700 s
    labels = [c[1] for c in calls if c[0] in ("bootout", "bootstrap")]
    assert any("com.user.daily" in l for l in labels)
    assert not any("com.user.busy" in l for l in labels), "a running job is left alone"
    assert not any("com.user.poll" in l for l in labels), "interval jobs are not time-of-day"
    assert any(c[0].endswith("claude-tz") or "Australia/Sydney" in c for c in calls), calls
    assert jt.read_state() == {"applied": "Australia/Sydney", "rearm": ["com.user.busy"]}
    loaded["com.user.busy"] = {"last exit code": "0"}  # it finished
    calls.clear()
    assert _follow(monkeypatch, tmp_path, "Australia/Sydney", 2000, calls) == 0
    assert any(c[0] == "bootstrap" and c[2].endswith("com.user.busy.plist") for c in calls), calls
    assert jt.read_state() == {"applied": "Australia/Sydney"}


def _linux_fixture(monkeypatch, tmp_path, active=("dotjob-dotfiles-sync.timer",), fail=()):
    units = tmp_path / "units"
    units.mkdir(exist_ok=True)
    for name in ("dotjob-dotfiles-sync.timer", "dotjob-dotfiles-prune.timer"):
        (units / name).write_text("# dotjob-calendar: *-*-* 08:05:00\n[Timer]\nOnCalendar=*-*-* 08:05:00 America/New_York\n")
    personal = tmp_path / "personal"
    (personal / "config").mkdir(parents=True, exist_ok=True)
    (personal / "config/local-tz").write_text("Australia/Sydney\n")
    monkeypatch.setattr(jt, "UNIT_DIR", units)
    monkeypatch.setattr(jt, "PERSONAL", personal)
    monkeypatch.setattr(jt, "STATE", tmp_path / "state")
    monkeypatch.setattr(jt, "valid_zone", lambda z: bool(z))
    calls, failing = [], set(fail)

    def fake(cmd):
        calls.append(cmd)
        verb = cmd[2] if len(cmd) > 2 else ""
        if verb == "is-active":
            return subprocess.CompletedProcess(cmd, 0, "active\n" if cmd[3] in active else "inactive\n", "")
        return subprocess.CompletedProcess(cmd, 1 if verb in failing else 0, "", "")

    monkeypatch.setattr(jt, "run", fake)
    return units, calls, failing


def test_follow_linux_rewrites_only_the_zone_and_keeps_stopped_timers_stopped(monkeypatch, tmp_path):
    units, calls, _ = _linux_fixture(monkeypatch, tmp_path)
    assert jt.follow_linux(dry=False) == 0
    for name in ("dotjob-dotfiles-sync.timer", "dotjob-dotfiles-prune.timer"):
        assert "OnCalendar=*-*-* 08:05:00 Australia/Sydney" in (units / name).read_text()
    restarts = [c[3] for c in calls if c[2] == "restart"]
    assert restarts == ["dotjob-dotfiles-sync.timer"], "the stopped prune timer is not started"
    calls.clear()
    assert jt.follow_linux(dry=False) == 0 and calls == [], "no-op when already right"


def test_follow_linux_retries_after_a_failed_reload(monkeypatch, tmp_path):
    _, calls, failing = _linux_fixture(monkeypatch, tmp_path, fail=("daemon-reload",))
    assert jt.follow_linux(dry=False) == 1
    failing.clear()
    calls.clear()
    assert jt.follow_linux(dry=False) == 0  # files already match; the pending list drives the retry
    assert ["systemctl", "--user", "daemon-reload"] in calls
    assert ["systemctl", "--user", "restart", "dotjob-dotfiles-sync.timer"] in calls
    assert not (tmp_path / "state/linux-pending").exists()


def test_follow_linux_retries_a_restart_that_left_the_timer_stopped(monkeypatch, tmp_path):
    _, calls, failing = _linux_fixture(monkeypatch, tmp_path, fail=("restart",))
    assert jt.follow_linux(dry=False) == 1
    failing.clear()
    calls.clear()
    # The failed restart left it inactive; it was active before, so it is restarted.
    monkeypatch.setattr(jt, "run", lambda cmd: calls.append(cmd) or subprocess.CompletedProcess(cmd, 0, "inactive\n", ""))
    assert jt.follow_linux(dry=False) == 0
    assert ["systemctl", "--user", "restart", "dotjob-dotfiles-sync.timer"] in calls
    assert ["systemctl", "--user", "restart", "dotjob-dotfiles-prune.timer"] not in calls


def test_follow_mac_retries_a_failed_bootstrap_and_dry_run_writes_nothing(monkeypatch, tmp_path):
    job = jt.Job(id="sync", what="x.", when="w", platforms=["macos"], installer="x", mac="com.user.sync", timed=True)
    monkeypatch.setattr(jt, "load_jobs", lambda: [job])
    home = tmp_path / "home"
    (home / "Library/LaunchAgents").mkdir(parents=True)
    (home / "Library/LaunchAgents/com.user.sync.plist").write_text("<plist/>")
    monkeypatch.setattr(jt, "HOME", home)
    loaded = {"com.user.sync": True}
    boot_ok = {"v": False}
    monkeypatch.setattr(jt, "launchd_info", lambda label, d: {"last exit code": "0"} if loaded.get(label) else None)

    def fake(cmd):
        if cmd[1] == "bootout":
            loaded["com.user.sync"] = False
        if cmd[1] == "bootstrap":
            if not boot_ok["v"]:
                return subprocess.CompletedProcess(cmd, 5, "", "Input/output error")
            loaded["com.user.sync"] = True
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(jt, "run", fake)
    monkeypatch.setattr(jt, "time", type("T", (), {"sleep": staticmethod(lambda s: None),
                                                   "strftime": staticmethod(__import__("time").strftime),
                                                   "gmtime": staticmethod(__import__("time").gmtime)}))
    calls = []
    _follow(monkeypatch, tmp_path, "America/New_York", 0, calls)
    before = jt.read_state()
    monkeypatch.setattr(jt, "mac_zone", lambda: "Australia/Sydney")
    assert jt.follow_mac(dry=True) == 0 and jt.read_state() == before, "dry run writes no state"
    _follow(monkeypatch, tmp_path, "Australia/Sydney", 100, calls)
    assert _follow(monkeypatch, tmp_path, "Australia/Sydney", 800, calls) == 1
    assert not loaded["com.user.sync"] and jt.read_state()["rearm"] == ["com.user.sync"]
    boot_ok["v"] = True
    assert _follow(monkeypatch, tmp_path, "Australia/Sydney", 1700, calls) == 0
    assert loaded["com.user.sync"] and "rearm" not in jt.read_state()


def test_scheduler_writes_a_zoned_timer(tmp_path):
    personal = tmp_path / "personal"
    (personal / "config").mkdir(parents=True)
    (personal / "config/local-tz").write_text("Australia/Sydney\n")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "systemctl").write_text("#!/bin/sh\necho \"$*\" >> \"$SC_LOG\"\n")
    (bindir / "systemctl").chmod(0o755)
    (bindir / "uname").write_text("#!/bin/sh\necho Linux\n")  # take the Linux branch on a Mac too
    (bindir / "uname").chmod(0o755)
    units = tmp_path / "units"
    script = (
        f'source "{REPO}/scripts/scheduler/scheduler.sh"; '
        'install_systemd_timer dotfiles-sync /x/dotfiles-sync "*-*-* 08:05:00" /x/log'
    )
    # HOME is a temp dir: on a Mac a branch that reaches launchd would otherwise
    # install a real agent (it did once, as com.user.prune).
    env = dict(os.environ, HOME=str(tmp_path / "home"), PATH=f"{bindir}:{os.environ['PATH']}", SC_LOG=str(tmp_path / "sc"),
               SCHED_SYSTEMD_USER_DIR=str(units), DOTFILES_PERSONAL_DIR=str(personal))
    subprocess.run(["bash", "-c", script], env=env, check=True)
    timer = (units / "dotjob-dotfiles-sync.timer").read_text()
    assert "OnCalendar=*-*-* 08:05:00 Australia/Sydney" in timer
    assert "# dotjob-calendar: *-*-* 08:05:00" in timer
    svc = (units / "dotjob-dotfiles-sync.service").read_text()
    assert "ExecStart=/x/dotfiles-sync" in svc and "StandardOutput=append:/x/log" in svc
    assert "enable --now dotjob-dotfiles-sync.timer" in (tmp_path / "sc").read_text()
    # weekly: Sunday is index 0 under bash
    subprocess.run(["bash", "-c", f'source "{REPO}/scripts/scheduler/scheduler.sh"; _systemd_user_ok() {{ return 0; }}; '
                    'remove_cron_job() { :; }; schedule_weekly prune /x/prune 0 8 15'], env=env, check=True,
                   capture_output=True)
    assert "OnCalendar=Sun *-*-* 08:15:00 Australia/Sydney" in (units / "dotjob-prune.timer").read_text()
    # a command that is not one plain path is refused, so cron is kept
    r = subprocess.run(["bash", "-c", f'source "{REPO}/scripts/scheduler/scheduler.sh"; '
                        "install_systemd_timer bad '/x/a b' '*-*-* 01:00:00' /x/log"], env=env, capture_output=True)
    assert r.returncode != 0 and not (units / "dotjob-bad.timer").exists()
