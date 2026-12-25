"""Render a tool demo.  python3 render.py <video dir> --still t1 t2 ...   (style frames)
                        python3 render.py <video dir> --full [--workers 3]   (video.mp4, no sound)"""
import sys, json, asyncio, subprocess, os, math, base64
import where
from playwright.async_api import async_playwright
D = os.path.abspath(sys.argv[1]); TL = json.load(open(D + '/timeline.json'))
FILM = 'file://' + where.HERE + '/film.html'; BASE = 'file://' + D + '/'
CRF = os.environ.get('CRF', '19')
async def page(p):
    b = await p.chromium.launch(executable_path=where.CHROME, args=['--no-sandbox', '--allow-file-access-from-files', '--disable-web-security'])
    pg = await b.new_page(viewport={'width': 1080, 'height': 1920}, device_scale_factor=1)
    await pg.goto(FILM); await pg.evaluate('([tl, base]) => setup(tl, base)', [TL, BASE])
    return b, pg
async def stills(ts):
    os.makedirs(D + '/stills', exist_ok=True)
    async with async_playwright() as p:
        b, pg = await page(p)
        for t in ts:
            await pg.evaluate(f'renderAt({int(round(float(t) * TL["fps"]))})'); await pg.screenshot(path=f'{D}/stills/t{float(t):05.2f}.jpg', type='jpeg', quality=92)
        await b.close()
async def chunk(p, f0, f1, out):
    b, pg = await page(p); cdp = await pg.context.new_cdp_session(pg)
    ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'image2pipe', '-framerate', str(TL['fps']), '-c:v', 'mjpeg', '-i', '-',
                           '-vf', 'scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv:flags=accurate_rnd+full_chroma_int,format=yuv420p',
                           '-c:v', 'libx264', '-preset', 'veryfast', '-crf', CRF, '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-r', str(TL['fps']), out + '.tmp.mp4'], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        await pg.evaluate(f'renderAt({f})')
        ff.stdin.write(base64.b64decode((await cdp.send('Page.captureScreenshot', {'format': 'jpeg', 'quality': 96, 'optimizeForSpeed': True}))['data']))
    ff.stdin.close(); ff.wait(); await b.close()
    if ff.returncode == 0: os.replace(out + '.tmp.mp4', out)
async def full(workers):
    N = int(round(TL['T'] * TL['fps'])); per = math.ceil(N / workers); outs = []
    async with async_playwright() as p:
        jobs = []
        for w in range(workers):
            f0, f1 = w * per, min(N, (w + 1) * per); o = f'{D}/part{w}.mp4'; outs.append(o); jobs.append(chunk(p, f0, f1, o))
        await asyncio.gather(*jobs)
    open(D + '/parts.txt', 'w').write(''.join(f"file '{o}'\n" for o in outs))
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', D + '/parts.txt', '-c', 'copy', D + '/video.tmp.mp4'], check=True)
    os.replace(D + '/video.tmp.mp4', D + '/video.mp4'); print('frames', N)
async def part(f0, f1, out):
    async with async_playwright() as p: await chunk(p, f0, f1, out)
if sys.argv[2] == '--range': asyncio.run(part(int(sys.argv[3]), int(sys.argv[4]), sys.argv[5])); sys.exit()
if sys.argv[2] == '--still': asyncio.run(stills(sys.argv[3:]))
else: asyncio.run(full(int(sys.argv[sys.argv.index('--workers') + 1]) if '--workers' in sys.argv else 3))
