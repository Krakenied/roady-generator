"""mod icon"""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from icons import COLOURS, icon


def load_font(s, b=1):
    """first available font"""
    for n in (
        ("segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf")
        if b
        else ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf")
    ):
        try:
            return ImageFont.truetype(n, s)
        except OSError:
            pass
    return ImageFont.load_default(s)


def draw_road(d, P, c, w, free_half_width):
    """coloured road with its free middle"""
    d.line(P, fill=c, width=w, joint="curve")
    d.line(P, fill=free_half_width, width=max(2, w // 2), joint="curve")


def art(W, H, sc, sub):
    """picture of the given size; sc = scale, sub = with a subtitle"""
    k = 3
    im = Image.new("RGB", (W * k, H * k), (21, 23, 26))
    d = ImageDraw.Draw(im)

    def q(*p):
        return [(x * W * k, y * H * k) for x, y in p]

    def curve(p, n=60):
        p = np.array(p, float)
        t = np.linspace(0, 1, n)[:, None]
        B = (1 - t) ** 3 * p[0] + 3 * (1 - t) ** 2 * t * p[1] + 3 * (1 - t) * t**2 * p[2] + t**3 * p[3]
        return [tuple(x) for x in B * [W * k, H * k]]

    g = (255, 198, 76)
    w = int(15 * sc * k)
    d.line(
        curve([(-0.05, 0.30), (0.3, 0.05), (0.6, 0.42), (1.05, 0.12)]),
        fill=g,
        width=int(9 * sc * k),
        joint="curve",
    )
    draw_road(d, curve([(0.36, 0.215), (0.42, 0.5), (0.62, 0.42), (0.70, 0.70)]), COLOURS["G"], w, g)
    draw_road(d, curve([(0.70, 0.70), (0.78, 0.95), (0.92, 0.86), (1.05, 0.80)]), COLOURS["D"], w, g)
    P = curve([(0.80, 0.215), (0.98, 0.36), (0.80, 0.52), (0.965, 0.70)])
    Q = np.array(P)
    Q = np.concatenate([np.linspace(Q[i], Q[i + 1], 40) for i in range(len(Q) - 1)])
    for c_, r_ in ((COLOURS["H"], w / 2), ((21, 23, 26), w * 0.31), (COLOURS["G"], w * 0.08)):
        for x_, y_ in Q:
            d.ellipse((x_ - r_, y_ - r_, x_ + r_, y_ + r_), fill=c_)
    im = im.resize((W, H), Image.LANCZOS)
    for c, x, y in (("G", 0.555, 0.475), ("D", 0.865, 0.86)):
        i = icon(c, int(46 * sc))
        im.paste(i, (int(x * W - i.width / 2), int(y * H - i.height / 2)), i)
    sh = Image.new("L", (W, H))
    sd = ImageDraw.Draw(sh)
    m = int(0.05 * W)
    y = int(H * 0.50)
    sd.text((m, y), "Roady", font=load_font(int(78 * sc)), fill=255)
    im.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(7 * sc)))
    d = ImageDraw.Draw(im)
    d.text((m, y), "Roady", font=load_font(int(78 * sc)), fill="white")
    if sub:
        d.text(
            (m + 3, y + int(98 * sc)),
            "road surfaces & hidden roads",
            font=load_font(int(21 * sc), 0),
            fill=(205, 210, 215),
        )
        d.text(
            (m + 3, y + int(126 * sc)),
            "on your map  ·  ETS2 1.62",
            font=load_font(int(21 * sc), 0),
            fill=(205, 210, 215),
        )
    return im
