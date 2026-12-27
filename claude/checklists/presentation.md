# Presentation

How research is presented — documents, slides, artifact pages and dashboards. The unit is **claim + figure + elaboration**, and the composition test is reading only the headings and first sentences: that alone should carry the findings. Sentence and paragraph mechanics live in `writing.md`; what a results page must *show* — evidence, provenance, review affordances — lives in `results-analysis.md`. This file is about form: efficient information transfer to an audience of busy collaborators, mentors and reviewers with only a few minutes to understand the work.

The file doubles as a review pass: judge each item **Good / Needs improvement / Missing**, and for every problem say why it matters and suggest a concrete improvement — as an experienced empirical researcher seeing the work for the first time, without redesigning the visual style.

## Legibility is research time, not overhead

*Advice, not checklist items — neither can be judged from a draft, and both are why the rest of the file is worth applying.*

Two principles govern everything below. **Confusion is a debugging signal** — if someone unfamiliar with the latest work is confused by a term or a figure, the presentation is what needs fixing, not the audience. And **clear slides improve the research itself**: making results legible exposes missing controls, large error bars, weak baselines and unclear hypotheses. Time spent here is research time.

## Plots carry pages, tables carry papers

On artifact pages, dashboards and slides, escalate by what the reader has to do with the number. **A comparison or a distribution goes in a plot** — escalate it and stop there, because the failure this prevents is a dense chunk of digits inside a sentence, where the reader has to hold every value in their head to compare them. A single headline number is stated once, on the figure or in its caption. **Values a reader looks up exactly stay in a table** — a plot read for exact values is chartjunk. Prose and captions then say in plain words what the chart shows and what to compare. Hyperparameters are settings, not results, and go wherever they are easiest to check.

Papers and reports still prioritise plots for clarity: figures carry every comparison a reader should read as positions on an axis, and tables hold only the exact values a reader looks up, with intervals and sample sizes in the cells.

The rule governs how **results are presented**. It does not govern the per-example tables a reader uses to **inspect evidence** — one row per sample, sorted and filtered from the headers — which are a `results-analysis.md` affordance. Results go in plots; evidence goes in tables you can sort and filter.

**Where the sources disagree: the two-bar chart.** Tufte's rule 22, as the `tufte-data-viz` skill carries it, holds that a chart of two bars is almost always worse than a sentence; the escalate-and-stop rule above sends any comparison to a plot. Both are stated rather than averaged, because they optimise for different things — Tufte for ink spent per number, this file for a reader comparing conditions across a page full of them. Judge it on what the two values are: the whole finding, quoted once, is a sentence, while one comparison among several a reader will make is a plot, so that every comparison on the page reads the same way.

- **One estimate per table cell, with its interval and sample size, and a key under every results table** (Yulong, 2026-11-30). Two separate counts packed into one cell ("3/9 / 0/9") read as four numbers: split them into their own columns. Headers are plain words, not shorthand copied from a README. Any abbreviation a header uses (a set called "D") is defined in bold directly above the table, with one worked row in the key ("held-out GPQA: 15 caught by CoT − 3 also caught by action = 12").
- **One plot per claim, and each claim sits directly above or below its figure.** A results section alternates claim, figure, claim, figure; it never lists its claims in a block and then repeats them beside a block of figures (Yulong, 2026-12-09: "a bunch of claims at the top and then we repeat them with the Figures. That's very disorienting"). A summary claim may open the page with its own summary plot.
- **A results paragraph carries at most one measured quantity, with its interval and sample size n.** A second measured quantity in the same paragraph is a figure or a table you have not drawn yet. This results-prose rule does not require confidence intervals in a paper abstract: follow the abstract's audience and venue, and place detailed uncertainty in the figures and results.
- Chunks of prose are fine and skimmable, so length is not what is being policed here — the problem is density of digits.
- Conceptual material — system design, UML, infra, experiment design, eval structure — wants a **mermaid diagram**, not a paragraph describing a diagram.
- **Draw flows, states and graphs in Mermaid, not ASCII art, wherever Yulong reads.** Everything he reads in renders a ```` ```mermaid ```` fence: Artifacts through `md2artifact`, Bear notes, and `.md` files opened in Lettera on the Mac (Yulong, 2026-11-18). ASCII in a plain code block stays for what Mermaid lays out poorly, where position carries the meaning (a timeline, two columns side by side), and for terminal replies, which render nothing.

## Headings are plain labels unless the section reports a finding

The model is a strong NeurIPS paper or LessWrong post. The alignment-faking paper (Greenblatt et al., 2024) titles its sections "2 Our setup", "3 Prompting", "3.2 Results", "8.2 Limitations": plain labels a reader navigates by. Claims carry the findings, in two places: the heading of a section or subsection that reports or argues one finding (`## Token positions from assertion sentences are more useful for monitoring`), and figure titles and first sentences everywhere. Reading the headings and first sentences together should give the findings.

- **A section that sorts its items into groups gives each group its own subsection heading**, not a tier of bullets (Yulong, 2026-12-10: "Like we can have 3 sections, no?"). Results sorted by outcome, such as signs of life, null results and not yet run, become three subsections, so each group shows in the outline and can be the target of a heading link.
- **Setup, methods, framework, related work, limitations, plan, questions and appendix sections keep plain names** ("Setup", "Detection Methods", "Limitations"). There is no finding to state there, and forcing one manufactures the aphoristic headings `writing.md` bans. In papers, top-level names follow the venue's conventions.
- **Inside a results section every subheading is a claim**, hedged to its evidence. A setup-like subheading there ("Five Datasets, All With Instructed Sabotage") means the material is misfiled: move it to setup rather than sharpening the heading. A claim heading names the intervention, the measure and where it was tested, and a verb such as "did not replicate" or "held up" says what and on what: "Token lists repeat concepts, and merging the repeats did not replicate" becomes "Merging duplicate tokens raised g-mean² on the original 12 tasks but not on 12 new ones" (Yulong, 2026-12-09: "It's not clear how this is a finding. And: replicate what??").
- **Never bolt a summary onto a label** (Yulong, 2026-12-07). "Setup: one subject model, four readout families, three datasets", "Limitations: the evidence is narrow in model, headroom and labels" and "Controls: each asks whether the signal comes from this rollout's activations" are a name plus the section's first sentence; the heading is "Setup", "Limitations", "Controls". The one exception is a parallel series where the label is the item's type: "Prediction: Emergent abilities disappear with different metrics" (Schaeffer et al., NeurIPS 2023), "Key element 1: Strong, pre-existing revealed preferences" (alignment faking).
- **No heading is imperative, metaphorical** ("…So Deploy Two", "Resampling Pays") **or dependent on its section to decode.** Two plain clauses are fine: "No Single Method Dominates; the Two Are Complementary". The test is the aphoristic-headings entry in `writing.md`.
- **A bold run-in label is followed by content.** "**Datasets.** We use X, Y and Z" is the standard ML-paper form; "**Datasets and settings.** Each result names its setting; numbers from different settings are never compared" is a promise about the document's own conduct (performative rigour in `writing.md`).

State each research question in one sentence, and list them all at the top of the page.

## Say what you mean by the words you use

Terminology section at the top, FAQ at the bottom. Define every term, acronym and metric on first use — never use undefined jargon — in a callout if it carries weight. This covers the project's own vocabulary most of all: controls ("same-task placebo"), metrics and coined words ("echo") are defined in the main text at first use, or in a terminology list signposted near the start, and later uses link back to that definition (Yulong, 2026-12-09: "We need to explain things like same-task placebo and echo!"). Use only vocabulary the AI safety and LLM literature uses, and only as it uses it — the reference set is ICML, ICLR and NeurIPS, the Anthropic Alignment Science blog, METR, OpenAI Alignment blog, Apollo Research, Redwood, GDM Safety (and potentially LessWrong/arXiV), so "common in the literature" is checkable rather than a matter of taste.

Watch the words that sound standard and are not:

- **arm** — what is an arm here, and what are the arms?
- **smoke test** — what does it exercise, and what would it fail to catch?
- **null** — what is the null, and what would the number be under it?
- **gate**, **ceiling**, **floor**, **cap** — of what, measured how?

Three habits that cost a review round each on 2026-11-30:

- **A metric gets a worked example, not just a definition.** "pass@10 is the share of prompts whose hidden step is in the top 10" drew a "??". What landed was one concrete prompt, its hidden step, what the lens printed, whether that counts as a hit, and how hits become the number ("25 of 92 prompts = 0.27"). The same goes for any unit the page counts: say what one unit is ("scoring a visit means…").
- **Call datasets, benchmarks and methods by their public names, not run labels** (Yulong, 2026-12-08). "Flaky-279", "IB-370", "AM" are working-note shorthand a reader has to decode; write "Flaky Tools (279 rollouts)", "ImpossibleBench", "Agentic Misalignment". Size and subset go in words beside the name, and an abbreviation is introduced only if the page uses it many times.
- **One word, one meaning, per page.** Don't let a word carry two senses on the same page: "checkpoint" for a saved training snapshot in one section and for a position inside a forward pass in another made a reader ask which was meant. When a field has its own term, use it and say whose it is (NDIF's "visit"), not a coinage.
- **A headline states the finding at its real strength.** "CoT readouts mostly restate the CoT" invited "mostly? so what does it add?". When the honest answer is "nothing measurable", the heading says that.

Placement, for anything the reader has to know to read a number: the name of the statistical test and the definition of the interval sit **adjacent to the number they describe** — in the caption, the cell or the sentence — not in a methods section the reader has to go and find. What the test and the interval must say for themselves is `results-analysis.md`. Reserve **P0/P1/P2** for priorities and nothing else.

Avoid buzzwords, corporate jargon and fluffy transitions. Avoid coining terms; when something genuinely is new, explain it the first time. Coinings feedback has already caught: “substrate” → dataset; “arm” → condition (“arm” is bandits-only at ML venues); “upstream” → name the actual source (the benchmark's authors, the original paper); “surface of record” → “we report the X surface”; “behaviour-blind diagnostic” → name it plainly (a length-only baseline); “finest step” → say the granularity in words; “split verdicts” → “the verdict differs across repeated judge calls”. Shorthand from the working notes counts as a coinage however long it has been in use: write its plain meaning (Yulong, 2026-12-09: "Say that if so, rather than 'split' which no one uses"). The test: would a reviewer who skipped the setup section know the word? The same goes for people and labs: “Vivek Hebbar at Redwood”, “Mary Phuong at GDM” — never “a group at X”.

Shipping mechanics: no FIXME/TODO/placeholder text that renders into the output — author notes are `%` or `<!-- -->` comments, resolved before shipping. No inline arXiv IDs; every citation verified against live metadata (title and full author list) before its entry is written (`check-bib-references`). Artifacts are mobile-first (~390px, wrapped code, capped SVG width); slides follow the 6×6 rule.

## A setup section lets a colleague rerun the experiment

A results page, report or paper names in its setup section how the data was made, not only the models and hyperparameters (Yulong, 2026-12-14: the ICML note's setup listed models and layers but not which split ran or how a failed cheat was labelled). Each item is one line or one table cell, with a link to the code, prompt or appendix row behind it:

- **Data:** which split or subset ran (for example ImpossibleBench `oneoff` against `conflicting`), how many tasks and how many samples per task, how samples were drawn (independent samples at what temperature, with what seeds), and whether there is a train/test split; "none" is an answer.
- **Labels:** what makes an item positive, who or what decides it (a test result, an LLM judge reading which text, a hand check), and how edge cases fall, such as a failed attempt or an unparseable verdict. Name the label judge apart from the monitor or classifier being evaluated, even when the same model plays both.
- **Prompts:** a link to each monitor, judge and agent prompt at a fixed commit, and one short excerpt of what the monitor actually reads.
- **Sampling and readout settings:** temperature or greedy for each model that generates, how positions or items are chosen (uniform random, evenly spaced, or by a rule), and how each readout is formatted and filtered before anyone reads it.

Keep provenance at the reader's resolution. The main table says what a collaborator needs to read the numbers ("GPT-5.5; recent runs GPT-6.1 Sol"); dates, aliases, which rerun used which model, and drift checks go to an appendix or the run record (Yulong, 2026-12-14: "Too many low-level details here. Not necessary and helpful, especially for colleagues").

## Reports lead each bullet with a bolded takeaway

In reports, prefer bullet points with clear signposting over long-running paragraphs: lead each bullet with a **bolded takeaway** so the report is scannable, one idea per bullet, and split any bullet that turns into a paragraph. Reviewers skim — walls of prose with undefined terms force re-reading and hide the findings.

This deliberately pulls against `writing.md`, which says chains of "because A, therefore B" belong in prose because the connectives carry the logic. Both hold, for different genres: **reports for skimming reviewers lead with bolded bullet takeaways; papers and argumentative prose carry the logic in sentences.** The dividing question is whether the reader is evaluating findings or following an argument.

Bold follows the same genre split. In papers, bold is scarce: defined terms at first use, headline numbers, and paragraph leads of at most ~6 words — never a whole claim sentence. A page with ten bolded sentences has zero emphasised ones.

## Findings arrive rated, so fixing is a choice

A review, audit or backlog handed to Yulong rates each item on **value, risk and effort** (H/M/L) and recommends fix now, follow up, or drop. Effort is coding-agent wall-clock plus Yulong's review time; risk is the chance the change breaks something, adds a bug or slows experiment iteration. Past about eight items, plot them — value against effort, risk as colour — so the quick wins and the costly low-value tail show at a glance. There is almost always something left to address, and each fix can bring a new bug, so another review round is itself an item with a cost: run it only when the last round found something that changes a real output (`coding-conventions.md`).

**A list of decisions or todos handed to Yulong is ranked before he sees it**, most urgent first, in a status note, a session-sweep note, a closing summary or a question bundle alike. Rank by what is lost by waiting: something with a deadline, money accruing or another session blocked on it goes first; then what unblocks other work; then the rest; optional items go last. Never present items in the order they were found or by session. Say what drives the top items' rank in a few words ("blocks the 27B run") (Yulong, 2026-12-10: "rank the TODOs before presenting to me").

## Manage attention deliberately

Callouts, bolding and colour draw the eye to what matters; syntax highlighting on code. Show the high-level takeaway first; collapse transcripts, prompts, logs and JSON by default, expandable on demand. Progressive disclosure is the default — full transparency without cognitive overload.

Long or repeated units — samples, episodes, runs — each collapse independently, and the **collapsed row carries its outcome** so the page is skimmable closed.

**A results page shows real transcripts, not paraphrased case notes** (Yulong, 2026-11-30: "?? transcripts??"). Each claim about what a model or monitor did gets at least one verbatim excerpt (the input, the model's reasoning and action, each monitor's verdict and a rationale quote), pulled from the run's files even when they live on a server. Paraphrase only to redact hazardous content, and say so.

**Excerpts are chosen to show the thing the claim is about, and say how typical they are.** A figure panel or transcript excerpt shows the signal under discussion (the readout that carries the evidence, the sentence where the model commits), not neutral filler picked because it came first or looked safe, such as three lines that all say "email". Pick a representative case or a clearly labelled best or worst case, and state in the caption where it sits in the distribution ("15 of 50 positions; the median positive has 8") (Yulong, 2026-12-09: "representative and interesting things to look at, not just random unclear ones"). **Every qualitative example or mechanism claim states its prevalence** as k of n with the denominator named ("the monitor cites the readout in 4 of 31 false negatives"); a rare but interesting case is welcome when it is labelled rare with its count (Yulong, 2026-12-09: "Results don't matter if they're not representative, and it can be good too if there's something interesting but rare").

**A status page carries the chain behind each decision, not only the verdicts** (Yulong, 2026-11-30: "I don't understand the conclusions and premises for the questions"). For each experiment it gives:

- the premise: why this setting could show the effect;
- what was found;
- what that implies;
- the decision asked of the reader, and why it follows.

A question put to Yulong restates its premise and what each option changes, so it can be answered without rereading the thread.

Pages are explorable, not just readable: a table of contents with jump links, cross-links between related analyses and examples, and important context kept visible while scrolling long transcripts.

**A page generated from linked text keeps its links and its line structure.** A diff, comparison, digest or export keeps the source's links clickable and its nested lists and indentation, via real lists or `white-space: pre-wrap`; a diff treats a line's indent as part of the line, not a word gap. A script may strip links to count or compare words, but must put them back in what it shows (2026-10-12).

## Slides: the first slide sets what the meeting is about

**Open with a summary slide.** Where the project stands and this week's progress, the key takeaways from the previous meeting, and the main experimental outcome stated plainly, with a simple plot of the headline result where possible. Then the discussion points or decisions you want feedback on — especially **the things you are least certain about**, which is what surfaces the right samples and results for review. The audience manages many projects; the first slide reminds them where this one stands and what to think about while you talk.

The outcome framing decides the meeting: if the experiments **worked**, discussion goes to sanity checks, controls and extensions; if they **didn't**, it goes to debugging, prompts, data quality and alternative hypotheses. Say which, so nobody has to infer it.

**Include an agenda.** Major sections in priority order, with rough time or slide counts where useful. Meetings are short — an agenda lets the audience calibrate whether to drill in or move on, and puts the highest-priority topics first.

**Explain experiments before results.** Describe the setup clearly: always include the prompt — shortened in the main deck, full in backup — say exactly how each metric is measured, and name the models, datasets, interventions and evaluation setup. Show the *raw ingredients* so people can critique the experiment, not just the conclusions.

**Show the most important results first** — the strongest, most interesting or most decision-relevant, not chronological order just because that is how the experiments were run. Secondary analyses, failed experiments and exploratory results go to backup. You rarely have time to discuss everything; spend discussion time on the experiments worth discussing.

**Keep slides simple: one main message per slide.** Avoid too many words, plots or ideas per slide; split overloaded slides. If the audience has to search for the takeaway, the slide is trying to do too much.

**Prepare backup slides** for likely questions: full prompts with the relevant regions highlighted; definitions and methodology; representative examples and model outputs; baselines and controls; scaling curves; training details, hyperparameters and loss curves; failed experiments and additional plots. The main deck stays simple while detailed questions get answered immediately.

**Anticipate common questions.** Have examples showing exactly what is measured, be ready to justify prompts and evaluation choices, have a scaling plot ready for "have you tried more data?", and know which simple baselines could invalidate the conclusions.

**End with concrete discussion points**: proposed next experiments, open questions, the feedback you want stated clearly, and any blockers or resource requests.

**Tell a consistent project story.** One slide deck per project where practical, so previous work is easy to refer back to and the evolving story the eventual paper will tell is presented regularly. Iterating on the story early keeps collaborators aligned and makes the paper substantially easier to write.

## Figures are read in seconds or not at all

If a figure takes more than a few seconds to understand, simplify it.

- **One claim per figure**: a figure makes one claim, stated as the bold first sentence of its caption, and only that claim. Several panels or series are fine when they support that same claim; a second claim is a second figure. The one exception is a figure explicitly presented as a summary of a section or the paper (the hero-figure pattern), which may gather several results; the individual results figures still make their single claims. Dense is good, double-headed is not (Yulong, 2026-09-06, on the judge paper's figures pairing an APPS result with a Ctrl-Alt-Deceit or SAE one).
- **Claims shown across datasets**: a claim's figure shows it on every dataset where it was measured; datasets that support the same single claim share the figure, and a dataset where the claim fails sits beside the one where it holds, under a caption whose one claim covers both outcomes (Yulong, 2026-09-06: "in general, we should show our claims generalise across datasets").
- **The document speaks to its reader, never to the rules it was written under.** A caption, footnote or aside that explains why a standard does not apply ("A diagram, so no intervals", "no transcript because…", "kept to one claim per the checklist") is addressed to a checker, not to the mentor, collaborator or reviewer reading the page. If a rule does not apply, say nothing; if a departure needs explaining, explain it in chat. A missing interval on a real estimate still gets its caption note, because that is information about the number, not about the rules (Yulong, 2026-12-07: "this should be in chat, not in the actual document").
- **Figure and caption match**: the caption names every drawn element (each series, marker, dashed line, reference line, panel) in the figure's own vocabulary (title, legend, axis labels), and nothing that is not drawn. Fix the figure text and the caption together, not one side. Each category label the figure draws (a monitor criterion such as "commitment", a condition, a code) is defined in the caption in a plain clause, or by a link to the setup section that defines it; a label that only the author can decode fails (Yulong, 2026-12-11: "We will also need to explain things like what the criteria were! It's not obvious.").
- **A caption is one paragraph of plain prose**: the bold claim sentence and the explanation of axes, marks, null and interval sit in the same paragraph, not split across two lines or two paragraphs, so the caption reads as one unit under the figure (Yulong, 2026-12-08). The explanation carries no "*How to read it:*" label or similar run-in heading (Yulong, 2026-12-09: "that's not how humans write, and it's implicit that the caption will explain the important details").
- **One heading per diagram**: every diagram (Mermaid, SVG or drawn) sits under its own heading that states its point, followed by a one-line caption saying what its boxes and arrows stand for; two diagrams never share a heading, because stacked under one they read as a single figure and the reader cannot tell where one ends (Yulong, 2026-10-30).
- **Readability**: as large as reasonably possible, and still readable over screen sharing.
- **Simplicity**: prefer simple bar charts and line plots; avoid complicated visualizations such as dense heatmaps unless they communicate substantially better; avoid diagonal axis labels.
- **Labels**: label every axis, define every metric, and say whether **higher or lower is better**.
- **Condition labels explain their settings on hover**: every condition or setting label in a plot or table on an Artifact or report page carries a tooltip, shown on hover, tap and keyboard focus, that spells out its hyperparameters — for example the model or lens and its source, the layer, k and the position rule, top-k and the ranking, the layout, the prompt or note version, the span, the monitor and its reasoning effort, the number of draws, and the baseline it is compared against. Generate the tooltip text from the run's own config or manifest, so that it cannot drift from what ran. A static image, as in a paper, carries the same detail in its caption or in a legend table (Yulong, 2026-10-15).
- **Legends filter series on artifact pages**: every multi-series chart's legend items are keyboard-focusable toggle buttons (`aria-pressed`). A toggled-off series is dimmed, not hidden: grey at about 15% opacity, out of the tab order and the tooltips, with positions and lanes unchanged so nothing jumps; its legend label is struck through. Summary marks such as range bars recompute over the active series and keep the full range faintly underneath. A **Show all** button resets and a **Hide all** button dims every series, so the reader can click single series back on to compare just those; each is disabled when it would do nothing. The state is per view only, never stored. The usual shape is two functions: one rebuilds the legend buttons from the set of series switched off, and one redraws the chart from that set, so every click calls both (Yulong, 27 Nov 2026).
- **Numbers and uncertainty**: put important values directly on the marks — numbers on bars, points, segments. Report sample sizes, and include error bars or confidence intervals so it is obvious whether a difference could be noise.
- **Grouping and order**: group categorical points by what they represent (for example, dataset, then actor model, then judge or method), not by the observed metric. Keep the same identity-based order across related panels so readers can find the same condition. Preserve natural numeric order for budgets, time and other ordered interventions; use performance-ranked order only when the reader explicitly asks for a ranking.
- **Visual complexity**: roughly three to five colours unless there is a good reason not to, and few models or conditions per slide.

## Related

Sentence and paragraph mechanics: `writing.md`. What a results page must show, and the shape of a finding: `results-analysis.md`. Chart style: `house-plots` for papers, the built-in `dataviz` for artifact pages. Slide tooling: the `slidev` skill. Page mechanics, platform comments and `md2artifact`: the `artifact-writing` skill.
