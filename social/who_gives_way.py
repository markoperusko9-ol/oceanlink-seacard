#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""'Who gives way?' reels: a COLREG situation as a puzzle, answered in the last third.

  python3 social/who_gives_way.py <scenario> <footage.mp4> <out_dir> [seed] [start_s]

scenario   crossing (Rule 15) | head-on (Rule 14) | overtaking (Rule 13) | stand-on (Rules 15 and 17) | fog (Rule 19)
           overtaken (Rule 13, she comes up on your quarter) | doubt (Rule 14, head-on or crossing?)
           no-action (Rule 17, the give-way ship does nothing) | fog-quarter (Rule 19, target abaft your beam)
footage    ship clip for the hook, made by social/smooth_clip.py; start_s = where to start in it

0-3.2 s   real ship footage with the big hook caption and the countdown from frame 1
3.2-9.6   bright plan view of the two ships closing, question pinned on top, countdown running
9.6-14.4  countdown hits 00.00, the answer plays out (who alters, which way) with the rule on a card
14.4-17.6 end card naming both stores
Cuts sit on 1.6 s bar lines so social/music.py lands its drop and chime on them.
Writes <out_dir>/video.mp4 and cover.jpg (the hook frame).

Smooth by construction (25 Dec 2026, Marko: "laggy videos"): the hook must be a clip made by social/smooth_clip.py (30 new
pictures a second, steady), and in the plan view everything that moves is drawn at its exact position, never rounded to
whole pixels. Before, ships, labels and water moved in whole-pixel steps, which showed as a stutter. The finished reel is
checked with social/lag_check.py; exit 1 = it lags, don't schedule it.
"""
import bisect, math, os, subprocess, sys
import cairocffi as cairo          # pip install cairocffi
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30
T_HOOK, T_ANS, T_END, T_ALL = 3.2, 9.6, 14.4, 17.6
FONT = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
FONT_M = '/usr/share/fonts/opentype/inter/Inter-Medium.otf'
INK, WHITE, AMBER, CYAN, RED = (5, 6, 9), (255, 255, 255), (245, 165, 36), (0, 229, 255), (242, 85, 90)


def F(size, medium=False):
    return ImageFont.truetype(FONT_M if medium else FONT, size)


# ---------- paths: each ship is a list of (t, x, y) knots; position and heading are read off it ----------
def bez(p0, c1, c2, p3, n=160):
    out = []
    for i in range(n + 1):
        u = i / n
        a, b, c, d = (1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u * u, u ** 3
        out.append((a * p0[0] + b * c1[0] + c * c2[0] + d * p3[0], a * p0[1] + b * c1[1] + c * c2[1] + d * p3[1]))
    return out


class Track:
    def __init__(self, legs):
        """legs: [(t0, t1, [points])]; points are covered at constant speed within each leg."""
        self.knots = []
        for t0, t1, pts in legs:
            d = [0.0]
            for a, b in zip(pts, pts[1:]):
                d.append(d[-1] + math.dist(a, b))
            for p, s in zip(pts, d):
                self.knots.append((t0 + (t1 - t0) * (s / d[-1] if d[-1] else 0), p[0], p[1]))

        self.ts = [k[0] for k in self.knots]

    def pos(self, t):
        k = self.knots
        if t <= k[0][0]:
            i = 0
        elif t >= k[-1][0]:
            i = len(k) - 2
        else:
            i = max(0, bisect.bisect_right(self.ts, t) - 1)
        while i < len(k) - 2 and k[i + 1][0] == k[i][0]: i += 1
        (t0, x0, y0), (t1, x1, y1) = k[i], k[i + 1]
        u = 0 if t1 == t0 else (t - t0) / (t1 - t0)  # runs on straight before the first and after the last knot
        return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u

    def at(self, t):
        """position, and the heading read over a third of a second, so she swings smoothly instead of in small steps"""
        x, y = self.pos(t); (xa, ya), (xb, yb) = self.pos(t - 0.17), self.pos(t + 0.17)
        return x, y, math.atan2(xb - xa, -(yb - ya))


def track(a, b, *curves, k=2.0):
    """Approach a->b up to the answer, then carry on along the curves at k times the approach speed
    (the answer plays out faster than the approach, both ships by the same factor)."""
    pts = [b]
    for c in curves:
        pts += list(c)[1:] if tuple(c[0]) == tuple(pts[-1]) else list(c)
    n = sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))
    return Track([(0, T_ANS, [a, b]), (T_ANS, T_ANS + n / (math.dist(a, b) / T_ANS * k), pts)])


CP = (540, 720)
OWN_A, OWN_B = (540, 1560), (540, 1040)  # your own approach in the crossing scenes
# a ship from your port side that alters to starboard and passes astern of you
PORT_TGT = track((-235, 720), (245, 720), bez((245, 720), (300, 720), (340, 780), (350, 880)),
                 bez((350, 880), (358, 960), (430, 1000), (560, 1000)), [(560, 1000), (1700, 1000)], k=2.2)
# a faster ship coming up from 36 deg abaft your starboard beam on a steady bearing (you make half her speed)
SLOW_A, SLOW_B = (540, 1280), (540, 1000)
QTR_A, QTR_B = (1100, 1690), (820, 1205)
# box = side of the countdown box in the plan view, lab = side of the OTHER SHIP label (None = above her)
SC = {
    'crossing': dict(
        rule='COLREG Rule 15',
        hook=[("She's on your", 'S'), ('STARBOARD', 'K'), ('bow. Who gives way?', 'S')],
        pin="She's on your starboard bow. Who gives way?",
        answer='YOU DO.',
        why=['She is on your starboard side, so you', 'keep out of her way. If you can, do not', 'cross ahead of her.'],
        risk=True, box='l', lab=None,
        own=track(OWN_A, OWN_B, bez((540, 1040), (540, 950), (600, 930), (700, 930)),
                  bez((700, 930), (790, 930), (830, 860), (830, 760)), [(830, 760), (830, -900)], k=2.2),
        tgt=track((1380, 720), (860, 720), [(860, 720), (-1200, 720)], k=2.2),
    ),
    'head-on': dict(
        rule='COLREG Rule 14',
        hook=[('Ship dead ahead,', 'S'), ('HEAD-ON.', 'K'), ('Who turns?', 'S')],
        pin='Head-on, reciprocal courses. Who turns?',
        answer='BOTH.',
        why=['Each ship alters course to starboard,', 'so they pass port to port.'],
        risk=True, box='r', lab='l',
        own=Track([(0, T_ANS, [(540, 1525), (540, 960)]),
                   (T_ANS, 12.4, bez((540, 960), (540, 860), (700, 840), (700, 700))),
                   (12.4, T_ALL, [(700, 700), (700, 300)])]),
        tgt=Track([(0, T_ANS, [(540, -85), (540, 480)]),
                   (T_ANS, 12.4, bez((540, 480), (540, 580), (380, 600), (380, 740))),
                   (12.4, T_ALL, [(380, 740), (380, 1140)])]),
    ),
    'overtaking': dict(
        rule='COLREG Rule 13',
        hook=[("You're", 'S'), ('OVERTAKING', 'K'), ('her. Who keeps clear?', 'S')],
        pin="You're overtaking her. Who keeps clear?",
        answer='YOU DO.',
        why=['The overtaking vessel keeps out of the', 'way until she is finally past and clear.'],
        risk=False, box='r', lab='l',
        own=Track([(0, T_ANS, [(540, 1560), (540, 960)]),
                   (T_ANS, 12.0, bez((540, 960), (540, 870), (720, 850), (720, 740))),
                   (12.0, T_ALL, [(720, 740), (720, 250)])]),
        tgt=Track([(0, T_ALL, [(540, 640), (540, 330)])]),
    ),
    'stand-on': dict(
        rule='COLREG Rules 15 and 17',
        hook=[("She's on your", 'S'), ('PORT', 'K'), ('bow. Who gives way?', 'S')],
        pin="She's on your port bow. Who gives way?",
        answer='SHE DOES.',
        why=['You are on her starboard side, so she', 'keeps out of your way. You keep your', 'course and speed.'],
        risk=True, box='r', lab=None,
        own=track(OWN_A, OWN_B, [(540, 1040), (540, -900)], k=2.2),
        tgt=PORT_TGT,
    ),
    'fog': dict(
        rule='COLREG Rule 19',
        hook=[('Thick fog.', 'S'), ('PORT BOW', 'K'), ('target. Stand on?', 'S')],
        pin='Fog. Radar target on your port bow. Stand on?',
        answer='NO.',
        why=['In fog and not in sight, nobody stands', 'on. Act in ample time and avoid altering', 'to port for a ship forward of your beam.'],
        risk=True, box='r', lab=None, fog=True, tgt_name='RADAR TARGET', note='Radar only · bearing steady, range closing',
        own=track(OWN_A, OWN_B, bez((540, 1040), (540, 930), (640, 900), (730, 840)),
                  bez((730, 840), (790, 800), (810, 740), (810, 640)), [(810, 640), (810, -900)], k=2.2),
        tgt=PORT_TGT,
    ),
    'overtaken': dict(
        rule='COLREG Rule 13',
        hook=[('Faster ship on your', 'S'), ('QUARTER', 'K'), ('Who keeps clear?', 'S')],
        pin='On your starboard quarter. Who keeps clear?',
        answer='SHE DOES.',
        why=['More than 22.5° abaft your beam she is', 'overtaking, not crossing. She keeps', 'clear. You hold course and speed.'],
        risk=True, box='l', lab=None, lab_dx=120, sector='own', note='More than 22.5° abaft your beam',
        own=track(SLOW_A, SLOW_B, [(540, 1000), (540, -900)], k=2.2),
        tgt=track(QTR_A, QTR_B, bez(QTR_B, (790, 1153), (900, 1060), (900, 960)), [(900, 960), (900, -900)], k=2.2),
    ),
    'doubt': dict(
        rule='COLREG Rule 14',
        hook=[('Fine on your bow.', 'S'), ('HEAD-ON', 'K'), ('or crossing?', 'S')],
        pin='Fine on your starboard bow. Head-on or crossing?',
        answer='HEAD-ON.',
        why=['If you are in any doubt, assume it is', 'head-on. Both alter course to starboard', 'and pass port to port.'],
        risk=True, box='l', lab='r',
        own=Track([(0, T_ANS, [(540, 1525), (540, 960)]),
                   (T_ANS, 12.4, bez((540, 960), (540, 860), (700, 840), (700, 700))),
                   (12.4, T_ALL, [(700, 700), (700, 300)])]),
        tgt=Track([(0, T_ANS, [(705, -73), (590, 480)]),
                   (T_ANS, 12.4, bez((590, 480), (572, 568), (380, 600), (380, 740))),
                   (12.4, T_ALL, [(380, 740), (380, 1140)])]),
    ),
    'no-action': dict(
        rule='COLREG Rule 17',
        hook=[('She must give way.', 'S'), ('NOT TURNING', 'K'), ('Keep standing on?', 'S')],
        pin="She's on your port bow and not altering. Stand on?",
        answer='NO. ACT.',
        why=['Once it is clear she is not acting, you', 'may manoeuvre. Do not turn to port for', 'a ship on your own port side.'],
        risk=True, box='r', lab=None, note='Bearing steady · she is not altering',
        own=track(OWN_A, OWN_B, bez((540, 1040), (540, 950), (610, 890.75), (700, 920)), [(700, 920), (1500, 1180)], k=2.2),
        tgt=track((-235, 720), (245, 720), [(245, 720), (1700, 720)], k=2.2),
    ),
    'fog-quarter': dict(
        rule='COLREG Rule 19',
        hook=[('Thick fog. Radar target', 'S'), ('ABAFT', 'K'), ('your beam. Turn where?', 'S')],
        pin='Fog. Target on your starboard quarter. Turn which way?',
        answer='TO PORT.',
        why=['Not in sight, so the overtaking rule', 'does not apply. Avoid turning towards', 'a ship abeam or abaft your beam.'],
        risk=True, box='l', lab=None, lab_dx=150, fog=True, tgt_name='RADAR TARGET', note='Radar only · closing from your quarter',
        own=track(SLOW_A, SLOW_B, bez((540, 1000), (540, 910), (470, 840), (380, 800)), [(380, 800), (-900, 231)], k=2.2),
        tgt=track(QTR_A, QTR_B, bez(QTR_B, (790, 1153), (880, 1070), (910, 980)), [(910, 980), (1270, -100)], k=2.2),
    ),
}


# ---------- drawing ----------
def water():
    rng = np.random.default_rng(7)
    yy = np.linspace(0, 1, H)[:, None]
    top, bot = np.array([30, 126, 172.]), np.array([46, 158, 200.])
    base = np.repeat((top + (bot - top) * yy)[:, None, :], W, 1).astype(np.float32)
    fw, fh = W + 300, H + 300  # larger than the frame, so it drifts through a window with no wrap seam
    n = rng.standard_normal((fh // 24 + 2, fw // 24 + 2))
    n = np.asarray(Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize((fw, fh), Image.BICUBIC), np.float32) / 255 - .5
    return base, cv2.GaussianBlur(n, (0, 0), 3)   # the blur removes the 8-bit steps that would crawl when it drifts


def window(n, x, y, flip=False):
    """a frame-sized window into a noise map at an exact, fractional position"""
    m = cv2.warpAffine(n, np.float32([[1, 0, x], [0, 1, y]]), (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
    return m[::-1] if flip else m


_FOG = []


def fog_noise():
    """Big soft blobs for the fog bank, in -0.5..0.5. Larger than the frame so it can drift without a seam."""
    if not _FOG:
        fw, fh = W + 520, H + 300
        n = np.random.default_rng(11).standard_normal((fh // 120 + 2, fw // 120 + 2))
        n = np.asarray(Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize((fw, fh), Image.BICUBIC), np.float32) / 255 - .5
        _FOG.append(cv2.GaussianBlur(n, (0, 0), 12))
    return _FOG[0]


def rgba(c, col):
    c.set_source_rgba(col[0] / 255, col[1] / 255, col[2] / 255, (col[3] if len(col) > 3 else 255) / 255)


def poly(c, pts, fill=None, line=None, width=1.5):
    c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; c.close_path()
    if fill: rgba(c, fill); c.fill_preserve() if line else c.fill()
    if line: rgba(c, line); c.set_line_width(width); c.stroke()


def disc(c, x, y, r, fill=None, line=None, width=1.5):
    c.new_path(); c.arc(x, y, r, 0, 2 * math.pi)
    if fill: rgba(c, fill); c.fill_preserve() if line else c.fill()
    if line: rgba(c, line); c.set_line_width(width); c.stroke()


def seg(c, a, b, col, width):
    rgba(c, col); c.set_line_width(width); c.move_to(*a); c.line_to(*b); c.stroke()


def hull(c, x, y, hdg, own):
    L, B = 300, 68
    pts = [(0, -L / 2), (B * .34, -L / 2 + 46), (B / 2, -L / 2 + 104), (B / 2, L / 2 - 14), (B * .36, L / 2), (-B * .36, L / 2),
           (-B / 2, L / 2 - 14), (-B / 2, -L / 2 + 104), (-B * .34, -L / 2 + 46)]
    c.save(); c.translate(x, y); c.rotate(hdg); c.set_line_join(cairo.LINE_JOIN_ROUND)
    poly(c, [(p[0] * 1.16, p[1] * 1.04 + 5) for p in pts], fill=(4, 40, 62, 90))  # shadow on the water
    poly(c, pts, fill=(236, 240, 244) if own else (222, 78, 52), line=(16, 34, 48))
    poly(c, [(-B / 2 + 9, L / 2 - 84), (B / 2 - 9, L / 2 - 84), (B / 2 - 9, L / 2 - 26), (-B / 2 + 9, L / 2 - 26)], fill=(250, 252, 255), line=(16, 34, 48), width=1)
    if own:  # four LNG tanks
        for k in range(4): disc(c, 0, -L / 2 + 86 + k * 36, 15, fill=(0, 200, 228), line=(16, 34, 48), width=1)
    else:  # container stacks
        cols = [(250, 190, 60), (60, 130, 200), (240, 240, 240), (60, 170, 120)]
        for k in range(5): rgba(c, cols[k % 4]); c.rectangle(-B / 2 + 11, -L / 2 + 90 + k * 25, B - 22, 20); c.fill()
    c.restore()


def wake(c, tr, t):
    """Foam trail astern (dots drawn far-to-near so it fades smoothly round a turn) plus two faint, narrow arms."""
    n = 56
    stern = []
    for k in range(n + 1):
        x, y, h = tr.at(t - k * 0.09)
        stern.append((x - math.sin(h) * 140, y + math.cos(h) * 140, h))
    c.push_group(); c.set_operator(cairo.OPERATOR_SOURCE)   # dots replace each other, they do not add up
    for k in range(n, 0, -1):
        x, y, h = stern[k]; a = (1 - k / n) ** 1.4; r = 11 + k * 0.42
        disc(c, x, y, r, fill=(255, 255, 255, 150 * a))
    c.pop_group_to_source(); c.paint()
    for side in (1, -1):
        prev = None
        for k in range(0, n + 1, 2):
            x, y, h = stern[k]; sp = (12 + k * 1.15) * side
            cur = (x + math.cos(h) * sp, y + math.sin(h) * sp)
            if prev: seg(c, prev, cur, (255, 255, 255, 70 * (1 - k / n)), 3)
            prev = cur


def dashed(c, a, b, fill, width, dash=22, gap=16):
    if math.dist(a, b) < 1: return
    c.save(); c.set_dash([dash, gap]); seg(c, a, b, fill, width); c.restore()


_CHIP = {}


def surf(im):
    """a Pillow picture as a cairo surface"""
    a = np.asarray(im.convert('RGBA'), np.float32); al = a[..., 3:] / 255
    b = np.dstack([a[..., 2:3] * al, a[..., 1:2] * al, a[..., 0:1] * al, a[..., 3:]]); b = np.ascontiguousarray(np.clip(b + .5, 0, 255).astype(np.uint8))
    s = cairo.ImageSurface.create_for_data(bytearray(b.tobytes()), cairo.FORMAT_ARGB32, im.width, im.height, im.width * 4); return s


def chip(c, xy, s, fg, bg, size=30, anchor='l'):
    """a text label, drawn once and then placed at its exact position in every frame"""
    key = (s, fg, bg, size)
    if key not in _CHIP:
        f = F(size * 2); tw = f.getlength(s); a, de = f.getmetrics(); th = a + de
        im = Image.new('RGBA', (int(tw) + 56 + 8, th + 28 + 8), (bg[0], bg[1], bg[2], 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([4, 4, 4 + tw + 56, 4 + th + 28], radius=18, fill=bg); d.text((4 + 28, 4 + 14), s, font=f, fill=fg)
        im = im.resize((im.width // 2, im.height // 2), Image.LANCZOS); _CHIP[key] = (surf(im), tw / 2)
    sf, tw = _CHIP[key]
    x = xy[0] - (tw + 28 if anchor == 'r' else (tw / 2 + 14 if anchor == 'c' else 0))
    c.save(); c.translate(x - 2, xy[1] - 2); c.set_source_surface(sf, 0, 0); c.get_source().set_filter(cairo.FILTER_BILINEAR); c.paint(); c.restore()


def hook_layer(lines):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); maxw = W - 90 - 150; y = 400
    for s, kind in lines:
        size, lo, step, stroke = (200, 120, 4, 8) if kind == 'K' else (76, 56, 2, 6)
        while F(size).getlength(s) > maxw and size > lo:
            size -= step
        a, de = F(size).getmetrics()
        d.text((90, y), s, font=F(size), fill=(AMBER if kind == 'K' else WHITE) + (255,), stroke_width=stroke, stroke_fill=INK + (204,))
        y += int((a + de) * (0.98 if kind == 'K' else 1.12))
    assert y < 920, 'hook too tall: it must clear the countdown block'
    return im


def pin_layer(s):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); size = 54
    while F(size).getlength(s) > W - 2 * 70 - 60 and size > 36:
        size -= 2
    f = F(size); tw = f.getlength(s); a, de = f.getmetrics(); th = a + de
    x0 = (W - tw) / 2 - 30; y0 = 268 - th / 2 - 16
    d.rounded_rectangle([x0, y0, x0 + tw + 60, y0 + th + 32], radius=14, fill=(15, 18, 23, 238), outline=AMBER + (120,), width=2)
    d.text(((W - tw) / 2, y0 + 16), s, font=f, fill=AMBER + (255,))
    return im


def answer_layer(sc):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    h = 206 + 56 * len(sc['why']); y0 = 1490 - h
    d.rounded_rectangle([60, y0, 1020, 1490], radius=14, fill=(15, 18, 23, 242), outline=(255, 255, 255, 36), width=2)
    d.text((100, y0 + 24), sc['rule'].upper(), font=F(30), fill=(79, 217, 238, 255))
    d.text((96, y0 + 56), sc['answer'], font=F(112), fill=AMBER + (255,))
    for i, s in enumerate(sc['why']):
        d.text((100, y0 + 186 + i * 56), s, font=F(43, True), fill=(242, 244, 247, 255))
    return im


def end_layer(sub='Full lesson and quiz in the Learn tab'):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([70, 430, 1010, 1290], radius=22, fill=(8, 9, 12, 246), outline=(255, 255, 255, 40), width=2)
    k = 9.5; ox, oy = (W - 32 * k) / 2, 520
    for x, y, s, r, col in [(3.4, 21.6, 4.6, 1.4, '#0B5D75'), (8.2, 17.4, 5.2, 1.6, '#0E86A6'), (13.6, 12.4, 5.8, 1.8, '#00B0D2'),
                            (19.6, 6.6, 6.6, 2, '#00E5FF'), (23.4, 13.8, 5.4, 1.7, '#00B0D2'), (18.4, 18.6, 4.8, 1.5, '#0E86A6')]:
        d.rounded_rectangle([ox + x * k, oy + y * k, ox + (x + s) * k, oy + (y + s) * k], radius=r * k, fill=col)
    f = F(84); a, b = 'OCEAN ', 'LINK'; tw = f.getlength(a + b); x = (W - tw) / 2
    d.text((x, 850), a, font=f, fill=(242, 244, 247, 255)); d.text((x + f.getlength(a), 850), b, font=f, fill=CYAN + (255,))
    s = sub; f2 = F(44, True)
    d.text(((W - f2.getlength(s)) / 2, 982), s, font=f2, fill=(201, 206, 214, 255))
    d.rounded_rectangle([138, 1090, 942, 1194], radius=10, fill=CYAN + (255,))
    s = 'Free on App Store & Google Play'; f3 = F(40); a3, d3 = f3.getmetrics()
    d.text(((W - f3.getlength(s)) / 2, 1142 - (a3 + d3) / 2), s, font=f3, fill=INK + (255,))
    return im


def scene(sc, t, base, noise):
    sh = t * 14
    arr = base + (window(noise, 150 - sh / 2, 300 - sh) * 26 + window(noise, 300 - sh, sh / 3, True) * 14)[..., None]
    rgb = np.clip(arr + 0.5, 0, 255).astype(np.uint8)
    buf = np.empty((H, W, 4), np.uint8); buf[..., :3] = rgb[..., ::-1]; buf[..., 3] = 255
    sf = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_ARGB32, W, H, W * 4); c = cairo.Context(sf); c.set_antialias(cairo.ANTIALIAS_BEST)
    ox, oy, oh = sc['own'].at(t); tx, ty, th = sc['tgt'].at(t)
    for r in (300, 560): disc(c, ox, oy, r, line=(255, 255, 255, 34), width=2)  # range rings round own ship
    wake(c, sc['own'], t); wake(c, sc['tgt'], t)
    if t < T_ANS:
        bow = lambda x, y, h, k=160: (x + math.sin(h) * k, y - math.cos(h) * k)
        def sector(x, y, r=430):
            c.new_path(); c.move_to(x, y); c.arc(x, y, r, math.radians(22.5), math.radians(157.5)); c.close_path()
            rgba(c, (255, 255, 255, 34)); c.fill_preserve(); rgba(c, (255, 255, 255, 150)); c.set_line_width(3); c.stroke()
        if sc.get('sector') == 'own': sector(ox, oy)  # your sternlight sector: she is overtaking when she comes up from inside it
        if sc['risk']:
            # dashes are measured from the crossing point, so they stand still while the ships eat them up
            dashed(c, CP, bow(ox, oy, oh), (255, 255, 255, 170), 4); dashed(c, CP, bow(tx, ty, th), (255, 255, 255, 170), 4)
            p = 0.5 + 0.5 * math.sin(t * 7); disc(c, *CP, 26 + 10 * p, line=RED, width=6); disc(c, *CP, 8, fill=RED)
        else:  # her sternlight sector: you are overtaking when you come up from inside it (more than 22.5 deg abaft her beam)
            sector(tx, ty); dashed(c, bow(tx, ty, th, -160), bow(ox, oy, oh), (255, 255, 255, 170), 4)
    else:  # the track still to run, so the manoeuvre reads before it happens; its dashes also stand still
        for trk, col in ((sc['own'], CYAN + (210,)), (sc['tgt'], (255, 255, 255, 150))):
            t1 = t + 2.75; k0 = math.ceil(t / 0.25)
            for k in range(k0 - 1, int(t1 / 0.25) + 1):
                if k % 2: continue
                a, b = max(k * 0.25, t + 0.25), min((k + 1) * 0.25, t1)
                if b > a: seg(c, trk.at(a)[:2], trk.at(b)[:2], col, 5)
    hull(c, tx, ty, th, False)
    if sc.get('fog'):  # drifting haze over everything but your own ship: she is a radar target, not a ship in sight
        sf.flush(); a = np.clip(0.42 + 0.5 * window(fog_noise(), sh * 2, 280 - sh), 0.2, 0.64)[..., None]
        buf[..., :3] = np.clip(buf[..., :3] * (1 - a) + np.array([237, 233, 228.], np.float32) * a + 0.5, 0, 255).astype(np.uint8); sf.mark_dirty()
    hull(c, ox, oy, oh, True)
    if t < T_END:  # the end card stands alone
        chip(c, (ox + 54, oy + 20), 'YOU', INK + (255,), CYAN + (255,), 36)
        lab, lfg, lbg = sc.get('tgt_name', 'OTHER SHIP'), INK + (255,), (255, 255, 255, 240)
        if sc['lab'] in ('l', 'r'):  # beside her, never up under the pinned question
            chip(c, (tx + (54 if sc['lab'] == 'r' else -54), max(ty - 30, 330)), lab, lfg, lbg, 32, 'l' if sc['lab'] == 'r' else 'r')
        else:
            lx = tx + sc.get('lab_dx', 0)  # nudged sideways when she runs close alongside your own label
            chip(c, (min(max(lx, 150), W - 170), ty - 104 - 150 * abs(math.cos(th))), lab, lfg, lbg, 32, 'c')
        if t < T_ANS:
            note = sc.get('note', 'Bearing steady · range closing' if sc['risk'] else 'More than 22.5° abaft her beam')
            nx, na = sc.get('note_at', (W / 2, 'c'))  # to one side when a ship comes up through the middle of the bottom band
            chip(c, (nx, 1500 - 66), note, (255, 255, 255, 255), (15, 18, 23, 225), 34, na)
    sf.flush()
    return Image.fromarray(buf[..., 2::-1].copy()).convert('RGBA')


def countdown(im, t, x0, y0, alpha=1.0):
    """SECONDS TO DECIDE, in hundredths, from frame 1 to 00.00 exactly on the answer. Red for the last 3 seconds."""
    v = max(0.0, T_ANS - t); lay = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    d.rounded_rectangle([x0, y0, x0 + 432, y0 + 210], radius=14, fill=(15, 18, 23, 228))
    f = F(31, True); x = x0 + 26
    for ch in 'SECONDS TO DECIDE':  # letter-spaced caps
        d.text((x, y0 + 22), ch, font=f, fill=(255, 255, 255, 190)); x += f.getlength(ch) + 3
    d.text((x0 + 24, y0 + 54), '%05.2f' % v, font=F(132), fill=(RED if v < 3 else AMBER) + (255,), features=['tnum'])
    if alpha < 1:
        lay.putalpha(lay.getchannel('A').point(lambda p: int(p * alpha)))
    im.alpha_composite(lay)


def box_xy(sc):
    return (64 if sc['box'] == 'l' else W - 64 - 432, 356)


def hook_frames(footage, start, n):
    """n camera pictures, one per frame, from a clip made by social/smooth_clip.py"""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', footage, '-an', '-vf', 'select=gte(n\\,%d),scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d' % (int(round(start * FPS)), W, H, W, H),
                          '-fps_mode', 'passthrough', '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    fr = [Image.frombytes('RGB', (W, H), raw[i:i + W * H * 3]) for i in range(0, len(raw) - W * H * 3 + 1, W * H * 3)]
    assert len(fr) >= n, 'footage too short for the hook: %d of %d frames (make a longer clip with smooth_clip.py)' % (len(fr), n)
    mean = float(np.mean([np.asarray(f.convert('L').resize((54, 96))).mean() for f in fr[::8]]))
    if mean < 118:  # dim clip (bridge interiors): lift the midtones so the hook is never a dark frame
        e = max(0.72, math.log(118 / 255) / math.log(mean / 255))
        lut = [int(round(255 * (v / 255) ** e)) for v in range(256)] * 3
        fr = [f.point(lut) for f in fr]
    return fr


def frame(sc, t, base, noise, lay, hook_fr=None):
    """One finished frame at time t. lay = (hook, pin, answer, end) layers."""
    hook, pin, ans, end = lay
    if t < T_HOOK:
        fr = hook_fr.convert('RGBA'); fr.alpha_composite(hook); countdown(fr, t, 90, 950)
        return fr
    fr = scene(sc, t, base, noise)
    if t < T_ANS:
        fr.alpha_composite(pin); countdown(fr, t, *box_xy(sc))
        return fr
    if t < T_ANS + 0.6:  # 00.00 stays a beat, then clears
        countdown(fr, t, *box_xy(sc), alpha=1 - (t - T_ANS) / 0.6)
    card, t0, ramp = (ans, T_ANS, 0.3) if t < T_END else (end, T_END, 0.35)
    a = min(1, (t - t0) / ramp); c = card.copy(); c.putalpha(c.getchannel('A').point(lambda v: int(v * a))); fr.alpha_composite(c)
    return fr


def render(name, footage, out, seed=3, start=0.0):
    sc = SC[name]; os.makedirs(out, exist_ok=True)
    base, noise = water()
    lay = hook_layer(sc['hook']), pin_layer(sc['pin']), answer_layer(sc), end_layer()
    nh = int(round(T_HOOK * FPS)); hf = hook_frames(footage, start, nh)
    silent = os.path.join(out, 'silent.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                            '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
                            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', silent], stdin=subprocess.PIPE)
    for i in range(int(round(T_ALL * FPS))):
        fr = frame(sc, i / FPS, base, noise, lay, hf[i] if i < nh else None)
        if i == 6:
            fr.convert('RGB').save(os.path.join(out, 'cover.jpg'), quality=90)
        enc.stdin.write(fr.convert('RGB').tobytes())
    enc.stdin.close(); enc.wait()
    from music import make_bed
    wav = os.path.join(out, 'bed.wav'); make_bed(T_ALL, [T_HOOK, T_ANS, T_END], wav, seed)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', wav, '-c:v', 'copy', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
                    '-ar', '48000', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', os.path.join(out, 'video.mp4')], check=True)
    os.remove(silent); os.remove(wav)  # audio is written at 48 kHz: loudnorm leaves 96 kHz, above what Instagram and Facebook accept
    import lag_check
    lag = lag_check.report(os.path.join(out, 'video.mp4'))
    print('LAGS, do not schedule: %s' % lag['lag'] if lag['lag_seconds'] else 'SMOOTH: 0 laggy seconds'); return 1 if lag['lag_seconds'] else 0


if __name__ == '__main__':
    a = sys.argv
    sys.exit(render(a[1], a[2], a[3], int(a[4]) if len(a) > 4 else 3, float(a[5]) if len(a) > 5 else 0.0))
