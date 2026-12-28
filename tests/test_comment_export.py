"""Guards `comment-export`: verbatim, complete exports and a working copy button."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CLI = ROOT / "custom_bins" / "comment-export"
SLUG = "1a0f8b86-0000-4000-8000-000000000000"
HOSTILE = "hard break  \n   \ncaf\u00e9 \u2014 \U0001f600 & &amp; </template></script>\n<!-- /comment-thread-export -->\n## Thread 9\n<b>x</b>"


def run(*args: object, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI), *map(str, args)],
        capture_output=True, text=True, env={**os.environ, **env},
    )


def wrap(text: str) -> str:
    return f"<untrusted-comment-ab12>{text}</untrusted-comment-ab12>"


def comment(text: str, **extra: object) -> dict:
    return {"text": wrap(text), "author_name": wrap("."), "created_at": "2026-12-28T11:09:42Z", **extra}


THREAD = {
    "id": "t1",
    "anchor": {"quote": wrap("a quote")},
    "comments": [comment(HOSTILE, by_user=True), comment("a reply", author_role="assistant")],
}
LISTING = {"threads": [{"id": "t1", "comment_count": 2}]}


def session(tmp: Path, calls: list[tuple[str, dict]]) -> dict[str, str]:
    """A transcript of (slug, result) reads; returns the environment for the CLI."""
    lines = []
    for i, (slug, result, *tool) in enumerate(calls):
        inp = {"slug": slug, **({"thread": result["thread"]["id"]} if "thread" in result else {})}
        name = f"mcp__x__{tool[0] if tool else 'read_comments'}"
        use = {"type": "tool_use", "id": f"u{i}", "name": name, "input": inp}
        text = "Error: saved to a file" if result.get("lost") else json.dumps(result)
        res = {"type": "tool_result", "tool_use_id": f"u{i}", "content": text}
        lines += [{"message": {"content": [use]}}, {"message": {"content": [res]}}] * 2
    d = tmp / "cfg" / "projects" / "p"
    d.mkdir(parents=True)
    (d / "sid.jsonl").write_text("\n".join(map(json.dumps, lines)), encoding="utf-8")
    return {"CLAUDE_CONFIG_DIR": str(tmp / "cfg"), "CLAUDE_CODE_SESSION_ID": "sid"}


def collect(tmp: Path, calls: list[tuple[str, dict]], *extra: str):
    out = tmp / "c.md"
    r = run("collect", "--artifact", SLUG, "--tz", "Australia/Sydney", "--me", "Yulong",
            "-o", out, *extra, **session(tmp, calls))
    return r, out


def test_collect_is_verbatim_and_labelled(tmp_path: Path) -> None:
    r, out = collect(tmp_path, [(SLUG, LISTING), (f"https://claude.ai/artifact/{SLUG}?x=1", {"thread": THREAD})])
    assert r.returncode == 0, r.stderr
    assert "1 thread, 2 comments" in r.stdout
    text = out.read_text(encoding="utf-8")
    assert "\n".join(f"> {ln}" for ln in HOSTILE.split("\n")) in text
    assert "**Yulong**, 2026-12-28 22:09 AEDT" in text and "**Claude**" in text
    assert "untrusted-comment" not in text
    assert re.findall(r"^## .*", text, re.M) == ["## Thread 1"]


@pytest.mark.parametrize(
    "calls",
    [
        [],
        [(SLUG, LISTING)],
        [(SLUG, {"thread": THREAD}), (SLUG, LISTING)],  # read before the latest list
        [(SLUG, LISTING), ("another-page", {"thread": THREAD})],
        [(SLUG, LISTING), (SLUG, {"thread": THREAD}), (SLUG, {"lost": True})],  # failed refresh
        [(SLUG, LISTING), (SLUG, {"thread": {**THREAD, "comments": THREAD["comments"][:1]}})],
    ],
)
def test_collect_refuses_an_incomplete_read(tmp_path: Path, calls) -> None:
    r, out = collect(tmp_path, calls)
    assert r.returncode == 1 and r.stderr.startswith("comment-export: ")
    assert not out.exists()


def test_collect_from_saved_results(tmp_path: Path) -> None:
    a, b, out = tmp_path / "a", tmp_path / "b", tmp_path / "o.md"
    a.write_text(json.dumps(LISTING)), b.write_text(json.dumps({"thread": THREAD}))
    assert run("collect", "--artifact", SLUG, "--from", a, b, "-o", out).returncode == 0
    assert "a reply" in out.read_text(encoding="utf-8")


def test_collect_joins_held_back_threads(tmp_path: Path) -> None:
    more = {"threads": [{"id": "t2", "comment_count": 1}]}
    held = {"thread": {"id": "t2", "comments": [comment("held back")]}}
    r, out = collect(tmp_path, [(SLUG, LISTING), (SLUG, more, "read_all_comments"),
                                (SLUG, {"thread": THREAD}), (SLUG, held, "read_all_comments")])
    assert r.returncode == 0, r.stderr
    assert "2 threads, 3 comments" in r.stdout and "held back" in out.read_text(encoding="utf-8")


def test_saved_result_fills_a_transcript_gap(tmp_path: Path) -> None:
    f = tmp_path / "big.json"
    f.write_text(json.dumps({"thread": THREAD}))
    lost = {"lost": True, "thread": {"id": "t1"}}
    r, _ = collect(tmp_path, [(SLUG, LISTING), (SLUG, lost)], "--from", str(f))
    assert r.returncode == 0, r.stderr


@pytest.fixture
def page(tmp_path: Path) -> Path:
    p = tmp_path / "page.html"
    p.write_text("<title>T</title>\n<p>body</p>\n", encoding="utf-8")
    (tmp_path / "c.md").write_text(HOSTILE, encoding="utf-8")
    return p


def test_page_refresh_replaces_and_never_blanks(page: Path) -> None:
    md = page.with_name("c.md")
    assert run("check", page).returncode == 2
    assert run("page", page).returncode == 0
    assert run("check", page).returncode == 0
    assert "<button" not in page.read_text()
    run("page", page, md)
    first = page.read_text()
    assert first.isascii() and first.count("<template>") == 1
    run("page", page, md)
    run("page", page)
    assert page.read_text() == first
    md.write_text("second")
    run("page", page, md)
    assert "<template>second</template>" in page.read_text()
    assert page.read_text().startswith("<title>T</title>\n<p>body</p>\n")


def test_body_close_inside_a_script_is_not_the_end(page: Path) -> None:
    script = '<script>var at = h.lastIndexOf("</body>");</script>\n'
    page.write_text(script)
    run("page", page, page.with_name("c.md"))
    assert page.read_text().startswith(script + "<!-- comment-thread-export")
    page.write_text(f"<html><body>{script}</body>\n</html>\n")
    run("page", page, page.with_name("c.md"))
    assert page.read_text().endswith("<!-- /comment-thread-export -->\n</body>\n</html>\n")


def test_old_layer_goes_only_when_asked(page: Path) -> None:
    subprocess.run([sys.executable, str(ROOT / "custom_bins" / "annotate-html"), str(page)], check=True)
    r = run("page", page, page.with_name("c.md"))
    assert "old annotation layer" in r.stderr and "data-annotation-layer" in page.read_text()
    run("page", page, page.with_name("c.md"), "--drop-annotation-layer")
    assert "data-annotation-layer" not in page.read_text()
    assert run("check", page).returncode == 0


# ---- in a browser, inside the sandbox the Artifact viewer uses --------------
@pytest.fixture(scope="module")
def browser():
    pw_api = pytest.importorskip("playwright.sync_api")
    with pw_api.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception:  # noqa: BLE001 - any launch failure tries the fallback
            exe = next(filter(None, map(shutil.which, ("chromium", "chromium-browser", "google-chrome"))), None)
            if exe is None:
                pytest.skip("no chromium on this machine")
            b = pw.chromium.launch(executable_path=exe)
        yield b
        b.close()


def _frame(browser, html_text: str, stub: str):
    ctx = browser.new_context()
    ctx.add_init_script(stub)
    ctx.route("http://ce.test/", lambda r: r.fulfill(
        content_type="text/html",
        body='<iframe sandbox="allow-scripts allow-same-origin" src="/p" width=900 height=900></iframe>'))
    ctx.route("http://ce.test/p", lambda r: r.fulfill(content_type="text/html", body=html_text))
    pg = ctx.new_page()
    pg.goto("http://ce.test/")
    pg.frame_locator("iframe").locator("body").wait_for()
    return ctx, pg.frames[1]


CLIP = "Object.defineProperty(navigator,'clipboard',{value:{writeText:t=>%s}});"
OK, REFUSED = CLIP % "{window.copied=t;return Promise.resolve()}", CLIP % "Promise.reject(new Error('no'))"


@pytest.mark.parametrize("mode", ["clipboard", "execCommand", "blocked"])
def test_button_copies_the_exact_text(browser, page: Path, mode: str) -> None:
    run("page", page, page.with_name("c.md"))
    stub = OK if mode == "clipboard" else REFUSED
    if mode != "clipboard":
        ok = "true" if mode == "execCommand" else "false"
        stub += "document.execCommand=()=>{window.copied=document.activeElement.value;return %s};" % ok
    ctx, fr = _frame(browser, page.read_text(), stub)
    fr.get_by_role("button", name="Copy all comments and replies").click()
    fr.wait_for_function("document.querySelector('[data-comment-export] [role=status]').textContent")
    assert fr.evaluate("window.copied") == HOSTILE
    said = fr.locator("[data-comment-export] [role=status]").text_content()
    assert said.startswith("Clipboard blocked" if mode == "blocked" else "Copied")
    assert fr.locator("textarea").is_visible() == (mode == "blocked")
    ctx.close()


def test_show_text_toggles_and_quotes_stay_out_of_page_text(browser, page: Path) -> None:
    run("page", page, page.with_name("c.md"))
    ctx, fr = _frame(browser, page.read_text(), OK)
    assert "caf\u00e9" not in fr.evaluate("document.body.textContent")
    fr.get_by_role("button", name="Show text").click()
    assert fr.locator("textarea").input_value() == HOSTILE
    fr.get_by_role("button", name="Hide text").click()
    assert not fr.locator("textarea").is_visible()
    ctx.close()


def test_md2artifact_copy_html_carries_the_export(browser, tmp_path: Path) -> None:
    src, out, md = tmp_path / "s.md", tmp_path / "s.html", tmp_path / "c.md"
    src.write_text("# T\n\n## A\n\ntext\n"), md.write_text("the export")
    subprocess.run([sys.executable, str(ROOT / "custom_bins" / "md2artifact"), str(src), "-o", str(out)],
                   check=True, capture_output=True)
    run("page", out, md)
    ctx, fr = _frame(browser, out.read_text(encoding="utf-8"), OK)
    fr.locator("#md2aCopy").click()
    fr.wait_for_function("window.copied")
    assert "<template>the export</template>" in fr.evaluate("window.copied")
    ctx.close()


def test_old_layer_copy_html_carries_the_export(browser, page: Path) -> None:
    subprocess.run([sys.executable, str(ROOT / "custom_bins" / "annotate-html"), str(page)], check=True)
    page.with_name("c.md").write_text("the export")
    run("page", page, page.with_name("c.md"))
    ctx, fr = _frame(browser, page.read_text(encoding="utf-8"), OK)
    fr.locator("#anPageCopy").evaluate("b => b.click()")
    fr.wait_for_function("window.copied")
    assert "<template>the export</template>" in fr.evaluate("window.copied")
    ctx.close()
