# Checklist prune proposal

Light trim of `claude/checklists/` in worktree `heading-style` at HEAD `0f66de3e`. This is a read-only proposal: no repo file was edited.

**Result: 96,809 → 91,129 bytes, saving 5,680 B (5.9%).** The 15–20% target is not reachable under the brief's two constraints: remove no requirement that exists nowhere else, and keep the voice. Verbatim duplicates and anecdote shrink yield about 6%. The Tier C list at the end gives the larger cuts, each of which needs Yulong's call.

How this was measured: every proposed old→new replacement was applied to a copy, with an assertion that each old string matches exactly once, and the copy was then measured with `wc -c` (bytes, not characters). The script is `/private/tmp/claude/prune/apply.py`, the edited copy is `/private/tmp/claude/prune/copy/`, and the per-item bytes are `/private/tmp/claude/prune/items.json`. Line numbers are those in the current HEAD files.

Note: `presentation.md` and `communication.md` changed during this pass (commit `0f66de3e`, "headings: ground the rule in real exemplars"). The brief's snapshot totalled 96,476 B, and presentation.md grew by 333 B. The proposals below are rebased onto the new text.

Column key:

- **Tier**: A is a duplicate (the other copy is cited); B is an anecdote or example shrink with no requirement lost; Fix resolves a contradiction or a dangling pointer.
- **Purpose test** asks whether the rule that survives makes sense under a purposive reading, and whether a strong exemplar would do it. A fail gets the verdict *rethink*.

## presentation.md (22,433 → 20,532 B)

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

## writing.md (14,340 → 14,067 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| W1 | 50 | "expand each acronym before using it" | drop the clause | A: presentation.md:44 ("Define every term, acronym and metric on first use"), the terminology owner per writing.md:102 | pass | 37 |
| W2 | 72 | "a conclusion that repeats the introduction" | drop the clause | A: writing.md:58 ("the conclusion says something the introduction did not") | pass | 44 |
| W3 | 24 | Second McEnerney link in the same section | unlink the repeat | B: the same URL is at writing.md:22 | pass | 87 |
| W4 | 48 | Second Nanda link in the same section | unlink the repeat | B: the same URL is at writing.md:46 | pass | 105 |
| — | 19–25 | "Open with an instability that costs the reader" (carries Yulong's FIXME) | Tier C, Yulong's call | unique | pass: exemplar intros open on a stated risk or gap (the AI Control paper opens on models that might subvert safety measures, ~70% sure of the framing) | (957 if dropped) |
| — | 64 | McEnerney vs Pinker on explaining | keep | reconciled in text | pass | 0 |
| — | 79, 81 | Performative rigour; aphoristic headings | keep (the owner copies) | presentation.md:36–38 now point here | pass | 0 |

## results-analysis.md (18,393 → 16,741 B)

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

## research.md (8,414 → 8,366 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| S1 | 17 | "One variable per experiment is the default" | drop the clause | A: research.md:51 ("One factor at a time is the default…"), which also covers interactions | pass: He's ablation tables | 48 |
| — | 15 | Narrow-finetune confound rule | keep (owner) | sandbagging.md:21–23 is trimmed to point here | pass | 0 |
| — | 33–43 | Brainstorming list and the "I believe…" paragraph | keep | Yulong's voice | pass | 0 |
| — | 15 | "beside the headline arm" | Fix: "arm" → condition | C2 | — | 0 |

## experiments.md (7,405 → 6,537 B)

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

## results-analysis/sandbagging.md (12,203 → 11,498 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| B1 | 21–23 | "Owain Evans' train-on-A, test-for-implied-but-never-stated-B…"; "The confound rule… lives in research.md" | condense to the instance plus a pointer | A: research.md:15 (the template and the confound rule) | pass | 350 |
| B2 | 62 | "makes any resulting correlation unfalsifiable, because it is forced by construction" | trim to the local instance plus a pointer | A: research-core.md and results-analysis.md:120 | pass | 188 |
| B3 | 96 | "Model-organism work of this kind is evaluation methodology, not deployment…" | drop | A: ~/.claude/CLAUDE.md, AI Safety Research Context | pass | 169 |
| B4 | 86 | "the same-component-twice null from ../results-analysis.md" | Fix: repoint to the `results-artifact` skill | dangling: the rule is at claude/skills/results-artifact/SKILL.md:26, and git log shows it was never in results-analysis.md | — | −4 |
| B5 | 31 | "On one sabotage substrate" | Fix: substrate → dataset | presentation.md:61 bans "substrate" | pass | 2 |
| — | 25, 31 | "the third is the one that bites"; "has not been shown to read behaviour at all" | **rethink** | C1, C6 | fail: an aphoristic heading, and it contradicts results-analysis.md:17 | 0 |
| — | 33, 72, 82 | "sandbagging arm", "this arm", "adaptive arm" | Fix: → condition | C2 | — | 0 |

## README.md (4,335 → 4,102 B)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| M1 | 3 | "They fold his own meta-prompts directly — there is no separate source layer any more" | trim | B: migration backstory | pass | 94 |
| M2 | 28 | "Five of them… three about artifacts, and nine about running experiments" | trim to the cost | B: backstory; the cost ("edits land in one copy") stays | pass | 139 |

## results-analysis/jlens.md (5,933 B, no cuts)

| # | Line | Item | Verdict | Tier / evidence | Purpose test | Bytes saved |
|---|---|---|---|---|---|---|
| — | 5 | "The live thread moved on to ImpossibleBench arms after that date." | Tier C: is the file still current? Fix "arm" | C2 | — | 0 |
| — | 37, 45 | "the arm that collapsed", "the HF-transformers arm" | Fix: → condition | C2 | — | 0 |
| — | 7, 35, 39, 47 | Imperative headings ("Name which…", "Ask whether…", "Reconcile…") | keep, pending C6 | — | pass for a procedural checklist | 0 |

## results-analysis/monitoring.md (2,012 B, no cuts)

All its pointers resolve, and nothing is duplicated beyond deliberate references to the `../results-analysis.md` codebook rule.

## local-services.md (1,341 B, no cuts)

Six unique, checkable items.

## Contradictions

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

## Tier C: larger cuts that need Yulong

- writing.md:19–25, the "Open with an instability" section with its FIXME: 957 B if dropped. It passes the purpose test, so the lean is to keep it.
- The slides section, presentation.md:98–119 (3,139 B): condensing the rationale sentences could save more, but README.md:36 asks every rule to state its cost, and those sentences are the costs. Not measured.
- jlens.md (5,933 B) is pinned to the 2026-07-31 sweep, and line 5 says the thread moved on. Keep it if the nla-vs-cot line is live.

## Totals

| | Bytes |
|---|---|
| Before (HEAD 0f66de3e) | 96,809 |
| After Tier A + B + fixes (measured on the copy) | 91,129 |
| Saved | 5,680 (5.9%) |
| After also dropping writing.md:19–25 (Tier C) | 90,172 (6.9% saved) |
