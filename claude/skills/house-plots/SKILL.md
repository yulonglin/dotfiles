---
name: house-plots
description: House chart style — pastel matplotlib defaults, palette, overlap checking. Use for any figure, chart or plot; for a chart on an Artifact page it routes to native SVG through `dataviz`.
---

# House Plots

All plotting code lives in `lib/plotting/` (deployed to `~/.local/lib/plotting`). Nothing importable lives in this skill any more — it was moved out on 2026-08-28 when `pastelplot.py` was merged into the package.

## Pick The Renderer By Destination, Not By Habit

| Destination | Draw with | Why |
|---|---|---|
| Artifact / report page | **Native SVG** — load the built-in `dataviz` skill | Theme-aware, kilobytes not megabytes, selectable text, crisp at any zoom. A matplotlib PNG bakes its light ground into the pixels and glares in dark mode |
| Paper figure | **matplotlib**, PGF backend for camera-ready | LaTeX typesets the text, so fonts match the document exactly. Reproducible from data |
| Slide deck | matplotlib to SVG/PNG | Marp embeds files; the deck is not theme-reactive |

Both surfaces read the same hexes: `lib/plotting/tokens.json` is generated from `palette.py`, so an SVG chart on a page and a matplotlib figure in a paper cannot drift apart. Regenerate it with `python3 lib/plotting/palette.py` after any palette edit — a test fails if it goes stale.

**`svg.fonttype` defaults to `"path"`**, which turns every label into outlines. Set it to `"none"` if you want an SVG whose text is still text. For LaTeX, prefer the PGF backend over SVG-to-PDF: it needs no converter (none of inkscape, rsvg-convert or cairosvg is installed here) and it matches document fonts properly.

## Quick Start

```python
import sys; sys.path.append("~/.local/lib/plotting")  # not at import time in a session
import style as house

house.set_defaults()                    # pastel + soft grid, the house default
fig, ax = plt.subplots()
ax.bar(arms, values, color=house.emphasis_colors(len(arms), highlight=2))
house.rounded_bars(ax)                  # optional; call BEFORE annotate_values
house.annotate_values(ax, format=lambda x: f"{x:.0%}")
house.format_yaxis(ax, format=lambda x: f"{x:.0%}")
```

`set_defaults(style=...)` takes `pastel_grid` (default), `pastel`, `brand`, `petri`. An unknown name raises rather than silently falling back.

## The Pastel Cycle Carries Series, The Accent Carries Emphasis

Draw every series in pastels and the one you mean in its matching saturated accent — `emphasis_colors(n, highlight=i)` does exactly that via `palette.ACCENT_FOR`.

| Pastel | Hex | Matching accent | Hex |
|---|---|---|---|
| PASTEL_CLAY | #E8A288 | ACCENT_CLAY | #D97757 |
| PASTEL_SKY | #9DBFE3 | ACCENT_SKY | #6A9BCC |
| PASTEL_OLIVE | #A9BC8F | ACCENT_OLIVE | #788C5D |
| PASTEL_FIG | #D99BB4 | ACCENT_FIG | #C46686 |
| PASTEL_VIOLET | #B3A5D3 | — | |
| PASTEL_SAND | #E3C692 | — | |
| PASTEL_AQUA | #93C7C1 | — | |
| PASTEL_GRAY | #B9B6AE | — | |

Text is `SLATE` (#141413). The pastels are softened derivations, **not** official brand values; the accents, SLATE and IVORY are official. Every hex, including the full brand ramps, lives in `lib/plotting/palette.py` — that file is the source of truth, and there is deliberately no Markdown copy of it to drift.

## Check For Overlapping Text Before Shipping A Figure

Eyeballing catches the collisions you happen to look at. A caption lying across a legend survives review and then gets noticed by the reader. `figcheck` walks every rendered Text, Legend and bar artist, takes its true window extent after a draw, and fails on real intersections.

```python
from figcheck import assert_no_overlaps
fig.savefig(path, dpi=150, bbox_inches="tight")
assert_no_overlaps(fig, "fig_name")
```

Or cover every figure a script writes with `import figcheck; figcheck.install()` (`strict=False` to warn). For a script you did not write, `figcheck make_figs.py` runs it with the hook installed and exits non-zero on any collision.

Checking must happen on the live `Figure` — a saved PNG no longer knows where its text boxes were. For anything that only exists as a PDF — a TikZ figure, a compiled paper page, a plot from another tool — `figcheck-pdf figure.pdf` (or `--page N` / `--all` on a built paper) reads MuPDF's text boxes and fails on overlapping text and on text running past the page box; text hidden under a fill or by a clip path in the content stream is outside what it can see. It sees text only, and body text with superscripts trips it, so use it on figure pages; arrow anchoring and box spacing still need the rendered PNG and `references/visual-layout-quality.md`. Two deliberate exclusions in `figcheck`: `axvspan`/`axhspan` shading is decoration rather than a bar, and a legend's own entries inside its frame are not collisions.

## Run The Quality Pass Before Shipping A Chart

Tufte's data-ink principles, kept where they agree with the house style (palette, fonts and background come from `palette.py`, not from Tufte's gray-and-serif defaults). Use it to draw a chart, and to review or clean up one in any library:

- **Chartjunk off**: no top or right spines, no 3D, no gradient fills, no decorative animation; gridlines horizontal-only and faint, or none.
- **Label directly where it fits**: series names at line ends or beside bars; keep a legend only when direct labels would collide, and then the caption names every series (`presentation.md`).
- **One y-axis**: never a dual y-axis, which implies a correlation; use small multiples on one shared scale instead.
- **Chart type by data**: horizontal bars for categories (in identity order, not ranked, unless a ranking is asked for); lines for ordered x; no pie charts and no stacked bars past a few segments — small multiples instead; a heatmap only with value labels in its cells.
- **Context on the chart**: a reference line, band or second series answers "compared to what?", and the notable point (peak, crossover, event) carries a short annotation.
- **Numbers for humans**: units stated once on the axis, separators and abbreviations, precision matched to the interval.
- **Accessible**: colour is never the only cue (add shape, pattern or a direct label); text contrast at least 4.5:1; an Artifact chart gets an `aria-label` stating its finding.
- **Warranted**: a single number is a sentence; a chart earns its space by showing a pattern, comparison or distribution (`presentation.md` § the two-bar chart).

## Load The Reference For What You Are Doing

| Reference | When |
|---|---|
| `references/matplotlib.md` | Callout shapes, curved annotation arrows, error bars, common chart patterns |
| `references/visual-layout-quality.md` | Arrow anchoring, label placement in empty space, spacing floors — read whenever adding annotations to any chart |

For chart *design* — mark choice, colour assignment, legends, dashboards — load the built-in `dataviz` skill instead; it covers that across every medium. This file owns both the house style and the quality pass below. For LaTeX diagrams use the `tikz-diagrams` skill. For mechanisms and flows on a page, mermaid renders natively in Artifacts with no library.

## Conventions

- **Where a number goes — plot, table or sentence — is `~/.claude/checklists/presentation.md`'s call, not this file's.** This file owns how the plot is drawn once that call is made, and the surrounding text then says how to read the chart — direction, comparison, what to look at.
- Figures are self-explanatory: title, axis labels, legend. Embed in the report page rather than shipping loose PNGs.
- Fonts fall back sanely (Styrene B LC → Helvetica → DejaVu Sans); there is no font install step.
- `lib/plotting` has **no `__init__.py` on purpose** — it goes on `sys.path` as a bare directory, so every import inside it is flat. A relative import there breaks the deployed copy while looking fine locally. Pinned by `tests/test_plotting_merge.py`.
