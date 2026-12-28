"""Turns the long lists on the guides hub (guides/index.html) into sections that open on tap.
Every link stays in the page, so search engines still read them all. Going back from a guide
opens the same sections again, so the reader lands where they left the list.
Safe to run again: a hub that already has the sections is left alone.
python3 scripts/guides/hub_sections.py
"""
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
P = os.path.join(ROOT, 'guides', 'index.html')
MARK = '<!--ol-sections-->'
LIST = re.compile(r'<h2><a href="(/guides/([a-z-]+)/)">(.*?)</a></h2><p>(.*?)</p><div class="grid">(.*?)</div>', re.S)

CSS = (MARK + '<style>'
       '.sec{background:#0F1217;border:1px solid #FFFFFF14;border-radius:12px;padding:0;margin:0 0 10px;overflow:hidden}'
       '.exc+.sec{margin-top:24px}'
       '.sec summary{display:flex;align-items:center;gap:14px;min-height:64px;padding:11px 16px;list-style:none;-webkit-tap-highlight-color:transparent}'
       '.sec summary::-webkit-details-marker{display:none}'
       '.sec summary:hover{background:#FFFFFF06}'
       '.sec summary:focus-visible{outline:2px solid #00E5FF;outline-offset:-2px;border-radius:12px}'
       '.sec summary span{flex:1 1 auto;min-width:0}'
       '.sec h2{font-size:17px;line-height:1.3;margin:0;color:#F2F4F7}'
       '.sec small{display:block;font-size:14px;font-weight:400;line-height:1.45;color:#8B93A0;margin-top:2px}'
       '.sec svg{flex:0 0 20px;color:#8B93A0;transition:transform .18s}'
       '.sec[open] svg{transform:rotate(180deg);color:#00E5FF}'
       '.sec p{margin:0;padding:2px 16px 14px;font-size:15px;line-height:1.5;color:#8B93A0}'
       '.sec .grid{gap:0}'
       '.sec .grid a{background:none;border:0;border-top:1px solid #FFFFFF0A;border-radius:0;padding:12px 16px;font-size:16px;line-height:1.4}'
       '.sec .grid a:hover{background:#FFFFFF06;text-decoration:none}'
       '.sec .all{display:block;border-top:1px solid #FFFFFF0A;padding:12px 16px;font-size:15px}.embed .sec .all{display:none}'
       '</style>')

CHEVRON = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" '
           'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>')

# Runs before embed.js measures the page: back from a guide opens what was open, any other visit starts closed.
JS = ("<script>(function(){var K='olOpen',L=document.querySelectorAll('.sec'),back=false,was='';"
      "try{back=!!sessionStorage.getItem('olBack')}catch(e){}"
      "try{back=back||performance.getEntriesByType('navigation')[0].type==='back_forward'}catch(e){}"
      "try{was=sessionStorage.getItem(K)||'';if(!back)sessionStorage.removeItem(K)}catch(e){}"
      "if(back)was.split(',').forEach(function(id){var d=id&&document.getElementById(id);if(d)d.open=true});"
      "L.forEach(function(d){d.addEventListener('toggle',function(){var o=[];L.forEach(function(x){if(x.open)o.push(x.id)});"
      "try{sessionStorage.setItem(K,o.join(','))}catch(e){}})})})()</script>")


def section(m):
    href, slug, title, about, links = m.groups()
    n = links.count('<a ')
    return ('<details class="sec" id="%s"><summary><span><h2>%s</h2><small>%d guides</small></span>%s</summary>'
            '<p>%s</p><div class="grid">%s</div><a class="all" href="%s">Open the %s page</a></details>'
            % (slug, title, n, CHEVRON, about, links, href, title))


s = open(P, encoding='utf-8').read()
if MARK in s:
    print('hub already has sections')
else:
    before = re.findall(r'href="(/guides/[^"]+)"', s)
    new, n = LIST.subn(section, s)
    assert n and '<h2><a ' not in new, 'a list on the hub was not recognised'
    new = new.replace('</head>', CSS + '</head>', 1).replace('</main>', '</main>' + JS, 1)
    assert sorted(re.findall(r'href="(/guides/[^"]+)"', new)) == sorted(before), 'a link was lost'
    open(P, 'w', encoding='utf-8').write(new)
    print('%d sections, %d guide links kept' % (n, len(before)))
