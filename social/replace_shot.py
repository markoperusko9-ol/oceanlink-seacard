"""Swap a shaky or laggy footage shot inside a finished reel for steady footage, keeping the reel's own
pinned question and karaoke captions, its timing and its audio.

  python3 social/replace_shot.py IN.mp4 OUT.mp4 T0 T1 CLIPS.json

CLIPS.json: [[clip.mp4, start_s, speed, seconds], ...] played back to back (clean cuts) to fill T1 - T0; each
part plays for its seconds (or to the clip's end). Every part must pass social/steady_check.py (STEADY, not
SHAKY or LAGGY), so 60 fps clips at speed 0.5 or more and 30 fps clips at speed 1 only.

How: the pinned question (top band) and the captions (lower band) are read from the original frames with OCR,
then drawn again over the new footage by Chrome in the reel template's own style (social/chrome_text.py: Inter
600, -0.025em, dark stroke under the fill, not-yet-spoken words at 70 %). Size and position come from matching
each text against the original frames (best fill-vs-outline contrast), so nothing jumps at the cuts; which words
are already spoken is read per frame from the original. Frames outside
T0..T1 are copied unchanged; the audio is copied unchanged. (Marko, 20 Dec 2026: no shaky or laggy shots.)
Everything outside T0..T1 keeps its faults: reels repaired with this still lagged elsewhere (25 Dec 2026). Build the reel again with smooth_clip.py
shots and check it with lag_check.py.
"""
import sys, os, json, subprocess, numpy as np, cv2
from rapidocr_onnxruntime import RapidOCR

src, dst, T0, T1, clips = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), json.load(open(sys.argv[5]))
info = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                                  'stream=width,height,r_frame_rate,color_space,color_range', '-of', 'json', src],
                                 capture_output=True, text=True).stdout)['streams'][0]
W, H = info['width'], info['height']; FPS = eval(info['r_frame_rate']); fps_s = info['r_frame_rate']
i0, i1 = round(T0 * FPS), round(T1 * FPS)
YS, CS = W * H, (W // 2) * (H // 2)
ocr = RapidOCR()
PIN_BAND, CAP_BAND = (170, 380), (1080, 1380)


def frames_bgr(a, b):
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{a / FPS:.4f}', '-i', src, '-frames:v', str(b - a), '-f', 'rawvideo',
                          '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE)
    while True:
        buf = p.stdout.read(YS * 3)
        if len(buf) < YS * 3: break
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)
    p.stdout.close(); p.wait()


def read_band(img, band, min_h, left=False):
    """The line of overlay text in the band: captions are centred, the pinned question is left-aligned at
    the 90 px margin; screens and instrument digits in the footage are neither, or too small."""
    y0, y1 = band
    res, _ = ocr(img[y0:y1])
    ok = []
    for r in res or []:
        xs = [q[0] for q in r[0]]; ys = [q[1] for q in r[0]]
        x0, x1, a0, a1 = min(xs), max(xs), min(ys), max(ys)
        placed = (50 <= x0 <= 140) if left else abs((x0 + x1) / 2 - W / 2) < 60
        if a1 - a0 >= min(min_h, 35) and placed and float(r[2]) > 0.5 and len(r[1].strip()) > 1:
            ok.append(dict(text=r[1].strip(), x0=int(x0), x1=int(x1), y0=int(a0) + y0, y1=int(a1) + y0))
    big = [d for d in ok if d['y1'] - d['y0'] >= min_h]
    if not big: return None
    if left: return max(big, key=lambda d: d['x1'] - d['x0'])
    top = min(big, key=lambda d: d['y0'])           # a caption can run to a second line, 60-120 px lower
    two = [d for d in ok if d is not top and 60 <= d['y0'] - top['y0'] <= 120]
    if not two: return top
    d2 = min(two, key=lambda d: d['y0'])
    return dict(text=top['text'] + ' / ' + d2['text'], x0=min(top['x0'], d2['x0']), x1=max(top['x1'], d2['x1']), y0=top['y0'], y1=d2['y1'])


# 1. read the original overlay, frame by frame (OCR on each change), then fix OCR's lost spaces: of all
#    readings of the same caption, keep the one with the most spaces (the most frequent among those)
from collections import Counter
pins = Counter(); raw = []; textpx = []; last_band = None; last = None; capg = []; capc = []; ping = None
for k, img in enumerate(frames_bgr(i0, i1)):
    capg.append(cv2.cvtColor(img[CAP_BAND[0]:CAP_BAND[1]], cv2.COLOR_BGR2GRAY)); capc.append(img[CAP_BAND[0]:CAP_BAND[1]].copy())
    if k >= 10:   # the pin has finished animating in by now: average it over the shot (footage moves, the pin does not)
        g = cv2.cvtColor(img[PIN_BAND[0] - 30:PIN_BAND[1] + 30], cv2.COLOR_BGR2GRAY).astype(np.float32); ping = g if ping is None else ping + g
    if k % 10 == 0:
        p = read_band(img, PIN_BAND, 35, left=True)
        if p: pins[(p['text'], p['x0'], p['x1'], p['y0'], p['y1'])] += 1
    band = cv2.cvtColor(img[CAP_BAND[0]:CAP_BAND[1]], cv2.COLOR_BGR2GRAY).astype(np.float32)
    if last_band is None or np.abs(band - last_band).mean() > 1.0 or k % 6 == 0:
        last = read_band(img, CAP_BAND, 50)
    last_band = band
    raw.append(last)
    cb = img[CAP_BAND[0]:CAP_BAND[1], 100:W - 100]
    white = (cb.min(2) > 235).astype(np.uint8); dark = cv2.dilate((cb.max(2) < 60).astype(np.uint8), np.ones((9, 9), np.uint8))
    textpx.append(int((white & dark).sum()))      # white with the dark outline next to it = caption text, not a bright deck
# a frame where OCR found nothing but white caption pixels are there: take the nearest reading
for k in range(len(raw)):
    if raw[k] is None and textpx[k] > 300:
        for d in range(1, 16):
            for j in (k - d, k + d):
                if 0 <= j < len(raw) and raw[j] is not None and textpx[j] > 300:
                    raw[k] = raw[j]; break
            if raw[k] is not None: break


import re
KEY = lambda t: re.sub(r'[^0-9a-z]', '', t.lower().replace('i', 'l'))   # OCR mixes up I and l


def best_text(readings):
    by = {}
    for t in readings: by.setdefault(KEY(t), Counter())[t] += 1
    odd = lambda t: len(re.findall(r'\bI[a-z]', t))       # "Iine" is "line"
    return {key: max(c.items(), key=lambda kv: (kv[0].count(' '), -odd(kv[0]), kv[1]))[0] for key, c in by.items()}


pin = None
if pins:
    bt = best_text([t for (t, *_), n in pins.items() for _ in range(n)])
    (t, x0, x1, y0, y1), _ = pins.most_common(1)[0]
    pin = dict(text=os.environ.get('PIN_TEXT') or bt[KEY(t)], x0=x0, x1=x1, y0=y0, y1=y1)   # PIN_TEXT: the exact question, when OCR can't read it (m³, °)
# OCR misreads captions while they animate in or cross-fade (garbled or cut-off words). Captions seen on
# at least 3 frames are the real ones; every other reading is mapped to the real caption next to it in time
# that it resembles most, and near-identical spellings of one caption are merged.
import difflib
bt = best_text([r['text'] for r in raw if r])
cnt = Counter(KEY(r['text']) for r in raw if r)
good = [k for k, c in cnt.items() if c >= 3]
for a in sorted(good, key=lambda k: -cnt[k]):
    for b in list(good):
        if a in good and b != a and cnt[b] <= cnt[a] and difflib.SequenceMatcher(None, a, b).ratio() >= 0.8:
            good.remove(b); cnt[a] += cnt[b]
            if a in b: bt[a] = bt[b]          # a cut-off reading: keep the full words
            bt[b] = bt[a]
for k, r in enumerate(raw):
    if not r or KEY(r['text']) in good: continue
    near = [KEY(x['text']) for x in raw[max(0, k - 20):k + 21] if x and KEY(x['text']) in good] or good
    best = max(near, key=lambda g: difflib.SequenceMatcher(None, KEY(r['text']), g).ratio(), default=None)
    if best and difflib.SequenceMatcher(None, KEY(r['text']), best).ratio() >= 0.4:
        raw[k] = dict(r, text=bt[best])
        good_box = next((x for x in raw if x and KEY(x['text']) == best), None)
        if good_box: raw[k].update(x0=good_box['x0'], x1=good_box['x1'], y0=good_box['y0'], y1=good_box['y1'])
    else:
        raw[k] = None
bt.update({KEY(r['text']): r['text'] for r in raw if r and KEY(r['text']) not in bt})
# 2. size and place every text exactly like the original: render it in Chrome (the reel template's own style)
#    at candidate sizes and slide it over the time-averaged original band; the best fill-vs-outline contrast wins
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chrome_text import Renderer
R = Renderer()
def tmpl(a):
    fill = (a[..., 3] > 200) & (a[..., :3].min(2) > 200); ring = (a[..., 3] > 150) & (a[..., :3].max(2) < 70)
    T = np.zeros(a.shape[:2], np.float32); T[fill] = 1.0 / fill.sum(); T[ring] = -1.0 / ring.sum(); return T
def fit(G, words, sizes, lss=(-0.025,)):
    best = None
    for ls in lss:
        for sz in sizes:
            a, spans = R.render(words, float(sz), ls, stroke=13)
            if a.shape[0] > G.shape[0] or a.shape[1] > G.shape[1]: continue
            _, sc, _, loc = cv2.minMaxLoc(cv2.matchTemplate(G, tmpl(a), cv2.TM_CCORR))
            if best is None or sc > best[0]: best = (sc, float(sz), ls, loc)
    return best
def natural(words, ls=-0.025, size=76.5):
    return R.render(words, size, ls, stroke=13)[0].shape[1]
if pin:
    G = ping / max(1, (i1 - i0) - 10); w = pin['text'].split(' ')
    s0 = min(60.0, 60.0 * 850 / natural(w, size=60.0))
    sc, sz, ls, (x, y) = fit(G, w, np.arange(np.floor(s0 * 4) / 4 - 3, 61.01, 0.25), (-0.03, -0.025))   # the match is sharp: 0.5 px of size matters
    pin.update(size=sz, ls=ls, x=x, y=y + PIN_BAND[0] - 30, score=sc)
    print(f"pin: {pin['text']!r} size {sz} ls {ls} at {pin['x']},{pin['y']} contrast {sc:.0f}")
frames_of = {}
for k, r in enumerate(raw):
    if r: frames_of.setdefault(bt[KEY(r['text'])], []).append(k)
style = {}
for text, ks in frames_of.items():
    G = np.mean([capg[k].astype(np.float32) for k in ks], axis=0)
    base = text.rstrip(',.'); s0 = min(76.5, 76.5 * 850 / natural(base.split(' ')))
    sc, sz, ls, (x, y) = fit(G, base.split(' '), np.arange(np.floor(s0 * 4) / 4 - 3, 77.01, 0.25))
    # OCR mixes up a trailing comma, full stop or nothing: test each mark on the original pixels where it would be
    t = base; wb = R.render(base.split(' '), sz, ls, stroke=13)[1][-1]; wb = wb[2] - wb[0]; local = {}
    for mark in ((',', '.') if base[-1:] not in '?!:' else ()):
        b2 = fit(G, (base + mark).split(' '), [sz])
        a2, sp = R.render((base + mark).split(' '), sz, ls, stroke=13); x2, y2 = b2[3]
        c0, c1 = int(sp[-1][0] + wb) - 1, int(sp[-1][2]) + 6; r0, r1 = max(0, int(sp[-1][1]) - 8), int(sp[-1][3]) + 8
        Tm = tmpl(a2)[r0:r1, c0:c1]; reg = G[y2 + r0:y2 + r1, x2 + c0:x2 + c1]
        fillm, ringm = Tm > 0, Tm < 0
        if not (fillm.sum() and ringm.sum() and reg.shape == Tm.shape): print('  mark test skipped', mark, Tm.shape, reg.shape, int(fillm.sum()), int(ringm.sum()))
        else:
            local[mark] = (float(reg[fillm].mean() - reg[ringm].mean()), b2)
    if local:
        mark, (lc, b2) = max(local.items(), key=lambda kv: kv[1][0])
        other = min(v[0] for v in local.values())
        if lc > 90 and lc - other > 15: t = base + mark; sc, sz, ls, (x, y) = b2   # clearly there, and clearly this mark
    style[text] = dict(text=t, size=sz, ls=ls, x=x, y=y + CAP_BAND[0], score=sc)
    print(f"caption: {t!r} size {sz} at {x},{y + CAP_BAND[0]} contrast {sc:.0f} ({len(ks)} frames)",
          ' marks:', {m: round(v[0]) for m, v in local.items()})

# 3. which words are already spoken on each frame: spoken words are pure white, the rest drawn at 70 % opacity
def spoken_count(img_band, st):
    a, spans = R.render(st['text'].split(' '), st['size'], st['ls'], stroke=13)
    y = st['y'] - CAP_BAND[0]; h, w = a.shape[:2]
    reg = img_band[y:y + h, st['x']:st['x'] + w]
    if reg.shape[:2] != (h, w): return len(spans)
    fill = (a[..., 3] > 200) & (a[..., :3].min(2) > 200); ring = (a[..., 3] > 150) & (a[..., :3].max(2) < 70)
    n = 0
    for l, t, r, b in spans:
        l, r, t, b = int(l), int(r) + 1, max(0, int(t) - 6), int(b) + 6
        f = reg[t:b, l:r].min(2)[fill[t:b, l:r]]; g = reg[t:b, l:r].max(2)[ring[t:b, l:r]]
        if len(f) and float(np.median(f)) >= 238 and (not len(g) or float(np.median(g)) < 75): n += 1
        else: break
    return n
caps = []
for k in range(i1 - i0):
    r = raw[k]
    if not r: caps.append(None); continue
    st = style[bt[KEY(r['text'])]]
    caps.append(dict(st, spoken=spoken_count(capc[k], st)))
# karaoke only moves forward within a caption: smooth single-frame misreads, then never go back
for k in range(1, len(caps) - 1):
    a, b, c = caps[k - 1], caps[k], caps[k + 1]
    if a and b and c and a['text'] == b['text'] == c['text']:
        b['spoken'] = sorted([a['spoken'], b['spoken'], c['spoken']])[1]
for k in range(1, len(caps)):
    if caps[k] and caps[k - 1] and caps[k]['text'] == caps[k - 1]['text']:
        caps[k]['spoken'] = max(caps[k]['spoken'], caps[k - 1]['spoken'])
del capg, capc


# 2. new footage frames, native speed only (no stretched slow motion)
def footage():
    for c in clips:
        clip, start, speed = c[:3]; limit = int(round(c[3] * FPS)) if len(c) > 3 else 10 ** 9; got = 0
        vf = f"setpts=PTS/{speed},fps={fps_s},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
        p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', str(start), '-i', clip, '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'],
                             stdout=subprocess.PIPE)
        while got < limit:
            buf = p.stdout.read(YS * 3)
            if len(buf) < YS * 3: break
            got += 1
            yield np.frombuffer(buf, np.uint8).reshape(H, W, 3)
        p.stdout.close(); p.kill(); p.wait()


cache = {}
def draw(img, st, spoken=None):
    key = (st['text'], st['size'], st['ls'], spoken)
    if key not in cache: cache[key] = R.render(st['text'].split(' '), st['size'], st['ls'], stroke=13, spoken=spoken)[0]
    a = cache[key]; h, w = a.shape[:2]; x, y = st['x'], st['y']
    reg = img[y:y + h, x:x + w].astype(np.float32); al = a[..., 3:4].astype(np.float32) / 255
    img[y:y + h, x:x + w] = (a[..., 2::-1].astype(np.float32) * al + reg * (1 - al) + 0.5).astype(np.uint8)
    return img


conv = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', fps_s, '-i', '-',
                         '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
new = []
import threading
out_yuv = []
def reader():
    while True:
        b = conv.stdout.read(YS + 2 * CS)
        if len(b) < YS + 2 * CS: break
        out_yuv.append(b)
th = threading.Thread(target=reader); th.start()
gen = footage(); last = None
for k in range(i1 - i0):
    try: fr = next(gen); last = fr
    except StopIteration: sys.exit('not enough footage for the shot: add clips')
    img = fr.copy()
    if pin: img = draw(img, pin)
    c = caps[k]
    if c: img = draw(img, c, c['spoken'])
    conv.stdin.write(img.tobytes())
conv.stdin.close(); th.join(); conv.wait(); R.close()

# 3. splice: original frames in YUV, the new shot in between, audio copied
cs = ['-colorspace', info['color_space']] if info.get('color_space') else []
cr = ['-color_range', info['color_range']] if info.get('color_range') else []
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{W}x{H}', '-r', fps_s, '-i', '-',
                        '-i', src, '-map', '0:v', '-map', '1:a?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p',
                        *cs, *cr, '-c:a', 'copy', '-movflags', '+faststart', dst], stdin=subprocess.PIPE)
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'], stdout=subprocess.PIPE)
i = 0
while True:
    b = dec.stdout.read(YS + 2 * CS)
    if len(b) < YS + 2 * CS: break
    enc.stdin.write(out_yuv[i - i0] if i0 <= i < i1 else b); i += 1
enc.stdin.close(); enc.wait(); dec.wait()
print(f'replaced {i1 - i0} frames ({T0:.2f}-{T1:.2f} s) -> {dst}')
