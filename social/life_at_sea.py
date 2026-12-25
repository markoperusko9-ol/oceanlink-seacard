"""Life at sea reels: Marko's own phone clips with a big caption from frame 1 and a punchline caption.

No app talk in the video or the caption; the end card carries the brand (both stores).
usage: python3 social/life_at_sea.py <reel> <out_dir> [seed]
       FOOTAGE=/path/to/clips sets where the clips are (default /home/claude/footage3)

A reel is a list of beats: (clip, start_s, seconds, caption lines). Caption lines use the same
small / KEY / small layout as the "Who gives way?" hook ('S' = small white, 'K' = the one huge amber word).
Rules: the first caption is on screen from frame 1; one clip per beat; clips are brightened when dim; sound is
a code-made music bed written at 48 kHz (Instagram and Facebook accept no more).
Never stretch a clip: every beat plays the camera's own frames one after another at 30 a second, none repeated and
none blended. A 28-29 fps phone clip then runs a few percent fast and a 60 or 120 fps clip runs as true slow motion.
(10 Dec 2026: the first versions slowed 28 fps clips to half speed by repeating frames, which showed about 15
pictures a second and looked like lag.) A beat can only be as long as its clip has frames: seconds x 30.
"""
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lag_check  # noqa: E402
import smooth_clip  # noqa: E402
import who_gives_way as g  # noqa: E402

FOOT = os.environ.get('FOOTAGE', '/home/claude/footage3')
T_END = 1.8
SUB = 'Certificates · Sea time · CV · Jobs'
STEADY = {}  # how strongly to steady a clip, in frames, where 12 is not right

REELS = {  # beat = (clip, start_s, seconds on screen, caption lines)
    'paperwork': [
        ('a1011b.mp4', 0.0, 3.0, [('What I thought a', 'S'), ('NAVIGATOR', 'K'), ('does at sea', 'S')]),
        ('w0122.mp4', 0.0, 3.2, [('What I actually do:', 'S'), ('PAPERWORK', 'K'), ('logs, checklists, forms', 'S')]),
    ],
    'coffee': [
        ('w0212.mp4', 0.0, 3.0, [('The most important', 'S'), ('EQUIPMENT', 'K'), ('on any bridge', 'S')]),
        ('a1011c.mp4', 0.3, 3.0, [('No coffee,', 'S'), ('NO WATCH', 'K'), ('Every 2nd Officer knows', 'S')]),
    ],
    'called': [
        ('w0123.mp4', 0.0, 2.0, [('POV: the bridge calls at', 'S'), ('03:00', 'K'), ('You slept 40 minutes', 'S')]),
        ('w0123.mp4', 2.07, 2.9, [('"Just a quick question."', 'S'), ('2 HOURS', 'K'), ('later you are still up', 'S')]),
    ],
    'port-stay': [
        ('w0220.mp4', 0.0, 3.0, [('"Port stay."', 'S'), ('REST?', 'K'), ('Said no seafarer ever', 'S')]),
        ('f1016.mp4', 0.5, 3.0, [('In port it is', 'S'), ('6 ON 6 OFF', 'K'), ('until she sails', 'S')]),
    ],
    'one-day': [  # one day on board, hour by hour: the clock is the thread, the 120 days are the payoff
        ('a0115.mp4', 0.0, 2.8, [('24 hours on an', 'S'), ('LNG TANKER', 'K'), ('in 27 seconds', 'S')]),
        ('w0123.mp4', 0.0, 2.6, [('The phone rings at', 'S'), ('11:40', 'K'), ('Watch in 20 minutes', 'S')]),
        ('a1011b.mp4', 0.0, 2.8, [('You take the watch at', 'S'), ('12:00', 'K'), ('The bridge is yours', 'S')]),
        ('w0212.mp4', 0.0, 2.6, [('First things first:', 'S'), ('COFFEE', 'K'), ('Then radar, then position', 'S')]),
        ('a1011c.mp4', 0.3, 2.8, [('Traffic on the radar at', 'S'), ('14:00', 'K'), ('Who gives way? Your call', 'S')]),
        ('w0122.mp4', 1.6, 1.6, [('16:00. Watch over.', 'S'), ('PAPERWORK', 'K'), ('Charts, logs, checklists', 'S')]),
        ('a0319.mp4', 0.0, 2.8, [('Deck round at', 'S'), ('17:30', 'K'), ('The deck never sleeps', 'S')]),
        ('w0220.mp4', 0.0, 2.8, [('In port it gets harder:', 'S'), ('6 ON 6 OFF', 'K'), ('Cargo watch, day and night', 'S')]),
        ('f1016.mp4', 0.5, 2.8, [('Still going at', 'S'), ('00:00', 'K'), ('The ship does not stop', 'S')]),
        ('w0401.mp4', 0.0, 1.9, [('Now do that for', 'S'), ('120 DAYS', 'K'), ('Then: bags packed. Home.', 'S')]),
    ],
    'sign-off': [
        ('w0401.mp4', 0.0, 1.9, [('Bags packed.', 'S'), ('SIGN-OFF', 'K'), ('tomorrow morning', 'S')]),
        ('a1011a.mp4', 2.4, 3.0, [('Office: "Your reliever', 'S'), ('MISSED', 'K'), ('his flight." One more week', 'S')]),
    ],
}


def clip_frames(path, start, n):
    """n pictures from start, one new camera frame each (see the rule in the header), with the hand shake taken out."""
    _, fps = smooth_clip.probe(path); a = int(round(start * fps))
    shot = smooth_clip.Shot(path, 'eq=brightness=0.02:saturation=1.08', STEADY.get(os.path.basename(path), 12), a, a + n + 1, maxzoom=1.5)
    assert shot.last + 1 >= n, '%s has only %d of the %d frames this beat needs: shorten the beat' % (os.path.basename(path), shot.last + 1, n)
    print('  %s: %d frames, crop %.2f, shake removed %.0f px' % (os.path.basename(path), n, shot.zoom, shot.shake), flush=True)
    fr = [Image.fromarray(shot.at(k)[:, :, ::-1]) for k in range(n)]
    mean = float(np.mean([np.asarray(f.convert('L').resize((54, 96))).mean() for f in fr[::8]]))
    if mean < 118:  # dim clip: lift the midtones so no beat is a dark picture
        e = max(0.72, math.log(118 / 255) / math.log(mean / 255))
        lut = [int(round(255 * (v / 255) ** e)) for v in range(256)] * 3
        fr = [f.point(lut) for f in fr]
    return fr


def render(name, out, seed=5):
    beats = REELS[name]; os.makedirs(out, exist_ok=True)
    silent = os.path.join(out, 'silent.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (g.W, g.H), '-r', str(g.FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '23', '-maxrate', '6M', '-bufsize', '12M', '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE)

    def put(im, layer, a):
        im = im.convert('RGBA'); c = layer
        if a < 1:
            c = layer.copy(); c.putalpha(c.getchannel('A').point(lambda v: int(v * a)))
        im.alpha_composite(c); return im.convert('RGB')

    cuts, t, k, back = [], 0.0, 0, None
    for bi, (clip, start, secs, lines) in enumerate(beats):  # one beat in memory at a time: a long reel does not fit otherwise
        n = int(round(secs * g.FPS)); fr = clip_frames(os.path.join(FOOT, clip), start, n); lay = g.hook_layer(lines)
        for i, f in enumerate(fr[:n]):
            im = put(f, lay, 1.0 if bi == 0 else min(1.0, (i + 1) / 4))  # later captions snap in over 4 frames
            if k == 6:
                im.save(os.path.join(out, 'cover.jpg'), quality=90)
            enc.stdin.write(im.tobytes()); k += 1
        back = fr[n - 1]; del fr
        t += secs; cuts.append(round(t, 3))
    end, back = g.end_layer(SUB), back.filter(ImageFilter.GaussianBlur(16))
    for i in range(int(round(T_END * g.FPS))):
        enc.stdin.write(put(back, end, min(1.0, (i + 1) / 9)).tobytes())
    enc.stdin.close(); enc.wait()
    total = t + T_END
    from music import make_bed
    wav = os.path.join(out, 'bed.wav'); make_bed(total, cuts, wav, seed)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', wav, '-c:v', 'copy', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
                    '-ar', '48000', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', os.path.join(out, 'video.mp4')], check=True)
    os.remove(silent); os.remove(wav)
    print('%s: %.1f s -> %s' % (name, total, os.path.join(out, 'video.mp4')))
    lag = lag_check.report(os.path.join(out, 'video.mp4'))
    print('LAGS, do not schedule: %s' % lag['lag'] if lag['lag_seconds'] else 'SMOOTH: 0 laggy seconds'); return 1 if lag['lag_seconds'] else 0


if __name__ == '__main__':
    a = sys.argv
    sys.exit(render(a[1], a[2], int(a[3]) if len(a) > 3 else 5))
