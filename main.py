#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy - art-jam entry (account B).

Deterministic pure-stdlib PNG writer (zlib + struct only). Draws a small
teal robot with an antenna and a happy closed-eye smile, holding a tiny
espresso cup one-handed up near its cheek, in a cozy cafe-window scene
with warm amber light. Teal + amber palette.

Writes $MAKEFUN_OUTPUT_DIR/entry.png if set, else /output/entry.png.
Output is exactly 1024x1024, byte-identical across runs (no randomness,
no timestamps in the PNG).
"""

import os
import struct
import zlib

W = H = 1024


# ---------------------------------------------------------------- PNG encoder
def _chunk(kind, data):
    c = struct.pack(">I", len(data)) + kind + data
    c += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return c


def write_png(path, rgb):
    """rgb: bytes of W*H*3, rows top to bottom, filter None per row."""
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- raster canvas
class Canvas:
    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = c

    def blend(self, x, y, c, a):
        """Alpha-blend colour c (0..255 tuple) over pixel at a (0..1)."""
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - a) + c[k] * a)

    def fill_rect(self, x0, y0, x1, y1, c):
        x0 = max(0, x0); y0 = max(0, y0)
        x1 = min(self.w, x1); y1 = min(self.h, y1)
        for y in range(y0, y1):
            base = (y * self.w + x0) * 3
            row = bytes(c) * (x1 - x0)
            self.px[base:base + (x1 - x0) * 3] = row

    def vgrad(self, y0, y1, c_top, c_bot, steps=24):
        """Smooth vertical gradient in a few flat steps (keeps PNG small)."""
        for s in range(steps):
            t0 = s / steps
            t1 = (s + 1) / steps
            ya = y0 + int((y1 - y0) * t0)
            yb = y0 + int((y1 - y0) * t1)
            c = tuple(int(c_top[k] + (c_bot[k] - c_top[k]) * (t0 + t1) / 2)
                      for k in range(3))
            self.fill_rect(0, ya, self.w, yb, c)

    def disc(self, cx, cy, r, c):
        """Filled circle."""
        r2 = r * r
        for y in range(cy - r, cy + r + 1):
            dy = y - cy
            dx = int((r2 - dy * dy) ** 0.5) if abs(dy) <= r else -1
            if dx >= 0:
                self.fill_rect(cx - dx, y, cx + dx + 1, y + 1, c)

    def ellipse(self, cx, cy, rx, ry, c):
        for y in range(cy - ry, cy + ry + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = int(rx * (1 - dy * dy) ** 0.5)
            self.fill_rect(cx - dx, y, cx + dx + 1, y + 1, c)

    def rrect(self, x0, y0, x1, y1, r, c):
        """Filled rounded rectangle."""
        self.fill_rect(x0 + r, y0, x1 - r, y1, c)
        self.fill_rect(x0, y0 + r, x1, y1 - r, c)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.disc(cx, cy, r, c)

    def thick_line(self, x0, y0, x1, y1, w, c):
        """Line drawn as a chain of discs (round caps)."""
        dx, dy = x1 - x0, y1 - y0
        n = max(abs(dx), abs(dy), 1)
        r = max(1, w // 2)
        for i in range(n + 1):
            t = i / n
            self.disc(int(x0 + dx * t), int(y0 + dy * t), r, c)

    def arc(self, cx, cy, r, a0, a1, w, c):
        """Arc of a circle, angles in degrees (0 = east, CCW positive in
        math sense; y grows downward so it appears clockwise on screen)."""
        import math
        steps = max(8, int(r * abs(a1 - a0) / 57.3 / 4))
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.disc(int(cx + r * math.cos(a)), int(cy - r * math.sin(a)),
                      max(1, w // 2), c)


# ---------------------------------------------------------------- palette
TEAL = (46, 139, 139)        # main body
TEAL_DK = (28, 96, 104)      # outline / shadow teal
TEAL_LT = (110, 196, 190)    # highlight teal
AMBER = (245, 166, 38)       # warm amber
AMBER_DK = (214, 128, 20)
CREAM = (255, 244, 224)      # cup, face plate
COFFEE = (94, 58, 32)
WALL_TOP = (254, 214, 148)
WALL_BOT = (232, 164, 92)
TABLE = (176, 112, 58)
TABLE_DK = (146, 88, 44)
PINK = (244, 150, 150)       # blush
DARK = (52, 48, 44)          # eyes / mouth lines
WHITE = (255, 255, 255)


# ---------------------------------------------------------------- scene
def draw_scene(cv):
    # -- warm cafe wall, amber gradient
    cv.vgrad(0, 1024, WALL_TOP, WALL_BOT)

    # -- big round cafe window behind the robot, glowing warm
    cv.disc(512, 430, 330, (255, 226, 170))
    cv.disc(512, 430, 300, (255, 238, 200))
    # window cross bars (soft, warm brown)
    cv.fill_rect(500, 140, 524, 720, (214, 150, 78))
    cv.fill_rect(222, 418, 802, 442, (214, 150, 78))
    # sun glow in the window (top-left, clear of the robot)
    cv.disc(300, 250, 62, (255, 200, 90))
    cv.disc(300, 250, 48, (255, 214, 120))
    # little clouds (clear of the head)
    cv.ellipse(700, 250, 66, 24, WHITE)
    cv.ellipse(748, 238, 48, 20, WHITE)
    cv.ellipse(676, 272, 44, 17, WHITE)

    # -- wooden table at the bottom
    cv.fill_rect(0, 800, 1024, 1024, TABLE)
    cv.fill_rect(0, 800, 1024, 818, TABLE_DK)
    cv.fill_rect(0, 880, 1024, 890, (158, 98, 50))

    # -- soft floor shadow under the robot
    cv.ellipse(512, 872, 250, 34, (120, 66, 30))

    # ================= robot =================
    # antenna
    cv.thick_line(512, 210, 512, 150, 12, TEAL_DK)
    cv.disc(512, 138, 20, AMBER)
    cv.disc(512, 138, 12, (255, 205, 90))
    # little side antennae sparkles
    cv.disc(430, 190, 7, AMBER)
    cv.disc(596, 178, 7, AMBER)

    # head: big rounded square, teal with darker outline
    cv.rrect(330, 220, 694, 480, 78, TEAL_DK)
    cv.rrect(342, 232, 682, 468, 68, TEAL)
    # head highlight
    cv.ellipse(420, 272, 90, 26, TEAL_LT)

    # face plate (cream) - the warm expressive face
    cv.rrect(372, 268, 652, 452, 52, CREAM)

    # happy closed eyes: two upward-curving arcs (^^ shape)
    cv.arc(438, 356, 34, 15, 165, 12, DARK)
    cv.arc(586, 356, 34, 15, 165, 12, DARK)
    # rosy blush cheeks
    cv.disc(408, 408, 24, PINK)
    cv.disc(616, 408, 24, PINK)
    # open happy smile
    cv.arc(512, 386, 40, 205, 335, 12, DARK)
    # little tongue
    cv.ellipse(512, 428, 16, 10, (240, 120, 120))

    # ears: little round side caps
    cv.disc(330, 350, 26, TEAL_DK)
    cv.disc(330, 350, 17, AMBER)
    cv.disc(694, 350, 26, TEAL_DK)
    cv.disc(694, 350, 17, AMBER)

    # body: rounded, slightly smaller than head, sitting on the table
    cv.rrect(368, 470, 656, 800, 64, TEAL_DK)
    cv.rrect(380, 482, 644, 788, 54, TEAL)
    # belly plate
    cv.rrect(428, 540, 596, 700, 40, CREAM)
    # belly buttons / gauge
    cv.disc(512, 590, 34, AMBER)
    cv.disc(512, 590, 22, (255, 205, 90))
    cv.disc(512, 590, 8, COFFEE)
    cv.disc(462, 660, 10, TEAL_DK)
    cv.disc(562, 660, 10, TEAL_DK)

    # left arm: small wave down at its side
    cv.thick_line(376, 560, 316, 640, 30, TEAL_DK)
    cv.thick_line(376, 560, 316, 640, 20, TEAL)
    cv.disc(312, 648, 22, TEAL_DK)
    cv.disc(312, 648, 15, TEAL)

    # right arm: raised up, holding the espresso cup beside its cheek
    cv.thick_line(648, 560, 724, 520, 30, TEAL_DK)
    cv.thick_line(648, 560, 724, 520, 20, TEAL)

    # feet
    cv.rrect(400, 780, 492, 830, 22, TEAL_DK)
    cv.rrect(532, 780, 624, 830, 22, TEAL_DK)
    cv.rrect(408, 788, 484, 822, 16, TEAL)
    cv.rrect(540, 788, 616, 822, 16, TEAL)

    # ================= espresso cup (held up beside the cheek) ==============
    # saucer, held in the robot's raised hand
    cv.ellipse(760, 556, 82, 17, CREAM)
    cv.ellipse(760, 551, 82, 15, (238, 222, 196))
    # cup body: a clear little white cup, fully visible beside the head
    cv.rrect(706, 470, 814, 552, 20, (238, 222, 196))
    cv.rrect(710, 474, 810, 548, 16, WHITE)
    # coffee surface
    cv.ellipse(760, 484, 48, 13, COFFEE)
    cv.ellipse(760, 482, 39, 10, (122, 76, 42))
    # cup stripe (amber band)
    cv.fill_rect(710, 508, 810, 528, AMBER)
    # handle on the outer side
    cv.arc(820, 512, 24, 270, 90, 13, (238, 222, 196))
    # robot hand gripping the cup from below
    cv.disc(724, 556, 26, TEAL_DK)
    cv.disc(724, 556, 18, TEAL)

    # steam: two soft wavy curls rising from the coffee
    cv.thick_line(738, 468, 728, 420, 8, (255, 250, 240))
    cv.thick_line(728, 420, 742, 380, 8, (255, 250, 240))
    cv.thick_line(782, 468, 792, 424, 8, (255, 250, 240))
    cv.thick_line(792, 424, 778, 386, 8, (255, 250, 240))

    # -- tiny hearts floating by the cup (warm, cozy)
    _heart(cv, 838, 330, 16, PINK)
    _heart(cv, 196, 300, 13, PINK)
    _heart(cv, 862, 560, 12, AMBER)

    # -- coffee beans scattered on the table (small props)
    _bean(cv, 210, 900, 18)
    _bean(cv, 830, 920, 16)
    _bean(cv, 880, 868, 13)


def _heart(cv, cx, cy, s, c):
    cv.disc(cx - s // 2, cy - s // 4, s // 2, c)
    cv.disc(cx + s // 2, cy - s // 4, s // 2, c)
    for i in range(s):
        y = cy - s // 4 + i
        half = s - i
        cv.fill_rect(cx - half, y, cx + half + 1, y + 1, c)


def _bean(cv, cx, cy, r):
    cv.ellipse(cx, cy, r, int(r * 0.7), (110, 72, 40))
    cv.thick_line(cx - r // 2, cy, cx + r // 2, cy, 4, (70, 44, 24))


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    cv = Canvas()
    draw_scene(cv)
    n = write_png(path, bytes(cv.px))
    print(f"wrote {path} ({n} bytes)")


if __name__ == "__main__":
    main()
