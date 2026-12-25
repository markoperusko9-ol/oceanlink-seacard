"""Capture the real tool page (as framed inside the app, ?embed=1) at phone size, DPR 4, in each state of a demo.
Usage: python3 capture.py <video dir>   reads <dir>/capture.json:
 {"url": "...", "states": [{"name": "result", "js": "...", "wait": 2500, "clip": [y0, y1], "boxes": {"key": "css selector", ...}}]}
Writes <dir>/cap/<name>.jpg and <dir>/cap/boxes.json (boxes in CSS px relative to the clip top)."""
import sys, json, asyncio, os
import where
from playwright.async_api import async_playwright
D = sys.argv[1]; C = json.load(open(D + '/capture.json')); os.makedirs(D + '/cap', exist_ok=True)
FIND = r'''const find=(s)=>{ if(s.startsWith('parent:')) {const e=document.querySelector(s.slice(7)); return e&&e.parentElement;}
  if(s.startsWith('row:')) {const e=document.querySelector(s.slice(4)); return e&&e.closest('.kv > div');}
  if(s.startsWith('kvrow:')) {return document.querySelector('#res .kv > div:nth-child('+s.slice(6)+')');}
  if(s==='svg') {return document.querySelector('#res svg, #dia svg, .dia svg, svg.dia');}
  if(s==='msg') {return document.querySelector('#res .msg');}
  return document.querySelector(s); };'''
BOX = '''(m)=>{''' + FIND + '''const o={}; for(const [k,s] of Object.entries(m)){
  if(s==='bigs'){ const rs=[...document.querySelectorAll('#res .big')].filter(e=>e.offsetParent).flatMap(e=>{const p=e.previousElementSibling; const n=e.nextElementSibling; return [e, p && p.classList.contains('label') ? p : null, n && n.classList.contains('sub') ? n : null].filter(Boolean).map(x=>x.getBoundingClientRect());});
    if(!rs.length){o[k]=null; continue;} const x0=Math.min(...rs.map(r=>r.x)), y0=Math.min(...rs.map(r=>r.y)), x1=Math.max(...rs.map(r=>r.x+r.width)), y1=Math.max(...rs.map(r=>r.y+r.height));
    o[k]=[x0, y0+scrollY, x1-x0, y1-y0]; continue; }
  const e=find(s); if(e){const r=e.getBoundingClientRect(); o[k]=[r.x, r.y+scrollY, r.width, r.height];} else o[k]=null;} return o}'''
CLIP = '''(c)=>{''' + FIND + '''const a=find(c.from), b=find(c.to); const ra=a.getBoundingClientRect(), rb=b.getBoundingClientRect();
  return [Math.max(0, Math.floor(ra.y+scrollY-(c.pad||40))), Math.ceil(rb.y+scrollY+rb.height+(c.pad||40))]}'''
async def main():
    out = {}
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path=where.CHROME, args=['--no-sandbox', '--lang=en-GB'], env={**os.environ, 'LANGUAGE': 'en_GB', 'LANG': 'en_GB.UTF-8', 'LC_ALL': 'en_GB.UTF-8'})
        ctx = await b.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=4, locale='en-GB', timezone_id='UTC')
        pg = await ctx.new_page()
        await pg.goto(C['url'], wait_until='networkidle'); await pg.wait_for_timeout(1200)
        for st in C['states']:
            if st.get('url'): await pg.goto(st['url'], wait_until='networkidle'); await pg.wait_for_timeout(1200)
            if st.get('js'): await pg.evaluate(st['js'])
            await pg.wait_for_timeout(st.get('wait', 800))
            if isinstance(st['clip'], dict): st['clip'] = await pg.evaluate(CLIP, st['clip'])
            y0, y1 = st['clip']
            if y1 - y0 > 1690: print('WARNING clip too tall for', st['name'], y1 - y0); y1 = y0 + 1690
            h = await pg.evaluate('document.documentElement.scrollHeight')
            await pg.set_viewport_size({'width': 390, 'height': max(844, min(h, y1 + 50))}); await pg.wait_for_timeout(400)
            await pg.screenshot(path=f"{D}/cap/{st['name']}.jpg", type='jpeg', quality=92, clip={'x': 0, 'y': y0, 'width': 390, 'height': y1 - y0})
            bx = await pg.evaluate(BOX, st.get('boxes', {}))
            out[st['name']] = {'clip': [y0, y1], 'boxes': {k: (None if v is None else [v[0], v[1] - y0, v[2], v[3]]) for k, v in bx.items()}}
            if st.get('text'): out[st['name']]['text'] = await pg.evaluate(st['text'])
            await pg.set_viewport_size({'width': 390, 'height': 844})
        await b.close()
    json.dump(out, open(D + '/cap/boxes.json', 'w'), indent=1)
    for k, v in out.items(): print(k, json.dumps(v)[:600])
asyncio.run(main())
