#!/usr/bin/env python3
"""Encode rendered RGBA PNG frames into animated WebP files and optimized PNG stills.

Reads from .render_tmp/<scene>/frame_*.png and .render_tmp/stills/still-*.png
Writes to .render_tmp/out/.
"""

from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
TMP_ROOT = ROOT / ".render_tmp"
STILLS_DIR = TMP_ROOT / "stills"
OUT_DIR = TMP_ROOT / "out"

SCENES = [
    ("missing", 71, 0),
    ("restored", 62, 1),
    ("stars", 71, 0),
    ("totality", 71, 0),
]

MAX_TARGET_BYTES = int(2.8 * 1024 * 1024)
HARD_LIMIT_BYTES = int(3.0 * 1024 * 1024)
RESIZE_DIMS = (900, 584)


def fmt_size(num_bytes: int) -> str:
    if num_bytes >= 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.2f} MB"
    return f"{num_bytes / 1024:.1f} KB"


def save_webp(frames, out_path: Path, duration: int, loop: int, quality: int) -> int:
    frames[0].save(
        out_path,
        format="WEBP",
        save_all=True,
        append_images=frames[1:],
        duration=duration,
        loop=loop,
        quality=quality,
        method=4,
        background=(0, 0, 0, 0),
    )
    return out_path.stat().st_size


def verify_webp(out_path: Path, expected_frames: int) -> tuple[int, int]:
    with Image.open(out_path) as im:
        assert im.is_animated, f"{out_path.name} is not animated"
        assert im.n_frames == expected_frames, (
            f"{out_path.name}: expected {expected_frames} frames, got {im.n_frames}"
        )
        assert im.mode == "RGBA", f"{out_path.name}: expected RGBA, got {im.mode}"
        corner = im.getpixel((0, 0))
        assert corner[3] == 0, f"{out_path.name}: expected transparent corner (0,0), got {corner}"
        return im.size


def encode_scene(name: str, duration: int, loop: int) -> None:
    frame_paths = sorted((TMP_ROOT / name).glob("frame_*.png"))
    if not frame_paths:
        raise FileNotFoundError(f"No frames found in {TMP_ROOT / name}")

    frames = [Image.open(p).convert("RGBA") for p in frame_paths]
    out_path = OUT_DIR / f"{name}.webp"
    chosen_q = None
    size = 0

    for q in (84, 78, 72):
        size = save_webp(frames, out_path, duration=duration, loop=loop, quality=q)
        chosen_q = q
        if size <= MAX_TARGET_BYTES:
            break

    if size > HARD_LIMIT_BYTES:
        resized = [f.resize(RESIZE_DIMS, Image.LANCZOS) for f in frames]
        size = save_webp(resized, out_path, duration=duration, loop=loop, quality=80)
        chosen_q = "80 (resized)"

    dims = verify_webp(out_path, len(frames))
    loop_label = "infinite" if loop == 0 else f"loop={loop}"
    print(
        f"{out_path.name:<18} {dims[0]}x{dims[1]}  frames={len(frames):<3}  "
        f"{duration}ms  {loop_label:<8}  q={str(chosen_q):<12}  {fmt_size(size)}"
    )


def optimize_stills() -> None:
    for src in sorted(STILLS_DIR.glob("still-*.png")):
        dst = OUT_DIR / src.name
        with Image.open(src) as im:
            rgba = im.convert("RGBA")
            corner = rgba.getpixel((0, 0))
            assert corner[3] == 0, f"{src.name}: expected transparent corner (0,0), got {corner}"
            rgba.save(dst, format="PNG", optimize=True)
            dims = rgba.size
        print(f"{dst.name:<18} {dims[0]}x{dims[1]}  PNG optimize=True  {fmt_size(dst.stat().st_size)}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Encoding animated WebP scenes...")
    for name, duration, loop in SCENES:
        encode_scene(name, duration, loop)
    print("\nOptimizing PNG stills...")
    optimize_stills()


if __name__ == "__main__":
    main()
