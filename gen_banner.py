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


def blink() -> str:
    return '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1s" repeatCount="indefinite"/>'


def pack_rows(widths: list[float], gap: float, avail: float, max_rows: int = 2) -> list[list[int]]:
    """Split chips into rows that fit, keeping list order inside each row and the first chip in row one.

    Tries an order-preserving two-row split (most even rows win); falls back to greedy wrapping."""
    n = len(widths)
    length = lambda idx: sum(widths[j] for j in idx) + gap * max(len(idx) - 1, 0)
    if max_rows >= 2 and n <= 16:
        best = None
        for mask in range(1 << n):
            r1 = [j for j in range(n) if mask >> j & 1]
            r2 = [j for j in range(n) if not mask >> j & 1]
            if 0 in r1 and r2 and length(r1) <= avail and length(r2) <= avail:
                score = (-abs(length(r1) - length(r2)), -sum(r1))
                if best is None or score > best[0]:
                    best = (score, r1, r2)
        if best:
            return [best[1], best[2]]
    # contiguous split into the fewest rows that fit, then the most even one among those
    for k in range(1, n + 1):
        best = None

        def walk(start, left, acc):
            nonlocal best
            if left == 1:
                row = list(range(start, n))
                if length(row) <= avail:
                    rows = acc + [row]
                    worst = max(length(r) for r in rows) - min(length(r) for r in rows)
                    if best is None or worst < best[0]:
                        best = (worst, rows)
                return
            for end in range(start + 1, n - left + 2):
                row = list(range(start, end))
                if length(row) > avail:
                    break
                walk(end, left - 1, acc + [row])

        walk(0, k, [])
        if best:
            return best[1]
    return [[j] for j in range(n)]


class Canvas:
    """Shared drawing pieces for both layouts."""

    def __init__(self, mode, W, H, sans_b, sans_s, mono, mono_b):
        self.p, self.mode, self.W, self.H = PAL[mode], mode, W, H
        self.sans_b, self.sans_s, self.mono, self.mono_b = sans_b, sans_s, mono, mono_b
        self.o, self.defs = [], []

    def add(self, s):
        self.o.append(s)

    def background(self, glows):
        p, W, H = self.p, self.W, self.H
        self.defs.append(f'<radialGradient id="glow"><stop offset="0" stop-color="{OR}" stop-opacity="{0.16 if self.mode == "dark" else 0.12}"/>'
                         f'<stop offset="1" stop-color="{OR}" stop-opacity="0"/></radialGradient>')
        self.add(f'<rect width="{W}" height="{H}" rx="20" fill="{p["bg"]}"/>')
        gc, go = p["grid"]
        self.add(f'<g stroke="{gc}" stroke-opacity="{go}">' + "".join(f'<path d="M{x} 0V{H}"/>' for x in range(40, W, 40))
                 + "".join(f'<path d="M0 {y}H{W}"/>' for y in range(40, H, 40)) + "</g>")
        for i, (cx, cy, r, dx, dy, dur) in enumerate(glows):
            self.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#glow)"{" opacity=\".7\"" if i else ""}>'
                     f'<animateTransform attributeName="transform" type="translate" values="0 0;{dx} {dy};0 0" dur="{dur}s" repeatCount="indefinite"/></circle>')

    def panel(self, x, y, w, h, label, ls=13):
        p = self.p
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{p["panel"]}" stroke="{p["line"]}" stroke-opacity="{p["line_op"]}" stroke-width="1.5"/>')
        self.add(f'<path d="M{x} {y + 44}H{x + w}" stroke="{p["line"]}" stroke-opacity="{p["line_op"]}"/>')
        self.add(f'<rect x="{x + 18}" y="{y + 17}" width="10" height="10" fill="{OR}"/>')
        self.add(f'<path d="{self.mono.path(label, ls, x + 38, y + 27)}" fill="{p["muted"]}"/>')

    def portrait(self, x, y, w, h, lines, max_fs, reveal_step):
        """ASCII art centred in the box, as large as fits (glyph advance 0.6 em, line height 1.2 em)."""
        p = self.p
        maxlen = max(len(l) for l in lines)
        fs = min(max_fs, (w - 24) / (maxlen * 0.6), (h - 24) / (len(lines) * 1.2))
        lh = fs * 1.2
        ax = x + (w - maxlen * fs * 0.6) / 2
        ay = y + (h - len(lines) * lh) / 2 + fs
        self.defs.append(f'<clipPath id="lp"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10"/></clipPath>')
        self.defs.append(f'<linearGradient id="asc" gradientUnits="userSpaceOnUse" x1="0" y1="{ay - fs:.0f}" x2="0" y2="{ay + len(lines) * lh:.0f}">'
                         f'<stop offset="0" stop-color="{OR}"/><stop offset=".35" stop-color="{OR}"/><stop offset="1" stop-color="{p["ascii_end"]}"/></linearGradient>')
        self.defs.append(f'<linearGradient id="scan" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{OR}" stop-opacity="0"/>'
                         f'<stop offset=".5" stop-color="{OR}" stop-opacity="{p["scan"]}"/><stop offset="1" stop-color="{OR}" stop-opacity="0"/></linearGradient>')
        self.add('<g clip-path="url(#lp)" font-family="\'JetBrains Mono\',\'SF Mono\',Menlo,Consolas,\'DejaVu Sans Mono\',monospace" '
                 f'font-size="{fs:.2f}" fill="url(#asc)" xml:space="preserve" style="font-variant-ligatures:none">')
        for i, line in enumerate(lines):
            self.add(f'<text x="{ax:.1f}" y="{ay + i * lh:.1f}" opacity="0">{fade_in(0.3 + i * reveal_step, 0.2)}'
                     f'{html.escape(line).replace(" ", "&#160;")}</text>')
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="60" fill="url(#scan)"><animateTransform attributeName="transform" '
                 f'type="translate" values="0 0;0 {h - 60};0 0" dur="7s" repeatCount="indefinite"/></rect>')
        self.add("</g>")

    def name_strip(self, x, y, size, t0):
        p = self.p
        h = size * 1.4
        nw = self.sans_b.width(NAME, size)
        self.add(f'<g opacity="0">{fade_in(t0)}<rect x="{x - 14}" y="{y}" width="8" height="{h:.0f}" fill="{OR}"/>'
                 f'<rect x="{x}" y="{y}" width="{nw + size * 0.8:.0f}" height="{h:.0f}" fill="{p["strip"]}"/>'
                 f'<path d="{self.sans_b.path(NAME, size, x + size * 0.4, y + h * 0.5 + size * 0.36)}" fill="{p["strip_text"]}"/></g>')
        return y + h

    def roles(self, x, baseline, size):
        """'>' prompt plus the roles typing and deleting in turn, with a block cursor that follows the text."""
        p = self.p
        gt = self.mono_b.path(">", size * 0.8, x, baseline)
        rx0 = x + size * 0.96
        widths = [self.sans_s.width(r, size) for r in ROLES]
        cyc = 4 * len(ROLES)
        for i, w in enumerate(widths):
            b = i * 4
            kt = f"0;{b / cyc:.4f};{(b + 1.5) / cyc:.4f};{(b + 3.1) / cyc:.4f};{(b + 3.6) / cyc:.4f};1"
            self.defs.append(f'<clipPath id="r{i}"><rect x="{rx0 - 2:.1f}" y="{baseline - size * 1.05:.1f}" height="{size * 1.45:.1f}" width="0">'
                             f'<animate attributeName="width" dur="{cyc}s" repeatCount="indefinite" keyTimes="{kt}" values="0;0;{w + 4:.0f};{w + 4:.0f};0;0"/></rect></clipPath>')
        self.add(f'<path d="{gt}" fill="{OR}"/>')
        for i, r in enumerate(ROLES):
            self.add(f'<path clip-path="url(#r{i})" d="{self.sans_s.path(r, size, rx0, baseline)}" fill="{p["text"]}"/>')
        vals, kts = [], []
        for i, w in enumerate(widths):
            b = i * 4
            vals += ["0 0", f"{w + 4:.0f} 0", f"{w + 4:.0f} 0", "0 0"]
            kts += [b / cyc, (b + 1.5) / cyc, (b + 3.1) / cyc, (b + 3.6) / cyc]
        self.add(f'<rect x="{rx0 + 2:.1f}" y="{baseline - size * 0.88:.1f}" width="{size * 0.44:.1f}" height="{size * 1.08:.1f}" fill="{OR}">{blink()}'
                 f'<animateTransform attributeName="transform" type="translate" dur="{cyc}s" repeatCount="indefinite" '
                 f'keyTimes="0;{";".join(f"{k:.4f}" for k in kts)};1" values="0 0;{";".join(vals)};0 0"/></rect>')

    def info_inline(self, x, y, size, step, t0):
        p, mono = self.p, self.mono
        kw = max(mono.width(k, size) for k, _ in INFO)
        for i, (k, v) in enumerate(INFO):
            self.add(f'<g opacity="0">{fade_in(t0 + i * 0.3)}<path d="{mono.path(k, size, x, y)}" fill="{OR}"/>'
                     f'<path d="{mono.path("→", size, x + kw + size, y)}" fill="{p["muted"]}"/>'
                     f'<path d="{mono.path(v, size, x + kw + size * 3, y)}" fill="{p["text"]}"/></g>')
            y += step
        return y - step

    def info_stacked(self, x, y, ks, vs, step, t0):
        """Narrow layout: small orange key above a larger value."""
        p, mono = self.p, self.mono
        for i, (k, v) in enumerate(INFO):
            self.add(f'<g opacity="0">{fade_in(t0 + i * 0.3)}<path d="{mono.path(k, ks, x, y)}" fill="{OR}"/>'
                     f'<path d="{mono.path(v, vs, x, y + vs * 1.35)}" fill="{p["text"]}"/></g>')
            y += step
        return y - step + vs * 1.35

    def skills(self, x, y, avail, cfs, t0, max_rows=2):
        p = self.p
        self.add(f'<path d="{self.mono_b.path("SKILLS", cfs * 0.9, x, y, track=cfs * 0.22)}" fill="{p["muted"]}" opacity="0">{fade_in(t0)}</path>')
        pad, gap, ch = cfs * 1.8, cfs * 0.6, cfs * 2.4
        widths = [self.sans_s.width(sk, cfs) + pad for sk in SKILLS]
        rows = pack_rows(widths, gap, avail, max_rows)
        n = 0
        cy = y + cfs * 1.2
        for idx in rows:
            cx = x
            for j in idx:
                self.add(f'<g opacity="0">{fade_in(t0 + 0.2 + n * 0.1, 0.35)}'
                         f'<rect x="{cx:.1f}" y="{cy:.1f}" width="{widths[j]:.1f}" height="{ch:.1f}" rx="4" fill="{OR}" fill-opacity="{p["chip"]}" stroke="{OR}" stroke-width="1.2"/>'
                         f'<path d="{self.sans_s.path(SKILLS[j], cfs, cx + pad / 2, cy + ch / 2 + cfs * 0.36)}" fill="{p["text"]}"/></g>')
                cx += widths[j] + gap
                n += 1
            cy += ch + gap * 1.3
        return cy

    def links_prompt(self, x, baseline, size, t0):
        p = self.p
        txt = "$ links ↓"
        self.add(f'<g opacity="0">{fade_in(t0)}<path d="{self.mono.path(txt, size, x, baseline)}" fill="{p["muted"]}"/>'
                 f'<rect x="{x + self.mono.width(txt, size) + size * 0.6:.0f}" y="{baseline - size * 0.93:.0f}" width="{size * 0.64:.0f}" '
                 f'height="{size * 1.14:.0f}" fill="{OR}">{blink()}</rect></g>')

    def svg(self, label):
        desc = f"{NAME}. " + " / ".join(ROLES) + ". " + "; ".join(f"{k}: {v}" for k, v in INFO) + ". Skills: " + ", ".join(SKILLS) + "."
        head = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{self.H}" viewBox="0 0 {self.W} {self.H}" role="img" aria-labelledby="t d">'
                f'<title id="t">{NAME}: {label}</title><desc id="d">{html.escape(desc)}</desc><defs>{"".join(self.defs)}</defs>')
        foot = f'<rect x="20" y="{self.H - 5}" width="{self.W - 40}" height="5" fill="{OR}"/></svg>'
        return head + "".join(self.o) + foot


def gen_wide(mode, fonts, ascii_lines):
    """Desktop: ASCII portrait panel on the left, terminal on the right (1180 x 600)."""
    c = Canvas(mode, 1180, 600, *fonts)
    c.background([(300, 120, 360, 40, 30, 16), (1000, 520, 300, -30, -20, 19)])
    lx, lw = 28, 476
    c.panel(lx, 28, lw, 544, "~/portrait.txt")
    c.portrait(lx, 72, lw, 500, ascii_lines, max_fs=9.6, reveal_step=0.06)
    tx, tw = lx + lw + 24, 1152 - (lx + lw + 24)
    c.panel(tx, 28, tw, 544, "~/cemdeniz.exe")
    x = tx + 32
    c.add(f'<path d="{c.mono.path("$ whoami", 15, x, 106)}" fill="{c.p["muted"]}" opacity="0">{fade_in(0.3)}</path>')
    c.name_strip(x, 124, 50, 0.6)
    c.roles(x, 248, 25)
    y = c.info_inline(x, 298, 15, 29, 1.2)
    c.skills(x, y + 40, tw - 64, 13.5, 2.6)
    c.links_prompt(x, 554, 14, 4.0)
    return c.svg("developer profile")


def gen_tall(mode, fonts, ascii_lines):
    """Phones: everything in one column with bigger type, so it stays readable at ~360 px wide (720 x H)."""
    W = 720
    pad = 24
    c = Canvas(mode, W, 10, *fonts)  # height set below once the content is laid out
    inner = W - 2 * pad
    ph = 470
    x = pad + 36
    y = pad + 44 + ph + 24  # terminal panel top
    # lay out the terminal first to learn the total height
    body = Canvas(mode, W, 10, *fonts)
    body.add(f'<path d="{body.mono.path("$ whoami", 22, x, y + 96)}" fill="{body.p["muted"]}" opacity="0">{fade_in(0.3)}</path>')
    bot = body.name_strip(x, y + 122, 64, 0.6)
    body.roles(x, bot + 74, 34)
    yy = body.info_stacked(x, bot + 140, 18, 23, 70, 1.2)
    yy = body.skills(x, yy + 48, inner - 72, 19, 2.6, max_rows=99)
    body.links_prompt(x, yy + 34, 21, 4.0)
    H = int(yy + 34 + 40 + pad)
    c.H = H
    c.background([(200, 200, 340, 30, 25, 16), (560, H - 260, 320, -25, -20, 19)])
    c.panel(pad, pad, inner, ph + 44, "~/portrait.txt", ls=16)
    c.portrait(pad, pad + 44, inner, ph, ascii_lines, max_fs=10.5, reveal_step=0.05)
    c.panel(pad, y, inner, H - pad - y, "~/cemdeniz.exe", ls=16)
    c.defs += body.defs
    c.o += body.o
    return c.svg("developer profile (narrow screens)")


def main() -> None:
    sans_path, mono_path = sys.argv[1], sys.argv[2]
    fonts = (Face(sans_path, wght=800, wdth=100, opsz=36, slnt=0), Face(sans_path, wght=600, wdth=100, opsz=36, slnt=0),
             Face(mono_path, wght=400), Face(mono_path, wght=700))
    for mode in ("dark", "light"):
        with open(os.path.join(HERE, f"ascii-{mode}.txt"), encoding="utf-8") as f:
            ascii_lines = f.read().rstrip("\n").splitlines()
        for name, fn in ((f"{mode}.svg", gen_wide), (f"{mode}-mobile.svg", gen_tall)):
            svg = fn(mode, fonts, ascii_lines)
            with open(os.path.join(HERE, name), "w", encoding="utf-8") as f:
                f.write(svg)
            print(name, f"{len(svg) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
