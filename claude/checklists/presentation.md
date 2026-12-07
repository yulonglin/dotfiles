# Presentation

How research is presented — documents, slides, artifact pages and dashboards. The unit is **claim + figure + elaboration**, and the composition test is reading only the headings and first sentences: that alone should carry the findings. Sentence and paragraph mechanics live in `writing.md`; what a results page must *show* — evidence, provenance, review affordances — lives in `results-analysis.md`. This file is about form: efficient information transfer to an audience of busy collaborators, mentors and reviewers with only a few minutes to understand the work, in the register of a LessWrong AI-safety post or a NeurIPS paper.

The file doubles as a review pass: judge each item **Good / Needs improvement / Missing**, and for every problem say why it matters and suggest a concrete improvement — as an experienced empirical researcher seeing the work for the first time, without redesigning the visual style.

## Legibility is research time, not overhead

*Advice, not checklist items — neither can be judged from a draft, and both are why the rest of the file is worth applying.*

Two principles govern everything below. **Confusion is a debugging signal** — if someone unfamiliar with the latest work is confused by a term or a figure, the presentation is what needs fixing, not the audience. And **clear slides improve the research itself**: making results legible exposes missing controls, large error bars, weak baselines and unclear hypotheses. Time spent here is research time.

## Science goes in the body; logistics go in their own section

Decide who reads the document before writing it. Mentors, collaborators and reviewers read for the science: the question, the setup, what was found, on which data, and what it implies. **Logistics** — run IDs, experiment codes and slugs, file paths, commit hashes, cost in money or compute time, wall-clock, retries, and which agent did what — matter to Yulong and to nobody else. They go in one clearly marked `## Logistics` section at the end (or the run record), never threaded through the argument: a reader who meets a run ID or a dollar figure mid-paragraph has to discard it to keep reading, and the page reads as a work log instead of a result. The Logistics section is also where each descriptive name maps to its code and run directory.

Models, datasets, prompts, sample sizes, seeds and hyperparameters are science, not logistics. They stay in the body or its setup section, because a reader cannot judge the claim without them (`results-analysis.md`). A page written for Yulong alone (a status page, a debrief) may lead with logistics, but still keeps them in their own section.

## Plots carry pages, tables carry papers

On artifact pages, dashboards and slides, escalate by what the reader has to do with the number. **A comparison or a distribution goes in a plot** — escalate it and stop there, because the failure this prevents is a dense chunk of digits inside a sentence, where the reader has to hold every value in their head to compare them. A single headline number is stated once, on the figure or in its caption. **Values a reader looks up exactly stay in a table** — a plot read for exact values is chartjunk. Prose and captions then say qualitatively how to read the chart. Hyperparameters are settings, not results, and go wherever they are easiest to check.

Papers and reports still prioritise plots for clarity: figures carry every comparison a reader should read as positions on an axis, and tables hold only the exact values a reader looks up, with intervals and sample sizes in the cells.

The rule governs how **results are presented**. It does not govern the per-example tables a reader uses to **inspect evidence** — one row per sample, sorted and filtered from the headers — which are a `results-analysis.md` affordance. Results go in plots; evidence goes in tables you can sort and filter.

**Where the sources disagree: the two-bar chart.** Tufte says two bars are worse than a sentence; this file sends any comparison to a plot. Judge by what the two values are: the whole finding, quoted once, is a sentence; one comparison among several on the page is a plot, so every comparison reads the same way.

- **One estimate per table cell, with its interval and sample size, and a key under every results table** (Yulong, 2026-11-30). Two separate counts packed into one cell ("3/9 / 0/9") read as four numbers: split them into their own columns. Headers are plain words, not shorthand copied from a README. Any abbreviation a header uses (a set called "D") is defined in bold directly above the table, with one worked row in the key ("held-out GPQA: 15 caught by CoT − 3 also caught by action = 12").
- **Every claim gets a figure, and one figure per claim** — in status docs, results pages, reports and papers alike (Yulong, 2026-12-07). A result gets a plot; a mechanism or setup gets a diagram. A claim that has no figure yet carries a visible **figure needed** marker; it is not left as numbers in the text. A summary claim may open the page with its own summary plot.
- **Keep numbers out of running text.** One or two are fine where they describe a dataset or an eval ("92 prompts from GPQA"), state the single headline result, or sit in a figure caption. Past that, the numbers belong in a plot and the setup in a diagram. Intervals and n go with the number in the caption, the cell or a footnote, not strung through the sentence: prose carrying "0.31 [0.22, 0.41], n = 92" three times is a figure not yet drawn. A paper abstract follows its venue. Length of prose is not what is policed here — density of digits is.
- Conceptual material — system design, UML, infra, experiment design, eval structure — wants a **mermaid diagram**, not a paragraph describing a diagram.
- **Draw flows, states and graphs in Mermaid, not ASCII art, wherever Yulong reads.** Everything he reads in renders a ```` ```mermaid ```` fence: Artifacts through `md2artifact`, Bear notes, and `.md` files opened in Lettera on the Mac (Yulong, 2026-11-18). ASCII in a plain code block stays for what Mermaid lays out poorly, where position carries the meaning (a timeline, two columns side by side), and for terminal replies, which render nothing.

## Headings assert, sections elaborate

Every heading is either a claim, hedged to its evidence, or a question the section answers. Reading only the headings should give the findings. `## Results` becomes `## Token positions from assertion sentences are more useful for monitoring`. In papers (NeurIPS/ICML/ICLR), top-level section names follow the venue's conventions — Discussion, Limitations and Future Work — and no heading anywhere is imperative, metaphorical ("…So Deploy Two", "Resampling Pays") or dependent on its section to decode ("An Organism's Scaffold Leaks, and Without a Null That Leakage Reads as Detection"). Two clauses are fine when both state the finding plainly: "No Single Method Dominates; the Two Are Complementary" reads on its own. A heading the reader cannot understand before reading its section fails, however true it is — the plain-statement test is the aphoristic headings and openers entry in `writing.md`.

The claim-or-question test is section-scoped: inside a results or findings section every subsection heading must be a claim or finding with no exceptions, so a heading that describes setup instead — "Five Datasets, All With Instructed Sabotage", "Detection Is Judged Against Chance; a Behaviour-Free Baseline Flags Dataset Leakage" — means that material is misfiled into results, not that it needs a cleverer phrasing; move it to the setup section instead of sharpening the heading.

Setup, methods, problem-statement, related-work and appendix sections take the opposite treatment: plain descriptive names like "Detection Methods", "Reporting Conventions" or "Problem Setting" are correct as they stand, because there is no finding to state there, and forcing a claim onto a heading with nothing behind it is exactly what manufactures the metaphorical, aphoristic headings this section already bans.

State each research question in one sentence, and list them all at the top of the page.

## Say what you mean by the words you use

**A definitions section comes before the results whenever the page uses a control, condition, metric or eval setup the reader has not met, or changes one they have.** Yulong may have lost track of the change and collaborators never saw it, so go into real detail: what each condition is and what it controls for, what changed from the previous setup and why, how each metric is computed with one worked example, and what the null would be. A long section opens with a one-paragraph summary and folds the rest (a collapsed block or a linked appendix), so it does not bury the findings. FAQ at the bottom.

**Name an experiment, condition or baseline by what it does, never by a code.** "S11", "E4", "R1", "RQ3" and run slugs mean nothing to a reader who was not there, and every mention forces a lookup. Use a short descriptive name that says what varies — "the obfuscation-trained model, read by the original lens versus the improved lens", not "S11"; a baseline is "always flags", not "B0" — define it once in the definitions section, and reuse it verbatim. A plot legend may shorten it when the caption or definitions spell it out. Codes and slugs live in run records and the Logistics section.

Define every term, acronym and metric on first use — never use undefined jargon — in a callout if it carries weight. Use only vocabulary the AI safety and LLM literature uses, and only as it uses it — the reference set is ICML, ICLR and NeurIPS, the Anthropic Alignment Science blog, METR, OpenAI Alignment blog, Apollo Research, Redwood, GDM Safety (and potentially LessWrong/arXiV), so "common in the literature" is checkable rather than a matter of taste.

Watch the words that sound standard and are not:

- **arm** — what is an arm here, and what are the arms?
- **smoke test** — what does it exercise, and what would it fail to catch?
- **null** — what is the null, and what would the number be under it?
- **gate**, **ceiling**, **floor**, **cap** — of what, measured how?

Three habits that cost a review round each on 2026-11-30:

- **A metric gets a worked example, not just a definition.** "pass@10 is the share of prompts whose hidden step is in the top 10" drew a "??". What landed was one concrete prompt, its hidden step, what the lens printed, whether that counts as a hit, and how hits become the number ("25 of 92 prompts = 0.27"). The same goes for any unit the page counts: say what one unit is ("scoring a visit means…").
- **One word, one meaning, per page.** Don't let a word carry two senses on the same page: "checkpoint" for a saved training snapshot in one section and for a position inside a forward pass in another made a reader ask which was meant. When a field has its own term, use it and say whose it is (NDIF's "visit"), not a coinage.
- **A headline states the finding at its real strength and scope.** "CoT readouts mostly restate the CoT" invited "mostly? so what does it add?". When the honest answer is "nothing measurable", the heading says that. A finding shown on one dataset names that dataset rather than implying generality (`results-analysis.md`).

Placement, for anything the reader has to know to read a number: the name of the statistical test and the definition of the interval sit **adjacent to the number they describe** — in the caption, the cell or the sentence — not in a methods section the reader has to go and find. What the test and the interval must say for themselves is `results-analysis.md`. Reserve **P0/P1/P2** for priorities and nothing else.

Avoid buzzwords, corporate jargon and fluffy transitions. Avoid coining terms; when something genuinely is new, explain it the first time. Coinings feedback has already caught: “substrate” → dataset; “arm” → condition (“arm” is bandits-only at ML venues); “upstream” → name the actual source (the benchmark's authors, the original paper); “surface of record” → “we report the X surface”; “behaviour-blind diagnostic” → name it plainly (a length-only baseline); “finest step” → say the granularity in words. The test: would a reviewer who skipped the setup section know the word? The same goes for people and labs: “Vivek Hebbar at Redwood”, “Mary Phuong at GDM” — never “a group at X”.

Shipping mechanics: no FIXME/TODO/placeholder text that renders into the output — author notes are `%` or `<!-- -->` comments, resolved before shipping. No inline arXiv IDs; every citation verified against live metadata (title and full author list) before its entry is written (`check-bib-references`). Artifacts are mobile-first (~390px, wrapped code, capped SVG width); slides follow the 6×6 rule.

## Bullets carry the content; paragraphs frame it

Default to bullets over paragraphs, in reports, findings pages and posts alike — a bullet may hold a full paragraph, and leads with a bolded takeaway so the page skims. Plain paragraphs are for framing and transitions: the motivation, the bridge between sections, the closing implication. Split a bullet that holds two ideas. Like a LessWrong AI-safety post or a NeurIPS paper means a clear argument, defined terminology, setup before results and stated limitations — not a wall of text (Yulong, 2026-12-07: "bullets (or paragraphs in bullets) over paragraphs"). A paper's camera-ready prose follows its venue; `~/.claude/docs/paper-writing-style-guide.md` carries those conventions.

Beyond those leads, bold is scarce: defined terms at first use and the headline number. A bolded lead is a few words, never a whole sentence. A page with ten bolded sentences has zero emphasised ones.

## Findings arrive rated, so fixing is a choice

A review, audit or backlog handed to Yulong rates each item on **value, risk and effort** (H/M/L) and recommends fix now, follow up, or drop. Effort is coding-agent wall-clock plus Yulong's review time; risk is the chance the change breaks something, adds a bug or slows experiment iteration. Past about eight items, plot them — value against effort, risk as colour — so the quick wins and the costly low-value tail show at a glance. There is almost always something left to address, and each fix can bring a new bug, so another review round is itself an item with a cost: run it only when the last round found something that changes a real output (`coding-conventions.md`).

## Manage attention deliberately

Callouts, bolding and colour draw the eye to what matters; syntax highlighting on code. Show the high-level takeaway first; collapse transcripts, prompts, logs and JSON by default, expandable on demand. Progressive disclosure is the default — full transparency without cognitive overload.

Long or repeated units — samples, episodes, runs — each collapse independently, and the **collapsed row carries its outcome** so the page is skimmable closed.

**Show a result as a diagram, a plot and a transcript, not raw numbers** — in results pages, status updates, reports and slides alike (Yulong, 2026-12-05). Open with a diagram of the setup — a Mermaid flowchart of what flows into what and where each question sits — so the reader knows what was measured before any number. Put each comparison in a plot with a one-line "how to read it" caption, and keep tables of numbers below the figure, as the record.

**A results page shows real transcripts, not paraphrased case notes** (Yulong, 2026-11-30: "?? transcripts??"). Each claim about what a model or monitor did gets at least one verbatim excerpt (the input, the model's reasoning and action, each monitor's verdict and a rationale quote), short in the body — about six lines — with the full transcript folded beside it and linked to its source. Pull it from the run's files even when they live on a server. Paraphrase only to redact hazardous content, and say so.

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
- **Figure and caption match**: the caption names every drawn element (each series, marker, dashed line, reference line, panel) in the figure's own vocabulary (title, legend, axis labels), and nothing that is not drawn. Fix the figure text and the caption together, not one side.
- **One heading per diagram**: every diagram (Mermaid, SVG or drawn) sits under its own heading that states its point, followed by a one-line caption saying how to read it; two diagrams never share a heading, because stacked under one they read as a single figure and the reader cannot tell where one ends (Yulong, 2026-10-30).
- **Readability**: as large as reasonably possible, and still readable over screen sharing.
- **Simplicity**: prefer simple bar charts and line plots; avoid complicated visualizations such as dense heatmaps unless they communicate substantially better; avoid diagonal axis labels.
- **Labels**: label every axis, define every metric, and say whether **higher or lower is better**.
- **Condition labels explain their settings on hover**: on an Artifact or report page, every condition label in a plot or table carries a tooltip (hover, tap and keyboard focus) with its hyperparameters — model or lens, layer, prompt version, monitor, draws, the baseline it is compared against — generated from the run's config so it cannot drift. A static figure carries the same detail in its caption or a legend table (Yulong, 2026-10-15).
- **Numbers and uncertainty**: put important values directly on the marks. Every comparison plot draws its chance line and its null. Every estimate carries a 95% error bar or band where one can be had — copied from the source, Wilson for a proportion with known k/n, or a bootstrap over the unit of analysis (task clusters, not rollouts) — and the caption names the interval type and n. An estimate with no obtainable interval says so in its caption; never eyeball or invent one (Yulong, 2026-12-05).
- **Grouping and order**: group categorical points by what they represent (for example, dataset, then actor model, then judge or method), not by the observed metric. Keep the same identity-based order across related panels so readers can find the same condition. Preserve natural numeric order for budgets, time and other ordered interventions; use performance-ranked order only when the reader explicitly asks for a ranking.
- **Visual complexity**: roughly three to five colours unless there is a good reason not to, and few models or conditions per slide.

## Related

Sentence and paragraph mechanics: `writing.md`. What a results page must show, and the shape of a finding: `results-analysis.md`. Chart style: `house-plots` for papers, the built-in `dataviz` for artifact pages. Slide tooling: the `slidev` skill. Page mechanics, the annotation layer and `md2artifact`: the `artifact-writing` skill.
