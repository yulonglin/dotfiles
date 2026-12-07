# Delegation

Main context is for decomposition, dispatch, decisions and synthesis — not file dumps, search output, logs or diffs. Delegate anything whose tool output you need only the conclusion of, before the first bulk read. When in doubt, spawn.

**Delegate**: wide sweeps over many files or unknown locations; bulk reads of logs, transcripts, long diffs, unbounded PDFs; scoped implementation chunks; verbose runs where you need only pass/fail plus failing lines; multi-page web research. An MCP search call (Gmail, Slack, Drive, Bear) is a sweep even when it reads like a lookup: run it in a subagent, or inline only with a narrowed query and a page size of at most 10 (hooks refuse larger). Load the connector skill (`gmail-connector`, `bear` and siblings) before the first search.

**Keep inline**: targeted edits and reads of known paths; short situational awareness (`git status`, `git log -5`); factual verification of anything you are about to state (`verify-before-instructing.md`); and the decision itself. This list is the whole exception; take this posture from the first step of a long session, not once context is full.

Every dispatch states TASK, CONTEXT with explicit paths (agents don't share your context), CONSTRAINTS, and an OUTPUT line capping what comes back. Launch independent agents in one message, one agent per job — never two at the same file. Use the returned result rather than grepping the `.output` file.

**Never spawn an agent to verify your own work.** A real second opinion is a different model family, briefed fresh (`council`); only when no other family resolves, a same-family agent given the artifact alone — name the reader you used. Pick each agent's family by role, in Workflow scripts too: verify, critic and judge stages go to another family, and parallel searchers spread across families when that widens coverage. Foreign-model agents come only from `model-router-wire apply`, never by hand: an unrouted name silently answers from the default Claude model (mechanics: `model-router:delegating-to-models`). A quota or sandbox failure is transient: retry unasked, preferring another family.

**Set `effort` on every Agent call and Workflow `agent()`** — this is the explicit instruction the Agent tool asks for: medium for routine or bounded work, high for hard reasoning, verification, judging or unattended work. Without it a subagent on another model ignores the session's `/effort`.

**Never launch detached work inside a subagent.** Its children are orphaned when the turn ends while the agent reports `completed`, so check the artifact on disk before relaying success. Launch from main context as a backgrounded Task subagent; `run_in_background`, Monitor or `jexp` only when the worker is a process (an experiment, `codex`), never headless `claude -p` as the worker (it bills the shell's API key, not the claude.ai login). Tests that probe Claude Code itself with `claude -p` are fine. Caps and runners: `experiments.md` and the `jobs` skill.

**`isolation: "worktree"` sets cwd but does not rewrite paths in your prompt**, so an absolute path in the brief sends writes to the main tree. Brief worktree agents with repo-relative paths and check `git -C <worktree> status` afterwards.
