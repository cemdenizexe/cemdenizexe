"""Turn photo.jpg (local only, never committed) into the banner's ASCII portraits.

Writes two files, because the banner draws glyphs in a light colour on the dark theme and a dark colour on the
light theme:
  ascii-dark.txt   bright pixels -> dense glyphs (skin and teeth glow, sunglasses stay dark)
  ascii-light.txt  dark pixels   -> dense glyphs (sunglasses and shadows are inked)
The plain white backdrop is cut out first, otherwise the dark-theme mapping would fill it with dense glyphs.

Usage: python make_ascii.py [photo.jpg]
"""
import os
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "photo.jpg")

COLS = 84            # fits the 420 px panel at 8 px JetBrains-style monospace (0.6 em advance)
CELL_ASPECT = 0.5    # glyph advance / line height (4.8 / 9.6)
CROP = (0.17, 0.03, 0.83, 0.86)   # left, top, right, bottom as fractions: head, neck and collarbones
RAMP = " .:-=+*#%@"  # sparse -> dense; ten clearly different densities read better than 70 noisy letters


def subject_mask(gray: Image.Image) -> Image.Image:
    """White = subject. Flood-fill the bright, flat backdrop from the image border."""
    soft = gray.filter(ImageFilter.GaussianBlur(3))
    m = soft.point(lambda v: 255 if v > 205 else 0).convert("L")  # candidate backdrop
    fill = Image.new("L", m.size, 0)
    seeds = [(x, 0) for x in range(0, m.width, 8)] + [(0, y) for y in range(0, m.height, 8)] + \
            [(m.width - 1, y) for y in range(0, m.height, 8)]
    work = m.copy()
    for s in seeds:
        if work.getpixel(s) == 255:
            ImageDraw.floodfill(work, s, 128)
    bg = work.point(lambda v: 255 if v == 128 else 0)
    bg = bg.filter(ImageFilter.MaxFilter(5))  # eat the halo around the head
    return ImageOps.invert(bg)


def render(tone: Image.Image, mask: Image.Image, dense_is_bright: bool) -> list[str]:
    n = len(RAMP)
    lines = []
    for y in range(tone.height):
        row = []
        for x in range(tone.width):
            if mask.getpixel((x, y)) < 128:
                row.append(" ")
                continue
            v = tone.getpixel((x, y)) / 255.0
            d = v if dense_is_bright else 1.0 - v
            row.append(RAMP[min(n - 1, int(d * n))])
        lines.append("".join(row).rstrip())
    while lines and not lines[-1].strip():
        lines.pop()
    while lines and not lines[0].strip():
        lines.pop(0)
    return lines


def main() -> None:
    img = Image.open(SRC).convert("L")
    w, h = img.size
    img = img.crop((int(w * CROP[0]), int(h * CROP[1]), int(w * CROP[2]), int(h * CROP[3])))
    mask_full = subject_mask(img)
    rows = round(COLS * img.height / img.width * CELL_ASPECT)

    tone = ImageOps.autocontrast(img, cutoff=2)
    edges = img.filter(ImageFilter.GaussianBlur(1.5)).filter(ImageFilter.FIND_EDGES)
    edges = ImageOps.autocontrast(edges, cutoff=2).filter(ImageFilter.MaxFilter(3))

    small = tone.resize((COLS, rows), Image.LANCZOS)
    small_edges = edges.resize((COLS, rows), Image.LANCZOS)
    small_mask = mask_full.resize((COLS, rows), Image.BILINEAR)

    # per theme: (dense glyphs for bright pixels?, gamma, edge weight)
    # gamma < 1 lifts mid-tones: brighter skin on the dark theme, less ink on the light theme
    for mode, bright, gamma, ew in (("dark", True, 0.72, 0.30), ("light", False, 0.7, 0.38)):
        # outlines darken the tone, so they read as ink on the light theme and as gaps on the dark theme
        outlined = ImageChops.subtract(small, small_edges.point(lambda v, k=ew: int(v * k)))
        curved = outlined.point(lambda v, g=gamma: int(255 * (v / 255) ** g))
        lines = render(curved, small_mask, dense_is_bright=bright)
        with open(os.path.join(HERE, f"ascii-{mode}.txt"), "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        print(f"ascii-{mode}.txt: {len(lines)} lines x {max(len(l) for l in lines)} cols")


if __name__ == "__main__":
    main()
