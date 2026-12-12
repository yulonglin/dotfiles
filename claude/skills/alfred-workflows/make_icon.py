# /// script
# dependencies = ["pillow"]
# ///
"""Draw an Alfred workflow icon in the house style: a flat-colour rounded square with a thick white glyph.

Usage: uv run --script make_icon.py OUT.png [--color R,G,B]

Copy this file and replace glyph() with the new workflow's glyph. Colours in use:
focus purple (123,94,167), bear-daylist orange (221,132,48), forget red (205,84,78).
"""

import argparse

from PIL import Image, ImageDraw

S = 4  # draw at 4x, then downsample for smooth edges
N = 256 * S
WHITE = (255, 255, 255, 255)


def glyph(d: ImageDraw.ImageDraw, bg: tuple) -> None:
    """The forget glyph: a globe with a minus badge. Replace for a new workflow."""
    lw = 13 * S
    cx, cy, r = 112 * S, 128 * S, 66 * S
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=WHITE, width=lw)
    d.ellipse([cx - r * 0.42, cy - r, cx + r * 0.42, cy + r], outline=WHITE, width=lw)
    d.line([cx - r, cy, cx + r, cy], fill=WHITE, width=lw)
    bx, by, br = 176 * S, 172 * S, 40 * S
    d.ellipse([bx - br - 10 * S, by - br - 10 * S, bx + br + 10 * S, by + br + 10 * S], fill=bg)
    d.ellipse([bx - br, by - br, bx + br, by + br], fill=WHITE)
    d.rounded_rectangle([bx - 22 * S, by - 6 * S, bx + 22 * S, by + 6 * S], radius=6 * S, fill=bg)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--color", default="205,84,78", help="background R,G,B")
    a = ap.parse_args()
    bg = (*map(int, a.color.split(",")), 255)
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([8 * S, 8 * S, N - 8 * S, N - 8 * S], radius=56 * S, fill=bg)
    glyph(d, bg)
    img.resize((256, 256), Image.LANCZOS).save(a.out)


if __name__ == "__main__":
    main()
