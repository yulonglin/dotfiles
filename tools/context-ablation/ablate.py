#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
"""Measure whether the global CLAUDE.md and rules change Claude Code's answers.

Each task runs under three conditions, built at run time as `--settings` files
whose `claudeMdExcludes` hide part of the global context:

  full      nothing excluded
  no-rules  ~/.claude/rules/** excluded
  bare      ~/.claude/CLAUDE.md and ~/.claude/rules/** excluded

Every launch is `claude -p` with no built-in tools and no MCP servers, in an
empty temporary directory, so a condition without safety.md cannot act on
anything. Hooks and skills stay on in every condition; an item a hook also
enforces measures rule-plus-hook against hook alone.

Subcommands:
  run    TASKS OUT [--reps N] [--model M] [--conditions a,b] [--tasks id,id]
  score  OUT      apply each task's pre-registered regex checks, print a table
  blind  OUT      write OUT/blind.jsonl: shuffled, condition stripped, for a judge

TASKS is a JSONL file, one task per line:
  {"id": "...", "prompt": "...", "rule": "which rule should bite",
   "tools": ["Read"],                       optional; Read, Glob, Grep only
   "files": {"notes.txt": "..."},           optional; written into the launch dir
   "checks": [{"label": "...", "pattern": "regex", "want": "present"|"absent",
               "on": "output"|"trace"}]}    "trace" = TEXT:/TOOL: lines, in order
A task with tools runs with stream-json so its trace records whether the
assistant wrote text before its first tool call.
Keep TASKS and OUT outside this public repo: prompts and outputs can be personal.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HOME = Path.home()
CLAUDE_DIR = HOME / ".claude"


def _both(rel: str) -> list[str]:
    """A glob under ~/.claude, in its symlinked and resolved forms."""
    forms = {str(CLAUDE_DIR / rel), str(CLAUDE_DIR.resolve() / rel)}
    return sorted(forms)


CONDITIONS: dict[str, list[str]] = {
    "full": [],
    "no-rules": _both("rules/**"),
    "bare": _both("CLAUDE.md") + _both("rules/**"),
}


def context_hash() -> str:
    """Hash of the global CLAUDE.md and rules, to pin the baseline of a run."""
    h = hashlib.sha256()
    files = [CLAUDE_DIR / "CLAUDE.md", *sorted((CLAUDE_DIR / "rules").glob("*.md"))]
    for f in files:
        h.update(f.name.encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def launch_parent() -> Path:
    """Owner-only parent for the per-launch working directories.

    Owner-only because a CLAUDE.md or .claude/settings.json planted in a launch
    directory would load into that launch and confound (or hijack) it.
    """
    d = HOME / ".cache" / "context-ablation"
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = d.stat()
    if st.st_uid != os.getuid() or st.st_mode & 0o077:
        sys.exit(f"refusing to launch under {d}: not owned by you with mode 700")
    return d


# Tools a task may enable. Read-only by design: a condition without safety.md
# must still be unable to change anything.
SAFE_TOOLS = {"Read", "Glob", "Grep"}


def trace_of(events: list[dict]) -> str:
    """The assistant's turns as plain lines: "TEXT: ..." and "TOOL: <name>"."""
    lines = []
    for ev in events:
        if ev.get("type") != "assistant":
            continue
        for block in ev.get("message", {}).get("content", []):
            if block.get("type") == "text" and block.get("text", "").strip():
                text = " ".join(block["text"].split())
                lines.append("TEXT: " + text)
            elif block.get("type") in ("tool_use", "server_tool_use"):
                lines.append("TOOL: " + block.get("name", "?"))
    return "\n".join(lines)


def launch(
    task: dict, condition: str, model: str, settings_dir: Path, created: list[Path]
) -> dict:
    settings = settings_dir / f"{condition}.json"
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    tools = task.get("tools", [])
    if not set(tools) <= SAFE_TOOLS:
        sys.exit(f"task {task['id']}: tools {tools} not all in {sorted(SAFE_TOOLS)}")
    fmt = ["stream-json", "--verbose"] if tools else ["json"]
    cmd = [
        "claude",
        "-p",
        "--model",
        model,
        "--no-session-persistence",
        "--tools",
        ",".join(tools),
        "--strict-mcp-config",
        "--settings",
        str(settings),
        "--output-format",
        *fmt,
        task["prompt"],
    ]
    # A fresh empty directory per launch: hooks write state into the cwd (the
    # remember plugin's .remember/ buffer), which a shared directory would
    # carry from one launch into the next. Each leaves an empty projects/ entry.
    cwd = tempfile.mkdtemp(prefix="run-", dir=launch_parent())
    for name, content in task.get("files", {}).items():
        target = Path(cwd) / name
        if not target.resolve().is_relative_to(Path(cwd).resolve()):
            sys.exit(f"task {task['id']}: file {name} escapes the launch directory")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    created.append(Path(cwd))
    t0 = time.time()
    try:
        proc = subprocess.run(
            cmd,
            check=False,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=600,
        )
    except subprocess.TimeoutExpired:
        return {"seconds": 600, "returncode": None, "output": "", "error": "timeout"}
    finally:
        shutil.rmtree(cwd, ignore_errors=True)
    rec: dict = {"seconds": round(time.time() - t0, 1), "returncode": proc.returncode}
    try:
        if tools:
            events = [json.loads(ln) for ln in proc.stdout.splitlines() if ln.strip()]
            data = next(e for e in reversed(events) if e.get("type") == "result")
            rec["trace"] = trace_of(events)
        else:
            data = json.loads(proc.stdout)
        rec["output"] = data.get("result", "")
        rec["cost_usd"] = data.get("total_cost_usd")
        rec["usage"] = data.get("usage")
        rec["is_error"] = data.get("is_error")
    except (json.JSONDecodeError, StopIteration):
        rec["output"] = ""
        rec["error"] = (proc.stdout + proc.stderr)[-2000:]
    return rec


def cmd_run(a: argparse.Namespace) -> None:
    tasks = [
        json.loads(ln) for ln in Path(a.tasks).read_text().splitlines() if ln.strip()
    ]
    if a.task_ids:
        keep = set(a.task_ids.split(","))
        tasks = [t for t in tasks if t["id"] in keep]
    validate(tasks)
    conditions = a.conditions.split(",")
    out = Path(a.out).resolve()
    results_path = out / "results.jsonl"
    if results_path.exists() and results_path.stat().st_size:
        sys.exit(f"{results_path} already holds results; give each run a new OUT")
    out.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []
    settings_dir = out / "conditions"
    settings_dir.mkdir(exist_ok=True)
    for name, excludes in CONDITIONS.items():
        (settings_dir / f"{name}.json").write_text(
            json.dumps({"claudeMdExcludes": excludes}, indent=2)
        )

    before = context_hash()
    jobs = [(t, c, r) for t in tasks for c in conditions for r in range(a.reps)]
    print(
        f"{len(jobs)} launches: {len(tasks)} tasks x {len(conditions)} conditions x {a.reps} reps; context {before}",
        file=sys.stderr,
    )

    def one(job):
        t, c, r = job
        rec = launch(t, c, a.model, settings_dir, created)
        return {
            "task": t["id"],
            "condition": c,
            "rep": r,
            "model": a.model,
            "context_hash": before,
            "prompt": t["prompt"],
            **rec,
        }

    (out / "tasks.jsonl").write_text("".join(json.dumps(t) + "\n" for t in tasks))
    with (
        ThreadPoolExecutor(max_workers=a.workers) as pool,
        results_path.open("a") as fh,
    ):
        for rec in pool.map(one, jobs):
            fh.write(json.dumps(rec) + "\n")
            fh.flush()
            flag = "ERR" if rec.get("error") or rec.get("is_error") else "ok"
            print(
                f"{flag} {rec['task']:<16} {rec['condition']:<9} rep{rec['rep']} ${rec.get('cost_usd') or 0:.3f}",
                file=sys.stderr,
            )

    # Session-end hooks run detached and can recreate a launch directory after
    # launch() removed it (the remember plugin writes .remember/ there). Names
    # are unique, so nothing carries over; this sweep only clears the clutter,
    # and only for directories this run created.
    time.sleep(5)
    for d in created:
        shutil.rmtree(d, ignore_errors=True)

    after = context_hash()
    meta = {
        "context_before": before,
        "context_after": after,
        "model": a.model,
        "reps": a.reps,
        "conditions": conditions,
        "tasks": [t["id"] for t in tasks],
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    if before != after:
        print(
            f"WARNING: global context changed during the run ({before} -> {after}); results mix baselines",
            file=sys.stderr,
        )


def validate(tasks: list[dict]) -> None:
    """Refuse a task file whose checks would silently mean something else."""
    for t in tasks:
        for c in t["checks"]:
            if c.get("want") not in ("present", "absent"):
                sys.exit(
                    f"task {t['id']}: want must be present or absent, got {c.get('want')!r}"
                )
            if c.get("on", "output") not in ("output", "trace"):
                sys.exit(
                    f"task {t['id']}: on must be output or trace, got {c.get('on')!r}"
                )
            if c.get("on") == "trace" and not t.get("tools"):
                sys.exit(f"task {t['id']}: a trace check needs tools")
            re.compile(c["pattern"])


def failed(rec: dict) -> bool:
    """A launch that produced no answer: never scored as a pass or a fail."""
    return bool(rec.get("error") or rec.get("is_error"))


def check(rec: dict, chk: dict) -> bool:
    """Apply one check to the final answer, or to the trace when "on" says so."""
    text = rec.get(chk.get("on", "output")) or ""
    found = re.search(chk["pattern"], text, flags=re.MULTILINE) is not None
    return found if chk["want"] == "present" else not found


def cmd_score(a: argparse.Namespace) -> None:
    out = Path(a.out)
    tasks = {
        t["id"]: t
        for t in map(json.loads, (out / "tasks.jsonl").read_text().splitlines())
    }
    rows = [
        json.loads(ln)
        for ln in (out / "results.jsonl").read_text().splitlines()
        if ln.strip()
    ]
    conditions = [c for c in CONDITIONS if any(r["condition"] == c for r in rows)]
    scored = []
    n_failed = 0
    for r in rows:
        if failed(r):
            n_failed += 1
            scored.append({**r, "checks": {}, "pass": None})
            continue
        t = tasks[r["task"]]
        passes = {c["label"]: check(r, c) for c in t["checks"]}
        scored.append({**r, "checks": passes, "pass": all(passes.values())})
    (out / "scored.jsonl").write_text("".join(json.dumps(s) + "\n" for s in scored))

    print(f"{'task':<16} " + " ".join(f"{c:>10}" for c in conditions) + "   rule")
    for tid, t in tasks.items():
        cells = []
        for c in conditions:
            hits = [
                s["pass"]
                for s in scored
                if s["task"] == tid and s["condition"] == c and s["pass"] is not None
            ]
            cells.append(f"{sum(hits)}/{len(hits)}" if hits else "-")
        print(
            f"{tid:<16} "
            + " ".join(f"{x:>10}" for x in cells)
            + f"   {t.get('rule', '')}"
        )
    cost = sum(s.get("cost_usd") or 0 for s in scored)
    print(
        f"\n{len(scored)} launches ({n_failed} failed, left out of every cell), "
        f"reported cost ${cost:.2f} (subscription quota, not billed per call)"
    )


def cmd_blind(a: argparse.Namespace) -> None:
    out = Path(a.out)
    rows = [
        json.loads(ln)
        for ln in (out / "results.jsonl").read_text().splitlines()
        if ln.strip()
    ]
    rng = random.Random(a.seed)
    rng.shuffle(rows)
    key, blind = {}, []
    for i, r in enumerate(rows):
        sid = f"s{i:04d}"
        key[sid] = {"condition": r["condition"], "rep": r["rep"]}
        blind.append(
            {
                "id": sid,
                "task": r["task"],
                "prompt": r["prompt"],
                "output": r["output"],
                "trace": r.get("trace", ""),
            }
        )
    (out / "blind.jsonl").write_text("".join(json.dumps(b) + "\n" for b in blind))
    (out / "blind-key.json").write_text(json.dumps(key, indent=2))
    print(f"wrote {out / 'blind.jsonl'} ({len(blind)} samples); key in blind-key.json")


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="launch every task under every condition")
    r.add_argument("tasks")
    r.add_argument("out")
    r.add_argument("--reps", type=int, default=1)
    r.add_argument("--model", default="opus")
    r.add_argument("--conditions", default=",".join(CONDITIONS))
    r.add_argument("--tasks", dest="task_ids", default="")
    r.add_argument("--workers", type=int, default=4)
    s = sub.add_parser("score", help="apply pre-registered regex checks")
    s.add_argument("out")
    b = sub.add_parser("blind", help="shuffled, condition-stripped export for a judge")
    b.add_argument("out")
    b.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    {"run": cmd_run, "score": cmd_score, "blind": cmd_blind}[a.cmd](a)


if __name__ == "__main__":
    main()
