"""One "Seafarer tool" reel, start to finish, from its entry in specs.py.  python3 make.py <key> [step...]

Steps, in order: files vo capture scenes shots build stills render audio check   (default: up to stills; look at them, then render audio check)
check runs social/lag_check.py on final.mp4 and exits 1 if anything lags: such a reel is never scheduled."""
import sys, json, os, subprocess, math
sys.path.insert(0, os.path.dirname(__file__)); import specs, where
K = sys.argv[1]; SP = specs.S[K]; D = f"{where.ROOT}/v_{SP['vid']}"; os.makedirs(D, exist_ok=True)
STEPS = sys.argv[2:] or ['files', 'vo', 'capture', 'scenes', 'shots', 'build', 'stills']
BASEURL = os.environ.get('TOOLS_BASE', 'https://card.oceanlinkai.com')
URL = f"{BASEURL}/tools/{SP['slug']}/?embed=1"
def run(f, *a): subprocess.run(['python3', os.path.join(where.HERE, f), *a], check=True)
def sels(stops):
    out = set()
    for r, g in stops: out.update(r); out.update(g or [])
    return out
if 'files' in STEPS:
    order = ['hook', 'pain', 'open', 'inputs', 'result', 'more', 'answer', 'end']
    lines = []
    for k in order:
        t, say = SP['lines'][k]; ln = {'id': k, 'text': t}
        if say: ln['say'] = say
        if k == 'answer': ln['pause'] = 0.35
        lines.append(ln)
    json.dump({'voice': 'am_fenrir', 'speed': 1.15, 'pause': 0.18, 'lines': lines}, open(D + '/script.json', 'w'), indent=1)
    js = None
    if SP.get('set') or SP.get('segs'):
        js = "(()=>{" + ''.join(f"document.querySelector('.seg button[data-v=\"{v}\"]').click();" for v in SP.get('segs', [])) + \
             "const s=(id,x)=>{const e=document.getElementById(id); e.value=x; e.dispatchEvent(new Event('input',{bubbles:true})); e.dispatchEvent(new Event('change',{bubbles:true}));};" + \
             ''.join(f"s('{k}','{v}');" for k, v in SP.get('set', {}).items()) + "})()"
    bin_ = sels(SP['inputs']) | (sels(SP['more']) if SP.get('more_image') == 'in' else set())
    bout = sels(SP['result']) | (sels(SP['more']) if SP.get('more_image', 'out') == 'out' else set())
    cap = {'url': URL, 'states': [
        {'name': 'hub', 'url': BASEURL + '/tools/?embed=1', 'wait': 600, 'clip': {'from': f"a.tool[href*='{SP['slug']}']", 'to': f"a.tool[href*='{SP['slug']}']", 'pad': 260},
         'boxes': {'card': f"a.tool[href*='{SP['slug']}']"}},
        {'name': 'in', 'url': URL, 'wait': 1500, 'js': js, 'clip': SP['clip_in'], 'boxes': {s: s for s in bin_}},
        {'name': 'out', 'wait': 600, 'clip': SP['clip_out'], 'boxes': {s: s for s in bout},
         'text': "(()=>[...document.querySelectorAll('#res .big, #res .label, #res .kv > div, #res .msg')].map(e=>e.textContent.replace(/\\s+/g,' ').trim()).join(' | '))()"}]}
    json.dump(cap, open(D + '/capture.json', 'w'), indent=1)
if 'vo' in STEPS: run('vo.py', D)
if 'capture' in STEPS:
    run('capture.py', D)
    B = json.load(open(D + '/cap/boxes.json')); c = B['hub']['boxes']['card']; B['hub']['boxes']['title'] = [c[0], c[1], 300, 62]
    json.dump(B, open(D + '/cap/boxes.json', 'w'), indent=1); print('result text:', B['out'].get('text', '')[:400])
def stops_keys(stops):
    n = len(stops); keys = []
    for i, (r, g) in enumerate(stops):
        a, b = i / n, (i + 1) / n
        k0 = {'at': round(a + (0.0 if i == 0 else 0.06), 3), 'rect': r, 'pad': 14}
        if g and i > 0: k0['ring'] = g
        keys.append(k0)
        k1 = {'at': round(a + (0.15 if i == 0 else 0.1), 3), 'rect': r, 'pad': 14}
        if g: k1['ring'] = g
        keys.append(k1)
        k2 = {'at': round(b - (0.06 if i < n - 1 else 0.0), 3), 'rect': r, 'pad': 14}
        if g: k2['ring'] = g
        keys.append(k2)
    return keys
if 'scenes' in STEPS:
    def foot(slot, sid, line, typ='footage'):
        return {'id': sid, 'type': typ, 'lines': [line], 'slot': SP['foot'][slot], 'zoom': [1.0, 1.06] if slot != 'pain' else [1.04, 1.11]}     # shots.py turns the slot letter into a steady shot
    sc = [foot('hook', 's_hook', 'hook'), foot('pain', 's_pain', 'pain'),
          {'id': 's_hub', 'type': 'app', 'lines': ['open'], 'image': 'hub', 'keys': [
              {'at': 0.0, 'rect': 'card', 'pad': 16, 'padTop': 120}, {'at': 0.38, 'rect': 'title', 'pad': 14},
              {'at': 0.55, 'rect': 'title', 'pad': 14, 'ring': 'title', 'tap': 'title'}, {'at': 1.0, 'rect': 'title', 'pad': 14, 'ring': 'title'}]},
          {'id': 's_in', 'type': 'app', 'lines': ['inputs'], 'image': 'in', 'keys': stops_keys(SP['inputs'])},
          {'id': 's_res', 'type': 'app', 'lines': ['result'], 'image': 'out', 'keys': stops_keys(SP['result'])},
          {'id': 's_more', 'type': 'app', 'lines': ['more'], 'image': SP.get('more_image', 'out'), 'keys': stops_keys(SP['more'])}]
    ans = foot('answer', 's_answer', 'answer', 'reveal'); ans.update(SP['reveal']); sc.append(ans)
    sc.append({'id': 's_end', 'type': 'end', 'lines': ['end'], 'tail': 0.6})
    json.dump({'title': SP['slug'], 'hook': SP['hook'], 'example': SP['example'], 'scenes': sc}, open(D + '/scenes.json', 'w'), indent=1)
if 'words' in STEPS: run('vo.py', D, '--words-only')
if 'shots' in STEPS: run('shots.py', K)
if 'build' in STEPS: run('build.py', D)
if 'stills' in STEPS:
    TL = json.load(open(D + '/timeline.json')); ts = [0.0] + [round((s['start'] + s['end']) / 2, 2) for s in TL['scenes'][1:]]
    run('render.py', D, '--still', *map(str, ts))
if 'render' in STEPS: run('render.py', D, '--full', '--workers', '2')
if 'audio' in STEPS: run('audio.py', D)
if 'check' in STEPS: sys.exit(subprocess.run(['python3', os.path.join(where.SOCIAL, 'lag_check.py'), D + '/final.mp4']).returncode)
