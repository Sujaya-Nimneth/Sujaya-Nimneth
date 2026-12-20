#!/usr/bin/env python3
"""Regenerate both Exit 0 scenes with python3 scripts/build_assets.py."""

from base64 import b64encode
from html import escape
from math import sin
from pathlib import Path
from random import Random
from struct import pack
from xml.etree import ElementTree
from zlib import compress, crc32

ROOT = Path(__file__).resolve().parents[1]
WIDTH, HEIGHT = 1200, 560
VIEWBOX = f"0 0 {WIDTH} {HEIGHT}"
DOOR = (925, 224, 54, 92)
FONT = "Menlo,Consolas,'Liberation Mono',monospace"


def f(n):
    return f"{n:.2f}".rstrip("0").rstrip(".") if isinstance(n, float) else str(n)


def pts(p):
    return " ".join(f(x) + "," + f(y) for x, y in p)


def url(i):
    return "url(#" + i + ")"


class SVG:
    """Draw in a single coordinate system, including the screen in the case."""

    def __init__(self, title):
        self.elements = [
            (
                f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{WIDTH}" height="{HEIGHT}" viewBox="{VIEWBOX}" font-family="{FONT}">'
            ),
            f"<title>{escape(title)}</title>",
        ]

    def add(self, element):
        self.elements.append(element)

    def render(self):
        return "\n".join([*self.elements, "</svg>", ""])

    def group(self, attrs):
        self.add(f"<g {attrs}>")

    def at(self, transform, alpha=1):
        self.group(f'transform="{transform}" opacity="{alpha}"')

    def end(self):
        self.add("</g>")

    def fill(self, d, c, a=1):
        self.add(f'<path fill="{c}" opacity="{f(a)}" d="{d}"/>')

    def poly(self, coords, c, a=1):
        self.fill("M" + pts(coords) + "Z", c, a)

    def line(self, d, c, t=1, a=1):
        if isinstance(d, list):
            d = "M" + pts(d)
        self.add(
            f'<path stroke="{c}" opacity="{f(a)}" d="{d}" stroke-width="{f(t)}" stroke-linejoin="round" stroke-linecap="round" fill="none"/>'
        )

    def rect(self, x, y, width, height, c, a=1, r=0):
        self.add(
            f'<rect x="{f(x)}" y="{f(y)}" width="{f(width)}" height="{f(height)}" fill="{c}" opacity="{f(a)}" rx="{f(r)}"/>'
        )

    def dot(self, x, y, r, c, a=1):
        self.add(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{c}" opacity="{f(a)}"/>')

    def oval(self, x, y, rx, ry, c, a=1):
        self.add(
            f'<ellipse cx="{f(x)}" cy="{f(y)}" rx="{f(rx)}" ry="{f(ry)}" fill="{c}" opacity="{f(a)}"/>'
        )

    def text(self, x, y, s, sz, col, bold=400):
        self.add(
            f'<text x="{f(x)}" y="{f(y)}" font-size="{f(sz)}" fill="{col}" font-weight="{bold}">{escape(s)}</text>'
        )

    def prompt(self, x, y, s, sz, c, mark=None):
        self.line(
            [(x, y - sz * 0.71), (x + sz * 0.32, y - sz * 0.39), (x, y - sz * 0.07)],
            mark or c,
            sz * 0.115,
        )
        self.text(x + sz * 0.81, y, s, sz, c, 600)

    def grad(self, name, stops, x=0, y=1, rad=False):
        kind = "radialGradient" if rad else "linearGradient"
        params = "" if rad else f'x1="0" x2="{x}" y1="0" y2="{y}"'
        self.add(f'<defs><{kind} id="{name}" {params}>')
        for stop in stops:
            off, c, *op = stop
            self.add(f'<stop offset="{off}" stop-color="{c}" stop-opacity="{op[0] if op else 1}"/>')
        self.add(f"</{kind}></defs>")
        return url(name)

    def halo(self, name, c, soft=0.17):
        return self.grad(name, [(0, c), (0.42, c, soft), (1, c, 0)], rad=True)

    def clip(self, i, d):
        self.add(f'<defs><clipPath id="{i}"><path d="{d}"/></clipPath></defs>')
        self.group(f'clip-path="{url(i)}"')

    def portrait(self, rows, cx, top, dx, dy, c, sw=0.4, alpha=1):
        self.group(
            f'font-size="{f(dx * 1.67)}" fill="{c}" stroke="{c}" stroke-width="{f(sw)}" opacity="{alpha}" font-weight="bold" xml:space="preserve" style="white-space:pre"'
        )
        for j, row in enumerate(rows):
            row = row.rstrip()
            if not row:
                continue
            x = cx + (len(row) - len(row.lstrip()) - 40) * dx
            self.add(
                f'<text x="{f(x)}" y="{f(top + j * dy)}" textLength="{f(len(row.strip()) * dx)}" lengthAdjust="spacingAndGlyphs">{escape(row.strip())}</text>'
            )
        self.end()

    def grain(self, opacity, size, scale):
        # A seamless repeat of monochrome film grain generated in memory as a PNG.
        rng = Random(9346)

        def chunk(k, d):
            return pack(">I", len(d)) + k + d + pack(">I", crc32(k + d))

        data = b"".join(b"\0" + bytes(rng.getrandbits(8) for _ in range(size)) for _ in range(size))
        png = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", pack(">2I5B", size, size, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", compress(data))
            + chunk(b"IEND", b"")
        )
        n = f(size * scale)
        self.add(
            f'<defs><pattern id="grain" width="{n}" height="{n}" patternUnits="userSpaceOnUse"><image width="{n}" height="{n}" xlink:href="data:image/png;base64,{b64encode(png).decode()}"/></pattern></defs>'
        )
        self.rect(0, 0, WIDTH, HEIGHT, url("grain"), opacity)

    def flecks(self, rng, box, n, c, r0=0.2, r1=1.2, a=0.5):
        x0, y0, x1, y1 = box
        for i in range(n):
            self.dot(
                rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(r0, r1), c, rng.random() * a
            )


def terminal(svg, rows):
    """The daylight scene doubles as the full-resolution briefcase display."""
    black = "#151417"
    red = "#ff4419"
    svg.rect(0, 0, WIDTH, HEIGHT, "#fbfaf4")
    svg.grad("floor", [(0, "#faf9f2"), (1, "#e4e0d6")])
    svg.fill("M0 455H1200V560H0Z", url("floor"), 0.5)
    svg.line("M0 455H1200", "#c7bda9", 1, 0.5)
    svg.grad("reflection", [(0, "#161112", 0.17), (1, "#161112", 0)])
    svg.oval(347, 455, 185, 4, "#40372b", 0.09)
    svg.at("translate(0 520) scale(1 -0.145)")
    svg.portrait(rows, 345, 30, 5.75, 6.64, url("reflection"), 0.25, 0.52)
    svg.end()
    svg.portrait(rows, 345, 30, 5.75, 6.64, black, 0.64)
    svg.prompt(689, 289, "exit", 62, black)
    svg.rect(*DOOR, red)
    svg.dot(967, 273, 2.65, black)


def traveler(svg, x, y, k):
    svg.at(f"translate({x} {y}) scale({k})")
    ink = "#120f13"
    svg.fill(
        "M-6 -1L-6 -14L-8 -26L-6 -36L-11 -32L-13 -22L-16 -23L-14 -40Q-12 -47 -5 -47L-4 -51Q-6 -51 -6 -55L-8 -55L-6 -59Q-7 -65 -1 -65Q9 -65 6 -55L4 -50L5 -48Q14 -44 13 -36L12 -24L10 -18L8 -19L8 -32L7 -23L9 -4L12 -2L12 0L4 0L0 -21L-1 -18L-2 -1Z",
        ink,
    )
    svg.fill("M-6 -61l-1 -3l4 1l2 -3l3 1l3 -1l2 4l1 4l-12 -1Z", ink)
    svg.fill("M-6 -4L-11 -1L-11 0H-3L-2 -4Z", ink)
    svg.line("M10 -41Q7 -46 4 -47L3 -51Q8 -56 5 -63M12 -26L12 -36M9 -4L7 -24", "#ffb348", 1.2, 0.91)
    svg.line("M6 -40L5 -33M-4 -47L-1 -44L4 -47M-4 -38L-7 -36", "#ed5523", 0.8, 0.57)
    svg.end()


def briefcase(svg, rows):
    # The handle meets the traveler's lowered hand.
    svg.at("translate(835.2 315.7) scale(1.25) translate(-835.2 -315.7)")
    svg.line("M831 319v-2.4q0 -.8 .9 -.8h6.5q1.2 0 1.2 1.2v1.8", "#090c12", 1.28)
    svg.line("M838 315.7q1.8 -.3 1.8 1.5v1.4", "#ffb854", 0.29)
    svg.fill(
        "M835 313.3l2.6 .6-.15 1.25q.5 .4 .28 1.25l-.55 .63h-2.1q-.75 -.24 -.57 -1.18Z",
        "#120f13",
    )
    svg.line("M837.52 314.3l-.12 .87q.6 .4 .25 1.1", "#ffc577", 0.22)
    svg.line("M835.57 316.96v-.49m.78 .49v-.49", "#cf572c", 0.14, 0.65)
    svg.rect(823.9, 318.3, 22.5, 12.45, "#120d18", 1, 1.26)
    svg.line("M825 318.4h20q1.35 0 1.35 1.4v9.5", "#ff9831", 0.5)
    svg.line("M824.1 321v7.5q0 2 1.6 2h19", "#822322", 0.34)
    svg.add(
        f'<svg id="briefcase" x="826" y="320" width="18.5" height="{18.5 * HEIGHT / WIDTH}" viewBox="{VIEWBOX}" overflow="hidden">'
    )
    terminal(svg, rows)
    svg.add("</svg>")
    svg.rect(826, 320, 18.5, 8.64, "#260d0c", 0.09)
    for xp in [828, 841.3]:
        svg.rect(xp, 318.61, 1.2, 0.51, "#fec17c", 0.9, 0.08)
    for xp in [825, 845.4]:
        for yp in [319.6, 329.2]:
            svg.dot(xp, yp, 0.21, "#fec584")
    svg.end()


def night(svg, rows):
    rng = Random(343)
    base = "#100f17"
    svg.rect(0, 0, WIDTH, HEIGHT, base)
    sky = svg.halo("burn", "#fd4918", 0.29)
    gold = svg.halo("light", "#ff9d3b", 0.35)
    lo = svg.halo("low", "#ab1a19", 0.26)
    svg.dot(340, 236, 519, lo, 0.8)
    svg.oval(960, 270, 326, 274, sky, 0.57)
    # Scattered light floating between the door and the opposite wall.
    svg.grad("volume", [(0, "#fd501e", 0.05), (0.48, "#fe4112", 0.12), (1, "#ff8118", 0.6)], 1, 0)
    svg.fill("M930 224L228 -42H0V518L925 316Z", url("volume"), 0.55)
    wallshape = "M-50 -50H685V362L-50 529Z"
    svg.clip("side", wallshape)
    svg.grad(
        "wall", [(0, "#641017"), (0.18, "#d52616"), (0.61, "#fa4012"), (1, "#9b1d20")], 1, 0.22
    )
    svg.rect(-5, -5, 712, 540, url("wall"))
    svg.oval(459, 239, 486, 359, gold, 0.81)
    svg.oval(297, 149, 463, 321, sky, 0.82)
    svg.fill("M-30 -40H140L679 130V-40Z", "#240f18", 0.76)
    svg.fill("M-20 -25L35 -20L126 512L-10 541Z", "#1f0a19", 0.56)
    for x in range(27, 690, 163):
        svg.line(f"M{x} -20V546", "#390f1b", 1.45, 0.26)
        svg.line(f"M{x + 1.5} -20V546", "#ffce81", 1.15, 0.24)
        for y in range(32, 511, 121):
            for off in [-8, 8]:
                svg.dot(x + off, y, 1.6, base, 0.39)
    for y in [138, 331]:
        svg.line([(0, y), (694, y - 80)], base, 1.4, 0.29)
        svg.line([(0, y + 1.7), (694, y - 78.3)], "#ffdf98", 0.77, 0.4)
    for i in range(230):
        x = rng.randrange(0, 680)
        y = rng.randrange(0, 515)
        svg.rect(x, y, rng.random() * 3, rng.random() * 130, base, rng.random() * 0.065)
    # Shear the portrait to match the angle of the wall at the floor.
    svg.at("matrix(1 -.227 0 1 344 440)")
    svg.portrait(rows, 0, -385, 5.75, 6, "#100f15", 0.85)
    svg.end()
    svg.end()
    # Reflected light on the floor bends into the silhouette on the wall.
    ground = "M0 518L685 362L1200 278V560H0Z"
    svg.clip("concrete", ground)
    svg.rect(0, 278, 1200, 290, "#100f17")
    svg.oval(846, 333, 505, 68, sky, 0.57)
    svg.grad("beam", [(0, "#5b0615"), (0.2, "#ad1115"), (0.65, "#f84318"), (1, "#ffbb42")], 1, 0)
    svg.fill("M-10 520L685 362L925 316L979 316L305 571L-22 570Z", url("beam"))
    svg.oval(949, 316, 302, 42, gold, 0.91)
    for _ in range(290):
        x = rng.randrange(0, 1200)
        y = rng.randrange(299, 562)
        svg.line(
            [(x, y), (x + rng.randrange(1, 79), y)],
            rng.choice(["#ffd459", base]),
            rng.random() * 1.6,
            rng.random() * 0.16,
        )
    svg.fill("M186 476L842 337L856 337L488 407Z", base, 0.69)
    # Pull the lower edge of the type towards his shoes.
    for j in range(98):
        x = 186 + 3.1 * j
        y = 518 - x * 0.227
        xf = 840 + (x - 186) * 0.07
        svg.line([(x, y), (xf, 337)], base, rng.uniform(0.65, 3.3), 0.82)
    for j in range(33):
        x = rng.randrange(12, 1188)
        svg.line([(x, 566), (524 + (x - 524) * 0.39, 288)], base, 0.7, 0.2)
    svg.end()
    # Sun and mountain ridges inside the old cursor.
    svg.dot(954, 270, 163, sky, 0.87)
    svg.dot(954, 270, 101, gold, 0.87)
    svg.grad("sunrise", [(0, "#ff8b27"), (0.53, "#ffe17f"), (1, "#fff8ba")])
    svg.rect(922, 221, 60, 97, "#ff7320")
    svg.rect(*DOOR, url("sunrise"))
    svg.clip("gate", "M925 224H979V316H925Z")
    svg.dot(951, 264, 15, "#fffdda")
    for i in range(4):
        r = [(x, 283 + 9 * i + 4 * sin(x / 9 + i) + rng.random() * 3) for x in range(920, 985, 2)]
        svg.poly(
            r + [(988, 320), (915, 322)], ["#ffb034", "#ff8618", "#ff5818", "#c92910"][i], 0.72
        )
    for i in range(3):
        svg.line([(925, 246 + 4 * i), (944 + 6 * i, 246 + 4 * i)], "#fffabc", 1, 0.64)
    svg.end()
    svg.fill("M979 224L1018 205V332L979 316Z", "#190f17")
    svg.line("M979 224L1018 205V332L979 316M1011 218V320", "#ff5918", 1.8, 0.91)
    svg.line("M1006 273l-6 -1", "#fa7126", 2.8)
    svg.line("M925 316V224H979V316Z", "#fff2a9", 1.4)
    svg.line("M925 316L745 355M979 316L754 402", "#ffdd68", 1.06, 0.75)
    svg.dot(945, 308, 46, gold, 0.95)
    svg.oval(901, 327, 147, 20, gold, 0.65)
    traveler(svg, 851, 337, 1.013)
    for i in range(388):
        x = rng.uniform(570, 1089)
        y = rng.uniform(112, 414)
        if abs(258 - y) < (990 - x) * 0.34 + 55:
            svg.dot(x, y, rng.uniform(0.2, 1.35), "#ffdd8a", rng.uniform(0.1, 0.9))
    svg.flecks(rng, (0, 0, WIDTH, HEIGHT), 340, "#ffe491", 0.31, 1.13, 0.44)
    svg.grain(0.095, 236, 1.25)
    briefcase(svg, rows)


def main():
    rows = (ROOT / "portrait.txt").read_text(encoding="utf-8").splitlines()
    if not any(row.strip() for row in rows):
        raise ValueError("Empty portrait")
    light = SVG("Exit 0 — A block cursor with a doorknob")
    dark = SVG("Exit 0 — The shadow is still logged in")
    terminal(light, rows)
    night(dark, rows)

    scenes = ROOT / "scenes"
    scenes.mkdir(exist_ok=True)
    for mode, drawing in [("light", light), ("dark", dark)]:
        data = drawing.render()
        ElementTree.fromstring(data)
        path = scenes / f"exit-0-{mode}.svg"
        path.write_text(data, encoding="utf-8")
        print(f"{path.name} ({path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
