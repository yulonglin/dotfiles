---
name: compute-spend
description: Track compute spend and credit left across LLM APIs and Modal, refresh the Compute Credits dashboard, flag which accounts need a top-up (every Thursday, so credit lands before the weekend), and draft and file MATS compute requests one at a time through Chrome after Yulong approves each text. Use on "how much have I spent", "how much credit is left", "do we need top-ups", "Thursday top-up check", "a key returned 402", "make / file a compute request", "top up OpenRouter / OpenAI / Modal", or before a run whose estimate is over $100.
---

# Compute Spend

Spend runs on the Mac and on the hn server, against accounts some of which other people own, so no local log sees all of it. **The provider is the source of truth for spend; the BWS secret `CREDIT_LEDGER` holds what only a person knows** (dashboard balances, approved top-ups). Ledger format and what each provider lets us see: `/Users/yulong/code/dotfiles/docs/credit-ledger.md`.

## Read what is left

```
uv run /Users/yulong/code/dotfiles/claude/agents/llm-billing.py --credits
```

Add `--json` for machine-readable rows. Run it with the sandbox disabled: the script calls `secrets` as a child process, and `bws` inside the sandbox fails its TLS check (OSStatus -26276). Only a bare `secrets get|ls|check|doctor` is excluded from the sandbox (`sandbox.excludedCommands` in `claude/settings.json`), and a pipeline is not.

- OpenRouter is exact; Modal is an estimate from monthly billed cost; OpenAI and Anthropic are an upper bound (`≤`), because their cost APIs need an org admin key we do not hold. Say which kind each number is.
- A key returning HTTP 402 is out of credit. Record it and propose a compute request; do not switch to another person's key on your own.

## Refresh the Compute Credits dashboard

The dashboard is https://claude.ai/artifact/Fv9BVqgQfo2Cby3gF4zQgU and its page source is `/Users/yulong/code/dotfiles/artifacts/compute-credits/index.html`. It shows an uploaded snapshot, because the keys live in Bitwarden on this Mac and no claude.ai connector reaches them. To refresh:

1. Write the JSON to `/Users/yulong/vault/tooling/dotfiles/assets/compute-credits/credits-<date>.json`. **Never commit it: the dotfiles repo is public**, and the rows hold per-account balances.
2. Upload that file to the dashboard with `Artifact` (`url`, `file_path`, `asset: true`).
3. `ArtifactData` `update` on `datasets/credits`: set the new `source.url` and `source.name`, and `updated.at` to the snapshot's `generated_at`.

The page marks each account "Top up now" (empty or at or below $0), "Top up soon" (under the page's `THRESHOLD`, $100), "Add balance" (no known figure) or "OK". On Thursdays it shows a banner asking for requests to be filed that day.

## File a MATS compute request

Compute requests top up only the MATS accounts, exactly one per service: `openrouter-mats`, `openai-mats-10`, `anthropic-mats-stream-10` and `modal-elj-c8-wen` (Yulong, 2026-12-07). The list lives in `MATS_ACCOUNTS` in `custom_bins/credits-check` and `MATS` in `artifacts/compute-credits/index.html`; change both together. Every other account (personal, `tomek`, `openrouter-openai`, older MATS cohorts) is topped up by its owner, so a low balance there is a message to the owner, not a request.

1. **Size it from evidence.** Use the dashboard, the run's cost estimate and the ledger. Check the MATS dashboard for requests already filed or pending before drafting, so nothing is requested twice.
2. **Draft every request in one file** under the project's `docs/`, giving each its provider, account, amount, any cap, "already set up" and the project name (for example "interp-based monitoring approaches"). Usually no justification or comment is needed; at most add a very brief one (Yulong, 2026-12-07). The form's "Application within project" field takes the project name. Leave the three invite questions (MATS scholar collaborators, mentor, external collaborators) unticked unless Yulong names someone, and tick the credentials agreement only with his yes for that batch. The dashboard's Compute page (`https://dashboard.matsprogram.org/alum/compute`) shows allocated and spent per platform: check it before drafting, and after each submit to confirm the allocation rose exactly once (a submit can fail with a server error yet look done). Take every figure from a source (the credit report, the ledger, a run's estimate) and mark the rest `[CHECK]`.
3. **Get approval in chat.** Yulong approves each request by name and amount. A draft is not an approval.
4. **Submit one at a time** through Claude in Chrome on the MATS dashboard. Read the form first; if its fields differ from the draft, show the mismatch instead of adapting the text. Before each submit, read the filled form back against the approved text; after it, confirm the request shows in the dashboard's list before starting the next.
5. **Record it.** Log the submission in the project `LOG.md` with date and amount, and give Yulong the ledger line to add: `{ date = "<YYYY-MM-DD>", kind = "topup", amount = <n>, note = "MATS compute request <link>" }`. Only a person edits `CREDIT_LEDGER` (`secrets edit`), because one secret edited from two machines is last-write-wins.

If the Chrome extension is not connected, say so and stop after step 3. Never type a password or payment detail into any page.

## Caps live at the provider, not in a proxy

Hard limits belong where the money is: an OpenRouter per-key credit limit, the provider consoles' own budget settings, and `REMOTE_KERNELS_BUDGET` for Vast and RunPod machines (alignment-hive `plugins/remote-kernels/skills/setup/SKILL.md`), which stops machines when a session's budget runs out. Check a provider's current setting names on its own page before telling Yulong they exist.

A LiteLLM-style proxy is the wrong tool for this. It sees only traffic routed through it, which leaves out direct experiment calls from other machines, Modal and GPU rentals. It would also hold every key in one place, and LiteLLM itself reported compromised releases in March and October 2026.
