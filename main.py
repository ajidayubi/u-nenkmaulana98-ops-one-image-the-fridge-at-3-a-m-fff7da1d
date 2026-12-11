#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A program that draws ONE image: the inside of a fridge at 3 a.m., where the
food is living its secret night life.

The joke, readable in two seconds at thumbnail size: the milk carton stands
guard in the middle of the fridge, arms crossed, glaring straight at YOU --
the 3 a.m. snacker who just opened the door. Behind it the chocolate cake
peeks out, terrified of being eaten next; the pickles gossip from their jar;
and down on the bottom shelf the leftovers hold their midnight meeting,
one little tub standing on a butter dish to present.

No text in the image at all: the story is told by faces, poses and light.
Pure Python standard library + Pillow. Deterministic: same bytes every run.
Drawn at 2x and downscaled for smooth edges.
"""

import math
import os

from PIL import Image, ImageDraw, ImageFilter

S = 2                      # supersample factor
W = H = 1024 * S           # working canvas
OUT_W = OUT_H = 1024

# ---------------------------------------------------------------- palette
NAVY_TOP = (16, 32, 56)
NAVY_BOT = (5, 11, 22)
WALL_HI = (38, 62, 92)
SHELF = (150, 180, 205)
SHELF_EDGE = (205, 225, 240)
BULB = (255, 236, 180)
GLOW = (255, 214, 130)
MILK_WHITE = (244, 246, 248)
MILK_BLUE = (52, 110, 180)
MILK_RED = (198, 64, 52)
CAKE_BROWN = (94, 58, 32)
CAKE_FROST = (58, 32, 18)
CREAM = (250, 235, 200)
PICKLE_GREEN = (96, 140, 62)
JAR_GLASS = (190, 215, 200)
EGG = (248, 240, 220)
INK = (24, 24, 28)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def rr(d, box, radius, **kw):
    d.rounded_rectangle(box, radius=radius, **kw)


def ell(d, box, **kw):
    d.ellipse(box, **kw)


def eye(d, cx, cy, r, look=(0, 0), pupil_r=None, white=(255, 255, 255)):
    """A cartoon eye: white ball + dark pupil, optional look direction."""
    pr = pupil_r or int(r * 0.55)
    ell(d, [cx - r, cy - r, cx + r, cy + r], fill=white, outline=INK, width=2 * S)
    ell(d, [cx + look[0] - pr, cy + look[1] - pr,
            cx + look[0] + pr, cy + look[1] + pr], fill=INK)


def brow(d, x0, y0, x1, y1, angry=False, width=None):
    """An eyebrow line; angry=True slopes it down toward the nose."""
    w = width or 7 * S
    d.line([x0, y0, x1, y1], fill=INK, width=w)
    d.line([x0, y0, x1, y1], fill=INK, width=w)


def shadow(d, cx, base_y, rx, ry, alpha=90):
    """Soft floor shadow under a standing item."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.ellipse([cx - rx, base_y - ry, cx + rx, base_y + ry], fill=(0, 0, 0, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(10 * S))
    d._image.paste(Image.alpha_composite(d._image.convert("RGBA"), layer).convert("RGB"), (0, 0))


# ---------------------------------------------------------------- scene
def background(d):
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=lerp(NAVY_TOP, NAVY_BOT, t))
    # side walls: a little lighter toward the edges, like fridge walls
    for x in range(0, 90 * S):
        t = 1 - x / (90 * S)
        d.line([(x, 0), (x, H)], fill=lerp(NAVY_TOP, WALL_HI, t * 0.45))
        d.line([(W - 1 - x, 0), (W - 1 - x, H)], fill=lerp(NAVY_TOP, WALL_HI, t * 0.45))


def light_cone(img, d):
    """Warm bulb glow top-centre + a soft cone of light down the middle."""
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx, cy = W // 2, 70 * S
    for r, a in ((420, 26), (300, 40), (190, 60), (110, 90)):
        gd.ellipse([cx - r * S, cy - r * S, cx + r * S, cy + r * S],
                   fill=GLOW + (a,))
    glow = glow.filter(ImageFilter.GaussianBlur(30 * S))
    img.paste(Image.alpha_composite(img.convert("RGBA"), glow).convert("RGB"), (0, 0))
    # cone
    cone = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cone)
    cd.polygon([(cx - 60 * S, 90 * S), (cx + 60 * S, 90 * S),
                (cx + 300 * S, 620 * S), (cx - 300 * S, 620 * S)],
               fill=GLOW + (20,))
    cone = cone.filter(ImageFilter.GaussianBlur(40 * S))
    img.paste(Image.alpha_composite(img.convert("RGBA"), cone).convert("RGB"), (0, 0))
    # the bulb itself + little socket
    d.rectangle([cx - 46 * S, 18 * S, cx + 46 * S, 46 * S], fill=(120, 120, 125))
    ell(d, [cx - 34 * S, 40 * S, cx + 34 * S, 108 * S], fill=BULB, outline=(255, 250, 220), width=3 * S)
    ell(d, [cx - 16 * S, 52 * S, cx + 16 * S, 84 * S], fill=(255, 252, 235))


def shelf(d, y):
    """One glass shelf: a bright front edge with a soft band above it."""
    d.rectangle([70 * S, y - 6 * S, W - 70 * S, y + 8 * S], fill=(120, 145, 168))
    d.rectangle([70 * S, y + 8 * S, W - 70 * S, y + 16 * S], fill=SHELF_EDGE)
    d.line([(70 * S, y + 16 * S), (W - 70 * S, y + 16 * S)], fill=(255, 255, 255), width=2 * S)


# ---------------------------------------------------------------- top shelf
def egg_carton(d, x, y):
    """Cardboard egg carton, six eggs; the middle one wears a nightcap,
    fast asleep (closed eyes, tilted)."""
    bx, by = x * S, y * S
    rr(d, [bx, by, bx + 250 * S, by + 78 * S], 14 * S, fill=(196, 164, 120),
       outline=(150, 120, 80), width=3 * S)
    for i in range(3):
        ex = bx + (42 + i * 78) * S
        ell(d, [ex, by - 34 * S, ex + 52 * S, by + 30 * S], fill=EGG,
            outline=(200, 185, 160), width=3 * S)
    # sleeping egg: nightcap + closed eyes
    ex = bx + 120 * S
    d.polygon([(ex + 4 * S, by - 30 * S), (ex + 48 * S, by - 30 * S),
               (ex + 44 * S, by - 62 * S), (ex + 26 * S, by - 52 * S)],
              fill=(178, 52, 52))
    ell(d, [ex + 40 * S, by - 68 * S, ex + 56 * S, by - 52 * S], fill=(250, 220, 220))
    d.arc([ex + 12 * S, by - 18 * S, ex + 26 * S, by - 2 * S], 20, 160, fill=INK, width=4 * S)
    d.arc([ex + 28 * S, by - 18 * S, ex + 42 * S, by - 2 * S], 20, 160, fill=INK, width=4 * S)
    # two awake eggs glancing sideways at the meeting below
    for ex in (bx + 42 * S, bx + 198 * S):
        eye(d, ex + 18 * S, by - 8 * S, 7 * S, look=(4 * S, 2 * S))
        eye(d, ex + 36 * S, by - 8 * S, 7 * S, look=(4 * S, 2 * S))


def jam_jar(d, x, y):
    bx, by = x * S, y * S
    rr(d, [bx, by, bx + 110 * S, by + 120 * S], 16 * S, fill=(150, 40, 48),
       outline=(110, 28, 36), width=3 * S)
    rr(d, [bx - 4 * S, by - 22 * S, bx + 114 * S, by + 6 * S], 8 * S, fill=(210, 180, 90))
    # label
    rr(d, [bx + 14 * S, by + 40 * S, bx + 96 * S, by + 88 * S], 8 * S, fill=CREAM)
    # jam face: two eyes peeking over the label
    eye(d, bx + 36 * S, by + 34 * S, 8 * S, look=(0, 3 * S))
    eye(d, bx + 74 * S, by + 34 * S, 8 * S, look=(0, 3 * S))


# ---------------------------------------------------------------- middle shelf
def cake(d, x, y):
    """A chocolate cake slice on a plate, half-hidden, peeking out with
    huge scared eyes: it knows it is next."""
    bx, by = x * S, y * S
    # plate
    ell(d, [bx - 16 * S, by + 118 * S, bx + 216 * S, by + 148 * S], fill=(235, 238, 242),
        outline=(190, 195, 205), width=3 * S)
    # slice: wedge of cake, frosting on top, one big bite missing at the corner
    d.polygon([(bx + 20 * S, by + 120 * S), (bx + 180 * S, by + 120 * S),
               (bx + 180 * S, by + 40 * S), (bx + 20 * S, by + 78 * S)],
              fill=CAKE_BROWN)
    d.polygon([(bx + 20 * S, by + 78 * S), (bx + 180 * S, by + 40 * S),
               (bx + 180 * S, by + 18 * S), (bx + 20 * S, by + 56 * S)],
              fill=CAKE_FROST)
    # the missing bite: a pale sponge notch on the front corner
    d.polygon([(bx + 158 * S, by + 96 * S), (bx + 182 * S, by + 88 * S),
               (bx + 182 * S, by + 120 * S), (bx + 158 * S, by + 120 * S)],
              fill=(214, 178, 130))
    d.polygon([(bx + 158 * S, by + 96 * S), (bx + 182 * S, by + 88 * S),
               (bx + 182 * S, by + 100 * S), (bx + 158 * S, by + 106 * S)],
              fill=CAKE_FROST)
    # cherry on top
    ell(d, [bx + 88 * S, by + 8 * S, bx + 116 * S, by + 36 * S], fill=(200, 40, 48))
    d.line([bx + 102 * S, by + 10 * S, bx + 112 * S, by - 8 * S], fill=(60, 120, 50), width=4 * S)
    # scared eyes on the cake's front face
    eye(d, bx + 66 * S, by + 96 * S, 12 * S, look=(6 * S, 0))
    eye(d, bx + 116 * S, by + 92 * S, 12 * S, look=(6 * S, 0))
    d.arc([bx + 62 * S, by + 72 * S, bx + 82 * S, by + 86 * S], 200, 340, fill=INK, width=4 * S)
    d.arc([bx + 112 * S, by + 68 * S, bx + 132 * S, by + 82 * S], 200, 340, fill=INK, width=4 * S)


def milk_carton(d, x, y):
    """The hero: a tall milk carton standing guard, arms crossed,
    glaring straight at the viewer."""
    bx, by = x * S, y * S
    # body
    rr(d, [bx, by, bx + 190 * S, by + 250 * S], 10 * S, fill=MILK_WHITE,
       outline=(200, 205, 212), width=3 * S)
    # gable top
    d.polygon([(bx, by), (bx + 190 * S, by), (bx + 165 * S, by - 62 * S),
               (bx + 25 * S, by - 62 * S)], fill=(228, 232, 238),
              outline=(200, 205, 212))
    d.polygon([(bx + 25 * S, by - 62 * S), (bx + 165 * S, by - 62 * S),
               (bx + 140 * S, by - 86 * S), (bx + 50 * S, by - 86 * S)],
              fill=MILK_BLUE)
    # label band
    d.rectangle([bx, by + 150 * S, bx + 190 * S, by + 210 * S], fill=MILK_BLUE)
    ell(d, [bx + 70 * S, by + 158 * S, bx + 120 * S, by + 202 * S], fill=(255, 255, 255))
    d.line([bx + 82 * S, by + 196 * S, bx + 108 * S, by + 196 * S], fill=MILK_BLUE, width=4 * S)
    # stern face: heavy angled brows, narrowed eyes, flat mouth
    eye(d, bx + 62 * S, by + 96 * S, 16 * S, look=(0, 4 * S), pupil_r=7 * S)
    eye(d, bx + 128 * S, by + 96 * S, 16 * S, look=(0, 4 * S), pupil_r=7 * S)
    brow(d, bx + 38 * S, by + 62 * S, bx + 88 * S, by + 76 * S, width=9 * S)
    brow(d, bx + 152 * S, by + 62 * S, bx + 102 * S, by + 76 * S, width=9 * S)
    d.line([bx + 72 * S, by + 128 * S, bx + 118 * S, by + 128 * S], fill=INK, width=7 * S)
    # crossed arms: two thick bars across the chest
    d.line([bx + 6 * S, by + 216 * S, bx + 184 * S, by + 246 * S], fill=MILK_WHITE, width=26 * S)
    d.line([bx + 184 * S, by + 216 * S, bx + 6 * S, by + 246 * S], fill=(225, 230, 236), width=26 * S)
    d.line([bx + 6 * S, by + 216 * S, bx + 184 * S, by + 246 * S], fill=(200, 205, 212), width=3 * S)
    d.line([bx + 184 * S, by + 216 * S, bx + 6 * S, by + 246 * S], fill=(200, 205, 212), width=3 * S)
    # fists tucked at the two lower ends of the crossed arms
    ell(d, [bx + 2 * S, by + 232 * S, bx + 30 * S, by + 258 * S], fill=MILK_WHITE,
        outline=(200, 205, 212), width=3 * S)
    ell(d, [bx + 160 * S, by + 232 * S, bx + 188 * S, by + 258 * S], fill=(225, 230, 236),
        outline=(200, 205, 212), width=3 * S)


def pickle_jar(d, x, y):
    """Pickle jar, lid ajar, one pickle leaning out to gossip."""
    bx, by = x * S, y * S
    # brine + jar
    rr(d, [bx, by, bx + 150 * S, by + 170 * S], 18 * S, fill=(168, 190, 120),
       outline=(140, 165, 95), width=3 * S)
    # lid, tilted open and slid to the side
    d.polygon([(bx - 8 * S, by - 26 * S), (bx + 158 * S, by - 26 * S),
               (bx + 150 * S, by + 2 * S), (bx, by + 2 * S)], fill=(190, 60, 50))
    lid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lid)
    ld.rounded_rectangle([bx + 108 * S, by - 58 * S, bx + 208 * S, by - 30 * S],
                         radius=8 * S, fill=(190, 60, 50, 255),
                         outline=(150, 40, 36, 255), width=3 * S)
    lid = lid.rotate(-18, center=(bx + 158 * S, by - 44 * S))
    d._image.paste(Image.alpha_composite(d._image.convert("RGBA"), lid).convert("RGB"), (0, 0))
    # pickles inside: three green capsules
    for i, (px, py, tilt) in enumerate(((28, 60, -12), (62, 80, 8), (96, 58, -4))):
        cx, cy = bx + px * S, by + py * S
        ell(d, [cx - 16 * S, cy - 44 * S, cx + 16 * S, cy + 44 * S], fill=PICKLE_GREEN,
            outline=(70, 105, 45), width=3 * S)
        for dy in (-22, 0, 22):
            ell(d, [cx - 3 * S, cy + dy * S - 4 * S, cx + 3 * S, cy + dy * S + 4 * S],
                fill=(70, 105, 45))
    # the gossiping pickle leaning out over the rim, eyes wide
    cx, cy = bx + 118 * S, by - 6 * S
    ell(d, [cx - 18 * S, cy - 52 * S, cx + 18 * S, cy + 30 * S], fill=PICKLE_GREEN,
        outline=(70, 105, 45), width=3 * S)
    eye(d, cx - 7 * S, cy - 22 * S, 7 * S, look=(-3 * S, 0))
    eye(d, cx + 9 * S, cy - 22 * S, 7 * S, look=(-3 * S, 0))
    d.arc([cx - 8 * S, cy - 2 * S, cx + 10 * S, cy + 12 * S], 10, 170, fill=INK, width=4 * S)


# ---------------------------------------------------------------- bottom shelf
def leftover_tub(d, x, y, w, h, body, lid, eyes=True, look=(0, -3 * S)):
    """One round leftover tub with a lid; small eyes look up at the milk."""
    bx, by = x * S, y * S
    rr(d, [bx, by, bx + w * S, by + h * S], 14 * S, fill=body,
       outline=tuple(max(0, c - 40) for c in body), width=3 * S)
    rr(d, [bx - 4 * S, by - 14 * S, bx + w * S + 4 * S, by + 12 * S], 10 * S, fill=lid,
       outline=tuple(max(0, c - 40) for c in lid), width=3 * S)
    if eyes:
        eye(d, bx + w * S * 0.36, by + h * S * 0.45, 8 * S, look=look)
        eye(d, bx + w * S * 0.64, by + h * S * 0.45, 8 * S, look=look)


def meeting(d):
    """Bottom shelf: the leftovers' midnight meeting. Five tubs in a
    semicircle all face the milk; one small tub stands on a butter dish
    at the front, presenting with a tiny spoon."""
    # audience arc
    specs = [
        (120, 752, 96, 74, (196, 120, 90), (220, 150, 120)),
        (250, 748, 104, 80, (120, 150, 90), (150, 180, 120)),
        (392, 752, 100, 76, (200, 170, 90), (225, 195, 120)),
        (700, 748, 104, 80, (150, 120, 170), (180, 150, 200)),
        (838, 752, 96, 74, (110, 140, 160), (140, 170, 190)),
    ]
    for (x, y, w, h, body, lid) in specs:
        leftover_tub(d, x, y, w, h, body, lid)
    # presenter: small tub on a butter dish, spoon raised
    px, py = 545 * S, 742 * S
    ell(d, [px - 78 * S, py + 62 * S, px + 78 * S, py + 86 * S], fill=(230, 232, 236),
        outline=(190, 195, 205), width=3 * S)
    rr(d, [px - 46 * S, py - 6 * S, px + 46 * S, py + 62 * S], 12 * S,
       fill=(235, 190, 80), outline=(200, 155, 55), width=3 * S)
    rr(d, [px - 50 * S, py - 20 * S, px + 50 * S, py - 2 * S], 8 * S, fill=(250, 215, 110))
    eye(d, px - 16 * S, py + 22 * S, 8 * S, look=(0, -3 * S))
    eye(d, px + 16 * S, py + 22 * S, 8 * S, look=(0, -3 * S))
    # spoon held up like a pointer
    d.line([px + 46 * S, py + 6 * S, px + 88 * S, py - 52 * S], fill=(210, 214, 220), width=7 * S)
    ell(d, [px + 76 * S, py - 72 * S, px + 104 * S, py - 40 * S], fill=(210, 214, 220),
        outline=(170, 175, 185), width=3 * S)


def vignette(img):
    """Darken the corners so the lit middle pops at thumbnail size."""
    vig = Image.new("L", (W, H), 0)
    vd = ImageDraw.Draw(vig)
    vd.ellipse([-W * 0.25, -H * 0.25, W * 1.25, H * 1.25], fill=255)
    vig = vig.filter(ImageFilter.GaussianBlur(120 * S))
    black = Image.new("RGB", (W, H), (0, 0, 0))
    img.paste(Image.composite(img, black, vig), (0, 0))


def main():
    img = Image.new("RGB", (W, H), NAVY_BOT)
    d = ImageDraw.Draw(img)
    background(d)
    light_cone(img, d)
    d = ImageDraw.Draw(img)

    # top shelf: eggs (one asleep in a nightcap) + jam jar
    shelf(d, 300 * S)
    egg_carton(d, 120, 236)
    jam_jar(d, 800, 180)

    # middle shelf: cake peeking, milk standing guard, pickles gossiping
    shelf(d, 560 * S)
    shadow(d, 512 * S, 566 * S, 130 * S, 12 * S)
    cake(d, 150, 428)
    milk_carton(d, 417, 300)
    pickle_jar(d, 700, 388)

    # bottom shelf: the leftovers' meeting
    shelf(d, 830 * S)
    meeting(d)

    vignette(img)
    img = img.resize((OUT_W, OUT_H), Image.LANCZOS)

    outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, "entry.png")
    img.save(path, "PNG")
    print("wrote", path, img.size, os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
