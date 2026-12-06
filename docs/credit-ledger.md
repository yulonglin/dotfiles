# Credit Ledger: How Much Each API Account Has Left

`uv run claude/agents/llm-billing.py --credits` prints the credit left on each billing account. Spend runs on the Mac and on the hn server, so the source of truth cannot be a local log: **the provider counts spend, and the BWS secret `CREDIT_LEDGER` holds what only a person knows** — balances read off a dashboard and top-ups such as approved MATS compute requests. `secrets get` reaches it from every machine.

## What each provider lets us see

Measured 2026-12-06 with the keys in BWS.

| Provider | Spend readable? | What `--credits` prints |
|---|---|---|
| OpenRouter | Yes, live: `/api/v1/key` (key cap) and `/api/v1/credits` (account credit) | **exact**: the smaller of the two. The key cap alone (`limit_remaining`) is not money in the account. Where the account balance is hidden (the `mats` and `openai` keys, whose accounts others own), **key cap** (`≤`), lowered by any ledger figure |
| Modal | Yes: `modal billing report` per workspace token | **estimate**: ledger credit since a date minus metered spend since then |
| OpenAI | No: project keys get 403 (`api.usage.read` missing) on `/v1/organization/costs` | **upper bound** (`≤`): the ledger figure, since spend after it is not visible |
| Anthropic | No: non-admin keys get 401 on `/v1/organizations/cost_report` | **upper bound** (`≤`), as for OpenAI |

The MATS dashboard is not a source: most of its spend data is missing.

## Ledger format

One `[[account]]` per billing account (provider plus org), not per key: one org can hold several keys, and key labels get renamed. Amounts are USD. `"unknown"` is a placeholder and prints as `unknown`, never as 0.

```toml
[[account]]
id = "openai-mats-10"            # your name for the account
provider = "openai"              # openrouter | openai | anthropic | modal
org = "spare-2-sjdhoj"           # from the openai-organization response header
key = "OPENAI_API_KEY - mats-10" # BWS key name
entries = [
  { date = "2026-12-06", kind = "snapshot", amount = "unknown", note = "balance on platform.openai.com" },
  { date = "2026-12-10", kind = "topup", amount = 500, note = "MATS compute request <link>" },
]

[[account]]
id = "modal-elj-c8-wen"
provider = "modal"
token = "elj-c8-wen"             # suffix of MODAL_TOKEN_ID / MODAL_TOKEN_SECRET in BWS
entries = [{ date = "2026-12-01", kind = "snapshot", amount = "unknown" }]

[[account]]
id = "openrouter-personal"
provider = "openrouter"
key = "OPENROUTER_API_KEY - personal"   # balance is read live; no entries needed
```

- **snapshot**: the balance you read on a dashboard on that date. The latest one resets the count.
- **topup**: credit added after it, such as an approved MATS compute request; link the request in `note`.
- With no snapshot, the top-ups are summed from the first one, which assumes the account started at zero.

## Updating it

Only a person edits the ledger, with `secrets edit` (or `secrets set CREDIT_LEDGER "$(cat file)"`). The tool never writes it: one secret edited from two machines is last-write-wins, so an automatic write could drop a top-up added elsewhere. Add a line when a MATS request is approved, and a snapshot whenever you read a balance off a dashboard.

To try a ledger edit before saving it to BWS: `CREDIT_LEDGER_FILE=path.toml uv run claude/agents/llm-billing.py --credits`. This reads the ledger from the file but still calls the providers with the real keys it names; it is not an offline mode. `tests/test_credit_ledger.py` is the offline check.

Entries dated after today are skipped until their date. Same-day entries count in the order they are listed, so put a same-day top-up after the snapshot it adds to. Date Modal snapshots on the 1st of a month: Modal reports spend by whole month, so a mid-month snapshot gives only an upper bound for that month.
