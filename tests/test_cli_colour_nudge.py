"""Tests for claude/hooks/nudge_cli_colour.py (rules/cli-output.md nudge)."""

import importlib.util
import io
import json
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parent.parent / "claude/hooks/nudge_cli_colour.py"
spec = importlib.util.spec_from_file_location("nudge_cli_colour", HOOK)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

PLAIN = "#!/usr/bin/env zsh\nprint one\nprint two\nprintf '%s\\n' three\n"
STYLED = PLAIN + "[[ -t 1 && -z ${NO_COLOR:-} ]] && b=$'\\e[1m'\n"


def run(monkeypatch, tmp_path, payload) -> str:
    monkeypatch.setattr(mod, "DEBOUNCE_DIR", tmp_path / "debounce")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    out = io.StringIO()
    monkeypatch.setattr(sys, "stdout", out)
    with pytest.raises(SystemExit):
        mod.main()
    return out.getvalue()


def write(path, content):
    return {"tool_name": "Write", "tool_input": {"file_path": path, "content": content}}


def test_plain_cli_is_nudged_once(monkeypatch, tmp_path):
    p = "/r/custom_bins/tool"
    first = run(monkeypatch, tmp_path, write(p, PLAIN))
    assert "cli-output.md" in json.loads(first)["hookSpecificOutput"]["additionalContext"]
    assert run(monkeypatch, tmp_path, write(p, PLAIN)) == ""  # debounced


@pytest.mark.parametrize(
    "path,content",
    [
        ("/r/custom_bins/tool", STYLED),  # already styled
        ("/r/claude/hooks/x.sh", PLAIN),  # hook output is for machines
        ("/r/tests/test_x.sh", PLAIN),  # tests
        ("/r/src/lib.py", "x = 1\nprint(x)\n"),  # not a CLI, few prints
        ("/r/notes.md", PLAIN),  # not code
        ("/r/custom_bins/tool", "#!/bin/sh\nprint one\n"),  # under 3 output calls
    ],
)
def test_not_nudged(monkeypatch, tmp_path, path, content):
    assert run(monkeypatch, tmp_path, write(path, content)) == ""


def test_edit_reads_file_from_disk(monkeypatch, tmp_path):
    f = tmp_path / "bin" / "tool"
    f.parent.mkdir()
    f.write_text(PLAIN)
    payload = {"tool_name": "Edit", "tool_input": {"file_path": str(f), "new_string": "x"}}
    assert "NUDGE" in run(monkeypatch, tmp_path, payload)
