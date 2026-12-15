# Signal channel for Claude Code

Text Claude from the phone in Signal's **Note to Self**, let **paired contacts** reach the same session, and give Claude tools to read Signal history and send messages; a send to anyone but Note to Self or the contact who wrote goes through `send_message`, which should always ask. It is a port of the official iMessage channel plugin onto a `signal-cli` daemon, linked as a device on the owner's main Signal account.

```mermaid
flowchart LR
  phone["Phone: Note to Self<br/>and paired contacts"] -->|Signal servers| daemon
  subgraph svc["macOS user _signalcli"]
    vault[("AES-256 sparse bundle<br/>keys, sessions, attachments")]
    daemon["signal-cli daemon"] --- vault
  end
  bws["BWS: SIGNAL_VAULT_PASSPHRASE"] -->|signal-channel unlock| vault
  daemon -->|"Unix socket, group _signalcli"| server["server.ts (MCP)<br/>in the owner's session"]
  server -->|"notifications/claude/channel"| claude["claude-signal session"]
  desktop[("Signal Desktop DB<br/>SQLCipher")] -->|"key from Keychain, in memory"| server
```

## What reaches Claude

- **Note to Self**, written by the owner on any of their devices, always.
- **A paired contact's direct message**. Pairing starts in a terminal: `signal-channel pair` mints a one-time code, the owner hands it over in person or elsewhere, and the contact sends it as a Signal message. Nobody else gets an automatic reply, because this is the owner's personal number.
- **Nothing else.** Group messages, strangers, reactions and receipts are dropped.
- **Not the owner's own messages to other people.** On a linked device these arrive as sync messages from the owner; only those addressed to the owner's own account count as Note to Self (`src/envelope.ts`). Every Signal channel port surveyed on 27 Nov 2026 forwarded them, which would have turned every DM the owner sends into a prompt.

## Where the keys are

Signal's identity and session keys stay in the encrypted vault, and the owner's account cannot read the vault's files.

- **The daemon runs as a separate hidden user** `_signalcli`. The owner's account, and every Claude session, reach it only through a Unix socket that the `_signalcli` group may open.
- **Its state lives in an AES-256 APFS sparse bundle** at `/Library/Application Support/signal-channel/vault.sparsebundle`, mounted at `/private/var/signal-channel/vault` with Spotlight off.
- **The passphrase lives only in Bitwarden Secrets Manager** as `SIGNAL_VAULT_PASSPHRASE`. After every reboot the owner runs `signal-channel unlock`; until then Signal is offline for Claude, and the vault is ciphertext on disk.
- **The launchd job is not in `/Library/LaunchDaemons`**, so it never starts at boot against a locked vault; `unlock` bootstraps it.
- **The Signal Desktop key is unwrapped in memory.** Desktop's database key is wrapped with Electron safeStorage; the server unwraps it with the "Signal Safe Storage" Keychain item on first use and passes it to `sqlcipher` on stdin, never in argv or on disk. When macOS asks, click **Allow**, not Always Allow: Always Allow adds `/usr/bin/security` to the item's access list, after which any process running as the owner can read the key without a prompt.

**What this does not protect against.** It keeps the keys off readable disk: away from backups, disk copies, and agents or scripts that read files. It does not stop code that already runs as the owner:

- **The socket is the full signal-cli API.** Any process running as the owner (a Bash command in any Claude session, say) can connect to it, send to anyone, and read every incoming envelope, including the sync copies of the owner's outgoing DMs. The gates in this README apply to the MCP server's tools, not to the socket.
- **signal-cli runs from the Homebrew prefix**, which the owner can write. Code that replaces `signal-cli` or its Java runtime would run as `_signalcli` at the next unlock and could read the vault.

Closing both would need a root-owned copy of signal-cli and a method-filtering proxy in front of the socket; neither is built.

Two things are plaintext by design, both in the owner's `~/.claude/channels/signal/` (mode 700):

- `access.json`, which lists the paired contacts.
- `inbox/`, which holds images and attachments Claude fetched (mode 600). Files are deleted after 24 hours.

## Tools

| Tool | Reaches | Recommended permission |
|---|---|---|
| `reply` | Note to Self, paired contacts | allow |
| `react` | Note to Self, paired contacts | allow |
| `chat_history` | messages this session saw | allow |
| `get_attachment` | attachments in those chats | allow |
| `send_message` | anyone, by ACI, number or username | **ask** (never allow) |
| `list_contacts` | the whole contact list | ask |
| `desktop_conversations` | all of Signal Desktop's history | ask |
| `desktop_messages` | all of Signal Desktop's history | ask |

Permission prompts are relayed to Note to Self, and only a Note to Self reply of `yes abcde` or `no abcde` answers them, so a paired contact cannot approve anything.

**Reads and writes follow the last sender.** After a paired contact's message, every history tool, Desktop included, reads only that contact's chat, `list_contacts` is closed, and `reply` and `react` reach only that contact. Everything opens again when the owner writes in Note to Self, or after 30 minutes (`src/history.ts`). `reply` attaches files only in Note to Self; a file for a contact goes through `send_message`, so the owner sees and approves it. A contact's display name reaches Claude as `contact:<name>`, cleaned of control characters, so a contact cannot pose as the owner.

## Setup

Run these in a terminal, not through Claude: they call `sudo`, and `setup` shows a QR code to scan with the phone.

```bash
brew install signal-cli qrencode sqlcipher
signal-channel setup
```

`setup` creates the `_signalcli` user and group, adds the owner to the group, generates the vault passphrase into BWS, creates and mounts the vault, links the device (phone: Settings › Linked devices › Link new device), and starts the daemon. Re-running it is safe. Open a new terminal afterwards so the shell picks up the new group.

## Daily use

```bash
signal-channel unlock          # after a reboot
claude-signal                  # a Claude Code session with the channel
signal-channel pair \
  --label "Alex"               # one-time code for a contact
signal-channel list
signal-channel revoke Alex
signal-channel lock            # stop the daemon and unmount the vault
```

`claude-signal` is `claude` with `CLAUDE_SIGNAL=1` (see `config/aliases/claude.sh`), which adds `--mcp-config` for this server and `--dangerously-load-development-channels server:signal`. Channels need an interactive session: Claude Code ignores the flag under `-p`. When two channel sessions are open, the newest one receives messages.

## Tests

```bash
bun test --cwd tools/signal-channel
```

- `test/units.test.ts` covers envelope classification (including the outgoing-DM leak), pairing, history scope, recipients, and SQL quoting.
- `test/e2e.test.ts` runs the real server against a fake signal-cli daemon on a Unix socket. It needs the sandbox off, which blocks binding a socket.
- `test/desktop.test.ts` builds a real SQLCipher database and reads it through the Desktop reader.

## Not verified against a live account

The tests use a fake daemon, so these are taken from signal-cli's documentation and still need the first live session:

- whether a Note to Self reply sent with `notifySelf` buzzes the phone
- the result shape of `getAttachment`
- Signal Desktop's live schema: `conversations.serviceId` and `messages.sourceServiceId`, current since 2023
- macOS honouring the new group membership for the socket without a logout
