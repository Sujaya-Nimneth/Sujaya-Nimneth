#!/usr/bin/env python3
"""Regenerate both inline README assets with Python alone.

    python3 -m pip install -r requirements.txt
    python3 scripts/build_assets.py

The original typography uses Iowan Old Style and Menlo on macOS. For Linux,
install the Liberation and DejaVu fonts. No browser, JavaScript or server is used.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

from blind_spot import BlindSpot
from PIL import Image

ASSETS = Path(__file__).resolve().parents[1] / "scenes"


def timeline():
    """Use longer frames for the reading pauses and 20 fps for turns and blinks."""
    ms = 0
    while ms < 8000:
        holding_eye = 4000 <= ms < 4600 or 5100 <= ms < 6400
        duration = 250 if ms < 2000 else 100 if holding_eye else 50
        yield ms, duration
        ms += duration


def verify(output, durations):
    with Image.open(output) as image:
        if image.size != (896, 581) or not image.is_animated or image.info["loop"] != 0:
            raise ValueError("Expected a looping 896×581 animation")
        for index, duration in enumerate(durations):
            image.seek(index)
            image.load()
            if image.getpixel((0, 0))[3] or image.info["duration"] != duration:
                raise ValueError(f"Incorrect transparency or duration at frame {index}")
        if image.n_frames != len(durations) or sum(durations) != 8000:
            raise ValueError("Expected an eight-second loop")
        print(
            f"{output.name}: {image.size}, {image.n_frames} frames, {sum(durations)} ms, "
            f"{output.stat().st_size:,} bytes"
        )


def main():
    scene = BlindSpot()
    times, durations = zip(*timeline())
    frames = [scene.frame(ms) for ms in times]

    # Only replace the profile assets after the complete animation decodes.
    ASSETS.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=ASSETS) as tmp:
        poster = Path(tmp) / "blind-spot.png"
        output = Path(tmp) / "blind-spot.webp"
        frames[0].save(poster, optimize=True)
        frames[0].save(
            output,
            save_all=True,
            append_images=frames[1:],
            duration=durations,
            loop=0,
            quality=76,
            method=4,
            # A short loop needs no periodic full-frame keyframes.
            kmin=0,
            kmax=0,
            background=(0, 0, 0, 0),
        )
        verify(output, durations)
        for asset in (poster, output):
            asset.replace(ASSETS / asset.name)


if __name__ == "__main__":
    main()
