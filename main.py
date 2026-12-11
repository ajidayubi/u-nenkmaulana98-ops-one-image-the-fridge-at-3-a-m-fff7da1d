#!/usr/bin/env python3
"""The Milk Stands Guard -- One Image: The Fridge at 3 A.M.

A program that draws one PNG (1024x1024) of the inside of a fridge at
3 a.m., where the food is living its secret night life.  The joke lands
in two seconds: the milk carton stands centre-frame, arms crossed,
glaring straight at the viewer -- the 3 a.m. snacker caught in the act.
Around it the rest of the fridge carries on: a chocolate cake peeks out
scared, one bite already taken from it; pickles gossip from an open jar
with the lid left ajar; the leftovers hold their midnight meeting on the
bottom shelf, one tub presenting from a butter dish; and a single egg
sleeps in a nightcap.  No text anywhere in the image.

Pure Python standard library only: the scene is rasterised onto a byte
buffer and the PNG is encoded with zlib.  Nothing is installed, nothing
is fetched, nothing is read from outside this file.

Run:  python3 main.py
Writes: $MAKEFUN_OUTPUT_DIR/entry.png, else /output/entry.png,
        else ./entry.png next to this file.
"""

import math
import os
import struct
import sys
import zlib

W, H = 1024, 1024


# ---------------------------------------------------------------- canvas
class Canvas:
    """An RGB pixel buffer with small drawing primitives."""

    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i], self.px[i + 1], self.px[i + 2] = color

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, int(x0))
        y0 = max(0, int(y0))
        x1 = min(self.w, int(x1))
        y1 = min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for y in range(y0, y1):
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row

    def disc(self, cx, cy, r, color):
        r = int(r)
        if r <= 0:
            return
        for y in range(cy - r, cy + r + 1):
            dy = y - cy
            rest = r * r - dy * dy
            if rest < 0:
                continue
            dx = int(rest ** 0.5)
            self.fill_rect(cx - dx, y, cx + dx + 1, y + 1, color)

    def circle_outline(self, cx, cy, r, color, w=2, bg=None):
        """A circle outline of width w; bg repaints the inside."""
        if bg is not None:
            self.disc(cx, cy, max(0, r - w), bg)
        steps = max(24, int(2 * math.pi * r))
        for s in range(steps):
            a = 2 * math.pi * s / steps
            self.disc(int(cx + r * math.cos(a)), int(cy + r * math.sin(a)),
                      max(1, w // 2 + 1), color)

    def line(self, x0, y0, x1, y1, color, w=1):
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        r = max(1, w // 2)
        for s in range(steps + 1):
            t = s / steps
            self.disc(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t), r, color)

    def polyline(self, points, color, w=1):
        for a, b in zip(points, points[1:]):
            self.line(a[0], a[1], b[0], b[1], color, w)

    def polygon(self, points, color):
        """Scanline fill of a simple polygon."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(points)
            for k in range(n):
                x0, y0 = points[k]
                x1, y1 = points[(k + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    t = (y - y0) / (y1 - y0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for a, b in zip(xs[::2], xs[1::2]):
                self.fill_rect(int(a), y, int(b) + 1, y + 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        rx, ry = int(rx), int(ry)
        if rx <= 0 or ry <= 0:
            return
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = 1.0 - ((y - cy) / ry) ** 2
            if t < 0:
                continue
            dx = int(rx * t ** 0.5)
            self.fill_rect(cx - dx, y, cx + dx + 1, y + 1, color)

    def rounded_rect(self, x0, y0, x1, y1, r, color):
        r = int(min(r, (x1 - x0) // 2, (y1 - y0) // 2))
        self.fill_rect(x0 + r, y0, x1 - r, y1, color)
        self.fill_rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.disc(cx, cy, r, color)


def png_bytes(cv):
    """Encode the canvas as a PNG (colour type 2, filter 0 rows)."""
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw += cv.px[y * cv.w * 3:(y + 1) * cv.w * 3]

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


# ---------------------------------------------------------------- palette
WALL_TOP = (13, 22, 46)
WALL_MID = (30, 50, 88)
WALL_BOT = (22, 34, 60)
FRAME = (9, 14, 30)
SHELF = (138, 158, 188)
SHELF_TOP = (196, 214, 232)
SHELF_EDGE = (90, 106, 134)
BULB = (255, 232, 150)
GLOW = (58, 82, 128)
WHITE = (246, 246, 240)
INK = (24, 24, 28)
MILK_BLUE = (36, 102, 190)
MILK_ARM = (228, 232, 236)
CAKE_BROWN = (96, 58, 36)
FROST = (250, 222, 200)
SPONGE = (238, 208, 168)
PICKLE = (96, 164, 66)
PICKLE_DARK = (62, 120, 40)
GLASS = (196, 218, 232)
BRINE = (204, 222, 148)
GOLD = (198, 164, 58)
JAM_RED = (178, 44, 52)
EGG_BLUE = (52, 78, 150)
BLANKET = (150, 178, 220)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# ---------------------------------------------------------------- helpers
def eyes(cv, x, y, gap, r, pupil_r, look=(0, 0), sclera=WHITE):
    """Two eyes side by side; centres x-gap/2 and x+gap/2 at height y."""
    for cx in (x - gap // 2, x + gap // 2):
        cv.disc(cx, y, r, sclera)
        cv.disc(cx + look[0], y + look[1], pupil_r, INK)


def shadow(cv, cx, y, rx, color=(16, 26, 50)):
    cv.ellipse(cx, y, rx, max(4, rx // 6), color)


# ---------------------------------------------------------------- fridge
def fridge(cv):
    """Back wall, side walls, shelves, bulb glow and floor."""
    # vertical gradient wall in 32 px bands
    for y in range(0, H, 32):
        if y < 512:
            t = y / 512.0
            col = lerp(WALL_TOP, WALL_MID, t)
        else:
            t = (y - 512) / 512.0
            col = lerp(WALL_MID, WALL_BOT, t)
        cv.fill_rect(0, y, W, min(H, y + 32), col)
    # warm pool of bulb light behind the middle of the scene
    cv.ellipse(512, 470, 330, 280, GLOW)
    cv.ellipse(512, 470, 230, 190, (48, 70, 112))
    # side walls and top header (fridge door frame)
    cv.fill_rect(0, 0, 56, H, FRAME)
    cv.fill_rect(W - 56, 0, W, H, FRAME)
    cv.fill_rect(0, 0, W, 34, FRAME)
    # bulb fixture + glowing bulb, top centre
    cv.fill_rect(478, 34, 546, 52, (60, 60, 66))
    cv.disc(512, 74, 30, (255, 244, 190))
    cv.disc(512, 74, 20, BULB)
    cv.disc(512, 74, 10, (255, 250, 220))
    # glass shelves: top surface and bottom floor
    for sy in (330, 620, 958):
        cv.fill_rect(56, sy, W - 56, sy + 10, SHELF)
        cv.fill_rect(56, sy, W - 56, sy + 2, SHELF_TOP)
        cv.fill_rect(56, sy + 8, W - 56, sy + 10, SHELF_EDGE)
    # floor strip below the bottom shelf
    cv.fill_rect(56, 968, W - 56, H, (18, 28, 52))


# ---------------------------------------------------------------- pickles
def pickle_spear(cv, x0, y0, x1, y1, lean=0):
    """One pickle spear: a thick leaning capsule with a rounded tip."""
    top_x = x0 + (x1 - x0) // 2 + lean
    bot_x = x0 + (x1 - x0) // 2
    w = (x1 - x0) // 2
    cv.line(bot_x, y1, top_x, y0 + 14, PICKLE_DARK, w * 2 + 4)
    cv.line(bot_x, y1, top_x, y0 + 14, PICKLE, w * 2)
    cv.disc(top_x, y0 + 12, w, PICKLE)
    cv.disc(bot_x, y1 - 2, w - 1, PICKLE_DARK)
    # bumpy skin: a few darker dots
    for dy, dx in ((30, -6), (55, 7), (80, -4), (105, 6)):
        cv.disc(bot_x + dx, y1 - dy, 3, PICKLE_DARK)


def pickles(cv):
    """A glass jar of gossiping pickles, lid left ajar beside it."""
    shadow(cv, 225, 332, 95)
    # brine + jar body (glass, so the pickles show through the top)
    cv.rounded_rect(150, 168, 302, 330, 16, GLASS)
    cv.fill_rect(158, 210, 294, 322, BRINE)
    # three spears poking out of the rim, the middle one leaning in
    # to whisper to its neighbour
    pickle_spear(cv, 168, 138, 200, 322, lean=6)
    pickle_spear(cv, 214, 128, 246, 322, lean=-14)
    pickle_spear(cv, 252, 142, 284, 322, lean=-4)
    # jar rim + glass highlight
    cv.fill_rect(150, 168, 302, 178, (230, 240, 248))
    cv.fill_rect(168, 190, 178, 310, (228, 238, 246))
    # faces: the two front pickles gossiping
    eyes(cv, 186, 190, 16, 6, 3)
    cv.line(180, 206, 192, 204, INK, 2)          # sly little grin
    eyes(cv, 228, 184, 16, 6, 3, look=(3, 0))
    cv.disc(230, 200, 4, INK)                    # whispering "o"
    cv.disc(230, 200, 2, BRINE)
    eyes(cv, 268, 192, 14, 5, 2)
    cv.line(262, 206, 274, 206, INK, 2)
    # whisper marks between the two gossiping pickles
    cv.disc(206, 168, 2, WHITE)
    cv.disc(212, 160, 2, WHITE)
    cv.disc(218, 152, 2, WHITE)
    # lid, tilted and left ajar, leaning on the jar's right side
    cv.polygon([(296, 176), (352, 158), (358, 178), (302, 196)], GOLD)
    cv.polygon([(296, 176), (352, 158), (352, 166), (296, 184)], (160, 128, 40))


# ---------------------------------------------------------------- egg
def egg(cv):
    """One egg asleep in a nightcap on a little pillow."""
    shadow(cv, 825, 332, 85)
    # pillow
    cv.rounded_rect(748, 300, 902, 330, 12, BLANKET)
    cv.fill_rect(748, 312, 902, 318, (120, 150, 198))
    # egg lying on its side
    cv.ellipse(825, 284, 56, 42, WHITE)
    cv.ellipse(825, 288, 56, 38, (232, 232, 226))
    # blanket fold over the egg's lower half
    cv.ellipse(825, 306, 50, 16, BLANKET)
    # nightcap: cone with a folded brim and a pompom
    cv.polygon([(786, 258), (828, 196), (872, 258)], EGG_BLUE)
    cv.polygon([(828, 196), (852, 216), (838, 232)], (40, 62, 128))
    cv.disc(852, 214, 9, WHITE)
    cv.fill_rect(782, 252, 872, 266, (40, 62, 128))
    # closed sleeping eyes + a content little smile
    cv.polyline([(800, 282), (808, 286), (816, 282)], INK, 2)
    cv.polyline([(834, 282), (842, 286), (850, 282)], INK, 2)
    cv.polyline([(818, 300), (825, 303), (832, 300)], INK, 2)


# ---------------------------------------------------------------- jam jar
def jam_jar(cv):
    """A jam jar peeking out from behind the milk's left shoulder."""
    # only the right-hand sliver shows; the milk is drawn over it later
    cv.rounded_rect(346, 470, 452, 620, 14, JAM_RED)
    cv.rounded_rect(352, 500, 446, 614, 10, (200, 60, 68))
    cv.fill_rect(346, 470, 452, 492, GOLD)
    cv.fill_rect(346, 488, 452, 494, (160, 128, 40))
    # two eyes peeking sideways at the milk
    eyes(cv, 400, 540, 30, 9, 4, look=(4, 0))


# ---------------------------------------------------------------- milk
def milk(cv):
    """The milk carton, centre-frame, arms crossed, glaring at you."""
    shadow(cv, 515, 622, 105)
    # body: a gently tapered carton
    cv.polygon([(428, 620), (606, 620), (598, 384), (438, 384)], WHITE)
    cv.polygon([(438, 384), (598, 384), (590, 396), (446, 396)], (226, 228, 222))
    # gable top: a peaked folded roof, right panel shaded so the fold reads
    cv.polygon([(438, 384), (598, 384), (518, 302)], WHITE)
    cv.polygon([(518, 302), (598, 384), (518, 384)], (206, 208, 202))
    cv.line(518, 302, 518, 384, (190, 192, 186), 3)
    cv.line(438, 384, 518, 302, (226, 228, 222), 2)
    cv.fill_rect(500, 292, 536, 304, MILK_BLUE)
    # label band across the chest (no words, just the blue band)
    cv.polygon([(434, 470), (602, 470), (604, 556), (432, 556)], MILK_BLUE)
    cv.polygon([(434, 470), (602, 470), (603, 482), (433, 482)], (58, 128, 210))
    # the glare: heavy angled brows over eyes fixed on the viewer
    eyes(cv, 517, 428, 62, 17, 8, look=(0, 3))
    cv.line(462, 398, 496, 414, INK, 6)
    cv.line(572, 398, 538, 414, INK, 6)
    # stern flat mouth, pressed shut
    cv.line(488, 596, 546, 596, INK, 5)
    # crossed arms: dark under-stroke, then the arm, then the fists
    cv.line(448, 500, 592, 566, INK, 30)
    cv.line(448, 500, 592, 566, MILK_ARM, 22)
    cv.line(588, 500, 444, 566, INK, 30)
    cv.line(588, 500, 444, 566, MILK_ARM, 22)
    # fists tucked under the opposite arm
    cv.disc(584, 562, 13, MILK_ARM)
    cv.circle_outline(584, 562, 13, INK, 2, bg=MILK_ARM)
    cv.disc(452, 562, 13, MILK_ARM)
    cv.circle_outline(452, 562, 13, INK, 2, bg=MILK_ARM)


# ---------------------------------------------------------------- cake
def cake(cv):
    """A scared chocolate cake, one bite already taken, on a plate."""
    shadow(cv, 785, 622, 100)
    # plate
    cv.ellipse(785, 616, 98, 14, (240, 240, 236))
    cv.ellipse(785, 612, 98, 12, WHITE)
    # cake slice: a wedge with frosting on top, and a bite scooped out
    # of its right edge (the notch) showing pale sponge inside
    cv.polygon([(706, 608), (864, 608), (858, 566), (838, 546), (850, 524),
                (828, 498), (806, 470), (724, 500)], CAKE_BROWN)
    cv.polyline([(858, 566), (838, 546), (850, 524)], SPONGE, 5)
    cv.polygon([(724, 500), (806, 470), (812, 492), (730, 520)], FROST)
    cv.polygon([(714, 556), (840, 556), (844, 572), (712, 572)], FROST)
    # cherry on top
    cv.disc(766, 482, 10, (200, 40, 52))
    cv.line(766, 474, 778, 460, (60, 120, 60), 2)
    # scared face: wide eyes looking up at the milk, open mouth
    eyes(cv, 780, 540, 40, 14, 5, look=(-3, -3))
    cv.line(752, 512, 768, 506, INK, 3)          # worried brows
    cv.line(792, 506, 808, 512, INK, 3)
    cv.ellipse(780, 578, 8, 12, INK)             # little open mouth
    # tremble marks beside the slice
    cv.line(690, 520, 684, 536, INK, 2)
    cv.line(700, 512, 694, 528, INK, 2)


# ---------------------------------------------------------------- meeting
def tub(cv, x0, y0, x1, y1, body, lid, look=(0, 0)):
    """One leftover tub with a lid and a face turned to the speaker."""
    cv.rounded_rect(x0, y0, x1, y1, 12, body)
    cv.rounded_rect(x0 - 4, y0 - 12, x1 + 4, y0 + 6, 8, lid)
    mid = (x0 + x1) // 2
    eyes(cv, mid, y0 + 44, 30, 7, 3, look=look)


def meeting(cv):
    """The leftovers' midnight meeting on the bottom shelf."""
    # the speaker: a tub presenting from a butter dish
    shadow(cv, 515, 962, 90)
    cv.rounded_rect(458, 906, 572, 934, 10, (250, 214, 90))
    cv.rounded_rect(478, 892, 552, 908, 6, (252, 232, 150))
    tub(cv, 478, 796, 552, 906, (232, 132, 52), (190, 96, 36), look=(0, -1))
    # one arm raised, pointing at the (imaginary) chart
    cv.line(548, 830, 586, 788, INK, 12)
    cv.line(548, 830, 586, 788, (232, 132, 52), 8)
    cv.disc(588, 786, 7, (232, 132, 52))
    # open mouth, mid-sentence
    cv.ellipse(515, 856, 8, 10, INK)
    # the audience, all turned toward the speaker
    tub(cv, 316, 856, 404, 962, (84, 162, 92), (56, 120, 66), look=(4, 0))
    tub(cv, 240, 884, 306, 962, (222, 200, 160), (188, 162, 118), look=(3, 0))
    tub(cv, 620, 862, 708, 962, (196, 66, 56), (150, 44, 40), look=(-4, 0))
    tub(cv, 724, 880, 796, 962, (150, 178, 220), (110, 140, 186), look=(-3, 0))
    # a couple of crumbs on the shelf, mid-meeting snacks
    cv.disc(430, 950, 4, (222, 200, 160))
    cv.disc(596, 952, 3, (232, 132, 52))


# ---------------------------------------------------------------- build
def build():
    cv = Canvas(W, H, WALL_MID)
    fridge(cv)
    pickles(cv)
    egg(cv)
    jam_jar(cv)
    milk(cv)
    cake(cv)
    meeting(cv)
    return cv


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    if not os.path.isdir(out_dir):
        out_dir = os.path.dirname(os.path.abspath(__file__))
    cv = build()
    data = png_bytes(cv)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes, %dx%d)" % (path, len(data), W, H))
    if len(data) > 1048576:
        print("WARNING: over the 1 MiB gate", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
