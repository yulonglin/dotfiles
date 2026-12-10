---
name: jobs
description: "Submit experiments or agent jobs with resource limits (Pueue queue with cgroup caps: `jexp`, `jagent`), check queue status, pause or resume workloads, troubleshoot a slow machine or sandbox failures. For work over ~2 GB RSS or ~1 h, not pure API fan-out."
---

# Job Management (Pueue + systemd)

Local job queue with cgroup-enforced CPU/memory limits.

**Not every job belongs here**: this queue is for memory-heavy or long-lived work (>~2 GB RSS or >~1 h). Pure API fan-out (monitor/judge passes, rollout batches throttled by `max_connections`) runs via Bash `run_in_background` from main context instead — pueue's cgroup caps buy nothing for API-bound work and the queue only adds latency behind whatever else is running (`rules/experiments.md`). **Never launch detached work from inside a subagent**: it is orphaned when the subagent's turn ends (`rules/delegation.md`).

## Commands

| Command | What it does |
|---------|-------------|
| `jexp <cmd>` | Submit experiment (resource-capped, API keys auto-loaded) |
| `jagent <cmd>` | Submit agent job (resource-capped, API keys auto-loaded) |
| `jclaude <args>` | Headless claude --print through agent queue |
| `jls` | Queue status |
| `jlog [id]` | Job output (falls back to the unit's journal when pueue captured none) |
| `jfollow <id>` | Stream live output |
| `jwait <id...>` | Block until tasks finish; exit 0 only if all succeeded |
| `jkeys` | Write/refresh the mode-600 API-key file for the current repo |
| `jpause <group\|all>` | Pause group |
| `jresume <group\|all>` | Resume group |
| `jkill <id>` | Kill job |
| `jclean` | Remove completed |
| `jwatch` | Live dashboard |
| `jtop` | Status + cgroup usage |
| `jguard` | Memory pressure check |

## Automatic API-key loading (2026-08-27)

direnv/bws never resolves inside systemd user units, so pueue jobs used to start keyless and die on auth. `jexp`/`jagent` now handle this automatically: on submit they find (or create, from the repo's main-checkout `.envrc` via `direnv exec`) a mode-600 key file under `~/.local/state/jkeys/`, and the job execs through `jkeys exec`, which sources it. Nothing to wrap manually — a bare `jexp python foo.py` just works.

- Opt out: `JEXP_NO_KEYS=1 jexp <cmd>`. Override the file: `JEXP_KEY_FILE=<path>`.
- The key file is a snapshot — re-run `jkeys` after rotating keys.
- Outside a git repo (or a repo without `.envrc`) the shim is skipped silently.

## Where job output lives

`jrun` submits via `systemd-run --pipe --same-dir`, so the job's stdout/stderr lands in **pueue's log** (`jlog <id>`) and the job runs in the **submission cwd**. For tasks submitted before 2026-08-27 output went only to the journal; `jlog` detects that (pueue log holding only systemd-run status lines) and automatically appends `journalctl --user -u jrun-*/run-uNNN.service -o cat`.

## Groups

| Group | Use | Parallel | CPU | Memory |
|-------|-----|----------|-----|--------|
| experiments | ML training, heavy compute | 3 | per resources.conf | per resources.conf |
| agents | Claude Code, Codex CLI | 3 | per resources.conf | per resources.conf |

Parallel=3 because most jobs are API-bound (at 1, ~10 independent jobs serialised for an hour on 2026-08-27). `config/resources.conf` is the source of truth and `deploy.sh --pueue` applies it; `jrun` also applies it when it self-heals a missing group. For a memory-heavy stage (USACO-style sandboxes, big `.eval` readers), drop it live first: `pueue parallel 1 --group experiments`, restore after.

## Common Scenarios

**Run an experiment:** `jexp python train.py --epochs 100`

**Machine feels slow:** `jguard` to check pressure, `jpause experiments` to free resources

**Multiple agents:** `jagent claude --print "review src/"` — queued if slots full

**Chain on completion:** `jwait 12 13 && python analyze.py`

**Scale up:** Edit `config/resources.conf`, run `./deploy.sh --pueue`

## Troubleshooting

| Problem | Fix |
|---------|-----|
| Job dies instantly with auth error | Should no longer happen (keys auto-load); if it does: `jkeys` in the repo, check `jkeys path` file exists and lists the right names, ensure `JEXP_NO_KEYS` isn't set |
| `jlog` shows only "exit 1" / status lines | Pre-2026-08-27 task — `jlog <id>` now appends the journal automatically; raw fallback: `journalctl --user -u run-uNNN.service -o cat` |
| `systemd --user not available` | `loginctl enable-linger $(whoami)` |
| Memory limits silently ignored | `sudo systemctl set-property user-$(id -u).slice Delegate=yes` |
| pueued not running | `systemctl --user start pueued` |

## Memory caps: never `MemoryHigh` as the safety limit

Any reader or analysis process expected past ~2 GB RSS runs under `capped -- <cmd>` (`custom_bins/capped`), which applies `MemoryMax`, takes an exclusive lock so only one heavy reader runs per box, and fails closed rather than running uncapped. Full-file log parsers cost order-30× file size in RSS — stream per-sample where the API allows.

`MemoryHigh` throttles rather than kills, and with `MemorySwapMax=0` a runaway sits between High and Max indefinitely instead of dying. Measured 2026-08-18: a 2 GB allocation under `MemoryMax=256M` survived past 90 s with High at 80% and 95%; without High it was killed in ~1 s. A cap that hangs is worse than no cap, because nothing reports the stall.

Disk is shared across sessions: bulk pulls (Modal volumes, HF snapshots) target a data volume or a checked path, never the root fs, and a free-space watchdog runs whenever a long job is in flight.

## Check group parallelism before a fan-out

A serial group turns N independent jobs into N× wall-clock, and this is invisible in `pueue status` unless you read the group header — run `pueue group` first. Measured 2026-08-27: ~10 independent API-bound jobs sat an hour behind `experiments` at `parallel=1`. Both groups default to 3 now (`config/resources.conf`, applied by `deploy.sh --pueue` and by `jrun`'s group self-heal). Drop it live for a memory-heavy stage: `pueue parallel 1 --group experiments`.

## `excludedCommands` does not do what its entries look like they do

Verified on Claude Code 2.1.237 (2026-08-20): a **bare-word** entry compiles to an **exact-string** matcher against the whole command line, so `"pueue"` matches only the literal command `pueue` and never `pueue status` — measured, bare `pueue` printed the queue while `pueue status` died sandboxed on "Failed to initialize client". The prefix form `"pueue:*"` is what matches an invocation with arguments — `permissions.md` documents `:*` as equivalent to a trailing ` *`, and it is measured working here: `git ls-remote origin HEAD` and `ssh -T git@github.com` both succeed sandboxed against `git:*`/`ssh:*`, though both need TCP/22 and a raw socket to `github.com:22` is blocked. Thirteen entries use it (`gh` `git` `docker` `ssh` `scp` `sftp` `rsync` `tmux` `pueue` `systemctl` `ps` `top` `pgrep`); the rest are still bare words and still inert with arguments. **`ps`/`top`/`pgrep` are in the live `~/.claude/settings.json` but not in the committed one** — that file carries a machine-local diff on any box that has not yet run the managed-drop-in migration, so a merge touching it would abort there; read the live file, not `git show`, to see what is actually enforced.

Note `git pull`/`merge`/`stash` still need `dangerouslyDisableSandbox: true` despite `git:*` — that is the runtime `denyWithinAllow` in the table below, not a matcher problem. If `systemd --user` is unavailable: `loginctl enable-linger $(whoami)`. If memory limits are silently ignored: `sudo systemctl set-property user-$(id -u).slice Delegate=yes`.

## Sandbox failure modes

| Symptom | Reality | Fix |
|---|---|---|
| Temp writes fail | `/tmp` is restricted | `$TMPDIR` (`/tmp/claude/`) or project-local `./tmp/` |
| Heredoc (`<<EOF`) in a command | The shell writes its temp file to a denied path → **empty commit message**, failed commit | `mkdir -p "$TMPDIR" && printf '%s\n' "subject" "" "body" > "$TMPDIR/msg.txt" && git commit -F "$TMPDIR/msg.txt"`. `-m` is fine for one-liners |
| Background job writing `$CLAUDE_JOB_DIR/tmp/…` | Writes under `~/.claude/jobs` are denied, so the redirect **silently creates nothing** and `git commit -F` then fails with "could not read log file" | Use `$TMPDIR` with a job-unique name (`$TMPDIR/<jobid>-commit-msg.txt`) |
| `git pull`/`merge`/`stash` → "Read-only file system" or "unable to unlink" | Runtime `denyWithinAllow` on `config/`, `.claude/settings.json`, `.claude/skills/`, injected by Claude Code and not user-configurable — `git` being in `excludedCommands` does not help | Retry immediately with `dangerouslyDisableSandbox: true`. Do not reach for patch files or sparse checkout |
| Phantom dotfiles in `git status`/`ls -la` as `crw-rw-rw- … 1, 3 … nobody` | **Linux bubblewrap only** — denied paths are masked by bind-mounting `/dev/null` over them. Not repo content; `git fetch`/submodule ops hit "Permission denied" on them (e.g. `.gitmodules`). macOS Seatbelt does not do this | Confirm with `find . -maxdepth 2 -type c`. Never `git add -A`. If a git op genuinely needs the masked path, `dangerouslyDisableSandbox: true` |

## Running Claude sessions on hn from the Mac

Start the Mac session in the project's own repo, not in dotfiles or `~/scratch`, so the project's CLAUDE.md loads and `/resume` groups it with that project. Projects on hn live under `/home/yulong/code/<repo>`; there is no `~/projects/*/code` there. Always give remote paths absolute: a `~` typed on the Mac expands to `/Users/yulong` before `ssh` or `rex` sends it.

Start a background session on hn with `ssh hn 'cd <dir> && claude --bg -n <name> "<prompt>"'`, and continue a stopped one with `claude --bg --resume <full-session-uuid> "<message>"` run from the session's own worktree. From the Mac, `ssh` needs `dangerouslyDisableSandbox: true`, because the sandbox denies reads of `~/.ssh/id_*`. `claude agents` refuses piped output ("requires an interactive terminal"), so list sessions with `claude agents --json | jq` and read one with `claude logs <id>`. These sessions log in through claude.ai and draw on the Claude Code plan's usage limit; several tracks at once can hit it and pause together (6 Dec 2026).

Rex reaches hn's Rex server as `hn-rex` (`rex -S hn-rex ls`). It adds reading another pane's screen (`rex capture`) and typing into it (`rex send`), which suits interactive sessions in Rex panes. For `claude --bg` work, `ssh` is simpler. `rex:*` is in `sandbox.excludedCommands` since 8 Dec 2026 (`a3845dc3`), because the sandbox blocks Rex's local server socket. Unverified that it takes effect: on 2.1.340 in a background job, bare `ssh hn …` still died sandboxed ("connect … port 22: Operation not permitted") although the live settings list `ssh:*`, so until a fresh session shows `rex -S hn-rex ls` working sandboxed, keep using `dangerouslyDisableSandbox: true` for `rex` and `ssh`. To open an interactive Claude in the existing `hn` Rex session instead of a new one: `rex -S hn-rex run -s hn -c /home/yulong/code/<repo> --interactive -- claude` (`--interactive` because `claude` on hn comes from zsh config; add `--split=right` to sit beside the current pane). The old `hn` host entry on port 7297 was dead and was removed on 6 Dec 2026; if a stored host refuses connections, run `rex hosts check` before concluding Rex is down.

## Sessions sharing one task list

Tasks from unrelated repos appearing together is an environment-inheritance problem, not a Claude Code bug. The wrapper deliberately sets no `CLAUDE_CODE_TASK_LIST_ID` — Claude Code scopes per session on its own (683 `session-<id>` lists vs 11 wrapper-made ones, measured 2026-08-28). The stubborn source is the **daemon**: `claude agents` sessions are spawned by `claude daemon run`, which captured its environment once at start and keeps handing that copy out for its whole lifetime, so no shell fix or re-source reaches it. Diagnose by reading `/proc/<pid>/environ` across `pgrep -f claude` with `ps -o lstart=`, never by inference. Full mechanism, the bash/`local +x` trap, and the daemon restart: `references/task-list-scoping.md`.
