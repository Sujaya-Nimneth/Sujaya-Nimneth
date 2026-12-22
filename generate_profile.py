#!/usr/bin/env python3
"""Generate dark.svg, light.svg, and sync the clickable project links in README.md.

Run:
    python3 generate_profile.py
"""

from __future__ import annotations

import re
from html import escape
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent
PORTRAIT_PATH = ROOT / "portrait.txt"
README_PATH = ROOT / "README.md"

# ---------------------------------------------------------------------------
# PROFILE DATA (single source of truth)
# ---------------------------------------------------------------------------
WINDOW_TITLE = "sujaya@nimneth — zsh"
LOCATION_TAG = "colombo · UTC+5:30"
NAME_HEADER = "sujaya nimneth"
HANDLE_TAG = "@Sujaya-Nimneth"

BIO = [
    ("Role", "Software Engineer · AI/ML, Systems & Full-Stack", "val"),
    ("Focus", "Local LLMs · Compilers · Real-Time Data · IoT", "acc"),
    ("Stack", "Rust · Python · TypeScript · Go · Dart · Kotlin", "val"),
    ("Edu", "BSc (Hons) CS · IIT / Univ. of Westminster", "mut"),
]

# (display_name, terminal_summary, url)
PROJECTS = [
    (
        "NIM-AI",
        "Fine-tuned 30B MoE & 7B local coding LLMs",
        "https://huggingface.co/NIM-AI/NIM-3-Coder-30B",
    ),
    (
        "rv32-wasm",
        "RISC-V ELF → WebAssembly AOT recompiler",
        "https://github.com/Sujaya-Nimneth/RISC-V-RV32IMF-to-WebAssembly-Static-Recompiler",
    ),
    (
        "skystream",
        "Live ADS-B aircraft pipeline to ClickHouse",
        "https://github.com/Sujaya-Nimneth/skystream",
    ),
    (
        "Oil-Burn",
        "Satellite fire & oil facility telemetry",
        "https://github.com/Sujaya-Nimneth/Oil-Burn-Tracker",
    ),
    (
        "VectorTrace",
        "Multi-pathogen outbreak nowcasting engine",
        "https://github.com/Sujaya-Nimneth/VectorTrace-Multi-Disease-Surveillance",
    ),
    (
        "SPIKE",
        "BLE smart-ring telemetry & stress analyzer",
        "https://github.com/Sujaya-Nimneth/SPIKE",
    ),
]

INTERESTS = "Optimizing cities, surviving dystopian worlds, building from scratch."
FOOTER_STATUS = "open to AI/ML, Systems & Full-Stack opportunities"

# ---------------------------------------------------------------------------
# THEMES (Dark: GitHub-native obsidian | Light: Warm editorial paper terminal)
# ---------------------------------------------------------------------------
THEMES = {
    "dark": {
        "bg": "#0d1117",
        "panel": "#161b22",
        "border": "#30363d",
        "rule": "#21262d",
        "text": "#e6edf3",
        "subtext": "#c9d1d9",
        "muted": "#8b949e",
        "tree": "#484f58",
        "key": "#3fb950",
        "acc": "#58a6ff",
        "proj": "#e3b341",
        "art_lo": "#6e56a8",
        "art_mid": "#a371f7",
        "art_hi": "#d8b4fe",
        "dot1": "#ff5f56",
        "dot2": "#ffbd2e",
        "dot3": "#27c93f",
        "swatches": [
            "#30363d",
            "#ff7b72",
            "#3fb950",
            "#e3b341",
            "#58a6ff",
            "#bc8cff",
            "#39c5cf",
            "#e6edf3",
        ],
    },
    "light": {
        "bg": "#fbfaf4",
        "panel": "#f2eee3",
        "border": "#dcd4c3",
        "rule": "#e6dfd0",
        "text": "#181715",
        "subtext": "#2e2c28",
        "muted": "#6f695f",
        "tree": "#b5ad9e",
        "key": "#1a7f37",
        "acc": "#0f5cc0",
        "proj": "#c84b18",
        "art_lo": "#9e9587",
        "art_mid": "#4c463d",
        "art_hi": "#151417",
        "dot1": "#ff5f56",
        "dot2": "#ffbd2e",
        "dot3": "#27c93f",
        "swatches": [
            "#151417",
            "#c84b18",
            "#1a7f37",
            "#b07d12",
            "#0f5cc0",
            "#7a4cc2",
            "#137a7f",
            "#8c8477",
        ],
    },
}

# ---------------------------------------------------------------------------
# GEOMETRY
# ---------------------------------------------------------------------------
W, H = 980, 560
TITLEBAR_H = 38
FOOTER_H = 38

ART_X = 28
ART_Y = 82
ART_CW = 4.05  # locked horizontal cell width via textLength
ART_LH = 6.58  # 65 rows -> ~421px tall, spans y=82..503 (balanced padding top & bottom)

INFO_X = 396
VAL_X = INFO_X + 68
PROJ_NAME_X = INFO_X + 26
PROJ_DESC_X = INFO_X + 148

# Character density tiers matching photo_to_ascii.py RAMP = "@%#*+=-:. "
HI_CHARS = set("@%#")
MID_CHARS = set("*+")


def char_tier(ch: str) -> str:
    if ch in HI_CHARS:
        return "ah"
    if ch in MID_CHARS:
        return "am"
    return "al"


def render_portrait_line(line: str, y: float, delay: float) -> str:
    """Render one ASCII portrait row with 3-tier luminance shading and locked width."""
    trimmed = line.rstrip()
    if not trimmed:
        return ""

    # Group consecutive characters by shading tier while preserving spaces
    runs: list[tuple[str, str]] = []
    cur_cls = ""
    buf: list[str] = []
    for ch in trimmed:
        cls = cur_cls if ch == " " and cur_cls else char_tier(ch)
        if cls != cur_cls:
            if buf:
                runs.append((cur_cls, "".join(buf)))
            cur_cls = cls
            buf = [ch]
        else:
            buf.append(ch)
    if buf:
        runs.append((cur_cls, "".join(buf)))

    tspans = "".join(f'<tspan class="{cls}">{escape(text)}</tspan>' for cls, text in runs)
    tl = len(trimmed) * ART_CW
    return (
        f'<text x="{ART_X}" y="{y:.1f}" class="art artline" xml:space="preserve" '
        f'textLength="{tl:.1f}" lengthAdjust="spacingAndGlyphs" '
        f'style="animation-delay:{delay:.2f}s">{tspans}</text>'
    )


def render_svg(mode: str, c: dict, art_lines: list[str]) -> str:
    font = "ui-monospace, SFMono-Regular, 'JetBrains Mono', 'Cascadia Code', Menlo, Consolas, monospace"
    footer_y = H - FOOTER_H

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" font-family="{font}">',
        f"<title>Sujaya Nimneth — {mode} terminal profile</title>",
        "<defs>",
        f'  <clipPath id="win"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12"/></clipPath>',
        "</defs>",
        "<style>",
        f"  .art {{ font-size: 6.4px; white-space: pre; }}",
        f"  .al  {{ fill: {c['art_lo']}; }}",
        f"  .am  {{ fill: {c['art_mid']}; }}",
        f"  .ah  {{ fill: {c['art_hi']}; font-weight: 700; }}",
        f"  .hdr {{ fill: {c['acc']}; font-size: 17px; font-weight: 700; letter-spacing: 0.2px; }}",
        f"  .tag {{ fill: {c['muted']}; font-size: 11.5px; }}",
        f"  .cmd {{ fill: {c['text']}; font-size: 13px; font-weight: 500; }}",
        f"  .key {{ fill: {c['key']}; font-size: 13px; font-weight: 700; }}",
        f"  .val {{ fill: {c['subtext']}; font-size: 13px; }}",
        f"  .acc {{ fill: {c['acc']}; font-size: 13px; font-weight: 500; }}",
        f"  .mut {{ fill: {c['muted']}; font-size: 12.5px; }}",
        f"  .dir {{ fill: {c['proj']}; font-size: 13px; font-weight: 700; }}",
        f"  .tre {{ fill: {c['tree']}; font-size: 13px; }}",
        f"  .ttl {{ fill: {c['muted']}; font-size: 12px; font-weight: 500; }}",
        f"  .loc {{ fill: {c['muted']}; font-size: 11px; opacity: 0.85; }}",
        "  .row     { opacity: 1; animation: fade .32s ease backwards; }",
        "  .artline { opacity: 1; animation: fade .26s ease backwards; }",
        "  @keyframes fade { from { opacity: 0; transform: translateY(3px); } to { opacity: 1; transform: translateY(0); } }",
        f"  .cur {{ fill: {c['key']}; animation: blink 1.05s steps(1) infinite; }}",
        "  @keyframes blink { 50% { opacity: 0; } }",
        "  @media (prefers-reduced-motion: reduce) {",
        "    .row, .artline, .cur { animation: none !important; opacity: 1 !important; }",
        "  }",
        "</style>",
        # Window background & chrome
        f'<g clip-path="url(#win)">',
        f'  <rect x="0" y="0" width="{W}" height="{H}" fill="{c["bg"]}"/>',
        f'  <rect x="0" y="0" width="{W}" height="{TITLEBAR_H}" fill="{c["panel"]}"/>',
        f'  <line x1="0" y1="{TITLEBAR_H}" x2="{W}" y2="{TITLEBAR_H}" stroke="{c["border"]}"/>',
        f'  <rect x="0" y="{footer_y}" width="{W}" height="{FOOTER_H}" fill="{c["panel"]}"/>',
        f'  <line x1="0" y1="{footer_y}" x2="{W}" y2="{footer_y}" stroke="{c["border"]}"/>',
        "</g>",
        f'<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="none" stroke="{c["border"]}" stroke-width="1.25"/>',
    ]

    # Traffic lights + titlebar labels
    for i, dot in enumerate(("dot1", "dot2", "dot3")):
        parts.append(f'<circle cx="{24 + i * 19}" cy="{TITLEBAR_H / 2:.0f}" r="5.5" fill="{c[dot]}"/>')
    parts.append(
        f'<text x="{W / 2:.0f}" y="23" class="ttl" text-anchor="middle">{escape(WINDOW_TITLE)}</text>'
    )
    parts.append(
        f'<text x="{W - 24}" y="23" class="loc" text-anchor="end">{escape(LOCATION_TAG)}</text>'
    )

    # Top prompt
    parts.append(
        f'<text x="{ART_X}" y="64" class="row" style="animation-delay:0.04s">'
        f'<tspan class="key">➜</tspan>'
        f'<tspan class="acc" dx="8">~</tspan>'
        f'<tspan class="cmd" dx="8">neofetch --profile</tspan></text>'
    )

    # Depth-shaded ASCII portrait
    for i, line in enumerate(art_lines):
        if not line.strip():
            continue
        rendered = render_portrait_line(line, ART_Y + i * ART_LH, 0.08 + i * 0.008)
        if rendered:
            parts.append(rendered)

    # Right column: Identity header + rule
    y = 96.0
    delay = 0.22
    parts.append(
        f'<text x="{INFO_X}" y="{y:.1f}" class="hdr row" style="animation-delay:{delay:.2f}s">'
        f"{escape(NAME_HEADER)}</text>"
    )
    parts.append(
        f'<text x="{W - 34}" y="{y:.1f}" class="tag row" text-anchor="end" '
        f'style="animation-delay:{delay:.2f}s">{escape(HANDLE_TAG)}</text>'
    )
    y += 13
    parts.append(
        f'<line x1="{INFO_X}" y1="{y:.1f}" x2="{W - 34}" y2="{y:.1f}" '
        f'stroke="{c["rule"]}" stroke-width="1.2" class="row" style="animation-delay:{delay + 0.03:.2f}s"/>'
    )

    # Bio key-value block
    y += 26
    delay += 0.07
    for label, value, cls in BIO:
        d = f'style="animation-delay:{delay:.2f}s"'
        parts.append(f'<text x="{INFO_X}" y="{y:.1f}" class="key row" {d}>{escape(label)}</text>')
        parts.append(f'<text x="{VAL_X}" y="{y:.1f}" class="{cls} row" {d}>{escape(value)}</text>')
        y += 23
        delay += 0.05

    # Projects tree with seamless SVG guide lines
    y += 20
    parts.append(
        f'<text x="{INFO_X}" y="{y:.1f}" class="row" style="animation-delay:{delay:.2f}s">'
        f'<tspan class="key">➜</tspan>'
        f'<tspan class="acc" dx="7">~</tspan>'
        f'<tspan class="cmd" dx="7">tree -L 1 ~/projects</tspan></text>'
    )
    tree_top = y + 9
    y += 27
    delay += 0.06
    proj_step = 24.0
    stem_x = INFO_X + 6
    last_y = y + (len(PROJECTS) - 1) * proj_step - 4.5

    parts.append(
        f'<line x1="{stem_x}" y1="{tree_top:.1f}" x2="{stem_x}" y2="{last_y:.1f}" '
        f'stroke="{c["tree"]}" stroke-width="1.25" stroke-linecap="round" '
        f'class="row" style="animation-delay:{delay:.2f}s"/>'
    )

    for name, summary, _url in PROJECTS:
        d = f'style="animation-delay:{delay:.2f}s"'
        branch_y = y - 4.5
        parts.append(
            f'<line x1="{stem_x}" y1="{branch_y:.1f}" x2="{INFO_X + 18}" y2="{branch_y:.1f}" '
            f'stroke="{c["tree"]}" stroke-width="1.25" stroke-linecap="round" class="row" {d}/>'
        )
        parts.append(
            f'<text x="{PROJ_NAME_X}" y="{y:.1f}" class="dir row" {d}>{escape(name)}/</text>'
        )
        parts.append(
            f'<text x="{PROJ_DESC_X}" y="{y:.1f}" class="val row" {d}>{escape(summary)}</text>'
        )
        y += proj_step
        delay += 0.05

    # Interests line
    y += 18
    parts.append(
        f'<text x="{INFO_X}" y="{y:.1f}" class="row" style="animation-delay:{delay:.2f}s">'
        f'<tspan class="key">➜</tspan>'
        f'<tspan class="acc" dx="7">~</tspan>'
        f'<tspan class="cmd" dx="7">cat ~/.interests</tspan></text>'
    )
    y += 22
    delay += 0.05
    parts.append(
        f'<text x="{INFO_X}" y="{y:.1f}" class="mut row" style="animation-delay:{delay:.2f}s">'
        f"{escape(INTERESTS)}</text>"
    )

    # Classic neofetch color palette swatches aligned with portrait baseline
    y += 20
    delay += 0.06
    parts.append(f'<g class="row" style="animation-delay:{delay:.2f}s">')
    for i, swatch in enumerate(c["swatches"]):
        sx = INFO_X + i * 24
        parts.append(f'  <rect x="{sx}" y="{y:.1f}" width="18" height="10" rx="2.5" fill="{swatch}"/>')
    parts.append("</g>")

    # Bottom terminal status prompt
    fy = footer_y + 23.5
    parts.append(
        f'<text x="{ART_X}" y="{fy:.1f}" class="row" style="animation-delay:{delay + 0.08:.2f}s">'
        f'<tspan class="key">➜</tspan>'
        f'<tspan class="acc" dx="8">~</tspan>'
        f'<tspan class="cmd" dx="8">{escape(FOOTER_STATUS)}</tspan>'
        f'<tspan class="cur" dx="8">█</tspan></text>'
    )
    parts.append(
        f'<text x="{W - 24}" y="{fy:.1f}" class="loc row" text-anchor="end" '
        f'style="animation-delay:{delay + 0.08:.2f}s">sujaya.me</text>'
    )

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def sync_readme() -> None:
    links = " ·\n  ".join(
        f'<a href="{url}" title="{escape(summary, quote=True)}">{escape(name)}</a>'
        for name, summary, url in PROJECTS
    )
    block = f"<!-- projects:start -->\n<p align=\"center\">\n  {links}\n</p>\n<!-- projects:end -->"
    if README_PATH.exists():
        text = README_PATH.read_text(encoding="utf-8")
        if "<!-- projects:start -->" in text and "<!-- projects:end -->" in text:
            updated = re.sub(
                r"<!-- projects:start -->.*?<!-- projects:end -->",
                block,
                text,
                flags=re.DOTALL,
            )
            README_PATH.write_text(updated, encoding="utf-8")


def main() -> None:
    art_lines = PORTRAIT_PATH.read_text(encoding="utf-8").splitlines()
    if not any(line.strip() for line in art_lines):
        raise ValueError("portrait.txt is empty")

    for mode, colors in THEMES.items():
        svg = render_svg(mode, colors, art_lines)
        ElementTree.fromstring(svg)  # verify well-formed XML
        out = ROOT / f"{mode}.svg"
        out.write_text(svg, encoding="utf-8")
        print(f"wrote {out.name} ({out.stat().st_size:,} bytes)")

    sync_readme()


if __name__ == "__main__":
    main()
