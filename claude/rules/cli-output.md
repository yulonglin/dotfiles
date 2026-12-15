# CLI Output

**A command a person reads is designed for the eye: colour, bold, emoji and spacing make it scan at a glance** (Yulong, 2026-10-30; widened to every CLI and to layout 2026-12-09). This covers every command, alias, shell function and script we build, in any repo, and a new one starts that way rather than gaining it on request. `claude/hooks/nudge_cli_colour.py` reminds when a command is written without it.

- **Colour carries state:** running, on or in sync in green; differs or a warning in yellow; failed in red; names in bold or bold cyan; paths and secondary detail blue or dimmed.
- **Visual separation:** each section gets a bold coloured header, marked with one emoji where it helps the eye find it (🗂️ ⌨️ 🛠️ ✅ ⚠️ ❌), with a blank line between sections and aligned columns inside them. Keep emoji in headers and status marks, not inside aligned columns, where their width breaks alignment.
- **Only for a person at a terminal.** Style when stdout is a TTY and `NO_COLOR` is absent or empty. Piped output (Alfred, hooks, `| jq`, tests) stays plain, and machine output such as `--json` never carries escape codes or emoji: print it directly, not through a styling library.
- **Style adds to the words, never replaces them.** Every coloured or emoji state also says its state in text, so a plain pipe or a colour-blind reader loses nothing.
- **Python:** a small stdlib helper for scripts that otherwise need no dependencies, as `paint()` in `custom_bins/focus` does; `rich` when the tool already wants tables, panels or progress bars. Rich goes plain when piped, but under `NO_COLOR` it drops only the colours and keeps bold and dim.
- **zsh:** guard with `[[ -t 1 && -z ${NO_COLOR:-} ]]` and set escape variables (`$'\e[1;36m'`) or use `print -P '%F{green}in sync%f'`, with plain output otherwise; `claude-aliases` in `config/aliases/agent-modes.sh` is the worked example. The `:-` keeps the guard working under `set -u`.
