# Light trim of the always-loaded instruction tier

Read-only proposal against worktree `heading-style` (HEAD b7d5b5d4). No repo file was edited. Byte savings are exact: each cut's old and new text were measured with `len(bytes)` by `/tmp/claude-501/prune/cuts.py` and `/tmp/claude-501/prune/extra.py`, and each old string was found exactly once in its file. Two cuts were measured another way: the heading paragraph by its line number (`communication.md:9`, 628 B), and the two "(observed …)" drops in `fix.py`. File sizes come from `wc -c`. Each cut that relies on a hook was checked as wired in `claude/settings.json` (and `features.conf` where gated).

**Scope.** "Always-loaded" here means `claude/CLAUDE.md`, `claude/rules/*.md`, repo `CLAUDE.md`, and the repo `.claude/rules/*.md` files that have no `paths:` frontmatter. `.claude/rules/model-router-gateway.md` (9,090 B) has `paths:` frontmatter, so it loads on demand. It is excluded from the totals and used only as a place to move text to.

**Columns.** *Verdict* is keep, trim, drop, move-to, or rethink. *Purpose test* asks what the rule is for and whether strong exemplars do it: strong ML papers such as Alignment Faking (Greenblatt et al. 2024, "AF" below), Greenblatt and Zvi posts, and codebases such as Rust std and SQLite. A rule that fails the purpose test gets **rethink** even when it duplicates nothing. Rethink rows save 0 B, because the fix is a wording decision for Yulong. **The exemplar claims come from memory and were not checked against the sources.**

**Constraints from `tests/test_memory_tier_budget.py`.** The two `claude/CLAUDE.md` lines containing "IMPORTANT NOTE" and "Use existing code" must stay byte-identical (test lines 97-106). `communication.md` must still name `` `evidence-packs` `` (line 133), and `safety.md` must still point at the jobs skill. No proposal below touches any of these. A search of the other tests that reference rule files (`test_pre_commit_always_on_guard.sh`, `test_context_review.py`, `test_approval_classifier_context.py`, `test_profile_defaults.sh`, `test_claude_config_sync.sh`) found no assertion on any string these cuts remove.

## Totals

| Tier | Before (B) | After (B) | Saved |
|---|---|---|---|
| Global: `claude/CLAUDE.md` + `claude/rules/*.md` | 37,733 | 34,678 | 3,055 (8.1%) |
| Repo: `CLAUDE.md` + `.claude/rules/` (always-loaded) | 15,590 | 10,732 | 4,858 (31.2%) |
| **All always-loaded** | **53,323** | **45,410** | **7,913 (14.8%)** |

The total is just under the 15% floor, after the self-check reduced or reclassified three cuts (B2, G2, S2). If `model-router-gateway.md` (path-scoped) is counted, the before figure is 62,413 B.

The global tier is mostly unique text, so it gets a light trim. Most of the duplication sits in the repo tier.

## claude/CLAUDE.md (4,515 → 4,382)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "A same-family subagent usually echoes rather than catches…" | drop | pass (purpose kept in owner) | :7; owner copy is `rules/delegation.md:13` "Never spawn an agent to verify your own work… different model family (`council`)" | 133 |
| "a small real slice end-to-end (`limit=3-5`)" | **rethink**: pick one pilot size; one option is "…not just unit tests (pilot gates: `experiments.md`)" | **fail as written**: `limit=3-5` contradicts the two-stage gate, and no other file has `limit=3-5` | :38 vs `rules/experiments.md:3` (`n=1–2`, then `n≥4`) and `checklists/experiments.md:9-15` | 0 |
| "Each project's CLAUDE.md ends with `## Learnings`… under 20, pruned past two weeks" | **rethink** | **fail**: two conflicting standards | :45 vs repo `CLAUDE.md:75` ("byte ceiling… not an entry count", "outlives about a week"). Pick one and point the other at it. | 0 |
| "IMPORTANT NOTE…" and "Use existing code…" | keep | pass | protected by `tests/test_memory_tier_budget.py:97` | 0 |
| BLUF sandwich, state confidence, red-line section | keep | pass (Greenblatt posts open with a TL;DR and give calibrated %) | :21-33, unique | 0 |
| "Use ASD-STE100 Simplified Technical English where it fits" | keep | weak pass: no exemplar writes STE, but "where it fits" hedges it | :33 | 0 |

## claude/rules/communication.md (9,837 → 8,922)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "A heading is a plain label, or a claim…" (full paragraph) | trim → one-sentence rule plus pointer to `presentation.md` § Headings | pass (AF uses plain "Setup"/"Methods" labels and claims only in results) | :9 restates `checklists/presentation.md:30-38`; this is the class that caused tonight's failure. **The owner copy also needs a fix**: `presentation.md:32` still opens "Every heading is either a claim… or a question", which contradicts its own :36 and fails the same purpose test. | 415 |
| "copied from the source, Wilson for… bootstrap over the unit of analysis…" | move-to `checklists/results-analysis.md:11`; keep the requirement (95% interval, caption names type and n, never invent) | pass | :11; `results-analysis.md:11` already owns unit of analysis and cluster bootstrap, and :21 mentions Wilson | 144 |
| "A passage carrying three or more numbers with intervals is a figure…" | **rethink** → "is a figure or a table" | **fail**: strong ML papers (AF; *Attention Is All You Need*, Table 2) put multi-number comparisons in tables, and Greenblatt states several numbers inline | :11 vs `presentation.md:15` ("Values a reader looks up exactly stay in a table") | 0 |
| "Tooling and style: `house-plots` for papers, `dataviz` for artifact pages." | drop | pass | :11; the `house-plots` skill description already routes Artifact charts to `dataviz` | 75 |
| "Communicate a result with a diagram, a plot and a transcript… status updates…" | **rethink** scope: keep for results pages and papers, drop "status updates" | partial fail: AF Fig. 1 does open with a setup diagram, but Zvi and Greenblatt updates never carry a Mermaid flowchart | :13; transcript part matches `presentation.md:83`, diagram part matches `presentation.md:27-28` | 0 |
| "Links between notes stay wikilinks." | drop | pass | :13 duplicates `rules/vault-deliverables.md:11` | 36 |
| "Links and paths never touch trailing punctuation (see the path rule below)." | drop | pass | :15 duplicates :41 in the same file | 76 |
| "A turn that ends silent is blocked once by `nudge_silent_turn.sh`" | drop | pass (a hook enforces it) | :40; enforced by `claude/hooks/nudge_silent_turn.sh`, wired at `claude/settings.json:713` and on at `claude/hooks/features.conf:46`. The rule sentence before it stays. | 80 |
| "the shell answers `command not found: --force-with-lease`… (2026-09-12)" | trim the anecdote | pass | :44; the rule ("written multiline") already encodes the lesson | 89 |
| "One paragraph is ONE line in `.md` files" | keep | pass for its purpose (Bear and phone readers soft-wrap). Rust std and SQLite hard-wrap source docs, but they are not read on a phone. | :5 | 0 |
| "Never write 'arm'; say condition." | keep | pass as house vocabulary only: RCT and bandit papers use "arm" as a standard term | :21 | 0 |
| Markers, model attribution, stale items, bundled questions, habits list | keep | pass (unique; SQLite and Rust RFCs mark superseded items explicitly) | :17-44; no other copy found by `rg` across `claude/` | 0 |
| Missing blank line before "## Behavioural instructions…" | fix (format only) | n/a | :44-45 | 0 |

## claude/rules/delegation.md (4,336 → 3,366)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "When in doubt, spawn." / "The keep-inline list is the whole exception" | **rethink** | **fail**: it inverts the harness's own Agent-tool guidance ("When in doubt, don't spawn"; handoffs drop detail; a same-family agent echoes). The purpose (keep the main context clean) is real; the blanket default is not. | :3, :23 vs the Agent tool description in the system prompt | 0 |
| "(a delegated lookup is exactly the hallucination vector `verify-before-instructing.md` closes)" | drop | pass | :9 duplicates `rules/verify-before-instructing.md:14` | 95 |
| "inline only with a narrowed query and a page size of at most 10 — … refuse anything larger" | trim → "(hooks cap any inline page)" | pass (a hook enforces it) | :7; `claude/hooks/block_bulky_mcp_search.sh:17,42-45` enforces the limit, and its deny message gives the fix. It is wired at `claude/settings.json:486`, with `guard_bear_mcp_args.sh` at :496. | 121 |
| "A non-Anthropic `model:`… silently answers from the default Claude model…" | move-to `skills/council/SKILL.md:168-170` (already holds it, including the warning that a model ID the router does not serve silently falls back to Claude at :170); repoint `skills/openrouter-fusion/SKILL.md:8`, which calls delegation.md "the authority" | pass | :13; also `.claude/rules/model-router-gateway.md:21` ("Never hand-edit… generated agent files") | 367 |
| "Without it a subagent… (measured 2026-11-18 on Claude Code 2.1.327)" | drop the provenance sentence | pass | :17; the instruction "set `effort` on every Agent call" stays | 206 |
| "This governs only who does delegated work: a test that probes… `claude -p`" | move-to `.claude/rules/model-router-gateway.md` (path-scoped to `tests/test_model_router*`) | pass | :19; repo-specific carve-out | 181 |
| Dispatch brief (TASK/CONTEXT/…), no detached work in subagents, worktree paths | keep | pass | :11, :19, :21; owner copy (`skills/jobs/SKILL.md:10` and `skills/research-loop/SKILL.md:168` point here) | 0 |

## claude/rules/experiments.md (1,242 → 974)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "Pilot in two stages… which is where those failures first appear…" | trim to the gate alone | pass | :3 near-verbatim copy of `checklists/experiments.md:9-15` | 126 |
| "; never detached inside a subagent (`delegation.md`)" | drop | pass | :7 duplicates `rules/delegation.md:19` | 52 |
| "The runner-by-shape table is in the checklist; commands and caps…" | drop | pass | :7 duplicates the pointer at :9 and `checklists/experiments.md:59` | 90 |
| Spend gate, `/workspace` outputs | keep | pass | :5 (copy at `checklists/experiments.md:31`, but this is a gate on spending money, so it stays always-loaded); `/workspace` is unique | 0 |

## claude/rules/sensitive-content.md (2,482 → 2,134)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "The configured `fallbackModel` does **not** absorb the switch… routed by refusal category…" | trim to one clause; move the mechanism to `docs/terminal-and-dev-tools.md` | pass | :9; this explains CLI internals, while the behaviour ("keep writing normally… statusline names the model") stays. `rg model_refusal_fallback` finds no other copy, so move it rather than delete it. | 276 |
| "(observed 2026-09-06)" ×2 | drop the dated provenance | pass | :7, :9 | 72 |
| Payload stays in files; analysis in reply | keep | pass | :3-5, unique | 0 |

## claude/rules/background-jobs.md (2,756 → 2,615)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "The tool is deferred, so load it first with `ToolSearch`…" | drop | pass | :5; the harness lists deferred tools and says how to load them | 84 |
| "The escape hatch is not asking in prose — it is not asking…" | trim the wording to "A scoped, low-risk, reversible decision needs no question: take the default, state the assumption, and keep working." Keep :16 ("security-sensitive… on conflict, ask") unchanged, since no other file has it. | pass | :14 near-duplicate of `claude/CLAUDE.md:16` ("commit and run… take the reversible option") | 57 |
| Closing marker, `needs input:`, worktree git-guard list | keep | pass | :3, :7-12, :18-23; `skills/session-sweep/SKILL.md:37` reads the marker; `rg` finds the git-guard list nowhere else | 0 |

## claude/rules/vault-deliverables.md (2,362 → 2,181)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "Place it where the layout hook allows: research under `research/<topic>/`…" | drop | pass (a hook enforces it) | :7; `claude/hooks/inject_vault_layout.sh:32-33` injects the layout, and `block_vault_structure.sh:85` enforces it. They are wired at `claude/settings.json:619` and :353. Keep the index-note sentence. | 181 |
| Bear-first, one home, unique filenames, wikilinks | keep | pass | :3-11 | 0 |

## claude/rules/coding-conventions.md (4,123 → 4,024)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "Available: `rg` `fd` `fzf` `bat`… usage detail in `fast-cli`" | trim → pointer to `fast-cli` plus `any2md` | pass | :33; the `skills/fast-cli/SKILL.md:3` description lists the same tools | 99 |
| "Deliver as commit → push → PR → review → merge" | **rethink** scope | **fail as a blanket rule**: SQLite commits straight to trunk, and this repo's `CLAUDE.md:7` allows direct pushes to main, while `communication.md:37` says to make no unprompted PR suggestions on personal repos. These three conflict. | :23 | 0 |
| Language table, zsh idioms, promote-after-three | keep | pass (rule of three; ripgrep and cargo pick tools this way) | :11-35, unique | 0 |

## claude/rules/research-core.md (1,582, unchanged), safety.md (3,646, unchanged), verify-before-instructing.md (852, unchanged)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| research-core red lines (reviewer test, circularity, separation, report all, pre-specified) | keep | pass (AF releases full transcripts; registered-report practice) | These duplicate `results-analysis.md:62,112,122-126` and `experiments.md:76`, but **by design**: `checklists/README.md:16` names this file the always-loaded owner of the red lines | 0 |
| safety.md, all sections | keep | pass | unique; the secrets paragraph :21 is the owner, and the repo `CLAUDE.md:11` copy is trimmed instead | 0 |
| verify-before-instructing.md | keep | pass | owner of the "verify in main context" rule | 0 |

## CLAUDE.md, repo (11,089 → 8,483; test ceiling is 11,100)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "`claude/settings.json` is the global source of truth… verify… keys" | drop | pass | :10 duplicates `.claude/rules/dotfiles-settings.md:3-12`, which is always loaded in the same sessions | 259 |
| "`init`, `set`, `edit`, `ls`, `get`… backed by **Bitwarden…**" | trim the subcommand list | pass | :11; `secrets` prints its own status, and the trust model is owned by `safety.md:21` | 90 |
| "Keys are NOT exported into every shell (supply-chain defense…)" | drop | pass | :11 duplicates `rules/safety.md:21` | 144 |
| "Specs, plans and reports are Artifacts… native comments… `replace with:`" | trim to the repo-only part (publish from committed HTML, `ARTIFACTS.md`) | pass | :13 duplicates `claude/CLAUDE.md:45` | 201 |
| "`catalog` maps which skill routes where." | drop | pass | :14 duplicates `claude/CLAUDE.md:45` | 41 |
| "Verification is a design problem… EnterPlanMode. Checklist: …" | trim to one line | pass | :16 near-verbatim copy of the `verification-planning` skill description, which loads every session | 169 |
| "Plot with the house style… `import style as house`… native SVG…" | trim → pointer to `house-plots` | pass | :12 duplicates the `house-plots` skill description and `skills/house-plots/SKILL.md:14,18,26-28` (native SVG, `tokens.json`, `import style as house`) | 224 |
| Row "Convey standards" | drop | pass | :22 duplicates :14 and `claude/CLAUDE.md:43` | 67 |
| App-picker row: "`--audit` diffs… `--excluded` lists…" | trim; flags are documented in the script header | pass | :26 vs `custom_bins/app-picker:12-27` | 200 |
| Picker row: "that makes fd 0 a pipe and forces crossterm…" | trim the explanation, keep "Never pipe items on stdin" | pass | :27 vs `docs/tui-tools.md:99` | 74 |
| `project-hub` row subcommand list | trim to the name plus skill | pass | :31; `skills/server-storage-tiering/SKILL.md:45` owns `project-hub` and the layout | 124 |
| Row "Run an experiment with resource caps" (`jexp`) | drop | pass | :33 duplicates `rules/experiments.md:7` and `skills/jobs/SKILL.md:10` | 115 |
| Row "Check or repair hard-wrapped Markdown" | drop | pass | :34 duplicates `rules/communication.md:5` | 127 |
| "Global behavioral rules → `~/.claude/rules/*.md`…" | drop | pass | :48 duplicates `claude/CLAUDE.md:45` | 91 |
| "A superset 'personal branch' was rejected…" | drop (decision history) | pass | :67; the rule before it encodes the lesson, and git log keeps the history | 105 |
| "The cost this guards against: …135 files lost…" | trim to one parenthetical | pass | :71; keep the incident as a short reason | 156 |
| Learnings preamble (4 sentences) | trim to 2 sentences | pass | :75; `tests/test_memory_tier_budget.py:38,89-94` enforces the ceiling and its failure message restates the policy. See the conflict with `claude/CLAUDE.md:45` above. | 419 |
| "Direct pushes to main are allowed" | keep | pass (SQLite: trunk-based) | :7; it conflicts with `coding-conventions.md:23` (see that row) | 0 |
| Worktrees table, model-router rows, Where To Look | keep | pass | :29-30, :42-63 are entry points used only in this repo | 0 |

## .claude/rules/dotfiles-settings.md (3,124 → 872)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "## The advisor reminder reads the transcript and never blocks" (3 paragraphs) | drop; leave a one-line pointer | **fail as always-loaded**: these are hook design notes, and SQLite and Rust std keep design rationale beside the code | :18-24 restate the docstring of `claude/hooks/nudge_advisor_skipped.py:1-39`: `server_tool_use` at :6, the before-work leg at :14, `additionalContext` at :26, the pre-2026-11-21 `systemMessage` at :34, the `features.conf` off switch at :39 | 1,747 |
| "## The gateway and hook-comment notes load on demand" | trim to one line | pass | :14-16; `model-router-gateway.md` loads itself through `paths:` frontmatter | 339 |
| "## Scope" two bullets | trim to one line | pass | :26-29 | 166 |
| Staging rule and verify one-liner | keep | pass | :3-12, owner copy | 0 |

## .claude/rules/cli-output.md (1,377, unchanged)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| Colour only on a TTY with `NO_COLOR` unset; colour adds to words | keep | pass (ripgrep and cargo detect a TTY; no-color.org is the standard) | unique | 0 |

## What needs Yulong

The cuts above are mechanical. Seven rethink items need a wording decision:

- `claude/CLAUDE.md:38`: choose one pilot size, either `limit=3-5` or the two-stage `n=1–2` then `n≥4`.

- `presentation.md:32` (owner copy) still says every heading is a claim or a question. That is the formulation rejected tonight, and it contradicts its own :36-38. The trimmed rule now points at this section, so fix it first.
- `communication.md:11`: change "is a figure" to "is a figure or a table".
- `communication.md:13`: drop "status updates" from the diagram-plot-transcript scope.
- `delegation.md:3,23`: "When in doubt, spawn" inverts the harness Agent-tool guidance.
- `coding-conventions.md:23`: the PR flow conflicts with repo `CLAUDE.md:7` and `communication.md:37`.
- Learnings policy: `claude/CLAUDE.md:45` and repo `CLAUDE.md:75` give two conflicting standards.

**Total: 53,323 B before, 45,410 B after, 7,913 B saved (14.8%).** The before figure excludes the path-scoped `model-router-gateway.md`.
