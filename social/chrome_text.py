"""Draw reel caption text exactly like the reel templates: Chrome lays out the text (Inter 600, negative
letter-spacing, line-height 1.12 for two-line captions); the dark outline is one flat layer under the white fill (rgba(5,6,9,.8), so glyph outlines that
overlap never darken twice), and not-yet-spoken words are drawn at 70 % opacity (fill and outline together, the
way a dimmed word looks in the original reels). Used by replace_shot.py."""
import os, io, numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
PAGE = """<!doctype html><html><head><meta charset=utf-8><style>
*{margin:0;padding:0}html,body{background:transparent;width:1080px;height:400px}
#t{position:absolute;left:40px;top:40px;text-align:center;font-family:Inter;font-weight:600;white-space:nowrap;line-height:1.04;
   -webkit-font-smoothing:antialiased;}
</style></head><body><div id=t></div></body></html>"""
INK = np.array([5, 6, 9], np.float32)


class Renderer:
    def __init__(self):
        self.p = sync_playwright().start()
        kw = {'executable_path': os.environ['CHROME']} if os.environ.get('CHROME') else {}
        self.b = self.p.chromium.launch(**kw); self.pg = self.b.new_page(viewport={'width': 1080, 'height': 400})
        self.pg.set_content(PAGE); self.cache = {}

    def _shot(self, html, size, ls, color, stroke, lh=1.12):
        box, spans = self.pg.evaluate("""([h,s,ls,c,st,lh])=>{const t=document.getElementById('t');t.innerHTML=h;t.style.fontSize=s+'px';t.style.lineHeight=lh;
            t.style.letterSpacing=ls+'em';t.style.color=c;t.style.webkitTextStroke=st+'px '+c;const r=t.getBoundingClientRect();
            return [[r.left,r.top,r.right,r.bottom],[...t.querySelectorAll('span')].map(e=>{const b=e.getBoundingClientRect();return [b.left,b.top,b.right,b.bottom]})]}""",
            [html, size, ls, color, stroke, lh])
        png = self.pg.screenshot(omit_background=True, clip={'x': 0, 'y': 0, 'width': 1080, 'height': 400})
        a = np.array(Image.open(io.BytesIO(png)).convert('RGBA'))[..., 3].astype(np.float32) / 255
        x0, y0 = int(box[0]) - 12, int(box[1]) - 12      # fixed crop from the layout box, not from the pixels
        return a[y0:int(box[3]) + 13, x0:int(box[2]) + 13], [(l - x0, t - y0, r - x0, b - y0) for l, t, r, b in spans]

    def render(self, words, size, ls=-0.025, stroke=13, ink=0.8, dim=0.7, spoken=None, lh=1.12):
        """(RGBA uint8, word boxes (l, t, r, b)) of the text; words from index `spoken` on are dimmed. " / " breaks the line."""
        key = (tuple(words), round(size, 3), ls, stroke, lh)
        if key not in self.cache:
            esc = lambda w: w.replace("&", "&amp;").replace("<", "&lt;")
            lines = ' '.join(words).split(' / ')        # " / " in a caption is its line break
            html = '<br>'.join(' '.join(f'<span>{esc(w)}</span>' for w in ln.split(' ')) for ln in lines)
            af, spans = self._shot(html, size, ls, '#fff', 0, lh)
            ao, _ = self._shot(html, size, ls, '#000', stroke, lh)
            self.cache[key] = (af, ao, spans)
        af, ao, spans = self.cache[key]
        so = ink * ao * (1 - af)                     # outline layer, visible only outside the fill
        A = af + so
        col = (255 * af[..., None] + INK * so[..., None]) / np.maximum(A, 1e-6)[..., None]
        if spoken is not None and spoken < len(spans):
            A = A.copy(); h, w = A.shape
            for k in range(spoken, len(spans)):      # each not-yet-spoken word, cut halfway into the gaps around it
                l, t, r, b = spans[k]
                same = lambda j: 0 <= j < len(spans) and abs(spans[j][1] - t) < 2
                x0 = (spans[k - 1][2] + l) / 2 if same(k - 1) else 0
                x1 = (r + spans[k + 1][0]) / 2 if same(k + 1) else w
                c = (t + b) / 2; cs = sorted({round((sp[1] + sp[3]) / 2) for sp in spans})   # line centres
                y0 = max([(c + o) / 2 for o in cs if o < c - 2], default=0)
                y1 = min([(c + o) / 2 for o in cs if o > c + 2], default=h)
                A[int(round(y0)):int(round(y1)), int(round(x0)):int(round(x1))] *= dim
        rgba = np.dstack([col, A * 255]).round().clip(0, 255).astype(np.uint8)
        return rgba, spans

    def close(self): self.b.close(); self.p.stop()
