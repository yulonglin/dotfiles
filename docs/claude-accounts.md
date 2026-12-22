# claude-accounts: usage per Claude org, and switching between them

`custom_bins/claude-accounts` answers "should I switch Claude accounts, and where?". An account here is an **organization**: one email sits in both the MATS Fellows Team Plan and a personal org, each with its own 5-hour, weekly and Fable-weekly limits. Usage comes from `GET /api/oauth/usage`, the endpoint the statusline uses, which answers only for the org of the token it is given.

## How it runs

```mermaid
flowchart LR
  L[launchd, every 30 min] --> S[claude-accounts status --notify]
  S -->|live token, read only| M[this Mac's org]
  S -->|stored logins, refreshed here| O[other orgs]
  S -->|ssh hn, same file piped to python3| H[hn's org + its stored logins]
  S --> J[~/.local/state/claude-accounts/latest.json]
  S --> A[~/.claude/usage-data/accounts.json]
  J --> N[SessionStart nudge]
  S --> B[macOS notification on change]
  A --> SL[statusline ⇄ segment]
```

- **Live login**: the one Claude Code is using. Read only, never refreshed here: refreshing rotates the refresh token under a running session and logs it out.
- **Stored logins**: extra logins captured with `claude-accounts add`, one per org per machine, in `~/.local/state/claude-accounts/logins/` (mode 0600). This tool owns their refresh. They let the poll read an org that no machine is using, and let `use` switch without a browser.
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
| Install or remove the 30-minute job | `scripts/cleanup/setup_claude_accounts.sh [--uninstall]` (deploy does this on macOS; `--no-claude-accounts` opts out) |

`use` writes the new login, reads it back, and only then updates `~/.claude.json` and drops the stored copy; on any failure it puts the old login back. It parks the outgoing live login as a stored one, so switching back needs no browser either. A parked login is never refreshed by the poll, because sessions that have not restarted still hold it in memory and may refresh it themselves; **restart running Claude Code sessions on a machine after switching it.** `use` restarts the always-on Remote Control agent (`com.user.remote-control`) itself when it is loaded, since that server would otherwise hold the parked login indefinitely. If a session did rotate it, switching back fails with a clear message and `claude-accounts add` fixes it.

On macOS the credential is written with `security -i` on stdin when it fits that command's ~4,095-character line, and otherwise through argv, as Claude Code itself does. The live item here is ~25 KB because it also holds MCP OAuth tokens, so in practice it goes through argv, where it is briefly visible to `ps` for this user.

## Things that were wrong before this tool

- The statusline keyed its multi-account cache by email, so the MATS and personal orgs overwrote each other and the "other account" segment never appeared. It is now keyed by the credential's org UUID; old email keys are ignored and dropped.
- `~/.claude.json`'s `oauthAccount` can lag the credential by months: on hn on 2026-12-09 it named the personal org (fetched July) while the token and `claude auth status` were MATS. Both tools trust the credential's `organizationUuid` and use a profile's name only when its org matches.

## Unverified at the time of writing

The OAuth refresh call (`platform.claude.com/v1/oauth/token` with Claude Code's public client id, read from the 2.1.340 binary) is exercised only once a stored login exists; `add` runs a refresh straight after capturing a login and reports failure plainly. How Claude Code 2.1.340 stores a login made under a throwaway `CLAUDE_CONFIG_DIR` on macOS is handled three ways (a `.credentials.json` in that dir, a new Keychain item, or an overwrite of the live item, which is put back).
