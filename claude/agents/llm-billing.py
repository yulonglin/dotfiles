#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx", "python-dotenv", "rich"]
# ///
"""Query LLM provider APIs for credit balances and usage statistics.

Supports:
- OpenRouter: balance + credits remaining (min of key cap and account credit)
- --credits: remaining credit per billing account from the CREDIT_LEDGER secret (docs/credit-ledger.md)
- OpenAI: daily/hourly cost breakdown (requires org-level key, not project-scoped)
- Anthropic: daily/hourly cost breakdown (requires admin API key: sk-ant-admin-...)
- HuggingFace: account info + plan (no billing API available)
"""

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# agents/ -> claude/ -> dotfiles/.env
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

console = Console()


# --- Helpers ---


def _get(url: str, headers: dict, params: dict | None = None, quiet: bool = False) -> dict | None:
    """GET request with error handling. Returns JSON or None."""
    try:
        r = httpx.get(url, headers=headers, params=params or {}, timeout=15)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        if not quiet:
            console.print(f"  [dim red]{e.response.status_code}: {url}[/]")
        return None
    except (httpx.HTTPError, json.JSONDecodeError, ValueError) as e:
        # Error type only: the message of a failed authenticated request can echo
        # a header value, i.e. the API key.
        if not quiet:
            console.print(f"  [dim red]Error: {type(e).__name__}: {url}[/]")
        return None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _day_key(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d")


def _hour_key(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:00")


def _spend_style(amount: float) -> str:
    if amount < 0.01:
        return "dim"
    if amount < 1.0:
        return "green"
    if amount < 5.0:
        return "yellow"
    return "red"


def _fmt_cost(v: float) -> str:
    style = _spend_style(v)
    return f"[{style}]${v:.4f}[/]" if v < 1 else f"[{style}]${v:.2f}[/]"


# --- Providers ---


def openrouter_remaining(key: str) -> dict | None:
    """Spendable balance for one OpenRouter key: the smaller of the key's cap and the
    account's unspent credit.

    `limit_remaining` on /key is a per-key spend cap (often weekly), not money in the
    account: a key capped at $250/week on an account holding $3.47 reports 250.
    /credits gives the account balance; it answered an ordinary key on 2026-12-06
    although the docs say management key, so a 403 there is handled, not assumed.
    """
    h = {"Authorization": f"Bearer {key}"}
    k = _get("https://openrouter.ai/api/v1/key", h, quiet=True)
    if not k or "data" not in k:
        return None
    d = k["data"]
    cap = d.get("limit_remaining")
    c = _get("https://openrouter.ai/api/v1/credits", h, quiet=True)
    account = None
    cd = (c or {}).get("data") or {}
    tc, tu = cd.get("total_credits"), cd.get("total_usage")
    if isinstance(tc, (int, float)) and isinstance(tu, (int, float)):
        account = float(tc) - float(tu)
    candidates = [v for v in (cap, account) if v is not None]
    return {
        "remaining": min(candidates) if candidates else None,
        "limit": d.get("limit"),
        "cap_remaining": cap,
        "cap_resets_at": (d.get("effective_budget") or {}).get("resets_at"),
        "account_remaining": account,
        "usage": d.get("usage"),
    }


def openrouter_wallet_empty(key: str) -> bool:
    """True when a 1-token request is refused with 402 (no credit). Costs a fraction of a cent."""
    try:
        r = httpx.post("https://openrouter.ai/api/v1/chat/completions",
                       headers={"Authorization": f"Bearer {key}"}, timeout=30,
                       json={"model": "openai/gpt-4o-mini", "max_tokens": 1,
                             "messages": [{"role": "user", "content": "1"}]})
    except httpx.HTTPError:
        return False
    return r.status_code == 402


def query_openrouter(key: str) -> dict | None:
    """Balance only — no usage history API exists."""
    r = openrouter_remaining(key)
    if r is None:
        return None
    status = "ok" if r["account_remaining"] is not None else "key cap only; account balance not visible"
    return {
        "provider": "OpenRouter",
        "limit": r["limit"],
        "used": r["usage"],
        "remaining": r["remaining"],
        "status": status,
        "upper_bound": r["account_remaining"] is None,
    }


def query_openai(key: str) -> tuple[dict | None, dict[str, float], dict[str, float]]:
    """Costs endpoint — requires org-level key (not project-scoped sk-proj-...)."""
    now = _utc_now()
    headers = {"Authorization": f"Bearer {key}"}

    def _parse_buckets(data: dict | None, key_fn) -> dict[str, float]:
        result: dict[str, float] = {}
        if not data or "results" not in data:
            return result
        for bucket in data["results"]:
            ts = bucket.get("start_time")
            if not isinstance(ts, (int, float)):
                continue
            k = key_fn(datetime.fromtimestamp(ts, tz=timezone.utc))
            total = 0.0
            for r in bucket.get("results", []):
                amt = r.get("amount", {})
                total += float(amt.get("value", 0)) if isinstance(amt, dict) else float(amt or 0)
            result[k] = result.get(k, 0) + total
        return result

    start_7d = int((now - timedelta(days=7)).timestamp())
    end = int(now.timestamp())
    daily = _parse_buckets(
        _get("https://api.openai.com/v1/organization/costs", headers,
             {"start_time": str(start_7d), "end_time": str(end), "bucket_width": "1d"}),
        _day_key,
    )

    start_5h = int((now - timedelta(hours=5)).timestamp())
    hourly = _parse_buckets(
        _get("https://api.openai.com/v1/organization/costs", headers,
             {"start_time": str(start_5h), "end_time": str(end), "bucket_width": "1h"}),
        _hour_key,
    )

    bal = None
    if daily or hourly:
        total_7d = sum(daily.values())
        bal = {"provider": "OpenAI", "limit": None, "used": total_7d, "remaining": None, "status": "ok"}

    return bal, daily, hourly


def query_anthropic(key: str) -> tuple[dict | None, dict[str, float], dict[str, float]]:
    """Cost + usage reports — requires admin API key (sk-ant-admin-...)."""
    now = _utc_now()
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
    start_7d = (now - timedelta(days=7)).strftime("%Y-%m-%dT00:00:00Z")
    end_str = now.strftime("%Y-%m-%dT%H:%M:%SZ")

    # Daily
    daily: dict[str, float] = {}
    data = _get(
        "https://api.anthropic.com/v1/organizations/cost_report", headers,
        {"starting_at": start_7d, "ending_at": end_str, "bucket_width": "1d"},
    )
    if data:
        for bucket in data.get("data", data.get("results", [])):
            ts = bucket.get("started_at") or bucket.get("start_time", "")
            dk = ts[:10] if isinstance(ts, str) else ""
            cost = float(bucket.get("cost_usd", 0) or bucket.get("cost", 0))
            if dk:
                daily[dk] = daily.get(dk, 0) + cost

    # Hourly (past 5h)
    hourly: dict[str, float] = {}
    start_5h = (now - timedelta(hours=5)).strftime("%Y-%m-%dT%H:00:00Z")
    data_h = _get(
        "https://api.anthropic.com/v1/organizations/usage_report/messages", headers,
        {"starting_at": start_5h, "ending_at": end_str, "bucket_width": "1h"},
    )
    if data_h:
        for bucket in data_h.get("data", data_h.get("results", [])):
            ts = bucket.get("started_at") or bucket.get("start_time", "")
            if not (isinstance(ts, str) and len(ts) >= 13):
                continue
            hk = ts[:13].replace("T", " ") + ":00"
            cost = float(bucket.get("cost_usd", 0) or bucket.get("cost", 0))
            if cost == 0:
                cost = sum(
                    float(bucket.get(f, 0) or 0)
                    for f in ("input_cached_write_cost_usd", "input_cost_usd", "output_cost_usd")
                )
            hourly[hk] = hourly.get(hk, 0) + cost

    bal = None
    if daily or hourly:
        total_7d = sum(daily.values())
        bal = {"provider": "Anthropic", "limit": None, "used": total_7d, "remaining": None, "status": "ok"}

    return bal, daily, hourly


def query_huggingface(key: str) -> dict | None:
    """Account info only — no billing API exists."""
    data = _get("https://huggingface.co/api/whoami-v2", {"Authorization": f"Bearer {key}"})
    if not data:
        return None
    name = data.get("name", "?")
    plan = data.get("auth", {}).get("accessToken", {}).get("role", "?")
    return {
        "provider": "HuggingFace",
        "limit": None,
        "used": None,
        "remaining": None,
        "status": f"{name} ({plan})",
    }


# --- Display ---


def show_balances(balances: list[dict]) -> None:
    table = Table(show_header=True, header_style="bold cyan", padding=(0, 1))
    table.add_column("Provider", style="bold")
    table.add_column("Limit", justify="right")
    table.add_column("Used (7d)", justify="right")
    table.add_column("Remaining", justify="right")
    table.add_column("Status", style="dim")

    for b in balances:
        limit = f"${b['limit']:.2f}" if b.get("limit") is not None else "—"
        used = f"${b['used']:.2f}" if b.get("used") is not None else "—"
        rem = b.get("remaining")
        if rem is not None:
            color = "green" if rem > 10 else "yellow" if rem > 2 else "red"
            rem_str = f"[{color}]{'≤ ' if b.get('upper_bound') else ''}${rem:.2f}[/]"
        else:
            rem_str = "—"
        table.add_row(b["provider"], limit, used, rem_str, b.get("status", ""))

    console.print(table)
    console.print()


def _show_spend_table(
    title: str,
    time_label: str,
    time_keys: list[str],
    data: dict[str, dict[str, float]],
) -> None:
    """Render a spend breakdown table (used for both daily and hourly views)."""
    providers = list(data.keys())
    if not providers:
        return

    table = Table(title=title, show_header=True, header_style="bold cyan", padding=(0, 1))
    table.add_column(time_label, style="bold")
    for p in providers:
        table.add_column(p, justify="right")
    table.add_column("Total", justify="right", style="bold")

    for key in time_keys:
        row = [key]
        total = 0.0
        for p in providers:
            v = data[p].get(key, 0)
            total += v
            row.append(_fmt_cost(v))
        row.append(_fmt_cost(total))
        table.add_row(*row)

    console.print(table)
    console.print()


def show_daily(all_daily: dict[str, dict[str, float]]) -> None:
    now = _utc_now()
    days = [_day_key(now - timedelta(days=i)) for i in range(6, -1, -1)]
    _show_spend_table("Daily Spend — Past 7 Days (USD)", "Date", days, all_daily)


def show_hourly(all_hourly: dict[str, dict[str, float]]) -> None:
    now = _utc_now()
    hours = [_hour_key(now - timedelta(hours=i)) for i in range(4, -1, -1)]
    _show_spend_table("Hourly Spend — Past 5 Hours (USD)", "Hour (UTC)", hours, all_hourly)


# --- Credits remaining (--credits) ---
#
# Single source of truth: the provider counts spend; the BWS secret CREDIT_LEDGER
# holds what only a person knows — balances read off a dashboard (snapshots) and
# top-ups such as approved MATS compute requests. Only a person edits it
# (`secrets edit`); this code never writes it, since one secret edited from two
# machines is last-write-wins. Format: docs/credit-ledger.md.

UNKNOWN = "unknown"
_PROXY_VARS = ("HTTPS_PROXY", "HTTP_PROXY", "https_proxy", "http_proxy", "ALL_PROXY", "all_proxy")


def _secret(name: str) -> str | None:
    import subprocess
    try:
        r = subprocess.run(["secrets", "get", name], capture_output=True, text=True, timeout=60, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() or None


def load_ledger() -> dict:
    """CREDIT_LEDGER_FILE (tests, offline) else the BWS secret CREDIT_LEDGER."""
    import tomllib
    path = os.getenv("CREDIT_LEDGER_FILE")
    text = Path(path).read_text() if path else _secret("CREDIT_LEDGER")
    if not text:
        raise SystemExit("No ledger: BWS secret CREDIT_LEDGER is empty or unreachable "
                         "(see docs/credit-ledger.md for the format).")
    return tomllib.loads(text)


def ledger_base(entries: list[dict]) -> tuple[float | None, str | None, list[str]]:
    """Known credit at the latest snapshot plus top-ups after it.

    Returns (amount, since_date, notes). amount is None when any entry it needs is a
    placeholder. With no snapshot, the base is the sum of all top-ups counted from
    the first one (assumes the account started at zero).

    Entries dated after today are skipped until their date. Same-date entries keep
    ledger order (the sort is stable), so a top-up listed after a same-day snapshot
    counts. A missing or non-numeric amount counts as a placeholder.
    """
    today = _day_key(_utc_now())
    es = sorted((e for e in entries if str(e.get("date", "")) and str(e["date"]) <= today),
                key=lambda e: str(e["date"]))
    snap_idx = [i for i, e in enumerate(es) if e.get("kind") == "snapshot"]
    if snap_idx:
        i = snap_idx[-1]
        used = [es[i]] + [e for e in es[i + 1:] if e.get("kind") == "topup"]
    else:
        used = [e for e in es if e.get("kind") == "topup"]
    if not used:
        return None, None, ["no entries dated today or earlier"]
    since = str(used[0]["date"])
    notes = [f"{e['kind']} {e['date']}: {UNKNOWN}" for e in used
             if not isinstance(e.get("amount"), (int, float))]
    if notes:
        return None, since, notes
    return sum(float(e["amount"]) for e in used), since, []


def modal_spend_since(token_label: str, since: str) -> float | None:
    """Modal cost from the month containing `since` (YYYY-MM-DD) to now.

    Uses `modal billing summary`, one call per calendar month: `billing report` lists
    apps only and leaves out volume storage (2026-12-06: report $16.46 vs summary
    $173.29 metered, the gap being $156.83 of volumes). The figure per month is cost
    after free allowances and before credits (billed_cost minus the credits
    adjustment), so Modal's own monthly plan credit counts as spend — a conservative
    choice, since whether MATS credit lands in that adjustment is not known.
    `since` must be the first of a month: summaries come in whole months only, so
    the caller handles a mid-month snapshot by starting from the next month.
    Proxy variables are dropped: the Modal gRPC client fails with them set.
    """
    import subprocess
    y, m = int(since[:4]), int(since[5:7])
    now = _utc_now()
    if (y, m) > (now.year, now.month):
        return 0.0
    tid, tsec = _secret(f"MODAL_TOKEN_ID - {token_label}"), _secret(f"MODAL_TOKEN_SECRET - {token_label}")
    if not (tid and tsec):
        return None
    env = {k: v for k, v in os.environ.items() if k not in _PROXY_VARS}
    env |= {"MODAL_TOKEN_ID": tid, "MODAL_TOKEN_SECRET": tsec}
    total = 0.0
    while (y, m) <= (now.year, now.month):
        cmd = ["uvx", "--from", "modal", "modal", "billing", "summary", "--json", "--for", f"{y:04d}-{m:02d}"]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=180, check=False)
            s = json.loads(r.stdout)
        except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError):
            return None
        credits = float((s.get("adjustments") or {}).get("credits", 0))
        total += float(s.get("billed_cost", 0)) - credits
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return total


def account_remaining(acct: dict) -> dict:
    """One row: remaining, its kind (exact / upper bound / estimate / unknown), and why."""
    prov = acct["provider"]
    row = {"id": acct["id"], "provider": prov, "remaining": None, "kind": UNKNOWN, "detail": ""}

    if prov == "openrouter":
        key = _secret(acct["key"])
        r = openrouter_remaining(key) if key else None
        if r is None:
            row["detail"] = "key missing in BWS" if not key else "key rejected"
            return row
        row["remaining"] = r["remaining"]
        if r["account_remaining"] is not None:
            row["kind"] = "exact"
            row["detail"] = f"live; key cap ${r['cap_remaining']:.2f}" if r["cap_remaining"] is not None else "live"
        else:
            # Account balance hidden (e.g. a MATS-owned account): the key cap is a
            # ceiling, lowered by any ledger figure recorded for this account.
            # A 1-token request is the only way to see an empty hidden wallet: it
            # returns 402 (the MATS key on 2026-12-06 showed a $300 cap and 402).
            if openrouter_wallet_empty(key):
                row["remaining"], row["kind"] = 0.0, "empty"
                row["detail"] = "1-token request returned 402: account out of credit despite key cap"
                return row
            row["kind"] = "key cap"
            row["detail"] = f"account balance not visible; cap resets {r['cap_resets_at']}"
            base, since, _ = ledger_base(acct.get("entries", [])) if acct.get("entries") else (None, None, [])
            if base is not None and (row["remaining"] is None or base < row["remaining"]):
                row["remaining"], row["kind"] = base, "upper bound"
                row["detail"] = f"ledger as of {since} (below key cap); spend since then not visible"
        return row

    base, since, notes = ledger_base(acct.get("entries", []))
    if base is None:
        row["detail"] = "; ".join(notes) + " — add the figure with `secrets edit`"
        return row

    if prov == "modal":
        # Whole months only: from a snapshot on the 1st, its month is counted; from a
        # mid-month snapshot, the rest of that month cannot be separated from the
        # spend before it, so counting starts next month and the result is a ceiling.
        y, m = int(since[:4]), int(since[5:7])
        whole = since[8:10] == "01"
        start = f"{y:04d}-{m:02d}-01" if whole else (f"{y + 1:04d}-01-01" if m == 12 else f"{y:04d}-{m + 1:02d}-01")
        spent = modal_spend_since(acct["token"], start)
        if spent is None:
            row["remaining"], row["kind"] = base, "upper bound"
            row["detail"] = f"credit since {since}; Modal spend not readable"
        elif whole:
            row["remaining"], row["kind"] = base - spent, "estimate"
            row["detail"] = f"${base:.2f} since {since} − ${spent:.2f} cost (before credits)"
        else:
            row["remaining"], row["kind"] = base - spent, "upper bound"
            row["detail"] = (f"${base:.2f} since {since} − ${spent:.2f} cost from {start[:7]}; "
                             f"rest of {since[:7]} not separable — date Modal snapshots on the 1st")
        return row

    # openai / anthropic: project keys cannot read spend (403/401 on the cost
    # endpoints, measured 2026-12-06), so the ledger figure is a ceiling.
    row["remaining"], row["kind"] = base, "upper bound"
    row["detail"] = f"as of {since}; spend since then not visible"
    return row


def credit_rows() -> list[dict]:
    """Every ledger account's row; a malformed account becomes an `unknown` row, never hides the others."""
    rows = []
    for acct in load_ledger().get("account", []):
        try:
            rows.append(account_remaining(acct))
        except (KeyError, TypeError, ValueError) as e:
            rows.append({"id": str(acct.get("id", "?")), "provider": str(acct.get("provider", "?")),
                         "remaining": None, "kind": UNKNOWN,
                         "detail": f"ledger entry malformed ({type(e).__name__}: {e}) — fix with `secrets edit`"})
    return rows


def dump_credits_json() -> None:
    """`--credits --json`: the same rows as the table, for the Compute Credits dashboard."""
    print(json.dumps({"generated_at": _utc_now().isoformat(timespec="seconds"), "rows": credit_rows()}, indent=1))


def show_credits() -> None:
    ledger = load_ledger()
    table = Table(title="Credits Remaining (USD)", show_header=True, header_style="bold cyan", padding=(0, 1))
    for col, just in (("Account", "left"), ("Provider", "left"), ("Remaining", "right"),
                      ("Kind", "left"), ("Detail", "left")):
        table.add_column(col, justify=just, style="bold" if col == "Account" else None)
    styles = {"exact": "green", "estimate": "green", "upper bound": "yellow", "key cap": "yellow", "empty": "red", UNKNOWN: "red"}
    for acct in ledger.get("account", []):
        console.print(f"[dim]Checking {acct.get('id', '?')}...[/]")
        try:
            r = account_remaining(acct)
        except (KeyError, TypeError, ValueError) as e:
            # One malformed account must not hide the others.
            r = {"id": str(acct.get("id", "?")), "provider": str(acct.get("provider", "?")),
                 "remaining": None, "kind": UNKNOWN,
                 "detail": f"ledger entry malformed ({type(e).__name__}: {e}) — fix with `secrets edit`"}
        if r["remaining"] is None:
            rem = f"[red]{UNKNOWN}[/]"
        else:
            prefix = "≤ " if r["kind"] in ("upper bound", "key cap") else ""
            rem = f"{prefix}${r['remaining']:.2f}"
        table.add_row(r["id"], r["provider"], rem, f"[{styles[r['kind']]}]{r['kind']}[/]", f"[dim]{r['detail']}[/]")
    console.print()
    console.print(table)


# --- Main ---


def main() -> None:
    if "--credits" in sys.argv[1:]:
        dump_credits_json() if "--json" in sys.argv[1:] else show_credits()
        return

    balances: list[dict] = []
    all_daily: dict[str, dict[str, float]] = {}
    all_hourly: dict[str, dict[str, float]] = {}
    missing: list[str] = []

    console.print(Panel(
        "[bold]LLM Provider Billing Report[/]",
        subtitle=f"[dim]{_utc_now():%Y-%m-%d %H:%M UTC}[/]",
    ))
    console.print()

    # OpenRouter
    or_key = os.getenv("OPENROUTER_API_KEY")
    if or_key:
        console.print("[dim]Querying OpenRouter...[/]")
        bal = query_openrouter(or_key)
        if bal:
            balances.append(bal)
    else:
        missing.append("OPENROUTER_API_KEY")

    # Providers with usage history (daily + hourly breakdowns).
    # Anthropic tries ANTHROPIC_ADMIN_API_KEY first, falling back to the regular
    # ANTHROPIC_API_KEY most users actually have set — the regular key will 403
    # on the cost endpoint, which is exactly what triggers the fallback_msg below
    # instead of silently reporting a key the user will never set as "missing".
    usage_providers = [
        (["OPENAI_API_KEY"], "OpenAI", query_openai,
         "No data — needs an org-level key (not a project-scoped sk-proj-... key). "
         "This is expected if you're not an org admin — check manually: "
         "https://platform.openai.com/settings/organization/billing/overview",
         "OPENAI_API_KEY"),
        (["ANTHROPIC_ADMIN_API_KEY", "ANTHROPIC_API_KEY"], "Anthropic", query_anthropic,
         "No data — this key isn't admin-scoped (needs sk-ant-admin-..., not sk-ant-api03-...). "
         "This is expected if you're not an org admin — check manually: "
         "https://console.anthropic.com/settings/billing",
         "ANTHROPIC_ADMIN_API_KEY or ANTHROPIC_API_KEY"),
    ]
    for env_keys, name, query_fn, fallback_msg, missing_label in usage_providers:
        key = next((os.getenv(k) for k in env_keys if os.getenv(k)), None)
        if not key:
            missing.append(missing_label)
            continue
        console.print(f"[dim]Querying {name}...[/]")
        bal, d, h = query_fn(key)
        if bal:
            balances.append(bal)
        if d:
            all_daily[name] = d
        if h:
            all_hourly[name] = h
        if not bal and not d and fallback_msg:
            console.print(f"  [dim yellow]{fallback_msg}[/]")

    # HuggingFace
    hf_key = os.getenv("HF_TOKEN")
    if hf_key:
        console.print("[dim]Querying HuggingFace...[/]")
        bal = query_huggingface(hf_key)
        if bal:
            balances.append(bal)
    else:
        missing.append("HF_TOKEN")

    console.print()

    if balances:
        show_balances(balances)
    if all_daily:
        show_daily(all_daily)
    if all_hourly:
        show_hourly(all_hourly)

    if missing:
        console.print("[dim]Missing keys:[/]")
        for m in missing:
            console.print(f"  [dim yellow]• {m}[/]")
        console.print()

    if not balances:
        console.print("[red]No billing data available. Check API keys in .env[/]")
        sys.exit(1)


if __name__ == "__main__":
    main()
