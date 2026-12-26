"""colours and map signs"""

import random

from PIL import Image, ImageDraw

COLOURS = {
    "G": (0, 229, 255),
    "D": (255, 61, 242),
    "C": (70, 255, 90),
    "B": (255, 255, 255),
    "W": (77, 107, 255),
    "H": (255, 32, 32),
}
NAMES = {"G": "szuter", "D": "grunt", "C": "bruk", "B": "beton", "W": "zly", "H": "ukryta"}


def icon(c, size=64):
    """sign for a surface letter"""
    K = 16
    s = 64 * K
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def q(*p):
        return [(x * K, y * K) for x, y in p]

    random.Random(4)
    if c == "B":
        d.rounded_rectangle([8 * K, 8 * K, 56 * K, 56 * K], 6 * K, fill=(20, 20, 20, 255))
        d.rounded_rectangle([10 * K, 10 * K, 54 * K, 54 * K], 5 * K, fill=COLOURS[c] + (255,))
        d.rounded_rectangle([14 * K, 14 * K, 50 * K, 50 * K], 3 * K, fill=(95, 100, 105, 255))
        for x in (15.5, 33):
            for y in (15.5, 27.3, 39.1):
                d.rectangle([x * K, y * K, (x + 15.5) * K, (y + 9.6) * K], fill=(225, 228, 230, 255))
    else:
        d.polygon(q((32, 3), (63, 58), (1, 58)), fill=(20, 20, 20, 255))
        d.polygon(q((32, 7.5), (59.2, 56), (4.8, 56)), fill=COLOURS[c] + (255,))
        d.polygon(q((32, 17.5), (51, 51.2), (13, 51.2)), fill=(255, 250, 225, 255))
        k = (25, 25, 25, 255)
        if c == "G":
            for x, y, r in (
                (32, 25, 2),
                (29.5, 31.5, 2.3),
                (35, 33, 2.6),
                (26, 38.5, 2.6),
                (32.5, 39.5, 2.4),
                (38.8, 40, 2.4),
                (21.5, 46, 2.8),
                (28.6, 46.3, 2.5),
                (35.5, 46.2, 2.9),
                (42.6, 46.3, 2.5),
            ):
                d.polygon(
                    [
                        ((x + dx * r) * K, (y + dy * r) * K)
                        for dx, dy in ((-1, 0.3), (-0.4, -1), (0.7, -0.8), (1, 0.4), (0.2, 1))
                    ],
                    fill=k,
                )
        if c == "D":
            d.polygon(q((30, 24), (31.3, 24), (26, 49), (19.5, 49)), fill=k)
            d.polygon(q((32.7, 24), (34, 24), (44.5, 49), (38, 49)), fill=k)
            for y in (30, 36.5, 43):
                d.ellipse([(31.2) * K, (y) * K, (32.8) * K, (y + 3.5) * K], fill=(60, 140, 50, 255))
        if c == "C":
            for r, (y, n) in enumerate(((27, 1), (33, 2), (39, 3), (45, 4))):
                for i in range(n):
                    x = 32 + (i - (n - 1) / 2) * 7.2
                    d.rounded_rectangle(
                        [(x - 3.1) * K, (y - 2.5) * K, (x + 3.1) * K, (y + 2.5) * K], 1.2 * K, fill=k
                    )
        if c == "W":
            d.line(q((33, 22), (29.5, 29), (34, 34), (29, 40), (33, 49)), fill=k, width=int(2.4 * K))
            d.line(q((34, 34), (39, 38), (40, 43)), fill=k, width=int(1.7 * K))
            d.line(q((29, 40), (23.5, 42.5), (21.5, 47)), fill=k, width=int(1.7 * K))
    return im.resize((size, size), Image.LANCZOS)
