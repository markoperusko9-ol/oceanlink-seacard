"""Adds an 'Open jobs' block to every rank guide and ship-type guide, pointing at the matching
jobs pages on oceanlinkai.com, and writes sitemap-jobs.xml (the jobs hub, the rank pages and the rank + ship pages).
Safe to run again: a block whose links are already right is left alone, an older block is replaced.
python3 scripts/guides/link_jobs.py
"""
import datetime
import html
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
APP = 'https://oceanlinkai.com'
MARK = '<!--ol-jobs-->'
ANCHOR = '<h2>Related guides</h2>'
OLD_BLOCK = re.compile(re.escape(MARK) + r'<h2 id="jobs">.*?</div>(?=' + re.escape(ANCHOR) + ')', re.S)

# The rank + ship pages that exist in the app (option set "Rank vessel page"): (rank slug, ship slug).
# Keep this list the same as the option set: a page that is listed here but not in the app shows the jobs hub instead.
SHIPS = {'oil-tanker': 'oil tankers', 'chemical-tanker': 'chemical tankers', 'product-tanker': 'product tankers',
         'lpg-tanker': 'LPG tankers', 'lng-tanker': 'LNG tankers', 'bulk-carrier': 'bulk carriers',
         'container-ship': 'container ships', 'general-cargo-ship': 'general cargo ships',
         'car-carrier': 'car carriers (PCC/PCTC)', 'offshore-support-vessel': 'offshore support vessels (OSV)',
         'ahts-vessel': 'AHTS vessels'}
RANKS = {'master': 'Master', 'chief-officer': 'Chief Officer', '2nd-officer': '2nd Officer', '3rd-officer': '3rd Officer',
         'junior-officer': 'Junior Officer', 'chief-engineer': 'Chief Engineer', '2nd-engineer': '2nd Engineer',
         '3rd-engineer': '3rd Engineer', '4th-engineer': '4th Engineer', 'junior-engineer': 'Junior Engineer',
         'eto': 'ETO', 'pumpman': 'Pumpman', 'bosun': 'Bosun', 'able-seaman': 'Able Seaman (AB)',
         'ordinary-seaman': 'Ordinary Seaman (OS)', 'fitter': 'Fitter', 'oiler': 'Oiler', 'wiper': 'Wiper',
         'chief-cook': 'Chief Cook'}
COMBOS = [
    ('master', 'oil-tanker'), ('master', 'chemical-tanker'), ('master', 'product-tanker'), ('master', 'lpg-tanker'),
    ('master', 'lng-tanker'), ('master', 'bulk-carrier'), ('master', 'container-ship'), ('master', 'general-cargo-ship'),
    ('master', 'offshore-support-vessel'), ('master', 'ahts-vessel'),
    ('chief-officer', 'oil-tanker'), ('chief-officer', 'chemical-tanker'), ('chief-officer', 'product-tanker'), ('chief-officer', 'lpg-tanker'),
    ('chief-officer', 'lng-tanker'), ('chief-officer', 'bulk-carrier'), ('chief-officer', 'container-ship'), ('chief-officer', 'general-cargo-ship'),
    ('chief-officer', 'offshore-support-vessel'), ('chief-officer', 'ahts-vessel'),
    ('2nd-officer', 'oil-tanker'), ('2nd-officer', 'chemical-tanker'), ('2nd-officer', 'product-tanker'), ('2nd-officer', 'lpg-tanker'),
    ('2nd-officer', 'lng-tanker'), ('2nd-officer', 'bulk-carrier'), ('2nd-officer', 'container-ship'), ('2nd-officer', 'offshore-support-vessel'),
    ('2nd-officer', 'ahts-vessel'),
    ('3rd-officer', 'oil-tanker'), ('3rd-officer', 'chemical-tanker'), ('3rd-officer', 'product-tanker'), ('3rd-officer', 'lpg-tanker'),
    ('3rd-officer', 'lng-tanker'), ('3rd-officer', 'bulk-carrier'), ('3rd-officer', 'container-ship'), ('3rd-officer', 'general-cargo-ship'),
    ('junior-officer', 'chemical-tanker'),
    ('chief-engineer', 'oil-tanker'), ('chief-engineer', 'chemical-tanker'), ('chief-engineer', 'product-tanker'), ('chief-engineer', 'lpg-tanker'),
    ('chief-engineer', 'lng-tanker'), ('chief-engineer', 'bulk-carrier'), ('chief-engineer', 'container-ship'), ('chief-engineer', 'general-cargo-ship'),
    ('chief-engineer', 'offshore-support-vessel'), ('chief-engineer', 'ahts-vessel'),
    ('2nd-engineer', 'oil-tanker'), ('2nd-engineer', 'chemical-tanker'), ('2nd-engineer', 'product-tanker'), ('2nd-engineer', 'lpg-tanker'),
    ('2nd-engineer', 'lng-tanker'), ('2nd-engineer', 'bulk-carrier'), ('2nd-engineer', 'container-ship'), ('2nd-engineer', 'general-cargo-ship'),
    ('2nd-engineer', 'offshore-support-vessel'), ('2nd-engineer', 'ahts-vessel'),
    ('3rd-engineer', 'oil-tanker'), ('3rd-engineer', 'chemical-tanker'), ('3rd-engineer', 'product-tanker'), ('3rd-engineer', 'lpg-tanker'),
    ('3rd-engineer', 'lng-tanker'), ('3rd-engineer', 'bulk-carrier'), ('3rd-engineer', 'container-ship'), ('3rd-engineer', 'general-cargo-ship'),
    ('3rd-engineer', 'car-carrier'),
    ('4th-engineer', 'oil-tanker'), ('4th-engineer', 'chemical-tanker'), ('4th-engineer', 'product-tanker'), ('4th-engineer', 'lpg-tanker'),
    ('4th-engineer', 'lng-tanker'), ('4th-engineer', 'bulk-carrier'), ('4th-engineer', 'container-ship'),
    ('junior-engineer', 'bulk-carrier'), ('junior-engineer', 'container-ship'),
    ('eto', 'oil-tanker'), ('eto', 'chemical-tanker'), ('eto', 'lpg-tanker'), ('eto', 'lng-tanker'),
    ('eto', 'bulk-carrier'), ('eto', 'container-ship'), ('eto', 'general-cargo-ship'), ('eto', 'offshore-support-vessel'),
    ('eto', 'ahts-vessel'),
    ('pumpman', 'oil-tanker'), ('pumpman', 'chemical-tanker'),
    ('bosun', 'oil-tanker'), ('bosun', 'chemical-tanker'), ('bosun', 'bulk-carrier'), ('bosun', 'container-ship'),
    ('able-seaman', 'oil-tanker'), ('able-seaman', 'chemical-tanker'), ('able-seaman', 'lpg-tanker'), ('able-seaman', 'bulk-carrier'),
    ('able-seaman', 'container-ship'), ('able-seaman', 'offshore-support-vessel'), ('able-seaman', 'ahts-vessel'),
    ('ordinary-seaman', 'oil-tanker'), ('ordinary-seaman', 'bulk-carrier'), ('ordinary-seaman', 'container-ship'),
    ('fitter', 'oil-tanker'), ('fitter', 'chemical-tanker'), ('fitter', 'lpg-tanker'), ('fitter', 'bulk-carrier'),
    ('oiler', 'oil-tanker'), ('oiler', 'chemical-tanker'), ('oiler', 'product-tanker'), ('oiler', 'lpg-tanker'),
    ('oiler', 'bulk-carrier'), ('oiler', 'container-ship'), ('oiler', 'general-cargo-ship'), ('oiler', 'ahts-vessel'),
    ('wiper', 'oil-tanker'),
    ('chief-cook', 'oil-tanker'), ('chief-cook', 'chemical-tanker'), ('chief-cook', 'lpg-tanker'), ('chief-cook', 'lng-tanker'),
    ('chief-cook', 'bulk-carrier'), ('chief-cook', 'container-ship'),
]

# Rank pages on /jobs_portal_main/ that go in the sitemap (ranks with open jobs).
RANK_PAGES = ['master', 'chief-officer', '2nd-officer', '3rd-officer', '4th-officer', 'deck-cadet', 'chief-engineer',
              '2nd-engineer', '3rd-engineer', '4th-engineer', 'engine-cadet', 'electro-technical-officer-eto', 'pumpman',
              'bosun', 'able-seaman-ab', 'ordinary-seaman-os', 'motorman', 'oiler', 'wiper', 'crane-operator',
              'chief-cook', '2nd-cook', 'messman', 'fitter', 'welder', 'rigger', 'trainee', 'assistant-electrician',
              'junior-engineer', 'junior-officer', 'gas-engineer', 'marine-superintendent', 'technical-superintendent',
              'electrical-cadet']

# rank guide folder -> (name shown, rank jobs page slug on /jobs_portal_main/, rank slug used in rank + ship pages)
RANK_GUIDES = {
    'master': ('Master', 'master', 'master'),
    'chief-officer': ('Chief Officer', 'chief-officer', 'chief-officer'),
    '2nd-officer': ('2nd Officer', '2nd-officer', '2nd-officer'),
    '3rd-officer': ('3rd Officer', '3rd-officer', '3rd-officer'),
    '4th-officer': ('4th Officer', '4th-officer', None),
    'deck-cadet': ('Deck Cadet', 'deck-cadet', None),
    'chief-engineer': ('Chief Engineer', 'chief-engineer', 'chief-engineer'),
    '2nd-engineer': ('2nd Engineer', '2nd-engineer', '2nd-engineer'),
    '3rd-engineer': ('3rd Engineer', '3rd-engineer', '3rd-engineer'),
    '4th-engineer': ('4th Engineer', '4th-engineer', '4th-engineer'),
    'engine-cadet': ('Engine Cadet', 'engine-cadet', None),
    'electrical-officer-eto': ('ETO', 'electro-technical-officer-eto', 'eto'),
    'pumpman': ('Pumpman', 'pumpman', 'pumpman'),
    'bosun': ('Bosun', 'bosun', 'bosun'),
    'able-seaman-ab': ('Able Seaman (AB)', 'able-seaman-ab', 'able-seaman'),
    'ordinary-seaman-os': ('Ordinary Seaman (OS)', 'ordinary-seaman-os', 'ordinary-seaman'),
    'motorman': ('Motorman', 'motorman', None),
    'oiler': ('Oiler', 'oiler', 'oiler'),
    'wiper': ('Wiper', 'wiper', 'wiper'),
    'crane-operator': ('Crane Operator', 'crane-operator', None),
    'cook': ('Chief Cook', 'chief-cook', 'chief-cook'),
    'messman': ('Messman', 'messman', None),
    'fitter': ('Fitter', 'fitter', 'fitter'),
    'welder': ('Welder', 'welder', None),
    'rigger': ('Rigger', 'rigger', None),
    'trainee': ('Trainee', 'trainee', None),
    'assistant-engineer': (None, None, None),
    'steward': (None, None, None),
}
# ship guide folder (after "working-on-a-") -> ship slug used in rank + ship pages, where the two differ
SHIP_GUIDES = {'general-cargo': 'general-cargo-ship', 'offshore-support-vessel-osv': 'offshore-support-vessel',
               'anchor-handling-tug-supply-ahts': 'ahts-vessel', 'pcc-and-pctc-car-carrier': 'car-carrier'}
GENERIC = [(APP + '/seafarer-jobs', 'Seafarer jobs by rank and ship type'), (APP + '/jobs_portal_main', 'All open seafarer jobs')]


def block(links):
    a = ''.join('<a href="%s">%s</a>' % (u, html.escape(t)) for u, t in links)
    return MARK + '<h2 id="jobs">Open jobs on Ocean Link</h2><div class="rel">' + a + '</div>'


def patch(path, links):
    s = open(path, encoding='utf-8').read()
    new = block(links)
    if MARK in s:
        out = OLD_BLOCK.sub(lambda m: new, s, count=1)
    elif ANCHOR in s:
        out = s.replace(ANCHOR, new + ANCHOR, 1)
    else:
        return 0
    if out == s:
        return 0
    open(path, 'w', encoding='utf-8').write(out)
    return 1


def main():
    n = 0
    for folder in sorted(os.listdir(os.path.join(ROOT, 'guides', 'ranks'))):
        key = folder.replace('-on-a-merchant-ship', '')
        if key not in RANK_GUIDES:
            continue
        name, portal, combo = RANK_GUIDES[key]
        links = []
        if portal:
            links.append(('%s/jobs_portal_main/%s' % (APP, portal), 'All open %s jobs' % name))
        if combo:
            links += [('%s/seafarer-jobs/%s-%s' % (APP, r, v), '%s jobs on %s' % (RANKS[r], SHIPS[v])) for r, v in COMBOS if r == combo]
        links += GENERIC if not combo else GENERIC[:1]
        n += patch(os.path.join(ROOT, 'guides', 'ranks', folder, 'index.html'), links)
    for folder in sorted(os.listdir(os.path.join(ROOT, 'guides', 'vessels'))):
        p = os.path.join(ROOT, 'guides', 'vessels', folder, 'index.html')
        if not os.path.isfile(p):
            continue
        ship = folder.replace('working-on-a-', '')
        ship = SHIP_GUIDES.get(ship, ship)
        links = [('%s/seafarer-jobs/%s-%s' % (APP, r, v), '%s jobs on %s' % (RANKS[r], SHIPS[v])) for r, v in COMBOS if v == ship]
        links += GENERIC if not links else GENERIC[:1]
        n += patch(p, links)
    urls = [APP + '/seafarer-jobs'] + ['%s/jobs_portal_main/%s' % (APP, r) for r in RANK_PAGES]
    urls += ['%s/seafarer-jobs/%s-%s' % (APP, r, v) for r, v in COMBOS]
    today = datetime.date.today().isoformat()
    sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    sm += ''.join('  <url><loc>%s</loc><lastmod>%s</lastmod></url>\n' % (u, today) for u in urls) + '</urlset>\n'
    open(os.path.join(ROOT, 'sitemap-jobs.xml'), 'w', encoding='utf-8').write(sm)
    print('guides changed:', n, '| sitemap urls:', len(urls))


if __name__ == '__main__':
    main()
