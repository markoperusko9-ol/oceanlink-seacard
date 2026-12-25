"""Voice-over for a tool demo: Kokoro (offline, Apache-2.0), male voice am_fenrir, faster pace.
Usage: python3 vo.py <video dir>   reads <dir>/script.json {"lines":[{"id","text","speed"?,"pause"?}]}
Writes <dir>/vo.wav (24 kHz mono), <dir>/vo_lines.json (start/end per line) and <dir>/vo_words.json (word timings from faster-whisper)."""
import sys, json, re, numpy as np, soundfile as sf
import where
from kokoro_onnx import Kokoro
D = sys.argv[1]
S = json.load(open(D + '/script.json'))
WORDS_ONLY = '--words-only' in sys.argv
k = None if WORDS_ONLY else Kokoro(where.VOICE + '/kokoro-v1.0.onnx', where.VOICE + '/voices-v1.0.bin')
SR = 24000; out = []; lines = []; t = 0.0
if WORDS_ONLY:
    v, _ = sf.read(D + '/vo.wav'); v = v.astype(np.float32); lines = json.load(open(D + '/vo_lines.json')); t = len(v) / SR; S['lines'] = []
for ln in S['lines']:
    a, sr = k.create(ln.get('say', ln['text']), voice=S.get('voice', 'am_fenrir'), speed=ln.get('speed', S.get('speed', 1.15)), lang='en-us')
    a = np.asarray(a, dtype=np.float32)
    # trim leading/trailing silence
    nz = np.where(np.abs(a) > 0.01)[0]
    if len(nz): a = a[max(0, nz[0] - 240): nz[-1] + 480]
    lines.append({'id': ln['id'], 'text': ln['text'], 'start': round(t, 3), 'end': round(t + len(a) / SR, 3)})
    out.append(a); t += len(a) / SR
    gap = ln.get('pause', S.get('pause', 0.18)); out.append(np.zeros(int(SR * gap), np.float32)); t += gap
if not WORDS_ONLY:
    v = np.concatenate(out); sf.write(D + '/vo.wav', v, SR)
    json.dump(lines, open(D + '/vo_lines.json', 'w'), indent=1)
from faster_whisper import WhisperModel
from scipy.signal import resample_poly
m = WhisperModel('small.en', device='cpu', compute_type='int8')
words = []
for ln in lines:   # each line on its own, so a line the model would skip in a long take still gets timed
    i0, i1 = int(max(0, ln['start'] - 0.05) * SR), int((ln['end'] + 0.1) * SR)
    seg = resample_poly(v[i0:i1], 2, 3).astype(np.float32)
    segs, _ = m.transcribe(seg, word_timestamps=True, beam_size=5, initial_prompt=ln['text'])
    off = i0 / SR
    words += [{'w': w.word.strip(), 's': round(w.start + off, 3), 'e': round(w.end + off, 3)} for sg in segs for w in sg.words]
json.dump(words, open(D + '/vo_words.json', 'w'), indent=1)
print('voice %.2f s, %d lines, %d words heard' % (t, len(lines), len(words)))
for l in lines: print('  %-6s %6.2f-%6.2f  %s' % (l['id'], l['start'], l['end'], l['text']))
print('heard:', ' '.join(w['w'] for w in words))
