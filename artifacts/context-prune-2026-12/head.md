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
