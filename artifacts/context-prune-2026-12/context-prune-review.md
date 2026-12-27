# Context Prune Review

Proposed light trim of the always-loaded rules, the CLAUDE.md files, the checklists and the 74 local skills, 7 Dec 2026. Nothing is applied yet. Three auditors (Claude Opus 5.5 subagents) read every file; each proposal cites file and line, and each also faces a purpose test: would the best exemplars (strong NeurIPS papers, Greenblatt-style LessWrong posts, well-run codebases) actually do this?

**How to answer.** Comment on any item with `no` to keep it as it is, or `replace with: …` to reword. Items without a comment are applied, in one PR you can revert. The sections tagged **Your call** have no default: answer each one.

> [!WARNING]
> Three open PRs touch the same files. **#447** (presentation standards: audience split, descriptive names, its own prune audit) edits `communication.md`, `presentation.md`, `writing.md` and `claude/CLAUDE.md`. **#428** moves `research-core` and `experiments` rules into skills. **#429** is a context-ablation harness. Decide #447 first: merging it before or after this prune changes which cuts still apply.

## The trim saves 8–15%, because most text exists only once

```mermaid
flowchart TD
  A["Always-loaded rules + CLAUDE.md<br/>53.3 KB → 45.4 KB (−14.8%)"] ~~~ B["Checklists, read on demand<br/>96.8 KB → 91.1 KB (−5.9%)"]
  B ~~~ C["74 local skills<br/>keep 44 · trim 10 · merge 2 · archive 11 · rethink 7"]
```

How to read it: one box per layer, with bytes before and after the safe cuts. The repo tier (this repo's CLAUDE.md and `.claude/rules`) drops 31%; the global tier drops 8%, because most of its text appears nowhere else. A deeper cut would remove requirements, which is outside the light trim you chose.

The heading rule that started this review is already fixed (PR #449 and #450); the auditors' note that `presentation.md:32` still says "every heading is a claim" predates #450.

## Contradictions to settle {judgement}

Each pair below gives the model two instructions that cannot both hold. Answer each with a comment.

- **Plots or tables in papers.** `presentation.md:13` heading says tables carry papers; its body at :17 says papers prioritise plots. Lean: tables for small exact comparisons, plots for trends and many conditions; fix the heading.
- **How many numbers make a figure.** `presentation.md:25` and `results-analysis.md:21` allow one measured quantity per paragraph; `communication.md:11` draws the line at three. Strong papers put two numbers in a sentence routinely. Lean: three or more, and "a figure or a table".
- **Behaviour-free null.** `results-analysis.md:17` calls it a check on the model organism; `sandbagging.md:25,31` calls it a bar the detector must clear. Lean: judge detection against chance; the null asks a separate question about the dataset.
- **"arm".** Banned in `communication.md` and `presentation.md:61`, defined at `presentation.md:48`, still used in 11 places. Lean: replace all with "condition".
- **Transcript excerpt length.** `communication.md` caps excerpts at six lines; `presentation.md:83` asks each to show input, reasoning, action and every monitor verdict. Lean: six lines for the quoted claim, the full turn one click away.
- **Imperative headings.** `presentation.md:37` bans them without scope, yet about nine checklist and rule headings are imperative ("Prefer the reversible option"). Lean: the ban covers findings documents only.
- **Delegation default.** `delegation.md:3,23` says "when in doubt, spawn"; the Agent tool's own guidance says "when in doubt, don't spawn". Lean: keep yours for long sessions, scoped to bulk reads.
- **PR versus direct push.** `coding-conventions.md:23` says always deliver through a PR; repo `CLAUDE.md:7` allows direct pushes to main. Lean: personal repos may push direct; PRs for anything a second reader should see.
- **Pilot size.** `claude/CLAUDE.md:38` says `limit=3-5`; `experiments.md` says n=1–2, then n≥4. Lean: point CLAUDE.md at the two-stage gate.
- **Learnings policy.** `claude/CLAUDE.md:45` says under 20 entries, two weeks; repo `CLAUDE.md:75` says a byte ceiling and about a week. Lean: byte ceiling everywhere.

## Skills that fail the purpose test {judgement}

- **`commit` versus `commit-push-sync`** give opposite message rules (what changed versus why). Lean: merge `commit` in as a commit-only mode that keeps "why".
- **`spec-interview`, `spec-interview-research`, `research-loop`** ask 2–4 questions per round; your rule is one or two rounds of 10–20. Lean: merge the two spec interviews into one skill with two question banks, using the `interview-me` method.
- **`llm-judge`** never validates the judge against human labels, which `results-analysis.md` requires. Lean: add the step and a pointer.
- **`tufte-data-viz`** demands serif fonts, no gridlines and an off-white ground, against the `house-plots` style. Lean: fold its chart-quality checks into `house-plots` and drop the conflicting style rules.
- **`verification-planning`** only says "enter plan mode". Lean: archive; the CLAUDE.md line covers it.
- **`learn-quiz`** is switched off, yet CLAUDE.md, `catch-me-up` and `debrief` tell the model to offer it. Lean: switch it back on.
- **`use-spark`** (69 KB) was removed on 26 Aug and came back in this morning's sync commit 8ebb27c0, probably written by the Spark app through the `~/.claude` symlink. Lean: archive and find what restores it.

## Skills to archive: 11, all reversible

Moved to `archive/skills/`, not deleted: `agent-browser` (not installed), `chrome-devtools` (no MCP configured), `use-spark`, and eight already switched off or never used — `auto-mode-probe`, `deslop`, `docs-search`, `mv-repo`, `my-insights`, `setup-channel`, `skill-invocation-modes`, `update-auto-mode`. Two more merge: `openrouter-fusion` into `council`, `review-pr-queue` into `babysit-pr`.

Unverified: the auditor saw about 19 skills listed with no description in its session and suspects they cannot trigger on their own (~70% on the mechanism). I will check this before acting on it.

## Highest-value safe cuts

- `.claude/rules/dotfiles-settings.md:18-24`: drop the advisor hook design notes, which repeat the hook's docstring (1.7 KB).
- `claude/rules/communication.md:9`: shorten the heading rule to one sentence and a pointer to `presentation.md`, the duplication that caused tonight's failure.
- Repo `CLAUDE.md`: drop copies of text already in always-loaded rules (settings staging, secrets trust model, Artifacts rule), and cut the Learnings preamble the budget test already enforces (about 1.2 KB).
- `results-analysis.md:124-126`: drop two paragraphs copied from `research-core.md`.
- `experiments.md:41-43`: drop three routing bullets that repeat its own runner table and `delegation.md`.

The full per-item tables follow, one section per layer.

## Light trim of the always-loaded instruction tier

Read-only proposal against worktree `heading-style` (HEAD b7d5b5d4). No repo file was edited. Byte savings are exact: each cut's old and new text were measured with `len(bytes)` by `/tmp/claude-501/prune/cuts.py` and `/tmp/claude-501/prune/extra.py`, and each old string was found exactly once in its file. Two cuts were measured another way: the heading paragraph by its line number (`communication.md:9`, 628 B), and the two "(observed …)" drops in `fix.py`. File sizes come from `wc -c`. Each cut that relies on a hook was checked as wired in `claude/settings.json` (and `features.conf` where gated).

**Scope.** "Always-loaded" here means `claude/CLAUDE.md`, `claude/rules/*.md`, repo `CLAUDE.md`, and the repo `.claude/rules/*.md` files that have no `paths:` frontmatter. `.claude/rules/model-router-gateway.md` (9,090 B) has `paths:` frontmatter, so it loads on demand. It is excluded from the totals and used only as a place to move text to.

**Columns.** *Verdict* is keep, trim, drop, move-to, or rethink. *Purpose test* asks what the rule is for and whether strong exemplars do it: strong ML papers such as Alignment Faking (Greenblatt et al. 2024, "AF" below), Greenblatt and Zvi posts, and codebases such as Rust std and SQLite. A rule that fails the purpose test gets **rethink** even when it duplicates nothing. Rethink rows save 0 B, because the fix is a wording decision for Yulong. **The exemplar claims come from memory and were not checked against the sources.**

**Constraints from `tests/test_memory_tier_budget.py`.** The two `claude/CLAUDE.md` lines containing "IMPORTANT NOTE" and "Use existing code" must stay byte-identical (test lines 97-106). `communication.md` must still name `` `evidence-packs` `` (line 133), and `safety.md` must still point at the jobs skill. No proposal below touches any of these. A search of the other tests that reference rule files (`test_pre_commit_always_on_guard.sh`, `test_context_review.py`, `test_approval_classifier_context.py`, `test_profile_defaults.sh`, `test_claude_config_sync.sh`) found no assertion on any string these cuts remove.

### Totals

| Tier | Before (B) | After (B) | Saved |
|---|---|---|---|
| Global: `claude/CLAUDE.md` + `claude/rules/*.md` | 37,733 | 34,678 | 3,055 (8.1%) |
| Repo: `CLAUDE.md` + `.claude/rules/` (always-loaded) | 15,590 | 10,732 | 4,858 (31.2%) |
| **All always-loaded** | **53,323** | **45,410** | **7,913 (14.8%)** |

The total is just under the 15% floor, after the self-check reduced or reclassified three cuts (B2, G2, S2). If `model-router-gateway.md` (path-scoped) is counted, the before figure is 62,413 B.

The global tier is mostly unique text, so it gets a light trim. Most of the duplication sits in the repo tier.

### claude/CLAUDE.md (4,515 → 4,382)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "A same-family subagent usually echoes rather than catches…" | drop | pass (purpose kept in owner) | :7; owner copy is `rules/delegation.md:13` "Never spawn an agent to verify your own work… different model family (`council`)" | 133 |
| "a small real slice end-to-end (`limit=3-5`)" | **rethink**: pick one pilot size; one option is "…not just unit tests (pilot gates: `experiments.md`)" | **fail as written**: `limit=3-5` contradicts the two-stage gate, and no other file has `limit=3-5` | :38 vs `rules/experiments.md:3` (`n=1–2`, then `n≥4`) and `checklists/experiments.md:9-15` | 0 |
| "Each project's CLAUDE.md ends with `## Learnings`… under 20, pruned past two weeks" | **rethink** | **fail**: two conflicting standards | :45 vs repo `CLAUDE.md:75` ("byte ceiling… not an entry count", "outlives about a week"). Pick one and point the other at it. | 0 |
| "IMPORTANT NOTE…" and "Use existing code…" | keep | pass | protected by `tests/test_memory_tier_budget.py:97` | 0 |
| BLUF sandwich, state confidence, red-line section | keep | pass (Greenblatt posts open with a TL;DR and give calibrated %) | :21-33, unique | 0 |
| "Use ASD-STE100 Simplified Technical English where it fits" | keep | weak pass: no exemplar writes STE, but "where it fits" hedges it | :33 | 0 |

### claude/rules/communication.md (9,837 → 8,922)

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

### claude/rules/delegation.md (4,336 → 3,366)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "When in doubt, spawn." / "The keep-inline list is the whole exception" | **rethink** | **fail**: it inverts the harness's own Agent-tool guidance ("When in doubt, don't spawn"; handoffs drop detail; a same-family agent echoes). The purpose (keep the main context clean) is real; the blanket default is not. | :3, :23 vs the Agent tool description in the system prompt | 0 |
| "(a delegated lookup is exactly the hallucination vector `verify-before-instructing.md` closes)" | drop | pass | :9 duplicates `rules/verify-before-instructing.md:14` | 95 |
| "inline only with a narrowed query and a page size of at most 10 — … refuse anything larger" | trim → "(hooks cap any inline page)" | pass (a hook enforces it) | :7; `claude/hooks/block_bulky_mcp_search.sh:17,42-45` enforces the limit, and its deny message gives the fix. It is wired at `claude/settings.json:486`, with `guard_bear_mcp_args.sh` at :496. | 121 |
| "A non-Anthropic `model:`… silently answers from the default Claude model…" | move-to `skills/council/SKILL.md:168-170` (already holds it, including the warning that a model ID the router does not serve silently falls back to Claude at :170); repoint `skills/openrouter-fusion/SKILL.md:8`, which calls delegation.md "the authority" | pass | :13; also `.claude/rules/model-router-gateway.md:21` ("Never hand-edit… generated agent files") | 367 |
| "Without it a subagent… (measured 2026-11-18 on Claude Code 2.1.327)" | drop the provenance sentence | pass | :17; the instruction "set `effort` on every Agent call" stays | 206 |
| "This governs only who does delegated work: a test that probes… `claude -p`" | move-to `.claude/rules/model-router-gateway.md` (path-scoped to `tests/test_model_router*`) | pass | :19; repo-specific carve-out | 181 |
| Dispatch brief (TASK/CONTEXT/…), no detached work in subagents, worktree paths | keep | pass | :11, :19, :21; owner copy (`skills/jobs/SKILL.md:10` and `skills/research-loop/SKILL.md:168` point here) | 0 |

### claude/rules/experiments.md (1,242 → 974)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "Pilot in two stages… which is where those failures first appear…" | trim to the gate alone | pass | :3 near-verbatim copy of `checklists/experiments.md:9-15` | 126 |
| "; never detached inside a subagent (`delegation.md`)" | drop | pass | :7 duplicates `rules/delegation.md:19` | 52 |
| "The runner-by-shape table is in the checklist; commands and caps…" | drop | pass | :7 duplicates the pointer at :9 and `checklists/experiments.md:59` | 90 |
| Spend gate, `/workspace` outputs | keep | pass | :5 (copy at `checklists/experiments.md:31`, but this is a gate on spending money, so it stays always-loaded); `/workspace` is unique | 0 |

### claude/rules/sensitive-content.md (2,482 → 2,134)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "The configured `fallbackModel` does **not** absorb the switch… routed by refusal category…" | trim to one clause; move the mechanism to `docs/terminal-and-dev-tools.md` | pass | :9; this explains CLI internals, while the behaviour ("keep writing normally… statusline names the model") stays. `rg model_refusal_fallback` finds no other copy, so move it rather than delete it. | 276 |
| "(observed 2026-09-06)" ×2 | drop the dated provenance | pass | :7, :9 | 72 |
| Payload stays in files; analysis in reply | keep | pass | :3-5, unique | 0 |

### claude/rules/background-jobs.md (2,756 → 2,615)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "The tool is deferred, so load it first with `ToolSearch`…" | drop | pass | :5; the harness lists deferred tools and says how to load them | 84 |
| "The escape hatch is not asking in prose — it is not asking…" | trim the wording to "A scoped, low-risk, reversible decision needs no question: take the default, state the assumption, and keep working." Keep :16 ("security-sensitive… on conflict, ask") unchanged, since no other file has it. | pass | :14 near-duplicate of `claude/CLAUDE.md:16` ("commit and run… take the reversible option") | 57 |
| Closing marker, `needs input:`, worktree git-guard list | keep | pass | :3, :7-12, :18-23; `skills/session-sweep/SKILL.md:37` reads the marker; `rg` finds the git-guard list nowhere else | 0 |

### claude/rules/vault-deliverables.md (2,362 → 2,181)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "Place it where the layout hook allows: research under `research/<topic>/`…" | drop | pass (a hook enforces it) | :7; `claude/hooks/inject_vault_layout.sh:32-33` injects the layout, and `block_vault_structure.sh:85` enforces it. They are wired at `claude/settings.json:619` and :353. Keep the index-note sentence. | 181 |
| Bear-first, one home, unique filenames, wikilinks | keep | pass | :3-11 | 0 |

### claude/rules/coding-conventions.md (4,123 → 4,024)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "Available: `rg` `fd` `fzf` `bat`… usage detail in `fast-cli`" | trim → pointer to `fast-cli` plus `any2md` | pass | :33; the `skills/fast-cli/SKILL.md:3` description lists the same tools | 99 |
| "Deliver as commit → push → PR → review → merge" | **rethink** scope | **fail as a blanket rule**: SQLite commits straight to trunk, and this repo's `CLAUDE.md:7` allows direct pushes to main, while `communication.md:37` says to make no unprompted PR suggestions on personal repos. These three conflict. | :23 | 0 |
| Language table, zsh idioms, promote-after-three | keep | pass (rule of three; ripgrep and cargo pick tools this way) | :11-35, unique | 0 |

### claude/rules/research-core.md (1,582, unchanged), safety.md (3,646, unchanged), verify-before-instructing.md (852, unchanged)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| research-core red lines (reviewer test, circularity, separation, report all, pre-specified) | keep | pass (AF releases full transcripts; registered-report practice) | These duplicate `results-analysis.md:62,112,122-126` and `experiments.md:76`, but **by design**: `checklists/README.md:16` names this file the always-loaded owner of the red lines | 0 |
| safety.md, all sections | keep | pass | unique; the secrets paragraph :21 is the owner, and the repo `CLAUDE.md:11` copy is trimmed instead | 0 |
| verify-before-instructing.md | keep | pass | owner of the "verify in main context" rule | 0 |

### CLAUDE.md, repo (11,089 → 8,483; test ceiling is 11,100)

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

### .claude/rules/dotfiles-settings.md (3,124 → 872)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| "## The advisor reminder reads the transcript and never blocks" (3 paragraphs) | drop; leave a one-line pointer | **fail as always-loaded**: these are hook design notes, and SQLite and Rust std keep design rationale beside the code | :18-24 restate the docstring of `claude/hooks/nudge_advisor_skipped.py:1-39`: `server_tool_use` at :6, the before-work leg at :14, `additionalContext` at :26, the pre-2026-11-21 `systemMessage` at :34, the `features.conf` off switch at :39 | 1,747 |
| "## The gateway and hook-comment notes load on demand" | trim to one line | pass | :14-16; `model-router-gateway.md` loads itself through `paths:` frontmatter | 339 |
| "## Scope" two bullets | trim to one line | pass | :26-29 | 166 |
| Staging rule and verify one-liner | keep | pass | :3-12, owner copy | 0 |

### .claude/rules/cli-output.md (1,377, unchanged)

| Item | Verdict | Purpose test | Evidence | Saved |
|---|---|---|---|---|
| Colour only on a TTY with `NO_COLOR` unset; colour adds to words | keep | pass (ripgrep and cargo detect a TTY; no-color.org is the standard) | unique | 0 |

### What needs Yulong

The cuts above are mechanical. Seven rethink items need a wording decision:

- `claude/CLAUDE.md:38`: choose one pilot size, either `limit=3-5` or the two-stage `n=1–2` then `n≥4`.

- `presentation.md:32` (owner copy) still says every heading is a claim or a question. That is the formulation rejected tonight, and it contradicts its own :36-38. The trimmed rule now points at this section, so fix it first.
- `communication.md:11`: change "is a figure" to "is a figure or a table".
- `communication.md:13`: drop "status updates" from the diagram-plot-transcript scope.
- `delegation.md:3,23`: "When in doubt, spawn" inverts the harness Agent-tool guidance.
- `coding-conventions.md:23`: the PR flow conflicts with repo `CLAUDE.md:7` and `communication.md:37`.
- Learnings policy: `claude/CLAUDE.md:45` and repo `CLAUDE.md:75` give two conflicting standards.

**Total: 53,323 B before, 45,410 B after, 7,913 B saved (14.8%).** The before figure excludes the path-scoped `model-router-gateway.md`.

## Checklist prune proposal

Light trim of `claude/checklists/` in worktree `heading-style` at HEAD `0f66de3e`. This is a read-only proposal: no repo file was edited.

**Result: 96,809 → 91,129 bytes, saving 5,680 B (5.9%).** The 15–20% target is not reachable under the brief's two constraints: remove no requirement that exists nowhere else, and keep the voice. Verbatim duplicates and anecdote shrink yield about 6%. The Tier C list at the end gives the larger cuts, each of which needs Yulong's call.

How this was measured: every proposed old→new replacement was applied to a copy, with an assertion that each old string matches exactly once, and the copy was then measured with `wc -c` (bytes, not characters). The script is `/private/tmp/claude/prune/apply.py`, the edited copy is `/private/tmp/claude/prune/copy/`, and the per-item bytes are `/private/tmp/claude/prune/items.json`. Line numbers are those in the current HEAD files.

Note: `presentation.md` and `communication.md` changed during this pass (commit `0f66de3e`, "headings: ground the rule in real exemplars"). The brief's snapshot totalled 96,476 B, and presentation.md grew by 333 B. The proposals below are rebased onto the new text.

Column key:

- **Tier**: A is a duplicate (the other copy is cited); B is an anecdote or example shrink with no requirement lost; Fix resolves a contradiction or a dangling pointer.
- **Purpose test** asks whether the rule that survives makes sense under a purposive reading, and whether a strong exemplar would do it. A fail gets the verdict *rethink*.

### presentation.md (22,433 → 20,532 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| P1 | 3 | "Sentence and paragraph mechanics live in `writing.md`; what a results page must show…" | trim | A: restates Related at presentation.md:137 | pass: pointers belong in Related | 168 |
| P2 | 19 | "The rule governs how results are presented. It does not govern the per-example tables…" | trim to a one-line pointer | A: results-analysis.md:76 states the same plots-vs-evidence-tables split, and owns it | pass | 213 |
| P3 | 24 | "One plot per claim. A summary claim may open the page…" | drop | A: presentation.md:124 (one claim per figure, with the hero-figure exception) | pass: Tufte's small multiples serve one claim with many panels | 87 |
| P4 | 28 | "Artifacts through md2artifact, Bear notes, and .md files opened in Lettera…" | trim the renderer list | B: backstory; the rule itself (Mermaid, not ASCII) stays | pass | 91 |
| P5 | 37 | "Two plain clauses are fine: No Single Method Dominates…" | drop | A: the same example and rule at writing.md:81 | pass | 85 |
| P7 | 36 | "Limitations: the evidence is narrow…" and "Controls: each asks…" | trim to the one "Setup:" example | B: three examples of one failure; the parallel-series exception stays | pass: the alignment-faking paper (2412.14093) uses plain labels, and "Key element 1:"-style labels only for a parallel series | 180 |
| P8 | 38 | "Datasets and settings. Each result names its setting…" example | trim to a pointer | A: writing.md:79 (performative rigour) carries the same example. New text from today, so it is Yulong's call | pass | 94 |
| P9 | 48 | "arm — what is an arm here, and what are the arms?" | drop | Fix: contradicts presentation.md:61 ("arm" → condition) and communication.md ("Never write arm") | pass for the ban: "arm" is bandit and RCT vocabulary, not ML-venue vocabulary | 58 |
| P10 | 55 | "pass@10 is the share of prompts… drew a ??" | trim the anecdote, keep the worked-example recipe | B | pass | 105 |
| P11 | 83 | "(Yulong, 2026-11-30: ?? transcripts??)" | trim to the date | B | pass | 20 |
| P12 | 85 | "(Yulong, 2026-11-30: I don't understand the conclusions and premises…)" | trim to the date | B | pass | 69 |
| P13 | 114 | "Anticipate common questions. … scaling plot … simple baselines could invalidate…" | drop | A: presentation.md:112 (backup slides: scaling curves, baselines and controls, prompts) and :106 (justify the prompt and metric) | pass | 259 |
| P14 | 124 | "on the judge paper's figures pairing an APPS result with a Ctrl-Alt-Deceit…" | trim to the date | B | pass | 87 |
| P15 | 125 | "in general, we should show our claims generalise across datasets" | trim to the date | B: the bullet already states it | pass | 68 |
| P16 | 132 | Tooltip list: "the position rule, top-k and the ranking, the layout… the span…" | shorten the "for example" list | B: illustrative list; the requirement (generated from config) stays | pass | 124 |
| P17 | 21 | Two-bar chart paragraph: "Both are stated rather than averaged, because they optimise…" | condense, keeping both sources | B: README.md:38 asks that both sides be kept, which this does | pass: a declared and reconciled tension | 193 |
| — | 13, 17 | "Plots carry pages, tables carry papers" vs "Papers and reports still prioritise plots" | **rethink** | see Contradictions C5 | **fail**: Tufte holds that tables beat graphics for small data sets, and NeurIPS main results are usually tables | 0 |
| — | 25 | "A results paragraph carries at most one measured quantity" | **rethink** | see Contradictions C3 | **fail**: exemplar abstracts pair two numbers in a sentence (the alignment-faking abstract gives a free-tier compliance rate against almost never for paid users, ~80% sure of the exact figures) | 0 |
| — | 37 | "No heading is imperative" | **rethink scope** | see Contradictions C6 | **fail** as worded: imperative headings are standard in procedural docs, including these checklists | 0 |
| — | 44 | "Terminology section at the top, FAQ at the bottom" | **rethink scope** | unique | **fail** for papers (NeurIPS papers define terms in Background or Preliminaries, not a terminology block); pass for artifact pages. Scope it to artifact pages | 0 |
| — | 40 | "State each research question in one sentence, and list them all at the top" | keep, but misfiled under Headings | close to research.md:47 and :49, which cover specs and LOG.md, not pages | pass | 0 |
| — | 128 | "every diagram… sits under its own heading that states its point" | rethink wording | see Contradictions C7 | partial: one heading per diagram passes; "states its point" conflicts with plain setup labels | 0 |

### writing.md (14,340 → 14,067 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| W1 | 50 | "expand each acronym before using it" | drop the clause | A: presentation.md:44 ("Define every term, acronym and metric on first use"), the terminology owner per writing.md:102 | pass | 37 |
| W2 | 72 | "a conclusion that repeats the introduction" | drop the clause | A: writing.md:58 ("the conclusion says something the introduction did not") | pass | 44 |
| W3 | 24 | Second McEnerney link in the same section | unlink the repeat | B: the same URL is at writing.md:22 | pass | 87 |
| W4 | 48 | Second Nanda link in the same section | unlink the repeat | B: the same URL is at writing.md:46 | pass | 105 |
| — | 19–25 | "Open with an instability that costs the reader" (carries Yulong's FIXME) | Tier C, Yulong's call | unique | pass: exemplar intros open on a stated risk or gap (the AI Control paper opens on models that might subvert safety measures, ~70% sure of the framing) | (957 if dropped) |
| — | 64 | McEnerney vs Pinker on explaining | keep | reconciled in text | pass | 0 |
| — | 79, 81 | Performative rigour; aphoristic headings | keep (the owner copies) | presentation.md:36–38 now point here | pass | 0 |

### results-analysis.md (18,393 → 16,741 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| R1 | 3 | "monitoring.md today, jlens.md and sandbagging.md beside it" | trim | A: README.md:14 lists the subskills | pass | 66 |
| R2 | 11 | Seed-floor parenthetical, and "sandbagging.md works a concrete case… narrower than the truth" | condense; promote "say which way omissions bias" as the generic rule | A: sandbagging.md:58 carries the worked case | pass: the NeurIPS checklist asks for error bars and the factors of variability they capture | 257 |
| R3 | 21 | "In prose, one measured quantity per paragraph… further numbers are a figure…" | trim to the attribution requirement plus a pointer | A: presentation.md:25 owns the per-paragraph rule | see C3 | 71 |
| R4 | 37 | "Contamination: say what was checked — canary strings, n-gram or embedding overlap…" | trim to a pointer | A: experiments.md:21–23 (the same checks, plus the manifest) | pass | 141 |
| R5 | 62 | "This holds for any results page, review artifact or transcript viewer" | drop the clause | A: the same line already says "In a review or results artifact this is per sample" | pass | 75 |
| R6 | 62 | "keep that scored call unchanged… or a separately versioned rationale prompt" | trim to a pointer to :45 | Fix: contradicts results-analysis.md:45 (C4); :45 is newer (2026-10-15 vs 2026-10-07) | pass | 147 |
| R7 | 108 | "For each: a title that states the claim, a figure supporting it, and explanatory text." | trim | A: results-analysis.md:114 (per-finding claim → figure → caption → …) is a superset | pass: Nanda's one-to-three claims | 50 |
| R8 | 112 | "A discovered finding is a hypothesis… until fresh episodes have tested it." | drop the sentence | A: research-core.md ("Say which findings you went looking for") and experiments.md:66 | pass | 104 |
| R9 | 120 | "Which arm, which prompt, which trajectory file produced the sample…" | trim to a pointer; also fixes "arm" | A: research-core.md (separation of concerns, no circular reasoning). README.md:16 says research-core owns the red lines | pass | 143 |
| R10 | 124, 126 | "Scoring is computed from raw outputs, blind…" and "The reviewer test…" | drop both paragraphs | A: research-core.md, nearly verbatim (separation of concerns; reviewer test). The Related line at :130 already points there | pass | 469 |
| R11 | 100–102 | "select text (or press c…)… replace with: <new wording>" | trim to a pointer | A: claude/skills/artifact-writing/SKILL.md:60 and :62 | pass | 129 |
| — | 7 | "A number without both [null and ceiling] is uninterpretable" | **rethink scope** | unique | **fail** as worded: costs, n and latency have no ceiling, and exemplars give chance for classification metrics, not a ceiling for every number. Scope it to metrics | 0 |
| — | 17 | Behaviour-free baseline is "not the bar the detector must clear" | keep; reconcile the sandbagging copy | see C1 | pass | 0 |

### research.md (8,414 → 8,366 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| S1 | 17 | "One variable per experiment is the default" | drop the clause | A: research.md:51 ("One factor at a time is the default…"), which also covers interactions | pass: He's ablation tables | 48 |
| — | 15 | Narrow-finetune confound rule | keep (owner) | sandbagging.md:21–23 is trimmed to point here | pass | 0 |
| — | 33–43 | Brainstorming list and the "I believe…" paragraph | keep | Yulong's voice | pass | 0 |
| — | 15 | "beside the headline arm" | Fix: "arm" → condition | C2 | — | 0 |

### experiments.md (7,405 → 6,537 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| E1 | 11 | "A single pilot cannot clear both… above every size a one-sample pilot reaches." | condense | A: rules/experiments.md:3 says the same; the stage lines :13 and :15 stay | pass | 132 |
| E2 | 17 | "the prediction goes there rather than in chat, because a result that could not…" | trim to the pointer | A: research.md:7, the same sentence | pass | 131 |
| E3 | 41–43 | Memory-heavy → queue; API fan-out backgrounded; never detached in a subagent | drop the three bullets | A: experiments.md:55 and :59 (runner table), rules/experiments.md:7, rules/delegation.md:19 | pass | 365 |
| E4 | 45 | "Parallelise embarrassingly parallel loops by default…" | drop | A: rules/coding-conventions.md:21, verbatim | pass | 151 |
| E5 | 47 | "Disk: 3× projected output, checked before starting." | drop | A: experiments.md:27 ("disk for 3× projected output") | pass | 53 |
| E6 | 62 | "also needs --cost-cap, --rate and --max-idle, or it is refused" | trim | A: docs/runrec.md:20–21 documents these flags | pass | 36 |
| — | 31 | Spend gate | keep (owner) | rules/experiments.md:5 is the always-loaded summary | pass | 0 |
| — | 76 | "Every surprise… carries either a linked follow-up or a stated reason" | keep | stricter than research-core.md | pass | 0 |
| — | 7 | "each is an arm… an arm that can lose" | Fix: "arm" → condition | C2 | — | 0 |
| — | 25 | "## Repeat with me: fail fast! Fail in five minutes…" | rename the heading | C6 | fail: a label with a claim bolted on | 0 |

### results-analysis/sandbagging.md (12,203 → 11,498 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| B1 | 21–23 | "Owain Evans' train-on-A, test-for-implied-but-never-stated-B…"; "The confound rule… lives in research.md" | condense to the instance plus a pointer | A: research.md:15 (the template and the confound rule) | pass | 350 |
| B2 | 62 | "makes any resulting correlation unfalsifiable, because it is forced by construction" | trim to the local instance plus a pointer | A: research-core.md and results-analysis.md:120 | pass | 188 |
| B3 | 96 | "Model-organism work of this kind is evaluation methodology, not deployment…" | drop | A: ~/.claude/CLAUDE.md, AI Safety Research Context | pass | 169 |
| B4 | 86 | "the same-component-twice null from ../results-analysis.md" | Fix: repoint to the `results-artifact` skill | dangling: the rule is at claude/skills/results-artifact/SKILL.md:26, and git log shows it was never in results-analysis.md | — | −4 |
| B5 | 31 | "On one sabotage substrate" | Fix: substrate → dataset | presentation.md:61 bans "substrate" | pass | 2 |
| — | 25, 31 | "the third is the one that bites"; "has not been shown to read behaviour at all" | **rethink** | C1, C6 | fail: an aphoristic heading, and it contradicts results-analysis.md:17 | 0 |
| — | 33, 72, 82 | "sandbagging arm", "this arm", "adaptive arm" | Fix: → condition | C2 | — | 0 |

### README.md (4,335 → 4,102 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| M1 | 3 | "They fold his own meta-prompts directly — there is no separate source layer any more" | trim | B: migration backstory | pass | 94 |
| M2 | 28 | "Five of them… three about artifacts, and nine about running experiments" | trim to the cost | B: backstory; the cost ("edits land in one copy") stays | pass | 139 |

### results-analysis/jlens.md (5,933 B, no cuts)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| — | 5 | "The live thread moved on to ImpossibleBench arms after that date." | Tier C: is the file still current? Fix "arm" | C2 | — | 0 |
| — | 37, 45 | "the arm that collapsed", "the HF-transformers arm" | Fix: → condition | C2 | — | 0 |
| — | 7, 35, 39, 47 | Imperative headings ("Name which…", "Ask whether…", "Reconcile…") | keep, pending C6 | — | pass for a procedural checklist | 0 |

### results-analysis/monitoring.md (2,012 B, no cuts)

All its pointers resolve, and nothing is duplicated beyond deliberate references to the `../results-analysis.md` codebook rule.

### local-services.md (1,341 B, no cuts)

Six unique, checkable items.

### Contradictions

1. **C1: the behaviour-free null.** results-analysis.md:17 says a behaviour-free baseline is "a diagnostic of the model organism, not the bar the detector must clear", and that "the detector failed to beat the style null" is the wrong attribution. sandbagging.md:25 (heading "…the third is the one that bites") and :31 ("A detector that does not beat this null has not been shown to read behaviour at all") make it the decisive bar. Lean: both hold once separated. Detection is judged against chance. Attribution to behaviour needs a dataset where the behaviour-free baseline sits low, and failing it is a finding about the organism. Reword sandbagging.md:31 to say that, and rename the heading at :25 to something plain, such as "Three nulls, from chance to behaviour-free".
2. **C2: "arm".** It is banned by rules/communication.md ("Never write arm") and presentation.md:61, but presentation.md:48 treats it as a word to define. It is used at experiments.md:7 (twice), results-analysis.md:13 and :120, research.md:15, sandbagging.md:33, :72 and :82, and jlens.md:5, :37 and :45. Fix: drop P9 and replace each use with "condition"; R9 already covers :120.
3. **C3: numbers per paragraph.** presentation.md:25 and results-analysis.md:21 allow at most one measured quantity per paragraph. rules/communication.md:11 sets the line at three or more numbers with intervals. Exemplar papers routinely pair two numbers in one sentence. Lean: adopt the three-or-more threshold in presentation.md:25. Purpose test fails, so the verdict is rethink.
4. **C4: the rationale fallback order.** results-analysis.md:45 gives scored-call summary, then a follow-up turn in the scored conversation, then a fresh call as the last resort. results-analysis.md:62 offers a "separately versioned rationale prompt" as an equal option. R6 resolves it in favour of :45, the newer rule.
5. **C5: plots vs tables in papers.** The heading at presentation.md:13 ("Plots carry pages, tables carry papers") contradicts its own body at :17 ("Papers and reports still prioritise plots"). The purpose test favours the heading: Tufte (*Visual Display*) prefers tables for small data sets, and NeurIPS main results are typically tables. Yulong's call which one wins; lean toward the heading's split, with plots for trends and distributions in papers.
6. **C6: the heading rule vs the checklists' own headings.** rules/communication.md:9 now says the heading rule "holds in … rule files", and presentation.md:37 says "No heading is imperative" with no scope. Three checklist headings bolt a claim onto a label:
   - presentation.md:98 "Slides: the first slide sets what the meeting is about"
   - results-analysis.md:98 "Annotation: commenting is the point of publishing"
   - experiments.md:25 "Repeat with me: fail fast! …"
   
   sandbagging.md:25 is aphoristic. Many headings are imperative: experiments.md:5 and :9, writing.md:60, sandbagging.md:70, and jlens.md:7, :35, :39 and :47. Lean: rename the four, and scope "no imperative" to findings documents. Imperative headings in a procedural checklist pass the purpose test.
7. **C7: diagram headings.** presentation.md:128 says every diagram sits under a heading "that states its point". presentation.md:34 says setup sections keep plain names. Lean: "its own heading (a plain name in setup, a claim in results)".
8. **C8: a dangling pointer.** sandbagging.md:86 cites a same-component-twice null in `../results-analysis.md` that does not exist there. It is at claude/skills/results-artifact/SKILL.md:26, and B4 fixes the pointer.
9. **C9: a banned coinage in use.** presentation.md:61 bans "substrate", but sandbagging.md:31 uses it. B5 fixes it.
10. **C10 (tension): transcript length.** rules/communication.md asks for excerpts of "six lines or fewer". presentation.md:83 wants each excerpt to carry the input, reasoning, action, each monitor's verdict and a rationale, which rarely fits in six lines. Lean: six lines for an excerpt quoted in prose, and the full card in a collapsible block.
11. **C11 (minor): pointers that point at each other.** results-analysis.md:13 sends "what its significance means" to presentation.md, and presentation.md:59 sends "what the test and interval must say" back to results-analysis.md.

These tensions are reconciled in the text and should be left as they are: presentation.md:21 (Tufte's two-bar chart), presentation.md:69 vs writing.md:75 (bullets vs prose), and writing.md:64 (McEnerney vs Pinker).

### Tier C: larger cuts that need Yulong

- writing.md:19–25, the "Open with an instability" section with its FIXME: 957 B if dropped. It passes the purpose test, so the lean is to keep it.
- The slides section, presentation.md:98–119 (3,139 B): condensing the rationale sentences could save more, but README.md:36 asks every rule to state its cost, and those sentences are the costs. Not measured.
- jlens.md (5,933 B) is pinned to the 2026-07-31 sweep, and line 5 says the thread moved on. Keep it if the nla-vs-cot line is live.

### Totals

| | Bytes |
|---|---|
| Before (HEAD 0f66de3e) | 96,809 |
| After Tier A + B + fixes (measured on the copy) | 91,129 |
| Saved | 5,680 (5.9%) |
| After also dropping writing.md:19–25 (Tier C) | 90,172 (6.9% saved) |

## Verdicts for all 74 local skills

Scope: 73 skills in `/Users/yulong/code/dotfiles/.claude/worktrees/heading-style/claude/skills/` and 1 repo-scoped skill (`verification-planning`) in `.claude/skills/`. Read only; nothing was moved or edited.

How the columns were measured:

- **load**: `on` means the description loads every session; `user` means `disable-model-invocation: true` (no description cost); `off` means `skillOverrides: off` in `claude/settings.json` (no cost, cannot be invoked).
- **bytes**: SKILL.md size. **desc**: frontmatter description bytes (the per-session cost when `load` is `on`).
- **60d**: Skill tool_use calls plus typed slash commands, over the 1,529 transcripts under `/Users/yulong/.claude/projects/` modified in the last 60 days. A skill read through `Read` of its SKILL.md is not counted. A zero count is weak evidence for skills added after 2026-10-30. A `*` marks the 19 skills whose description did not appear in this session's listing; a skill like that cannot fire by itself, so its count is confounded.
- **purpose**: does the procedure match how strong practitioners do the job? plain `pass` or `fail` means the procedure body was read; `pass (outline)` means only the description, headings or opening were read. The owner's bundle rule (1-2 rounds of 10-20 questions) is the benchmark for interview pacing.
- **trim-description rule**: a loaded description over ~500 B on a skill with fewer than 10 uses in 60 days. Heavily used skills with long descriptions (council, gmail-connector) are kept, because their description fires correctly.

Verdict counts: keep 44, trim-description 9, trim-body 1, merge-into 2, archive 11, rethink 7 (total 74). Four rethink rows (commit, both spec interviews, tufte-data-viz) propose a merge as their fix, so the merge groups below list 5 merges, not 2.

| skill | load | bytes | desc | 60d | purpose | verdict | reason |
|---|---|---|---|---|---|---|---|
| agent-browser | on | 6183 | 139 | 0 | pass (outline) | archive | `agent-browser` not found on this Mac and no `~/.agent-browser`; claude-in-chrome and built-in browser cover it |
| apple-reminders | on | 3424 | 324 | 0 | pass (outline) | keep | added 2026-11-21; `rem` present; distinct job |
| artifact-writing | on | 29830 | 426 | 13 | pass (outline) | keep | heavily used; owns md2artifact and comment mechanics |
| artifacts-sync | on | 16871 | 390 | 1 | pass (outline) | keep | ARTIFACTS.md is a named convention in CLAUDE.md; body is long but only loads on use |
| auto-mode-probe | off | 4838 | 106 | 0 | pass | archive | already off; one-off diagnostic for a past classifier question |
| babysit-pr | on | 5361 | 564 | 0 | pass | trim-description | loop matches practice (one root cause at a time, read all 3 comment sources); new 2026-11-03; description routes to review-pr-queue, which is off |
| bear | on | 27612 | 269 | 124 | pass (outline) | keep | most-used skill |
| blast-radius | on | 3986 | 426 | 0 | pass (outline) | keep | "prove by running code" is the right method; new 2026-11-03 |
| catalog | user | 16720 | 286 | 0 | pass | keep | zero context cost; drift: missing compute-spend, learn-quiz, use-spark, write-prose; still lists `ship` |
| catch-me-up | on | 4007 | 655 | 1 | pass | trim-description | distinct from debrief (chat vs page); 655 B description is 3rd longest; offers learn-quiz, which is off |
| check-bib-references | on | 7201 | 294 | 1 | pass (outline) | keep | catches fabricated citations against live metadata |
| check-prose-claims | on | 13225 | 139 | 1 | pass | keep | source-grounded fact check for decks and PDFs; distinct from review-draft's fact-checker |
| chrome-devtools | on | 3143 | 146 | 0 | pass (outline) | archive | no chrome-devtools MCP configured in settings or `~/.claude.json`; no tools in session |
| claude-in-chrome | on | 2893 | 146 | 1 | pass | trim-body | body restates the MCP tool list the server already supplies; "screenshots use chrome-devtools" is stale |
| clear-writing | on | 2038 | 220 | 5 | pass | keep | thin router to `checklists/writing.md`, as designed; checked distinct from write-prose |
| commit | on | 1857 | 211 | 0 | fail: "what" bullets, not "why" | rethink | message format (2-3 bullets of what changed) contradicts commit-push-sync's "why, not what"; fold a commit-only mode into commit-push-sync |
| commit-push-sync | on | 7384 | 288 | 6 | pass | keep | fetch-before-judge, rebase-only-when-cheap, never amend past a hook |
| compute-spend | on | 4954 | 536 | 0 | pass (outline) | trim-description | added today in sync commit; 536 B description |
| context-review | on | 4771 | 427 | 0 | pass | keep | monthly act-on-report loop; new 2026-11-03 |
| correct | user | 3490 | 421 | 0 | pass | keep | fix hierarchy (architecture, types, check, rule) is best practice; zero cost |
| council | on | 34415 | 537 | 19 | pass (outline) | keep | heavily used; largest local body after use-spark, but loads only on use |
| debrief | on | 6336 | 615 | 0* | pass | trim-description | distinct from catch-me-up; `hive` present; 615 B description; offers learn-quiz, which is off |
| deslop | off | 1709 | 556 | 0 | pass | archive | already off; built-in `/simplify` covers the job |
| diagnosing-bugs | on | 8735 | 305 | 3 | pass | keep | red-capable loop first, ranked hypotheses: matches strong debugging practice |
| docs-search | off | 3748 | 403 | 0 | pass | archive | already off; `rg` and the Explore agent do this |
| done | on | 1947 | 289 | 1 | pass | keep | small, scripted |
| evidence-packs | on | 1855 | 440 | 0* | pass | keep | a standard, not mechanics; pairs with gmail-connector |
| externalise-handover | on | 1804 | 407 | 5 | pass | keep | used; distinct reader from debrief |
| fast-cli | on | 4352 | 426 | 0* | pass (outline) | trim-description | 231-line body of generic tool docs; coding-conventions rule already names the tools; keep only flag differences that bite |
| fetch-walled-web | on | 6347 | 698 | 4 | pass | trim-description | used; 698 B description is 2nd longest |
| focus-modes | on | 25633 | 359 | 76 | pass (outline) | keep | 2nd most used |
| gmail-connector | on | 14632 | 592 | 45 | pass (outline) | keep | heavily used; long description, but it fires correctly |
| house-plots | on | 6443 | 186 | 5 | pass | keep | owns house style; target for tufte-data-viz merge |
| inspect-ai-evals | on | 10562 | 225 | 0* | pass (outline) | keep | silent eval failure modes; likely server-side use, not visible in Mac transcripts |
| interview-me | on | 2867 | 186 | 1 | pass | keep | bundle protocol matches the owner's rule; stress-tests an existing plan |
| jobs | on | 11084 | 256 | 2 | pass (outline) | keep | Linux queue (pueue missing on Mac is expected) |
| land | on | 3119 | 129 | 0* | pass | keep | review, merge and push, which built-in `/ship` does not do; pinned by `land/test_land_skill.py` |
| learn-quiz | off | 3042 | 476 | 0 | pass | keep | AMBIGUOUS: off, but global CLAUDE.md, catch-me-up and debrief all offer it; re-enable it or drop the three references |
| llm-judge | on | 2748 | 228 | 2 | fail: no human-label validation | rethink | a judge is an instrument; `results-analysis.md` requires gold-subset agreement, but the skill neither says so nor routes there |
| mats-slurm | on | 1628 | 343 | 0* | pass | keep | cluster-only; MATS still active (compute-spend files MATS requests) |
| merge-worktree | on | 4959 | 211 | 2 | pass (outline) | keep | used; land builds on it |
| modal | on | 6489 | 242 | 5 | pass (outline) | keep | used; `modal` not on PATH on this Mac |
| mv-repo | off | 7687 | 240 | 0 | pass | archive | already off; rare |
| my-insights | user | 1535 | 165 | 0 | pass (outline) | archive | never run here (no `~/.claude/custom-insights`); context-review and built-in `/insights` overlap |
| openrouter-fusion | on | 4187 | 501 | 0* | pass | merge-into council | council already picks the rung; keep the raw HTTP reference as a council reference file |
| read-paper | on | 2862 | 542 | 2 | pass | trim-description | claims, sensitivity, evidence, positioning, never fabricate; 542 B description |
| reduce-ambiguity | on | 4656 | 169 | 0 | pass | keep | two blind readers plus a behaviour-delta filter is sound; named in global CLAUDE.md |
| research-loop | on | 12701 | 486 | 0* | fail: drips 2-3 Qs per round (owner's bundle rule) | rethink | entry point for autonomous-researcher is sound; only the interview pacing breaks the 1-2 rounds of 10-20 rule; a one-line fix, no merge |
| research-presentation | on | 3784 | 288 | 0 | pass | keep | thin router to `presentation.md` |
| results-artifact | on | 5793 | 468 | 0* | pass | keep | stats machinery the checklist delegates |
| review-draft | on | 5447 | 481 | 1 | pass | keep | critic-panel dispatch; checked distinct from reduce-ambiguity |
| review-paper | on | 3826 | 323 | 0* | pass (outline) | keep | critique of a draft (Nanda criteria), distinct from read-paper |
| review-pr-queue | off | 12966 | 488 | 0 | pass | merge-into babysit-pr | off, but babysit-pr routes "backlog" to it; make queue mode a babysit-pr reference |
| server-storage-tiering | on | 16155 | 145 | 0* | pass (outline) | keep | named by `project-hub` row in CLAUDE.md; server-side |
| session-sweep | on | 11153 | 715 | 3 | pass | trim-description | used; 715 B description is the longest |
| setup-channel | off | 6848 | 253 | 0 | pass (outline) | archive | already off |
| sharpen | user | 1897 | 327 | 0 | pass | keep | zero cost; new 2026-11-03 |
| skill-invocation-modes | user | 3714 | 128 | 0 | pass | archive | superpowers:writing-skills covers authoring; referenced only by catalog |
| slidev | on | 4214 | 495 | 0* | pass (outline) | keep | deck tooling, invoked through `bunx slidev` |
| spawn-session | user | 13441 | 143 | 0 | pass | keep | zero cost; referenced by aliases and hooks README |
| spec-artifact | on | 5300 | 284 | 13 | pass | keep | used; owns spec shape and comment round-trip |
| spec-interview | on | 3220 | 406 | 0* | fail: drips 2-4 Qs per round (owner's bundle rule) | rethink | owner's rule is 1-2 rounds of 10-20; merge with spec-interview-research and adopt interview-me's bundle protocol |
| spec-interview-research | on | 3456 | 495 | 0* | fail: drips 2-4 Qs per round (owner's bundle rule) | rethink | near-copy of spec-interview with another question bank; merge-into spec-interview |
| strategic-communication | on | 6648 | 378 | 11 | pass (outline) | keep | used; routes to fitting framework |
| sweep-ai-safety | on | 8341 | 143 | 0* | pass (outline) | keep | cheap description; script plus source registry |
| things3 | on | 11332 | 420 | 9 | pass (outline) | keep | used |
| tikz-diagrams | on | 3767 | 473 | 0* | pass (outline) | keep | paper-time tool (pdflatex not found on this Mac) |
| tufte-data-viz | on | 15379 | 390 | 0* | fail: dogma vs house style | rethink | mandates no gridlines, serif, off-white, which contradict house-plots' pastel soft grid; fold data-ink checks into house-plots |
| update-auto-mode | off | 12338 | 412 | 0 | pass | archive | already off; move the two-gate table to a doc if wanted |
| use-spark | on | 68951 | 280 | 0* | pass (outline) | archive | removed 2026-08-26, came back in sync commit 8ebb27c0 today; 69 KB; Gmail connector is the mail path |
| why | on | 4945 | 649 | 0* | pass | trim-description | sound epistemics; new 2026-11-03; 649 B description |
| wrap-up | user | 10608 | 192 | 0 | pass | keep | typed by the tmux-resume nudge |
| write-prose | on | 1564 | 226 | 7 | pass | keep | used; commissions the writer model, distinct from clear-writing |
| verification-planning | on | 1621 | 283 | 0 | fail: ceremony, no method | rethink | "EnterPlanMode for everything" gives no verification method; CLAUDE.md already holds the line; blast-radius and diagnosing-bugs carry method |

### Merge groups

- **spec-interview + spec-interview-research**: one interview skill with two question banks, using interview-me's bundle protocol. interview-me stays separate because it stress-tests a written plan.
- **openrouter-fusion into council**: council already chooses the channel. The OpenRouter HTTP notes become a council reference file.
- **review-pr-queue into babysit-pr**: queue mode becomes a babysit-pr reference. This also fixes babysit-pr's pointer to a skill that is off.
- **commit into commit-push-sync**: add a commit-only mode and keep the "why, not what" message rule.
- **tufte-data-viz into house-plots**: keep the data-ink checks and drop the style rules that conflict with the house style. Artifact charts stay with the built-in `dataviz`.

Checked and kept separate:

- **clear-writing, write-prose, review-draft and reduce-ambiguity** do different jobs: the standard router, commissioning the writer model, the critic panel, and the misread check. Each routes to the others.
- **catch-me-up and debrief**: one is a chat reply, the other is a reviewable page.
- **land, merge-worktree and commit-push-sync**: land calls the other two.
- **read-paper and review-paper**: one reads someone else's paper, the other critiques your own draft.

### Other findings

- **Description budget, ~70% confident on the mechanism.** The 59 skills with `load = on` carry 21.2 KB of descriptions; the listing dropped the description of about 19 of them in this session, so the model probably could not auto-invoke those. They were debrief, evidence-packs, fast-cli, inspect-ai-evals, land, mats-slurm, openrouter-fusion, research-loop, results-artifact, review-paper, server-storage-tiering, slidev, spec-interview, spec-interview-research, sweep-ai-safety, tikz-diagrams, tufte-data-viz, use-spark and why. Trimming descriptions should bring some of them back.
- **use-spark came back once** after a deliberate removal. It is likely written to `~/.claude/skills` by the Spark app, and that path is this repo through the symlink. Archiving it alone may not hold.
