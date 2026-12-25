"""Smooth out laggy (juddering) footage in a finished reel without touching its text, audio or timing.

  python3 social/dejudder.py IN.mp4 OUT.mp4

Footage that was slowed past its frame rate, or 24/25 fps footage in a 30 fps reel, shows up as repeated frames
in the middle of movement (a stutter). This finds every frame that repeats the one before while the frames
around it move, and replaces it with an in-between frame made by optical flow from its two neighbours.
Frames that already move, still frames, app screens and text animations are copied as they are (worked on in
YUV, so colours don't shift), and the audio is copied unchanged. Prints how many frames were replaced, and how many repeats it left on fast pans
(there the in-between frame would smear, so those shots need replacing instead).
(Marko, 20 Dec 2026: no laggy shots.)
Not enough on its own: reels repaired with this still lagged (25 Dec 2026). Build the reel again with smooth_clip.py shots and check it with lag_check.py.
"""
import sys, os, subprocess, json, numpy as np, cv2

src, dst = sys.argv[1], sys.argv[2]
info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                  'stream=width,height,r_frame_rate,color_space,color_range', '-of', 'json', src],
                                 capture_output=True, text=True).stdout)['streams'][0]
W, H = info['width'], info['height']; fps = info['r_frame_rate']
YS, CS = W * H, (W // 2) * (H // 2)


def decode():
    d = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'], stdout=subprocess.PIPE)
    while True:
        b = d.stdout.read(YS + 2 * CS)
        if len(b) < YS + 2 * CS: break
        a = np.frombuffer(b, np.uint8)
        yield a[:YS].reshape(H, W), a[YS:YS + CS].reshape(H // 2, W // 2), a[YS + CS:].reshape(H // 2, W // 2)
    d.stdout.close(); d.wait()


# pass 1: small luma copies only (memory stays low); find repeated frames inside movement
small = [cv2.resize(y, (270, int(270 * H / W))).astype(np.float32) for y, u, v in decode()]
n = len(small)
diff = [0.0] + [float(np.abs(small[i] - small[i - 1]).mean()) for i in range(1, n)]
_d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
def _m(a, b):   # median optical-flow motion (phase correlation locks onto static text and misses pans)
    f = _d.calc(a.astype(np.uint8), b.astype(np.uint8), None); return float(np.median(np.hypot(f[..., 0], f[..., 1])))
move = [0.0] + [_m(small[i - 1], small[i]) for i in range(1, n)]
del small
held = [False] * n
for i in range(1, n - 1):
    still = diff[i] < 0.6
    around = [move[j] for j in range(max(1, i - 3), min(n, i + 4)) if j != i]
    held[i] = still and sum(m >= 0.3 for m in around) >= 2     # a repeat between moving frames = stutter
WIN = [tuple(float(x) for x in w.split('-')) for w in os.environ.get('DEJ_WIN', '').split(',') if w]   # optional: only these seconds
if WIN: held = [h and any(a <= i / eval(fps) <= b for a, b in WIN) for i, h in enumerate(held)]
dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
SW, SH = W // 2, H // 2
gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
cx, cy = np.meshgrid(np.arange(W // 2, dtype=np.float32), np.arange(H // 2, dtype=np.float32))


hx, hy = np.meshgrid(np.arange(SW, dtype=np.float32), np.arange(SH, dtype=np.float32))
import os
BAD = float(os.environ.get('DEJ_BAD', 0.20))      # share of pixels whose forward and backward flow disagree by more than 2 px (half size)


def between(a, b, t):
    """In-between frame, or None when the flow can't be trusted (fast pan, parallax, occlusion): then the
    repeat is left in place, because a smeared in-between frame looks worse than the stutter."""
    A, B = cv2.resize(a[0], (SW, SH)), cv2.resize(b[0], (SW, SH))
    hab, hba = dis.calc(A, B, None), dis.calc(B, A, None)
    back = cv2.remap(hba, hx + hab[..., 0], hy + hab[..., 1], cv2.INTER_LINEAR)
    if float((np.hypot(*(hab + back).transpose(2, 0, 1)) > 2).mean()) > BAD:
        return None
    if float(np.median(np.hypot(hab[..., 0], hab[..., 1]))) * 2 < 1.2:
        return None   # the picture barely moves: an animation or a still shot with changing text or digits,
                      # where an in-between frame would morph the digits; a repeat there doesn't show
    fab = cv2.resize(hab, (W, H)) * 2; fba = cv2.resize(hba, (W, H)) * 2
    out = []
    for k, (pa, pb) in enumerate(zip(a, b)):
        if k == 0: X, Y, s = gx, gy, 1.0; f1, f2 = fba, fab
        else: X, Y, s = cx, cy, 0.5; f1, f2 = cv2.resize(fba, (W // 2, H // 2)), cv2.resize(fab, (W // 2, H // 2))
        wa = cv2.remap(pa, X + f1[..., 0] * s * t, Y + f1[..., 1] * s * t, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        wb = cv2.remap(pb, X + f2[..., 0] * s * (1 - t), Y + f2[..., 1] * s * (1 - t), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        out.append(cv2.addWeighted(wa, 1 - t, wb, t, 0))
    return out


def write(p): enc.stdin.write(b''.join(np.ascontiguousarray(x).tobytes() for x in p))


cs = ['-colorspace', info['color_space']] if info.get('color_space') else []
cr = ['-color_range', info['color_range']] if info.get('color_range') else []
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{W}x{H}', '-r', fps, '-i', '-',
                        '-i', src, '-map', '0:v', '-map', '1:a?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p',
                        *cs, *cr, '-c:a', 'copy', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
# pass 2: stream; a run of repeated frames waits for the next real frame, then gets in-between frames
fixed = 0; left = 0; last = None; last_i = -1; pending = []
for i, f in enumerate(decode()):
    if held[i] and last is not None:
        pending.append(i); continue
    for j in pending:
        m = between(last, f, (j - last_i) / (i - last_i))
        if m is None and os.environ.get('DEJ_BLEND'):     # optional fallback: a soft blend of the two neighbours
            m = [cv2.addWeighted(x, 1 - (j - last_i) / (i - last_i), y, (j - last_i) / (i - last_i), 0) for x, y in zip(last, f)]
        if m is None: write(last); left += 1
        else: write(m); fixed += 1
    pending = []
    write(f); last, last_i = f, i
for j in pending: write(last)
enc.stdin.close(); enc.wait()
print(f'{fixed} of {n} frames replaced ({fixed / max(n, 1):.0%}), {left} repeats left where the flow is unreliable -> {dst}')
