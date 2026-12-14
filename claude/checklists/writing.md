# Writing

Clarity is not politeness or plain style. It is the reader finishing your sentence holding the idea you meant them to hold, and it fails in specific, checkable ways. This file collects the rules that survive contact with a real draft, ordered by how much a violation costs the reader.

## Submission prose serves the reader

A paper submission is a finished scientific argument, not the authors' work log. Lead with the research question, methods, supported findings and implications. Keep audit status, verification queues, unrun experiments, revision history and author decisions in separate internal notes, not the submission's prose or an appendix added merely to hold bookkeeping. A working artifact may expose these in a separate author-review view; its reader-facing narrative stays clean.

**A copy shared with collaborators carries only what they can use** (Yulong, 2026-12-08). The same holds for a mentor update, a Google Doc or a Slack post as for a submission: before it goes out, drop the tags, every working note (a FIXME, TODO, question or note tag, even glued to a word, a plain "TODO:", an unchecked task, and the sub-bullets under any of them; Yulong, 2026-12-09: the shared copy never carries FIXMEs or TODOs), the comments and answers written by the author or a model ("Updated 7 Dec", "Claude: partly", "(Yulong to decide)"), the struck-through items, the logistics, codes and spend kept for the author, and any Scratch block (a callout or heading labelled "Scratch" or "excluded from exports"; Yulong, 2026-12-10). Links stay only where a collaborator can open them: public papers and their code, public LessWrong or blog posts, and docs already shared with them. Links to private notes become plain text or go, and local file paths go entirely. A highlighted box in it is labelled by its own caption ("Open question: how should we compare readout methods fairly?"), never by a type word such as Note, Important or Warning (Yulong, 2026-12-14). Build the shared copy from the note by a script, never by hand-editing the copy, so the note stays the one home (`bear` skill, "Export to Google Docs"). Dollar costs of runs stay out of anything collaborators read, the note included, and live in `LOG.md` and the run's status file (Yulong, 2026-12-10: "we shouldn't be including things like costs, unless it is exorbitantly large (like more than a few thousands of bucks)"); a cost of several thousand dollars or more is the exception, because it changes what the team can decide. Spend estimates in chat replies to Yulong and the spend gate in `rules/experiments.md` are unaffected.

**Never name the author in the author's own document** (Yulong, 2026-12-09: "Things like this referring to me in the second/third person is usually LLM-generated and should be removed!"). In a note, report, artifact or spec that the author owns or that goes to collaborators, never refer to the author by name or as "you"; write the decision or the status itself. "A second seed or a larger model is Yulong's call" becomes "Open: a second seed or a larger model", and "Yulong waived that gate" becomes "we waived that gate"; "(proposed, Yulong to decide)" and "(speculative; Yulong to judge)" become "(proposed)" and "(speculative)". A decision that really waits on the author goes in the chat reply, or in a logistics section that the shared copy drops. Before finishing any edit or cleanup of such a document, search it for the author's name and fix each hit; the only exception is a heading that exists to be dropped from the shared copy, such as "(for Yulong)". The export script's removal of "(Yulong to decide)" asides is a backstop, not permission to write them. Why: on 9 Dec 2026 Claude had written all four of these phrasings into Yulong's research note.

**Name a quantity by what it counts, not by when or how it was run** (Yulong, 2026-12-08). "Agentic Misalignment, December, 200 positions" becomes "Agentic Misalignment, 200 sampled token positions": the month is an internal snapshot label a collaborator cannot decode, and "positions" leaves out that they are sampled token positions. Where two snapshots must be told apart, name what differs ("drift-checked rerun", "before the rerun"). The month stays only where time is the point, as in when a judge drifted. A count or sample size quoted in a deliverable ("60 positions", "12 rollouts") names where it comes from (the dataset, the method, how it was drawn and the key settings) or links to where that is stated; a bare, oddly specific number reads as an unexplained hyperparameter (Yulong, 2026-12-09).

**A reference explains itself where it appears, and links to where it is defined** (Yulong, 2026-12-10: "What post-hoc exclusion? What omitted disclaimer? Explain and link to the relevant section(s)."). When a note, report or shared copy mentions a term, exclusion, caveat, control or mitigation that is defined elsewhere, give a plain clause saying what it is and why it matters, then link to the section that defines it. "Results hold after the post-hoc exclusion" fails twice, since the reader has seen no exclusion and has no way to reach it; "Results hold after we drop the 14 rollouts whose tool calls failed (see [[/Exclusions|Exclusions]])" passes. A cross-reference to another part of the same document is a link, not bare text (`bear` skill, heading links); this includes an internal label such as a milestone (M1), an experiment code or an appendix name, which links to the heading or anchor where it is defined (Yulong, 2026-12-09). A link alone does not pass either: the clause comes first, so a reader who does not click still follows the sentence. A grouped summary, such as a list of scenarios or results, links each item to the section or figure that reports it (Yulong, 2026-12-10: "we should be linking to the relevant section").

**Describe a check or a limit by what it is, not by when it ran** (Yulong, 2026-12-10: "We shouldn't be including these low-level details like December and October experiments for collaborators."). In anything collaborators read, "the December check", "the October experiment", "R1" or "the 7 Dec run" names a moment in the author's log, which the reader cannot decode. Write what the check tested and what it showed ("a rerun with a fresh judge, which moved no verdict"), and link to the section that reports it. Dates and run names belong in the record: `LOG.md`, the run's status file, the run directory name.

**A proposal or answer written into a note is readable cold** (Yulong, 2026-12-10: "This is so terse and unparseable. I don't understand."). It opens with a sentence saying what changes and why, uses full section names or heading links instead of bare numbers, and draws a small diagram (a before-and-after outline or a Mermaid flowchart) when the structure of the document changes. Arrow-and-number shorthand such as "4.1 action rows + 4.4 → one section" fails: it compresses the proposal into a code only its writer holds. A table is fine for the record of what moves where, under the sentence, never in place of it.

**State a finding, not its log entry** (Yulong, 2026-12-09). "Reverse test result, 8 Dec: models that evade a probe can also evade a monitor" becomes "Models that evade a probe can also evade a monitor": the label and the date tell the reader when the author learned it, which they cannot use. The same goes for "Result, 8 Dec (pilot, one seed): …", which keeps only what changes the reading ("In a one-seed pilot, …"), and for a status lead such as "Confirmatory run launched 9 Dec, 12:42pm ET". Keep a date only where time is the point: a deadline, a milestone window, a spend snapshot, or the label of a model's update comment, which the share copy drops anyway. This holds in the note itself, not only in the shared copy, so fix it at the source when you write or edit a finding.

**A new result goes into the body and figures where its claim lives, not into a caveat about itself** (Yulong, 2026-12-11: "We should be updating the doc and plots based on this then!"). When a run finishes that bears on a claim, change that section's text, numbers and figure, and the summary and limitations that cite it; then delete each "not yet folded in", "now also has results" or "pending" line the result settles. A limitation that only announces newer results is a stale item (`communication.md`).

Replace habitual hedges with direct claims whose scope matches the evidence. Remove speculative filler rather than dressing it as a finding. Retain qualifications that change the scientific interpretation, relevant null or opposite results, and concise substantive limitations; a polished presentation does not enlarge the claim. Do the verification behind the scenes instead of repeatedly announcing it to the reader.

## PEEL paragraphs whose first sentences form the argument

Every paragraph is **Point, Evidence or Explanation, Link back to the point.** State the claim; give what supports it; close by connecting back, so the reader leaves holding the idea they entered with. A paragraph that ends on its evidence leaves the reader to infer the claim, and they will infer a different one.

The paragraphs then have to add up. A narrative is a sequence of PEEL units — A, B, C — arranged so the sequence itself argues something. **Read only the first sentence of each paragraph, and that should form the argument of the passage.**

The first-sentence test catches the failure that is invisible one paragraph at a time: a run of well-formed paragraphs whose points do not compose reads as competent and says nothing. Every unit passes; the whole fails.

## Open with an instability that costs the reader
<!--FIXME: I'm somewhat skeptical of this section-->

Open by making something the reader cares about visibly unstable, then name what that instability costs *them*. [McEnerney](https://singjupost.com/the-craft-of-writing-effectively-larry-mcenerney-transcript/): *"you have to generate a sense of instability. Words like, but, however, inconsistent, although, anomaly, show the situation to be unstable"* — and then *"show them that the instability imposes a cost on them. Not on you. On them."*

Locate the problem in the reader's world, never in your own curiosity. *"You open with: What I show you on page 8 is a problem. Whose problem? Readers. Not... your problem."* [McEnerney](https://singjupost.com/the-craft-of-writing-effectively-larry-mcenerney-transcript/) again: value *"lies in readers, not in the thing"*. An opening that explains why you found something interesting has not started yet.

## Sentence position carries more meaning than word choice

Readers expect particular kinds of information in particular places, so the highest-yield mechanics are [Gopen & Swan's](https://www.gatsby.ucl.ac.uk/~pel/misc/gopen_swan.pdf) reader-expectation principles:

**Start with what the reader already holds; end with what you want stressed.** Old information in the topic position links backward; the **stress position** before the full stop is where the reader expects the new idea worth emphasising. Then check that what actually lands there is what you meant to stress — trailing qualifiers, citations and hedges steal that slot.

**Follow a grammatical subject as soon as possible with its verb.** Anything long wedged between them *"is read as an interruption"*, and the reader *"resists recognizing anything in the interrupting material as being of primary importance"*.

**Put the action in the verb, not in a noun made from a verb.** *"Articulate the action of every clause or sentence in its verb."* [Williams](https://www.antoinebuteau.com/lessons-from-joseph-m-williams-joseph-bizup/) names the failure — nominalisations — and the fix: turn them back into verbs, so the subjects name the characters and the verbs name what those characters do (*Style*, via a summary — secondary source).

**One unit, one job.** *"Any unit of discourse, no matter what its size, is expected to serve a single function, to make a single point."* The rule is PEEL applied to sentences and sections as well as paragraphs.

**Give context before anything new.** *"Provide context for your reader before asking that reader to consider anything new."*

**A sentence is too long when it holds more ideas worth stressing than it has stress positions.** That is a test you can apply; word count is not.

Gopen & Swan warn against applying their own principles mechanically, and the warning belongs here: *"None of these reader-expectation principles should be considered 'rules.' Slavish adherence to them will succeed no better than has slavish adherence to avoiding split infinitives... any reader expectation can be violated to good effect."*

## Few claims, each hedged to its evidence class

Commit to one to three concrete claims, and make every section earn its place against them — for each section you should be able to say how it contributes and why removing it would hurt. [Nanda](https://www.lesswrong.com/posts/eJGptPbbFPZGLpjsp/highly-opinionated-advice-on-how-to-write-ml-papers): *"One important claim, with sufficiently strong evidence, can be enough for a great paper."*

Match the strength of each claim to the evidence class behind it: an **existence proof** needs at least one example; a **systematic** claim needs wide-context evidence; a **narrow** claim must state its precise conditions. *"Resist the temptation to overclaim for clicks"*, as [Nanda](https://www.lesswrong.com/posts/eJGptPbbFPZGLpjsp/highly-opinionated-advice-on-how-to-write-ml-papers) puts it.

**Never let a sentence leave ambiguous whether a result is yours or prior work's.** Misrepresenting prior work *"poisons the field, annoys your colleagues"*, in [Foerster's](https://www.jakobfoerster.com/how-to-ml-paper) words. Use one term per concept and never a synonym for work-specific terminology; treat every adjective as a suspected unsupported claim; expand each acronym before using it.

**Describe a figure at the level of its marks, not its conclusions.** [Farquhar](https://sebastianfarquhar.com/on-research/2024/11/04/how_to_write_ml_papers/): talk about the lines and the points, rather than only what you take them to show, and check that what you said about them is actually true.

## The abstract, intro and figures carry the reading

Most readers stop early: many read the abstract, some read the intro or skim the figures, few read the whole thing. Those three therefore earn as much editing effort as everything else combined, which is most of the words. Effort spread evenly across the document is, as [Nanda](https://www.lesswrong.com/posts/eJGptPbbFPZGLpjsp/highly-opinionated-advice-on-how-to-write-ml-papers) argues, effort spent mostly where nobody is looking. What that effort has to buy is checkable in the draft: **the abstract states the question and central supported findings, with only qualifications needed to interpret them**; the introduction ends with the claim in a single sentence; and each figure's caption says what to see in the figure without the body text.

[Foerster's](https://www.jakobfoerster.com/how-to-ml-paper) rule of thumb is that a draft carries about a third fluff, cut on the final pass. Check what is left rather than what was deleted: **no sentence only restates its neighbour, no paragraph opens by announcing what it is about to do, and the conclusion says something the introduction did not.**

## Reread cold; you cannot imagine a naive reader

The curse of knowledge is *"a difficulty in imagining what it is like for someone else not to know something that you know"*, and in *The Sense of Style* (via a [summary](https://sive.rs/book/SenseOfStyle) — secondary source) Pinker gives a remedy that is mechanical rather than imaginative: *"Show a draft to yourself, ideally after enough time has passed that the text is no longer familiar."* The reread itself is a working habit no reader can check. What it looks for is checkable: **every abstraction on the page is either defined there or replaced by something a reader could see**, because classic style *"minimizes abstractions, which cannot be seen with the naked eye"*. The project's own terms count first: a control such as "same-task placebo" or a coined word such as "echo" is defined at first use or in the signposted terminology list `presentation.md` asks for.

**McEnerney and Pinker disagree about explaining because they address different readers.** [McEnerney](https://singjupost.com/the-craft-of-writing-effectively-larry-mcenerney-transcript/) says do not explain — *"you explain stuff under the model of demonstrating to somebody that you understand it"*. Pinker says the curse of knowledge is fixed precisely by explaining: spell out the logic, supply the detail. McEnerney is talking to experts writing for their own field, where explanation reads as a competence display; Pinker is talking to writers whose readers genuinely lack the background. For a mixed AI-safety readership: **Pinker governs mechanisms, McEnerney governs motivation.** Explain how the thing works; do not explain why you find it interesting.

## Cut the LLM tics because they cost clarity

The goal is not to sound human. It is that each of these actively obscures the point:

- **Hedging openers** — "It's worth noting that", "Interestingly", "It is important to consider" — occupy the topic position with nothing, delaying the sentence's real subject.
- **False enthusiasm** — "Great question", "This is a fascinating area" — spends the reader's attention on your reaction rather than the claim.
- **Padding** — restating the question, excessive context-setting, a conclusion that repeats the introduction.
- **Uniformity** — every paragraph the same length and shape, so nothing signals which one matters.
- **Refusing to take a position** — presenting "both sides" where the evidence favours one. If you have a lean, state it and mark its confidence.
- **Bullet points for narrative or argument.** Chains of "because A, therefore B" belong in prose, where the connectives carry the logic. Save bullets and tables for comparable data and parallel independent items.
- **Dramatic framing** — "confesses", "blabbers", "clear win", "earns its keep" — trades precision for story; state what happened in the register the evidence supports.
- **Narrative self-reference** — "this half of the report", "five findings carry the report", "the most useful single view of our data" — the document talking about itself instead of the subject.
- **Lecturing the self-evident** — explaining standard practice the venue's readers already know (why results compare to chance). If every reader knows it, cut it.
- **Performative rigour** — sentences that announce the document's own discipline instead of exercising it: "each result names its setting", "every claim links to its source", "each names the experiment that resolves it". The reader sees whether results name their settings; saying so is signalling. Cut the announcement and do the thing (Yulong, 2026-12-07).
- **Rhetorical lead-ins** — an italic "*Next: if X, why Y?*" or "*Question: do readouts catch…?*" line before a section restates what its asserting heading already says, in a voice that reads as filler. Cut it; if the transition matters, one plain sentence states it.
- **Sentences addressed to no one** — "useful to benchmark designers", "a limit, not a readout result" as a bare label. Every sentence has a subject and says what follows for whom, or it goes. A bullet that only restates scope or points to another section carries no claim, so delete it rather than repair it: "Scope. This limits what our datasets can show about readouts; section 6 says what it means for benchmark design" goes entirely. The test is to delete the bullet and ask what the reader no longer knows (Yulong, 2026-12-09: "This line should be deleted altogether. It doesn't give any info. Why was it added in the first place?").
- **Provoking and deferring** — a claim that raises "why?" or "which ones?" and answers somewhere else. Carry the answer in the same sentence or the next.
- **Aphoristic headings and openers** — a metaphor standing in for the thing named ("the hardest corner"), a referent the reader must read on to decode ("the one we care about", "the most direct fix"), or an abstract noun as subject where the actor belongs ("Detection difficulty tracks..." rather than which method missed which sandbaggers). Two clauses are not the fault: "No Single Method Dominates; the Two Are Complementary" states both halves plainly. What fails is withholding the point until the body. The test, applied before the body is read: the line is understandable on its own, it names the concrete actor and the finding, and it could not headline three different paragraphs. "Detection difficulty tracks the threat model, and the hardest corner is the one we care about" plainly is **"C³ misses trained and emergent sandbaggers — 19% recall on the threat models that matter most."**

## "Clean up" means five edits in one pass

A request to "clean up" a document, note or draft asks for all five of these together, not the first alone (Yulong, 2026-12-09):

1. **Remove the scaffolding**: resolved FIXMEs, stray scratch text, and answer or comment blocks. Move each removed thread verbatim to a record file (in the run directory, or wherever the document's records live) and leave at most a one-line pointer.
2. **Fix the formatting**: bullet hierarchy, headings (`communication.md`), figure captions, tables, and one consistent style for numbers and intervals.
3. **Cut what does not earn its place**: unimportant or duplicated material goes, and each number has one home. Move a substantive cut to an appendix or the record rather than deleting it.
4. **Edit for clarity and style** against this checklist, including the search for the author's name (see "Never name the author in the author's own document" above).
5. **Leave the substance alone**: never change a number or the strength of a claim, and leave open FIXMEs and the author's in-progress text where they are.

Why: on 9 Dec 2026, asked to "clean up the doc", Claude only removed the FIXME threads, and Yulong had to spell out the other four.

## PR bodies make review bounded

A PR body states four things in order: what the change establishes or enables; the evidence and commands that support it; what the reviewer should inspect; and what is deliberately out of scope. Write the causal argument in prose, not as a copied commit message or a list of features.

Name the test environment when it affects the evidence. Link to source material, and state any limitation that could change the conclusion.

Do not hard-wrap prose in a PR body. Let GitHub wrap each paragraph, with blank lines between paragraphs; use bullets only for parallel independent items such as several test commands or reviewer checks.

## Reference drafts worth calibrating against

Calibrate against ML papers where the first paragraph frames the problem without waste, threat models are stated upfront, figures earn their space, and limitations are stated matter-of-factly rather than apologetically. Technical blogs with voice and depth belong too, Ferenc Huszár's [inference.vc](https://www.inference.vc/) among them. What to notice in each: the first sentence of every section does real work, concrete examples arrive before abstractions, and claims are direct — *"We find X"*, not *"our results suggest that X may potentially"*. Pieces that meet the bar:

- Sutton, [The Bitter Lesson](http://www.incompleteideas.net/IncIdeas/BitterLesson.html)
- Greenblatt et al., [AI Control: Improving Safety Despite Intentional Subversion](https://arxiv.org/abs/2312.06942)
- Khan et al., [Debating with More Persuasive LLMs Leads to More Truthful Answers](https://arxiv.org/abs/2402.06782)
- Kaiming He's papers

## Related

Page, slide and report form, where numbers go, and terminology: `presentation.md`. Results pages: `results-analysis.md`. `reduce-ambiguity` red-teams a finished draft for how it could be misread. `clarity-critic`, `narrative-critic`, `red-team` and `fact-checker` are the critic agents `review-draft` dispatches.
