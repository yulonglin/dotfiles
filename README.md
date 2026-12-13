# dotfiles

**Highly opinionated** development environment for AI safety research. ZSH, Tmux, Vim, SSH, and AI coding assistants across macOS, Ubuntu, and cloud containers.

This setup reflects workflows optimized for ML research: reproducibility, experiment tracking, async API patterns, and rigorous methodology. The AI assistant configurations enforce research discipline—interview before planning, plan before implementing, skepticism of surprisingly good results.

**Key highlights:**

- 🤖 **AI Coding Assistants** - Extensively configured Claude Code and some Codex support
- 👻 **Sensible defaults for [Ghostty](https://ghostty.org/)**
- 🦀 **Rust-powered CLI tools** - Modern, blazing-fast replacements for standard Unix utilities
- 🧹 **Automatic cleanup** - Scheduled cleanup of Downloads/Screenshots (macOS, moves to trash)

> Originally forked from [jplhughes/dotfiles](https://github.com/jplhughes/dotfiles) - thanks John for the solid foundation!

> **AI agents working here:** start with [`CLAUDE.md`](./CLAUDE.md) — top rules, a common-tasks table, and pointers into [`docs/deploy-components.md`](./docs/deploy-components.md) (deploy behavior, cloud, extending) and [`docs/tooling-and-packages.md`](./docs/tooling-and-packages.md) (packages, symlink-vs-copy, gotchas). This README is human-oriented onboarding; CLAUDE.md is the operational doc.

## Quickstart

This project offers two quickstart paths: **Local** and **Cloud**.

---

### Local Quickstart

For setting up on your personal machine (macOS, Linux, desktop/laptop):

```bash
git clone https://github.com/yulonglin/dotfiles.git && cd dotfiles

# 1. Install dependencies (zsh, tmux, CLI tools, AI assistants)
./install.sh

# 2. Deploy configurations (symlinks, shell config, secrets, automation)
./deploy.sh

# 3. Restart your shell
source ~/.zshrc
```

- `install.sh` installs required software.
- `deploy.sh` deploys config files and settings.
- Both scripts are **idempotent** and safe to re-run.

All configuration options are stored in [`config.sh`](./config.sh). Flags are **additive** (e.g., `--mouseless` adds that feature to defaults). Use `--minimal` to disable most options.


---

### Cloud Quickstart

For cloud environments (RunPod, Hetzner, Lambda Labs, etc):

1. **SSH into your new remote machine as root.**
2. **Run the one-liner:**
   ```bash
   # RunPod (fresh pod)
   curl -fsSL https://raw.githubusercontent.com/yulonglin/dotfiles/main/scripts/cloud/setup.sh | bash

   # Hetzner / standard VPS (persistent /home)
   curl -fsSL https://raw.githubusercontent.com/yulonglin/dotfiles/main/scripts/cloud/setup.sh | USER_HOME=/home bash
   ```
   This creates a non-root user in persistent storage (`/workspace/yulong` on RunPod), copies SSH keys, installs dependencies, clones dotfiles, and runs `install.sh --profile=cloud` + `deploy.sh --profile=cloud` (a lean remote-dev set — no pueue/zotero/Rust toolchain). It will prompt for GitHub auth.

   Provisions the **`main`** branch by default. To pin another branch, pass `--branch` (use `bash -s --` to forward args through `curl | bash`) or set `DOTFILES_BRANCH`:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/yulonglin/dotfiles/main/scripts/cloud/setup.sh | bash -s -- --branch yulong
   ```
3. **Reconnect as your user:**
   ```bash
   ssh yulong@<ip>
   ```
4. **(Optional) After pod restart** (RunPod recreates `/etc/passwd`):
   ```bash
   curl -fsSL https://raw.githubusercontent.com/yulonglin/dotfiles/main/scripts/cloud/restart.sh | bash
   ```
5. **(Optional) Customize components:**
   Edit [`config.sh`](./config.sh) to disable resource-intensive options (AI assistants, cleanup automation, etc.) before running install/deploy.

**Tip:** The setup auto-detects cloud providers and adjusts accordingly (persistent storage paths, SSH config, no macOS-only features). See [`scripts/cloud/README.md`](./scripts/cloud/README.md) for details.

## Installation

### Step 1: Install dependencies

Install dependencies (e.g. oh-my-zsh and related plugins). The installer auto-detects your OS and applies sensible defaults.

```bash
# Install with defaults (recommended)
./install.sh

# Install only specific components
./install.sh --minimal --tmux --zsh  # --minimal disables all defaults
```

**Defaults by platform:**


| Platform  | Defaults                                                                            |
| --------- | ----------------------------------------------------------------------------------- |
| **macOS** | zsh, tmux, AI tools, cleanup + Rust CLI tools via Homebrew                          |
| **Linux** | zsh, tmux, AI tools, create-user + Rust CLI tools via [Homebrew](https://brew.sh/) (Linuxbrew) |


Installation on macOS requires Homebrew - install from [brew.sh](https://brew.sh/) first if needed.

The Rust CLI tools installed by default: [`bat`](https://github.com/sharkdp/bat) (cat), [`eza`](https://github.com/eza-community/eza) (ls), [`fd`](https://github.com/sharkdp/fd) (find), [`ripgrep`](https://github.com/BurntSushi/ripgrep) (grep), [`delta`](https://github.com/dandavison/delta) (diff), [`zoxide`](https://github.com/ajeetdsouza/zoxide) (cd), [`dust`](https://github.com/bootandy/dust) (du), [`jless`](https://github.com/PaulJuliusMartinez/jless) (JSON viewer). `--extras` adds [`hyperfine`](https://github.com/sharkdp/hyperfine), [`gitui`](https://github.com/extrawurst/gitui), and [`code2prompt`](https://github.com/mufeedvh/code2prompt).

### Step 2: Deploy configurations

Deploy configurations (sources aliases for .zshrc, applies oh-my-zsh settings, etc.). All settings live in [`config.sh`](./config.sh) — edit once, deploy everywhere.

```bash
# Deploy with defaults (recommended)
./deploy.sh

# Profiles
./deploy.sh --profile=server    # Safe base for shared machines
./deploy.sh --profile=minimal   # Nothing enabled — specify what you want

# Deploy only specific components
./deploy.sh --only vim claude   # Only vim and claude, nothing else

# Add to defaults
./deploy.sh --mouseless         # Defaults + mouseless
```

**Default components:**

- **Shell**: ZSH, tmux, vim, Powerlevel10k
- **Editors**: VSCode/Cursor/Antigravity (merged settings), Zed (symlinked config + keymap), `.editorconfig`, `.curlrc`, `.inputrc`
- **AI tools**: Claude Code, Codex CLI, Serena MCP, Ghostty terminal
- **Git**: gitconfig, global gitignore/gitattributes, global git hooks (secret detection)
- **Dev tools**: htop, pdb++, matplotlib styles, `claude-tools` Rust binary
- **Secrets**: GitHub gist sync, Bitwarden Secrets Manager (BWS)
- **Supply chain**: 7-day quarantine for npm/bun/pnpm/uv, weekly dep-audit
- **Automation**: file cleanup (macOS), Claude Code session cleanup, AI tools auto-update, package auto-update, text replacements sync (macOS)

**Flags are additive** — e.g., `./deploy.sh --mouseless` deploys defaults + mouseless. Use `--minimal` to disable all defaults, then specify only what you want.

### Both scripts wait for you, and `--non-interactive` is how you tell them not to

Two deadlines bound how long a run waits for an answer before it gives up and takes the safe default. Both are in seconds, and `0` disables the deadline entirely.

- `DOTFILES_MENU_TIMEOUT` (60s) drives the two full-screen menus, but **not with the same semantics**. The component menu (`claude-tools select`) treats it as an *idle* timeout: the clock resets on every keystroke, so it only fires on a menu nobody has touched, and expiry keeps the profile's set. `app-picker` gets it as a **hard wall-clock kill** instead, so a run spent longer than 60s browsing the app list is killed mid-selection and falls back to the committed Brewfile; an untouched menu closes itself 10s before that kill (half the deadline when it is 15s or less). Either way the terminal is restored. If you use `app-picker` interactively, raise this.
- `DOTFILES_PROMPT_TIMEOUT` (60s) covers the `sudo`, `chsh` and htop prompts. On expiry the step that needed it is skipped, and says which one it was.

These bound how long the script waits **for** a human — they are not a pause imposed on you, and there is no countdown to Ctrl-C. So shortening them only makes an *attended* run more likely to lose a step you wanted: 60s is already well short of sudo's own `passwd_timeout`, which is unlimited by default on macOS. If the wait you want to avoid is an unattended one, pass `--non-interactive`, which skips every prompt immediately rather than waiting each one out.

## Adopting These Dotfiles

This repo is highly personal — it reflects one person's workflow, opinions, and tooling choices. The best way to use it is to **point a coding agent at this repo and ask it to extract the parts you find useful** into your own dotfiles.

**Generalizable (worth extracting):**

- Shell config (zsh/tmux/p10k)
- Modern CLI tools (bat, eza, fd, rg, etc.)
- Git config + global gitignore/gitattributes
- Editor settings (VSCode/Cursor merge logic)
- Cleanup automation (Downloads/Screenshots)
- Gist sync (bidirectional SSH config/identity sync)
- BWS encrypted secrets workflow

**Personal (skip or replace):**

- Claude Code plugins/agents/skills
- Website alias, SSH host colors
- Mouseless config
- Ghostty theme aliases
- Specific API keys and gist IDs
- Cloud setup scripts (RunPod user)
- Plugin marketplace selections

All personal values are centralized in [`config.sh`](./config.sh) — edit `DOTFILES_USERNAME`, `DOTFILES_REPO`, `GIT_USER_NAME`, and `GIT_USER_EMAIL` to make it yours. `GIST_SYNC_ID` has no tracked default: set it in `config.local.sh` or the environment, or store it in BWS with `secrets edit GIST_SYNC_ID <id>`; with none set, gist sync is skipped.

## Secrets & Security

### Encrypted Secrets (Bitwarden Secrets Manager)

API keys are stored in [Bitwarden Secrets Manager](https://bitwarden.com/products/secrets-manager/) (BWS) — a hosted, team-shareable secrets vault. The CLI (`bws`) fetches secrets on demand. On disk there are only two files, both encrypted: the machine access token (`~/.config/bws/token.enc`, AES-256, unlocked by the login Keychain on macOS, or on Linux by `secrets unlock` and a passphrase, a path not yet tested on a server) and a 10-minute cache of the BWS list (`~/.cache/dotfiles-secrets/bws-list.enc`, keyed from the token).

**One command, `secrets`.** Typing it bare prints a status header — backend, token path, this repo's bindings, ambiguous env names, permission problems — and then offers a menu (`claude-tools select`, a committed binary, so nothing to install), but only at an interactive terminal. Piped or scripted (`secrets | cat`), it prints the header and exits 0, so a hook or CI job can call it unconditionally.

```bash
secrets                  # Status header, plus a menu at an interactive terminal
secrets init             # First-time setup on this machine: save the BWS access token, encrypted
secrets encrypt-token    # Encrypt an older plaintext token, then remove the plaintext
secrets unlock           # Linux: type the passphrase; the token stays in the kernel keyring 12 h
secrets set KEY [VALUE]  # Add or update one secret
secrets edit             # Browse, add, update or delete secrets (fzf TUI)
secrets ls [ENV]         # Env names, their active BWS key, blocked siblings
secrets get ENV          # Print one value to stdout
secrets use ENV          # Choose which BWS key an ambiguous env name resolves to
secrets envrc [KEY...]   # Wire this repo's .envrc (direnv, resolved live)
secrets run KEY... -- CMD   # Run CMD with only those keys in its environment
secrets doctor           # Show backend paths and repair file permissions
```

`secrets get` prints a secret; `secrets run` uses one without printing it. Prefer `run` in anything whose output is logged or pasted.

**New machine setup:**

1. Run `./install.sh` (installs bws CLI)
2. Run `secrets init` and paste your BWS access token from Bitwarden

**Per-project usage:** Run `secrets envrc` in any repo to create a `.envrc` that selectively exposes only the secrets that repo should see. It supports direct exports (`KEY`), renamed exports (`ENV_VAR=SECRET_NAME`), and a repo-specific Telegram plugin binding (`--telegram-secret SECRET_NAME`). If local `.env` files already exist, the TUI scans the repo root recursively and can offer to delete selected files.

`secrets envrc` tries `direnv allow` automatically. If that cannot update direnv's allowlist (for example in a sandboxed environment), it prints the manual `direnv allow .` command and still completes the rest of the setup.

**Daemon repos that never reach direnv** — a container, a systemd unit — use `secrets envrc --plaintext`, which materializes real values into `.env` at mode 600. It refuses to write unless `.gitignore` already covers `.env`, and the values are static: rotating the secret in BWS means re-running the command. Everything with a shell session uses plain `secrets envrc` instead, which resolves live and leaves no secret at rest.

### Supply Chain Defense

Multi-layer defense against npm/PyPI supply chain attacks (axios 2026, litellm 2026, shai-hulud 2025). Deployed automatically with `./deploy.sh`.

**What it does:**

| Layer | Defense | What it blocks |
|-------|---------|----------------|
| 7-day quarantine | `min-release-age` on all package managers | Freshly-published malicious versions (caught within days) |
| Script blocking | `ignore-scripts=true` in npm/pnpm | Postinstall scripts that exfiltrate secrets or install RATs |
| Credential isolation | No ambient exports; each repo's `.envrc` binds only its own keys | A postinstall script in project A finds none of project B's keys in its environment |
| Lockfile scanning | Pre-commit hook checks changed lockfiles | Known-bad packages entering your lockfile |
| Weekly audit | Scans all repos for known-bad IOCs | Packages you already have that were later found compromised |
| Claude Code hook | Warns before any `npm install` / `pip install` | AI assistant installing packages without checking them first |

**Day-to-day workflow:**

```bash
# Installing packages works normally — quarantine is transparent
npm install express          # Works (express is >7 days old)
bun add zod                  # Works
uv add httpx                 # Works

# New packages published <7 days ago are blocked (intentional)
npm install some-brand-new-pkg
# Error: min-release-age — package was published 2 days ago

# Override for a specific install (after checking it's safe)
npm install --min-release-age=0 some-brand-new-pkg   # npm
bun add --minimumReleaseAge=0 some-brand-new-pkg      # bun
UV_EXCLUDE_NEWER= uv pip install some-brand-new-pkg   # uv
```

**Credential isolation:**

API keys are NOT exported into every shell, so a compromised postinstall script finds nothing in its environment. Each project's `.envrc` binds only the keys it needs:

```bash
# Interactive picker (fzf)
cd ~/code/my-project
secrets envrc                # Select keys with TAB, confirm with ENTER
# → Creates .envrc with eval-based exports, direnv auto-loads on cd

# Non-interactive
secrets envrc ANTHROPIC_API_KEY OPENAI_API_KEY

# Map a namespaced secret into the env var your app expects
secrets envrc ANTHROPIC_API_KEY TELEGRAM_BOT_TOKEN=NUDGE_TELEGRAM_BOT_TOKEN

# Claude Telegram plugin: keep the token canonical in the secrets store,
# and generate .claude/channels/telegram/.env only at launch time
secrets envrc --telegram-secret AMBASSADOR_TELEGRAM_BOT_TOKEN

# Check what's configured
secrets envrc --list         # Show keys in current .envrc
secrets envrc --clean        # Remove .envrc

# One-off command with selected keys (no .envrc needed)
secrets run ANTHROPIC_API_KEY OPENAI_API_KEY -- python my_script.py
```

**Manual audit:**

```bash
dep-audit                    # Scan all repos for known-bad packages now
# Runs automatically every Sunday at 10 AM
```

**Config files deployed:**

| File | Deployed to | Purpose |
|------|-------------|---------|
| `config/npmrc` | `~/.npmrc` | `ignore-scripts=true` + `min-release-age=7` |
| `config/bunfig.toml` | `~/.bunfig.toml` | `minimumReleaseAge=604800` (seconds) |
| `config/pnpmrc` | `~/Library/Preferences/pnpm/rc` | `minimum-release-age=10080` (minutes) |
| `config/uv.toml` | `~/.config/uv/uv.toml` | `exclude-newer` (via `UV_EXCLUDE_NEWER` env var) |

**Selective deploy:**

```bash
./deploy.sh --only pkg-configs    # Just package manager configs
./deploy.sh --no-pkg-configs      # Everything except package configs
./deploy.sh --only dep-audit      # Just the weekly audit
```

### Global Git Hooks

Pre-commit hooks for secret detection across all repositories (`./deploy.sh --git-hooks`, part of defaults). Scans staged files for API keys, tokens, and credentials before each commit.

## Where The Detail Lives

Everything else this repo does is documented next to the code it configures:

- **Deploy components** (every component, mechanisms, gotchas, how to extend) → [`docs/deploy-components.md`](./docs/deploy-components.md)
- **Terminal, shell & dev tools** (Ghostty themes + SSH colors, Powerlevel10k machine ID, Claude Code statusline, `claude-tools ignore`, SSH keys, pdb++, htop, media recovery) → [`docs/terminal-and-dev-tools.md`](./docs/terminal-and-dev-tools.md)
- **Claude Code setup** (rules/skills/hooks layout, smart-merge restore, automatic local-router recovery on macOS) → [`CLAUDE.md`](./CLAUDE.md) + [`docs/deploy-components.md`](./docs/deploy-components.md)
- **Plugin marketplaces & management** → [`docs/plugin-management.md`](./docs/plugin-management.md)
- **Codex / Antigravity / OpenCode integration** → [`docs/cross-tool-extensibility.md`](./docs/cross-tool-extensibility.md)
- **Automation schedules** (cleanup, auto-updates, uninstall commands) → [`scripts/cleanup/README.md`](./scripts/cleanup/README.md)
- **Cloud provisioning detail** → [`scripts/cloud/README.md`](./scripts/cloud/README.md)
- **Packages & tooling strategy** (symlink-vs-copy, operational gotchas) → [`docs/tooling-and-packages.md`](./docs/tooling-and-packages.md)
