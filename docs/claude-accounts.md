# claude-accounts: usage per Claude org, and switching between them

`custom_bins/claude-accounts` answers "should I switch Claude accounts, and where?". An account here is an **organization**: one email sits in both the MATS Fellows Team Plan and a personal org, each with its own 5-hour, weekly and Fable-weekly limits. Usage comes from `GET /api/oauth/usage`, the endpoint the statusline uses, which answers only for the org of the token it is given.

## How it runs

```mermaid
flowchart LR
  L[launchd, every 30 min] --> S[claude-accounts status --notify]
  S -->|live token, read only| M[this Mac's org]
  S -->|stored logins, while their token lasts| O[other orgs]
  S -->|ssh hn, same file piped to python3| H[hn's org + its stored logins]
  S --> J[~/.local/state/claude-accounts/latest.json]
  S --> A[~/.claude/usage-data/accounts.json]
  J --> N[SessionStart nudge]
  S --> B[macOS notification on change]
  A --> SL[statusline ⇄ segment]
```

- **Live login**: the one Claude Code is using. Read only, never refreshed here: refreshing rotates the refresh token under a running session and logs it out.
- **Stored logins**: extra logins captured with `claude-accounts add`, one per org per machine, in `~/.local/state/claude-accounts/logins/` (mode 0600). They let `use` switch without a browser. The poll reads one only while its access token lasts, about 8 hours after it was stored; after that the org shows its last-known reading.
- **Only Claude Code renews tokens.** The token endpoint refuses this tool's own requests (HTTP 403, Cloudflare error 1010, which bans Python's default user-agent), so `use` installs a stored login as it is and Claude Code renews it on its next run. Tested on hn on 2026-12-27 with Claude Code 2.1.358 and a login whose access token had expired 18 hours earlier.
- An org with no token anywhere shows its **last-known** reading, marked stale after 6 hours; a window whose reset has passed counts as 0%. Usage in the claude.ai apps on such an org is not seen until it is read again.

## Switch rule

An org is **running hot** when its 5-hour window is at 85% or more, any weekly window is at 95% or more, or a weekly window is on pace to pass 100% before its reset (pace = used ÷ fraction of the week elapsed, only once at least 20% is used). An org **has room** when its 5-hour window is under 60% and every weekly window is under 70% with a pace under 90%. A machine whose live org runs hot gets a recommendation to move to the org with room that has the lowest peak window. Thresholds are constants at the top of the script.

## Commands

| Want to | Run |
|---|---|
| See both orgs and the recommendation | `claude-accounts` |
| Store a login for another org on this machine | `claude-accounts add` (browser; pick the org) |
| Store one on hn | `ssh -t hn claude-accounts add` (paste the code it asks for) |
| Switch this machine | `claude-accounts use personal` |
| Switch this Mac and hn | `claude-accounts use personal --everywhere` |
| See stored logins and when they need a fresh login | `claude-accounts list` |
| Turn Remote Control back on in this machine's background sessions | `claude-accounts reconnect` |
| Install or remove the 30-minute job | `scripts/cleanup/setup_claude_accounts.sh [--uninstall]` (deploy does this on macOS; `--no-claude-accounts` opts out) |

`use` first saves the outgoing live login as a stored one, over any older copy for that org, so a failure at any later step cannot lose it and switching back needs no browser. It then writes the new login, reads it back, updates the profile in Claude Code's state file, and drops the new login's stored copy. `add` and `use` take one lock, so they never act on a login the other just replaced. Sessions that have not restarted still hold the parked login in memory and may renew it, which kills the parked copy; **restart running Claude Code sessions on a machine after switching it.** `use` restarts the always-on Remote Control agent (`com.user.remote-control`) itself when it is loaded, since that server would otherwise hold the parked login indefinitely. If a session did renew it, the switch back succeeds but Claude Code then asks for a login; run `claude auth login`.

**Remote Control after a switch.** An account change disconnects Remote Control in every running session. `use` waits up to a minute for that and then runs `reconnect`, which types `/remote-control` into each disconnected background session through a private tmux server. It skips a session that is waiting for an answer or whose prompt holds unsent text, and names it. A session that answers "Unknown command" (seen on 2.1.337) needs `claude respawn <id>`. After `claude auth login`, run `reconnect` by hand. The new link does not show the conversation's earlier messages on other devices.

On macOS the credential is written with `security -i` on stdin when it fits that command's ~4,095-character line, and otherwise through argv, as Claude Code itself does. The live item here is ~25 KB because it also holds MCP OAuth tokens, so in practice it goes through argv, where it is briefly visible to `ps` for this user.

## Things that were wrong before this tool

- The statusline keyed its multi-account cache by email, so the MATS and personal orgs overwrote each other and the "other account" segment never appeared. It is now keyed by the credential's org UUID; old email keys are ignored and dropped.
- On hn the tool read `~/.claude.json`, which Claude Code ignores there: `~/.claude/.config.json`, the older name for the same file, wins when both exist. That is why the profile on hn named the personal org (fetched July) while the token was MATS on 2026-12-09. The tool now uses the file Claude Code uses, and still trusts the credential's `organizationUuid` over any profile.

## Unverified at the time of writing

How Claude Code 2.1.340 stores a login made under a throwaway `CLAUDE_CONFIG_DIR` on macOS is handled three ways (a `.credentials.json` in that dir, a new Keychain item, or an overwrite of the live item, which is put back).
