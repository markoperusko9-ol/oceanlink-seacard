#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""'Who gives way?' reels: a COLREG situation as a puzzle, answered in the last third.

  python3 social/who_gives_way.py <scenario> <footage.mp4> <out_dir> [seed] [start_s] [slow]

scenario   crossing (Rule 15) | head-on (Rule 14) | overtaking (Rule 13) | stand-on (Rules 15 and 17) | fog (Rule 19)
           overtaken (Rule 13, she comes up on your quarter) | doubt (Rule 14, head-on or crossing?)
           no-action (Rule 17, the give-way ship does nothing) | fog-quarter (Rule 19, target abaft your beam)
footage    real ship clip for the hook; start_s = where to start in it, slow = 2 plays it at half speed
           (short 60 fps clips need slowing to fill the 3.2 s hook)

0-3.2 s   real ship footage with the big hook caption and the countdown from frame 1
3.2-9.6   bright plan view of the two ships closing, question pinned on top, countdown running
9.6-14.4  countdown hits 00.00, the answer plays out (who alters, which way) with the rule on a card
14.4-17.6 end card naming both stores
Cuts sit on 1.6 s bar lines so social/music.py lands its drop and chime on them.
Writes <out_dir>/video.mp4 and cover.jpg (the hook frame).
"""
import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
W, H, FPS = 1080, 1920, 30
T_HOOK, T_ANS, T_END, T_ALL = 3.2, 9.6, 14.4, 17.6
FONT = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
FONT_M = '/usr/share/fonts/opentype/inter/Inter-Medium.otf'
INK, WHITE, AMBER, CYAN, RED = (5, 6, 9), (255, 255, 255), (245, 165, 36), (0, 229, 255), (242, 85, 90)
S = 2  # supersampling for the plan view


def F(size, medium=False):
    return ImageFont.truetype(FONT_M if medium else FONT, size)


# ---------- paths: each ship is a list of (t, x, y) knots; position and heading are read off it ----------
def bez(p0, c1, c2, p3, n=24):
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

    def at(self, t):
        k = self.knots
        if t <= k[0][0]:
            i = 0
        elif t >= k[-1][0]:
            i = len(k) - 2
        else:
            i = max(j for j in range(len(k) - 1) if k[j][0] <= t)
        (t0, x0, y0), (t1, x1, y1) = k[i], k[i + 1]
        u = 0 if t1 == t0 else (t - t0) / (t1 - t0)  # runs on straight before the first and after the last knot
        return x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, math.atan2(x1 - x0, -(y1 - y0))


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
    base = np.repeat((top + (bot - top) * yy)[:, None, :], W, 1)
    fw, fh = W + 300, H + 300  # larger than the frame, so it drifts through a window with no wrap seam
    n = rng.standard_normal((fh // 24 + 2, fw // 24 + 2))
    n = np.asarray(Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize((fw, fh), Image.BICUBIC), float) / 255 - .5
    return base, n


_FOG = []


def fog_noise():
    """Big soft blobs for the fog bank, in -0.5..0.5. Larger than the frame so it can drift without a seam."""
    if not _FOG:
        fw, fh = W + 520, H + 300
        n = np.random.default_rng(11).standard_normal((fh // 120 + 2, fw // 120 + 2))
        _FOG.append(np.asarray(Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize((fw, fh), Image.BICUBIC), float) / 255 - .5)
    return _FOG[0]


def hull(d, x, y, hdg, own):
    L, B = 300, 68
    pts = [(0, -L / 2), (B * .34, -L / 2 + 46), (B / 2, -L / 2 + 104), (B / 2, L / 2 - 14), (B * .36, L / 2), (-B * .36, L / 2),
           (-B / 2, L / 2 - 14), (-B / 2, -L / 2 + 104), (-B * .34, -L / 2 + 46)]
    c, s = math.cos(hdg), math.sin(hdg)
    tr = lambda p: ((x + p[0] * c - p[1] * s) * S, (y + p[0] * s + p[1] * c) * S)
    d.polygon([tr((p[0] * 1.16, p[1] * 1.04 + 5)) for p in pts], fill=(4, 40, 62, 90))  # shadow on the water
    d.polygon([tr(p) for p in pts], fill=(236, 240, 244, 255) if own else (222, 78, 52, 255), outline=(16, 34, 48, 255), width=3)
    d.polygon([tr(p) for p in [(-B / 2 + 9, L / 2 - 84), (B / 2 - 9, L / 2 - 84), (B / 2 - 9, L / 2 - 26), (-B / 2 + 9, L / 2 - 26)]],
              fill=(250, 252, 255, 255), outline=(16, 34, 48, 255), width=2)  # accommodation block aft
    if own:  # four LNG tanks
        for k in range(4):
            cx, cy = tr((0, -L / 2 + 86 + k * 36))
            d.ellipse([cx - 15 * S, cy - 15 * S, cx + 15 * S, cy + 15 * S], fill=(0, 200, 228, 255), outline=(16, 34, 48, 255), width=2)
    else:  # container stacks
        cols = [(250, 190, 60), (60, 130, 200), (240, 240, 240), (60, 170, 120)]
        for k in range(5):
            q = [(-B / 2 + 11, -L / 2 + 90 + k * 25), (B / 2 - 11, -L / 2 + 90 + k * 25), (B / 2 - 11, -L / 2 + 110 + k * 25), (-B / 2 + 11, -L / 2 + 110 + k * 25)]
            d.polygon([tr(p) for p in q], fill=cols[k % 4] + (255,))


def wake(d, tr, t):
    """Foam trail astern (dots drawn far-to-near so it fades smoothly round a turn) plus two faint, narrow arms."""
    n = 56
    stern = []
    for k in range(n + 1):
        x, y, h = tr.at(t - k * 0.09)
        stern.append((x - math.sin(h) * 140, y + math.cos(h) * 140, h))
    for k in range(n, 0, -1):
        x, y, h = stern[k]; a = (1 - k / n) ** 1.4; r = 11 + k * 0.42
        d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], fill=(255, 255, 255, int(150 * a)))
    for side in (1, -1):
        prev = None
        for k in range(0, n + 1, 2):
            x, y, h = stern[k]; sp = (12 + k * 1.15) * side
            cur = (x + math.cos(h) * sp, y + math.sin(h) * sp)
            if prev:
                d.line([prev[0] * S, prev[1] * S, cur[0] * S, cur[1] * S], fill=(255, 255, 255, int(70 * (1 - k / n))), width=3 * S)
            prev = cur


def dashed(d, a, b, fill, width, dash=22, gap=16):
    n = math.dist(a, b)
    if n < 1:
        return
    ux, uy = (b[0] - a[0]) / n, (b[1] - a[1]) / n
    p = 0
    while p < n:
        q = min(p + dash, n)
        d.line([(a[0] + ux * p) * S, (a[1] + uy * p) * S, (a[0] + ux * q) * S, (a[1] + uy * q) * S], fill=fill, width=width * S)
        p += dash + gap


def chip(d, xy, s, fg, bg, size=30, anchor='l'):
    f = F(size); tw = f.getlength(s); a, de = f.getmetrics(); th = a + de
    x = xy[0] - (tw + 28 if anchor == 'r' else (tw / 2 + 14 if anchor == 'c' else 0))
    d.rounded_rectangle([x, xy[1], x + tw + 28, xy[1] + th + 14], radius=9, fill=bg)
    d.text((x + 14, xy[1] + 7), s, font=f, fill=fg)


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
    sh = int(t * 14)
    n1 = noise[300 - sh:300 - sh + H, 150 - sh // 2:150 - sh // 2 + W]
    n2 = noise[sh // 3:sh // 3 + H, 300 - sh:300 - sh + W][::-1]
    arr = base + (n1 * 26 + n2 * 14)[..., None]
    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).convert('RGBA')
    L = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    ox, oy, oh = sc['own'].at(t); tx, ty, th = sc['tgt'].at(t)
    for r in (300, 560):  # range rings round own ship
        d.ellipse([(ox - r) * S, (oy - r) * S, (ox + r) * S, (oy + r) * S], outline=(255, 255, 255, 34), width=2 * S)
    wake(d, sc['own'], t); wake(d, sc['tgt'], t)
    if t < T_ANS:
        bow = lambda x, y, h, k=160: (x + math.sin(h) * k, y - math.cos(h) * k)
        if sc.get('sector') == 'own':  # your sternlight sector: she is overtaking when she comes up from inside it
            r = 430
            d.pieslice([(ox - r) * S, (oy - r) * S, (ox + r) * S, (oy + r) * S], 22.5, 157.5, fill=(255, 255, 255, 34), outline=(255, 255, 255, 150), width=3 * S)
        if sc['risk']:
            dashed(d, bow(ox, oy, oh), CP, (255, 255, 255, 170), 4); dashed(d, bow(tx, ty, th), CP, (255, 255, 255, 170), 4)
            p = 0.5 + 0.5 * math.sin(t * 7); r = 26 + 10 * p
            d.ellipse([(CP[0] - r) * S, (CP[1] - r) * S, (CP[0] + r) * S, (CP[1] + r) * S], outline=RED + (255,), width=6 * S)
            d.ellipse([(CP[0] - 8) * S, (CP[1] - 8) * S, (CP[0] + 8) * S, (CP[1] + 8) * S], fill=RED + (255,))
        else:
            r = 430  # her sternlight sector: you are overtaking when you come up from inside it (more than 22.5 deg abaft her beam)
            d.pieslice([(tx - r) * S, (ty - r) * S, (tx + r) * S, (ty + r) * S], 22.5, 157.5, fill=(255, 255, 255, 34), outline=(255, 255, 255, 150), width=3 * S)
            dashed(d, bow(ox, oy, oh), bow(tx, ty, th, -160), (255, 255, 255, 170), 4)
    else:  # the track still to run, so the manoeuvre reads before it happens
        for trk, col in ((sc['own'], CYAN + (210,)), (sc['tgt'], (255, 255, 255, 150))):
            pts = [trk.at(t + k * 0.25)[:2] for k in range(1, 12)]
            for a, b in zip(pts[::2], pts[1::2]):
                d.line([a[0] * S, a[1] * S, b[0] * S, b[1] * S], fill=col, width=5 * S)
    hull(d, tx, ty, th, False)
    if not sc.get('fog'):
        hull(d, ox, oy, oh, True)
    im.alpha_composite(L.resize((W, H), Image.LANCZOS))
    if sc.get('fog'):  # drifting haze over everything but your own ship: she is a radar target, not a ship in sight
        a = np.clip(0.42 + 0.5 * fog_noise()[280 - sh:280 - sh + H, sh * 2:sh * 2 + W], 0.2, 0.64)[..., None]
        arr = np.asarray(im.convert('RGB'), float)
        im = Image.fromarray((arr * (1 - a) + np.array([228, 233, 237.]) * a).astype(np.uint8)).convert('RGBA')
        L = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0)); hull(ImageDraw.Draw(L), ox, oy, oh, True)
        im.alpha_composite(L.resize((W, H), Image.LANCZOS))
    if t >= T_END:  # the end card stands alone
        return im
    d = ImageDraw.Draw(im)
    chip(d, (ox + 54, oy + 20), 'YOU', INK + (255,), CYAN + (255,), 36)
    lab, lfg, lbg = sc.get('tgt_name', 'OTHER SHIP'), INK + (255,), (255, 255, 255, 240)
    if sc['lab'] in ('l', 'r'):  # beside her, never up under the pinned question
        chip(d, (tx + (54 if sc['lab'] == 'r' else -54), max(ty - 30, 330)), lab, lfg, lbg, 32, 'l' if sc['lab'] == 'r' else 'r')
    else:
        lx = tx + sc.get('lab_dx', 0)  # nudged sideways when she runs close alongside your own label
        chip(d, (min(max(lx, 150), W - 20), ty - 104 - 150 * abs(math.cos(th))), lab, lfg, lbg, 32, 'r' if lx > W - 240 else 'c')
    if t < T_ANS:
        note = sc.get('note', 'Bearing steady · range closing' if sc['risk'] else 'More than 22.5° abaft her beam')
        nx, na = sc.get('note_at', (W / 2, 'c'))  # to one side when a ship comes up through the middle of the bottom band
        chip(d, (nx, 1500 - 66), note, (255, 255, 255, 255), (15, 18, 23, 225), 34, na)
    return im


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


def hook_frames(footage, start, slow, n):
    vf = 'setpts=%s*PTS,' % slow if slow != 1 else ''
    if slow not in (1, 2):  # odd factors: blend between source frames instead of stuttering
        vf += 'minterpolate=fps=%d:mi_mode=blend,' % FPS
    vf += 'scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,fps=%d,eq=brightness=0.02:saturation=1.08' % (W, H, W, H, FPS)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-i', footage, '-an', '-vf', vf, '-frames:v', str(n),
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    fr = [Image.frombytes('RGB', (W, H), raw[i:i + W * H * 3]) for i in range(0, len(raw) - W * H * 3 + 1, W * H * 3)]
    assert len(fr) >= n - 2, 'footage too short for the hook: %d of %d frames (slow it down or start earlier)' % (len(fr), n)
    fr += [fr[-1]] * (n - len(fr))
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


def render(name, footage, out, seed=3, start=0.0, slow=1.0):
    sc = SC[name]; os.makedirs(out, exist_ok=True)
    base, noise = water()
    lay = hook_layer(sc['hook']), pin_layer(sc['pin']), answer_layer(sc), end_layer()
    nh = int(round(T_HOOK * FPS)); hf = hook_frames(footage, start, slow, nh)
    silent = os.path.join(out, 'silent.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE)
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


if __name__ == '__main__':
    a = sys.argv
    render(a[1], a[2], a[3], int(a[4]) if len(a) > 4 else 3, float(a[5]) if len(a) > 5 else 0.0, float(a[6]) if len(a) > 6 else 1.0)
