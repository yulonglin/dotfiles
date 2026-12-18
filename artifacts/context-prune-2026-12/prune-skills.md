# Verdicts for all 74 local skills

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

## Merge groups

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

## Other findings

- **Description budget, ~70% confident on the mechanism.** The 59 skills with `load = on` carry 21.2 KB of descriptions; the listing dropped the description of about 19 of them in this session, so the model probably could not auto-invoke those. They were debrief, evidence-packs, fast-cli, inspect-ai-evals, land, mats-slurm, openrouter-fusion, research-loop, results-artifact, review-paper, server-storage-tiering, slidev, spec-interview, spec-interview-research, sweep-ai-safety, tikz-diagrams, tufte-data-viz, use-spark and why. Trimming descriptions should bring some of them back.
- **use-spark came back once** after a deliberate removal. It is likely written to `~/.claude/skills` by the Spark app, and that path is this repo through the symlink. Archiving it alone may not hold.
