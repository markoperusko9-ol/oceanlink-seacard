"""The ship shots of tool reels: steady, and a new picture in every frame.  python3 shots.py <key> [key...]
Each reel names its hook, pain and answer shot by letter (specs.py "foot"); build.py says how many pictures each one needs.
A shot is slowed just enough to fill its scene (smooth_clip.py draws the in-between pictures); nothing is ever repeated or held."""
import json, os, subprocess, sys
import where
sys.path.insert(0, where.SOCIAL); import smooth_clip, specs
BR = 'eq=gamma=1.4:contrast=1.03:saturation=1.12:brightness=0.035'
CLIP = {  # raw clip, colour, steadying, first and last camera frame that is worth using, fastest pace in camera frames per picture
    'A': dict(src='20261011_132111_1.mp4', grade=BR, steady=16, start=0, end=127, top=1.0),                                                  # wheelhouse, slow walk forward
    'C': dict(src='20261011_132137_2.mp4', grade='eq=gamma=1.2:contrast=1.0:saturation=1.25', steady=16, start=33, end=172, top=1.0),        # bridge windows over the LNG deck
    'D': dict(src='20260115_120950_1.mp4', grade='eq=gamma=1.18:saturation=1.1:brightness=0.02', steady=10, top=1.0),                        # ship's side and wake
    'E': dict(src='20260319_135017_1_1.mp4', grade='eq=gamma=1.08:saturation=1.1', steady=14, top=1.0),                                      # deck pipes in fog
    'F': dict(src='20260222_154251_1.mp4', grade='eq=gamma=1.1:contrast=1.08:saturation=1.15', steady=14, top=1.0),                          # bow at sea
    'G': dict(src='20261016_215730_1.mp4', grade='format=yuv444p,eq=gamma=1.4:saturation=1.05:contrast=1.05:brightness=0.02', steady=10, start=0, end=70, top=0.5),   # floodlit deck, night
    'I': dict(src='20261023_000851.mp4', grade='format=yuv444p,eq=gamma=1.5:saturation=1.3:contrast=1.12:brightness=0.005', pre='crop=756:1344:8:306', steady=10, start=118, end=154, top=0.4),   # ship alongside at night, funnel mark cropped out
}
SWAP = {'pain': {'B': 'C'}, 'answer': {'I': 'D'}, 'hook': {}}     # 20261011_132137_1 (B) is a fast, shaky pan: never use it
PAIN = {'sun': ['C'], 'wind': ['E'], 'bunker': ['D', 'C'], 'sun2': ['D', 'C'], 'rot': ['E', 'F'], 'draft': ['E', 'F'], 'roll': ['E']}     # bright deck shots instead of the dark wheelhouse (A); two letters = two shots with a soft cut
XFADE = 10    # pictures two shots overlap
os.makedirs(where.SHOTS, exist_ok=True); jobs = {}; pairs = []
for key in sys.argv[1:]:
    vid = specs.S[key]['vid']
    r = subprocess.run(['python3', where.HERE + '/build.py', f'{where.ROOT}/v_{vid}', '--needs'], capture_output=True, text=True)
    if r.returncode: raise SystemExit(key + ': ' + r.stderr[-400:])
    for slot, sid, need, cover in json.loads(r.stdout.strip().splitlines()[-1])['needs']:
        role = {'s_hook': 'hook', 's_pain': 'pain', 's_answer': 'answer'}[sid]
        out = f'{where.SHOTS}/{vid}_{role}.mp4'; letters = PAIN.get(key) if role == 'pain' else None
        if letters and len(letters) == 2:
            n1 = (need + XFADE + 1) // 2; parts = [(letters[0], n1, out[:-4] + '.part0.mp4'), (letters[1], need + XFADE - n1, out[:-4] + '.part1.mp4')]; pairs.append((out, parts))
            for sl, n_, o_ in parts: jobs.setdefault(sl, []).append((key, 'pain' + o_[-5], n_, n_, o_))
        else: jobs.setdefault(letters[0] if letters else SWAP[role].get(slot, slot), []).append((key, role, need, cover, out))
for slot, todo in jobs.items():     # each raw clip is loaded once (about 1.5 GB of memory)
    shot = None; c = CLIP[slot]; shot = smooth_clip.Shot(f"{where.RAW}/{c['src']}", c['grade'], c['steady'], c.get('start', 0), c.get('end', 0), pre=c.get('pre', ''))
    print(f'{slot}: {shot.last + 1} camera frames, crop {shot.zoom:.3f}, shake removed {shot.shake:.0f} px', flush=True)
    for key, role, need, cover, out in todo:
        turn = 0; per = min(c['top'], shot.last / (need - 1) * 0.999)
        if per < 0.28 and cover < need: turn = 24; per = min(c['top'], (shot.last - 1) / (cover + turn * 0.6))     # too slow: turn round softly behind the end card instead
        first = max(0.0, shot.last - per * (need - 1)) if slot == 'C' and role == 'pain1' else 0.0     # the bright end of the window shot
        shot.write(out + '.tmp.mp4', need, per, turn, first); os.replace(out + '.tmp.mp4', out)
        print(f'  {key} {role}: {need} pictures, {per * 30 / shot.fps:.2f}x speed', flush=True)
for out, parts in pairs:
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', parts[0][2], '-i', parts[1][2], '-filter_complex',
                    f'[0:v][1:v]xfade=transition=fade:duration={XFADE / 30:.5f}:offset={(parts[0][1] - XFADE) / 30:.5f},format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '10',
                    '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', out], check=True)
    for p in parts: os.remove(p[2])
