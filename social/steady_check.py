"""Steady and smooth footage check for reels (Marko, 20 Dec 2026: no shaking camera, no laggy shots in reels).

  python3 social/steady_check.py CLIP [START SECONDS SPEED]

Measures frame-to-frame camera movement with phase correlation at 270 px wide over the part of the clip a cut uses
(default: the whole clip) and prints the jitter (how much the movement changes from one frame to the next) in px.
The first and last 3 frames are skipped, so a cut at the edge of a window in a finished reel is not counted as shake.
Exit 0 = STEADY (jitter <= 0.25 px and no jump over 4 px), exit 1 = SHAKY: don't use that part.
A smooth pan or a ship rolling slowly passes; a hand-held walk or a wobbling phone fails.
LAGGY (exit 2): under 10 real pictures a second at that SPEED, or more than 3% of the camera frames in the window are repeats.
Slow motion itself is fine: reel.py draws the in-between pictures (smooth_clip.py), so a 60 fps clip works from speed 0.2, a 30 fps
clip from 0.5. This only helps to choose clips. The finished video is judged by social/lag_check.py (25 Dec 2026: this check, run
on small blurred frames, passed 18 finished reels that lagged).
"""
import sys, cv2, numpy as np

LIMIT, JUMP = 0.25, 4.0


def real_fps(path):
    import subprocess
    n = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-count_packets', '-show_entries', 'stream=nb_read_packets',
                        '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.strip().split(',')[0]
    d = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], capture_output=True, text=True).stdout
    return int(n) / float(d)


def jitter(path, start=0.0, secs=None, speed=1.0):
    cap = cv2.VideoCapture(path); fps = real_fps(path)
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    need = int(secs / speed * fps) if secs else 10 ** 9
    prev, mv, rep = None, [], []
    while len(mv) < need:
        ok, f = cap.read()
        if not ok: break
        h, w = f.shape[:2]
        g = cv2.cvtColor(cv2.resize(f, (270, int(270 * h / w))), cv2.COLOR_BGR2GRAY).astype(np.float32)
        if prev is not None and g.shape == prev.shape:
            (dx, dy), _ = cv2.phaseCorrelate(prev, g); mv.append((dx, dy)); rep.append(float(np.abs(g - prev).mean()) < 0.3)
        prev = g
    jitter.fps, jitter.repeats = fps, (float(np.mean(rep)) if rep else 0.0)
    m = np.array(mv)[3:-3]                  # skip the first and last frames: a cut at the window edge is not shake
    if len(m) < 3: return None, None
    return float(np.abs(np.diff(m, axis=0)).mean()), float(np.abs(m).max())


if __name__ == '__main__':
    a = sys.argv[1:]
    j, mx = jitter(a[0], float(a[1]) if len(a) > 1 else 0, float(a[2]) if len(a) > 2 else None, float(a[3]) if len(a) > 3 else 1)
    sp = float(a[3]) if len(a) > 3 else 1
    ok = j is not None and j <= LIMIT and mx <= JUMP
    smooth = jitter.fps * sp >= 10 and jitter.repeats <= 0.03
    word = 'SHAKY ' if not ok else ('LAGGY ' if not smooth else 'STEADY')
    print(f"{word} jitter {j:.2f}px  max move {mx:.1f}px  {jitter.fps * sp:.1f} real pictures a second  repeats {jitter.repeats:.0%}  {a[0]}")
    sys.exit(1 if not ok else (2 if not smooth else 0))
