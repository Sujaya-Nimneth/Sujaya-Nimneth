#!/usr/bin/env python3
"""Build the inline README animation after running node scripts/render_scenes.mjs.

Requires Pillow with animated WebP support. Regenerate with
python3 scripts/build_assets.py from the repository root.
"""
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / ".render_tmp" / "blind-spot"
ASSETS = ROOT / "scenes"


def main():
    timeline = json.loads((SOURCE / "frames.json").read_text())
    durations = [frame["duration"] for frame in timeline]
    assert sum(durations) == 8000
    frames = []
    for entry in timeline:
        with Image.open(SOURCE / entry["file"]) as image:
            frames.append(image.convert("RGBA").resize((896, 581), Image.Resampling.LANCZOS))

    ASSETS.mkdir(exist_ok=True)
    frames[0].save(ASSETS / "blind-spot.png", optimize=True)
    output = ASSETS / "blind-spot.webp"
    frames[0].save(
        output, save_all=True, append_images=frames[1:], duration=durations,
        loop=0, quality=76, method=4,
        # A short loop needs no periodic full-frame keyframes.
        kmin=0, kmax=0, background=(0, 0, 0, 0),
    )
    with Image.open(output) as image:
        assert image.is_animated and image.info["loop"] == 0
        assert image.size == frames[0].size
        elapsed = 0
        for index in range(image.n_frames):
            image.seek(index)
            image.load()
            assert image.getpixel((0, 0))[3] == 0
            elapsed += image.info["duration"]
        assert elapsed == sum(durations)
        print(f"{output.name}: {image.size}, {image.n_frames} frames, {elapsed} ms, {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
