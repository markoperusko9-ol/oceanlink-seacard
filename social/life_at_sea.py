"""Life at sea reels: Marko's own phone clips with a big caption from frame 1 and a punchline caption.

No app talk in the video or the caption; the end card carries the brand (both stores).
usage: python3 social/life_at_sea.py <reel> <out_dir> [seed]
       FOOTAGE=/path/to/clips sets where the clips are (default /home/claude/footage3)

A reel is a list of beats: (clip, start_s, slow, seconds, caption lines). Caption lines use the same
small / KEY / small layout as the "Who gives way?" hook ('S' = small white, 'K' = the one huge amber word).
Rules: the first caption is on screen from frame 1; one clip per beat; clips are brightened when dim; sound is
a code-made music bed written at 48 kHz (Instagram and Facebook accept no more).
"""
import os
import subprocess
import sys

from PIL import ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import who_gives_way as g  # noqa: E402

FOOT = os.environ.get('FOOTAGE', '/home/claude/footage3')
T_END = 1.8
SUB = 'Certificates · Sea time · CV · Jobs'

REELS = {
    'paperwork': [
        ('w0122.mp4', 0.0, 2, 3.2, [('What I thought a', 'S'), ('NAVIGATOR', 'K'), ('does at sea', 'S')]),
        ('w0122.mp4', 1.7, 2, 3.0, [('What I actually do:', 'S'), ('PAPERWORK', 'K'), ('logs, checklists, forms', 'S')]),
    ],
    'coffee': [
        ('w0212.mp4', 0.0, 2, 2.9, [('The most important', 'S'), ('EQUIPMENT', 'K'), ('on any bridge', 'S')]),
        ('w0212.mp4', 1.45, 2, 3.3, [('No coffee,', 'S'), ('NO WATCH', 'K'), ('Every 2nd Officer knows', 'S')]),
    ],
    'called': [
        ('w0123.mp4', 0.0, 1, 2.0, [('POV: the bridge calls at', 'S'), ('03:00', 'K'), ('You slept 40 minutes', 'S')]),
        ('w0123.mp4', 2.0, 1, 3.0, [('"Just a quick question."', 'S'), ('2 HOURS', 'K'), ('later you are still up', 'S')]),
    ],
    'port-stay': [
        ('w0220.mp4', 0.0, 1.5, 3.2, [('"Port stay."', 'S'), ('REST?', 'K'), ('Said no seafarer ever', 'S')]),
        ('w0220.mp4', 2.15, 1.5, 3.2, [('In port it is', 'S'), ('6 ON 6 OFF', 'K'), ('until she sails', 'S')]),
    ],
    'sign-off': [
        ('w0401.mp4', 0.0, 2, 3.2, [('Bags packed.', 'S'), ('SIGN-OFF', 'K'), ('tomorrow morning', 'S')]),
        ('w0212.mp4', 1.5, 2, 3.2, [('Office: "Your reliever', 'S'), ('MISSED', 'K'), ('his flight." One more week', 'S')]),
    ],
}


def render(name, out, seed=5):
    beats = REELS[name]; os.makedirs(out, exist_ok=True)
    shots, cuts, t = [], [], 0.0
    for bi, (clip, start, slow, secs, lines) in enumerate(beats):
        n = int(round(secs * g.FPS)); fr = g.hook_frames(os.path.join(FOOT, clip), start, slow, n); lay = g.hook_layer(lines)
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
