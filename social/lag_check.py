#!/usr/bin/env python3
"""Does a finished video lag?  python3 social/lag_check.py VIDEO.mp4 [more.mp4 ...]     exit 1 if any does

Follows 72 patches of the picture from frame to frame to a fraction of a pixel and looks, wherever something moves, for
the three things a viewer sees as lag:
  held   the picture stands still for a frame in the middle of a movement (a repeated frame)
  jump   the next frame moves about twice as far as its neighbours (a skipped frame)
  shake  the movement keeps changing speed or direction from one frame to the next (hand shake, or steps of whole pixels)
Older checks compared small, blurred copies of whole frames, so waves and compression noise hid the repeats
(25 Dec 2026: 18 scheduled reels passed them and still lagged).
A second of video fails with three or more held or jumping frames out of 30, or shake over 0.9 px. Hard cuts, still pictures and
movements that start or stop softly are not lag.
"""
import json, os, sys
import cv2
import numpy as np

T = 180


def motion(path, cache=None):
    if cache and os.path.exists(cache): return np.load(cache)['v']
    cap = cv2.VideoCapture(path); prev = None; rows = []; win = cv2.createHanningWindow((T, T), cv2.CV_32F)
    while True:
        ok, f = cap.read()
        if not ok: break
        g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        if g.shape[1] != 1080: g = cv2.resize(g, (1080, int(round(g.shape[0] * 1080 / g.shape[1]))), interpolation=cv2.INTER_AREA)
        if prev is not None:
            h, w = g.shape; ad = cv2.absdiff(prev, g); r = []
            for y in range(0, h - T + 1, T):
                for x in range(0, w - T + 1, T):
                    d = float(ad[y:y + T, x:x + T].mean())
                    if d < 0.02: r.append((0, 0, 1, d)); continue
                    (dx, dy), q = cv2.phaseCorrelate(prev[y:y + T, x:x + T].astype(np.float32), g[y:y + T, x:x + T].astype(np.float32), win)
                    r.append((dx, dy, q, d))
            rows.append(r)
        prev = g
    v = np.array(rows, np.float32)
    if cache: np.savez_compressed(cache, v=v)
    return v


def judge(v, fps=30):
    """per frame: is it held, jumping, shaking, a cut; how many patches move. A movement that starts or stops softly is not lag:
    a frame is held only if the picture moves both just before and just after it, and jumps only if it outruns both neighbours."""
    n, k, _ = v.shape; d = v[:, :, 3]; cut = np.median(d, 1) > 22
    ok = (v[:, :, 2] > 0.10) | (d < 0.02)
    xy = np.where(ok[..., None], v[:, :, :2], np.nan); sp = np.hypot(xy[..., 0], xy[..., 1]); s0 = np.nan_to_num(sp)
    held = np.zeros(n, bool); jump = np.zeros(n, bool); shake = np.zeros(n); mov = np.zeros(n, int)
    for t in range(n):
        if cut[t]: continue
        a = t
        while a > max(0, t - 3) and not cut[a - 1]: a -= 1
        b = t
        while b < min(n - 1, t + 3) and not cut[b + 1]: b += 1
        if a == t or b == t: continue
        before, after = s0[a:t].max(0), s0[t + 1:b + 1].max(0); base = np.minimum(before, after)
        act = np.isfinite(sp[t]) & (np.maximum(before, after) < 60) & (np.maximum(base, s0[t]) > 0.45); mov[t] = act.sum()
        if act.sum() < 5: continue
        held[t] = np.mean((sp[t][act] < 0.3 * base[act]) & (base[act] > 0.45)) > 0.6
        near = np.maximum(s0[t - 1], s0[t + 1])[act]; jump[t] = np.mean(sp[t][act] > 1.6 * np.maximum(near, 0.4)) > 0.6
        A = lambda q: xy[q] - (xy[q - 1] + xy[q + 1]) / 2 if 0 < q < n - 1 else np.zeros_like(xy[t])
        acc = np.hypot(*A(t).T); jit = np.hypot(*(A(t) - (A(t - 1) + A(t + 1)) / 2).T)     # an eased pan speeds up steadily, a shaking hand keeps reversing:
        acc = np.fmin(acc, 2.5 * jit); acc = acc[act & np.isfinite(acc)]                     # only changes that reverse within about 8 frames count as shake
        if len(acc) > 4: shake[t] = np.median(acc)
    return held, jump, shake, cut, mov


def shots(cut, n):
    e = [0] + [i + 1 for i in np.nonzero(cut)[0]] + [n]; return [(a, b) for a, b in zip(e, e[1:]) if b - a >= 8]


def report(path, cache=None, fps=30):
    v = motion(path, cache); held, jump, shake, cut, mov = judge(v, fps); out = []
    for a, b in shots(cut, len(v)):
        for s in range(a, b, fps):   # judged second by second, so a short lag cannot hide in a long still shot
            e = min(b, s + fps); m = (mov[s:e] >= 5)
            if m.sum() < 8: continue
            bad = float(((held[s:e] | jump[s:e]) & m).sum() / max(m.sum(), fps - 1))     # one or two odd frames (a soft cut starting) are not lag, three are
            sh = float(np.median(shake[s:e][m]))
            out.append(dict(t=round(s / fps, 1), bad=round(bad, 3), shake=round(sh, 2), new=round(fps * (1 - float((held[s:e] & m).sum() / m.sum())), 1)))
    lag = [x for x in out if x['bad'] > 0.07 or x['shake'] > 0.9]
    return dict(file=os.path.basename(path), seconds=round(len(v) / fps, 1), lag_seconds=len(lag), worst=max([x['bad'] for x in out], default=0), worst_shake=max([x['shake'] for x in out], default=0), lag=lag)


if __name__ == '__main__':
    fail = False
    for p in sys.argv[1:]:
        r = report(p); fail |= r['lag_seconds'] > 0
        print(f"{'LAGS  ' if r['lag_seconds'] else 'SMOOTH'} {r['file']}  {r['lag_seconds']} laggy seconds of {r['seconds']}  worst: {r['worst']:.0%} held/skipped, shake {r['worst_shake']:.2f} px" +
              ''.join(f"\n         at {x['t']}s: {x['bad']:.0%} held/skipped ({x['new']:.0f} new pictures a second), shake {x['shake']} px" for x in r['lag'][:12]))
    sys.exit(1 if fail else 0)
