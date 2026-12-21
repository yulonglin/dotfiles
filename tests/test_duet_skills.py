"""Tests for custom_bins/duet-skills: folding, path rewrites, frontmatter and the real config."""

import subprocess
import sys
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "custom_bins" / "duet-skills"


def run(*args, cwd=REPO):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, cwd=cwd)


def frontmatter(text):
    assert text.startswith("---\n")
    return yaml.safe_load(text[4 : text.index("\n---\n", 4)])


def make_fixture(tmp_path, config, skill_md, references=None, checklists=None):
    skills = tmp_path / "skills"
    (skills / "demo" / "references").mkdir(parents=True)
    (skills / "demo" / "SKILL.md").write_text(skill_md)
    for name, text in (references or {}).items():
        (skills / "demo" / "references" / name).write_text(text)
    lists = tmp_path / "checklists"
    lists.mkdir()
    for name, text in (checklists or {}).items():
        (lists / f"{name}.md").write_text(text)
    cfg = tmp_path / "skills.toml"
    cfg.write_text(config)
    return ["--config", str(cfg), "--skills-dir", str(skills), "--checklists-dir", str(lists), "--out", str(tmp_path / "out")]


SKILL = """---
name: demo
description: "Demo skill: it says \\"hi\\"."
disable-model-invocation: true
---

# Demo

Read `~/.claude/skills/demo/references/guide.md` first, then references/guide.md again.
The standard is in `~/.claude/checklists/writing.md`; see also ~/.claude/checklists/presentation.md and `~/.claude/rules/delegation.md`.
"""


def test_folds_references_and_checklists(tmp_path):
    args = make_fixture(
        tmp_path,
        '[skills.demo]\nchecklists = ["writing"]\nnote = "No Task tool here."\n',
        SKILL,
        references={"guide.md": "# Guide\n\n## Step one\n\n```\n# not a heading\n```\n"},
        checklists={"writing": "# Writing\n\n## Be clear\n"},
    )
    result = run(*args)
    assert result.returncode == 0, result.stdout + result.stderr
    text = (tmp_path / "out" / "demo" / "SKILL.md").read_text()

    meta = frontmatter(text)
    assert meta == {"name": "demo", "description": 'Demo skill: it says "hi".'}
    assert "~/.claude" not in text and "references/" not in text
    assert "Read the guide reference (appended below) first" in text
    assert "The standard is in the writing checklist (appended below)" in text
    assert "the presentation checklist (Claude Code only)" in text
    assert "the delegation rule (Claude Code only)" in text
    assert "> **In Claude Duet:** No Task tool here." in text
    assert text.count("## Appendix: guide") == 1
    assert "## Appendix: writing checklist" in text
    assert "### Step one" in text and "### Be clear" in text
    assert "\n# not a heading\n" in text  # fenced code is left alone


def test_missing_reference_fails_and_writes_nothing(tmp_path):
    skill = SKILL.replace("references/guide.md", "references/gone.md")
    args = make_fixture(tmp_path, "[skills.demo]\n", skill)
    result = run(*args)
    assert result.returncode == 1
    assert "gone.md" in result.stdout
    assert not (tmp_path / "out" / "demo").exists()


def test_long_description_fails(tmp_path):
    args = make_fixture(tmp_path, f'[skills.demo]\ndescription = "{"x" * 1100}"\n', SKILL)
    result = run(*args, "--check")
    assert result.returncode == 1
    assert "over 1024" in result.stdout


def test_unknown_skill_is_a_usage_error(tmp_path):
    args = make_fixture(tmp_path, "[skills.demo]\n", SKILL)
    assert run(*args, "nope").returncode == 2


def test_real_config_builds_clean(tmp_path):
    result = run("--out", str(tmp_path))
    assert result.returncode == 0, result.stdout + result.stderr
    built = sorted(p.parent.name for p in tmp_path.glob("*/SKILL.md"))
    assert built, "no skills built"
    for path in tmp_path.glob("*/SKILL.md"):
        text = path.read_text()
        meta = frontmatter(text)
        assert set(meta) == {"name", "description"}
        assert meta["name"] == path.parent.name
        assert len(meta["description"]) <= 1024
        assert "~/.claude/" not in text, path
