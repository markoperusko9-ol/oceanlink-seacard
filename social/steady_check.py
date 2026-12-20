"""Steady-footage check for reels (Marko, 20 Dec 2026: no shaking camera in reels).

  python3 social/steady_check.py CLIP [START SECONDS SPEED]

Measures frame-to-frame camera movement with phase correlation at 270 px wide over the part of the clip a cut uses
(default: the whole clip) and prints the jitter (how much the movement changes from one frame to the next) in px.
The first and last 3 frames are skipped, so a cut at the edge of a window in a finished reel is not counted as shake.
Exit 0 = STEADY (jitter <= 0.25 px and no jump over 4 px), exit 1 = SHAKY: don't use that part.
A smooth pan or a ship rolling slowly passes; a hand-held walk or a wobbling phone fails.
"""
import sys, cv2, numpy as np

LIMIT, JUMP = 0.25, 4.0


def jitter(path, start=0.0, secs=None, speed=1.0):
    cap = cv2.VideoCapture(path); fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    need = int(secs / speed * fps) if secs else 10 ** 9
    prev, mv = None, []
    while len(mv) < need:
        ok, f = cap.read()
        if not ok: break
        h, w = f.shape[:2]
        g = cv2.cvtColor(cv2.resize(f, (270, int(270 * h / w))), cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prev is not None and g.shape == prev.shape:
            (dx, dy), _ = cv2.phaseCorrelate(prev, g); mv.append((dx, dy))
        prev = g
    m = np.array(mv)[3:-3]                  # skip the first and last frames: a cut at the window edge is not shake
    if len(m) < 3: return None, None
    return float(np.abs(np.diff(m, axis=0)).mean()), float(np.abs(m).max())


if __name__ == '__main__':
    a = sys.argv[1:]
    j, mx = jitter(a[0], float(a[1]) if len(a) > 1 else 0, float(a[2]) if len(a) > 2 else None, float(a[3]) if len(a) > 3 else 1)
    ok = j is not None and j <= LIMIT and mx <= JUMP
    print(f"{'STEADY' if ok else 'SHAKY '} jitter {j:.2f}px  max move {mx:.1f}px  {a[0]}")
    sys.exit(0 if ok else 1)
