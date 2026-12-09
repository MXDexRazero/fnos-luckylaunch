#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 Lucky 快捷入口图标：圆角渐变底 + 白色「外链」符号（RGBA，圆角外 alpha=0）"""
import math
import os

from PIL import Image, ImageDraw


def squircle_mask(size, n=3.6):
    m = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(m)
    a = c = size / 2
    pts = []
    for i in range(720):
        t = 2 * math.pi * i / 720
        ct, st = math.cos(t), math.sin(t)
        pts.append((c + a * math.copysign(abs(ct) ** (2.0 / n), ct),
                    c + a * math.copysign(abs(st) ** (2.0 / n), st)))
    d.polygon(pts, fill=255)
    return m


def gradient(size, top=(79, 140, 255), bot=(23, 58, 168)):
    g = Image.new("RGB", (1, size))
    for y in range(size):
        t = (y / max(1, size - 1)) ** 0.9
        g.putpixel((0, y), tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
    return g.resize((size, size), Image.BILINEAR)


def render(px):
    s = px * 6
    base = gradient(s).convert("RGBA")
    base.putalpha(squircle_mask(s))

    art = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(art)
    w = int(s * 0.052)
    white = (255, 255, 255, 255)

    # 窗口轮廓
    x0, y0, x1, y1 = s * 0.14, s * 0.40, s * 0.56, s * 0.82
    r = s * 0.085
    d.rounded_rectangle([x0, y0, x1, y1], radius=r, outline=white, width=w)

    # 右上角外链箭头（杆 + 三角箭头），独立于方框之外
    ax0, ay0 = s * 0.60, s * 0.40
    tx, ty = s * 0.83, s * 0.17

    k = 1 / math.sqrt(2)
    d.line([ax0, ay0, tx - s * 0.03 * k, ty + s * 0.03 * k], fill=white, width=w)
    d.ellipse([ax0 - w / 2, ay0 - w / 2, ax0 + w / 2, ay0 + w / 2], fill=white)

    bx, by = tx - s * 0.15 * k, ty + s * 0.15 * k
    ox, oy = s * 0.078 * k, s * 0.078 * k
    d.polygon([(tx, ty), (bx + ox, by + oy), (bx - ox, by - oy)], fill=white)

    out = Image.alpha_composite(base, art)
    out.putalpha(Image.composite(out.getchannel("A"),
                                 Image.new("L", (s, s), 0), squircle_mask(s)))
    return out.resize((px, px), Image.LANCZOS)


def main():
    out = os.path.dirname(os.path.abspath(__file__))
    targets = [
        ("ICON.PNG", 64),
        ("ICON_256.PNG", 256),
        ("app/ui/images/icon_64.png", 64),
        ("app/ui/images/icon_256.png", 256),
    ]
    for rel, px in targets:
        path = os.path.join(out, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img = render(px)
        img.save(path, "PNG", optimize=True)
        print("->", rel, px, img.mode, "corner alpha=", img.getpixel((1, 1))[3])


if __name__ == "__main__":
    main()
