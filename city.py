"""Draw the isometric ./build-city banner as a self-contained SVG fragment."""

from collections import defaultdict
from html import escape
from math import sqrt
from random import Random

# Each row of the title is a five-bit bitmap.
GLYPHS = {
    "S": [15, 16, 16, 14, 1, 1, 30], "U": [17, 17, 17, 17, 17, 17, 14],
    "J": [7, 2, 2, 2, 2, 18, 12], "A": [14, 17, 17, 31, 17, 17, 17],
    "Y": [17, 17, 10, 4, 4, 4, 4], "N": [17, 25, 25, 21, 19, 19, 17],
    "I": [31, 4, 4, 4, 4, 4, 31], "M": [17, 27, 21, 21, 17, 17, 17],
    "E": [31, 16, 16, 30, 16, 16, 31], "T": [31, 4, 4, 4, 4, 4, 4],
    "H": [17, 17, 17, 31, 17, 17, 17],
}


def word(value, y, color, shadow):
    pixels = "".join(
        f"M{37 + (6 * i + k) * 8} {y + j * 8}h8.1v8.1h-8.1Z"
        for i, letter in enumerate(value)
        for j, row in enumerate(GLYPHS[letter])
        for k in range(5) if row & (16 >> k)
    )
    return (f'<path transform="translate(0 4)" fill="{shadow}" d="{pixels}"/>'
            f'<path fill="{color}" d="{pixels}"/>')


def sky(day):
    rng = Random(982)
    sky_colors = ("#83c7e8", "#ffb89f", "#ffe1a6", "#faa284") if day else (
        "#0d1029", "#352d73", "#b35a94", "#ffc598")
    fog = "#fff3da" if day else "#0d0e24"
    layers = ("#da9085", "#a47787", "#685e87") if day else ("#6a427c", "#3d346c", "#1c1e44")
    parts = [f"""<defs>
  <linearGradient id="sky" x2="0" y2="1">
    <stop stop-color="{sky_colors[0]}"/><stop offset=".38" stop-color="{sky_colors[1]}"/>
    <stop offset=".68" stop-color="{sky_colors[2]}"/><stop offset="1" stop-color="{sky_colors[3]}"/>
  </linearGradient>
  <linearGradient id="haze">
    <stop stop-color="{fog}"/><stop offset=".31" stop-color="{fog}" stop-opacity=".96"/>
    <stop offset=".63" stop-color="{fog}" stop-opacity="0"/>
  </linearGradient>
</defs>
<path fill="url(#sky)" d="M0 0H920V414H0Z"/>"""]
    if not day:
        stars = []
        for _ in range(105):
            x, y = rng.randrange(920), rng.randrange(226)
            stars.append(f"M{x} {y}h2v2h-2Z" if rng.random() < .93 else f"M{x} {y}h8m-4 -4v8")
        parts.append(f'<path fill="#e8dfff" stroke="#e8dfff" opacity=".55" d="{"".join(stars)}"/>')

    # The horizon cuts pixel-wide strips out of the lower half of the disc.
    y = 158 if day else 132
    disc = []
    for i in range(-15, 15):
        w = round(sqrt(225 - (i + .5) ** 2)) * 4
        disc.append(f"M{769-w} {y+i*4}h{2*w}v{3 if i > 5 else 4.3}h{-2*w}Z")
    parts += [
        f'<circle cx="769" cy="{y}" r="104" fill="#fff1b2" opacity=".06"/>',
        f'<circle cx="769" cy="{y}" r="81" fill="#fff1b2" opacity=".09"/>',
        f'<path fill="{"#fffee3" if day else "#ffdfbb"}" d="{"".join(disc)}"/>',
    ]
    for _ in range(26):
        x, y = rng.randrange(390, 940), rng.randrange(96, 256)
        parts.append(f'<path fill="{"#fff3cb" if day else "#ffa1c0"}" opacity=".23" '
                     f'd="M{x} {y}h{rng.randrange(26, 125)}v{rng.randrange(3, 8)}H{x}Z"/>')
    for layer, color in enumerate(layers):
        blocks, windows = [], []
        x = 277
        while x < 920:
            w, y = rng.randrange(11, 39), 202 + 40 * layer + rng.randrange(88)
            blocks.append(f"M{x} 414V{y}h{w}V414Z")
            if rng.random() < .45:
                blocks.append(f"M{x+w//4} {y}v-10h{w//2}v10Z")
            for _ in range(6):
                windows.append(f"M{x+rng.randrange(w-3)} {y+rng.randrange(5, 60)}h2v2h-2Z")
            x += w - 1
        parts.append(f'<path fill="{color}" d="{"".join(blocks)}"/>')
        parts.append(f'<path fill="#ffcaa6" opacity=".4" d="{"".join(windows)}"/>')
    parts.append('<path fill="url(#haze)" d="M0 0H920V414H0Z"/>')
    return "\n".join(parts)


def block(width, depth, height, colors):
    """A prism, drawn about the center of its roof."""
    w, d, h = width, depth, height
    return (
        f'<path fill="{colors[0]}" d="M{-w} 0L0 {d}v{h}l{-w} {-d}Z"/>'
        f'<path fill="{colors[1]}" d="M0 {d}L{w} 0v{h}l{-w} {d}Z"/>'
        f'<path fill="{colors[2]}" d="M{-w} 0L0 {-d} {w} 0 0 {d}Z"/>'
    )


# Names on the first three rooftops stay legible even as the neighborhood grows.
# Later additions occupy vacant lots instead of moving the existing buildings.
LANDMARKS = [(-2, -2), (-2, 1), (2, -2)]
LOTS = LANDMARKS + [(1, 1), (1, -2), (-1, 2), (2, 2), (-3, 2), (2, -3),
                    (3, 1), (1, 3), (-2, -1), (-1, -3), (3, -1), (-1, 3)]
HEIGHTS = [90, 72, 74, 48, 44, 40]
PINS = [(609, 11, "#b8f5ff"), (455, 81, "#ffeeae"), (856, 99, "#ffa9cd")]
ACCENTS = ["#7ff7e5", "#ffce85", "#ff89bc", "#bda2ff", "#80ddff", "#ff928c"]

# Miniature signs on the project towers, in the plane of the left facade.
SIGNS = {
    "NIM-AI": "M1 9h3V3l6 6V3h3",
    "sift": "M10 8l4 4M10 5a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    "Voxelle": "M1 5v3m3-6v9m3-11v13m3-10v7m3-5v3",
    "crdt": "M2 1v10m10-10v3c0 4-10 0-10 6M0 3l2-2 2 2m6 0 2-2 2 2",
    "Spike": "M0 6h3l2-5 3 10 2-5h4",
    "WASI": "M1 3l6-3 6 3v6l-6 3-6-3ZM1 3l6 3 6-3M7 6v6",
}


def tower(rng, day, height, accent, name):
    roof = rng.choice(["#ffbf99", "#efafa7", "#92bcd2"] if day else
                      ["#7b82cb", "#6569a9", "#5952a9"])
    wall = rng.choice(["#8477a3", "#716d9d", "#927c9c"] if day else
                      ["#354782", "#474486", "#364880"])
    palette = wall, "#524e77" if day else "#151a41", roof
    parts = [f'<g transform="translate(0 {-height-5})">', block(29, 13, height, palette)]
    # Batch the tiny panes on each facade by lighting circuit.
    for side in [-1, 1]:
        panes = defaultdict(list)
        for row in range(5, height - 3, 8):
            for col in range(3, 29, 6):
                if name and side == -1 and row < 21 and 3 < col < 24:
                    continue
                circuit = rng.choices(["dim", "on", "lit-a", "lit-b", "off"], [42, 24, 8, 7, 19])[0]
                panes[circuit].append(f"M{col} {row}h3.5v3.5h-3.5Z")
        parts.append(f'<g transform="matrix({side} -.45 0 1 0 13)" fill="{accent}">')
        for circuit, paths in panes.items():
            if circuit != "off":
                parts.append(f'<path class="{circuit}" d="{"".join(paths)}"/>')
        parts.append("</g>")
    if name:
        sign = SIGNS.get(name, "M2 6h10M7 1v10")
        parts += [
            f'<path d="M-29 2L0 15 29 2" fill="none" stroke="{accent}" stroke-width="2"/>',
            f'<g transform="matrix(1 .45 0 1 -21 8)"><rect x="-2" y="-2" width="18" height="16" fill="#191e42"/>'
            f'<path d="{sign}" fill="none" stroke="{accent}" stroke-width="1.6"/></g>',
        ]
    parts += ['<g transform="translate(0 -5)">', block(18, 8, 5, palette), '</g>']
    if height > 52:
        parts += ['<path d="M0 -5V-27" stroke="#c3c8ed" stroke-width="2"/>',
                  '<circle cy="-27" r="5" fill="#ff5464" class="beacon"/>',
                  '<circle cy="-27" r="2" fill="#fff4d7"/>']
    parts.append("</g>")
    return "".join(parts)


def pin(x, y, label, index):
    cx, cy, color = PINS[index]
    width = max(60, 10 * len(label) + 24)
    cx = min(cx, 908 - width / 2)
    return (f'<path d="M{x} {y}V{cy+15}H{cx}" stroke="#362652" stroke-width="3" fill="none"/>'
            f'<path d="M{x} {y}V{cy+15}H{cx}" stroke="{color}" stroke-width="1.5" fill="none"/>'
            f'<rect x="{cx-width/2}" y="{cy}" width="{width}" height="30" rx="4" fill="#111733" '
            f'stroke="{color}"/><text x="{cx}" y="{cy+21}" text-anchor="middle" fill="{color}" '
            f'font-weight="bold" font-size="17">{escape(label)}</text>')


# A pair of two-way roads. Reuse the same traffic across clipped tiles so cars
# actually drive behind buildings as they cross the map.
TRAFFIC = """
<defs>
  <clipPath id="lot"><path d="M-42 0L0 -19 42 0 0 19Z"/></clipPath>
  <g id="car">
    <path fill="#101226" d="M-8 0l5 -3 11 5v3l-5 2-11 -4Z"/>
    <path fill="currentColor" d="M-8 -2l5 -3 11 5-5 3-11 -5Z"/>
    <path fill="#495277" d="M-4 -2l3 -2 6 3-3 2Z"/>
    <path fill="#fffbc9" d="M3 3l5 -3v2L3 5Z"/><path fill="#ff816f" d="M-8 -2l2 1v2l-2 -1Z"/>
  </g>
  <g id="traffic">
    <path d="M-147 -66.5L147 66.5" stroke="#efae88" stroke-width="1.7" stroke-dasharray="6 6"/>
    <g transform="translate(-7 3)">
      <g class="out"><use href="#car" color="#ff9c72"/></g>
      <g class="out late"><use href="#car" color="#b8ffff"/></g>
    </g>
    <g transform="rotate(180) translate(-7 3)">
      <g class="back"><use href="#car" color="#b497ff"/></g>
      <g class="back late"><use href="#car" color="#ffdb72"/></g>
    </g>
  </g>
  <g id="park">
    <path fill="#316b77" d="M-33 0L0 -15 33 0 0 15Z"/>
    <g id="tree">
      <path fill="#57466e" d="M-1 0v-12h3V0Z"/>
      <path fill="#218a92" d="M-6 -6v-13H6v13Z"/>
      <path fill="#7ddcca" d="M-4 -13v-10h8v10Z"/>
    </g>
    <use href="#tree" x="-15" y="2"/><use href="#tree" x="14" y="5"/>
  </g>
</defs>"""

MOTION = """
  .dim { opacity: .17 }
  .lit-a, .lit-b { opacity: .8 }
  .out { transform: translate(-42px, -19px) }
  .back { transform: translate(84px, 38px) }
  .late { transform: translate(126px, 57px) }
  @media (prefers-reduced-motion: no-preference) {
    .beacon { animation: blink 2.4s ease-in-out infinite alternate }
    .lit-a { animation: glow 7s ease-in-out infinite alternate }
    .lit-b { animation: glow 11s -8s ease-in-out infinite alternate-reverse }
    .out, .back { animation: drive 12s linear infinite; animation-delay: var(--phase) }
    .late { animation-delay: calc(var(--phase) - 6s) }
    .cursor { animation: blink 1s steps(2) infinite alternate }
    /* Embedded images may not inherit the page's motion preference.
       Pass the playback state through to the instanced cars, too. */
    #still:target ~ g { --playback: paused }
    .out, .back, .cursor, .beacon, .lit-a, .lit-b { animation-play-state: var(--playback, running) }
  }
  @keyframes drive {
    from { transform: translate(-168px,-76px) }
    to { transform: translate(168px,76px) }
  }
  @keyframes glow { 0%, 24% {opacity: .1} 55%, 100% {opacity: 1} }
  @keyframes blink { from {opacity: .08} to {opacity: 1} }
"""


def city(day, names):
    if len(names) > len(LOTS):
        raise ValueError("Add new building sites to LOTS before featuring more projects")
    base = ("#846494", "#494675", "#5b6085") if day else ("#3c3d74", "#1d2551", "#252d56")
    road = "#434c71" if day else "#182342"
    sites = {lot: i for i, lot in enumerate(LOTS[:len(names)])}
    parts = [TRAFFIC, '<defs><g id="base">', block(42, 19, 17, base), '</g></defs>']
    labels = []
    # The road axes run from back to front. Draw each tile after both its rear neighbors.
    for u in range(-3, 4):
        for v in range(-3, 4):
            x, y = 622 + (u - v) * 42, 259 + (u + v) * 19
            parts.append(f'<g transform="translate({x} {y})"><use href="#base"/>')
            rng = Random(f"block {u} {v}")
            if u == 0 or v == 0:
                parts.append(f'<g clip-path="url(#lot)"><rect x="-42" y="-19" width="84" height="38" fill="{road}"/>')
                # Alternate crossings every three seconds.
                for axis, direction, phase in [(v, 1, -4.5), (u, -1, -1.5)]:
                    if axis == 0:
                        parts.append(f'<use href="#traffic" style="--phase:{phase}s" '
                                     f'transform="translate({622-x} {259-y}) scale({direction} 1)"/>')
                parts.append('</g>')
            elif (u, v) in sites:
                index = sites[u, v]
                name = names[index]
                height = HEIGHTS[index] if index < len(HEIGHTS) else rng.randrange(34, 49)
                accent = ACCENTS[index % len(ACCENTS)]
                parts.append(f'<g class="project"><title>{escape(name)}</title>')
                parts.append(tower(rng, day, height, accent, name))
                parts.append('</g>')
                if index < len(PINS):
                    labels.append(pin(x, y - height - 32, name, index))
            elif (u, v) == (3, 3):
                # A tiny gamepad in the plaza at the tip of the map.
                parts.append('<path fill="#906eb9" d="M-31 0L0 -14 31 0 0 14Z"/>'
                             '<path fill="#161934" d="M-12 -7H12V-4H15V7H9V4H-9V7H-15V-4H-12Z"/>'
                             '<path stroke="#eee6ff" stroke-width="2" d="M-11 -1h7m-3.5 -3.5v7"/>'
                             '<circle cx="6" r="1.7" fill="#7ff7e5"/><circle cx="10" cy="-3" r="1.7" fill="#ff89bc"/>')
            elif (u, v) in LOTS or (max(u, v) == 3 and rng.random() < .35):
                parts.append('<use href="#park"/>')
            else:
                parts.append(tower(rng, day, rng.choice([12, 20, 28, 36]), rng.choice(ACCENTS), None))
            parts.append('</g>')
    return "\n".join(parts + labels)


def banner(day, names):
    fg, soft, accent = ("#342746", "#6e4160", "#00624d") if day else ("#fff4e9", "#d5cffd", "#76ead4")
    shadow = "#e8b083" if day else "#684380"
    return f"""
<defs><clipPath id="banner"><rect width="920" height="414" rx="14"/></clipPath></defs>
<g clip-path="url(#banner)">
{sky(day)}
{city(day, names)}
<g fill="{fg}">
  <text x="37" y="55" font-size="21"><tspan fill="{accent}">➜ ~ </tspan>./build-city</text>
  {word("SUJAYA", 95, "#392d64" if day else "#f6eaff", shadow)}
  {word("NIMNETH", 168, "#ae4028" if day else "#ffbc94", shadow)}
  <text x="38" y="277" font-size="25" font-weight="bold">Software engineer</text>
  <text x="38" y="309" font-size="19" fill="{soft}">Local AI / Rust / Web</text>
  <text x="38" y="373" font-size="18" fill="{soft}"><tspan fill="{accent}">✓</tspan> All districts online</text>
</g>
</g>"""
