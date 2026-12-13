#!/usr/bin/env python3
"""List all accessible BWS secrets through concurrent project-scoped reads.

A live read costs one network round trip per BWS project (about 1-2 s from a
laptop), and every direnv load pays it. The result is therefore cached for a
short time in an encrypted file:

- The file holds the raw BWS list, encrypted with AES-256 by `openssl enc`
  (on macOS and Linux alike) and authenticated with an HMAC-SHA256. Both keys
  come from BWS_ACCESS_TOKEN, so the cache exposes nothing the token on disk
  does not already expose. A changed token makes the old cache fail its HMAC,
  and the helper reads live again.
- It is reused for DOTFILES_BWS_CACHE_TTL seconds (default 600). 0 turns the
  cache off. The short lifetime limits the problem that removed the old
  plaintext cache (df11fa6b): a cache that predates a newly added duplicate
  key hides it. Here the duplicate shows within ten minutes, and the
  duplicate-key checks still run on every call, over the cached list.
- `--fresh` skips the cached copy (it still writes a new one). Write paths
  use it, so `secrets set` never decides "create or update" from a stale list.
- `--clear` removes the cache. Calls that change BWS run it after they succeed.

Any cache failure (no openssl, a bad HMAC, a read-only directory) falls back
to a live read without an error. The cache never makes a read fail.
"""

from __future__ import annotations

import contextlib
import hashlib
import hmac
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

DEFAULT_TTL_SECONDS = 600
MAGIC = b"dfs-bws-cache-v1\n"


def cache_path() -> Path:
    override = os.environ.get("DOTFILES_BWS_CACHE_FILE")
    if override:
        return Path(override)
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "dotfiles-secrets" / "bws-list.enc"


def cache_ttl() -> int:
    raw = os.environ.get("DOTFILES_BWS_CACHE_TTL", "")
    try:
        return max(0, int(raw)) if raw else DEFAULT_TTL_SECONDS
    except ValueError:
        return DEFAULT_TTL_SECONDS


def mac_key(token: str) -> bytes:
    return hashlib.sha256(b"dotfiles-secrets cache mac\0" + token.encode()).digest()


def openssl(mode: str, data: bytes, token: str) -> bytes | None:
    """Encrypt or decrypt with a key derived from the token; None on any failure."""
    exe = shutil.which("openssl")
    if not exe:
        return None
    args = [
        exe,
        "enc",
        "-aes-256-cbc",
        "-md",
        "sha256",
        "-pbkdf2",
        "-iter",
        "10000",
        "-pass",
        "env:_DFS_CACHE_PASS",
    ]
    args += ["-d"] if mode == "decrypt" else ["-salt"]
    env = dict(os.environ, _DFS_CACHE_PASS="dotfiles-secrets cache enc:" + token)
    try:
        result = subprocess.run(
            args, input=data, capture_output=True, env=env, check=False, timeout=10
        )
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return result.stdout if result.returncode == 0 else None


def validate(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise RuntimeError("unexpected bws output: expected a JSON array of objects")
    return data


def read_cache(token: str) -> list[dict[str, Any]] | None:
    ttl = cache_ttl()
    path = cache_path()
    if ttl == 0 or not token:
        return None
    try:
        if time.time() - path.stat().st_mtime >= ttl:
            return None
        blob = path.read_bytes()
    except OSError:
        return None
    if not blob.startswith(MAGIC):
        return None
    tag, _, ciphertext = blob[len(MAGIC) :].partition(b"\n")
    expected = hmac.new(mac_key(token), ciphertext, hashlib.sha256).hexdigest().encode()
    if not hmac.compare_digest(tag, expected):
        return None
    plaintext = openssl("decrypt", ciphertext, token)
    if plaintext is None:
        return None
    try:
        return validate(json.loads(plaintext))
    except (ValueError, RuntimeError):
        return None


def write_cache(secrets: list[dict[str, Any]], token: str) -> None:
    if cache_ttl() == 0 or not token:
        return
    ciphertext = openssl("encrypt", json.dumps(secrets).encode(), token)
    if ciphertext is None:
        return
    tag = hmac.new(mac_key(token), ciphertext, hashlib.sha256).hexdigest().encode()
    path = cache_path()
    try:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".bws-list.")  # mode 0600
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(MAGIC + tag + b"\n" + ciphertext)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
    except OSError:
        return


def clear_cache() -> None:
    try:
        cache_path().unlink(missing_ok=True)
    except OSError:
        pass


def run_bws(*args: str) -> list[dict[str, Any]]:
    for attempt in range(3):
        result = subprocess.run(
            ["bws", "--color", "no", *args],
            check=False,
            capture_output=True,
            text=True,
            env=os.environ,
        )
        if result.returncode == 0:
            break
        message = result.stderr.strip() or f"bws exited {result.returncode}"
        if "429 Too Many Requests" not in message or attempt == 2:
            raise RuntimeError(message)
        match = re.search(r"Try again in (\d+)s", message)
        delay = int(match.group(1)) if match else 1
        time.sleep(min(5, max(0, delay)))
    else:
        raise RuntimeError("bws retry loop exhausted")

    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"invalid JSON from bws: {error}") from error
    return validate(data)


def live_list() -> list[dict[str, Any]]:
    projects = run_bws("project", "list")
    project_ids = [project.get("id") for project in projects]
    if any(
        not isinstance(project_id, str) or not project_id for project_id in project_ids
    ):
        raise RuntimeError("unexpected bws project: missing id")

    with ThreadPoolExecutor(max_workers=min(8, max(1, len(project_ids)))) as executor:
        batches = list(
            executor.map(
                lambda project_id: run_bws("secret", "list", project_id),
                project_ids,
            )
        )
    return [secret for batch in batches for secret in batch]


def main(argv: list[str]) -> int:
    if argv == ["--clear"]:
        clear_cache()
        return 0
    if argv not in ([], ["--fresh"]):
        print("usage: bws_secret_list.py [--fresh | --clear]", file=sys.stderr)
        return 2

    token = os.environ.get("BWS_ACCESS_TOKEN", "")
    secrets = None
    if argv != ["--fresh"]:
        try:
            secrets = read_cache(token)
        except Exception:  # noqa: BLE001 - the cache must never fail a read
            secrets = None
    if secrets is None:
        try:
            secrets = live_list()
        except RuntimeError as error:
            print(error, file=sys.stderr)
            return 1
        with contextlib.suppress(Exception):  # the cache must never fail a read
            write_cache(secrets, token)
    json.dump(secrets, sys.stdout)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
