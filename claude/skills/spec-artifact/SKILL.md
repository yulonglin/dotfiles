---
name: spec-artifact
description: Write and publish a spec or plan — the three mandatory sections, what to leave out, per-requirement variables, the commentable publish round-trip, and where plans come from. Also use to apply Yulong's native comments and "replace with:" edits on a published spec back to its source.
---

# Writing A Spec

Every spec is built around exactly three mandatory sections: **Overview** (what and why), **Requirements** (the contract — MUST/SHOULD behaviors, or variables and baselines for research specs), and **Acceptance Criteria** (how someone else verifies "done").

Those three names are structural and exempt from the assert-the-finding standard that governs every other header. A spec is a contract: its top-level shape is fixed so a reader can navigate any spec the same way, and a spec often has no finding yet to assert. Every header *below* them is not exempt — sub-headers inside Requirements and Acceptance Criteria state the claim or the behaviour they govern, not a topic.

Everything else is opt-in. Include a section only when there is a real answer for it, otherwise delete it — never fill it with "N/A" or "TBD". A three-section spec is complete, not unfinished.

No checkbox checklists: never `[ ]` markers, neither inline in prose nor as `- [ ]` sub-bullets. Use plain itemised `-` bullets. `[ ]` belongs only where something ticks it — a working todo list, or a review page's own checklist, which `md2artifact` renders as a live control the reviewer ticks. Ticks stay in the reviewer's browser, so ask for the verdict itself in a native comment or the chat.

## Each requirement that produces a number names its own variables

Not once at the top — per requirement. State the research question in one sentence phrased so an outcome could contradict it, the independent variable and its levels (including anything varied by accident), the dependent variable with its unit of analysis and how it aggregates, and the null: the value the number would take with no signal at all. The full treatment, including the null taxonomy, is in the `results-artifact` skill. A metric defined once in a shared reference can be cross-linked rather than restated.

## The bar for speccing is low

A spec is these three sections and often fits in a message. Don't escalate a two-condition contrast into a document — see `rules/experiments.md`.

## Plans are mostly generated, and reviewed the same way

Implementation plans come from sessions running the superpowers `writing-plans` skill, which owns their shape (bite-sized tasks, per-task test cycle) and their home (`docs/superpowers/plans/`). Don't restate that shape here — route to it. A plan that needs Yulong's review before execution is published exactly like a spec: through the round-trip below, one plan one URL.

## Publish it: the page takes edits back, not only objections

A spec exists to be argued with, and a file in a folder cannot be argued with — you cannot select a paragraph and say "no, not this". The published page takes the viewer's **native comments**, anchored on selected text, and a comment can carry a suggested edit as well as an objection. So every spec and reviewable plan runs this loop:

1. Write the source under `artifacts/<slug>/`, build with `md2artifact`, **commit source and built HTML together** (`artifacts/README.md` has the layout), publish with the capabilities `md2artifact --capabilities` prints, record the row per `artifacts-sync`. The closing reply carries the link, not only a path.
2. Yulong reviews on the page with native comments: he selects text (or presses `c`) and writes either an objection or **`replace with: <new wording>`** for a suggested edit. An empty `replace with:` is a deletion.
3. A session reads the threads through `ArtifactComments` and applies them to the committed source. The anchored quote is **rendered text**, not Markdown: locate it in the source and adapt the markup by judgment, never mechanically — a sed loop over the quotes corrupts the file. Answer each thread as `artifact-writing` § comments says: the answer goes in the page and the chat, the thread gets a one-line pointer, then resolve it.
4. Rebuild, update the committed HTML in the same commit, republish at the **same URL**, and mark what changed (`[!NEW]`, `{new}`). One spec keeps one link.

The native comment API has no strike-and-replace mode, so `replace with:` is the convention that stands in for it. md2artifact's own select-to-comment layer, with its Suggest-edit mode and Copy-all export, was removed on 2026-11-30; pages built before then still carry it until they are rebuilt, and comments stored in a browser on those pages are lost at the rebuild.

## Which repo the spec lives in

The spec goes in the repo whose work it is: a spec about a repo's code lives in that repo. A spec about Yulong's own working life — research directions, personal tooling, anything not about a public repo's code — goes in the private `dotfiles-personal` repo, which in practice is where most of them land. The dotfiles repo is public, and a branch in a public repo is public too, so a personal spec never lands on a branch here.

Page mechanics — what md2artifact builds, the comment workflow, what the viewer refuses — are in `artifact-writing`.
