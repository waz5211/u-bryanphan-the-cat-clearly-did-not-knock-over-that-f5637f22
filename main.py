#!/usr/bin/env python3
"""The cat clearly did not knock over that mug.

Pure-stdlib renderer: a small span-based rasterizer (ellipses, polygons,
rounded rects, thick lines, alpha blending) drawn at 2x supersampling,
box-downscaled to 1024x1024, and encoded as PNG with zlib + struct.
No third-party imports, so it runs under `python3 -P -s` anywhere.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image edge, in pixels
SS = 2               # supersampling factor while drawing

# --- palette -------------------------------------------------------------
OUTLINE = (74, 44, 28)
ORANGE = (240, 145, 55)
ORANGE_D = (210, 106, 36)
ORANGE_L = (252, 180, 98)
CREAM = (255, 238, 210)
PINK = (245, 150, 150)
BLUSH = (248, 170, 150)
TEAL = (28, 140, 150)
TEAL_D = (17, 102, 116)
TEAL_L = (96, 194, 198)
COFFEE = (92, 52, 30)
COFFEE_L = (142, 92, 56)
GOLD = (250, 200, 60)
GOLD_L = (255, 228, 140)
WHITE = (255, 255, 255)
BLACK = (35, 25, 22)
GREEN = (70, 160, 95)
SHADOW = (90, 55, 35)


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """RGB pixel buffer; all drawing coords are in final-image space."""

    def __init__(self, size, scale):
        self.s = scale
        self.w = size * scale
        self.h = size * scale
        self.buf = bytearray(self.w * self.h * 3)

    # -- low level --------------------------------------------------------
    def _span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        base = (y * self.w + x0) * 3
        if alpha >= 1.0:
            self.buf[base:base + (x1 - x0) * 3] = bytes(color) * (x1 - x0)
        else:
            inv = 1.0 - alpha
            r, g, b = color
            buf = self.buf
            for i in range(base, base + (x1 - x0) * 3, 3):
                buf[i] = int(buf[i] * inv + r * alpha)
                buf[i + 1] = int(buf[i + 1] * inv + g * alpha)
                buf[i + 2] = int(buf[i + 2] * inv + b * alpha)

    def _rows(self, y0, y1):
        return range(max(0, int(math.floor(y0))), min(self.h, int(math.ceil(y1))))

    # -- shapes -----------------------------------------------------------
    def rect(self, x0, y0, x1, y1, color, alpha=1.0):
        s = self.s
        for y in self._rows(y0 * s, y1 * s):
            self._span(y, round(x0 * s), round(x1 * s), color, alpha)

    def gradient(self, y0, y1, top, bottom):
        s = self.s
        rows = list(self._rows(y0 * s, y1 * s))
        for i, y in enumerate(rows):
            t = i / max(1, len(rows) - 1)
            self._span(y, 0, self.w, lerp(top, bottom, t))

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        s = self.s
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        for y in self._rows(cy - ry, cy + ry):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._span(y, round(cx - dx), round(cx + dx), color, alpha)

    def ring(self, cx, cy, rx, ry, thick, color, alpha=1.0):
        s = self.s
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        irx, iry = rx - thick * s, ry - thick * s
        for y in self._rows(cy - ry, cy + ry):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            x0, x1 = round(cx - dx), round(cx + dx)
            idy = (y + 0.5 - cy) / iry if iry > 0 else 2.0
            if abs(idy) < 1.0 and irx > 0:
                idx = irx * math.sqrt(1.0 - idy * idy)
                self._span(y, x0, round(cx - idx), color, alpha)
                self._span(y, round(cx + idx), x1, color, alpha)
            else:
                self._span(y, x0, x1, color, alpha)

    def polygon(self, points, color, alpha=1.0):
        s = self.s
        pts = [(x * s, y * s) for x, y in points]
        ys = [p[1] for p in pts]
        n = len(pts)
        for y in self._rows(min(ys), max(ys)):
            scan = y + 0.5
            hits = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= scan < y2) or (y2 <= scan < y1):
                    hits.append(x1 + (scan - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(y, round(hits[i]), round(hits[i + 1]), color, alpha)

    def line(self, p1, p2, width, color, alpha=1.0):
        (x1, y1), (x2, y2) = p1, p2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color, alpha)
        self.ellipse(x1, y1, width / 2, width / 2, color, alpha)
        self.ellipse(x2, y2, width / 2, width / 2, color, alpha)

    def polyline(self, points, width, color, alpha=1.0):
        for i in range(len(points) - 1):
            self.line(points[i], points[i + 1], width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 6))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, width, color, alpha)

    def rounded_rect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        s = self.s
        for y in self._rows(y0 * s, y1 * s):
            yy = (y + 0.5) / s
            inset = 0.0
            if yy < y0 + r:
                d = r - (yy - y0)
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            elif yy > y1 - r:
                d = r - (y1 - yy)
                inset = r - math.sqrt(max(0.0, r * r - d * d))
            self._span(y, round((x0 + inset) * s), round((x1 - inset) * s),
                       color, alpha)

    # -- output -----------------------------------------------------------
    def downscaled(self):
        """Box-average the supersampled buffer down to final size."""
        s, w = self.s, self.w
        out_w = w // s
        out = bytearray(out_w * out_w * 3)
        buf = self.buf
        area = s * s
        for y in range(out_w):
            for x in range(out_w):
                r = g = b = 0
                for dy in range(s):
                    base = ((y * s + dy) * w + x * s) * 3
                    for dx in range(s):
                        i = base + dx * 3
                        r += buf[i]
                        g += buf[i + 1]
                        b += buf[i + 2]
                o = (y * out_w + x) * 3
                out[o] = r // area
                out[o + 1] = g // area
                out[o + 2] = b // area
        return bytes(out)


# --- tiny 5x7 bitmap font (only the letters the sign needs) ---------------
FONT = {
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    " ": ("00000",) * 7,
}


def draw_text(c, text, x, y, scale, color):
    for ch in text:
        glyph = FONT[ch]
        for row, bits in enumerate(glyph):
            for col, bit in enumerate(bits):
                if bit == "1":
                    c.rect(x + col * scale, y + row * scale,
                           x + (col + 1) * scale, y + (row + 1) * scale, color)
        x += 6 * scale


def paw_print(c, cx, cy, scale, color, alpha):
    c.ellipse(cx, cy, 16 * scale, 13 * scale, color, alpha)
    for dx, dy in ((-20, -14), (-7, -20), (7, -20), (20, -14)):
        c.ellipse(cx + dx * scale, cy + dy * scale,
                  6.5 * scale, 8.5 * scale, color, alpha)


def sparkle(c, cx, cy, r, color):
    c.polygon([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28), (cx + r, cy),
               (cx + r * 0.28, cy + r * 0.28), (cx, cy + r),
               (cx - r * 0.28, cy + r * 0.28), (cx - r, cy),
               (cx - r * 0.28, cy - r * 0.28)], color)


def draw_scene(c):
    # Room: warm wall over a wooden table.
    c.gradient(0, 692, (255, 238, 208), (250, 206, 162))
    c.gradient(692, SIZE, (178, 118, 74), (138, 84, 48))
    c.rect(0, 686, SIZE, 696, (120, 72, 42))
    for y in (772, 856, 944):
        c.rect(0, y, SIZE, y + 4, (128, 78, 46), alpha=0.55)
    for x, y in ((180, 696), (560, 776), (880, 696), (330, 860), (720, 948)):
        c.rect(x, y, x + 4, y + 76, (128, 78, 46), alpha=0.45)

    # Window with morning sun, top left.
    c.rounded_rect(56, 76, 264, 308, 18, OUTLINE)
    c.rounded_rect(66, 86, 254, 298, 12, (196, 228, 240))
    c.ellipse(205, 140, 34, 34, GOLD)
    c.ellipse(112, 150, 34, 16, WHITE, alpha=0.85)  # clouds, kept inside
    c.ellipse(138, 138, 24, 14, WHITE, alpha=0.85)
    c.polygon([(66, 298), (66, 258), (140, 232), (205, 262), (254, 244),
               (254, 298)], (150, 200, 150))  # hills clipped to the pane
    c.rect(154, 86, 166, 298, CREAM)
    c.rect(66, 186, 254, 198, CREAM)

    # Framed sign pleading innocence, top right.
    c.rounded_rect(692, 78, 948, 272, 14, OUTLINE)
    c.rounded_rect(704, 90, 936, 260, 8, CREAM)
    draw_text(c, "NOT ME", 712, 118, 6, OUTLINE)
    paw_print(c, 820, 222, 1.0, ORANGE_D, 0.85)

    # Soft shadow under the cat.
    c.ellipse(400, 862, 235, 38, SHADOW, alpha=0.28)

    # Tail curled around the front, striped.
    tail = [(262, 792), (208, 842), (292, 886), (468, 888), (562, 852)]
    c.polyline(tail, 64, OUTLINE)
    c.polyline(tail, 52, ORANGE)
    for p1, p2 in (((238, 822), (262, 862)), ((330, 862), (336, 902)),
                   ((440, 862), (446, 902)), ((528, 830), (548, 866))):
        c.line(p1, p2, 13, ORANGE_D)

    # Body, sitting bolt upright like a furry statue of virtue.
    c.ellipse(395, 648, 174, 200, OUTLINE)
    c.ellipse(395, 648, 165, 191, ORANGE)
    for hx in (262, 528):  # haunches
        c.ellipse(hx, 762, 80, 96, OUTLINE)
        c.ellipse(hx, 762, 71, 87, ORANGE)
    c.ellipse(395, 668, 96, 136, CREAM)  # chest
    for p1, p2 in (((248, 600), (292, 622)), ((244, 662), (290, 676)),
                   ((542, 600), (498, 622)), ((546, 662), (500, 676))):
        c.line(p1, p2, 14, ORANGE_D)  # flank stripes

    # Front legs planted neatly side by side.
    for x0 in (316, 412):
        c.rounded_rect(x0 - 5, 580, x0 + 65, 826, 30, OUTLINE)
        c.rounded_rect(x0, 585, x0 + 60, 821, 26, ORANGE)
    c.ellipse(346, 834, 48, 27, OUTLINE)
    c.ellipse(346, 832, 42, 22, CREAM)
    # The right paw is, coincidentally, damp and coffee-stained.
    c.ellipse(442, 834, 48, 27, OUTLINE)
    c.ellipse(442, 832, 42, 22, (198, 152, 112))
    for dx, dy in ((-24, -6), (2, -12), (26, -4), (12, 8)):
        c.ellipse(442 + dx, 832 + dy, 7, 5, COFFEE, alpha=0.8)
    for px in (346, 442):
        c.line((px - 14, 822), (px - 14, 840), 4, OUTLINE)
        c.line((px + 14, 822), (px + 14, 840), 4, OUTLINE)

    # Ears.
    for ear, inner in ((((282, 306), (298, 186), (398, 248)),
                        ((306, 288), (316, 218), (372, 254))),
                       (((508, 306), (492, 186), (392, 248)),
                        ((484, 288), (474, 218), (418, 254)))):
        c.polygon(ear, OUTLINE)
        cx = sum(p[0] for p in ear) / 3
        cy = sum(p[1] for p in ear) / 3
        c.polygon([(cx + (x - cx) * 0.88, cy + (y - cy) * 0.88)
                   for x, y in ear], ORANGE)
        c.polygon(inner, PINK)

    # Head.
    c.ellipse(395, 382, 159, 149, OUTLINE)
    c.ellipse(395, 382, 150, 140, ORANGE)
    for p1, p2 in (((395, 252), (395, 292)), ((348, 258), (356, 298)),
                   ((442, 258), (434, 298)), ((262, 392), (300, 402)),
                   ((262, 432), (300, 434)), ((528, 392), (490, 402)),
                   ((528, 432), (490, 434))):
        c.line(p1, p2, 13, ORANGE_D)  # forehead + cheek stripes
    c.ellipse(395, 454, 89, 57, CREAM)  # muzzle
    c.ellipse(292, 452, 30, 18, BLUSH, alpha=0.65)
    c.ellipse(498, 452, 30, 18, BLUSH, alpha=0.65)

    # Wide innocent eyes, glancing up and away from the evidence.
    for ex in (338, 452):
        c.ellipse(ex, 380, 40, 48, OUTLINE)
        c.ellipse(ex, 380, 35, 43, WHITE)
        c.ellipse(ex + 11, 366, 20, 27, GREEN)
        c.ellipse(ex + 13, 364, 10, 18, BLACK)
        c.ellipse(ex + 7, 352, 6, 8, WHITE)
        c.arc(ex, 330, 42, 26, math.pi * 1.15, math.pi * 1.85, 7, OUTLINE)

    # Nose and a small whistling "o" of a mouth.
    c.polygon([(377, 432), (413, 432), (395, 452)], PINK)
    c.line((395, 452), (410, 466), 5, OUTLINE)
    c.ring(430, 474, 14, 17, 6, OUTLINE)
    for p1, p2 in (((322, 446), (232, 430)), ((320, 464), (236, 468)),
                   ((468, 446), (558, 430)), ((470, 464), (554, 468))):
        c.line(p1, p2, 4, (130, 96, 72))  # whiskers

    # Halo, freshly polished.
    c.ellipse(395, 140, 128, 42, GOLD, alpha=0.30)
    c.ring(395, 140, 94, 28, 16, GOLD)
    c.arc(395, 140, 86, 21, math.pi * 1.05, math.pi * 1.75, 6, GOLD_L)
    sparkle(c, 268, 118, 20, GOLD)
    sparkle(c, 528, 104, 15, GOLD)
    sparkle(c, 498, 196, 12, GOLD_L)

    # Coffee pool spreading from the fallen mug.
    c.ellipse(798, 898, 208, 52, COFFEE)
    c.ellipse(782, 890, 168, 40, COFFEE_L)
    c.ellipse(720, 880, 62, 11, (196, 150, 105), alpha=0.8)
    for dx, dy, r in ((-228, 6, 12), (216, -18, 10), (178, 34, 8),
                      (-150, 42, 9), (60, 52, 7)):
        c.ellipse(798 + dx, 898 + dy, r, r * 0.6, COFFEE)

    # A trail of paw prints leads, somehow, to the damp paw.
    for cx, cy, sc, a in ((606, 940, 1.05, 0.85), (548, 916, 1.0, 0.7),
                          (498, 942, 0.95, 0.55), (462, 912, 0.9, 0.45)):
        paw_print(c, cx, cy, sc, COFFEE, a)

    # The mug, lying on its side, handle up, dignity gone.
    c.ellipse(762, 868, 152, 30, SHADOW, alpha=0.25)
    c.arc(752, 706, 88, 58, math.pi, math.pi * 2, 36, OUTLINE)
    c.arc(752, 706, 88, 58, math.pi, math.pi * 2, 26, TEAL_D)
    c.ellipse(666, 778, 42, 82, OUTLINE)      # mug base
    c.ellipse(666, 778, 35, 75, TEAL_D)
    c.polygon([(664, 698), (850, 692), (850, 858), (664, 852)], OUTLINE)
    c.polygon([(670, 706), (844, 700), (844, 850), (670, 844)], TEAL)
    c.polygon([(676, 716), (838, 711), (838, 736), (676, 741)], TEAL_L)
    c.polygon([(700, 706), (726, 705), (726, 845), (700, 844)], TEAL_D)
    c.ellipse(848, 776, 42, 83, OUTLINE)      # rim
    c.ellipse(848, 776, 36, 76, CREAM)
    c.ellipse(850, 776, 27, 64, COFFEE)       # last of the coffee
    c.ellipse(843, 742, 10, 24, COFFEE_L)
    c.line((856, 848), (862, 886), 11, COFFEE)  # final drip
    c.ellipse(863, 892, 9, 7, COFFEE)



def encode_png(rgb, size):
    raw = b"".join(b"\x00" + rgb[y * size * 3:(y + 1) * size * 3]
                   for y in range(size))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    canvas = Canvas(SIZE, SS)
    draw_scene(canvas)
    png = encode_png(canvas.downscaled(), SIZE)

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as fh:
            fh.write(png)
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(png)


if __name__ == "__main__":
    main()
