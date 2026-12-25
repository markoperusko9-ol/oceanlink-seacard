"""Sound for a tool demo: original music bed (social/music.py), synthesised effects on picture events, the voice on top.
python3 audio.py <video dir>  ->  <dir>/mix.wav (48 kHz stereo, about -14 LUFS, peak under -1 dBFS) and <dir>/final.mp4"""
import sys, json, subprocess, numpy as np, soundfile as sf, pyloudnorm as pyln
from scipy.signal import resample_poly, butter, sosfilt
import where; sys.path.insert(0, where.SOCIAL); import music
D = sys.argv[1]; TL = json.load(open(D + '/timeline.json')); SR = 48000; T = TL['T']; N = int(SR * T)
sc = TL['scenes']
music.make_bed(T, [s['start'] for s in sc[1:]], D + '/bed.wav', seed=len(D))
bed, _ = sf.read(D + '/bed.wav'); bed = bed if bed.ndim == 1 else bed.mean(1); bed = np.pad(bed, (0, max(0, N - len(bed))))[:N]
vo, vsr = sf.read(D + '/vo.wav'); vo = resample_poly(vo, SR // 2000, vsr // 2000) if vsr != SR else vo; vo = np.pad(vo, (0, max(0, N - len(vo))))[:N]
rng = np.random.default_rng(3); fx = np.zeros(N)
def add(sig, t, g):
    i = int(t * SR); j = min(N, i + len(sig))
    if 0 <= i < N: fx[i:j] += g * sig[:j - i]
def whoosh(d=0.42):
    n = int(SR * d); x = rng.standard_normal(n); env = np.sin(np.linspace(0, np.pi, n)) ** 2
    lo = sosfilt(butter(2, [300, 3500], fs=SR, btype='band', output='sos'), x); return lo * env * 0.5
def tick():
    n = int(SR * 0.06); t = np.arange(n) / SR; return np.sin(2 * np.pi * 1800 * t) * np.exp(-t * 90) * 0.6
def hit():
    n = int(SR * 1.2); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 55 * t) * np.exp(-t * 5) * 0.9 + np.sin(2 * np.pi * 1318.5 * t) * np.exp(-t * 4) * 0.18)
for i, s in enumerate(sc[1:], 1):
    if s['type'] != sc[i - 1]['type'] or s['type'] == 'footage': add(whoosh(), s['start'] - 0.25, 0.55)
    else: add(whoosh(0.3), s['start'] - 0.18, 0.28)
    for k in s.get('keys', []):
        if k.get('tp'): add(tick(), s['start'] + k['at'] * (s['end'] - s['start']), 0.8)
        if k.get('rg') and not any(kk.get('rg') for kk in s['keys'][:s['keys'].index(k)]): add(tick(), s['start'] + k['at'] * (s['end'] - s['start']), 0.35)
    if s['type'] == 'reveal': add(hit(), s['start'] + 0.15, 0.9)
meter = pyln.Meter(SR)
def norm(x, lufs): return x * 10 ** ((lufs - meter.integrated_loudness(x)) / 20)
vo_n = norm(vo, -16.0)
# duck the music under the voice
env = np.convolve((np.abs(vo_n) > 0.02).astype(float), np.ones(int(SR * 0.25)) / int(SR * 0.25), mode='same')
duck = 1 - 0.55 * np.clip(env * 3, 0, 1)
mix = vo_n + norm(bed, -24.0) * duck + fx * 0.5
mix = norm(mix, -16.8)   # mono; the identical stereo pair reads about 3 dB louder
sf.write(D + '/mix_pre.wav', np.stack([mix, mix], 1).astype(np.float32), SR, subtype='FLOAT')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', D + '/mix_pre.wav', '-af', 'alimiter=limit=0.83:attack=3:release=60:level=disabled', '-ar', str(SR), '-c:a', 'pcm_s16le', D + '/mix.wav'], check=True)
mix, _ = sf.read(D + '/mix.wav'); mix = mix.mean(1)
print('loudness %.1f LUFS, peak %.1f dBFS' % (meter.integrated_loudness(mix), 20 * np.log10(np.max(np.abs(mix)))))
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', D + '/video.mp4', '-i', D + '/mix.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', D + '/final.tmp.mp4'], check=True)
import os; os.replace(D + '/final.tmp.mp4', D + '/final.mp4'); print('final.mp4 written')
