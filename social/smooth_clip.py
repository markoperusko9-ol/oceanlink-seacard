#!/usr/bin/env python3
"""Turn a raw phone clip into a steady, lag-free 1080x1920 shot at 30 fps, at any slow-motion speed.

python3 social/smooth_clip.py IN.mp4 OUT.mp4 --speed 0.3 [--start F] [--end F] [--secs S] [--steady 10] [--grade "eq=..."]

Why (25 Dec 2026): reels kept "lagging" because short clips were slowed by repeating frames (a 60 fps clip at speed 0.3
shows 18 new pictures a second). Here every one of the 30 pictures a second is new: the clip is read frame by frame, hand
shake is filtered out of the camera path, and positions that fall between two camera frames are drawn by moving both
neighbours along their optical flow. Between 60 fps frames the movement is 1-2 px, so nothing smears.

--start/--end  first and last source frame to use (the last frame of a trimmed phone clip is usually a repeat: it is dropped)
--speed        1 = real time. 60 fps clips look right from 0.2 to 1, 30 fps clips from 0.5 to 1
--secs         stop after this many seconds of output
--steady       how strongly hand shake is filtered, in source frames (0 = leave the camera path alone)
--x --y        which part of a wide clip to keep (0 to 1, 0.5 = middle)
--pre          ffmpeg filter for the raw clip first, e.g. crop=756:1344:8:306 to leave another company's funnel out
--roi A:B      follow only this band of the height when steadying, e.g. 0.3:0.55 for the horizon instead of the waves
Prints the output length, how much was cropped, and the smoothness of the result (see social/lag_check.py).
"""
import argparse, json, math, subprocess, sys
import cv2
import numpy as np

W, H, FPS = 1080, 1920, 30
SW, SH = 1296, 2304          # working size: 20% larger than the frame, so steadying never shows an edge or softens


def probe(p):
    j = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'packet=pts_time', '-of', 'json', p]))
    t = sorted(float(x['pts_time']) for x in j['packets'] if x.get('pts_time') not in (None, 'N/A'))
    d = np.diff(t)
    return len(t), 1 / float(np.median(d))


def read(p, grade, start=0, end=0, x=0.5, y=0.5, pre=''):
    vf = (pre + ',' if pre else '') + f'scale={SW}:{SH}:force_original_aspect_ratio=increase:flags=lanczos,crop={SW}:{SH}:(iw-{SW})*{x}:(ih-{SH})*{y}' + (',' + grade if grade else '')
    r = subprocess.Popen(['ffmpeg', '-v', 'fatal', '-i', p, '-an', '-vf', vf, '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    n = SW * SH * 3; out = []; k = 0
    while end <= 0 or k < end:           # only the part that is used stays in memory
        b = r.stdout.read(n)
        if len(b) < n: break
        if k >= start: out.append(np.frombuffer(b, np.uint8).reshape(SH, SW, 3))
        k += 1
    r.stdout.close(); r.kill(); r.wait(); return out


ROI = None                   # (y0, y1) as shares of the height: only follow this band (say the horizon, not the waves)


def step(a, b):
    """similarity transform a -> b as (dx, dy, rotation, log scale) about the frame centre, in working pixels"""
    k = 0.5; pa = cv2.resize(a, None, fx=k, fy=k, interpolation=cv2.INTER_AREA); pb = cv2.resize(b, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    msk = None
    if ROI: msk = np.zeros(pa.shape, np.uint8); msk[int(ROI[0] * pa.shape[0]):int(ROI[1] * pa.shape[0])] = 255
    p = cv2.goodFeaturesToTrack(pa, 900, 0.008, 10, mask=msk)
    if p is None or len(p) < 30: return (0, 0, 0, 0)
    lk = dict(winSize=(25, 25), maxLevel=4, criteria=(3, 40, 0.002))
    q, s1, _ = cv2.calcOpticalFlowPyrLK(pa, pb, p, None, **lk); r, s2, _ = cv2.calcOpticalFlowPyrLK(pb, pa, q, None, **lk)
    ok = (s1[:, 0] == 1) & (s2[:, 0] == 1) & (np.linalg.norm((r - p)[:, 0], axis=1) < 0.4)
    if ok.sum() < 30: return (0, 0, 0, 0)
    c = np.array([pa.shape[1] / 2, pa.shape[0] / 2])
    M, inl = cv2.estimateAffinePartial2D(p[ok][:, 0] - c, q[ok][:, 0] - c, method=cv2.RANSAC, ransacReprojThreshold=0.8, maxIters=4000, confidence=0.999)
    if M is None: return (0, 0, 0, 0)
    return (M[0, 2] / k, M[1, 2] / k, math.atan2(M[1, 0], M[0, 0]), math.log(math.hypot(M[0, 0], M[1, 0])))


def gauss(x, s):
    if s <= 0: return x.copy()
    r = int(4 * s); k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2); k /= k.sum(); out = np.empty_like(x)
    for j in range(x.shape[1]):   # extend by point reflection, so the ends keep their direction instead of bending inwards
        v = x[:, j]; m = min(r, len(v) - 1); a = 2 * v[0] - v[m:0:-1]; b = 2 * v[-1] - v[-2:-m - 2:-1]
        a = np.pad(a, (r - len(a), 0), mode='edge'); b = np.pad(b, (0, r - len(b)), mode='edge')
        out[:, j] = np.convolve(np.concatenate([a, v, b]), k, mode='valid')
    return out


def mat(dx, dy, rot, ls, zoom):
    """output pixel -> working pixel, undoing a camera offset (dx, dy, rot, ls) and cropping in by zoom"""
    s = math.exp(ls) / zoom; c, d = math.cos(rot) * s, math.sin(rot) * s
    k = SW / W
    return np.array([[c * k, -d * k, SW / 2 + dx - (c * W / 2 - d * H / 2) * k], [d * k, c * k, SH / 2 + dy - (d * W / 2 + c * H / 2) * k]], np.float64)


class Shot:
    """A steadied camera shot that can be read at any fractional frame position."""

    def __init__(self, src, grade='', steady=10, start=0, end=0, roi=None, reverse=False, maxzoom=1.35, x=0.5, y=0.5, pre=''):
        global ROI
        ROI = roi; _, self.fps = probe(src); fr = read(src, grade, start, end, x, y, pre)
        g = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in fr]
        for _ in range(3):
            if len(g) > 2 and cv2.absdiff(g[-1], g[-2]).mean() < 0.25: g.pop(); fr.pop()      # repeated last frame of a trimmed clip
        if reverse: fr.reverse(); g.reverse()
        self.fr = fr; self.last = len(fr) - 1
        st = np.array([step(g[k], g[k + 1]) for k in range(len(g) - 1)]); path = np.vstack([np.zeros(4), np.cumsum(st, 0)])
        off = path - gauss(path, steady)       # what the hand added on top of the intended move
        self.zoom = 1.0; self.shake = float(np.abs(off[:, :2]).max() / SW * W)
        while self.zoom < maxzoom and not self._inside(off): self.zoom += 0.005      # crop just enough that no edge ever shows
        self.M = [mat(*d, self.zoom) for d in off]; self.st = {}; self.fl = {}
        self.dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); self.dis.setUseSpatialPropagation(True)
        self.yy, self.xx = np.mgrid[0:H, 0:W].astype(np.float32)

    def _inside(self, off):
        for d in off:
            M = mat(*d, self.zoom)
            for x, y in ((0, 0), (W, 0), (0, H), (W, H)):
                u, v = M @ np.array([x, y, 1.0])
                if u < 0 or v < 0 or u > SW - 1 or v > SH - 1: return False
        return True

    def steady(self, i):
        if i not in self.st:
            for k in [k for k in self.st if abs(k - i) > 2]: del self.st[k]
            self.st[i] = cv2.warpAffine(self.fr[i], self.M[i], (W, H), flags=cv2.INTER_LANCZOS4 | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REFLECT)
        return self.st[i]

    def flows(self, i):
        if i not in self.fl:
            self.fl.clear(); s = 0.4
            p, q = (cv2.resize(cv2.cvtColor(self.steady(j), cv2.COLOR_BGR2GRAY), None, fx=s, fy=s, interpolation=cv2.INTER_AREA) for j in (i, i + 1))
            self.fl[i] = [cv2.resize(cv2.GaussianBlur(z, (0, 0), 1.5), (W, H), interpolation=cv2.INTER_LINEAR) / s for z in (self.dis.calc(p, q, None), self.dis.calc(q, p, None))]
        return self.fl[i]

    def at(self, p):
        p = min(max(p, 0), self.last); i = min(int(p + 1e-6), self.last); u = p - i
        if u < 0.02 or i >= self.last: return self.steady(i)
        if u > 0.98: return self.steady(i + 1)
        f, b = self.flows(i); t = float(u)
        t0 = -(1 - t) * t * f + t * t * b; t1 = (1 - t) ** 2 * f - t * (1 - t) * b
        x0 = cv2.remap(self.steady(i), self.xx + t0[..., 0], self.yy + t0[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        x1 = cv2.remap(self.steady(i + 1), self.xx + t1[..., 0], self.yy + t1[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        im = cv2.addWeighted(x0, 1 - t, x1, t, 0)
        # where the two disagree (spray, foam appearing), take the nearer camera frame instead of a double image
        d = cv2.GaussianBlur(cv2.absdiff(x0, x1).max(2), (0, 0), 3); m = np.clip((d.astype(np.float32) - 14) / 20, 0, 1)
        if m.max() > 0:
            near = x0 if t < 0.5 else x1; m = cv2.merge([(m * 255).astype(np.uint8)] * 3)
            im = cv2.add(cv2.multiply(im, 255 - m, scale=1 / 255), cv2.multiply(near, m, scale=1 / 255))
        return im

    def write(self, out, n, per, turn=0, first=0.0):
        """n output frames, per = camera frames per output frame, first = camera frame to begin with. With turn > 0 the shot may be longer than the clip: near its
        end it slows, eases round and drifts back (only for a part that is covered, such as the blurred end card)."""
        enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-vf', 'scale=out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int',
                                '-c:v', 'libx264', '-preset', 'medium', '-crf', '10', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', out], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        p, v = first, per
        for k in range(n):
            enc.stdin.write(self.at(p).tobytes())
            if k == n - 1: break
            if turn and v > -per and self.last - p <= per * turn / math.pi + per: v = max(-per, v - 2 * per / turn)   # constant braking through zero
            p += v
            if p > self.last or p < 0: raise SystemExit(f'{out}: clip too short for {n} frames at {per:.3f}')
        enc.stdin.close(); enc.wait()


def main():
    a = argparse.ArgumentParser(); a.add_argument('src'); a.add_argument('out'); a.add_argument('--speed', type=float, default=1.0)
    a.add_argument('--start', type=int, default=0); a.add_argument('--end', type=int, default=0); a.add_argument('--secs', type=float, default=0)
    a.add_argument('--steady', type=float, default=10); a.add_argument('--grade', default=''); a.add_argument('--reverse', action='store_true')
    a.add_argument('--roi', default=''); a.add_argument('--x', type=float, default=0.5); a.add_argument('--y', type=float, default=0.5); a.add_argument('--pre', default=''); a.add_argument('--maxzoom', type=float, default=1.35)
    o = a.parse_args()
    c = Shot(o.src, o.grade, o.steady, o.start, o.end, tuple(float(x) for x in o.roi.split(':')) if o.roi else None, o.reverse, o.maxzoom, o.x, o.y, o.pre)
    per = o.speed * c.fps / FPS; n = int(math.floor(c.last / per + 1e-6)) + 1
    if o.secs: n = min(n, int(round(o.secs * FPS)))
    c.write(o.out, n, per)
    print(f'{o.out}: {n / FPS:.2f} s from {c.last + 1} camera frames at {c.fps:.0f} fps, speed {o.speed}, crop {c.zoom:.3f}, shake removed up to {c.shake:.1f} px')


if __name__ == '__main__':
    main()
