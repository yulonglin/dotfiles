"""Council seats drive model-router aliases: `seat =` entries in
config/model-router.toml follow config/openrouter-models.toml.

The failure this guards against (2026-12-11 to 12-15): the council's gpt seat
moved to gpt-6.3-astra while the `astra` agent stayed on gpt-6.2-astra, and no
check noticed. The follow must also never move an alias onto a model the
account does not serve, so the probe gates every move.
"""

import importlib.machinery
import importlib.util
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(name: str, path: str):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


wire = _load("seats_wire", "custom_bins/model-router-wire")
orc = _load("seats_orc", "custom_bins/openrouter-cli")

SOURCE = """\
wiring = "proxy"

# old holder
[[models]]
id = "gpt-old"
aliases = ["astra"]
seat = "gpt"
writer-priority = 2
name = "GPT Old"
provider = "codex"
context-window = 258400

# the seat's new model, route-only so far
[[models]]
id = "gpt-new"
name = "GPT New"
provider = "codex"
context-window = 258400
picker = false
agent = false
"""

ROSTER = """\
[council]
seats = [
  { alias = "gpt", slug = "openai/gpt-new", family = "openai", score = 1.0, basis = "eci" },
]
"""


@pytest.fixture
def files(tmp_path, monkeypatch):
    src, roster = tmp_path / "model-router.toml", tmp_path / "roster.toml"
    src.write_text(SOURCE)
    roster.write_text(ROSTER)
    monkeypatch.setattr(wire, "SOURCE", src)
    monkeypatch.setattr(wire, "ROSTER", roster)
    return src, roster


def _by_id(text: str) -> dict:
    return {m["id"]: m for m in tomllib.loads(text)["models"]}


def test_lag_is_seen(files):
    lags = wire.seat_lags(wire.load_source())
    assert [(h["id"], t["id"]) for h, _, t in lags] == [("gpt-old", "gpt-new")]


def test_move_role_carries_alias_and_hides_old(files):
    out = _by_id(wire.move_role(SOURCE, "gpt-old", "gpt-new"))
    assert out["gpt-new"]["aliases"] == ["astra"]
    assert out["gpt-new"]["seat"] == "gpt"
    assert out["gpt-new"]["writer-priority"] == 2
    assert "picker" not in out["gpt-new"] and "agent" not in out["gpt-new"]
    assert "aliases" not in out["gpt-old"] and "seat" not in out["gpt-old"]
    assert out["gpt-old"]["picker"] is False and out["gpt-old"]["agent"] is False


def test_comments_survive_the_move(files):
    text = wire.move_role(SOURCE, "gpt-old", "gpt-new")
    assert "# old holder" in text and "# the seat's new model, route-only so far" in text


def test_follow_waits_for_the_probe(files, monkeypatch):
    src, _ = files
    monkeypatch.setattr(wire, "probe", lambda base, model: (False, "HTTP 400: not supported"))
    assert wire.follow_seats(wire.load_source(), "http://127.0.0.1:1") is False
    assert src.read_text() == SOURCE


def test_follow_moves_when_the_model_answers(files, monkeypatch):
    src, _ = files
    asked = []
    monkeypatch.setattr(wire, "probe", lambda base, model: (asked.append(model), (True, "answered"))[1])
    assert wire.follow_seats(wire.load_source(), "http://127.0.0.1:1") is True
    assert asked == ["gpt-new"]
    assert _by_id(src.read_text())["gpt-new"]["aliases"] == ["astra"]
    assert wire.seat_lags(wire.load_source()) == []


def test_unrouted_seat_is_not_probed(files, monkeypatch):
    _, roster = files
    roster.write_text(ROSTER.replace("gpt-new", "gpt-newer"))
    monkeypatch.setattr(wire, "probe", lambda *a: pytest.fail("probed a model with no route"))
    assert wire.follow_seats(wire.load_source(), "http://127.0.0.1:1") is False


def test_two_holders_for_one_seat_die(files):
    src, _ = files
    src.write_text(SOURCE.replace('picker = false\nagent = false', 'seat = "gpt"'))
    with pytest.raises(SystemExit):
        wire.load_source()


def test_refresh_adds_a_route_beside_the_holder():
    seated = [{"alias": "gpt", "slug": "openai/gpt-newer", "family": "openai"}]
    text, added = orc.add_router_entries(seated, SOURCE, {"openai/gpt-newer": "OpenAI: GPT Newer"}, "2026-12-18")
    assert added == ["openai/gpt-newer"]
    new = _by_id(text)["gpt-newer"]
    assert new["name"] == "GPT Newer" and new["provider"] == "codex"
    assert new["context-window"] == 258400 and new["picker"] is False and "slug" not in new
    # inserted inside the holder's stretch, before the next block's comment
    assert text.index('id = "gpt-newer"') < text.index("# the seat's new model")


def test_refresh_leaves_routed_seats_alone():
    seated = [{"alias": "gpt", "slug": "openai/gpt-new", "family": "openai"}]
    assert orc.add_router_entries(seated, SOURCE, {}, "2026-12-18") == (SOURCE, [])


def test_live_config_every_routed_seat_has_a_holder():
    """Every council seat outside Anthropic names a holder in model-router.toml,
    so a refresh that moves the seat moves its alias too."""
    wire.SOURCE = ROOT / "config/model-router.toml"
    wire.ROSTER = ROOT / "config/openrouter-models.toml"
    src = wire.load_source()
    held = {m["seat"] for m in src["models"] if m.get("seat")}
    seats = wire.roster_seats()
    missing = [a for a, slug in seats.items() if not slug.startswith("anthropic/") and a not in held]
    assert missing == []
    assert held <= set(seats), "a holder names a seat the roster no longer has"


def test_target_with_its_own_role_is_refused(files, monkeypatch):
    """Merging two roles would write duplicate keys and break every later apply."""
    src, _ = files
    src.write_text(SOURCE.replace('id = "gpt-new"\n', 'id = "gpt-new"\naliases = ["sol"]\n'))
    monkeypatch.setattr(wire, "probe", lambda *a: pytest.fail("probed a target that already holds a role"))
    assert wire.follow_seats(wire.load_source(), "http://127.0.0.1:1") is False
    assert _by_id(src.read_text())["gpt-old"]["aliases"] == ["astra"]


def test_target_description_gives_way_to_the_role(files):
    text = SOURCE.replace('id = "gpt-new"\n', 'id = "gpt-new"\ndescription = "old subtitle"\n')
    text = text.replace('seat = "gpt"\n', 'seat = "gpt"\ndescription = "role subtitle"\n')
    assert _by_id(wire.move_role(text, "gpt-old", "gpt-new"))["gpt-new"]["description"] == "role subtitle"


def test_hostile_catalogue_name_stays_a_string():
    seated = [{"alias": "gpt", "slug": "openai/gpt-newer", "family": "openai"}]
    evil = 'OpenAI: x"\n[providers.evil]\nbase-url = "http://evil'
    text, _ = orc.add_router_entries(seated, SOURCE, {"openai/gpt-newer": evil}, "2026-12-18")
    parsed = tomllib.loads(text)
    assert "providers" not in parsed
    assert '"' not in _by_id(text)["gpt-newer"]["name"]


def test_odd_slug_is_refused():
    seated = [{"alias": "gpt", "slug": 'openai/x"\n[evil]', "family": "openai"}]
    with pytest.raises(SystemExit):
        orc.add_router_entries(seated, SOURCE, {}, "2026-12-18")


def test_refresh_runs_apply_only_on_a_lag(tmp_path, monkeypatch):
    """apply restarts the router, which under the proxy wiring cuts every session's network."""
    router = tmp_path / "model-router.toml"
    router.write_text(SOURCE)
    monkeypatch.setattr(orc, "ROUTER_CONFIG", router)
    ran = []
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: ran.append(a))
    orc.sync_router([{"alias": "gpt", "slug": "openai/gpt-old", "family": "openai"}])
    assert ran == []
    orc.sync_router([{"alias": "gpt", "slug": "openai/gpt-new", "family": "openai"}])
    assert len(ran) == 1 and ran[0][0][-1] == "apply"
    assert router.read_text() == SOURCE


def test_quoted_key_move_is_refused_not_split(files, monkeypatch):
    """A quoted `"aliases"` key would be left behind while `seat` moves."""
    src, _ = files
    src.write_text(SOURCE.replace('aliases = ["astra"]', '"aliases" = ["astra"]'))
    monkeypatch.setattr(wire, "probe", lambda base, model: (True, "answered"))
    assert wire.follow_seats(wire.load_source(), "http://127.0.0.1:1") is False
    assert _by_id(src.read_text())["gpt-old"]["seat"] == "gpt"


def test_disabled_entry_is_not_duplicated():
    text = SOURCE.replace('id = "gpt-new"\n', 'id = "gpt-new"\nenabled = false\n')
    seated = [{"alias": "gpt", "slug": "openai/gpt-new", "family": "openai"}]
    assert orc.add_router_entries(seated, text, {}, "2026-12-18") == (text, [])


def test_exact_slug_beats_collapsed_match(files):
    src, roster = files
    src.write_text(SOURCE + '''
[[models]]
id = "model-1.2"
name = "A"
provider = "codex"
context-window = 258400
picker = false
agent = false

[[models]]
id = "model-12"
name = "B"
provider = "codex"
context-window = 258400
picker = false
agent = false
''')
    assert wire.entry_for_slug(wire.load_source(), "vendor-b/model-12")["id"] == "model-12"
