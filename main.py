#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

Draws a square cartoon: an orange tabby sitting very upright and very
innocent beside a freshly tipped coffee mug, coffee pooling across the
table and a trail of coffee paw-prints leading straight to one damp paw.
Only the standard library and Pillow are used. Deterministic.
"""
import math
import os

from PIL import Image, ImageDraw, ImageFilter

W = H = 1024
SS = 2  # supersample factor, downscaled at the end for smooth edges


def sc(v):
    return v * SS


def box(x0, y0, x1, y1):
    return [sc(x0), sc(y0), sc(x1), sc(y1)]


def pts(seq):
    return [(sc(x), sc(y)) for x, y in seq]


class Canvas:
    def __init__(self):
        self.img = Image.new("RGB", (W * SS, H * SS), (253, 232, 200))
        self.d = ImageDraw.Draw(self.img, "RGBA")

    # -- helpers ---------------------------------------------------------
    def ellipse(self, x0, y0, x1, y1, fill, outline=None, width=1):
        self.d.ellipse(box(x0, y0, x1, y1), fill=fill,
                       outline=outline, width=int(sc(width)) if outline else 1)

    def circle(self, cx, cy, r, fill, outline=None, width=1):
        self.ellipse(cx - r, cy - r, cx + r, cy + r, fill, outline, width)

    def rrect(self, x0, y0, x1, y1, rad, fill, outline=None, width=1):
        self.d.rounded_rectangle(box(x0, y0, x1, y1), radius=sc(rad),
                                 fill=fill, outline=outline,
                                 width=int(sc(width)) if outline else 1)

    def poly(self, seq, fill, outline=None, width=1):
        self.d.polygon(pts(seq), fill=fill)
        if outline:
            self.d.line(pts(seq + [seq[0]]), fill=outline,
                        width=int(sc(width)), joint="curve")

    def line(self, seq, fill, width=4):
        self.d.line(pts(seq), fill=fill, width=int(sc(width)), joint="curve")
        for x, y in (seq[0], seq[-1]):
            self.circle(x, y, width / 2, fill)

    def arc(self, x0, y0, x1, y1, a0, a1, fill, width=4):
        self.d.arc(box(x0, y0, x1, y1), a0, a1, fill=fill,
                   width=int(sc(width)))

    def pieslice(self, x0, y0, x1, y1, a0, a1, fill):
        self.d.pieslice(box(x0, y0, x1, y1), a0, a1, fill=fill)

    def soft_shadow(self, cx, cy, rx, ry, alpha=90):
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.ellipse(box(cx - rx, cy - ry, cx + rx, cy + ry),
                   fill=(70, 35, 10, alpha))
        layer = layer.filter(ImageFilter.GaussianBlur(sc(14)))
        self.img.paste(Image.alpha_composite(
            self.img.convert("RGBA"), layer).convert("RGB"), (0, 0))
        self.d = ImageDraw.Draw(self.img, "RGBA")


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def background(c):
    # warm kitchen wall, vertical gradient
    top, mid, low = (255, 240, 205), (253, 216, 160), (248, 190, 128)
    for y in range(0, 720):
        t = y / 720
        col = lerp(top, mid, t * 2) if t < 0.5 else lerp(mid, low, (t - 0.5) * 2)
        c.d.line([(0, sc(y)), (sc(W), sc(y))], fill=col, width=SS + 1)
    # faint wall tiles
    for x in range(0, W + 1, 128):
        c.line([(x, 0), (x, 700)], (255, 255, 255, 55), 3)
    for y in range(0, 701, 128):
        c.line([(0, y), (W, y)], (255, 255, 255, 45), 3)
    # window light, upper right
    c.rrect(700, 56, 968, 330, 26, (255, 252, 235, 235), (190, 130, 80), 10)
    c.line([(834, 60), (834, 326)], (190, 130, 80), 8)
    c.line([(704, 193), (964, 193)], (190, 130, 80), 8)
    c.circle(895, 122, 34, (255, 205, 80))
    c.ellipse(728, 240, 820, 282, (255, 255, 255, 210))
    c.ellipse(770, 222, 850, 268, (255, 255, 255, 210))
    # little framed fish picture, upper left -- motive, framed
    c.rrect(56, 64, 252, 232, 14, (255, 250, 238), (150, 95, 55), 10)
    c.ellipse(96, 118, 196, 176, (90, 170, 190))
    c.poly([(192, 147), (228, 118), (228, 176)], (70, 145, 170))
    c.circle(122, 140, 7, (30, 45, 55))
    c.arc(96, 128, 140, 168, 300, 60, (70, 145, 170), 5)
    # hanging plant, top centre
    c.line([(512, 0), (512, 66)], (120, 85, 50), 5)
    c.poly([(466, 66), (558, 66), (540, 128), (484, 128)], (198, 96, 62))
    c.rrect(458, 56, 566, 82, 10, (170, 76, 48))
    for dx, dy, r in [(-38, -6, 26), (0, -22, 30), (38, -6, 26),
                      (-20, 14, 22), (22, 14, 22)]:
        c.circle(512 + dx, 58 + dy, r, (92, 160, 92))
    # table top and front edge
    for y in range(700, 930):
        t = (y - 700) / 230
        col = lerp((196, 128, 76), (160, 98, 54), t)
        c.d.line([(0, sc(y)), (sc(W), sc(y))], fill=col, width=SS + 1)
    c.d.rectangle(box(0, 930, W, H), fill=(128, 76, 42))
    c.line([(0, 700), (W, 700)], (255, 220, 170), 6)
    c.line([(0, 930), (W, 930)], (105, 60, 32), 6)
    for y in (772, 848):
        c.line([(0, y), (W, y)], (150, 92, 50, 130), 4)
    for x in (180, 520, 860):
        c.line([(x, 704), (x - 40, 926)], (150, 92, 50, 90), 4)


def coffee_spill(c):
    brown, dark, lite = (92, 50, 26), (66, 34, 16), (150, 92, 48)
    # main glossy pool spreading from the mug mouth toward the viewer
    c.ellipse(585, 772, 920, 888, brown)
    c.ellipse(625, 752, 880, 852, brown)
    c.ellipse(640, 800, 840, 868, dark)
    c.ellipse(655, 792, 790, 824, (255, 225, 190, 90))   # sheen
    c.ellipse(800, 838, 868, 858, (255, 225, 190, 70))
    # splash droplets flung toward the cat
    for x, y, r in [(566, 800, 13), (540, 838, 9), (588, 856, 8),
                    (520, 786, 7), (618, 736, 8), (918, 772, 9),
                    (934, 824, 7), (700, 906, 8)]:
        c.circle(x, y, r, brown)
        c.circle(x - r * 0.3, y - r * 0.3, max(2, r * 0.32),
                 (255, 230, 200, 160))
    # drip running over the front edge of the table
    c.rrect(742, 884, 776, 982, 16, brown)
    c.circle(759, 986, 17, brown)
    c.ellipse(748, 900, 760, 960, (255, 225, 190, 80))
def paw_trail(c):
    # the incriminating paw-print trail: spill -> cat (drawn last, on top)
    prints = [(590, 884, -16), (538, 912, 14), (492, 888, -12)]
    for x, y, ang in prints:
        a = math.radians(ang)
        c.ellipse(x - 17, y - 12, x + 17, y + 12, (92, 50, 26, 235))
        for k in (-1, 0, 1):
            tx = x + math.sin(a) * -22 + k * 15 * math.cos(a)
            ty = y - 22 * math.cos(a) + k * 6
            c.circle(tx, ty, 7, (92, 50, 26, 235))


def mug(c):
    teal, teal_d, teal_l = (28, 150, 160), (18, 112, 124), (84, 196, 204)
    c.soft_shadow(790, 806, 175, 34, 95)
    # handle, now sticking up in the air
    c.arc(752, 560, 922, 726, 180, 360, teal_d, 34)
    c.arc(752, 560, 922, 726, 180, 360, teal, 22)
    c.circle(752, 643, 16, teal)
    c.circle(922, 643, 16, teal)
    # body lying on its side, mouth to the left
    c.poly([(648, 648), (880, 622), (892, 792), (660, 812)], teal)
    c.poly([(648, 648), (880, 622), (886, 690), (652, 716)], teal_l)
    c.poly([(656, 756), (888, 736), (892, 792), (660, 812)], teal_d)
    # base (right end)
    c.ellipse(848, 618, 916, 798, teal_d)
    c.ellipse(866, 642, 906, 774, teal)
    # mouth (left end) with coffee still inside
    c.ellipse(612, 640, 692, 820, (245, 250, 250))
    c.ellipse(624, 654, 682, 806, (70, 38, 18))
    c.ellipse(634, 672, 668, 760, (110, 64, 32))
    # coffee pouring out of the mouth into the pool
    c.poly([(640, 770), (682, 786), (700, 842), (632, 848)], (92, 50, 26))
    c.ellipse(626, 828, 706, 866, (92, 50, 26))
    # white paw-print logo on the mug -- branding, apparently
    c.ellipse(738, 700, 788, 740, (255, 255, 255, 235))
    for x, y in [(732, 686), (754, 676), (778, 678), (796, 692)]:
        c.circle(x, y, 10, (255, 255, 255, 235))
    # highlight streak
    c.line([(690, 668), (848, 646)], (255, 255, 255, 120), 12)


def cat(c):
    orange, dark, cream = (246, 156, 58), (216, 108, 28), (255, 241, 214)
    pink, ink = (248, 150, 160), (58, 38, 30)
    c.soft_shadow(372, 884, 235, 42, 100)
    # tail curled neatly around the front, tip striped
    c.arc(168, 716, 590, 936, 15, 175, dark, 58)
    c.arc(168, 716, 590, 936, 15, 175, orange, 44)
    for a0 in (28, 52, 76):
        c.arc(168, 716, 590, 936, a0, a0 + 9, dark, 46)
    c.circle(182, 862, 24, orange)
    c.circle(566, 826, 27, cream)
    # haunches and upright body
    c.ellipse(196, 640, 350, 884, orange)
    c.ellipse(404, 640, 560, 884, orange)
    c.ellipse(232, 470, 528, 892, orange)
    c.ellipse(292, 560, 468, 884, cream)          # belly
    # body stripes
    for x, y in [(258, 580), (250, 648), (502, 580), (510, 648)]:
        c.arc(x - 42, y - 26, x + 42, y + 30, 20, 160, dark, 13)
    # front legs, paws placed very neatly together
    c.rrect(318, 668, 378, 880, 28, orange)
    c.rrect(386, 668, 446, 880, 28, orange)
    c.ellipse(306, 842, 386, 896, cream)          # left paw: clean
    c.ellipse(380, 842, 462, 896, cream)          # right paw: suspicious
    for x in (332, 356, 406, 430):
        c.line([(x, 856), (x, 884)], (210, 170, 130), 5)
    # coffee soaked into the right paw, still dripping
    c.ellipse(398, 856, 462, 896, (92, 50, 26, 235))
    c.circle(448, 902, 8, (92, 50, 26))
    c.circle(428, 912, 6, (92, 50, 26))
    # ears
    c.poly([(252, 356), (272, 196), (392, 282)], orange, dark, 5)
    c.poly([(508, 356), (488, 196), (368, 282)], orange, dark, 5)
    c.poly([(282, 326), (292, 238), (360, 292)], pink)
    c.poly([(478, 326), (468, 238), (400, 292)], pink)
    # head
    c.ellipse(222, 252, 538, 560, orange)
    c.ellipse(282, 408, 478, 560, cream)          # muzzle / chin
    # forehead stripes
    for x in (332, 380, 428):
        c.line([(x, 272), (x + (x - 380) // 6, 330)], dark, 14)
    c.arc(238, 372, 322, 440, 300, 80, dark, 12)
    c.arc(438, 372, 522, 440, 100, 240, dark, 12)
    # raised innocent brows
    c.arc(272, 330, 352, 386, 200, 330, dark, 10)
    c.arc(408, 330, 488, 386, 210, 340, dark, 10)
    # huge eyes, gaze averted up and away from the mug
    for cx in (318, 442):
        c.ellipse(cx - 46, 356, cx + 46, 462, (255, 255, 255))
        c.ellipse(cx - 46, 356, cx + 46, 462, None, ink, 5)
        c.circle(cx - 20, 392, 27, (64, 160, 96))       # iris, up-left
        c.circle(cx - 20, 392, 14, ink)                  # pupil
        c.circle(cx - 29, 381, 8, (255, 255, 255))
        c.circle(cx - 10, 404, 4, (255, 255, 255))
    # nose and a tiny whistling 'o' mouth
    c.poly([(362, 452), (398, 452), (380, 474)], (232, 96, 110))
    c.line([(380, 474), (380, 488)], ink, 5)
    c.ellipse(362, 488, 398, 526, (120, 60, 55))
    c.ellipse(362, 488, 398, 526, None, ink, 5)
    c.ellipse(371, 496, 389, 516, (70, 32, 30))
    # blush and whiskers
    c.ellipse(248, 452, 318, 492, (250, 150, 140, 110))
    c.ellipse(442, 452, 512, 492, (250, 150, 140, 110))
    for dy, tilt in [(-14, -10), (4, 0), (22, 12)]:
        c.line([(292, 466 + dy), (176, 458 + dy + tilt)], (255, 255, 255, 220), 5)
        c.line([(468, 466 + dy), (584, 458 + dy + tilt)], (255, 255, 255, 220), 5)
    # tilted halo, because of course
    c.arc(292, 150, 472, 226, 0, 360, (240, 190, 60), 15)
    c.arc(292, 150, 472, 226, 180, 330, (255, 222, 120), 7)


def music_notes(c):
    ink = (40, 110, 120)
    # two notes drifting from the whistling mouth, away from the scene
    for x, y, s in [(150, 520, 1.0), (96, 428, 0.78)]:
        c.ellipse(x - 22 * s, y - 15 * s, x + 22 * s, y + 15 * s, ink)
        c.line([(x + 19 * s, y - 4 * s), (x + 19 * s, y - 78 * s)], ink, 8 * s)
        c.poly([(x + 19 * s, y - 78 * s), (x + 52 * s, y - 62 * s),
                (x + 52 * s, y - 34 * s), (x + 19 * s, y - 50 * s)], ink)



def main():
    c = Canvas()
    background(c)
    coffee_spill(c)
    mug(c)
    cat(c)
    paw_trail(c)
    music_notes(c)
    img = c.img.resize((W, H), Image.LANCZOS)
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        img.save(out, "PNG", optimize=True)
    except OSError:
        img.save("entry.png", "PNG", optimize=True)


if __name__ == "__main__":
    main()
