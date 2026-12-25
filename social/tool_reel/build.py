"""Build the timeline for one tool demo and prepare its footage frames.
Usage: python3 build.py <video dir>   needs script.json, vo_lines.json, vo_words.json, scenes.json, cap/boxes.json
Writes <dir>/timeline.json and <dir>/frames/<scene id>/00001.jpg ... (1080x1920, graded)."""
import sys, json, os, subprocess, math, re, shutil
D = sys.argv[1]; FPS = 30; XF = 0.36; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import where
S = json.load(open(D + '/scenes.json')); L = {l['id']: l for l in json.load(open(D + '/vo_lines.json'))}
W = json.load(open(D + '/vo_words.json')); B = json.load(open(D + '/cap/boxes.json')) if os.path.exists(D + '/cap/boxes.json') else {}
sc = S['scenes']
def word_time(lid, word):
    ln = L[lid]
    for w in W:
        if ln['start'] - 0.2 <= w['s'] <= ln['end'] and re.sub(r'[^a-z0-9]', '', w['w'].lower()) == word.lower(): return w['s']
    raise SystemExit('word not found: %s in %s' % (word, lid))
for i, s in enumerate(sc):
    first = L[s['lines'][0]]
    s['start'] = 0.0 if i == 0 else round((word_time(s['lines'][0], s['from_word']) if s.get('from_word') else first['start']) - 0.12, 3)
for i, s in enumerate(sc):
    last = L[s['lines'][-1]]
    s['end'] = sc[i + 1]['start'] if i + 1 < len(sc) else round(last['end'] + s.get('tail', 0.5), 3)
T = sc[-1]['end']; T = math.ceil(T * FPS) / FPS
if os.environ.get('N_FRAMES'): T = int(os.environ['N_FRAMES']) / FPS; sc[-1]['end'] = T     # exactly as long as the reel it replaces

def union(img, names, pad, padTop=None):
    bs = [B[img]['boxes'][n] for n in ([names] if isinstance(names, str) else names)]
    if any(b is None for b in bs): raise SystemExit('box not found on page: %s in %s' % ([n for n, b in zip([names] if isinstance(names, str) else names, bs) if b is None], img))
    x0 = min(b[0] for b in bs); y0 = min(b[1] for b in bs); x1 = max(b[0] + b[2] for b in bs); y1 = max(b[1] + b[3] for b in bs)
    pt = pad if padTop is None else padTop
    return [x0 - pad, y0 - pt, (x1 - x0) + 2 * pad, (y1 - y0) + pad + pt]

for s in sc:
    if s['type'] == 'app':
        for k in s['keys']:
            k['r'] = union(s['image'], k['rect'], k.get('pad', 16), k.get('padTop'))
            if k.get('tap'):
                r = union(s['image'], k['tap'], 0); k['tp'] = [r[0] + r[2] * 0.5, r[1] + r[3] * 0.5]
            if k.get('ring'):
                r = union(s['image'], k['ring'], 6)
                if k.get('ringw'): r[2] = k['ringw'] + 12
                k['rg'] = r
LEAD = 15    # the hook starts half a second into its shot; the loop back at the end plays that half second, so the reel loops without a seam
N = int(round(T * FPS)); LIB = where.SHOTS
for i, s in enumerate(sc):
    if s['type'] in ('footage', 'reveal'):
        s['f0'] = -LEAD if i == 0 else int(round((s['start'] - XF / 2) * FPS))
        last = N if s['type'] == 'reveal' else int(math.ceil((s['end'] + XF / 2) * FPS)) + 1     # the reveal shot keeps moving behind the end card
        n = last - s['f0'] + 1; role = {'s_hook': 'hook', 's_pain': 'pain', 's_answer': 'answer'}[s['id']]
        s['clip'] = f"{LIB}/{os.path.basename(D.rstrip('/'))[2:]}_{role}.mp4"; s['need'] = n
        s['cover'] = int(math.ceil((s['end'] + XF / 2) * FPS)) + 2 - s['f0'] if s['type'] == 'reveal' else n     # pictures seen before the end card covers it
        if '--needs' in sys.argv or '--plan' in sys.argv: s['nframes'] = n; continue
        out = f"{D}/frames/{s['id']}"
        if os.path.isdir(out): shutil.rmtree(out)
        os.makedirs(out)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', s['clip'], '-vf', 'scale=in_color_matrix=bt709:out_color_matrix=bt601:out_range=pc:flags=accurate_rnd+full_chroma_int', '-frames:v', str(n), '-q:v', '2', f'{out}/%05d.jpg'], check=True)
        s['nframes'] = len([f for f in os.listdir(out) if f.endswith('.jpg')])
        if s['nframes'] < n: raise SystemExit('%s: %s gives %d frames, scene needs %d (it would freeze)' % (s['id'], s['clip'], s['nframes'], n))
if '--needs' in sys.argv:
    print(json.dumps({'T': T, 'N': N, 'needs': [[s['slot'], s['id'], s['need'], s['cover']] for s in sc if s['type'] in ('footage', 'reveal')]})); raise SystemExit(0)

# captions: the script's own words (as written), timed by the words the speech model heard; chunks of up to 4 words
import difflib
script_lines = {l['id']: l for l in json.load(open(D + '/script.json'))['lines']}
nz = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
chunks = []
for lid, ln in L.items():
    ws = [w for w in W if w['s'] >= ln['start'] - 0.25 and w['s'] < ln['end'] + 0.1]
    disp = script_lines[lid]['text'].split()
    times = [None] * len(disp)
    sm = difflib.SequenceMatcher(None, [nz(d) for d in disp], [nz(w['w']) for w in ws], autojunk=False)
    for a, b, n in sm.get_matching_blocks():
        for k in range(n): times[a + k] = (ws[b + k]['s'], ws[b + k]['e'])
    # words the model split or heard differently: spread them between their timed neighbours
    for i in range(len(disp)):
        if times[i] is None:
            j0 = i - 1; j1 = i + 1
            while j1 < len(disp) and times[j1] is None: j1 += 1
            t0 = times[j0][1] if j0 >= 0 else ln['start']; t1 = times[j1][0] if j1 < len(disp) else ln['end']
            span = (t1 - t0) / (j1 - j0)
            for k in range(i, j1): times[k] = (t0 + span * (k - j0 - 1) + 0.0, t0 + span * (k - j0))
    cur = []
    for d, (ts, te) in zip(disp, times):
        cur.append({'w': d, 's': ts, 'e': te})
        if len(cur) >= 4 or re.search(r'[.,?!]$', d):
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
caps = []
for i, c in enumerate(chunks):
    end = c[-1]['e'] + 0.25
    if i + 1 < len(chunks): end = min(end, chunks[i + 1][0]['s'])
    caps.append({'s': c[0]['s'] - 0.05, 'e': end, 'w': [[w['w'], w['s'], w['e']] for w in c]})
reveal = next((s for s in sc if s['type'] == 'reveal'), None)
for i, s in enumerate(sc): s['lead'] = LEAD if i == 0 else 0
tl = {'T': T, 'N': N, 'fps': FPS, 'xf': XF, 'hook': S['hook'], 'example': S.get('example', ''), 'scenes': sc, 'caps': caps,
      'pinnedEnd': reveal['start'] if reveal else sc[-1]['start'], 'images': {k: f'cap/{k}.jpg' for k in B}}
json.dump(tl, open(D + ('/plan.json' if '--plan' in sys.argv else '/timeline.json'), 'w'), indent=1)
print('length %.2f s, %d scenes, %d caption chunks' % (T, len(sc), len(caps)))
for s in sc: print('  %-9s %-8s %6.2f-%6.2f %s' % (s['id'], s['type'], s['start'], s['end'], s.get('nframes', '')))
