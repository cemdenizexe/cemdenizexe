#!/usr/bin/env python3
"""Generate dark.svg and light.svg, the GitHub profile hero banner (pure SVG + SMIL, no JavaScript).

Layout from the "github-readme-svg-hero-prompt" master prompt: ASCII portrait on the left, terminal on the right.
Restyled in the cemdeniz.exe brand: orange #FF7200, ink #0E0F18, paper #F4F1EA.

Text is drawn as vector outlines (TikTok Sans + JetBrains Mono, both SIL OFL, from github.com/google/fonts),
because GitHub shows README images through <img>, which cannot load web fonts. Only the ASCII portrait stays as
<text>: any monospace font keeps its columns aligned, and outlining ~1,500 glyphs would bloat the file.

Usage:  python gen_banner.py /path/to/TikTokSans[opsz,slnt,wdth,wght].ttf /path/to/JetBrainsMono[wght].ttf
Needs:  pip install fonttools uharfbuzz
Input:  ascii-dark.txt and ascii-light.txt (made by make_ascii.py from a local photo that is never committed)
"""
from __future__ import annotations

import html
import io
import os
import sys

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

HERE = os.path.dirname(os.path.abspath(__file__))

NAME = "Cem Deniz"
ROLES = ["App Developer & Shipper", "Unreal Engine Developer", "3D Environment Artist", "AI-Powered Builder"]
INFO = [
    ("location", "Ankara, Turkey"),
    ("focus", "Unreal Engine · mobile apps · AI workflows"),
    ("github", "github.com/cemdenizexe"),
    ("email", "contactspade427@gmail.com"),
]
SKILLS = ["Claude Code", "Unreal Engine", "3D Animation", "Environment Design", "TryHackMe Top 1%",
          "App Dev & Shipping", "Python", "TypeScript", "Flutter", "Unity"]

OR, INK, PAPER = "#FF7200", "#0E0F18", "#F4F1EA"
PAL = {
    "dark": dict(bg=INK, panel="#151723", line="#FFFFFF", line_op=0.09, text=PAPER, muted="#9EA1B0",
                 strip="#FFFFFF", strip_text=INK, grid=("#FFFFFF", 0.035), ascii_end=PAPER, chip=0.10, scan=0.06),
    "light": dict(bg=PAPER, panel="#FFFFFF", line=INK, line_op=0.12, text=INK, muted="#5A5C68",
                  strip=INK, strip_text=PAPER, grid=(INK, 0.04), ascii_end=INK, chip=0.08, scan=0.07),
}
W, H = 1180, 600


class Face:
    """A static instance of a variable font, shaped with HarfBuzz and drawn as SVG path data."""

    def __init__(self, path: str, **axes: float):
        vf = TTFont(path)
        present = {a.axisTag for a in vf["fvar"].axes}
        inst = instancer.instantiateVariableFont(vf, {k: v for k, v in axes.items() if k in present})
        buf = io.BytesIO()
        inst.save(buf)
        data = buf.getvalue()
        self.tt = TTFont(io.BytesIO(data))
        self.gs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        self.upm = self.tt["head"].unitsPerEm
        self.hbfont = hb.Font(hb.Face(data))

    def _shape(self, text: str):
        b = hb.Buffer()
        b.add_str(text)
        b.guess_segment_properties()
        hb.shape(self.hbfont, b, {"kern": True, "liga": False})
        return b.glyph_infos, b.glyph_positions

    def width(self, text: str, size: float, track: float = 0) -> float:
        _, pos = self._shape(text)
        return sum(p.x_advance for p in pos) * size / self.upm + track * max(len(pos) - 1, 0)

    def path(self, text: str, size: float, x: float, baseline: float, track: float = 0) -> str:
        infos, pos = self._shape(text)
        s = size / self.upm
        pen = SVGPathPen(self.gs)
        cx = 0.0
        for info, p in zip(infos, pos):
            gx = x + (cx + p.x_offset) * s
            self.gs[self.order[info.codepoint]].draw(TransformPen(pen, (s, 0, 0, -s, gx, baseline - p.y_offset * s)))
            cx += p.x_advance + track / s
        return pen.getCommands()


def fade_in(begin: float, dur: float = 0.45) -> str:
    return f'<animate attributeName="opacity" values="0;1" dur="{dur}s" begin="{begin:.2f}s" fill="freeze"/>'


def gen(mode: str, sans_b: Face, sans_s: Face, mono: Face, mono_b: Face, ascii_lines: list[str]) -> str:
    p = PAL[mode]
    o = []
    A = o.append
    desc = f"{NAME}. " + " / ".join(ROLES) + ". " + "; ".join(f"{k}: {v}" for k, v in INFO) + ". Skills: " + ", ".join(SKILLS) + "."
    A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="t d">')
    A(f'<title id="t">{NAME}: developer profile</title><desc id="d">{html.escape(desc)}</desc>')

    # ---------- defs ----------
    A("<defs>")
    A(f'<linearGradient id="asc" gradientUnits="userSpaceOnUse" x1="0" y1="90" x2="0" y2="560"><stop offset="0" stop-color="{OR}"/>'
      f'<stop offset=".35" stop-color="{OR}"/><stop offset="1" stop-color="{p["ascii_end"]}"/></linearGradient>')
    A(f'<radialGradient id="glow"><stop offset="0" stop-color="{OR}" stop-opacity="{0.16 if mode == "dark" else 0.12}"/>'
      f'<stop offset="1" stop-color="{OR}" stop-opacity="0"/></radialGradient>')
    A(f'<linearGradient id="scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{OR}" stop-opacity="0"/>'
      f'<stop offset=".5" stop-color="{OR}" stop-opacity="{p["scan"]}"/><stop offset="1" stop-color="{OR}" stop-opacity="0"/></linearGradient>')
    A(f'<clipPath id="lp"><rect x="28" y="28" width="420" height="544" rx="10"/></clipPath>')
    # role typing: each role gets a clip rect that grows (type), holds, shrinks (delete)
    rx0, ry = 528, 248
    rs = 25
    role_w = [sans_s.width(r, rs) for r in ROLES]
    cyc = 4 * len(ROLES)
    for i, w in enumerate(role_w):
        b = i * 4
        kt = f"0;{b / cyc:.4f};{(b + 1.5) / cyc:.4f};{(b + 3.1) / cyc:.4f};{(b + 3.6) / cyc:.4f};1"
        A(f'<clipPath id="r{i}"><rect x="{rx0 - 2}" y="{ry - 26}" height="36" width="0">'
          f'<animate attributeName="width" dur="{cyc}s" repeatCount="indefinite" keyTimes="{kt}" values="0;0;{w + 4:.0f};{w + 4:.0f};0;0"/></rect></clipPath>')
    A("</defs>")

    # ---------- background ----------
    A(f'<rect width="{W}" height="{H}" rx="20" fill="{p["bg"]}"/>')
    gc, go = p["grid"]
    A(f'<g stroke="{gc}" stroke-opacity="{go}">' + "".join(f'<path d="M{x} 0V{H}"/>' for x in range(40, W, 40))
      + "".join(f'<path d="M0 {y}H{W}"/>' for y in range(40, H, 40)) + "</g>")
    A(f'<circle cx="300" cy="120" r="360" fill="url(#glow)"><animateTransform attributeName="transform" type="translate" values="0 0;40 30;0 0" dur="16s" repeatCount="indefinite"/></circle>')
    A(f'<circle cx="1000" cy="520" r="300" fill="url(#glow)" opacity=".7"><animateTransform attributeName="transform" type="translate" values="0 0;-30 -20;0 0" dur="19s" repeatCount="indefinite"/></circle>')

    def panel(x, y, w, h, label):
        A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{p["panel"]}" stroke="{p["line"]}" stroke-opacity="{p["line_op"]}" stroke-width="1.5"/>')
        A(f'<path d="M{x} {y + 44}H{x + w}" stroke="{p["line"]}" stroke-opacity="{p["line_op"]}"/>')
        A(f'<rect x="{x + 18}" y="{y + 17}" width="10" height="10" fill="{OR}"/>')
        A(f'<path d="{mono.path(label, 13, x + 38, y + 27)}" fill="{p["muted"]}"/>')

    # ---------- left: ASCII portrait ----------
    panel(28, 28, 420, 544, "~/portrait.txt")
    fs, lh = 8, 9.6
    maxlen = max(len(l) for l in ascii_lines)
    ax = 28 + (420 - maxlen * fs * 0.6) / 2
    ay = 92 + (468 - len(ascii_lines) * lh) / 2
    A('<g clip-path="url(#lp)" font-family="\'JetBrains Mono\',\'SF Mono\',Menlo,Consolas,\'DejaVu Sans Mono\',monospace" '
      f'font-size="{fs}" fill="url(#asc)" xml:space="preserve" style="font-variant-ligatures:none">')
    for i, line in enumerate(ascii_lines):
        A(f'<text x="{ax:.1f}" y="{ay + i * lh:.1f}" opacity="0">{fade_in(0.3 + i * 0.06, 0.2)}{html.escape(line).replace(" ", "&#160;")}</text>')
    A(f'<rect x="28" y="72" width="420" height="60" fill="url(#scan)"><animateTransform attributeName="transform" type="translate" values="0 0;0 440;0 0" dur="7s" repeatCount="indefinite"/></rect>')
    A("</g>")

    # ---------- right: terminal ----------
    tx, tw = 472, 680
    panel(tx, 28, tw, 544, "~/cemdeniz.exe")
    x = tx + 32
    A(f'<path d="{mono.path("$ whoami", 15, x, 106)}" fill="{p["muted"]}" opacity="0">{fade_in(0.3)}</path>')
    # name in the brand title strip
    ns = 50
    nw = sans_b.width(NAME, ns)
    A(f'<g opacity="0">{fade_in(0.6)}<rect x="{x - 14}" y="124" width="8" height="70" fill="{OR}"/>'
      f'<rect x="{x}" y="124" width="{nw + 40:.0f}" height="70" fill="{p["strip"]}"/>'
      f'<path d="{sans_b.path(NAME, ns, x + 20, 177)}" fill="{p["strip_text"]}"/></g>')
    # typing roles
    A(f'<path d="{mono_b.path(">", 20, x, ry)}" fill="{OR}"/>')
    for i, r in enumerate(ROLES):
        A(f'<path clip-path="url(#r{i})" d="{sans_s.path(r, rs, rx0, ry)}" fill="{p["text"]}"/>')
    vals = []
    for w in role_w:
        vals += ["0 0", f"{w + 4:.0f} 0", f"{w + 4:.0f} 0", "0 0"]
    kts = []
    for i in range(len(ROLES)):
        b = i * 4
        kts += [b / cyc, (b + 1.5) / cyc, (b + 3.1) / cyc, (b + 3.6) / cyc]
    A(f'<rect x="{rx0 + 2}" y="{ry - 22}" width="11" height="27" fill="{OR}">'
      f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1s" repeatCount="indefinite"/>'
      f'<animateTransform attributeName="transform" type="translate" dur="{cyc}s" repeatCount="indefinite" '
      f'keyTimes="0;{";".join(f"{k:.4f}" for k in kts)};1" values="0 0;{";".join(vals)};0 0"/></rect>')
    # info lines
    y = 298
    kw = max(mono.width(k, 15) for k, _ in INFO)
    for i, (k, v) in enumerate(INFO):
        A(f'<g opacity="0">{fade_in(1.2 + i * 0.3)}'
          f'<path d="{mono.path(k, 15, x, y)}" fill="{OR}"/>'
          f'<path d="{mono.path("→", 15, x + kw + 14, y)}" fill="{p["muted"]}"/>'
          f'<path d="{mono.path(v, 15, x + kw + 44, y)}" fill="{p["text"]}"/></g>')
        y += 29
    # skills
    y += 14
    A(f'<path d="{mono_b.path("SKILLS", 12, x, y, track=3)}" fill="{p["muted"]}" opacity="0">{fade_in(2.6)}</path>')
    # two rows: pick the split that fills the first row best, keeping the list order inside each row
    cfs, pad, gap = 13.5, 24, 8
    widths = [sans_s.width(sk, cfs) + pad for sk in SKILLS]
    avail = tx + tw - 32 - x
    row_len = lambda idx: sum(widths[j] for j in idx) + gap * max(len(idx) - 1, 0)
    best = None
    for mask in range(1 << len(SKILLS)):
        r1 = [j for j in range(len(SKILLS)) if mask >> j & 1]
        r2 = [j for j in range(len(SKILLS)) if not mask >> j & 1]
        if 0 in r1 and row_len(r1) <= avail and row_len(r2) <= avail:
            score = (-abs(row_len(r1) - row_len(r2)), -sum(r1))
            if best is None or score > best[0]:
                best = (score, r1, r2)
    rows = [best[1], best[2]] if best else [list(range(len(SKILLS)))]
    n = 0
    for ri, idx in enumerate(rows):
        cx, cy = x, y + 16 + ri * 42
        for j in idx:
            sk, cw = SKILLS[j], widths[j]
            A(f'<g opacity="0">{fade_in(2.8 + n * 0.1, 0.35)}'
              f'<rect x="{cx:.1f}" y="{cy}" width="{cw:.1f}" height="32" rx="4" fill="{OR}" fill-opacity="{p["chip"]}" stroke="{OR}" stroke-width="1.2"/>'
              f'<path d="{sans_s.path(sk, cfs, cx + pad / 2, cy + 21)}" fill="{p["text"]}"/></g>')
            cx += cw + gap
            n += 1
    # prompt line with blinking cursor, pointing to the real links under the banner
    by = 554
    A(f'<g opacity="0">{fade_in(4.0)}<path d="{mono.path("$ links ↓", 14, x, by)}" fill="{p["muted"]}"/>'
      f'<rect x="{x + mono.width("$ links ↓", 14) + 8:.0f}" y="{by - 13}" width="9" height="16" fill="{OR}">'
      f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1s" repeatCount="indefinite"/></rect></g>')
    A(f'<rect x="20" y="{H - 5}" width="{W - 40}" height="5" fill="{OR}"/>')
    A("</svg>")
    return "".join(o)


def main() -> None:
    sans_path, mono_path = sys.argv[1], sys.argv[2]
    sans_b = Face(sans_path, wght=800, wdth=100, opsz=36, slnt=0)
    sans_s = Face(sans_path, wght=600, wdth=100, opsz=36, slnt=0)
    mono = Face(mono_path, wght=400)
    mono_b = Face(mono_path, wght=700)
    for mode in ("dark", "light"):
        with open(os.path.join(HERE, f"ascii-{mode}.txt"), encoding="utf-8") as f:
            ascii_lines = f.read().rstrip("\n").splitlines()
        svg = gen(mode, sans_b, sans_s, mono, mono_b, ascii_lines)
        with open(os.path.join(HERE, f"{mode}.svg"), "w", encoding="utf-8") as f:
            f.write(svg)
        print(mode, f"{len(svg) / 1024:.0f} KB", len(ascii_lines), "ascii lines")


if __name__ == "__main__":
    main()
