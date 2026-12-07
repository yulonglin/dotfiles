# Which BWS key an env name resolves to

Bitwarden Secrets Manager (BWS) can hold several secrets for one env name, one per account. The convention is `ENV_NAME - label`, for example `OPENROUTER_API_KEY - mats` and `OPENROUTER_API_KEY - personal`. This page says how `dotfiles-secrets` picks one of them.

## Resolution goes through four steps in order

Each step applies only when the env name has more than one BWS key. The first step that gives a key wins.

1. **Exact `.envrc` pin.** `setup-envrc` writes the full `ENV - label` key into a repo's `.envrc`. With `DOTFILES_SECRETS_EXACT=1` this pin wins over everything below. Without it, a key that KEY_PRIORITY lists still follows step 2, so a repo moves off an empty account like every other caller.
2. **Health-probed KEY_PRIORITY order.** The BWS secret `KEY_PRIORITY` (or `KEY_PRIORITY - <label>`) holds one order for every machine and project. `custom_bins/key-health` runs at each Claude Code SessionStart (or `secrets check`), probes each listed key, and writes the first healthy key to `~/.cache/dotfiles-secrets/key-health.tsv`. A key that is out of credit, revoked, rate-limited or missing is skipped, and every switch is announced. The cache is used only while it is younger than `KEY_HEALTH_MAX_AGE` (default 24 h).
3. **Machine pin in `config/secrets-global.conf`.** Lines `ENV_NAME = <exact BWS key>`, edited with `secrets-use`. Repeated lines make a preference list, and a `!` prefix blocks a key. A `!` block also beats step 2.
4. **Unprobed KEY_PRIORITY order.** If there is no fresh cache and the machine has no pin, the first live, unblocked key in KEY_PRIORITY is used, with a stderr line saying its health was not probed.

If no step gives a key, resolution stops with an error that lists the candidates. It never picks a key in silence.

## KEY_PRIORITY uses one line per env name

```
OPENROUTER_API_KEY = work, personal
OPENAI_API_KEY = team, work, personal
# comment lines start with "#"
```

Each label expands to the BWS key `ENV - label`. Blank labels are ignored, and if a name has more than one line, the last line wins. Change the value in the Bitwarden Secrets Manager web app, then run `secrets check` to probe again (it runs `key-health --force`, which ignores the cache).

## Duplicate warnings mean a name has no rule

When BWS is loaded, a duplicate env name prints `WARNING: duplicate env name …` only if KEY_PRIORITY does not list it and `secrets-global.conf` does not pin it. A bare `ENV` key next to `ENV - label` keys always warns, because a bare-name lookup reads it directly and skips the order. Fix it with one of these:

- Add the name to KEY_PRIORITY. Do this when the same order is correct on every machine.
- Run `secrets-use ENV_NAME` to pin a key on this machine only.

## Commands that show the current state

| Command | Shows |
|---|---|
| `key-health --json` | The KEY_PRIORITY order, each key's probe result and the chosen key |
| `secrets-use --list` | Each ambiguous name, with its machine pin or its KEY_PRIORITY order |
| `dotfiles-secrets priority ENV_NAME` | The keys KEY_PRIORITY lists for one name |
| `secrets check` | Probes again now, ignoring the cache |
