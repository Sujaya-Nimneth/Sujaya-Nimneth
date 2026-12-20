"""Static textures and terminal lettering for Blind Spot."""

from math import cos, sin, tau

import numpy as np
import skia as sk

WIDTH, HEIGHT = 1024, 664
SCALE = 1.5
LINEAR = sk.SamplingOptions(sk.FilterMode.kLinear)
MONO = ["Menlo", "DejaVu Sans Mono", "Liberation Mono", "Consolas"]
SERIF = ["Iowan Old Style", "Times New Roman", "Liberation Serif", "DejaVu Serif"]
INK, PALE, SUB = 0xFFAF74, 0xFFF2E7, 0xD8BFDC


def random_source(seed):
    """Keep the original scene's exact integer sequence, including on Linux."""

    def sample():
        nonlocal seed
        seed = (1664525 * seed + 1013904223) % (2**32)
        return seed / (2**32)

    return sample


def paint(rgb, alpha=1, width=0, blend=sk.BlendMode.kSrcOver):
    p = sk.Paint(Color=0xFF000000 | rgb, AntiAlias=True, BlendMode=blend)
    p.setAlphaf(alpha)
    if width:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(width)
    return p


def surface(width=WIDTH, height=HEIGHT):
    layer = sk.Surface(int(width * SCALE), int(height * SCALE))
    layer.getCanvas().scale(SCALE, SCALE)
    return layer


def glow(canvas, x, y, radius, rgb, strength, aspect=1, blend=sk.BlendMode.kSrcOver):
    colors = [(round(255 * strength * a) << 24) | rgb for a in (1, 0.75, 0.43, 0.18, 0)]
    shader = sk.GradientShader.MakeRadial((0, 0), radius, colors, [0, 0.11, 0.27, 0.55, 1])
    canvas.save()
    canvas.translate(x, y)
    canvas.scale(1, aspect)
    canvas.drawCircle(0, 0, radius, sk.Paint(Shader=shader, BlendMode=blend))
    canvas.restore()


def flare(canvas, x, y, size, rgb, alpha):
    for scale, strength, aspect in [(1, 0.4, 1), (0.34, 0.83, 1), (1.6, 0.59, 0.018)]:
        glow(canvas, x, y, size * scale, rgb, strength * alpha, aspect, sk.BlendMode.kPlus)
    glow(canvas, x, y, size * 0.16, 0xFFE9B5, 0.78 * alpha, 0.42, sk.BlendMode.kPlus)


def turbulence(field, x, y):
    """Five octaves of smooth value noise, rotated to avoid an axis-aligned pattern."""
    value, amplitude = 0, 0.55
    for _ in range(5):
        i, j = np.floor(x).astype(int), np.floor(y).astype(int)
        u, v = x - i, y - j
        u, v = u * u * (3 - 2 * u), v * v * (3 - 2 * v)
        left, right = i % 512, (i + 1) % 512
        top, bottom = j % 512, (j + 1) % 512
        a = field[top, left] * (1 - u) + field[top, right] * u
        b = field[bottom, left] * (1 - u) + field[bottom, right] * u
        value += amplitude * (a + (b - a) * v)
        x, y = x * 1.74 + y * 1.17 + 26, y * 1.74 - x * 1.17 + 135
        amplitude *= 0.53
    return value


def nebula(field, random):
    y, x = np.ogrid[:HEIGHT, :WIDTH]
    xx, yy = (x - 711) / 353, (y - 352) / 346
    f = turbulence(field, x * 0.006, y * 0.006)
    n = turbulence(field, x * 0.012 + f * 3, y * 0.012 + f * 4)
    ring = np.exp(-abs(np.hypot(xx, yy) - 0.73 + 0.14 * n) * 5.2) * (0.83 + f * 0.63 + n * 0.71)
    mist = np.exp(-abs(2 * yy - xx + 0.69 + f * 0.5) * 2) * (0.6 + n)
    grain = np.fromiter((random() for _ in range(WIDTH * HEIGHT)), float).reshape(HEIGHT, WIDTH)
    grain = (grain - 0.42) * 6
    hue = np.clip((x - y * 0.5 + 150 - 691) / 309, 0, 1)
    hue = hue * hue * (3 - 2 * hue)
    rgba = np.stack(
        [
            12 + grain + ring * (38 + hue * 65) + mist * 28,
            7 + grain + ring * (16 + hue * 4) + mist * 17,
            24 + grain + ring * (68 - hue * 43) + mist * 42,
            np.full_like(grain, 255),
        ],
        axis=-1,
    )
    return sk.Image.fromarray(np.clip(np.rint(rgba), 0, 255).astype("uint8"), sk.kRGBA_8888_ColorType)


def sky(field, random):
    layer = surface()
    c = layer.getCanvas()
    c.drawImage(nebula(field, random), 0, 0, LINEAR)
    stars = []
    for i in range(1470):
        x, y, r = random() * WIDTH, random() * HEIGHT, 0.3 + random() ** 7 * 0.9
        if i < 83:
            stars.append((x, y, random(), random()))
        alpha = (0.5 if x < 360 else 1) * (0.16 + 0.61 * random())
        c.drawCircle(x, y, r, paint(0xEEDBFF, alpha))
        if r > 0.97:
            glow(c, x, y, r * 4.5, 0xCCA6FF, 0.32)
    return layer.makeImageSnapshot(), stars


def iris(random):
    layer = surface(440, 440)
    c = layer.getCanvas()
    c.translate(220, 220)
    glow(c, 0, 0, 217, 0xFF5306, 0.15)
    colors = [
        0xFF01010B,
        0xFF0C0413,
        0xFFB35319,
        0xFF924024,
        0xFF59302A,
        0xFF5A2328,
        0xFF170C1D,
        0xFF110916,
        0x00331933,
    ]
    stops = [0, 0.18, 0.22, 0.34, 0.52, 0.7, 0.87, 0.95, 1]
    shader = sk.GradientShader.MakeTwoPointConical((0, 0), 15, (0, 0), 142, colors, stops)
    c.drawCircle(0, 0, 143, sk.Paint(Shader=shader, AntiAlias=True))
    for i in range(995):
        angle, u = tau * i / 995, random()
        r = min(112, 39 + u * 67 + random() * 23)
        width = 0.15 + 0.68 * random()
        noise = 20 * random() + 18 * sin(22 * angle) + 12 * sin(53 * angle) + 6 * cos(97 * angle)
        bend = 0.03 * sin(17 * angle) + 0.019 * cos(39 * angle)
        color = 0xF7003A | (round(130 + u * 60) << 8) if u > 0.68 else 0xFF6311
        alpha = width * (0.63 if u > 0.68 else 0.53)
        for start, end, turn, weight in [(r, 114 + noise * 0.38, bend, 1.15), (46, 69 + noise, -bend, 1.6)]:
            c.drawLine(
                cos(angle) * start,
                sin(angle) * start,
                cos(angle + turn) * end,
                sin(angle + turn) * end,
                paint(color, alpha, width * weight),
            )
    c.drawCircle(0, 0, 135, paint(0xFFC19E, 0.4, 0.6))
    c.drawCircle(0, 0, 123, paint(0xD76535, 0.43, 1.4))
    c.drawCircle(0, 0, 46.5, paint(0xFFBF78, 0.63, 1.1))
    return layer.makeImageSnapshot()


def lettering(c, x, baseline, runs, size, families=SERIF, spacing=None):
    """Lay out a full line with kerning and system font fallbacks."""
    fonts = sk.textlayout.FontCollection()
    fonts.setDefaultFontManager(sk.FontMgr.RefDefault())
    builder = sk.textlayout.ParagraphBuilder(sk.textlayout.ParagraphStyle(), fonts, sk.Unicode.ICU_Make())
    for index, (text, color, italic) in enumerate(runs):
        style = sk.textlayout.TextStyle()
        style.setFontFamilies(families)
        style.setFontSize(size)
        tracking = size * (spacing if spacing is not None else (-0.044 if italic else -0.053))
        if index == 0:
            # Skia places half the letter spacing before the first character.
            x -= tracking / 2
        style.setLetterSpacing(tracking)
        style.setColor(0xFF000000 | color)
        if italic:
            style.setFontStyle(sk.FontStyle.Italic())
        builder.pushStyle(style)
        builder.addText(text)
        builder.pop()
    line = builder.Build()
    line.layout(WIDTH)
    line.paint(c, x, baseline - line.AlphabeticBaseline)
    return line.LongestLine


def terminal_bar():
    layer = sk.Surface(WIDTH, 56)
    c = layer.getCanvas()
    c.drawRect(sk.Rect.MakeWH(WIDTH, 55), paint(0x020913, 0.54))
    c.drawLine(0, 54.5, WIDTH, 54.5, paint(0xE0F4FF, 0.125, 1))
    for i, rgb in enumerate((0xFF705E, 0xFFBE48, 0x47D28B)):
        c.drawCircle(32.6 + i * 21, 27, 5.94, paint(rgb))
    outline = paint(SUB, 1, 1.35)
    c.drawRoundRect(sk.Rect.MakeXYWH(439, 20, 16, 14), 2.7, 2.7, outline)
    c.drawPath(sk.Path().moveTo(443, 24).lineTo(446, 26.5).lineTo(443, 29), outline)
    c.drawLine(448, 29, 452, 29, outline)
    lettering(c, 465, 32, [("sujaya — zsh", SUB, False)], 16.2, MONO, 0.018)
    return layer.makeImageSnapshot()


def caption(eye, cursor_on):
    layer = sk.Surface(460, 500)
    c = layer.getCanvas()
    if eye:
        lines = [[("Now they’re", PALE, False)], [("looking back.", INK, True)]]
        command, baseline = "whoareyou", 416
    else:
        lines = [
            [("You’re looking", PALE, False)],
            [("at ", PALE, False), ("3,012", INK, True)],
            [("characters.", INK, True)],
        ]
        command, baseline = "whoami", 448
    for j, line in enumerate(lines):
        lettering(c, 55.3, baseline - 56 - 65 * (len(lines) - 1 - j), line, 66.15)
    width = lettering(
        c, 55.3, baseline, [("~ %", INK, False), (" " + command, SUB, False)], 22.22, MONO, -0.028
    )
    cursor = sk.Rect.MakeXYWH(55.3 + width + 12.75, baseline - 19.8, 12.9, 22.2)
    alpha = 1 if cursor_on else 0.12
    shadow = paint(INK, alpha)
    shadow.setMaskFilter(sk.MaskFilter.MakeBlur(sk.kNormal_BlurStyle, 5.5))
    c.drawRect(cursor, shadow)
    c.drawRect(cursor, paint(INK, alpha))
    return layer.makeImageSnapshot()
