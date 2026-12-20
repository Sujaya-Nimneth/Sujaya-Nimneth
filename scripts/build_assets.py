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
    """The original terminal is hidden in the traveler’s briefcase in both scenes."""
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


def last_train(svg, rows):
    rng = Random(3983)
    ink = "#102934"
    milk = "#fff5da"
    fire = "#f7421d"
    svg.rect(0, 0, 1200, 560, "#abe1e5")
    for x, y in [(5, 34), (70, 55), (308, 68), (865, 68), (906, 40), (980, 57), (1150, 40)]:
        svg.oval(x, y, 65, 31, "#fff6dd")
    for x in [89, 1090]:
        svg.rect(x, 0, 8, 100, ink)
        svg.line(f"M{x - 70} 55h156m-143 0l59 -39 62 39", ink, 4)
    svg.line("M0 7Q541 94 1200 -18M0 2L1200 38M534 87L683 25L590 -2M533 89L674 26L585 0", ink, 2)
    svg.line("M524 70H790M380 74V60H490V79M507 75V60H526V75M829 75V62H893V75", ink, 5)
    svg.rect(0, 78, 1200, 355, ink)
    svg.rect(
        0,
        71,
        1200,
        45,
        svg.grad("roof", [(0, "#fffdeb"), (0.14, "#d5d8c7"), (0.8, "#637372"), (1, ink)]),
    )
    for i in range(0, 1200, 100):
        svg.line(f"M{i} 72l-9 38", "#4c5f61", 1.5, 0.6)
    svg.rect(
        0,
        104,
        1200,
        296,
        svg.grad("paint", [(0, "#afac96"), (0.04, "#fff8df"), (0.63, "#f1dfbc"), (1, "#c9ad82")]),
    )
    svg.rect(0, 283, 1200, 114, svg.grad("lower", [(0, "#0a7974"), (1, "#063f4a")]))
    svg.rect(0, 264, 1200, 13, fire)
    svg.rect(0, 398, 1200, 9, "#192229")
    svg.rect(0, 407, 1200, 2, "#50645d")
    for x in [-74, 63, 534, 671, 1038, 1175]:
        svg.rect(x, 139, 116, 110, "#fffceb", 1, 14)
        svg.rect(x, 137, 116, 110, ink, 1, 14)
        svg.rect(
            x + 5,
            142,
            106,
            100,
            svg.grad("window" + str(x), [(0, "#163748"), (1, "#628b8d")]),
            1,
            10,
        )
        svg.rect(x + 19, 165, 68, 59, "#c4ebe2", 0.55, 6)
        svg.fill(f"M{x + 19} 216l20 -21 17 11 15 -18 16 7v29h-68Z", "#51747c")
        for u in (x + 10, x + 65):
            svg.rect(u, 210, 41, 32, ink, 1, 6)
        svg.poly([(x + 49, 142), (x + 73, 142), (x + 25, 242), (x + 9, 242)], milk, 0.15)
        svg.rect(x + 1, 175, 112, 5, ink)
        svg.rect(x + 3, 175, 110, 1, "#c3c6b9")
        for i in range(5):
            svg.rect(x + 23, 319 + i * 6, 70, 2.5, ink, 0.62)
    for x in (53, 190, 523, 659, 798, 1025, 1164):
        svg.line(f"M{x} 109v286", ink, 0.31, 0.7)
        for y in range(126, 399, 30):
            svg.dot(x - 4, y, 1.35, ink, 0.37)

    # Reverse the ink below the stripe to keep the portrait visible on the teal paint.
    svg.clip("car", "M180 105H532V397H180Z")
    for i, col in [(0, ink), (1, milk)]:
        svg.clip(f"vinyl{i}", ["M180 105H532V283H180Z", "M180 283H532V397H180Z"][i])
        svg.portrait(rows, 355, 112, 4.12, 4.57, col, 0.61)
        svg.end()
    svg.end()
    svg.rect(0, 104, 1200, 5, ink)
    svg.rect(0, 110, 1200, 1.3, milk)
    svg.rect(807, 114, 209, 284, ink, 1, 7)
    svg.rect(812, 120, 199, 277, "#293b41", 1, 4)

    # Bright landscape on the far side of the carriage.
    svg.rect(
        828,
        134,
        166,
        237,
        svg.grad("horizon", [(0, "#ec5430"), (0.43, "#ffaf47"), (0.8, "#ffed98"), (1, "#ffc34c")]),
    )
    svg.dot(924, 225, 40, "#fffccf")
    svg.clip("exit", "M828 134H994V372H828Z")
    for k, col in enumerate(["#ffa134", "#fc6b22", "#e64219", "#9e2e21", "#531e25"]):
        svg.poly(
            [
                (x, 265 + k * 23 + sin(x / 25 + k * 2) * 13 + sin(x / 7) * 3 + rng.random() * 3)
                for x in range(820, 1000, 2)
            ]
            + [(1000, 377), (820, 377)],
            col,
        )
    for i in range(14):
        x = rng.randrange(836, 995)
        y = rng.randrange(164, 283)
        svg.line([(x, y), (x + rng.randrange(10, 68), y)], milk, 0.8, 0.65)
    svg.end()
    for x in (824, 996):
        svg.line(f"M{x} 171v150", "#fff9bd", 3)
    svg.rect(810, 372, 205, 19, ink)
    svg.rect(810, 377, 205, 3, "#ffb557")
    svg.rect(810, 388, 205, 3, "#967d60")
    svg.rect(829, 78, 164, 32, ink, 1, 3)
    svg.text(847, 101, "00  EXIT", 21, "#ffbd57", 700)
    svg.fill("M964 93h12v-5l8 7-8 7v-5h-12Z", "#ffaf41")
    for x in [799, 1020]:
        svg.dot(x, 95, 6, ink)
        svg.dot(x, 95, 3, fire)
    svg.text(71, 377, "S N   3012", 14, milk, 600)

    # Platform tiles and the long shadow cast by the open door.
    for x in range(12, 1200, 39):
        svg.rect(x, 415, 33, 20, "#3e4948")
    svg.rect(0, 425, 1200, 135, "#e4cda4")
    svg.rect(0, 427, 1200, 7, "#ffe9b5")
    svg.rect(0, 437, 1200, 10, "#ee9424")
    for x in range(0, 1200, 17):
        for y in (440, 444):
            svg.oval(x, y, 3.5, 1.2, "#ffe895")
    for x in range(-200, 1400, 149):
        svg.line([(x, 425), (x + (x - 600) * 0.57, 560)], ink, 1, 0.36)
    svg.line("M0 474H1200M0 534H1200", ink, 1, 0.4)
    svg.fill("M810 395L1011 395L813 560H134Z", "#fff3be", 0.48)
    svg.fill("M837 457L861 457L621 560H537Z", ink, 0.71)
    svg.line("M849 457L729 512", ink, 3, 0.62)
    svg.oval(850, 457, 39, 3, ink, 0.5)
    # Position the traveler and the miniature terminal together, anchored at his feet.
    svg.at("translate(850 457) scale(1.69 1.69) translate(-851 -337)")
    traveler(svg, 851, 337, 1.013)
    briefcase(svg, rows)
    svg.end()
    # Shadows across the carriage and platform.
    svg.fill("M0 0H210L37 425L0 437ZM1200 0H1156L1078 425L1200 500Z", ink, 0.22)
    svg.fill("M0 560V529L253 560ZM1200 560V479L828 560Z", ink, 0.25)
    svg.grain(0.088, 194, 1.2)


def main():
    rows = (ROOT / "portrait.txt").read_text(encoding="utf-8").splitlines()
    if not any(row.strip() for row in rows):
        raise ValueError("Empty portrait")
    light = SVG("Last Train · The platform is empty except for one passenger")
    dark = SVG("Exit 0 — The shadow is still logged in")
    last_train(light, rows)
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
