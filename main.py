#!/usr/bin/env python3
"""A cat secretly running a Christmas bakery.

Pure-standard-library raster illustration.  The scene is drawn with filled
shapes at twice the final resolution and box-downsampled, which gives clean
anti-aliased edges without any third-party imaging library.  Running this
file writes a deterministic 1024x1024 PNG to /output/entry.png (falling back
to ./entry.png when /output is not writable, for local checks).
"""
import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
CURVE_STEPS = 60            # quadratic-curve stroke segments (smooth, cheap)
W = H = 1024
CW = CH = W * SS

# ---------------------------------------------------------------- palette
NAVY   = (24, 42, 66)
TEAL   = (27, 74, 78)
TEAL_D = (18, 54, 60)
CREAM  = (250, 238, 205)
PAPER  = (255, 248, 226)
WOOD   = (122, 72, 40)
WOOD_D = (84, 46, 26)
WOOD_L = (166, 104, 58)
RED    = (190, 44, 44)
RED_D  = (140, 30, 36)
GREEN  = (42, 110, 62)
GREEN_D= (28, 78, 46)
GOLD   = (244, 183, 64)
AMBER  = (255, 166, 66)
GINGER = (168, 96, 44)
GINGER_D=(124, 66, 30)
CAT    = (238, 140, 52)
CAT_D  = (196, 96, 32)
CAT_L  = (252, 190, 110)
PINK   = (244, 150, 150)
WHITE  = (255, 252, 244)
INK    = (38, 30, 34)
GREY   = (150, 150, 158)
SNOW   = (232, 242, 252)
MOON   = (250, 236, 180)


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CH * 3)

    def _row(self, y, x0, x1, col):
        y = int(y); x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
        if y < 0 or y >= CH or x1 < x0:
            return
        i = (y * CW + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, col):
        x, y, w, h = x * SS, y * SS, w * SS, h * SS
        for yy in range(int(y), int(y + h)):
            self._row(yy, x, x + w - 1, col)

    def ellipse(self, cx, cy, rx, ry, col):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._row(yy, cx - dx, cx + dx, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def ring(self, cx, cy, r, thick, col):
        cx, cy, r, thick = cx * SS, cy * SS, r * SS, thick * SS
        ri = r - thick
        for yy in range(int(cy - r), int(cy + r) + 1):
            t = (yy - cy) / r
            if abs(t) > 1:
                continue
            dxo = r * math.sqrt(1 - t * t)
            if abs(yy - cy) < ri:
                dxi = ri * math.sqrt(max(0.0, 1 - ((yy - cy) / ri) ** 2))
                self._row(yy, cx - dxo, cx - dxi, col)
                self._row(yy, cx + dxi, cx + dxo, col)
            else:
                self._row(yy, cx - dxo, cx + dxo, col)

    def poly(self, pts, col):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._row(yy, xs[i], xs[i + 1], col)

    def line(self, x1, y1, x2, y2, thick, col):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, thick / 2, col)

    def curve(self, pts, thick, col):
        """Quadratic-bezier-ish smooth stroke through control points."""
        if len(pts) == 3:
            (x0, y0), (x1, y1), (x2, y2) = pts
            prev = None
            for i in range(CURVE_STEPS + 1):
                t = i / CURVE_STEPS
                x = (1-t)**2*x0 + 2*(1-t)*t*x1 + t*t*x2
                y = (1-t)**2*y0 + 2*(1-t)*t*y1 + t*t*y2
                if prev:
                    self.line(prev[0], prev[1], x, y, thick, col)
                prev = (x, y)
        else:
            for a, b in zip(pts, pts[1:]):
                self.line(a[0], a[1], b[0], b[1], thick, col)

    def blend_ellipse(self, cx, cy, rx, ry, col, alpha):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            if yy < 0 or yy >= CH:
                continue
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            fall = math.sqrt(1 - t * t)
            for xx in range(max(0, int(cx - dx)), min(CW - 1, int(cx + dx)) + 1):
                u = (xx - cx) / rx
                a = alpha * max(0.0, 1 - u * u) * fall
                i = (yy * CW + xx) * 3
                for k in range(3):
                    self.px[i + k] = int(self.px[i + k] * (1 - a) + col[k] * a)

    def downsample(self):
        out = bytearray(W * H * 3)
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                for dy in range(SS):
                    base = ((y * SS + dy) * CW + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        r += self.px[i]; g += self.px[i + 1]; b += self.px[i + 2]
                o = (y * W + x) * 3
                n = SS * SS
                out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
        return bytes(out)


# ---------------------------------------------------------------- tiny font
FONT = {
    'A': "01110 10001 10001 11111 10001 10001 10001",
    'B': "11110 10001 10001 11110 10001 10001 11110",
    'C': "01110 10001 10000 10000 10000 10001 01110",
    'D': "11100 10010 10001 10001 10001 10010 11100",
    'E': "11111 10000 10000 11110 10000 10000 11111",
    'F': "11111 10000 10000 11110 10000 10000 10000",
    'G': "01110 10001 10000 10111 10001 10001 01111",
    'H': "10001 10001 10001 11111 10001 10001 10001",
    'I': "01110 00100 00100 00100 00100 00100 01110",
    'K': "10001 10010 10100 11000 10100 10010 10001",
    'L': "10000 10000 10000 10000 10000 10000 11111",
    'M': "10001 11011 10101 10101 10001 10001 10001",
    'N': "10001 11001 10101 10011 10001 10001 10001",
    'O': "01110 10001 10001 10001 10001 10001 01110",
    'P': "11110 10001 10001 11110 10000 10000 10000",
    'R': "11110 10001 10001 11110 10100 10010 10001",
    'S': "01111 10000 10000 01110 00001 00001 11110",
    'T': "11111 00100 00100 00100 00100 00100 00100",
    'U': "10001 10001 10001 10001 10001 10001 01110",
    'W': "10001 10001 10001 10101 10101 11011 10001",
    'Y': "10001 10001 01010 00100 00100 00100 00100",
    '&': "01100 10010 10100 01000 10101 10010 01101",
    '.': "00000 00000 00000 00000 00000 01100 01100",
    "'": "00100 00100 01000 00000 00000 00000 00000",
    '-': "00000 00000 00000 01110 00000 00000 00000",
    ' ': "00000 00000 00000 00000 00000 00000 00000",
}


def text(c, s, cx, y, scale, col, tracking=1):
    """Centred bitmap text; scale = size of one font pixel in design units."""
    w = len(s) * (5 + tracking) * scale - tracking * scale
    x = cx - w / 2
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' ']).split()
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    c.rect(x + gx * scale, y + gy * scale, scale + 0.6, scale + 0.6, col)
        x += (5 + tracking) * scale
    return w


# ---------------------------------------------------------------- pieces
def gingerbread_man(c, cx, cy, s, icing=WHITE):
    """s = overall height."""
    c.circle(cx, cy - s * 0.36, s * 0.17, GINGER)
    c.line(cx - s * 0.34, cy - s * 0.08, cx + s * 0.34, cy - s * 0.08, s * 0.17, GINGER)
    c.line(cx, cy - s * 0.22, cx, cy + s * 0.16, s * 0.30, GINGER)
    c.line(cx - s * 0.05, cy + s * 0.10, cx - s * 0.24, cy + s * 0.46, s * 0.18, GINGER)
    c.line(cx + s * 0.05, cy + s * 0.10, cx + s * 0.24, cy + s * 0.46, s * 0.18, GINGER)
    c.circle(cx - s * 0.06, cy - s * 0.39, s * 0.028, icing)
    c.circle(cx + s * 0.06, cy - s * 0.39, s * 0.028, icing)
    c.curve([(cx - s*0.07, cy - s*0.29), (cx, cy - s*0.24), (cx + s*0.07, cy - s*0.29)],
            max(2.0, s * 0.035), icing)
    for i, col in enumerate((RED, GREEN, GOLD)):
        c.circle(cx, cy - s * 0.10 + i * s * 0.13, s * 0.045, col)
    c.line(cx - s*0.34, cy - s*0.08, cx - s*0.27, cy - s*0.08, s*0.06, icing)
    c.line(cx + s*0.27, cy - s*0.08, cx + s*0.34, cy - s*0.08, s*0.06, icing)


def mince_pie(c, cx, cy, r):
    c.ellipse(cx, cy, r, r * 0.62, GINGER_D)
    c.ellipse(cx, cy - r * 0.10, r * 0.88, r * 0.52, (214, 150, 82))
    # pastry star
    for a in range(5):
        ang = -math.pi / 2 + a * 2 * math.pi / 5
        c.line(cx, cy - r * 0.10, cx + math.cos(ang) * r * 0.55,
               cy - r * 0.10 + math.sin(ang) * r * 0.34, r * 0.16, CREAM)
    c.circle(cx, cy - r * 0.10, r * 0.13, RED)


def jar(c, x, y, w, h, fill, lid=RED):
    c.rect(x, y, w, h, fill)
    c.rect(x, y, w, 7, lid)
    c.rect(x + 4, y + 12, 5, h - 20, (255, 255, 255))
    c.ellipse(x + w / 2, y + h * 0.58, w * 0.30, h * 0.20, PAPER)


def paw_print(c, cx, cy, s, col, rot=0.0):
    ca, sa = math.cos(rot), math.sin(rot)
    def pt(dx, dy):
        return cx + dx * ca - dy * sa, cy + dx * sa + dy * ca
    x, y = pt(0, s * 0.18)
    c.ellipse(x, y, s * 0.42, s * 0.34, col)
    for dx, dy in ((-0.52, -0.22), (-0.18, -0.42), (0.18, -0.42), (0.52, -0.22)):
        x, y = pt(dx * s, dy * s)
        c.ellipse(x, y, s * 0.16, s * 0.21, col)


def string_lights(c, x0, x1, y, sag, n=11):
    cols = [RED, GOLD, GREEN, (90, 170, 230), PINK]
    prev = None
    for i in range(81):
        t = i / 80
        x = x0 + (x1 - x0) * t
        yy = y + sag * 4 * t * (1 - t)
        if prev:
            c.line(prev[0], prev[1], x, yy, 3, INK)
        prev = (x, yy)
    for i in range(n):
        t = (i + 0.5) / n
        x = x0 + (x1 - x0) * t
        yy = y + sag * 4 * t * (1 - t)
        col = cols[i % len(cols)]
        c.blend_ellipse(x, yy + 16, 26, 26, col, 0.35)
        c.rect(x - 3, yy, 6, 9, INK)
        c.ellipse(x, yy + 17, 8, 11, col)
        c.circle(x - 2.5, yy + 13, 2.6, WHITE)


def garland(c, x0, x1, y, sag):
    for i in range(46):
        t = i / 45
        x = x0 + (x1 - x0) * t
        yy = y + sag * 4 * t * (1 - t)
        c.circle(x, yy, 13 - 4 * abs(t - 0.5) * 2, GREEN if i % 2 else GREEN_D)
        if i % 5 == 2:
            c.circle(x, yy + 8, 5.5, RED)
        if i % 7 == 4:
            c.circle(x, yy - 6, 4.5, GOLD)


def wreath(c, cx, cy, r):
    c.ring(cx, cy, r, r * 0.42, GREEN_D)
    c.ring(cx, cy, r * 0.94, r * 0.30, GREEN)
    for i in range(14):
        a = i * 2 * math.pi / 14
        c.circle(cx + math.cos(a) * r * 0.82, cy + math.sin(a) * r * 0.82,
                 5 if i % 2 else 6.5, RED if i % 3 else GOLD)
    # bow
    c.poly([(cx, cy + r * 0.86), (cx - 30, cy + r * 0.66), (cx - 26, cy + r * 1.10)], RED)
    c.poly([(cx, cy + r * 0.86), (cx + 30, cy + r * 0.66), (cx + 26, cy + r * 1.10)], RED)
    c.circle(cx, cy + r * 0.86, 9, RED_D)


def window(c, x, y, w, h):
    # arched snowy window, moon, rooftops, falling snow (fixed pattern)
    c.rect(x - 10, y - 10, w + 20, h + 20, WOOD_D)
    c.ellipse(x + w / 2, y + 6, w / 2 + 10, 66, WOOD_D)
    c.rect(x, y, w, h, (30, 52, 96))
    c.ellipse(x + w / 2, y + 6, w / 2, 56, (30, 52, 96))
    c.circle(x + w * 0.72, y + 58, 30, MOON)
    c.circle(x + w * 0.72 - 13, y + 50, 26, (30, 52, 96))
    for i in range(46):
        sx = x + 12 + abs(math.sin(i * 12.9898) * 43758.5453 % 1) * (w - 24)
        sy = y + 14 + abs(math.sin(i * 78.233) * 12543.21 % 1) * (h - 70)
        c.circle(sx, sy, 3.2 if i % 3 else 4.6, SNOW)
    # distant rooftops with lit windows
    c.poly([(x, y + h), (x, y + h - 52), (x + w * 0.30, y + h - 84),
            (x + w * 0.58, y + h - 52), (x + w * 0.58, y + h)], (20, 34, 64))
    c.poly([(x + w * 0.52, y + h), (x + w * 0.52, y + h - 40),
            (x + w * 0.80, y + h - 70), (x + w, y + h - 40), (x + w, y + h)],
           (16, 28, 56))
    for i, (fx, fy) in enumerate(((0.16, 0.80), (0.34, 0.86), (0.68, 0.84), (0.86, 0.78))):
        c.rect(x + w * fx, y + h * fy, 13, 16, GOLD if i % 2 else AMBER)
    c.ellipse(x + w / 2, y + h + 4, w * 0.62, 26, SNOW)
    # mullions + sill
    c.rect(x + w / 2 - 5, y - 44, 10, h + 44, WOOD_D)
    c.rect(x, y + h * 0.46, w, 10, WOOD_D)
    c.rect(x - 18, y + h + 8, w + 36, 16, WOOD)
    c.ellipse(x + w / 2, y + h + 10, w * 0.44, 11, SNOW)


def oven(c, x, y, w, h):
    # brick oven with glowing mouth full of gingerbread
    c.rect(x + w * 0.68, y - 118, 44, 130, (96, 52, 44))          # chimney
    c.rect(x + w * 0.68 - 8, y - 132, 60, 18, (70, 38, 34))
    c.ellipse(x + w * 0.68 + 22, y - 152, 20, 13, (210, 220, 232))
    c.ellipse(x + w * 0.68 + 40, y - 176, 26, 16, (196, 208, 224))
    c.rect(x, y, w, h, (128, 62, 48))
    for row in range(9):
        yy = y + 12 + row * (h - 20) / 9
        c.rect(x + 6, yy, w - 12, 4, (104, 48, 38))
        off = 34 if row % 2 else 0
        for bx in range(int(x + 40 + off), int(x + w - 20), 68):
            c.rect(bx, yy - (h - 20) / 9 + 4, 4, (h - 20) / 9 - 4, (104, 48, 38))
    # arched mouth
    mx, my, mw, mh = x + 30, y + 64, w - 60, h - 150
    c.rect(mx, my, mw, mh, INK)
    c.ellipse(mx + mw / 2, my + 4, mw / 2, 52, INK)
    c.rect(mx + 10, my + 26, mw - 20, mh - 36, (92, 34, 20))
    c.ellipse(mx + mw / 2, my + 30, mw / 2 - 10, 42, (92, 34, 20))
    for band in range(7):
        yy = my + 40 + band * (mh - 70) / 7
        c.rect(mx + 14, yy, mw - 28, (mh - 70) / 7 + 2,
               (104 + band * 13, 40 + band * 8, 22))
    c.blend_ellipse(mx + mw / 2, my + mh * 0.62, mw * 0.60, mh * 0.55, AMBER, 0.42)
    # flames
    for i, fx in enumerate((0.20, 0.38, 0.55, 0.72, 0.86)):
        fh = 58 + (i % 3) * 22
        c.poly([(mx + mw * fx - 17, my + mh - 14), (mx + mw * fx, my + mh - 14 - fh),
                (mx + mw * fx + 17, my + mh - 14)], AMBER if i % 2 else GOLD)
    c.rect(mx + 14, my + 118, mw - 28, 9, (70, 40, 24))           # upper rack
    mince_pie(c, mx + mw * 0.28, my + 104, 34)
    mince_pie(c, mx + mw * 0.55, my + 98, 38)
    mince_pie(c, mx + mw * 0.80, my + 104, 32)
    c.rect(mx + 14, my + mh - 52, mw - 28, 10, (70, 40, 24))      # rack
    gingerbread_man(c, mx + mw * 0.30, my + mh - 108, 104)
    gingerbread_man(c, mx + mw * 0.68, my + mh - 108, 104)
    # dials + handle
    for i, dx in enumerate((0.24, 0.50, 0.76)):
        c.circle(x + w * dx, y + 34, 17, CREAM)
        c.ring(x + w * dx, y + 34, 17, 4, WOOD_D)
        a = -2.2 + i * 1.5
        c.line(x + w * dx, y + 34, x + w * dx + math.cos(a) * 12,
               y + 34 + math.sin(a) * 12, 4, RED_D)
    c.rect(x + 18, y + h - 58, w - 36, 14, GREY)
    c.rect(x + 18, y + h - 58, w - 36, 5, (196, 196, 204))


def gingerbread_house(c, cx, base, s):
    w, h = s, s * 0.78
    c.rect(cx - w / 2, base - h, w, h, GINGER)
    c.poly([(cx - w * 0.62, base - h), (cx, base - h - s * 0.52),
            (cx + w * 0.62, base - h)], GINGER_D)
    c.poly([(cx - w * 0.62, base - h), (cx, base - h - s * 0.52),
            (cx - w * 0.40, base - h)], (146, 78, 38))
    # icing roof edge + dots
    for i in range(9):
        t = i / 8
        c.circle(cx - w * 0.60 + w * 1.20 * t, base - h - 2, 6, WHITE)
        c.circle(cx - w * 0.30 + w * 0.60 * t, base - h - s * 0.26, 4.5, WHITE)
    c.rect(cx - 17, base - 58, 34, 58, GINGER_D)                  # door
    c.ellipse(cx, base - 58, 17, 15, GINGER_D)
    c.circle(cx + 9, base - 28, 4, GOLD)
    for dx in (-0.32, 0.32):
        c.rect(cx + w * dx - 15, base - h + 26, 30, 34, GOLD)
        c.rect(cx + w * dx - 15, base - h + 40, 30, 4, GINGER_D)
        c.rect(cx + w * dx - 2, base - h + 26, 4, 34, GINGER_D)
    for i, col in enumerate((RED, GREEN, GOLD, PINK, RED)):
        c.circle(cx - w * 0.36 + i * w * 0.18, base - 12, 6, col)


def cat(c, cx, cy, s=1.0, tray_side=-1):
    """The baker. cy = centre of head; s scales the whole cat."""
    def X(dx): return cx + dx * s
    def Y(dy): return cy + dy * s
    # body + belly
    c.ellipse(cx, Y(300), 168 * s, 205 * s, CAT)
    c.ellipse(cx, Y(345), 112 * s, 150 * s, CAT_L)
    # arms: one holds a tray out, the other reaches to the oven dial
    c.curve([(X(-128), Y(235)), (X(-215), Y(205)), (X(-262), Y(150))], 58 * s, CAT)
    c.curve([(X(128), Y(245)), (X(248), Y(252)), (X(132), Y(96))], 56 * s, CAT)
    # apron
    c.poly([(X(-96), Y(168)), (X(96), Y(168)), (X(128), Y(478)), (X(-128), Y(478))], PAPER)
    c.poly([(X(-96), Y(168)), (X(96), Y(168)), (X(104), Y(238)), (X(-104), Y(238))],
           (255, 252, 240))
    c.line(X(-96), Y(168), X(-128), Y(478), 9 * s, RED)
    c.line(X(96), Y(168), X(128), Y(478), 9 * s, RED)
    c.line(X(-128), Y(478), X(128), Y(478), 9 * s, RED)
    c.curve([(X(-70), Y(172)), (X(0), Y(128)), (X(70), Y(172))], 12 * s, RED)
    # neckerchief
    c.poly([(X(-62), Y(150)), (X(62), Y(150)), (X(0), Y(226))], RED)
    c.circle(cx, Y(168), 15 * s, RED_D)
    # pocket with a tiny rolling pin + paw print on the apron
    c.rect(X(-58), Y(338), 116 * s, 62 * s, (244, 232, 200))
    c.line(X(-58), Y(338), X(58), Y(338), 6 * s, RED)
    c.line(X(-34), Y(340), X(-34), Y(286), 19 * s, (214, 200, 178))
    c.curve([(X(-34), Y(286)), (X(-34), Y(258)), (X(-8), Y(262))], 19 * s, (214, 200, 178))
    c.line(X(-34), Y(340), X(-34), Y(286), 14 * s, WHITE)
    c.curve([(X(-34), Y(286)), (X(-34), Y(258)), (X(-8), Y(262))], 14 * s, WHITE)
    for dy in (322, 300):
        c.line(X(-42), Y(dy), X(-26), Y(dy - 8), 7 * s, RED)
    c.line(X(-40), Y(274), X(-24), Y(264), 7 * s, RED)
    paw_print(c, X(72), Y(300), 24 * s, (232, 196, 150))
    # ears
    c.poly([(X(-128), Y(-72)), (X(-158), Y(-196)), (X(-38), Y(-128))], CAT)
    c.poly([(X(128), Y(-72)), (X(158), Y(-196)), (X(38), Y(-128))], CAT)
    c.poly([(X(-122), Y(-92)), (X(-140), Y(-168)), (X(-62), Y(-122))], PINK)
    c.poly([(X(122), Y(-92)), (X(140), Y(-168)), (X(62), Y(-122))], PINK)
    # head
    c.ellipse(cx, cy, 158 * s, 142 * s, CAT)
    c.ellipse(cx, Y(66), 104 * s, 78 * s, CAT_L)                  # muzzle
    # forehead + cheek stripes
    for dx, ln in ((-52, 44), (0, 56), (52, 44)):
        c.line(X(dx), Y(-132), X(dx), Y(-132 + ln), 15 * s, CAT_D)
    for sgn in (-1, 1):
        c.line(X(sgn * 146), Y(-6), X(sgn * 108), Y(8), 13 * s, CAT_D)
        c.line(X(sgn * 142), Y(38), X(sgn * 106), Y(46), 13 * s, CAT_D)
    # caught-in-the-act eyes: huge, round, looking straight at the viewer
    for sgn in (-1, 1):
        ex = X(sgn * 62)
        c.ellipse(ex, Y(-26), 41 * s, 47 * s, WHITE)
        c.ellipse(ex, Y(-22), 27 * s, 34 * s, (74, 150, 84))
        c.ellipse(ex, Y(-22), 13 * s, 24 * s, INK)
        c.circle(ex - 9 * s, Y(-40), 8 * s, WHITE)
        c.circle(ex + 8 * s, Y(-8), 4.5 * s, WHITE)
        # raised brows
        c.curve([(ex - 34 * s, Y(-96)), (ex, Y(-112)), (ex + 34 * s, Y(-96))],
                10 * s, CAT_D)
    # nose + small round "oops" mouth
    c.poly([(X(-17), Y(38)), (X(17), Y(38)), (cx, Y(60))], (214, 92, 104))
    c.ellipse(cx, Y(92), 17 * s, 21 * s, (120, 52, 52))
    c.ellipse(cx, Y(100), 10 * s, 11 * s, PINK)
    # flour smudge on one cheek + whiskers
    c.ellipse(X(-104), Y(58), 30 * s, 20 * s, (255, 250, 238))
    c.ellipse(X(112), Y(-64), 20 * s, 14 * s, (255, 250, 238))
    for sgn in (-1, 1):
        for dy, tilt in ((30, -14), (52, 0), (74, 14)):
            c.line(X(sgn * 66), Y(dy), X(sgn * 196), Y(dy + tilt), 5 * s,
                   (255, 246, 226))
    # chef hat, tilted, with a sprig of holly
    hx, hy = X(26), Y(-168)
    c.ellipse(hx - 74 * s, hy + 6 * s, 62 * s, 52 * s, WHITE)
    c.ellipse(hx + 66 * s, hy + 2 * s, 58 * s, 50 * s, WHITE)
    c.ellipse(hx, hy - 38 * s, 84 * s, 66 * s, WHITE)
    c.ellipse(hx - 30 * s, hy - 58 * s, 40 * s, 30 * s, (255, 255, 252))
    c.poly([(hx - 104 * s, hy + 34 * s), (hx + 104 * s, hy + 22 * s),
            (hx + 98 * s, hy + 78 * s), (hx - 98 * s, hy + 90 * s)], (244, 240, 228))
    c.line(hx - 98 * s, hy + 90 * s, hx + 98 * s, hy + 78 * s, 7 * s, (216, 208, 190))
    c.ellipse(hx + 88 * s, hy + 52 * s, 20 * s, 11 * s, GREEN)
    c.ellipse(hx + 104 * s, hy + 38 * s, 18 * s, 10 * s, GREEN_D)
    c.circle(hx + 92 * s, hy + 66 * s, 8 * s, RED)
    c.circle(hx + 106 * s, hy + 58 * s, 7 * s, RED)
    # paws (drawn last so they grip things)
    c.circle(X(-266), Y(146), 34 * s, CAT_L)
    c.circle(X(126), Y(88), 37 * s, CAT_L)
    for sgn, px, py in ((-1, -266, 146), (1, 126, 88)):
        for off in (-16, 0, 16):
            c.line(X(px + off), Y(py - 26), X(px + off), Y(py - 8), 5 * s, CAT_D)


def mouse(c, cx, base, s, scarf=RED):
    c.curve([(cx - 30 * s, base - 6 * s), (cx - 74 * s, base - 2 * s),
             (cx - 88 * s, base - 44 * s)], 7 * s, PINK)
    c.ellipse(cx, base - 34 * s, 34 * s, 36 * s, GREY)
    c.ellipse(cx + 6 * s, base - 26 * s, 22 * s, 26 * s, (214, 214, 220))
    c.circle(cx + 16 * s, base - 78 * s, 27 * s, GREY)
    c.circle(cx + 2 * s, base - 102 * s, 15 * s, GREY)
    c.circle(cx + 2 * s, base - 102 * s, 8.5 * s, PINK)
    c.circle(cx + 34 * s, base - 100 * s, 14 * s, GREY)
    c.circle(cx + 34 * s, base - 100 * s, 8 * s, PINK)
    c.ellipse(cx + 40 * s, base - 70 * s, 13 * s, 10 * s, (214, 214, 220))
    c.circle(cx + 51 * s, base - 72 * s, 4.5 * s, (214, 92, 104))
    c.circle(cx + 24 * s, base - 84 * s, 5 * s, INK)
    c.circle(cx + 26 * s, base - 86 * s, 1.8 * s, WHITE)
    c.rect(cx - 8 * s, base - 62 * s, 46 * s, 13 * s, scarf)
    c.rect(cx - 2 * s, base - 50 * s, 13 * s, 34 * s, scarf)
    c.ellipse(cx - 14 * s, base - 3 * s, 15 * s, 6 * s, GREY)
    c.ellipse(cx + 20 * s, base - 3 * s, 15 * s, 6 * s, GREY)


def draw(variant=1):
    c = Canvas()
    # ---- room: deep teal night wall, warm glow behind the cat
    for i in range(64):
        t = i / 63
        col = tuple(int(TEAL_D[k] + (TEAL[k] - TEAL_D[k]) * t) for k in range(3))
        c.rect(0, i * 12, W, 12, col)
    c.rect(0, 768, W, H - 768, (66, 42, 30))                       # floor
    for i in range(9):
        c.line(0, 792 + i * 28, W, 792 + i * 28, 3, (52, 32, 22))
    cat_x = {1: 500, 2: 590, 3: 500}[variant]
    cat_y = {1: 392, 2: 398, 3: 452}[variant]
    cat_s = {1: 1.0, 2: 0.94, 3: 1.08}[variant]
    c.blend_ellipse(cat_x, 470, 470, 450, (255, 196, 110), 0.20)
    c.blend_ellipse(880, 560, 280, 320, AMBER, 0.14)

    # ---- back wall dressing
    window(c, 52, 150, 216, 330)
    # CLOSED sign hanging in the window: the secret, in one word
    c.line(104, 196, 128, 238, 4, INK)
    c.line(216, 196, 192, 238, 4, INK)
    c.rect(92, 238, 136, 60, PAPER)
    c.rect(92, 238, 136, 8, RED)
    text(c, "CLOSED", 160, 254, 3.5, RED_D)
    wreath(c, 160, 518, 50)
    # clock at midnight
    c.circle(856, 146, 56, PAPER)
    c.ring(856, 146, 56, 10, WOOD_D)
    for i in range(12):
        a = i * math.pi / 6
        c.circle(856 + math.sin(a) * 42, 146 - math.cos(a) * 42, 3.4, INK)
    c.line(856, 146, 856, 110, 7, INK)
    c.line(856, 146, 862, 116, 5, RED_D)
    c.circle(856, 146, 6, INK)
    # shop sign
    c.rect(322, 34, 380, 92, WOOD_D)
    c.rect(334, 46, 356, 68, (96, 56, 34))
    text(c, "MEOW & CO.", 512, 58, 5.2, GOLD)
    text(c, "CHRISTMAS BAKERY", 512, 98, 2.2, CREAM)
    string_lights(c, 16, 330, 66, 44)
    string_lights(c, 694, 792, 66, 40, n=6)
    # baubles hanging beside the window
    for bx, by, col in ((306, 250, RED), (322, 330, GOLD), (300, 412, GREEN)):
        c.line(bx, by - 46, bx, by - 16, 3, INK)
        c.circle(bx, by, 17, col)
        c.circle(bx - 6, by - 6, 5, WHITE)

    # ---- oven (right), its dial under the cat's reaching paw
    oven(c, 742, 330, 262, 430)

    # ---- stool the cat stands on (legs peek either side of the counter)
    c.rect(cat_x - 150, 742, 300, 22, WOOD_D)
    c.line(cat_x - 128, 764, cat_x - 150, 884, 18, WOOD_D)
    c.line(cat_x + 128, 764, cat_x + 150, 884, 18, WOOD_D)

    # ---- the baker
    cat(c, cat_x, cat_y, cat_s)

    # tray of gingerbread men balanced on the raised paw
    tx, ty = cat_x - 266 * cat_s, cat_y + 118 * cat_s
    c.ellipse(tx, ty, 118, 24, (196, 196, 204))
    c.ellipse(tx, ty - 6, 108, 20, (226, 226, 234))
    gingerbread_man(c, tx - 62, ty - 58, 104)
    gingerbread_man(c, tx, ty - 70, 118)
    gingerbread_man(c, tx + 62, ty - 56, 100)

    # ---- counter
    c.poly([(0, 800), (1024, 800), (1024, 1024), (0, 1024)], WOOD)
    c.poly([(0, 800), (1024, 800), (1024, 838), (0, 838)], WOOD_L)
    c.rect(0, 838, 1024, 8, WOOD_D)
    for i in range(4):
        x = 46 + i * 248
        c.rect(x, 872, 196, 118, (104, 60, 34))
        c.rect(x + 12, 884, 172, 94, WOOD)
    garland(c, 30, 994, 852, 40)
    # flour dust + paw-print trail across the counter top
    for fx, fy in ((250, 826), (520, 830), (770, 824)):
        c.ellipse(fx, fy, 44, 7, (238, 224, 196))
        c.ellipse(fx + 34, fy + 3, 26, 5, (238, 224, 196))
    paw_print(c, 210, 824, 15, (255, 252, 242), 0.4)
    paw_print(c, 560, 826, 15, (255, 252, 242), -0.3)
    paw_print(c, 700, 820, 13, (255, 252, 242), 0.5)

    # goods on the counter: gingerbread house, mince pies, cake stand
    gingerbread_house(c, 138, 806, 168)
    c.ellipse(352, 800, 104, 20, (226, 226, 234))
    mince_pie(c, 300, 788, 42)
    mince_pie(c, 360, 780, 48)
    mince_pie(c, 416, 790, 40)
    # cake stand with a Christmas cake
    c.line(884, 806, 884, 742, 12, GREY)
    c.ellipse(884, 808, 58, 12, GREY)
    c.ellipse(884, 744, 96, 20, (226, 226, 234))
    c.rect(812, 676, 144, 62, (250, 244, 228))
    c.ellipse(884, 676, 72, 18, WHITE)
    c.ellipse(884, 738, 72, 16, (238, 228, 204))
    c.rect(812, 706, 144, 17, RED)
    c.circle(884, 714, 11, GOLD)
    for i in range(8):
        c.ellipse(826 + i * 17, 690, 8, 13 + (i % 3) * 5, WHITE)
    for i in range(7):
        c.circle(830 + i * 18, 664 - (6 if i % 2 else 0), 8, RED if i % 2 else GREEN)
    c.ellipse(884, 640, 22, 12, GREEN)
    c.circle(884, 652, 9, RED)
    # rolling pin + flour sack + recipe card
    c.line(470, 796, 606, 786, 30, (222, 184, 132))
    c.line(438, 798, 472, 796, 15, WOOD_D)
    c.line(604, 786, 640, 784, 15, WOOD_D)
    c.poly([(648, 806), (660, 726), (726, 726), (738, 806)], (238, 226, 196))
    c.rect(660, 726, 66, 16, (214, 196, 160))
    text(c, "FLOUR", 693, 756, 2.6, WOOD_D)
    paw_print(c, 693, 792, 12, (210, 190, 152))
    c.poly([(96, 1006), (104, 928), (236, 920), (244, 998)], PAPER)
    text(c, "SECRET", 170, 938, 2.7, RED_D)
    text(c, "RECIPE", 170, 962, 2.7, RED_D)
    paw_print(c, 170, 994, 10, CAT_D)
    # hanging sign on the counter front
    c.line(420, 862, 448, 896, 4, INK)
    c.line(604, 862, 576, 896, 4, INK)
    c.rect(408, 896, 208, 74, WOOD_D)
    c.rect(416, 904, 192, 58, (96, 56, 34))
    text(c, "TONIGHT", 512, 912, 2.6, GOLD)
    text(c, "GINGERBREAD", 512, 938, 2.4, CREAM)
    # a queue of mouse customers who know the secret, coin ready
    mouse(c, 806, 1012, 1.0, RED)
    mouse(c, 918, 1016, 0.82, GREEN)
    c.circle(858, 968, 15, GOLD)
    c.ring(858, 968, 15, 4, (196, 140, 40))
    text(c, "S", 858, 960, 2.2, (150, 104, 28))
    # striped tail tip curling over the counter edge
    c.curve([(724, 820), (792, 792), (776, 706)], 34, CAT)
    c.line(762, 776, 788, 764, 12, CAT_D)
    c.line(772, 740, 796, 734, 11, CAT_D)
    c.circle(774, 700, 19, CAT_L)
    # candle glow at the counter's left end
    c.rect(24, 742, 26, 58, CREAM)
    c.blend_ellipse(37, 716, 60, 66, AMBER, 0.5)
    c.ellipse(37, 720, 10, 17, GOLD)
    c.ellipse(37, 726, 5.5, 10, (255, 240, 190))
    return c


def write_png(path, rgb):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(
            ">I", zlib.crc32(body) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    rgb = draw(1).downsample()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        write_png(out, rgb)
    except OSError:
        write_png("entry.png", rgb)


if __name__ == "__main__":
    main()
