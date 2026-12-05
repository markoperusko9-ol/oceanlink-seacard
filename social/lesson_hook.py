"""Build a hooked social cut of a COLREG lesson.

opener: real ship footage + big caption hook (frame 0)  ->  lesson (scaled 0.9, pinned question on top
until the answer), end card button replaced with both stores, then the Ocean Link music bed.
usage: python3 build.py <lesson id>
"""
import json, subprocess, sys, os
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
FONT = '/usr/share/fonts/opentype/inter/Inter-SemiBold.otf'
AMBER, WHITE, INK = (245, 165, 36), (255, 255, 255), (5, 6, 9)
OPEN = 2.8          # seconds of footage + hook
SCALE, TOP = 0.9, 200
FOOT = '/home/claude/footage'

L = {
 'l01': dict(clip='a1011c.mp4', ss=0.8, lines=[('Radar\'s empty.', 'S'), ('Is the sea', 'S'), ('CLEAR?', 'K')],
             pin='Radar\'s empty. Is the sea clear?', until=116),
 'l04': dict(clip='a0319.mp4', slow=True, lines=[('A boat wants to', 'S'), ('CROSS', 'K'), ('your channel. Who waits?', 'S')],
             pin='A boat wants to cross your channel. Who waits?', until=110),
 'l05': dict(clip='a1011a.mp4', ss=1.5, lines=[('In a TSS lane,', 'S'), ('are you', 'S'), ('STAND-ON?', 'K')],
             pin='In a TSS lane, are you stand-on?', until=32),
 'l06': dict(clip='f0222.mp4', slow=True, lines=[('Yacht and fishing boat', 'S'), ('by your lane. Who must not', 'S'), ('IMPEDE?', 'K')],
             pin='Yacht and fishing boat by the lane: who must not impede?', until=104),
 'l10': dict(clip='a1011b.mp4', ss=1.0, lines=[('You\'re stand-on. When', 'S'), ('MUST', 'K'), ('you act?', 'S')],
             pin='You\'re stand-on. When must you act?', until=58),
 'l12': dict(clip='a0115.mp4', slow=True, lines=[('Two yachts closing.', 'S'), ('Who keeps', 'S'), ('CLEAR?', 'K')],
             pin='Two yachts closing: who keeps clear?', until=77),
}


def sh(*a):
    subprocess.run(a, check=True)


def dur(p):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p],
                                capture_output=True, text=True).stdout)


def text(d, xy, s, size, fill, stroke=7):
    f = ImageFont.truetype(FONT, size)
    d.text(xy, s, font=f, fill=fill + (255,), stroke_width=stroke, stroke_fill=INK + (204,))
    return f


def hook_png(lines, out):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    maxw = W - 90 - 150
    y = 430
    for s, kind in lines:
        if kind == 'K':
            size = 200
            while ImageFont.truetype(FONT, size).getlength(s) > maxw and size > 120:
                size -= 4
            stroke = 8
        else:
            size = 76
            while ImageFont.truetype(FONT, size).getlength(s) > maxw and size > 56:
                size -= 2
            stroke = 6
        f = ImageFont.truetype(FONT, size)
        asc, desc = f.getmetrics()
        text(d, (90, y), s, size, AMBER if kind == 'K' else WHITE, stroke)
        y += int((asc + desc) * (0.98 if kind == 'K' else 1.12))
    assert y < 1000, f'hook too tall: {y}'
    im.save(out)


def pin_png(s, out):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    size = 54
    while ImageFont.truetype(FONT, size).getlength(s) > W - 2 * 70 - 60 and size > 38:
        size -= 2
    f = ImageFont.truetype(FONT, size)
    tw = f.getlength(s); asc, desc = f.getmetrics(); th = asc + desc
    x0 = (W - tw) / 2 - 30; y0 = 268 - th / 2 - 16
    d.rounded_rectangle([x0, y0, x0 + tw + 60, y0 + th + 32], radius=14, fill=(15, 18, 23, 235), outline=(245, 165, 36, 110), width=2)
    d.text(((W - tw) / 2, y0 + 16), s, font=f, fill=AMBER + (255,))
    im.save(out)


def button_png(out):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([138, 798, 942, 902], radius=10, fill=(0, 229, 255, 255))
    s = 'Free on App Store & Google Play'
    f = ImageFont.truetype(FONT, 40); tw = f.getlength(s); asc, desc = f.getmetrics()
    d.text(((W - tw) / 2, 850 - (asc + desc) / 2), s, font=f, fill=INK + (255,))
    im.save(out)


def endcard_start(src, d):
    import numpy as np
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(d - 14), '-i', src, '-vf', 'fps=10', '-f', 'rawvideo',
                          '-pix_fmt', 'rgb24', '-'], capture_output=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    for i, f in enumerate(fr):
        b = f[800:900, 140:940]
        if ((b[..., 1] > 120) & (b[..., 2] > 140) & (b[..., 0] < 80)).mean() > 0.15:
            return d - 14 + i / 10
    raise SystemExit('no end card found')


def main(lid):
    c = L[lid]; wd = f'/home/claude/lessons/out/{lid}'; os.makedirs(wd, exist_ok=True)
    src = f'/home/claude/lessons/{lid}.mp4'; d = dur(src)
    hook_png(c['lines'], f'{wd}/hook.png'); pin_png(c['pin'], f'{wd}/pin.png'); button_png(f'{wd}/btn.png')

    # 1. opener: footage, 1080x1920, slow push-in
    clip = f'{FOOT}/{c["clip"]}'
    if c.get('slow'):
        n = int(subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v', '-show_entries',
                                'stream=nb_read_frames', '-of', 'csv=p=0', clip], capture_output=True, text=True).stdout.strip().strip(','))
        rate = n / OPEN
        pre = ['-i', clip]; vf0 = f'setpts=N/({rate:.4f}*TB),fps=30,'
    else:
        pre = ['-ss', str(c.get('ss', 0)), '-i', clip]; vf0 = 'fps=30,'
    vf = (vf0 + f'scale={W*1.12:.0f}:{H*1.12:.0f}:force_original_aspect_ratio=increase,'
          f"crop={W}:{H}:(iw-{W})/2:(ih-{H})/2+(ih-{H})/2*0.0,"
          f"scale='{W}*(1.0+0.05*t/{OPEN})':-2:eval=frame,crop={W}:{H},setsar=1,eq=saturation=1.08")
    sh('ffmpeg', '-v', 'error', '-y', *pre, '-t', str(OPEN), '-loop', '1', '-i', f'{wd}/hook.png',
       '-filter_complex', f'[0:v]{vf}[v];[1:v]format=rgba,fade=t=out:st={OPEN-0.25}:d=0.25:alpha=1[h];'
                          f'[v][h]overlay=0:0:shortest=1,format=yuv420p[o]',
       '-map', '[o]', '-t', str(OPEN), '-r', '30', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', f'{wd}/open.mp4')

    # 2. lesson: end card button, scale 0.9 on the brand background, pinned question until the answer
    ec = endcard_start(src, d)
    sw, sh_ = int(W * SCALE) // 2 * 2, int(H * SCALE) // 2 * 2
    sh('ffmpeg', '-v', 'error', '-y', '-i', src, '-loop', '1', '-i', f'{wd}/btn.png', '-loop', '1', '-i', f'{wd}/pin.png',
       '-filter_complex',
       f"[0:v]fps=30,format=rgba[l];[1:v]format=rgba[b];[l][b]overlay=0:0:enable='gte(t,{ec:.2f})':shortest=1[lb];"
       f"[lb]scale={sw}:{sh_}[ls];color=c=0x050609:s={W}x{H}:r=30[bg];[bg][ls]overlay=(W-w)/2:{TOP}:shortest=1[c];"
       f"[2:v]format=rgba,fade=t=in:st=0:d=0.25:alpha=1,fade=t=out:st={c['until']}:d=0.4:alpha=1[p];"
       f"[c][p]overlay=0:0:shortest=1,format=yuv420p[o]",
       '-map', '[o]', '-map', '0:a', '-t', f'{d:.3f}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
       '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', f'{wd}/lesson.mp4')

    # 3. join (silent opener) and add the music bed
    sh('ffmpeg', '-v', 'error', '-y', '-i', f'{wd}/open.mp4', '-f', 'lavfi', '-t', str(OPEN), '-i', 'anullsrc=r=48000:cl=stereo',
       '-i', f'{wd}/lesson.mp4', '-filter_complex', '[0:v][1:a][2:v][2:a]concat=n=2:v=1:a=1[v][a]',
       '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-c:a', 'aac', '-b:a', '160k',
       f'{wd}/joined.mp4')
    seed = int(lid[1:]) + 40
    sh('python3', '/home/claude/oceanlink-seacard/social/lesson_mix.py', f'{wd}/joined.mp4', f'{wd}/video.mp4', str(seed))
    sh('ffmpeg', '-v', 'error', '-y', '-i', f'{wd}/video.mp4', '-frames:v', '1', '-q:v', '2', f'{wd}/cover.jpg')
    print(lid, 'done', round(dur(f'{wd}/video.mp4'), 2), 's, end card at', round(ec + OPEN, 2))


if __name__ == '__main__':
    for lid in sys.argv[1:]:
        main(lid)
