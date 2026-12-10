#!/usr/bin/env python3
"""CLI colour nudge: enforces rules/cli-output.md at write time.

PostToolUse(Write|Edit): when the written file is a command a person runs (a
shebang script, or anything under custom_bins/, bin/ or config/aliases/) that
prints to the terminal but shows no sign of styling (no NO_COLOR or TTY check,
no escape codes, no rich or similar), remind the model to add colour, bold,
section headers and spacing per the rule.

Debounced to once per file per day, so an edit series on one script nudges
once. NUDGE only: never blocks, always exits 0.
"""

import hashlib
import json
import re
import sys
import time
from pathlib import Path

DEBOUNCE_DIR = Path.home() / ".cache/claude/nudge-cli-colour.d"
DEBOUNCE_SECS = 24 * 3600
MAX_BYTES = 1_000_000
MIN_OUTPUT_CALLS = 3

# Hook scripts, tests and vendored trees print for machines or not at all.
SKIP_PATH_RE = re.compile(
    r"(^|/)(\.git|\.git-hooks|githooks|hooks|tests?|node_modules|\.venv|archive|fixtures)(/|$)"
)
CLI_PATH_RE = re.compile(r"(^|/)(custom_bins|bin|config/aliases)/")
CODE_SUFFIXES = {"", ".sh", ".zsh", ".bash", ".py", ".ts", ".js"}
OUTPUT_RE = re.compile(
    r"(^|[\s;(|&{])(print|echo|printf)\b|\bprint\(|console\.log\(|\b(typer|click)\.echo\(",
    re.MULTILINE,
)
STYLED_RE = re.compile(
    r"NO_COLOR|isatty|-t 1\b|\\e\[|\\033\[|\\x1b\[|\\u001b\[|%F\{|%B|\brich\b"
    r"|colorama|termcolor|chalk|picocolors|\bpaint\(|tput (setaf|bold)"
)


def target(data: object) -> tuple[str, str]:
    """Return (path, post-write content), or ('', '') when not applicable."""
    if not isinstance(data, dict):
        return "", ""
    inp = data.get("tool_input") or {}
    if not isinstance(inp, dict):
        return "", ""
    path = inp.get("file_path") or ""
    if not path or SKIP_PATH_RE.search(path):
        return "", ""
    if Path(path).suffix not in CODE_SUFFIXES:
        return "", ""
    content = inp.get("content") or ""
    if not content:
        try:
            content = Path(path).read_text(encoding="utf-8", errors="replace")[:MAX_BYTES]
        except OSError:
            return "", ""
    return path, content


def needs_nudge(path: str, content: str) -> bool:
    is_cli = content.startswith("#!") or bool(CLI_PATH_RE.search(path))
    if not is_cli:
        return False
    if len(OUTPUT_RE.findall(content)) < MIN_OUTPUT_CALLS:
        return False
    return not STYLED_RE.search(content)


def debounced(path: str) -> bool:
    """True when this file was nudged within the window. Fails open."""
    try:
        DEBOUNCE_DIR.mkdir(parents=True, exist_ok=True)
        marker = DEBOUNCE_DIR / hashlib.sha1(path.encode()).hexdigest()
        if marker.exists() and time.time() - marker.stat().st_mtime < DEBOUNCE_SECS:
            return True
        marker.touch()
    except OSError:
        pass
    return False


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)
    path, content = target(data)
    if not path or not needs_nudge(path, content) or debounced(path):
        sys.exit(0)
    name = path.rsplit("/", 1)[-1]
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": (
                f"NUDGE: {name} is a command a person reads, and it prints with no "
                "styling. Per rules/cli-output.md, give it colour for state "
                "(green ok, yellow warning, red failure), bold names, a bold "
                "coloured header per section (one emoji where it helps), blank "
                "lines between sections and aligned columns, all only when stdout "
                "is a TTY and NO_COLOR is unset. Skip this if its output is for "
                "machines only."
            ),
        }
    }))
    sys.exit(0)


if __name__ == "__main__":
    main()
