#!/usr/bin/env python3
"""Run python3 generate_profile.py to rebuild the SVGs and project links."""

from html import escape
from pathlib import Path
from typing import NamedTuple

from city import MOTION, banner

ROOT = Path(__file__).resolve().parent
GITHUB = "https://github.com/Sujaya-Nimneth/"


class Project(NamedTuple):
    name: str
    description: str
    url: str


# Append a project to build on the next vacant lot. The first three have skyline labels.
PROJECTS = [
    Project("NIM-AI", "Run a coding model locally", "https://huggingface.co/NIM-AI/NIM-3-Coder-30B"),
    Project("sift", "Search code and docs offline", GITHUB + "Local-First-Hybrid-Search-Engine"),
    Project("Voxelle", "Turn speech into calendar events", GITHUB + "voxelle"),
    Project("crdt", "Merge edits after reconnecting", GITHUB + "local-first-crdt-sync-engine"),
    Project("Spike", "Read a smart ring over BLE", GITHUB + "SPIKE"),
    Project("WASI", "Run plugins in a sandbox", GITHUB + "WASI-Sandbox-Micro-Runtime"),
]

INFO = [
    ("Role", "Software engineer · AI/ML & full stack"),
    ("Focus", "Local inference, systems, mobile & IoT"),
    ("Stack", "Rust · Python · TypeScript · Dart"),
]

DARK = {
    "bg": "#10131d", "panel": "#1c202e", "stroke": "#383e54", "muted": "#abb3ca",
    "text": "#e4e4f2", "key": "#7ce3b0", "name": "#bc9afa", "link": "#83caff",
    "dir": "#ffd79c", "art": ["#e0cbff", "#c6a0ff", "#ad91ee", "#8caeff", "#7dc7ff"],
}
LIGHT = {
    "bg": "#fffbf5", "panel": "#f7ebde", "stroke": "#dbc9ba", "muted": "#705f6a",
    "text": "#33283c", "key": "#09604d", "name": "#754588", "link": "#255b84",
    "dir": "#944022", "art": ["#9b483d", "#a23b51", "#853a73", "#64468c", "#40588f"],
}


def portrait(lines, colors):
    # Keep the character proportions used by photo_to_ascii.py. Explicit x coordinates
    # preserve leading blanks even when the SVG renderer collapses whitespace.
    if not any(line.strip() for line in lines):
        raise ValueError("portrait.txt is empty")
    columns = max(map(len, lines))
    step = min(212 / columns, 289 / (len(lines) * 1.72))
    x = 138 - columns * step / 2
    y = 235 - len(lines) * step * .86
    rows = [f'<g class="portrait" font-size="{step * 1.64:.2f}" font-weight="bold">']
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        left = x + (len(line) - len(line.lstrip())) * step
        color = colors[i * len(colors) // len(lines)]
        rows.append(f'<text x="{left:.2f}" y="{y+i*step*1.72:.2f}" fill="{color}" stroke="{color}" '
                    f'textLength="{len(line.strip())*step:.2f}" lengthAdjust="spacingAndGlyphs">'
                    f'{escape(line.strip())}</text>')
    return "\n".join(rows + ["</g>"])


def terminal(colors, lines, projects):
    c = colors
    prompt = f'<tspan fill="{c["key"]}">➜ </tspan><tspan fill="{c["link"]}">~ </tspan>'
    rows = []
    for i, (key, value) in enumerate(INFO):
        color = c["link"] if key == "Focus" else c["text"]
        rows.append(f'<text x="275" y="{130+28*i}"><tspan fill="{c["key"]}" font-weight="bold">{key}</tspan>'
                    f'<tspan x="364" fill="{color}">{escape(value)}</tspan></text>')

    for i, project in enumerate(projects):
        y = 263 + i * 27
        rows.append(f'<path d="M281 {y-6}h24" stroke="{c["muted"]}"/>'
                    f'<text x="316" y="{y}"><tspan fill="{c["dir"]}" font-weight="bold">{escape(project.name)}/</tspan>'
                    f'<tspan x="450">{escape(project.description)}</tspan></text>')

    footer = max(400, 265 + len(projects) * 27)
    height = footer + 53
    # Use a two-column directory for small displays. Keep full descriptions in the README links.
    compact = "".join(
        f'<text x="{278+300*(i%2)}" y="{236+42*(i//2)}">{escape(p.name)}/</text>'
        for i, p in enumerate(projects)
    )
    directory = "\n    ".join(rows)
    return height, f"""
<g transform="translate(0 430)" font-size="18" fill="{c['text']}">
  <rect x="1" y="1" width="918" height="{height-2}" rx="14" fill="{c['bg']}" stroke="{c['stroke']}" stroke-width="2"/>
  <path d="M2 15Q2 2 15 2H905Q918 2 918 15V40H2Z" fill="{c['panel']}"/>
  <circle cx="23" cy="21" r="6" fill="#fd7779"/>
  <circle cx="44" cy="21" r="6" fill="#ffd27c"/>
  <circle cx="65" cy="21" r="6" fill="#77d9a2"/>
  <text x="460" y="27" text-anchor="middle" font-size="16" fill="{c['muted']}">sujaya@localhost — zsh</text>
  <text x="26" y="78">{prompt}neofetch</text>
  {portrait(lines, c["art"])}
  <g class="wide">
    <text x="275" y="86" fill="{c['name']}" font-size="25" font-weight="bold">sujaya<tspan fill="{c['muted']}">@</tspan>nimneth</text>
    <path d="M275 100H885" stroke="{c['stroke']}"/>
    <text x="275" y="228">{prompt}tree ~/projects</text>
    <path d="M281 241V{257+27*(len(projects)-1)}" stroke="{c['muted']}"/>
    {directory}
  </g>
  <g class="compact" font-size="33">
    <text x="275" y="105" fill="{c['name']}" font-weight="bold">sujaya@nimneth</text>
    <text x="275" y="172">{prompt}ls ~/projects</text>
    <g fill="{c['dir']}">{compact}</g>
  </g>
  <path d="M2 {footer}H918v38q0 13-13 13H15q-13 0-13-13Z" fill="{c['panel']}"/>
  <text x="26" y="{footer+34}" class="hobby">{prompt}cat hobbies<tspan dx="24" fill="{c['name']}">building cities. just one more lane.</tspan><tspan dx="10" fill="{c['key']}" class="cursor">█</tspan></text>
</g>"""


def render(day, lines, projects):
    names = [p.name for p in projects]
    height, shell = terminal(LIGHT if day else DARK, lines, projects)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="920" height="{430+height}" viewBox="0 0 920 {430+height}"
     font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace">
<title>Sujaya Nimneth — {"Sunrise" if day else "Night build"}</title>
<desc>Isometric city, ASCII portrait and terminal directory for {escape(", ".join(names))}.</desc>
<style>
  .portrait text {{ white-space: pre; text-rendering: geometricPrecision; stroke-width: .11; }}
  .compact {{ display: none; }}
  @media (max-width: 640px) {{
    .wide {{ display: none; }}
    .compact {{ display: inline; }}
    .hobby {{ font-size: 24px; }}
    .portrait text {{ stroke-width: .35; }}
  }}
{MOTION}</style>
<g id="still"/>
{banner(day, names)}
{shell}
</svg>
"""


def update_links(readme, projects):
    start, end = "<!-- projects:start -->", "<!-- projects:end -->"
    before, _, rest = readme.partition(start)
    _, found, after = rest.partition(end)
    if not found:
        raise ValueError("Missing project markers in README.md")
    links = " ·\n  ".join(
        f'<a href="{escape(p.url)}" title="{escape(p.description)}">{escape(p.name)}</a>'
        for p in projects
    )
    return f'{before}{start}\n<p align="center">\n  {links}\n</p>\n{end}{after}'


def main():
    lines = (ROOT / "portrait.txt").read_text(encoding="utf-8").splitlines()
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    files = {
        "README.md": update_links(readme, PROJECTS),
        "dark.svg": render(False, lines, PROJECTS),
        "light.svg": render(True, lines, PROJECTS),
    }
    for name, content in files.items():
        path = ROOT / name
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
