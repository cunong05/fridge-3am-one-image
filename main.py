#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Writes ONE PNG image (1024x1024) to $MAKEFUN_OUTPUT_DIR/entry.png
(or ./output/entry.png when the output dir is not writable).

The joke, readable at thumbnail size in two seconds: at 3 a.m. the milk
carton stands guard with a flashlight, while the cake slice sneaks away
with a bindle over its shoulder and the eggs peek out, terrified.
No words anywhere in the image -- the food tells the story itself.

Pure standard library: a tiny software rasteriser (rects, circles,
ellipses, polygons, translucent beams) plus a hand-rolled PNG encoder.
Deterministic: no randomness, no time, no network.
"""

import math
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- buffer
buf = bytearray(W * H * 3)


def _clip(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def fill_rect(x0, y0, x1, y1, c):
    """Fill an axis-aligned rectangle (x1/y1 exclusive) with RGB tuple c."""
    x0 = _clip(int(x0), 0, W)
    x1 = _clip(int(x1), 0, W)
    y0 = _clip(int(y0), 0, H)
    y1 = _clip(int(y1), 0, H)
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(c) * (x1 - x0)
    for y in range(y0, y1):
        o = (y * W + x0) * 3
        buf[o:o + len(row)] = row


def span(y, x0, x1, c):
    """Fill one horizontal run on row y."""
    if 0 <= y < H:
        fill_rect(x0, y, x1, y + 1, c)


def blend_span(y, x0, x1, c, alpha):
    """Alpha-blend one horizontal run over the existing pixels."""
    if not (0 <= y < H):
        return
    x0 = _clip(int(x0), 0, W)
    x1 = _clip(int(x1), 0, W)
    if x1 <= x0:
        return
    ia = 1.0 - alpha
    r, g, b = c
    for x in range(x0, x1):
        o = (y * W + x) * 3
        buf[o] = int(buf[o] * ia + r * alpha)
        buf[o + 1] = int(buf[o + 1] * ia + g * alpha)
        buf[o + 2] = int(buf[o + 2] * ia + b * alpha)


def disc(cx, cy, r, c):
    """Filled circle."""
    r = int(r)
    for dy in range(-r, r + 1):
        dx = int(math.sqrt(max(0, r * r - dy * dy)))
        span(cy + dy, cx - dx, cx + dx + 1, c)


def ellipse(cx, cy, rx, ry, c):
    """Filled ellipse."""
    rx, ry = int(rx), int(ry)
    for dy in range(-ry, ry + 1):
        t = 1.0 - (dy * dy) / float(ry * ry)
        dx = int(rx * math.sqrt(max(0.0, t)))
        span(cy + dy, cx - dx, cx + dx + 1, c)


def blend_disc(cx, cy, r, c, alpha):
    r = int(r)
    for dy in range(-r, r + 1):
        dx = int(math.sqrt(max(0, r * r - dy * dy)))
        blend_span(cy + dy, cx - dx, cx + dx + 1, c, alpha)


def poly(points, c):
    """Scanline-filled polygon (list of (x, y))."""
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(points)
    for y in range(max(0, y0), min(H, y1 + 1)):
        xs = []
        for i in range(n):
            x0, yy0 = points[i]
            x1, yy1 = points[(i + 1) % n]
            if yy0 == yy1:
                continue
            if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                t = (y - yy0) / (yy1 - yy0)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(y, int(xs[i]), int(xs[i + 1]) + 1, c)


def blend_poly(points, c, alpha):
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(points)
    for y in range(max(0, y0), min(H, y1 + 1)):
        xs = []
        for i in range(n):
            x0, yy0 = points[i]
            x1, yy1 = points[(i + 1) % n]
            if yy0 == yy1:
                continue
            if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                t = (y - yy0) / (yy1 - yy0)
                xs.append(x0 + t * (x1 - x0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            blend_span(y, int(xs[i]), int(xs[i + 1]) + 1, c, alpha)


def thick_line(x0, y0, x1, y1, w, c):
    """A thick line drawn as a chain of discs."""
    dist = math.hypot(x1 - x0, y1 - y0)
    steps = max(1, int(dist / max(1, w * 0.6)))
    for i in range(steps + 1):
        t = i / steps
        disc(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t), w // 2, c)


# ---------------------------------------------------------------- palette
NAVY_TOP = (11, 19, 52)
NAVY_BOT = (27, 42, 88)
WALL_SIDE = (16, 27, 66)
SHELF = (51, 71, 127)
SHELF_EDGE = (74, 99, 168)
MILK = (244, 246, 251)
MILK_SHADE = (205, 214, 238)
MILK_CAP = (210, 59, 59)
LABEL_BLUE = (47, 111, 208)
INK = (18, 20, 32)
BEAM = (255, 217, 77)
CAKE = (247, 168, 196)
CAKE_DARK = (226, 120, 158)
FROST = (255, 240, 245)
CHERRY = (210, 31, 60)
PLATE = (232, 236, 245)
EGG = (248, 249, 255)
JAR_GLASS = (156, 196, 154)
PICKLE = (93, 138, 74)
CARROT = (240, 138, 36)
LEAF = (77, 163, 77)
GLOW = (255, 214, 130)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- scene
def draw_background():
    for y in range(H):
        fill_rect(0, y, W, y + 1, lerp(NAVY_TOP, NAVY_BOT, y / H))
    # darker side walls of the fridge cavity
    fill_rect(0, 0, 46, H, WALL_SIDE)
    fill_rect(W - 46, 0, W, H, WALL_SIDE)
    # faint vertical door-seal lines
    fill_rect(46, 0, 52, H, (24, 38, 82))
    fill_rect(W - 52, 0, W - 46, H, (24, 38, 82))
    # condensation dots on the back wall
    dots = [(120, 180, 4), (300, 120, 3), (700, 150, 4), (880, 220, 3),
            (200, 420, 3), (620, 380, 4), (940, 430, 3), (420, 210, 3),
            (90, 700, 4), (950, 760, 3)]
    for x, y, r in dots:
        disc(x, y, r, (120, 150, 205))


def draw_bulb():
    # warm glow: many very faint nested discs so the falloff reads
    # smooth, not ringed (34 steps, ~0.014 alpha each)
    for i in range(34):
        r = 170 - i * 5
        blend_disc(512, 78, r, GLOW, 0.014)
    # bulb fixture + bulb
    fill_rect(472, 18, 552, 46, (220, 224, 235))
    ellipse(512, 52, 34, 22, (255, 236, 170))
    disc(512, 52, 16, (255, 248, 210))
    # light cone down the middle of the fridge
    blend_poly([(470, 60), (554, 60), (700, 640), (324, 640)], GLOW, 0.07)


def draw_clock():
    # little round clock on the back wall: hands at 3:00, no text
    disc(880, 130, 44, (235, 238, 248))
    disc(880, 130, 38, (250, 252, 255))
    thick_line(880, 130, 880, 102, 5, INK)   # minute hand: 12
    thick_line(880, 130, 906, 130, 5, INK)   # hour hand: 3
    disc(880, 130, 5, INK)


def draw_shelf(y):
    fill_rect(52, y, W - 52, y + 16, SHELF)
    fill_rect(52, y, W - 52, y + 4, SHELF_EDGE)
    fill_rect(52, y + 16, W - 52, y + 20, (30, 42, 84))


def draw_shelf1_items():
    # egg carton box, left on the top shelf
    fill_rect(120, 236, 300, 300, (196, 178, 140))
    fill_rect(120, 236, 300, 248, (222, 206, 170))
    disc(160, 268, 17, EGG)
    disc(210, 268, 17, EGG)
    disc(260, 268, 17, EGG)
    # carrot lying across the top shelf
    poly([(420, 288), (560, 272), (560, 292), (420, 300)], CARROT)
    poly([(560, 272), (600, 252), (592, 282)], LEAF)
    poly([(560, 282), (606, 282), (588, 296)], LEAF)
    # pickle jar, right on the top shelf
    fill_rect(700, 200, 830, 300, JAR_GLASS)
    fill_rect(700, 200, 830, 214, (120, 160, 118))
    fill_rect(692, 186, 838, 202, (210, 59, 59))
    ellipse(735, 260, 16, 34, PICKLE)
    ellipse(775, 252, 16, 36, PICKLE)
    ellipse(812, 264, 14, 30, PICKLE)
    disc(735, 226, 5, (40, 70, 36))
    disc(775, 218, 5, (40, 70, 36))
    disc(812, 232, 5, (40, 70, 36))


def draw_milk():
    # shadow under the carton
    ellipse(250, 656, 110, 12, (10, 16, 44))
    # body: tall carton with a folded gable top
    poly([(150, 652), (150, 430), (185, 380), (315, 380), (350, 430),
          (350, 652)], MILK)
    # right-side shading
    poly([(315, 380), (350, 430), (350, 652), (312, 652), (312, 430)],
         MILK_SHADE)
    # gable fold lines + red cap
    thick_line(185, 380, 250, 352, 6, MILK_SHADE)
    thick_line(315, 380, 250, 352, 6, MILK_SHADE)
    fill_rect(232, 330, 268, 356, MILK_CAP)
    # blue label band
    fill_rect(150, 500, 350, 566, LABEL_BLUE)
    fill_rect(150, 500, 350, 508, (90, 150, 235))
    # milk-drop logo on the label (no text)
    disc(250, 533, 22, (255, 255, 255))
    poly([(250, 516), (264, 540), (236, 540)], (255, 255, 255))
    # determined face on the upper body
    disc(215, 440, 10, INK)
    disc(285, 440, 10, INK)
    thick_line(200, 424, 228, 432, 5, INK)   # left brow, angled down
    thick_line(300, 424, 272, 432, 5, INK)   # right brow, angled down
    thick_line(232, 470, 268, 470, 5, INK)   # firm mouth
    # arm holding the flashlight out to the right
    thick_line(348, 520, 398, 500, 18, MILK)
    # flashlight: dark cylinder + bright lens
    poly([(392, 486), (452, 472), (458, 494), (398, 508)], (52, 56, 72))
    disc(456, 483, 12, (255, 240, 160))
    disc(456, 483, 6, (255, 250, 210))
    # beam: wide soft cone, then a brighter core
    blend_poly([(458, 478), (458, 490), (790, 560), (790, 610),
                (458, 500), (458, 488)], BEAM, 0.16)
    blend_poly([(458, 481), (458, 487), (760, 540), (760, 585)],
               BEAM, 0.22)


def draw_cake():
    # shadow under the plate
    ellipse(800, 656, 105, 12, (10, 16, 44))
    # plate
    ellipse(800, 644, 96, 16, PLATE)
    ellipse(800, 640, 96, 14, (248, 250, 255))
    # slice: wedge leaning left, tip to the left, tall back on the right
    poly([(716, 632), (716, 540), (880, 470), (880, 632)], CAKE)
    # sponge layers
    poly([(716, 608), (880, 536), (880, 556), (716, 624)], CAKE_DARK)
    poly([(716, 560), (880, 500), (880, 516), (716, 576)], CAKE_DARK)
    # frosting on the slanted top
    poly([(716, 540), (880, 470), (880, 486), (716, 556)], FROST)
    # cherry on top
    disc(838, 462, 14, CHERRY)
    disc(834, 458, 4, (255, 120, 140))
    # nervous face on the slice, looking back left at the milk
    disc(748, 566, 9, INK)
    disc(782, 566, 9, INK)
    disc(745, 564, 3, (255, 255, 255))
    disc(779, 564, 3, (255, 255, 255))
    poly([(736, 592), (748, 586), (760, 592), (772, 586), (784, 592)],
         INK)  # wavy worried mouth
    # little sneaking legs under the slice, ending on the shelf
    thick_line(760, 644, 748, 656, 7, INK)
    thick_line(820, 644, 834, 656, 7, INK)
    # bindle: stick over the shoulder, sack hanging below its tip
    thick_line(868, 478, 930, 436, 6, (120, 84, 50))
    poly([(924, 440), (940, 440), (932, 452)], (120, 84, 50))
    disc(932, 466, 19, (240, 220, 160))
    disc(926, 460, 6, (200, 175, 110))
    # crumbs trailing behind the escape
    disc(690, 652, 5, CAKE_DARK)
    disc(668, 656, 4, CAKE_DARK)
    disc(646, 650, 3, CAKE_DARK)
    # motion lines behind the cake
    thick_line(690, 560, 660, 560, 4, (140, 165, 220))
    thick_line(694, 590, 668, 590, 4, (140, 165, 220))


def draw_shelf3_items():
    # jam jar, left on the bottom shelf
    fill_rect(280, 812, 380, 876, (176, 44, 52))
    fill_rect(280, 812, 380, 826, (210, 84, 92))
    fill_rect(272, 798, 388, 814, (222, 206, 170))
    disc(330, 852, 16, (120, 26, 34))
    # sauce bottle, middle
    poly([(480, 876), (480, 816), (492, 792), (528, 792), (540, 816),
          (540, 876)], (64, 128, 64))
    fill_rect(496, 778, 524, 794, (30, 30, 34))
    fill_rect(480, 836, 540, 852, (240, 230, 200))
    # yoghurt tub, right
    fill_rect(700, 828, 820, 876, (238, 240, 248))
    fill_rect(692, 816, 828, 830, (47, 111, 208))
    disc(760, 854, 14, (255, 255, 255))


def draw_eggs():
    # two eggs peeking over the bottom shelf edge, bottom-left
    ellipse(110, 852, 34, 44, EGG)
    ellipse(170, 856, 30, 40, EGG)
    # wide scared eyes
    disc(100, 840, 8, INK)
    disc(122, 840, 8, INK)
    disc(162, 844, 7, INK)
    disc(180, 844, 7, INK)
    disc(98, 838, 3, (255, 255, 255))
    disc(120, 838, 3, (255, 255, 255))
    disc(160, 842, 2, (255, 255, 255))
    disc(178, 842, 2, (255, 255, 255))
    # little "o" mouths
    disc(111, 868, 5, INK)
    disc(171, 870, 4, INK)


def draw_scene():
    draw_background()
    draw_bulb()
    draw_clock()
    draw_shelf1_items()
    draw_shelf(316)
    draw_milk()
    draw_cake()
    draw_shelf(656)
    draw_shelf3_items()
    draw_shelf(876)
    draw_eggs()


# ---------------------------------------------------------------- PNG
def png_bytes(rgb, w, h):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(h):
        raw.append(0)  # filter: none
        raw += rgb[y * w * 3:(y + 1) * w * 3]
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def main():
    draw_scene()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, "entry.png")
        with open(out_path, "wb") as f:
            f.write(png_bytes(buf, W, H))
    except OSError:
        out_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(out_dir, exist_ok=True)
        out_path = os.path.join(out_dir, "entry.png")
        with open(out_path, "wb") as f:
            f.write(png_bytes(buf, W, H))
    size = os.path.getsize(out_path)
    print("wrote %s (%d bytes, %dx%d)" % (out_path, size, W, H))
    assert size <= 1048576, "entry.png over the 1 MiB gate"


if __name__ == "__main__":
    main()
