"""alfred-workflow-check passes the repo's workflows and fails a broken one.

Run: python -m pytest tests/test_alfred_workflow_check.py -q
"""

import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CHECK = REPO / "custom_bins" / "alfred-workflow-check"
FORGET = REPO / "config" / "alfred" / "workflows" / "forget"


def run(*args):
    return subprocess.run([sys.executable, str(CHECK), *map(str, args)], capture_output=True, text=True)


def test_repo_workflows_pass():
    r = run()
    assert r.returncode == 0, r.stdout + r.stderr


def test_broken_workflow_fails(tmp_path):
    wf = tmp_path / "broken"
    shutil.copytree(FORGET, wf)
    (wf / "icon.png").unlink()
    (wf / "forget.zsh").unlink()
    p = plistlib.loads((wf / "info.plist").read_bytes())
    p["description"] = ""
    p["objects"][0]["config"]["subtext"] = ""
    (wf / "info.plist").write_bytes(plistlib.dumps(p))
    r = run(wf)
    assert r.returncode == 1
    for needle in ("no icon.png", "'description' is empty", "no subtext", "forget.zsh, which is missing"):
        assert needle in r.stdout, (needle, r.stdout)


def test_duplicate_keyword_across_workflows_fails(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    shutil.copytree(FORGET, a)
    shutil.copytree(FORGET, b)
    r = run(a, b)
    assert r.returncode == 1
    assert "keyword 'forget' is also used by workflow 'a'" in r.stdout
