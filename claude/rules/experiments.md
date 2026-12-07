# Experiments

These gates hold even when the checklist is not loaded; the full standard, with the reasons, is `~/.claude/checklists/experiments.md` (design: `research.md`).

- **Pilot in two stages, both hard gates**: `n=1–2` for correctness of every stage, eyeballed this session; then `n≥4` for memory and length. Nothing reaches full scale until both pass.
- **Spend gate**: estimate from actual rates. Under $100, run and report the estimate with the result; $100 or more, propose and wait. Pre-paid cluster allocations skip it.
- **Route by shape**: past ~2 GB RSS or ~1 h goes to the queue via `jexp`; pure API fan-out runs backgrounded from main context, never detached inside a subagent (`delegation.md`). On a server with `/workspace`, outputs and logs go there, not the root disk.
