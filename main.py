#!/usr/bin/env python3
"""Deny Everything: a golden retriever editorial cartoon, drawn from scratch.

Pure standard library. Renders at 2x and box-downsamples to a 1024x1024 PNG
written to /output/entry.png (fallback: ./output/entry.png).
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for anti-aliased edges

INK = (62, 39, 35)
WALL = (246, 231, 205)
WALL_LOW = (238, 214, 178)
FLOOR = (176, 122, 79)
FLOOR_DARK = (148, 98, 60)
RUG = (214, 96, 77)
RUG_IN = (240, 205, 160)
SOFA = (23, 97, 107)
SOFA_LIGHT = (35, 122, 133)
SOFA_DARK = (15, 72, 82)
FLUFF = (255, 253, 247)
FLUFF_SHADE = (222, 216, 205)
GOLD = (232, 164, 76)
GOLD_DARK = (196, 127, 46)
GOLD_LIGHT = (246, 196, 116)
CREAM = (255, 238, 205)
COLLAR = (196, 48, 49)
TAG = (250, 204, 72)


class Canvas:
    def __init__(self):
        self.w = W * SS
        self.h = H * SS
        self.px = bytearray(self.w * self.h * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        row = y * self.w * 3
        self.px[row + x0 * 3: row + (x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self.span(y, x0 * SS, x1 * SS, color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(self.h, int(max(ys)) + 1)):
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], color)

    def ellipse(self, cx, cy, rx, ry, color):
        for y in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = ((y / SS) - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, (cx - dx) * SS, (cx + dx) * SS, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)

    def line(self, x1, y1, x2, y2, width, color):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)

    def polyline(self, pts, width, color, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], width, color)

    def curve(self, p0, p1, p2, width, color):
        pts = []
        for i in range(41):
            t = i / 40
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.polyline(pts, width, color)

    def ellipse_outline(self, cx, cy, rx, ry, width, color, a0=0, a1=360):
        steps = 90
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, width, color)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, width=7):
        self.ellipse(cx, cy, rx + width / 2, ry + width / 2, INK)
        self.ellipse(cx, cy, rx, ry, fill)

    def outlined_rrect(self, x0, y0, x1, y1, r, fill, width=7):
        self.rrect(x0 - width / 2, y0 - width / 2, x1 + width / 2,
                   y1 + width / 2, r + width / 2, INK)
        self.rrect(x0, y0, x1, y1, r, fill)

    def outlined_polygon(self, pts, fill, width=7):
        self.polygon(pts, fill)
        self.polyline(pts, width, INK, close=True)


def puff(c, cx, cy, r, seed=0):
    """One cloud of cushion stuffing: shaded rim, white lobes."""
    rng = random.Random(seed)
    lobes = []
    for _ in range(6):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(0, r * 0.55)
        lobes.append((cx + d * math.cos(a), cy + d * math.sin(a) * 0.7,
                      r * rng.uniform(0.45, 0.7)))
    for x, y, lr in lobes:
        c.circle(x, y + 3, lr, FLUFF_SHADE)
    for x, y, lr in lobes:
        c.circle(x, y, lr, FLUFF)


FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "X": ["10001", "01010", "00100", "00100", "00100", "01010", "10001"],
    "Y": ["10001", "01010", "00100", "00100", "00100", "00100", "00100"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
}


def draw_text(c, text, cx, y, scale, color):
    width = len(text) * 6 * scale - scale
    x = cx - width / 2
    for ch in text:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    c.rect(x + gx * scale, y + gy * scale,
                           x + (gx + 1) * scale, y + (gy + 1) * scale, color)
        x += 6 * scale


def draw(c):
    # --- room -------------------------------------------------------------
    c.rect(0, 0, W, 712, WALL)
    c.rect(0, 640, W, 712, WALL_LOW)
    c.line(0, 640, W, 640, 5, (214, 184, 140))
    c.rect(0, 712, W, H, FLOOR)
    for i, y in enumerate(range(748, H, 56)):
        c.line(0, y, W, y, 4, FLOOR_DARK)
        for x in range((i * 173) % 340, W, 340):
            c.line(x, y - 56, x, y, 4, FLOOR_DARK)
    c.ellipse(512, 892, 452, 118, RUG)
    c.ellipse(512, 892, 404, 96, RUG_IN)
    c.ellipse(512, 892, 330, 72, RUG)

    # tilted picture of the sofa in happier times
    frame = [(96, 108), (330, 82), (352, 268), (118, 296)]
    c.outlined_polygon(frame, (255, 250, 238), 9)
    c.polygon([(122, 132), (308, 110), (324, 246), (140, 270)], (199, 226, 224))
    c.rrect(168, 168, 292, 224, 16, SOFA)
    c.rrect(156, 196, 306, 238, 14, SOFA_LIGHT)
    c.line(196, 196, 196, 232, 5, SOFA_DARK)
    c.line(262, 192, 262, 230, 5, SOFA_DARK)
    puff(c, 452, 120, 26, seed=41)          # one escapee already airborne
    puff(c, 520, 196, 18, seed=42)

    # --- sofa -------------------------------------------------------------
    for x in (168, 818):
        c.outlined_rrect(x, 792, x + 38, 852, 8, (92, 58, 40), 6)
    c.outlined_rrect(108, 352, 916, 700, 78, SOFA, 9)
    c.outlined_rrect(146, 392, 408, 618, 44, SOFA_LIGHT, 7)
    c.outlined_rrect(616, 392, 878, 618, 44, SOFA_LIGHT, 7)
    c.circle(277, 505, 10, SOFA_DARK)
    c.circle(747, 505, 10, SOFA_DARK)
    # the burst centre back-cushion: torn shell behind the dog
    c.outlined_polygon(
        [(408, 400), (470, 452), (512, 408), (560, 458), (616, 402),
         (624, 618), (400, 618)], SOFA_DARK, 7)
    # torn seams gaping either side of the dog, stuffing escaping
    c.outlined_polygon([(404, 452), (352, 500), (398, 528), (358, 586),
                        (410, 606)], SOFA_DARK, 6)
    c.outlined_polygon([(620, 452), (672, 500), (626, 528), (666, 586),
                        (614, 606)], SOFA_DARK, 6)
    puff(c, 368, 540, 34, seed=61)
    puff(c, 656, 540, 34, seed=62)
    c.outlined_rrect(128, 636, 896, 818, 46, SOFA, 9)
    c.outlined_rrect(146, 652, 392, 760, 34, SOFA_LIGHT, 7)
    c.outlined_rrect(632, 652, 878, 760, 34, SOFA_LIGHT, 7)
    c.outlined_rrect(72, 516, 222, 796, 58, SOFA, 9)
    c.outlined_rrect(802, 516, 952, 796, 58, SOFA, 9)
    c.ellipse_outline(147, 574, 52, 40, 6, SOFA_DARK)
    c.ellipse_outline(877, 574, 52, 40, 6, SOFA_DARK)

    # --- exploded cushion: fluff mound + torn fabric flaps ----------------
    for i, (x, y, r) in enumerate([
            (318, 668, 66), (404, 700, 78), (512, 714, 86), (620, 700, 78),
            (706, 668, 66), (362, 630, 56), (662, 630, 56), (512, 648, 68),
            (300, 730, 58), (724, 730, 58)]):
        puff(c, x, y, r, seed=100 + i)
    flap_l = [(372, 616), (282, 578), (318, 650), (248, 660), (322, 706),
              (276, 762), (388, 738)]
    flap_r = [(652, 616), (742, 578), (706, 650), (776, 660), (702, 706),
              (748, 762), (636, 738)]
    flap_f = [(420, 740), (462, 812), (512, 760), (562, 816), (604, 740),
              (512, 784)]
    for flap in (flap_l, flap_r, flap_f):
        c.outlined_polygon(flap, SOFA_DARK, 7)
        for x, y in flap[1:-1:2]:
            puff(c, x, y, 20, seed=int(x))

    # --- tail (proud, unbothered, lightly frosted) ------------------------
    c.curve((640, 700), (792, 720), (830, 610), 54, GOLD_DARK)
    c.curve((640, 700), (792, 720), (830, 610), 40, GOLD)
    puff(c, 828, 606, 30, seed=7)

    # --- dog body, enthroned on the wreckage -------------------------------
    c.outlined_ellipse(384, 692, 98, 100, GOLD, 8)    # haunches in the fluff
    c.outlined_ellipse(640, 692, 98, 100, GOLD, 8)
    c.outlined_ellipse(512, 596, 156, 176, GOLD, 8)   # torso
    c.ellipse(512, 628, 94, 132, CREAM)               # chest
    for x in (452, 572):                              # front legs, ramrod
        c.outlined_rrect(x - 30, 630, x + 30, 772, 28, GOLD_LIGHT, 7)
    for x in (452, 572):                              # paws planted in fluff
        c.outlined_ellipse(x, 784, 52, 30, CREAM, 7)
        c.line(x - 18, 772, x - 18, 792, 5, INK)
        c.line(x + 14, 772, x + 14, 792, 5, INK)
    puff(c, 330, 756, 48, seed=21)                    # stuffing spilling over
    puff(c, 694, 756, 48, seed=22)                    # the seat's front edge
    puff(c, 512, 820, 44, seed=23)
    puff(c, 404, 812, 38, seed=24)
    puff(c, 622, 812, 38, seed=25)

    # collar + tag
    c.curve((408, 500), (512, 566), (616, 500), 30, COLLAR)
    c.circle(512, 556, 24, INK)
    c.circle(512, 556, 19, TAG)
    c.circle(512, 548, 5, INK)

    # --- head -------------------------------------------------------------
    ear_l = [(404, 292), (338, 330), (330, 470), (372, 548), (428, 512),
              (420, 380)]
    ear_r = [(620, 292), (686, 330), (694, 470), (652, 548), (596, 512),
              (604, 380)]
    c.outlined_polygon(ear_l, GOLD_DARK, 8)
    c.outlined_polygon(ear_r, GOLD_DARK, 8)
    c.curve((372, 360), (356, 450), (386, 516), 7, (160, 98, 34))
    c.curve((652, 360), (668, 450), (638, 516), 7, (160, 98, 34))
    c.outlined_ellipse(512, 392, 158, 146, GOLD, 8)
    c.ellipse(512, 330, 118, 74, GOLD_LIGHT)          # forehead sheen
    puff(c, 512, 244, 44, seed=31)                    # fluff wig, exhibit A
    puff(c, 448, 262, 28, seed=32)
    puff(c, 578, 260, 28, seed=33)

    # muzzle, nose, smug little smile
    c.outlined_ellipse(512, 462, 92, 64, CREAM, 7)
    c.outlined_ellipse(512, 434, 36, 25, (52, 36, 34), 6)
    c.ellipse(500, 426, 12, 7, (140, 110, 104))
    puff(c, 556, 420, 17, seed=34)                    # evidence, on the nose
    c.line(512, 458, 512, 478, 6, INK)
    c.curve((512, 478), (486, 502), (452, 492), 7, INK)
    c.curve((512, 478), (540, 504), (578, 490), 7, INK)

    # eyes: wide, innocent, looking anywhere but at the cushion
    for x in (448, 576):
        c.outlined_ellipse(x, 378, 30, 34, (255, 255, 255), 6)
        c.circle(x - 12, 366, 13, INK)                # pupils up-left, away
        c.circle(x - 17, 360, 4, (255, 255, 255))
    c.curve((414, 322), (448, 304), (484, 320), 9, GOLD_DARK)   # raised brows
    c.curve((540, 320), (576, 304), (610, 322), 9, GOLD_DARK)
    c.ellipse(404, 448, 26, 16, (244, 168, 130))      # cheek blush
    c.ellipse(620, 448, 26, 16, (244, 168, 130))
    for x, y in ((486, 470), (470, 484), (538, 470), (554, 484)):
        c.circle(x, y, 3, GOLD_DARK)                  # whisker dots

    # the cushion's torn cover, draped over the right armrest like a flag
    c.outlined_polygon([(806, 512), (884, 486), (940, 528), (912, 612),
                        (876, 566), (848, 640), (818, 572)], SOFA_DARK, 7)
    puff(c, 872, 520, 30, seed=71)
    puff(c, 852, 606, 24, seed=72)

    # --- scattered evidence ------------------------------------------------
    rng = random.Random(20261215)
    for i in range(26):
        x = rng.uniform(70, 954)
        y = rng.uniform(806, 986)
        if 400 < x < 624 and y < 900:
            continue
        puff(c, x, y, rng.uniform(16, 36), seed=200 + i)
    puff(c, 150, 540, 34, seed=51)                    # on both armrests
    puff(c, 876, 540, 34, seed=52)
    puff(c, 262, 660, 30, seed=53)
    puff(c, 762, 660, 30, seed=54)
    puff(c, 120, 846, 38, seed=55)
    puff(c, 906, 852, 38, seed=56)
    # the cushion's zipper, retired to the rug
    c.polyline([(700, 928), (782, 906), (856, 934)], 10, SOFA_DARK)
    c.polyline([(700, 928), (782, 906), (856, 934)], 4, (200, 200, 200))
    c.outlined_rrect(848, 922, 880, 950, 6, (170, 170, 170), 5)
    c.circle(300, 918, 12, SOFA_DARK)                 # a lone button
    c.circle(296, 914, 3, FLUFF)
    c.circle(304, 922, 3, FLUFF)

    # --- the denial --------------------------------------------------------
    bubble = [(588, 64), (972, 64), (972, 216), (588, 216)]
    c.polygon([(640, 216), (596, 292), (700, 216)], FLUFF)
    c.polyline([(640, 216), (596, 292)], 7, INK)
    c.polyline([(700, 216), (596, 292)], 7, INK)
    c.outlined_rrect(588, 64, 972, 216, 42, FLUFF, 8)
    draw_text(c, "IT EXPLODED.", 780, 92, 5, INK)
    draw_text(c, "I SAVED YOU.", 780, 148, 5, COLLAR)


def downsample(c):
    out = bytearray(W * H * 3)
    src = c.px
    sw = c.w * 3
    for y in range(H):
        r0 = (2 * y) * sw
        r1 = r0 + sw
        base = y * W * 3
        for x in range(W):
            i = x * 6
            o = base + x * 3
            for ch in range(3):
                out[o + ch] = (src[r0 + i + ch] + src[r0 + i + 3 + ch] +
                               src[r1 + i + ch] + src[r1 + i + 3 + ch] + 2) // 4
    return out


def write_png(path, pixels):
    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = b"".join(b"\x00" + bytes(pixels[y * W * 3:(y + 1) * W * 3])
                   for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    canvas = Canvas()
    draw(canvas)
    pixels = downsample(canvas)
    out_dir = "/output" if os.path.isdir("/output") else "output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path, pixels)
    print(f"wrote {path}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
