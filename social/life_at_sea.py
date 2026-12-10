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
import who_gives_way as g  # noqa: E402

FOOT = os.environ.get('FOOTAGE', '/home/claude/footage3')
T_END = 1.8
SUB = 'Certificates · Sea time · CV · Jobs'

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
    'sign-off': [
        ('w0401.mp4', 0.0, 1.9, [('Bags packed.', 'S'), ('SIGN-OFF', 'K'), ('tomorrow morning', 'S')]),
        ('a1011a.mp4', 2.4, 3.0, [('Office: "Your reliever', 'S'), ('MISSED', 'K'), ('his flight." One more week', 'S')]),
    ],
}


def clip_frames(path, start, n):
    """n camera frames in order from start, untouched in time (see the rule in the header)."""
    W, H = g.W, g.H
    vf = 'scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d,eq=brightness=0.02:saturation=1.08' % (W, H, W, H)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(start), '-i', path, '-an', '-vf', vf, '-fps_mode', 'passthrough', '-frames:v', str(n),
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    fr = [Image.frombytes('RGB', (W, H), raw[i:i + W * H * 3]) for i in range(0, len(raw) - W * H * 3 + 1, W * H * 3)]
    assert len(fr) >= n, '%s has only %d of the %d frames this beat needs: shorten the beat' % (os.path.basename(path), len(fr), n)
    mean = float(np.mean([np.asarray(f.convert('L').resize((54, 96))).mean() for f in fr[::8]]))
    if mean < 118:  # dim clip: lift the midtones so no beat is a dark picture
        e = max(0.72, math.log(118 / 255) / math.log(mean / 255))
        lut = [int(round(255 * (v / 255) ** e)) for v in range(256)] * 3
        fr = [f.point(lut) for f in fr]
    return fr


def render(name, out, seed=5):
    beats = REELS[name]; os.makedirs(out, exist_ok=True)
    shots, cuts, t = [], [], 0.0
    for bi, (clip, start, secs, lines) in enumerate(beats):
        n = int(round(secs * g.FPS)); fr = clip_frames(os.path.join(FOOT, clip), start, n); lay = g.hook_layer(lines)
        shots += [(f, lay, 1.0 if bi == 0 else min(1.0, (i + 1) / 4)) for i, f in enumerate(fr[:n])]  # later captions snap in over 4 frames
        t += secs; cuts.append(t)
    end, back = g.end_layer(SUB), shots[-1][0].filter(ImageFilter.GaussianBlur(16))
    total = t + T_END; silent = os.path.join(out, 'silent.mp4')
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (g.W, g.H), '-r', str(g.FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE)

    def put(im, layer, a):
        im = im.convert('RGBA'); c = layer
        if a < 1:
            c = layer.copy(); c.putalpha(c.getchannel('A').point(lambda v: int(v * a)))
        im.alpha_composite(c); return im.convert('RGB')

    for i, (f, lay, a) in enumerate(shots):
        im = put(f, lay, a)
        if i == 6:
            im.save(os.path.join(out, 'cover.jpg'), quality=90)
        enc.stdin.write(im.tobytes())
    for i in range(int(round(T_END * g.FPS))):
        enc.stdin.write(put(back, end, min(1.0, (i + 1) / 9)).tobytes())
    enc.stdin.close(); enc.wait()
    from music import make_bed
    wav = os.path.join(out, 'bed.wav'); make_bed(total, cuts, wav, seed)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', silent, '-i', wav, '-c:v', 'copy', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=11',
                    '-ar', '48000', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', os.path.join(out, 'video.mp4')], check=True)
    os.remove(silent); os.remove(wav)
    print('%s: %.1f s -> %s' % (name, total, os.path.join(out, 'video.mp4')))


if __name__ == '__main__':
    a = sys.argv
    render(a[1], a[2], int(a[3]) if len(a) > 3 else 5)
