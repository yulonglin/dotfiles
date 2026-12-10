"""The figure manifest must fit Drive's appProperties limits however many figures a note has.

Drive allows 30 private properties per app per file and 124 bytes per key plus value. One key per
figure broke the scheduled sync once the note reached 30 figures (10 Dec 2026: 403
propertyCountLimitExceeded, after the live doc was already patched). These tests pin the packed
layout, the migration from the old one, the stale-manifest guard in the patcher, and which upload
failures are retried.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("markdown")

SCRIPTS = Path(__file__).resolve().parent.parent / "claude" / "skills" / "bear" / "scripts"


def _load(name: str, path: Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    loader.exec_module(mod)
    return mod


b2g = _load("bear2gdoc_manifest", SCRIPTS / "bear2gdoc.py")
gp = _load("gdoc_patch", SCRIPTS / "gdoc_patch.py")


def hashes(n: int) -> list[str]:
    return [f"s{i:015x}" for i in range(n)]


def apply(current: dict[str, str], update: dict[str, str | None]) -> dict[str, str]:
    """What Drive holds after an appProperties update: None deletes a key."""
    out = {**current, **update}
    return {k: v for k, v in out.items() if v is not None}


def old_layout(sources: list[str]) -> dict[str, str]:
    return {"b2g_img_n": str(len(sources)), **{f"b2g_img_{i}": h for i, h in enumerate(sources)}}


@pytest.mark.parametrize("n", [0, 1, 7, 8, 27, 30, 31, 100, b2g.PER_KEY * b2g.MAX_KEYS])
def test_manifest_round_trips_within_drive_limits(n):
    sources = hashes(n)
    stored = apply({}, b2g.pack_manifest(sources, {}))
    assert b2g.unpack_manifest(stored) == sources
    assert len(stored) <= 30
    assert all(len(k.encode()) + len(v.encode()) <= 124 for k, v in stored.items())


def test_real_hashes_from_a_page_round_trip():
    import base64
    page = "".join(f'<img src="data:image/png;base64,{base64.b64encode(bytes([i]) * 9).decode()}">' for i in range(30))
    sources = b2g.source_hashes(page)
    assert len(sources) == 30
    assert b2g.unpack_manifest(apply({}, b2g.pack_manifest(sources, {}))) == sources


def test_old_layout_is_still_read():
    assert b2g.unpack_manifest(old_layout(hashes(27))) == hashes(27)


def test_writing_over_the_old_layout_deletes_every_old_key():
    current = old_layout(hashes(29))  # 30 keys: Drive's cap, as on the live doc before the fix
    update = b2g.pack_manifest(hashes(30), current)
    assert all(update[k] is None for k in current)
    stored = apply(current, update)
    assert not any(k.startswith("b2g_img") for k in stored)
    assert b2g.unpack_manifest(stored) == hashes(30)


def test_a_shorter_manifest_deletes_the_chunks_it_no_longer_needs():
    current = apply({}, b2g.pack_manifest(hashes(30), {}))
    stored = apply(current, b2g.pack_manifest(hashes(3), current))
    assert set(stored) == {"b2g_mn", "b2g_m0"}
    assert b2g.unpack_manifest(stored) == hashes(3)


def test_other_apps_keys_are_left_alone():
    current = {"someone_else": "x", **old_layout(hashes(2))}
    assert "someone_else" not in b2g.pack_manifest(hashes(2), current)


def test_too_many_figures_stores_no_manifest_rather_than_fail():
    n = b2g.PER_KEY * b2g.MAX_KEYS + 1
    current = apply({}, b2g.pack_manifest(hashes(n - 1), {}))
    stored = apply(current, b2g.pack_manifest(hashes(n), current))
    assert stored == {}
    assert b2g.unpack_manifest(stored) is None


def test_truncated_manifest_reads_as_none():
    stored = apply({}, b2g.pack_manifest(hashes(10), {}))
    del stored["b2g_m1"]
    assert b2g.unpack_manifest(stored) is None


def test_no_manifest_reads_as_none():
    assert b2g.unpack_manifest({}) is None


def test_odd_width_hash_is_refused():
    with pytest.raises(ValueError):
        b2g.pack_manifest(["s123"], {})


def test_stale_manifest_makes_both_sides_compare_image_bytes(monkeypatch):
    """A manifest shorter than the doc's figure list must not be used for the new side either: the
    live side has already fallen back to byte hashes, and mixing the two marks every figure changed."""
    doc = {"body": {"content": []}, "inlineObjects": {}, "revisionId": "r1"}
    monkeypatch.setattr(gp, "get_doc", lambda d: doc)
    calls = []

    def image_keys(d, manifest):
        calls.append(manifest)
        return {f"o{i}": f"b{i}" for i in range(30)}

    class Stop(Exception):
        pass

    monkeypatch.setattr(gp, "image_keys", image_keys)
    monkeypatch.setattr(gp, "flatten", lambda *a: (_ for _ in ()).throw(Stop()))
    gp.WARNINGS.clear()
    with pytest.raises(Stop):
        gp.patch("LIVE", "SCRATCH", [], {}, hashes(27), hashes(30))
    assert calls == [hashes(27), None]
    assert any("manifest lists 27" in w for w in gp.WARNINGS)


def test_matching_manifest_is_used_on_both_sides(monkeypatch):
    doc = {"body": {"content": []}, "inlineObjects": {}, "revisionId": "r1"}
    monkeypatch.setattr(gp, "get_doc", lambda d: doc)
    calls = []

    def image_keys(d, manifest):
        calls.append(manifest)
        return {f"o{i}": f"s{i}" for i in range(30)}

    class Stop(Exception):
        pass

    monkeypatch.setattr(gp, "image_keys", image_keys)
    monkeypatch.setattr(gp, "flatten", lambda *a: (_ for _ in ()).throw(Stop()))
    with pytest.raises(Stop):
        gp.patch("LIVE", "SCRATCH", [], {}, hashes(30), hashes(30))
    assert calls == [hashes(30), hashes(30)]


def _res(code: int, out: str = "", err: str = "") -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess([], code, out, err)


@pytest.mark.parametrize("msg", [
    "client error (SendRequest): connection error: Connection reset by peer (os error 54)",
    "connection error: peer closed connection without sending TLS close_notify",
])
def test_connection_resets_are_transient(msg):
    assert b2g.transient(_res(1, f'{{"error": {{"code": 500, "message": "HTTP request failed: error sending request: {msg}"}}}}'))


def test_api_errors_and_success_are_not_retried():
    assert not b2g.transient(_res(1, '{"error": {"code": 403, "reason": "propertyCountLimitExceeded"}}'))
    assert not b2g.transient(_res(0, "Connection reset by peer"))


def test_upload_retries_a_reset_then_succeeds(monkeypatch, tmp_path):
    results = [_res(1, "error sending request: Connection reset by peer"), _res(0, '{"id": "X"}')]
    monkeypatch.setattr(b2g.subprocess, "run", lambda *a, **kw: results.pop(0))
    monkeypatch.setattr(b2g.time, "sleep", lambda s: None)
    assert b2g.upload(tmp_path, None, "t").returncode == 0
    assert not results


def test_upload_gives_up_after_two_retries(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(b2g.subprocess, "run", lambda *a, **kw: calls.append(1) or _res(1, "Connection reset by peer"))
    monkeypatch.setattr(b2g.time, "sleep", lambda s: None)
    assert b2g.upload(tmp_path, "DOC", "t").returncode == 1
    assert len(calls) == 3
