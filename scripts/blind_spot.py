"""Project the same 3,012 terminal glyphs as a portrait and a blinking eye."""

from math import cos, degrees, exp, pi, sin, tau
from pathlib import Path

import numpy as np
import skia as sk
from artwork import (
    HEIGHT,
    LINEAR,
    MONO,
    WIDTH,
    caption,
    flare,
    glow,
    iris,
    paint,
    random_source,
    sky,
    surface,
    terminal_bar,
)
from PIL import Image

PORTRAIT = Path(__file__).resolve().parents[1] / "portrait.txt"
CHARS = " .:-=+*#%@"
FRAME = sk.Rect.MakeWH(WIDTH, HEIGHT)
CORNERS = sk.RRect.MakeRectXY(FRAME, 11, 11)


def smooth(start, end, x):
    u = np.clip((x - start) / (end - start), 0, 1)
    return u * u * (3 - 2 * u)


def eyelid(x, row):
    half_height = 146 * (1 - abs(x / 300) ** 1.7)
    return row * half_height - 0.038 * x - 2.3 + x * x * 0.00018


def palette(stops):
    colors = np.array([[(rgb >> shift) & 255 for shift in (16, 8, 0)] for rgb in stops])
    ramps = [np.interp(np.linspace(0, 5, 46), range(6), channel) for channel in colors.T]
    r, g, b = np.rint(ramps).astype(np.uint32)
    return (r << 16) | (g << 8) | b


WARM = palette([0x3F1B33, 0xAA3C21, 0xF5722C, 0xFFC354, 0xFFEAA4, 0xFFFFE8])
COOL = palette([0x201438, 0x4F3C90, 0x8C74E0, 0xC7B1FF, 0xF3DFFB, 0xFFF9EE])


def glyph_atlas():
    """Rasterize the nine glyphs once, then tint and place them as sprites."""
    manager = sk.FontMgr.RefDefault()
    for name in MONO:
        face = manager.matchFamilyStyle(name, sk.FontStyle.Bold())
        if face:
            break
    else:
        raise RuntimeError(f"Install one of these monospace fonts: {', '.join(MONO)}")
    font = sk.Font(face, 27)
    layer = sk.Surface(22 * len(CHARS), 32)
    c = layer.getCanvas()
    for i, char in enumerate(CHARS):
        c.drawString(char, 22 * i + 11 - font.measureText(char) / 2, 22.5, font, paint(0xFFFFFF))
    return layer.makeImageSnapshot()


class Portrait:
    def __init__(self, noise, random):
        columns = {}
        for j, line in enumerate(PORTRAIT.read_text(encoding="ascii").splitlines()):
            for i, char in enumerate(line):
                if char != " ":
                    columns.setdefault(i, []).append((j, CHARS.index(char), noise()))

        # Preserve each x column. After a quarter turn its shuffled depths become
        # the vertical rows of the eye, without substituting a single character.
        points = []
        for i, column in sorted(columns.items()):
            for j in range(len(column) - 1, 0, -1):
                k = int(random() * (j + 1))
                column[j], column[k] = column[k], column[j]
            for rank, (j, q, variation) in enumerate(column):
                row = 2 * (rank + 0.5) / len(column) - 1
                points.append((i, j, q, variation, row))
        if len(points) != 3012:
            raise ValueError(f"Expected 3,012 visible characters, found {len(points):,}")

        i, j, q, self.variation, row = np.array(points).T
        self.x = (i - 39.5) * 5.93
        self.y = (j - 32.5) * 9.09
        self.z = -eyelid(self.x * 1.264, row) / 1.264
        self.edge = smooth(0.78, 1, abs(row))
        self.phase = j * 0.21 + i * 0.049
        self.brightness = 0.17 + q * 0.076 + 0.1 * self.variation
        self.warm = (i >= 43) & (self.variation * 0.7 + 0.01 * (i - 43) + 0.18 * np.cos(0.17 * j) > 0.5)
        self.atlas = glyph_atlas()
        self.tiles = [sk.Rect.MakeXYWH(22 * index, 0, 22, 32) for index in q]
        self.trails = (q[1::3] > 5).tolist()

    def draw(self, c, t, turn, reveal, focus, pupil):
        angle = turn * pi / 2
        lift = sin(turn * pi)
        yaw = 0.87 * lift
        scale = 1 + 0.264 * turn - 0.168 * lift

        def project(a):
            depth = self.z * cos(a) + self.y * sin(a)
            x = self.x * cos(yaw) + depth * sin(yaw)
            y = self.y * cos(a) - self.z * sin(a)
            z = depth * cos(yaw) - self.x * sin(yaw)
            return x * scale, y * scale, z

        x, y, z = project(angle)
        if lift > 0.001:
            prev_x, prev_y, _ = project(angle - 0.051)
            trails = [paint(rgb, lift * 0.53, 0.94, sk.BlendMode.kPlus) for rgb in (0x8474EC, 0xFF9979)]
            for x1, y1, x2, y2, warm in zip(prev_x[1::3], prev_y[1::3], x[1::3], y[1::3], self.trails):
                c.drawLine(x1, y1, x2, y2, trails[warm])

        v = self.variation
        value = self.brightness + 0.18 * np.sin(self.phase + t * 0.41) * (0.78 - v * 0.3)
        warm = self.warm
        depth = lift * np.clip((z + 226) / 510, 0, 1)
        alpha = np.clip(1 - lift * 0.81 + depth * 0.93, 0, 1)
        if reveal > 0:
            dx, dy = x - focus[0], y - focus[1]
            r, angle = np.hypot(dx, dy), np.arctan2(dy, dx)
            fibers = (
                0.54
                + 0.18 * np.sin(17 * angle)
                + 0.13 * np.sin(42 * angle + 0.8 * np.sin(22 * r))
                + 0.29 * v
                + 0.12 * np.cos(0.11 * r)
                + 0.21 * smooth(78, 47, r)
            )
            eye = np.where(r < 132, fibers, 0.33 + 0.22 * v + 0.23 * np.sin(0.018 * x + 1.3))
            eye[r < 52] = 1
            eye[r < pupil] = 0.001
            eye += np.where(self.edge > 0.05, self.edge * (1 - eye), 0)
            value += reveal * (eye - value)
            warm = np.where(reveal > v * 0.93, (self.edge > 0.02) | (r < 132) | (v > 0.84), warm)
            alpha[r < pupil] *= 1 - reveal * 0.96
        value = value * (1 - lift * 0.64) + depth * 0.74 + lift * 0.09
        level = np.rint(np.clip(value, 0, 1) * 45).astype(int)
        colors = np.where(warm, WARM[level], COOL[level]) | (np.rint(255 * alpha).astype(np.uint32) << 24)
        size = (9.86 + 1.52 * turn + lift * z / 54) / 27
        transforms = [
            sk.RSXform.Make(s, 0, left, top) for s, left, top in zip(size, x - 11 * size, y - 16 * size)
        ]
        c.drawAtlas(self.atlas, transforms, self.tiles, colors.tolist(), sk.BlendMode.kModulate, LINEAR)


def orbit(c, turn, t, front):
    c.save()
    c.translate(711 - 19 * turn, 354)
    c.rotate(degrees(0.47 * turn - 0.45))
    for j in range(3):
        w = 330 + 7 * j - 24 * turn
        h = 117 - 34 * turn + 5 * j + 12 * sin(0.21 * t)
        pen = paint(0xE59880 if front else 0xBC99ED, 0.59 if front else 0.33, 1.2 if j == 1 else 0.59)
        if j == 2:
            pen.setPathEffect(sk.DashPathEffect.Make([2, 8], 0))
        c.drawArc(sk.Rect.MakeLTRB(-w, -h, w, h), 0 if front else 180, 180, False, pen)
        angle = (t * 0.26 + 0.84 + j * 2.3) % tau
        if j == 1 and (angle < pi) == front:
            x, y = w * cos(angle), h * sin(angle)
            flare(c, x, y, 26, 0xFF8830, 0.8)
            c.drawCircle(x, y, 2.65, paint(0xFFE6AA))
    c.restore()


def dial(c, t, turn):
    r = 260 + 32 * turn
    c.drawCircle(0, 0, r + 7, paint(0xC5AEFF, 0.20, 1))
    c.drawCircle(0, 0, r + 13, paint(0xC5AEFF, 0.10, 0.68))
    tick = paint(0xDEBEFF, 0.37, 0.72)
    for i in range(144):
        a = i * tau / 144 + 0.018 * t
        end = r + (3 if i % 6 else 8)
        c.drawLine(r * cos(a), r * sin(a), end * cos(a), end * sin(a), tick)


def glints(c, focus, pupil):
    c.translate(*focus)
    c.drawCircle(0, 0, pupil + 1, paint(0xFFCE76, 0.53, 1))
    c.drawCircle(0, 0, pupil + 3.5, paint(0xFFA545, 0.59, 0.82))
    glow(c, -31, -42, 34, 0xFFBD8F, 0.46)
    c.drawCircle(-13, -39, 3, paint(0xFFF5F1))
    c.drawCircle(42, 30, 2.5, paint(0xFFBC74))
    c.translate(-29, -40)
    c.rotate(degrees(-0.34))
    c.drawOval(sk.Rect.MakeLTRB(-9, -6.7, 9, 6.7), paint(0xFFF7D3))


class BlindSpot:
    def __init__(self):
        noise, random = random_source(824777), random_source(27357)
        field = np.fromiter((noise() * 2 - 1 for _ in range(512**2)), np.float32).reshape(512, 512)
        self.bg, self.stars = sky(field, random)
        self.portrait = Portrait(noise, random)
        self.iris = iris(random)
        top = [(x, eyelid(x, -1)) for x in range(-300, 301, 2)]
        bottom = [(x, eyelid(x, 1)) for x in range(300, -301, -2)]
        self.outline = sk.Path().addPoly(top + bottom, True)
        self.bar = terminal_bar()
        self.captions = {(eye, on): caption(eye, on) for eye in (True, False) for on in (True, False)}

    def frame(self, ms):
        seconds = (ms % 8000) / 1000
        t = 3 + 2.4 * sin(seconds * tau / 8)
        progress = np.clip((seconds - 2) / 1.6, 0, 1) - np.clip((seconds - 6.4) / 1.6, 0, 1)
        turn = smooth(0, 1, progress)
        reveal = smooth(0.7, 1, turn)
        cx, cy = 711 - 20 * turn, 354
        # Glance at the command, blink once, then face the reader.
        glance = smooth(3.68, 3.98, seconds) - smooth(4.73, 4.97, seconds)
        focus = (-40 * glance, 8 * glance)
        lid = 1 - reveal * 0.99 * exp(-(((seconds - 4.85) / 0.082) ** 2))
        pupil = 45.7 + 2.5 * sin(0.96 * t)

        scene = surface()
        c = scene.getCanvas()
        c.drawImageRect(self.bg, FRAME, LINEAR)
        for x, y, z, phase in self.stars:
            p = 0.55 + 0.45 * cos(t * 0.84 + phase * 53)
            if z > 0.93:
                flare(c, x, y, z * 17, 0xE291B2, p * 0.75)
            c.drawCircle(x, y, 0.35 + p * z * 1.06, paint(0xFFCB9E, p * 0.81))
        c.save()
        c.translate(cx, cy)
        dial(c, t, turn)
        c.restore()
        orbit(c, turn, t, False)
        c.save()
        c.translate(cx, cy)
        glow(c, 0, 0, 347, 0xB92F15, 0.28 * turn, 0.73, sk.BlendMode.kScreen)
        glow(c, 4, -87, 220, 0x5121C3, 0.27 * (1 - turn), 1, sk.BlendMode.kScreen)
        glow(c, 0, 0, 296, 0xB150CD, 0.32 * sin(pi * turn), 1.1, sk.BlendMode.kScreen)
        c.scale(1, lid)
        if reveal > 0.001:
            c.save()
            c.drawPath(self.outline, paint(0x1B1426, reveal))
            c.clipPath(self.outline, True)
            box = sk.Rect.MakeXYWH(focus[0] - 220, focus[1] - 220, 440, 440)
            c.drawImageRect(self.iris, box, LINEAR, paint(0, reveal))
            c.restore()
        self.portrait.draw(c, t, turn, reveal, focus, pupil)
        if reveal > 0.001:
            c.saveLayer(None, paint(0, reveal))
            c.drawPath(self.outline, paint(0xFFB17A, 0.51, 1.14))
            glints(c, focus, pupil)
            c.restore()
        c.restore()
        c.saveLayer(None, paint(0, 1 - 0.89 * reveal))
        orbit(c, turn, t, True)
        c.restore()
        if reveal > 0:
            flare(c, cx - 291, cy + 14, 53, 0xF97239, reveal)
            flare(c, cx + 291, cy + 3, 42, 0xF87324, reveal)

        out = sk.Surface(WIDTH, HEIGHT)
        c = out.getCanvas()
        c.clipRRect(CORNERS, True)
        c.drawImageRect(scene.makeImageSnapshot(), FRAME, LINEAR)
        c.drawImage(self.bar, 0, 0)
        text = self.captions[progress > 0.54, seconds % 1 < 0.5]
        c.drawImage(text, 0, 0, LINEAR, paint(0, smooth(0.005, 0.16, abs(progress - 0.54))))
        rgba = out.makeImageSnapshot().toarray(colorType=sk.kRGBA_8888_ColorType)
        return Image.fromarray(rgba).resize((896, 581), Image.Resampling.LANCZOS)
