#!/usr/bin/env python3
"""Generate the link badges under the profile banner as our own animated SVGs (badges/*.svg).

shields.io badges are static images from another server, so they cannot be animated. These are drawn here:
ink label on the left, orange value on the right with ASCII "matrix rain" falling behind dark value text.
Dark text on orange instead of white: white on #FF7200 is 2.74:1 contrast, below the 4.5:1 that WCAG AA
asks for text; ink on the orange used here is 5.72:1 (both printed when you run this).

Usage:  python gen_badges.py /path/to/TikTokSans[opsz,slnt,wdth,wght].ttf /path/to/JetBrainsMono[wght].ttf /path/to/icons.json
icons.json: {"instagram": "<svg path d>", ...} from the simple-icons npm package (CC0-1.0), 24x24 viewBox.
"""
from __future__ import annotations

import json
import os
import random
import sys

from gen_banner import Face, INK, PAPER

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "badges")

ORANGE = "#E8650C"      # a step deeper than the brand #FF7200, so the badges glow less
RAIN = "#7A2E00"        # falling glyphs, dark orange
GLYPHS = "01<>/=*+#$%&?ABCDEFXYZ"

BADGES = [
    ("website", "netlify", "WEBSITE", "CEMDENIZ.NETLIFY.APP"),
    ("linkedin", None, "LINKEDIN", "CEMDENIZZ"),
    ("instagram", "instagram", "INSTAGRAM", "CEMDENIZ.EXE"),
    ("artstation", "artstation", "ARTSTATION", "CEMDENIZ3D"),
    ("itchio", "itch", "ITCH.IO", "CEMDENIZEXE"),
    ("email", "gmail", "EMAIL", "CONTACTSPADE427"),
]


def luminance(hex_color: str) -> float:
    c = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def badge(name, icon_path, label, value, sans_b, mono_b, seed):
    H = 36
    ls, vs = 11.5, 13.5
    lt, vt = 1.6, 0.9
    icon = 15 if icon_path or name == "linkedin" else 0
    lw = 12 + (icon + 8 if icon else 0) + mono_b.width(label, ls, lt) + 13
    vw = 15 + sans_b.width(value, vs, vt) + 15
    W = lw + vw
    rnd = random.Random(seed)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H}" viewBox="0 0 {W:.1f} {H}" role="img" aria-label="{label.title()}: {value.lower()}">',
         f'<title>{label.title()}: {value.lower()}</title>',
         f'<defs><clipPath id="b"><rect width="{W:.1f}" height="{H}" rx="4"/></clipPath>'
         f'<clipPath id="v"><rect x="{lw:.1f}" width="{vw:.1f}" height="{H}"/></clipPath></defs>',
         '<g clip-path="url(#b)">',
         f'<rect width="{lw:.1f}" height="{H}" fill="{INK}"/>',
         f'<rect x="{lw:.1f}" width="{vw:.1f}" height="{H}" fill="{ORANGE}"/>']
    # matrix rain: one column every 9 px, each a vertical run of glyphs fading towards its tail
    o.append(f'<g clip-path="url(#v)" font-family="\'JetBrains Mono\',Menlo,Consolas,\'DejaVu Sans Mono\',monospace" '
             f'font-size="9" font-weight="700" fill="{RAIN}">')
    x = lw + 3
    while x < W - 3:
        n = rnd.randint(4, 7)
        lh = 9.5
        run = n * lh
        dur = rnd.uniform(2.2, 4.8)
        # the head is the last glyph (lowest), so it is the most opaque; the tail fades out above it
        tsp = "".join(f'<tspan x="{x:.1f}" dy="{lh if i else 0}" fill-opacity="{(i + 1) / n:.2f}">{rnd.choice(GLYPHS.replace("<", "").replace(">", "").replace("&", ""))}</tspan>'
                      for i in range(n))
        o.append(f'<text opacity=".55">{tsp}<animateTransform attributeName="transform" type="translate" '
                 f'values="0 {-run - 4:.0f};0 {H + 6}" dur="{dur:.2f}s" begin="-{rnd.uniform(0, dur):.2f}s" repeatCount="indefinite"/></text>')
        x += 9
    o.append("</g>")
    # icon + label
    lx = 12
    if icon_path:
        s = icon / 24
        o.append(f'<path transform="translate({lx} {(H - icon) / 2:.1f}) scale({s:.4f})" d="{icon_path}" fill="{PAPER}"/>')
        lx += icon + 8
    elif name == "linkedin":
        o.append(f'<rect x="{lx}" y="{(H - icon) / 2:.1f}" width="{icon}" height="{icon}" rx="2.5" fill="{PAPER}"/>'
                 f'<path d="{sans_b.path("in", 10.5, lx + 2.6, (H - icon) / 2 + 12.2)}" fill="{INK}"/>')
        lx += icon + 8
    o.append(f'<path d="{mono_b.path(label, ls, lx, H / 2 + ls * 0.36, lt)}" fill="{PAPER}"/>')
    # value on top of the rain
    o.append(f'<path d="{sans_b.path(value, vs, lw + 15, H / 2 + vs * 0.36, vt)}" fill="{INK}"/>')
    o.append("</g>")
    # hairline frame: GitHub's dark background (#0d1117) is almost the ink colour, so the label half needs an edge
    o.append(f'<rect x=".5" y=".5" width="{W - 1:.1f}" height="{H - 1}" rx="3.5" fill="none" stroke="{PAPER}" stroke-opacity=".16"/></svg>')
    return "".join(o), W


def main():
    sans_path, mono_path, icons_path = sys.argv[1:4]
    icons = json.load(open(icons_path, encoding="utf-8"))
    sans_b = Face(sans_path, wght=800, wdth=100, opsz=36, slnt=0)
    mono_b = Face(mono_path, wght=700)
    os.makedirs(OUT, exist_ok=True)
    print(f"contrast ink on {ORANGE}: {contrast(INK, ORANGE):.2f}:1 (white on #FF7200: {contrast('#FFFFFF', '#FF7200'):.2f}:1)")
    for i, (name, ic, label, value) in enumerate(BADGES):
        svg, w = badge(name, icons.get(ic) if ic else None, label, value, sans_b, mono_b, seed=427 + i)
        with open(os.path.join(OUT, f"{name}.svg"), "w", encoding="utf-8") as f:
            f.write(svg)
        print(f"badges/{name}.svg  {w:.0f}x36  {len(svg) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
