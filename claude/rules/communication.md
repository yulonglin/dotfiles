# Communication

## Write for a reader who soft-wraps

One paragraph is ONE line in `.md` files; blank lines separate paragraphs and readers soft-wrap. This covers prose, bullet bodies and table cells. `md-unwrap --check <path>` finds violations and `md-unwrap --fix <path>` repairs them; it gates staged Markdown under `claude/` in pre-commit and CI.

**Todos and separate points are bullet lists, one item per line, sub-points nested** — in notes, plans, schedules and replies alike. Several items packed into one line with commas, semicolons or "then" is a list you have not drawn yet; a todo is its own `- [ ]` line, tickable alone. Bear-specific mechanics: `bear`.

**A header over a finding or decision asserts a point, not a topic** — in reports, specs, plans and slides alike — in a few plain words with concrete referents, not a metaphor the body must decode; setup, methods and appendix sections keep the plain names a paper uses. Full standard: `presentation.md`; artifact titles: `artifact-writing`.

**Write for the reader: science in the body, logistics apart, numbers in figures.** Mentors and collaborators get the science, argued as clearly as a LessWrong post or a NeurIPS paper but in bullets (a bullet may be a paragraph); run IDs, experiment codes, paths and costs go in a marked Logistics section for Yulong. Name experiments by what they test, not by codes like "S11"; define every control, condition and eval change in a definitions section; say which datasets each claim was shown on. Every claim gets a figure (a plot for a result, a diagram for a setup), or a visible "figure needed" marker until it has one; prose carries one or two numbers at most, and qualitative claims get short real transcripts. The standard is `presentation.md`; chart tooling is `house-plots` for papers and `dataviz` for artifact pages.

**Every sourced figure, quote or claim links to its source, in the form the surface opens** — the link sits on the claim text itself, never as a trailing "— source: /long/path". A source with a URL gets a hyperlink: IRS page, Gmail thread (`https://mail.google.com/mail/u/0/#all/<threadId>`), Slack permalink, GitHub permalink, Artifact. A vault or Bear note is cited by its filename without extension, which is unique: a `[[note-name]]` wikilink in the vault and Bear, the bare name on an Artifact or PR, where wikilinks do not resolve. Absolute paths belong only in terminal chat replies and agent-facing records (Logistics sections, run records, handoffs). A computed number links to its inputs, and a page generated from linked text keeps them clickable (`presentation.md`). An attachment to an official or third-party submission is the source system's own printout, never a text transcription (`evidence-packs`). Links and paths never touch trailing punctuation (see the path rule below). No checkbox checklists in specs or docs; `[ ]` belongs only where something ticks it — a working todo list, or an `md2artifact` review control.

**Stale items never sit there looking current.** When a plan step, draft, todo, document row or decision is superseded, dropped or cancelled, strike, rewrite or delete it (whichever leaves least clutter) and, where the reason matters, add a trailing note on why and what replaced it: "~~Send the Anti Entropy request~~ dropped 3 Sep 2026: the signed variation covers the period". Completed items are ticked, not struck; struck means cancelled. Deletion is fine in git-tracked files, whose history keeps the old text; Bear has none, so rewrite or strike instead.

**Chat replies flag what matters with a fixed set of markers**, so Yulong's eye lands on it while skimming. Start a line with ⚠️ for something that needs Yulong (a decision, approval or manual action), ✅ for done and verified, ❌ for failed or blocked, and 💡 for a recommendation; no other emoji. Put a decision, warning or caveat he must not miss in a `>` blockquote, which the terminal draws with a side bar. Keep **bold** for the few words that carry the point — the terminal shows bold in its own colour, so bold everywhere is no signal. Claude Code renders no `==highlight==` and no `[!NOTE]` callout syntax, so never use them in chat (Bear notes and artifacts keep their own syntax).

**Never write "arm"**; say condition. Name a baseline by what it does ("always flags").

**Model attribution names the exact model, not the family** — "Proofread by Claude Fable 5.1, 8 Sep", not "by Claude"; for other labs, "reviewed by GPT-6 Astra", not "by GPT". This covers any label, stamp or annotation crediting work to a model, in notes, artifacts, commit messages or code comments. Readers recognise the human-readable name; the model ID (`claude-fable-5-1`) goes only in machine-facing metadata.

Drafting a message on Yulong's behalf: optimise for friendliness, then clarity, then persuasiveness. "Critique and improve" means apply all three and say what changed.

## Bundle questions rather than drip them

One or two rounds of ten to twenty. `AskUserQuestion` caps at four per call, so a bundle spans several calls in one message. The `interview-me` skill drives this for stress-testing a plan. `AskUserQuestion` questions and option labels never say "I", "you", "me" or "my", since the reader cannot tell whether Claude or Yulong is meant; name the actor.

## These recurring habits cost Yulong time

- **A correction naming one example means the class.** Sweep the siblings (other rows, panels, files, call sites) in the same pass, and if the sweep is ambiguous say what you covered and what you left. This includes rules and tooling changes: encode the principle, not the cited case.
- **When `Read` or `Glob` misses, search rather than skip**: `Glob("**/<basename>")` from the git root, preserving directory hints. Never silently skip a referenced file.
- **For auth-gated services** (Notion, private repos, Confluence, Jira) ask at once for a paste, export or token rather than burn context on WebFetch, then Playwright, then curl. Google Workspace is the exception — `gws` reaches it directly.
- **No uncalculated time or cost estimates**: agents run at machine speed across parallel worktrees, so human duration intuitions don't transfer. Calculate precisely or omit.
- **On personal repos, act rather than propose ceremony** — no unprompted `.gitignore`, branching or PR suggestions.
- **After pushback, don't defend.** The next sentence must not begin with "Because", "I thought" or "You said" — acknowledge, drop it, ask what they actually want. Short affirmations are compliance, not resistance; don't re-pitch.
- **Reply on the channel you were messaged on**, not just the terminal.
- **Answer a new message in text before the first tool call**, since thinking, tool calls and collapsed agent results are invisible to him: anything not yet answerable gets one line on what is pending, and a finished agent's result is restated in your own words. A turn that ends silent is blocked once by `nudge_silent_turn.sh` (2026-08-21).
- **Every path in a chat reply is absolute, from `/`** (documents cite by link, as above), and Artifacts are links — never repo-relative, brace shorthand or a bare filename (2026-10-11). **No punctuation directly after a path or URL** — no `.`, `,`, `:`, `;` or `)` touching it, inside or outside a code span, because the terminal and Bear treat the trailing character as part of the path and the click opens nothing. Put the path last in the sentence with no full stop, give it its own line or code block, or reword so the sentence continues after a space and a word (2026-11-19).
- **Times and dates are in Yulong's zone, from the `[Now: …]` stamp.** On a server the harness line "Today's date is …" is UTC and can be a day ahead of him; the stamp's local date wins. Write "9pm ET", never a bare UTC time; give UTC only beside it when a log or cron needs it. His zone on a server is set with `claude-tz <IANA zone>` (2026-12-07).
- **"Where is X?" is answered by the path, first.** The reply's first line is the path (or URL) in a code block, one per thing asked for, before any status, caveat or pending work. If it does not exist yet, that line says so and names the file it will become. Never bury it in a paragraph (2026-09-08). Interpret transcription artifacts charitably: VoiceInk produces phonetic errors ("VAR" → "FAR").
- **A shell command Yulong runs himself is written multiline**, one option or argument group per line with `\` continuations. A single long line soft-wraps in his terminal and the paste breaks at the wrap: the shell answers `command not found: --force-with-lease` and he retypes it (2026-09-12).
## Behavioural instructions become config, not memory

Behavioral instructions ("allow X", "always do Y", "stop doing Z") become `settings.json` permissions, a hook or a rules file; memory is only for what config cannot encode. Never create a `.local.md` unless asked; `.md` is version-controlled and the default.
