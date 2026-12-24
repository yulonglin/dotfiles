# Claude Code Hooks

Hooks for automating task and agent management workflows.

## Available Hooks

### inject_timestamp.sh + elapsed_stamp.sh (time awareness)

**Purpose:** Keep the model clock-aware. `inject_timestamp.sh` (UserPromptSubmit, flag `time.prompt-stamp`) prints `[Now: Thu 2026-08-27 02:40 PDT (UTC-07:00) · 09:40 UTC · 2h13m since your last message]`; the gap clause appears only past `CLAUDE_TIME_GAP_MIN` (10). `elapsed_stamp.sh` (PostToolUse on every tool, flag `time.elapsed-stamp`) emits `[Time check: 25m elapsed in this turn · now …]` as `additionalContext`, because plain stdout on PostToolUse never reaches Claude, at most once per `CLAUDE_TIME_STAMP_INTERVAL_MIN` (5). That in-turn stamp is the piece Ofengenden & Andriushchenko (2026) show agents need most: scrubbing timestamps roughly doubles their elapsed-time error. Shared code and rationale: `lib_time_stamp.sh`. Literature page: https://claude.ai/code/artifact/842dfe8e-e902-416d-86eb-aa7d5042b659

**Zone:** `CLAUDE_LOCAL_TZ` → zone file → `TZ` → `/etc/timezone` → `/etc/localtime` → UTC; an invalid zone warns in the stamp. The zone file is one IANA name: first `~/code/dotfiles-personal/config/local-tz` (the private repo, synced to every machine by `dotfiles-sync`), then `~/.config/claude/local-tz` for a machine without that repo; `CLAUDE_LOCAL_TZ_FILE` replaces both. The Mac's daily `dotfiles-sync` writes the Mac's system zone into the private copy, so a trip reaches the servers within a day with no action; `claude-tz America/New_York` sets it by hand and pushes at once. Never in this public repo, because a committed zone per trip is a location history. A file, not a shell export, because hooks in background jobs never see the shell's environment (the old `CLAUDE_LOCAL_TZ` export in `config/zshrc.sh` silently gave those sessions UTC). macOS ignores the file: its `/etc/localtime` follows travel. Servers stay on UTC at the system level; only the stamp changes.

**Off switches:** `time = off` in `features.conf` (global, or `time.prompt-stamp` / `time.elapsed-stamp` singly); `touch .claude/no-time-stamps` (per repo; use it in model-organism repos, since a stated date is a backdoor-trigger surface); `CLAUDE_TIME_STAMPS=off` (per shell).

**The remember plugin stamps too.** Its UserPromptSubmit hook adds `[HH:MM <zone> — <user>]` (time only, no date). This repo does not change it. For one owner of time, set `"prompt_stamp": "stable"` in `~/.remember/config.json` (keeps the username and remember's 95% context warning) or `"off"` (drops both), per machine.

**Test:** `tests/test_time_stamps.zsh`.

### nudge_computer_use_esc.py (computer use swallowing Esc)

**Purpose:** Claude Code's computer use installs a blocking key-down event tap, its Esc-to-stop hotkey, for as long as the computer-use MCP is connected. A session that stops to wait for the user keeps the tap, and Esc then does nothing in any app on the Mac; a background job held it for five hours on 2026-11-21. At Stop, this hook asks `keytaps --computer-use` whether the tap is live and whether `~/.claude/computer-use.lock` names this session, and if so emits a `systemMessage` telling the user to disconnect computer-use via `/mcp` or end the session. The lock file alone is not used as evidence, because it outlived the tap after a `/mcp` disconnect.

**Diagnose by hand:** `keytaps` lists every process holding a keyboard event tap, marks the ones that can drop keys as BLOCKING, and flags the computer-use lock holder.

**Off switch:** `nudges.computer-use-esc = off` in `features.conf`. **Test:** `tests/test_nudge_computer_use_esc.zsh`.

### verify_subagent_model.py (which model really answered a subagent)

**Purpose:** An agent's label says what was requested, not what answered: a routing name the model-router gateway does not serve is answered by the default Claude model under the foreign label. At SubagentStop this hook reads the agent's transcript, counts the answering model per reply (`message.model` on `type: "assistant"` records, deduplicated by `message.id`; `requestedModel`, `api-request.params.model` and `advisorModel` are the request or a sidecar, not the answer), and compares it with the expected model (sibling `agent-<id>.meta.json` `model`, else `requestedModel`, else frontmatter, resolved through `config/model-router.toml`). Every check is one line in `~/.local/state/model-router/agent-model-checks.jsonl`. A mismatch shows the user a `systemMessage`; a mismatch or a verified non-Claude match is also handed to the main model as `additionalContext` at its next tool call (PostToolUse) or, for mismatches only, at Stop. SubagentStop's own `additionalContext` and `decision` go to the subagent and keep it running, so they are never used, and a background Agent's tool result is written at launch, so PostToolUse on `Agent` cannot carry the verdict.

**Retroactive check:** `verify_subagent_model.py --transcript <agent-…jsonl> [--expect MODEL] [--json]`; exit 0 match, 1 mismatch, 2 usage error, 3 indeterminate.

**Off switch:** `agents.verify-model = off` in `features.conf`. **Test:** `tests/test_verify_subagent_model.py`.

### agent_spawned.sh

**Purpose:** Reminds user to save agent IDs when agents are spawned

**Triggers:** When an agent is spawned with an ID

**Output:**
```
═══════════════════════════════════════════════════
🤖 Agent Spawned: a5b5164
═══════════════════════════════════════════════════

💾 Save this agent for later:
   claude-agent-save a5b5164 <description>

📋 Example:
   claude-agent-save a5b5164 oauth-experiments

📊 Monitor progress: Press Ctrl+T
═══════════════════════════════════════════════════
```

### auto_commit.sh

**Purpose:** SessionEnd trigger that enqueues guarded auto-commit work.

**Behavior:**
- Resolves repo from hook payload and exits fast on opt-out conditions.
- Delegates to `auto_commit_worker.sh` (async by default).
- Honors global disable sentinel and `.no-auto-commit`.

### auto_commit_worker.sh

**Purpose:** Executes auto-commit with safety and cost controls.

**Key safeguards:**
- Depth gate via `AUTO_AGENT_MAX_DEPTH` / `AUTO_AGENT_DEPTH`.
- Per-repo lock, cooldown, and hourly cap.
- Skips gitlinks/submodules and `.claude/worktrees/*` paths.
- Anomaly gating through `custom_bins/ccusage-guard` with weekly pace WARN/STOP states.
- Anomaly STOP is repo-scoped by default (repo disable sentinel).
- Hard projected-limit STOP is global (global emergency sentinel).
- Default backend order is non-Claude (`codex,gemini`); Claude fallback is opt-in.

### check_agent_depth.sh

**Purpose:** `PreToolUse` guard for `Task` delegation depth.

**Behavior:**
- Blocks tool call when `AUTO_AGENT_DEPTH >= AUTO_AGENT_MAX_DEPTH`.
- Intended to cap recursive delegation chains.

### nudge_advisor_skipped.py

**Purpose:** Remind the model when a session changed real files and never consulted the advisor — the stronger reviewer that reads the whole transcript.

**Behavior:**
- `Stop`, once per session, hands the model a reminder as `hookSpecificOutput.additionalContext` when the transcript says the advisor tool was available, the main agent's transcript holds no advisor call, and the session did substantive work — three or more file-modifying operations, or a `git commit` plus at least two. `Write`/`Edit`/`NotebookEdit` and Bash edits (`sed -i`, `tee`, `cat >`, heredoc writes) both count, since auto mode edits through Bash; a plain output redirect does not.
- **Never blocks.** Stop `additionalContext` is non-error feedback: the turn continues once so the model can call the advisor, and the transcript labels it `Stop hook feedback` (hooks docs, Stop decision control). It exits on `stop_hook_active` and writes its once-per-session guard before printing, so it cannot loop. Until 2026-11-21 it printed a user-only `systemMessage`.
- Reads the call from the transcript: the advisor is a server-side tool, recorded as an assistant `server_tool_use` block named `advisor` plus an `advisor_tool_result` (Claude Code 2.1.296, 2026-10-12). No `PostToolUse` marker is used. Detail: `.claude/rules/dotfiles-settings.md`.
- Silent on a small session, a withdrawn advisor tool, a missing transcript or garbage input. The before-work leg of the advisor contract is deliberately unenforced.
- Flag: `nudges.advisor-skipped` (on explicitly, since the `nudges` family is off).

**Tests:** `tests/test_advisor_skipped.py`.

### simplify_mark_dirty.sh / simplify_track_reuse.py / simplify_nudge.sh

**Purpose:** Suggest a `/simplify` pass when the session produced work worth one. Two independent signals feed one `Stop` message; both are soft nudges (`systemMessage`) that never continue the turn.

**Behavior:**
- `simplify_mark_dirty.sh` (`PostToolUse`, `Write|Edit`) touches a per-session marker when a code file changes → "run a quality pass".
- `simplify_track_reuse.py` (`PostToolUse`, `Bash`) tallies *executions* of throwaway scripts in a per-session JSON state file (under a 0700 per-user dir in `TMPDIR` — its contents reach the user as a message). A run whose file is unchanged since the previous run counts as "stable", so edit-run-edit-run debugging never accumulates, and a path that can't be stat'ed is never stable.
- Scratch-ness is judged *relative to the enclosing repo*: `tmp_probe.py` or anything under a `tmp/`/`scratch/` segment qualifies, but a repo or worktree checked out under `/tmp` doesn't turn its own `tests/` into scratch. Commands are followed through `cd`, glued operators, interpreter flags and `uv run`; redirect targets and huge inline programs are skipped.
- `simplify_nudge.sh` (`Stop`) fires when a script hit `CLAUDE_SIMPLIFY_REUSE_RUNS` (default 3) runs with at least one stable run → "promote it into a permanent component" (criteria and destinations: `rules/coding-conventions.md`). Each candidate is nudged once per session.

**Tests:** `test_simplify_reuse.sh`.

### nudge_silent_turn.sh

**Purpose:** Stop a turn from ending with no user-visible text after a human message. Thinking, tool calls and collapsed agent results are invisible to the user, so a silent turn reads as a crash (incident 2026-08-21).

**Behavior:**
- `Stop`, behind `nudges.silent-turn` in `features.conf` (explicitly on). The first stop of a silent turn returns `{"decision":"block"}` with a reason telling the model to answer, give pending status, or restate an agent result.
- One-shot per turn: it returns at once when `stop_hook_active` is set, and a guard file keyed on (session, user message uuid, text) makes the retry pass. If the guard cannot be written, it does not block.
- The turn starts at the last user entry that is neither a `tool_result` nor `isMeta` (skill bodies and cross-session messages land mid-turn as `isMeta`).
- Exempt: `AskUserQuestion`, plan mode and `SendMessage` turns, slash-command, `!` shell-mode and interrupt carriers, reminder-only messages, turns with no assistant activity. Fails open on any parse error.
- Disjoint from `nudge_bg_prose_question.sh`, which needs closing text to inspect.

**Tests:** `test_nudge_silent_turn.sh` (one-shot guarantee, `stop_hook_active`, `isMeta` boundary, uuid key, exemptions, fail-open).

### fix_hook_permissions.sh / patch_ralph_loop_stop_hook.py

**Purpose:** Repair ignored plugin-cache problems before a session uses them.

**Behavior:** Preserves marketplace shell executable bits and converts Ralph Loop 1.0.0's two plain-text successful `Stop` messages into JSON `systemMessage` objects. The Ralph repair validates both exact upstream lines, is atomic and idempotent, and refuses partial or unknown source drift.

**Tests:** `test_patch_ralph_loop_stop_hook.sh`.

## Runtime Policy

Shared config is in `config/ai_automation.sh` (optionally overridden by `~/.claude/ai_automation.local.sh`).

Useful controls:
- `auto-guard` → show current guard state
- `auto-approve [minutes]` → temporary WARN override
- `auto-disable` / `auto-enable` → repo-scoped stop / resume
- `auto-disable --global` / `auto-enable --global` → global emergency stop / resume
- `auto-trace [project]` → generate anomaly trace report

## Hook Integration

### Automatic Integration (If Supported)

If Claude Code supports automatic hook triggering, this would be configured in `settings.json`:

```json
{
  "hooks": {
    "agent_spawned": {
      "command": "~/.claude/hooks/agent_spawned.sh",
      "trigger": "agent_output",
      "pattern": "agentId:"
    }
  }
}
```

### Manual Integration

Until automatic hooks are available, the reminder is built into Claude's behavior via CLAUDE.md conventions — Claude outputs the save commands automatically.

## Adding New Hooks

To add a new hook:

1. Create the hook script in this directory
2. Make it executable: `chmod +x hooks/<name>.sh`
3. Document it in this README
4. Test it manually first
5. Add automatic integration when Claude Code supports it

## Future Hooks

Potential hooks to implement:

- **task_completed.sh** - Celebrates milestone completions
- **session_start.sh** - Shows task list summary on startup
- **agent_completed.sh** - Summarizes agent work and suggests cleanup

## Testing Hooks

Test the agent_spawned hook manually:

```bash
# Simulate agent output
echo "agentId: a5b5164" | ./agent_spawned.sh

# Or with full output
./agent_spawned.sh "Spawning agent... agentId: a5b5164"
```

## Integration with Task Management

These hooks complement the task management system:
- Task lists are scoped per session by Claude Code itself; the shell wrapper deliberately sets no task-list ID (`claude/skills/spawn-session/SKILL.md`). The old `claude-new` / `claude-with` / `claude-last` helpers were removed 2026-08-28.
- CLAUDE.md: Conventions for naming and behavior
- Hooks: Automatic reminders and triggers

Together they create a seamless workflow for managing complex, long-running work.
