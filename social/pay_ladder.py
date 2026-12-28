"""Weekly pay-by-rank reel: ONE ship type a week, every rank's advertised monthly pay, with a voice (Marko, 28 Dec 2026).

  python3 social/pay_ladder.py pick RUN_DATE OUT/week.json SAVED.json [SAVED2.json ...]   # choose the ship type, count the pay
  python3 social/pay_ladder.py footage OUT/week.json CLIPS_DIR                            # fetch the clips; prints Drive ids to download by hand
  python3 social/pay_ladder.py build OUT/week.json CLIPS_DIR OUT                          # voice, video, mix, checks -> OUT/final.mp4, cover.jpg, contact.jpg

SAVED.json = pages of Bubble `jobpost` (live), date_posted later than RUN_DATE minus 30 days at 12:00 UTC, salary not empty and not "TBC".
Rules (content/plan.md): only postings that are not closed and whose salary is written $NNNN (monthly USD; when an agency gave a
range the board holds the lower figure). A rank is shown only with 3 or more postings from 3 or more licensed agencies, as lowest to
highest: never one vacancy's pay, never an agency, ship or company name. A ship type needs 4 or more such ranks. The type that was
featured longest ago goes next (content/reels/pay/ladder.csv), so all types take turns.
pick exits 4 when no type has enough data: skip the week. build exits non-zero when a check fails: never schedule that file.
Voice: Kokoro am_fenrir (free), model files in ~/kokoro. The voice is synthetic, so the AI flags are on in Metricool.
"""
import csv, collections, datetime as dt, json, math, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); PAY = os.path.join(ROOT, 'content/reels/pay')
MIN_JOBS, MIN_AG, MIN_RANKS, MAX_RANKS, B = 3, 3, 4, 8, 0.4
# key: (Bubble vessel types, hook lines, pinned title, spoken, caption name, footage set)
TYPES = {
 'bulk': ({'Bulk Carrier'}, ['BULK', 'CARRIER'], 'Bulk carrier pay', 'a bulk carrier', 'bulk carriers', 'bulk'),
 'chemical': ({'Chemical Tanker'}, ['CHEMICAL', 'TANKER'], 'Chemical tanker pay', 'a chemical tanker', 'chemical tankers', 'neutral'),
 'container': ({'Container Ship', 'Feeder Vessel'}, ['CONTAINER', 'SHIP'], 'Container ship pay', 'a container ship', 'container ships', 'container'),
 'oil': ({'Oil Tanker', 'Product Tanker'}, ['OIL', 'TANKER'], 'Oil & product tanker pay', 'an oil or product tanker', 'oil and product tankers', 'tanker'),
 'gas': ({'LPG Tanker', 'LNG Tanker'}, ['GAS', 'CARRIER'], 'LPG & LNG carrier pay', 'a gas carrier', 'LPG and LNG carriers', 'gas'),
 'cargo': ({'General Cargo'}, ['GENERAL', 'CARGO'], 'General cargo pay', 'a general cargo ship', 'general cargo ships', 'neutral'),
 'offshore': ({'Offshore Support Vessel (OSV)', 'Platform Supply Vessel (PSV)', 'Anchor Handling Tug Supply (AHTS)', 'Diving Support Vessel (DSV)'},
              ['OFFSHORE', 'VESSEL'], 'Offshore vessel pay', 'an offshore vessel', 'offshore vessels', 'neutral'),
}
RANKS = {'MASTER': ('Master', 'Master'), 'CHIEF OFFICER': ('Chief Officer', 'Chief Officer'), '2ND OFFICER': ('2nd Officer', 'Second Officer'),
 '3RD OFFICER': ('3rd Officer', 'Third Officer'), '4TH OFFICER': ('4th Officer', 'Fourth Officer'), 'DECK CADET': ('Deck Cadet', 'Deck Cadet'),
 'CHIEF ENGINEER': ('Chief Engineer', 'Chief Engineer'), '2ND ENGINEER': ('2nd Engineer', 'Second Engineer'), '3RD ENGINEER': ('3rd Engineer', 'Third Engineer'),
 '4TH ENGINEER': ('4th Engineer', 'Fourth Engineer'), 'ENGINE CADET': ('Engine Cadet', 'Engine Cadet'), 'ELECTRICAL OFFICER (ETO)': ('ETO', 'E.T.O.'),
 'PUMPMAN': ('Pumpman', 'Pumpman'), 'BOSUN': ('Bosun', 'Bosun'), 'ABLE SEAMAN (AB)': ('AB', 'A.B.'), 'ORDINARY SEAMAN (OS)': ('OS', 'O.S.'),
 'MOTORMAN': ('Motorman', 'Motorman'), 'OILER': ('Oiler', 'Oiler'), 'WIPER': ('Wiper', 'Wiper'), 'CRANE OPERATOR': ('Crane Operator', 'Crane Operator'),
 'CHIEF COOK': ('Chief Cook', 'Chief Cook'), 'COOK': ('Cook', 'Cook'), 'STEWARD': ('Steward', 'Steward'), 'MESSMAN': ('Messman', 'Messman'),
 'FITTER': ('Fitter', 'Fitter'), 'WELDER': ('Welder', 'Welder')}
ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
TENS = 'x x twenty thirty forty fifty sixty seventy eighty ninety'.split()


def words(n):
    if n < 20: return ONES[n]
    if n < 100: return TENS[n // 10] + ('' if n % 10 == 0 else ' ' + ONES[n % 10])
    if n < 1000: return ONES[n // 100] + ' hundred' + ('' if n % 100 == 0 else ' ' + words(n % 100))
    return words(n // 1000) + ' thousand' + ('' if n % 1000 == 0 else ' ' + words(n % 1000))


def pay(lo, hi): return f'${lo:,}' if lo == hi else f'${lo:,}–{hi:,}'


def licence(r):
    m = re.search(r'RPSL-[A-Z]+-\d+', r.get('description') or '')
    return m.group(0) if m else (r.get('company_name') or '').strip().lower()


def pick(run, out, files):
    run = dt.date.fromisoformat(run); first = run - dt.timedelta(days=29)
    seen, rows = set(), []
    for f in files:
        d = json.load(open(f)); d = d if isinstance(d, list) else d.get('results', [])
        for r in d:
            if r['_id'] in seen: continue
            seen.add(r['_id']); rows.append(r)
    last = {}
    log = os.path.join(PAY, 'ladder.csv')
    if os.path.exists(log):
        for r in csv.DictReader(open(log)):
            if r['status'] == 'scheduled': last[r['type']] = r['run_date']
    found = []
    for key, (vt, hook, title, say, name, foot) in TYPES.items():
        cell = collections.defaultdict(list)
        for r in rows:
            m = re.fullmatch(r'\$(\d{3,6})', (r.get('salary') or '').strip()); day = (r.get('date_posted') or '')[:10]
            if r.get('closed') is True or not m or r.get('vessel_type') not in vt or r.get('rank_required') not in RANKS: continue
            if not first.isoformat() <= day <= run.isoformat(): continue
            cell[r['rank_required']].append((int(m.group(1)), licence(r)))
        ok = {k: v for k, v in cell.items() if len(v) >= MIN_JOBS and len({a for _, a in v}) >= MIN_AG}
        top = sorted(ok, key=lambda k: -len(ok[k]))[:MAX_RANKS]
        ladder = sorted(top, key=lambda k: (max(p for p, _ in ok[k]), min(p for p, _ in ok[k]), -list(RANKS).index(k)))   # lowest pay first, highest on top
        print(f'{key}: {sum(map(len, cell.values()))} postings with pay, {len(ok)} ranks with enough data, last featured {last.get(key, "never")}')
        if len(ladder) < MIN_RANKS: continue
        L = [dict(rank=RANKS[k][0], say=RANKS[k][1], lo=min(p for p, _ in ok[k]), hi=max(p for p, _ in ok[k]), jobs=len(ok[k]), agencies=len({a for _, a in ok[k]})) for k in ladder]
        y = '' if first.year == run.year else f' {first.year}'
        found.append(dict(type=key, run_date=run.isoformat(), period=f'{first.day} {first:%b}{y}–{run.day} {run:%b} {run.year}', hook=hook, title=title, say=say, name=name, footage=foot,
                          rows=L, jobs=sum(r['jobs'] for r in L), agencies=len({a for k in ladder for _, a in ok[k]})))
    if not found: print('SKIP: no ship type has 4 ranks with enough postings'); sys.exit(4)
    w = min(found, key=lambda f: (last.get(f['type'], ''), -f['jobs']))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); json.dump(w, open(out, 'w'), indent=1, ensure_ascii=False)
    print(f"\nPICKED {w['type']}: {w['jobs']} postings, {w['agencies']} licensed agencies, {w['period']}")
    for r in w['rows']: print(f"  {r['rank']}: {pay(r['lo'], r['hi'])}  ({r['jobs']} postings, {r['agencies']} agencies)")


def shots(w):
    F = json.load(open(os.path.join(PAY, 'footage.json'))); return F['clips'], dict(F['sets'][w['footage']], spare=F['spare'])


def footage(week, clips):
    src, s = shots(json.load(open(week))); os.makedirs(clips, exist_ok=True); miss = 0
    for c in sorted({x[0] for x in [s['hook'], s['final'], s['end']] + s['steps'] + s['spare']}):
        p = os.path.join(clips, c + '.mp4')
        if os.path.exists(p): print('have', c); continue
        if src[c].startswith('drive:'): print(f'DRIVE {src[c][6:]} -> save as {p}'); miss = 1; continue
        r = subprocess.run(['curl', '-sSfL', '-m', '300', '-o', p, src[c]]); print('got' if r.returncode == 0 else 'FAILED', c); miss |= r.returncode != 0
    sys.exit(5 if miss else 0)


def voice(lines, out):
    import numpy as np, soundfile as sf
    from kokoro_onnx import Kokoro
    d = os.path.expanduser('~/kokoro'); k = Kokoro(f'{d}/kokoro-v1.0.onnx', f'{d}/voices-v1.0.bin'); res = []
    for i, (t, sp) in enumerate(lines):
        s, sr = k.create('... ' + t, voice='am_fenrir', speed=sp, lang='en-us')      # the dots keep the first consonant whole
        n = np.where(np.abs(s) > 0.0025)[0]; s = s[max(0, n[0] - 1200):n[-1] + 1200]; sf.write(f'{out}/l{i}.wav', s, sr); res.append(len(s) / sr)
    return res


def build(week, clips, out):
    import numpy as np, soundfile as sf, pyloudnorm as pl
    from scipy.signal import resample_poly
    w = json.load(open(week)); os.makedirs(out, exist_ok=True); R = w['rows']; n = len(R); top = R[-1]
    money = words(top['lo']) + (' to ' + words(top['hi']) if top['hi'] != top['lo'] else '') + ' dollars a month.'
    art = 'an' if top['say'][0] in 'AEO' else 'a'
    lines = [(f"What do agencies pay on {w['say']}, rank by rank?", 1.1)] + [(r['say'] + '.', 1.05) for r in R[:-1]] + [(f"And {art} {top['say']}, {money}", 1.12), ('Which ship type next?', 1.05)]
    dur = voice(lines, out); up = lambda s, lo: max(lo, math.ceil(s / B - 1e-6))
    hook = up(dur[0] + 0.35, 7); steps = [up(d + 0.3, 4) for d in dur[1:n]] + [up(dur[n] + 0.9, 10)]; endb = up(dur[-1] + 1.0, 7)
    at, b = [], hook + 2                         # 0.8 s with every rank still a "?", so people find their own
    for s in steps: at.append(b); b += s
    end0 = b; _, S = shots(w)
    cut = lambda sh, beats: {'clip': sh[0] + '.mp4', 'start': sh[1], 'beats': beats, 'speed': sh[3], 'x': sh[4], 'gamma': sh[5], 'fx': []}
    g = math.ceil((n - 1) / 2.5); size = [(n - 1) // g + (1 if i < (n - 1) % g else 0) for i in range(g)]
    cuts, i = [cut(S['hook'], hook)], 0
    for j, m in enumerate(size): cuts.append(cut(S['steps'][j % len(S['steps'])], sum(steps[i:i + m]) + (2 if j == 0 else 0))); i += m
    cuts.append(cut(S['final'], steps[-1]))
    for c, sh in zip(cuts + [None], [S['hook']] + [S['steps'][j % len(S['steps'])] for j in range(len(size))] + [S['final']]):
        if c['beats'] * B > sh[2]: print(f"note: {sh[0]} is used {c['beats'] * B:.1f} s, checked for {sh[2]} s")
    caps = [{'from': 0, 'to': hook, 'style': 'hook', 'lines': [{'t': 'What agencies pay on ' + ('an' if w['say'].startswith('an ') else 'a'), 's': 68, 'k': False}]
             + [{'t': t, 's': 230 if len(t) < 6 else 190, 'k': True} for t in w['hook']] + [{'t': 'rank by rank', 's': 96, 'k': False}]},
            {'from': hook, 'to': end0, 'style': 'pin', 'text': w['title'] + ', / rank by rank'},
            {'from': hook, 'to': end0, 'style': 'ladder', 'rows': [{'rank': r['rank'], 'pay': pay(r['lo'], r['hi']), 'at': round(a * B, 3)} for r, a in zip(R, at)],
             'stamp': f"{w['jobs']} jobs on Ocean Link · {w['period']}"}]
    spec = {'id': f"{w['run_date']}-pay-{w['type']}", 'seed': int(w['run_date'][-2:]) + 1, 'template': 'hook.html', 'cuts': cuts, 'caps': caps,
            'end': dict(cut(S['end'], endb), line='Which ship type *next?*', cta='Free on App Store & Google Play', scrim=0.45)}
    env = dict(os.environ, FOOTAGE_DIRS=clips); spare = list(S['spare'])
    if os.path.exists('/usr/bin/google-chrome'): env.setdefault('CHROME', '/usr/bin/google-chrome')
    all_cuts = cuts + [spec['end']]; start = [sum(c['beats'] for c in all_cuts[:i]) * B for i in range(len(all_cuts) + 1)]
    for attempt in range(3):                       # a shot that lags or shakes is swapped for a spare one and the video is rendered again
        json.dump(spec, open(f'{out}/spec.json', 'w'), indent=1, ensure_ascii=False)
        p = subprocess.run([sys.executable, f'{HERE}/reel.py', f'{out}/spec.json', out], env=env, capture_output=True, text=True); print(p.stdout + p.stderr[-600:])
        if p.returncode not in (0, 3): sys.exit(f'reel.py refused the video (exit {p.returncode})')
        weak = set()
        for x in re.findall(r"'t': ([0-9.]+)", p.stdout) if p.returncode == 3 else []: weak.add(max(i for i in range(len(all_cuts)) if start[i] <= float(x) + 0.05))
        for i, c in enumerate(all_cuts):
            o = subprocess.run([sys.executable, f'{HERE}/steady_check.py', f'{out}/video.mp4', f'{start[i]:.2f}', f'{c["beats"] * B:.2f}', '1'], capture_output=True, text=True).stdout.strip().splitlines()[-1]
            print(f'{start[i]:5.1f}-{start[i + 1]:4.1f} s {c["clip"]}: {o.split("  /")[0]}'); weak |= set() if o.startswith('STEADY') else {i}
        if not weak: break
        if attempt == 2 or len(spare) < len(weak): sys.exit(f'FAILED: shots {sorted(weak)} still lag or shake, do not schedule')
        for i in sorted(weak):
            near = {all_cuts[k]['clip'] for k in (i - 1, i, i + 1) if 0 <= k < len(all_cuts)}      # not the same picture twice in a row
            sh = next((x for x in spare if x[0] + '.mp4' not in near), spare[0]); spare.remove(sh); print(f'swapping shot {i} ({all_cuts[i]["clip"]}) for {sh[0]}'); all_cuts[i].update(cut(sh, all_cuts[i]['beats']))
    # voice over the music, music down while he speaks; picture stream copied untouched
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'{out}/video.mp4', '-vn', '-ar', '48000', '-ac', '2', f'{out}/bed.wav'], check=True)
    bed, sr = sf.read(f'{out}/bed.wav'); v = np.zeros(len(bed)); t0 = [0.15] + [a * B + 0.05 for a in at] + [end0 * B + 0.3]
    for i, t in enumerate(t0):
        s, r = sf.read(f'{out}/l{i}.wav'); s = resample_poly(s, 2, 1); a = int(t * sr); m = min(len(s), len(v) - a); v[a:a + m] += s[:m]
    M = pl.Meter(sr); v *= 10 ** ((-15 - M.integrated_loudness(v)) / 20); k = int(.18 * sr)
    e = np.minimum(1, np.convolve((np.abs(v) > .01).astype(float), np.ones(k) / k, 'same').clip(0, 1) * 3)
    mix = bed * (10 ** (-7 / 20) * (1 - e) + 10 ** (-18 / 20) * e)[:, None] + v[:, None]; f = int(.35 * sr); mix[-f:] *= np.linspace(1, 0, f)[:, None]
    sf.write(f'{out}/mix.wav', mix / max(1, np.abs(mix).max() / .98), sr)
    subprocess.run(f'ffmpeg -v error -y -i {out}/mix.wav -af loudnorm=I=-14:TP=-1.5:LRA=9 -ar 48000 {out}/mixn.wav && ffmpeg -v error -y -i {out}/video.mp4 -i {out}/mixn.wav '
                   f'-map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart {out}/final.mp4', shell=True, check=True)
    loud = M.integrated_loudness(sf.read(f'{out}/mixn.wav')[0]); bad = []
    t = start[-1]
    o = subprocess.run([sys.executable, f'{HERE}/lag_check.py', f'{out}/final.mp4'], capture_output=True, text=True).stdout.strip().splitlines()[-1]; print(o); bad += [] if o.startswith('SMOOTH') else [o]
    import cv2
    c = cv2.VideoCapture(f'{out}/final.mp4'); L = []
    while True:
        ok, fr = c.read()
        if not ok: break
        L.append(cv2.cvtColor(cv2.resize(fr, (135, 240)), cv2.COLOR_BGR2GRAY).mean())
    print(f'length {t:.1f} s, brightness {np.mean(L):.0f}/255, loudness {loud:.1f} LUFS'); bad += [] if np.mean(L) >= 95 else ['too dark']
    shots_t = [0.0, hook * B + 0.02] + [a * B + 0.5 for a in at] + [end0 * B - 0.2, t - 0.6]
    sel = '+'.join(f'eq(n\\,{int(x * 30)})' for x in shots_t)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'{out}/final.mp4', '-vf', f"select='{sel}',scale=300:-1,tile={math.ceil(len(shots_t) / 2)}x2", '-frames:v', '1', '-fps_mode', 'vfr', f'{out}/contact.jpg'], check=True)
    for x in ('bed.wav', 'mix.wav', 'mixn.wav', 'video.mp4'): os.remove(f'{out}/{x}')
    print('FAILED: ' + '; '.join(bad) if bad else 'ALL CHECKS PASSED'); sys.exit(6 if bad else 0)


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'pick' and len(a) > 3: pick(a[1], a[2], a[3:])
    elif a and a[0] == 'footage' and len(a) == 3: footage(a[1], a[2])
    elif a and a[0] == 'build' and len(a) == 4: build(a[1], a[2], a[3])
    else: sys.exit(__doc__)
