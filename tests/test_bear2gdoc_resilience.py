"""A failed manifest write or a dropped upload connection must not wedge the scheduled sync.

On 10 Dec 2026 the sync patched the live doc and then failed to write the figure manifest, four runs
in a row, leaving a manifest shorter than the doc's figure list; Drive's upload endpoint also reset
the connection on some runs. These tests pin the patcher's stale-manifest guard and which upload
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
