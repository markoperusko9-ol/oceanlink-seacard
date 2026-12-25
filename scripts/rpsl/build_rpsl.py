#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds /rpsl-company-list/: every company on India's official RPSL register, by city, with who is hiring today.

  python3 scripts/rpsl/build_rpsl.py                      read the register and the live vacancies, rebuild the page
  python3 scripts/rpsl/build_rpsl.py --register FILE      use a saved copy of the register page (for testing)
  python3 scripts/rpsl/build_rpsl.py --jobs FILE          use a saved download of the vacancies (for testing)
  python3 scripts/rpsl/build_rpsl.py --date 2026-12-25    use this as today's date (for testing)

Run every day by .github/workflows/rpsl-list.yml.
The register is the government's own list (dgma.gov.in). If it cannot be read, or looks short or broken, the last good
copy (register.json) is used and the page keeps showing the date of that copy. Phone numbers, email addresses and
street addresses in the register are not saved and not shown.
agencies.json links a licence number to the company's page on oceanlinkai.com (key = a one-way code of its record there).
"""
import csv, datetime, hashlib, html, json, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'app'))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'jobs'))
import build as A            # noqa: E402  page furniture shared with the /app/ pages
import build_report as R     # noqa: E402  download of the vacancies, rank names, dates
import content as C          # noqa: E402

REGISTER = 'https://dgma.gov.in/ari/rpsl'
REGISTER_PAGE = 'https://dgma.gov.in/crew-division/list-of-valid-invalid-temporarily-suspended-rpsl'
RULES = ('https://dgma.gov.in/download/1789536208_6aaa27d047843_ms-recruitment-and-placement-of-seafarers-rules-2026-'
         'notified-on-020926-1.pdf')
RPSL_PAGE = 'https://dgma.gov.in/crew-division/crew-rpsl'
APP = 'https://oceanlinkai.com'
PATH = '/rpsl-company-list/'
OUT = os.path.join(ROOT, 'rpsl-company-list')
URL = A.SITE + PATH
FIRST = '2026-12-25'
MIN_ACTIVE, MIN_ROWS = 400, 800          # fewer than this means the register page changed or broke
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36')
COLUMNS = ['Sr.No', 'name', 'rpslNo', 'issuePlace', 'issueDate', 'expiryDate', 'address', 'district', 'city', 'state']
NAVI = re.compile(r'\b(navi ?mumbai|new mumbai|belapur|vashi|kh?a[r]?ghar|panvel|nerul|sanpada|airoli|ghansoli|sea ?woods?|ulwe|'
                  r'kopar ?khairane|turbhe|mahape|rabale|juinagar|kamothe|kalamboli)\b', re.I)
AREAS = [
    ('mumbai', 'Mumbai'),
    ('belapur', 'CBD Belapur, Navi Mumbai'),
    ('navi', 'Navi Mumbai: Vashi, Kharghar, Nerul, Panvel and nearby'),
    ('thane', 'Thane, Mira Road, Vasai and Virar'),
    ('chennai', 'Chennai and Tamil Nadu'),
    ('kolkata', 'Kolkata'),
    ('delhi', 'Delhi, Noida and Gurugram'),
    ('kerala', 'Kochi, Kerala and Lakshadweep'),
    ('goa', 'Goa'),
    ('other', 'Other cities in India'),
]

CSS = R.CSS + """
.find{position:sticky;top:67px;z-index:4;background:#050609;padding:10px 0;margin:26px 0 0;border-bottom:1px solid #FFFFFF0F;display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px}.lists h2{scroll-margin-top:190px}
.find input{flex:1 1 280px;min-width:0;background:#0F1217;color:#F2F4F7;border:1px solid #FFFFFF24;border-radius:10px;padding:13px 14px;font:400 16px/1.4 Inter,system-ui,sans-serif}
.find input::placeholder{color:#8B93A0}.find input:focus{outline:0;border-color:#00E5FF}
.find label{display:inline-flex;align-items:center;gap:8px;font-size:15px;color:#D5D9E0;cursor:pointer}.find label input{flex:none;width:18px;height:18px;accent-color:#00E5FF;padding:0}
.find .n{font-size:14px;color:#8B93A0}.find .bad{font-size:14px;color:#F5A524;margin-left:-10px}.find .n:empty,.find .bad:empty{display:none}
.rl td small{display:block;font-size:13px;font-weight:400;color:#8B93A0;margin-top:2px}.rl td:nth-child(2),.rl th:nth-child(2){white-space:nowrap}
.rl td.j,.rl th.j{text-align:right;white-space:nowrap}.rl .w{color:#F5A524}
.jump{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 0}.jump a{border:1px solid #FFFFFF14;background:#0F1217;border-radius:8px;padding:7px 11px;font-size:14px;color:#D5D9E0}
.off{columns:2;column-gap:28px;font-size:14px;list-style:none;padding:0}.off li{break-inside:avoid;margin:0;padding:6px 0;border-bottom:1px solid #FFFFFF0A;color:#8B93A0}.off b{display:block;font-weight:500;color:#D5D9E0}
.nv{list-style:none;padding:0}.nv li{margin:0;padding:9px 0;border-bottom:1px solid #FFFFFF14}.nv small{display:block;color:#8B93A0;font-size:14px}
[hidden]{display:none!important}
@media(max-width:700px){.off{columns:1}.rl{font-size:14px}.rl th,.rl td{padding:9px 5px}}"""

JS = """<script>
(function(){
  var q=document.getElementById('q'),h=document.getElementById('h'),n=document.getElementById('n');
  var all=function(x){return [].slice.call(document.querySelectorAll(x))};
  var rows=all('tr[data-k]'),old=all('li[data-k]'),parts=all('section[data-a]'),boxes=all('details[data-o]');
  function run(){
    var w=q.value.toLowerCase().replace(/[^a-z0-9 ]/g,' ').split(' ').filter(Boolean),c=0,o=0,on=w.length||h.checked;
    var hit=function(r){var k=r.getAttribute('data-k');return w.every(function(x){return k.indexOf(x)>-1})};
    rows.forEach(function(r){
      var ok=!(on&&r.hasAttribute('data-t'))&&(!h.checked||r.getAttribute('data-j')!=='0')&&hit(r);
      r.hidden=!ok;if(ok)c++;
    });
    old.forEach(function(r){var ok=hit(r);r.hidden=!ok;if(ok)o++});
    parts.forEach(function(s){s.hidden=!s.querySelector('tr[data-k]:not([hidden])')});
    boxes.forEach(function(d){d.open=!!(w.length&&d.querySelector('li[data-k]:not([hidden])'))});
    n.textContent=!on?'':(c+(h.checked?' hiring':' valid')+(w.length&&!h.checked&&o?', ':''));
    n.nextSibling.textContent=on&&w.length&&!h.checked&&o?o+' not valid':'';
  }
  q.addEventListener('input',run);h.addEventListener('change',run);run();
})();
</script>"""


# ------------------------------------------------------------------ the register
def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/html,*/*', 'Referer': REGISTER_PAGE,
                                                       'X-Requested-With': 'XMLHttpRequest'})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode('utf-8', 'replace')
        except Exception as err:
            print('register: %s, try %d' % (err, i + 1))
            time.sleep(8 * (i + 1))
    return None


def cells(tr):
    return [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', c))).strip() for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', tr, re.S)]


def number(text):
    m = re.search(r'\b(CHN|KOL|MUM|DEL|GOA|KOC)\W*(?:RPSL\W*)?0*(\d{1,6})', re.sub(r'_', '-', (text or '').upper()))
    return '%s-%03d' % (m.group(1), int(m.group(2))) if m else None


def day(text):
    m = re.fullmatch(r'(\d\d)/(\d\d)/(\d{4})', (text or '').strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
    except ValueError:
        return None


def clean_name(text):
    s = re.sub(r'^\s*M\s*/\s*S\.?\s*,?\s*', '', text, flags=re.I).strip(' ,')
    return re.sub(r'\s+([.,)])', r'\1', s).replace('`', "'")


def area(city, address, state):
    c, a, s = (city or '').lower(), (address or '').lower(), (state or '').lower()
    if NAVI.search(c) or ('mumbai' in c or not c) and re.search(r'\b(navi mumbai|cbd belapur|seawoods|nerul|kharghar|panvel)\b', a):
        return 'belapur' if re.search(r'\bbelapur\b', c + ' ' + a) else 'navi'
    if re.search(r'\bthane|mira ?road|vasai|virar|bhayand|kalyan|dombivl|ambernath|badlapur|naigaon', c):
        return 'thane'
    if re.search(r'mumbai|miumbai|borivali|malad|andheri|vikhroli|kandivali|goregaon|mulund|chembur|ghatkopar', c) or not c and 'mumbai' in a:
        return 'mumbai'
    if 'tamil' in s or re.search(r'chennai|madurai|tuticorin|coimbatore', c):
        return 'chennai'
    if 'bengal' in s or 'kolkata' in c:
        return 'kolkata'
    if re.search(r'delhi|noida|gurgaon|gurugram|dwarka|faridabad|ghaziabad', c + ' ' + s):
        return 'delhi'
    if 'kerala' in s or 'lakshadweep' in s:
        return 'kerala'
    if s == 'goa':
        return 'goa'
    return 'other'


def city_name(city, key, state=''):
    c = re.sub(r'\(.*?\)|\d+|\.', ' ', city or '')
    c = re.sub(r'\s+', ' ', c.split(',')[0].replace(' - ', ' ')).strip(' -,').title()
    fix = {'Miumbai': 'Mumbai', 'Navimumbai': 'Navi Mumbai', 'New Mumbai': 'Navi Mumbai', 'Khaghar': 'Kharghar', 'Cbd Belapur': 'CBD Belapur',
           'Belapur': 'CBD Belapur', 'Gurgaon': 'Gurugram', 'Cochin': 'Kochi', 'Panjim': 'Panaji', 'Dehrdun': 'Dehradun', 'Dehradun City': 'Dehradun',
           'Panvel City': 'Panvel', 'Nerul East': 'Nerul', 'Mira Road East': 'Mira Road', 'Bangalore': 'Bengaluru', 'Vasco Da Gama': 'Vasco da Gama',
           'North West Delhi': 'Delhi', 'Dwarka': 'New Delhi', 'Gomti Nagar': 'Lucknow', 'Jhotwara': 'Jaipur', 'Kaloor': 'Kochi',
           'Naigaon West': 'Vasai', 'Borivali': 'Mumbai', 'Malad': 'Mumbai', 'Vikhroli': 'Mumbai'}
    c = fix.get(c, c)
    if key == 'belapur':
        return 'CBD Belapur'
    if key == 'navi' and c in ('', 'Mumbai'):
        return 'Navi Mumbai'
    return c or ('Mumbai' if key == 'mumbai' else (state or 'India').strip(' ,').title())


def parse_register(page):
    """The three tabs of the register page -> {'active': [...], 'inactive': [...], 'suspended': [...]}, or None if it looks wrong."""
    out = {}
    for tab, label in (('active', 'active'), ('link1', 'inactive'), ('link2', 'suspended')):
        i = page.find('id="%s" role="tabpanel"' % tab)
        if i < 0:
            print('register: tab %r is missing' % tab)
            return None
        j = page.find('role="tabpanel"', i + 40)
        rows = [cells(tr) for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', page[i:j if j > 0 else None], re.S)]
        if not rows or rows[0][:10] != COLUMNS:
            print('register: the columns of tab %r changed: %r' % (tab, rows[:1]))
            return None
        out[label] = []
        for r in rows[1:]:
            if len(r) < 10 or not r[1]:
                continue
            key = area(r[8], r[6], r[9])
            out[label].append({'name': clean_name(r[1]), 'no': number(r[2]) or '', 'issued': day(r[4]), 'until': day(r[5]),
                               'area': key, 'city': city_name(r[8], key, r[9])})
    if len(out['active']) < MIN_ACTIVE or sum(len(v) for v in out.values()) < MIN_ROWS:
        print('register looks short: %s' % {k: len(v) for k, v in out.items()})
        return None
    if sum(1 for r in out['active'] if r['no'] and r['until']) < 0.95 * len(out['active']):
        print('register: licence numbers or dates are missing')
        return None
    return out


def register(today, saved_page):
    """Today's register, or the last good copy. Returns {'date': ..., 'active': [...], ...}"""
    path = os.path.join(OUT, 'register.json')
    last = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else None
    page = open(saved_page, encoding='utf-8', errors='replace').read() if saved_page else get(REGISTER)
    new = parse_register(page) if page else None
    if new and last and len(new['active']) < 0.85 * len(last['active']):
        print('register: active companies fell from %d to %d, not trusted' % (len(last['active']), len(new['active'])))
        new = None
    if new:
        return dict({'date': today.isoformat()}, **new)
    if last:
        print('register: using the copy of %s' % last['date'])
        return last
    sys.exit('The register could not be read and there is no earlier copy. Nothing was changed.')


# ------------------------------------------------------------------ the vacancies
def is_open(job, now):
    """The same rule as the job board: not closed, and the joining day has not passed."""
    if job.get('closed') is True or not job.get('rank_required') or not job.get('Join Date'):
        return False
    joins = datetime.datetime.fromisoformat(job['Join Date'].replace('Z', '+00:00'))
    return joins > now - datetime.timedelta(days=1)


def link_new(reg, agencies, fetch=None):
    """A company that joined the register gets its link once its page exists in the app: the page then carries its licence number."""
    fetch, added = fetch or get, []
    for r in reg['active']:
        if r['no'] and r['no'] not in agencies:
            slug = re.sub(r'[^a-z0-9]+', '-', r['name'].lower()).strip('-')
            if lic(r['no']) in (fetch('%s/agency/%s' % (APP, slug)) or ''):
                agencies[r['no']] = {'slug': slug, 'key': ''}
                added.append(r['no'])
    if added:
        with open(os.path.join(HERE, 'agencies.json'), 'w', encoding='utf-8') as f:
            f.write('{\n' + ',\n'.join(' %s: %s' % (json.dumps(k), json.dumps(v)) for k, v in sorted(agencies.items())) + '\n}\n')
        print('new company pages linked: %s' % ', '.join(added))


def finder(agencies):
    """job -> licence key: from the company the vacancy belongs to, else from the licence number in its text"""
    keys = {v['key']: k for k, v in agencies.items() if v['key']}
    return lambda j: keys.get(hashlib.sha256((j.get('agency') or '').encode()).hexdigest()[:16]) or number(R.licence(j) or '')


def hiring(jobs, agencies, now):
    """{licence key: [open vacancies]}"""
    company = finder(agencies)
    out = {}
    for j in jobs:
        if is_open(j, now):
            key = company(j)
            if key:
                out.setdefault(key, []).append(j)
    return out


# ------------------------------------------------------------------ the page
def dmy(iso):
    d = datetime.date.fromisoformat(iso)
    return '%d %s' % (d.day, d.strftime('%b %Y'))


def lic(key):
    return 'RPSL-' + key if key else 'number not shown'


def search_key(r):
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', ' ', ('%s %s %s' % (r['name'], lic(r['no']), r['city'])).lower())).strip()


def plural(x, one, many):
    return '%s %s' % (R.n(x), one if x == 1 else many)


def table(rows, agencies, jobs, today):
    out = ['<div class="tw"><table class="rl"><thead><tr><th>Company</th><th>Valid until</th><th class="j">Open jobs</th></tr></thead><tbody>']
    for r in rows:
        a, k = agencies.get(r['no']), len(jobs.get(r['no'], []))
        link = '%s/agency/%s' % (APP, a['slug']) if a else None
        name = '<a href="%s">%s</a>' % (link, A.e(r['name'])) if link else A.e(r['name'])
        left = (datetime.date.fromisoformat(r['until']) - today).days if r['until'] else None
        until = (dmy(r['until']) if r['until'] else 'not shown') + (' <small class="w">%s</small>' % ('last day today' if left == 0 else 'in %s' % plural(left, 'day', 'days'))
                                                                    if left is not None and 0 <= left <= 45 else '')
        out.append('<tr data-k="%s" data-j="%d"><td>%s<small>%s · %s</small></td><td>%s</td><td class="j">%s</td></tr>'
                   % (A.attr(search_key(r)), k, name, lic(r['no']), A.e(r['city']), until,
                      '<a href="%s">%d</a>' % (link, k) if k and link else (str(k) if k else '–')))
    return ''.join(out) + '</tbody></table></div>'


def build_page(reg, agencies, jobs, today):
    act = sorted(reg['active'], key=lambda r: r['name'].lower())
    n_act, n_off, n_sus = len(act), len(reg['inactive']), len(reg['suspended'])
    hire = [r for r in act if jobs.get(r['no'])]
    n_jobs = sum(len(jobs[r['no']]) for r in hire)
    top = sorted(hire, key=lambda r: (-len(jobs[r['no']]), r['name'].lower()))[:25]
    date, month = R.long_date(reg['date']), R.month_year(today.isoformat())
    groups = [(k, label, [r for r in act if r['area'] == k]) for k, label in AREAS]
    groups = [g for g in groups if g[2]]
    size = {k: len(rows) for k, _, rows in groups}
    recent = sorted([r for r in act if r['issued'] and 0 <= (today - datetime.date.fromisoformat(r['issued'])).days <= 60], key=lambda r: r['issued'], reverse=True)
    lapsed = sorted([r for r in reg['inactive'] if r['until'] and 0 <= (today - datetime.date.fromisoformat(r['until'])).days <= 90], key=lambda r: r['until'], reverse=True)

    title = 'RPSL Company List %s: %s DG Approved, %s Hiring Now' % (month, R.n(n_act), R.n(len(hire)))
    desc = ('All %s shipping companies in India with a valid RPSL licence on the official DGMA register (%s), by city, with licence number and '
            'expiry date. %s of them have open vacancies today.' % (R.n(n_act), date, R.n(len(hire))))
    short = ('On %s, %s companies in India held a valid RPSL licence, the licence a company needs to recruit seafarers. Another %s licences were '
             'inactive and %s were temporarily suspended. %s of the valid companies have open vacancies on Ocean Link today, %s in total.'
             % (date, R.n(n_act), R.n(n_off), R.n(n_sus), R.n(len(hire)), R.n(n_jobs)))

    b = ['<div class="crumbs"><a href="/app/">Ocean Link</a> › RPSL company list</div>',
         '<h1>RPSL company list: DG approved shipping companies in India</h1>',
         '<p class="sub">From the official DGMA register, read on %s · vacancies counted on %s</p>' % (date, R.long_date(today.isoformat())),
         '<div class="card sum"><div class="label">In short</div><p>%s</p></div>' % A.e(short),
         '<div class="stats"><div class="stat"><b>%s</b><span>valid RPSL licences</span></div><div class="stat"><b>%s</b><span>companies hiring now</span></div>'
         '<div class="stat"><b>%s</b><span>inactive licences</span></div><div class="stat"><b>%s</b><span>temporarily suspended</span></div></div>'
         % (R.n(n_act), R.n(len(hire)), R.n(n_off), R.n(n_sus)),
         '<div class="jump"><a href="#hiring">Hiring now</a>%s<a href="#inactive">No longer valid</a><a href="#check">Check a licence</a></div>'
         % ''.join('<a href="#%s">%s (%s)</a>' % (k, A.e(label.split(':')[0].split(',')[0]), R.n(len(rows))) for k, label, rows in groups if k != 'other'),
         '<div class="lists"><div class="find"><input id="q" type="search" placeholder="Search by company, licence number or city" aria-label="Search the list" autocomplete="off">'
         '<label><input id="h" type="checkbox"> Hiring now only</label><span class="n" id="n" role="status"></span><a class="bad" href="#inactive"></a></div>']

    b.append('<section data-a="hiring"><h2 id="hiring">RPSL companies hiring now</h2><p>%s companies with a valid licence have open vacancies on Ocean Link today. '
             'These %d have the most. Open a company to see its vacancies.</p>%s</section>'
             % (R.n(len(hire)), len(top), table(top, agencies, jobs, today).replace('data-k=', 'data-t="1" data-k=')))

    for k, label, rows in groups:
        head = 'RPSL companies in %s' % (label[0].lower() + label[1:] if k == 'other' else label)
        b.append('<section data-a="%s"><h2 id="%s">%s (%s)</h2>%s</section>' % (k, k, A.e(head), R.n(len(rows)), table(rows, agencies, jobs, today)))

    newest = sorted((j for v in jobs.values() for j in v), key=lambda j: (j.get('date_posted') or '', j.get('Created Date') or ''), reverse=True)
    valid = {r['no']: r for r in act}
    company = finder(agencies)
    lines, seen = [], set()
    for j in newest:                                   # one vacancy per company, so the list is not one company's
        key = company(j)
        if key not in valid or key in seen or not j.get('Slug'):
            continue
        seen.add(key)
        lines.append('<li><a href="%s/job/%s">%s%s</a><small>%s · posted %s</small></li>'
                     % (APP, A.attr(j['Slug']), A.e(R.rank_label(j['rank_required'])), A.e(', ' + j['vessel_type'] if j.get('vessel_type') else ''),
                        A.e(valid[key]['name']), dmy((j.get('date_posted') or j['Created Date'])[:10])))
        if len(lines) == 15:
            break
    if lines:
        b.append('<h2 id="vacancies">Latest vacancies from RPSL companies</h2><p>The newest vacancy from each of the companies that posted most recently.</p>'
                 '<ul class="nv">%s</ul><p><a href="%s/jobs_portal_main">All vacancies by rank</a></p>' % (''.join(lines), APP))

    if recent:
        b.append('<h2 id="new">Licences issued or renewed in the last 60 days</h2><ul>%s</ul>'
                 % ''.join('<li>%s, %s, %s: issued %s</li>' % (A.e(r['name']), lic(r['no']), A.e(r['city']), dmy(r['issued'])) for r in recent[:25]))

    b.append('<h2 id="inactive">Licences that are no longer valid</h2><p>The register marks %s licences as inactive and %s as temporarily suspended. A company can be renewing its '
             'licence, so check the <a href="%s">live register</a> before you decide. While a licence is not valid, the company may not recruit seafarers.</p>'
             % (R.n(n_off), R.n(n_sus), REGISTER_PAGE))
    if lapsed:
        b.append('<h3>Expired in the last 90 days</h3><ul>%s</ul>' % ''.join('<li>%s, %s: valid until %s</li>' % (A.e(r['name']), lic(r['no']), dmy(r['until'])) for r in lapsed[:25]))

    def off(rows):
        return '<ul class="off">%s</ul>' % ''.join('<li data-k="%s"><b>%s</b>%s%s</li>' % (A.attr(search_key(r)), A.e(r['name']), lic(r['no']), ', valid until %s' % dmy(r['until']) if r['until'] else '')
                                                    for r in sorted(rows, key=lambda r: r['name'].lower()))
    b.append('<details data-o="1"><summary>Temporarily suspended (%s)</summary>%s</details>' % (R.n(n_sus), off(reg['suspended'])))
    b.append('<details data-o="1"><summary>Inactive (%s)</summary>%s</details>' % (R.n(n_off), off(reg['inactive'])))

    b.append('</div>')
    b.append('<h2 id="check">How to check an RPSL company before you apply</h2><ol class="steps">'
             '<li><strong>Find the licence number in the advert.</strong> The 2026 rules say every advert must show the number, the date of issue and the validity of the licence. No number is a warning sign.</li>'
             '<li><strong>Search that number here,</strong> or on the <a href="%s">official register</a>. The company name must match too, because fake agents copy real numbers.</li>'
             '<li><strong>Look at the expiry date.</strong> A licence runs for up to five years and needs an inspection every year.</li>'
             '<li><strong>Write only to the company\'s own email address.</strong> Be careful with free email addresses and with people who move you to a private chat.</li>'
             '<li><strong>Never pay for the job.</strong> The company declares that it will not charge seafarers any fee for recruitment. You may have to pay for your own medical certificate, CDC or identity document, and passport.</li></ol>'
             '<div class="card"><div class="label">Got a job flyer?</div><p>Upload it to the free <a href="%s/vacancy-check">Ocean Link flyer check</a>. It reads the licence number and the email address and tells you if they match the register.</p></div>'
             % (REGISTER_PAGE, APP))

    t5 = ', '.join('%s (%s)' % (r['name'], R.n(len(jobs[r['no']]))) for r in top[:5])
    navi = size.get('belapur', 0) + size.get('navi', 0)
    faq = [
        ('How many RPSL companies are there in India?',
         'On %s the DGMA register listed %s companies with a valid RPSL licence, %s with an inactive licence and %s that were temporarily suspended.' % (date, R.n(n_act), R.n(n_off), R.n(n_sus))),
        ('What does RPSL mean?',
         'RPSL stands for Recruitment and Placement Service Licence. A company needs it to recruit seafarers in India and place them on ships. It is issued by the Directorate '
         'General of Maritime Administration (DGMA), which used to be called DG Shipping, so seafarers often say "DG approved company". It is valid for up to five years, with an inspection every year.'),
        ('Which RPSL companies are hiring now?',
         '%s companies with a valid licence have open vacancies on Ocean Link today. The most vacancies are at %s.' % (R.n(len(hire)), t5)),
        ('Which RPSL companies are in Mumbai, Belapur and Navi Mumbai?',
         '%s valid companies have their office in Mumbai and %s in Navi Mumbai, of which %s are in CBD Belapur. They are listed by area on this page.' % (R.n(size.get('mumbai', 0)), R.n(navi), R.n(size.get('belapur', 0)))),
        ('Can an RPSL company charge a fee for a ship job?',
         'No. Under the Merchant Shipping (Recruitment and Placement of Seafarers) Rules, 2026, a licensed company declares that it will not charge seafarers any fee for recruitment or for providing employment. '
         'Seafarers may bear the cost of their own medical certificate, CDC or identity document, passport and similar travel documents.'),
        ('How often is this list updated?',
         'Every day. The licences are read from the official DGMA register and the vacancies are counted on Ocean Link. The dates are at the top of the page.'),
    ]
    b.append('<h2 id="questions">Questions and answers</h2>' + A.faq_html(faq))
    b.append('<h2 id="download">Download the list</h2><p class="dl"><a href="rpsl-company-list.pdf">RPSL company list (PDF)</a><a href="rpsl-company-list.csv">RPSL company list (CSV)</a></p>'
             '<p class="note">You may share the files with credit to Ocean Link and a link to this page: %s</p>' % URL)
    b.append('<div class="card cta"><div class="label">Ocean Link · free for seafarers</div><h3>Get new vacancies for your rank</h3><p>Ocean Link lists vacancies from crewing companies in India and shows the licence of each one. '
             'Set your rank and you get an alert when a new one is posted.</p>%s</div>' % A.stores())
    b.append('<h2 id="sources">Sources</h2><ul class="note"><li><a href="%s">DGMA: list of valid, invalid and temporarily suspended RPSL</a></li>'
             '<li><a href="%s">DGMA: about the RPSL licence</a></li><li><a href="%s">Merchant Shipping (Recruitment and Placement of Seafarers) Rules, 2026 (PDF)</a></li>'
             '<li>Vacancies: <a href="%s/jobs_portal_main">Ocean Link job board</a></li></ul><p class="note">Company names are written as on the register. Ocean Link is not a recruitment agency and is not '
             'connected with DGMA. Something wrong? Write to <a href="mailto:%s">%s</a>.</p>' % (REGISTER_PAGE, RPSL_PAGE, RULES, APP, C.EMAIL, C.EMAIL))
    b.append('<div class="related"><h2>Read next</h2><a href="/guides/career/how-to-verify-an-rpsl-agency-before-you-apply/">How to verify an RPSL agency before you apply</a>'
             '<a href="/guides/career/fake-shipping-agents-warning-signs-and-how-to-report-them/">Fake shipping agents: warning signs and how to report them</a>'
             '<a href="/merchant-navy-sponsorship/">Merchant navy sponsorship: dates, marks and fees by company</a>'
             '<a href="/seafarer-jobs-report/">Seafarer jobs in India by rank, ship type and pay</a></div>' + JS)

    graph = [A.org(), A.crumbs_ld([('Ocean Link', '/app/'), ('RPSL company list', PATH)]),
             {'@type': 'Article', 'headline': title, 'description': desc, 'datePublished': FIRST, 'dateModified': today.isoformat(), 'mainEntityOfPage': URL,
              'author': {'@id': A.ORG_ID}, 'publisher': {'@id': A.ORG_ID}, 'image': [A.OG]},
             {'@type': 'Dataset', 'name': 'RPSL company list: shipping companies in India with a valid recruitment licence', 'description': desc, 'url': URL,
              'creator': {'@id': A.ORG_ID}, 'publisher': {'@id': A.ORG_ID}, 'isBasedOn': REGISTER_PAGE, 'isAccessibleForFree': True, 'datePublished': FIRST,
              'dateModified': today.isoformat(), 'spatialCoverage': {'@type': 'Place', 'name': 'India'},
              'keywords': ['RPSL company list', 'DG approved shipping companies', 'RPSL', 'DGMA', 'crewing agencies in India'],
              'distribution': [{'@type': 'DataDownload', 'encodingFormat': 'text/csv', 'contentUrl': URL + 'rpsl-company-list.csv'},
                               {'@type': 'DataDownload', 'encodingFormat': 'application/pdf', 'contentUrl': URL + 'rpsl-company-list.pdf'}]},
             A.faq_ld(faq)]
    return title, desc, graph, ''.join(b), {'valid': n_act, 'inactive': n_off, 'suspended': n_sus, 'hiring': len(hire), 'vacancies': n_jobs, 'areas': size}


def write_page(title, desc, graph, body, today):
    head = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>%s</title><meta name="description" content="%s"><link rel="canonical" href="%s">\n'
            '<meta property="og:title" content="%s"><meta property="og:description" content="%s"><meta property="og:type" content="article">'
            '<meta property="og:url" content="%s"><meta property="og:site_name" content="Ocean Link">\n'
            '<meta property="og:image" content="%s"><meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#050609">\n'
            '<link rel="icon" type="image/svg+xml" href="/press/img/favicon.svg"><link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet"><style>%s\n%s</style>%s</head>\n'
            % (A.e(title), A.attr(desc), URL, A.attr(title), A.attr(desc), URL, A.OG, A.CSS, CSS, A.ld({'@context': 'https://schema.org', '@graph': graph})))
    bar = ('<body>\n<div class="bar"><div class="in"><a class="brand" href="/app/">%s<span>OCEAN <b>LINK</b></span></a>'
           '<a class="btn" href="/get/">Get the app</a></div></div>\n' % A.LOGO)
    foot = ('<footer><a href="/app/">About the Ocean Link app</a> · <a href="%s">RPSL company list</a> · <a href="/merchant-navy-sponsorship/">Cadet sponsorship dates</a> · <a href="/seafarer-jobs-report/">Jobs report</a> · '
            '<a href="/app/for-crewing-agencies/">For crewing agencies</a> · <a href="/guides/">Guides</a> · <a href="/tools/">Tools</a> · '
            '<a href="/press/">Press</a> · <a href="%s">oceanlinkai.com</a> · <a href="mailto:%s">%s</a><br>Updated %s.'
            '<span class="tm">App Store is a service mark of Apple Inc. Google Play and the Google Play logo are trademarks of Google LLC.</span></footer>\n</body></html>\n'
            % (PATH, C.WEB, C.EMAIL, C.EMAIL, R.long_date(today.isoformat())))
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(head + bar + '<main class="wrap">' + body + '</main>\n' + foot)


def write_csv(reg, jobs):
    with open(os.path.join(OUT, 'rpsl-company-list.csv'), 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['company', 'licence_number', 'status', 'issued', 'valid_until', 'city', 'open_vacancies_on_ocean_link', 'register_read_on'])
        for label in ('active', 'suspended', 'inactive'):
            for r in sorted(reg[label], key=lambda r: r['name'].lower()):
                w.writerow([r['name'], lic(r['no']) if r['no'] else '', {'active': 'valid'}.get(label, label), r['issued'] or '', r['until'] or '', r['city'],
                            len(jobs.get(r['no'], [])) if label == 'active' else '', reg['date']])


def write_pdf(reg, today):
    """A printable list of the valid companies. Rebuilt only when a company joins or leaves the list or a date changes."""
    rows = sorted(reg['active'], key=lambda r: r['name'].lower())
    mark = hashlib.sha256(json.dumps([[r['name'], r['no'], r['until'], r['city']] for r in rows]).encode()).hexdigest()[:16]
    pdf, note = os.path.join(OUT, 'rpsl-company-list.pdf'), os.path.join(HERE, 'pdf_mark.txt')
    if os.path.exists(pdf) and os.path.exists(note) and open(note).read().strip() == mark:
        return 'unchanged'
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError:
        return 'skipped (reportlab is not installed)'
    ink, grey, line = colors.HexColor('#111827'), colors.HexColor('#6B7280'), colors.HexColor('#E5E7EB')
    h = ParagraphStyle('h', fontName='Helvetica-Bold', fontSize=18, leading=23, textColor=colors.HexColor('#0B132B'))
    p = ParagraphStyle('p', fontName='Helvetica', fontSize=9.5, leading=14, textColor=grey)
    c = ParagraphStyle('c', fontName='Helvetica', fontSize=8, leading=10.2, textColor=ink)
    date = R.long_date(reg['date'])

    def foot(canvas, doc):
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(grey)
        canvas.drawString(40, 26, 'OCEAN LINK · card.oceanlinkai.com/rpsl-company-list')
        canvas.drawRightString(A4[0] - 40, 26, 'Page %d' % doc.page)
        canvas.linkURL(URL, (40, 20, 300, 38), relative=0)
        canvas.restoreState()

    doc = SimpleDocTemplate(pdf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=44, bottomMargin=48, invariant=1,
                            title='RPSL company list %s' % R.month_year(reg['date']), author='Ocean Link', subject='Shipping companies in India with a valid RPSL licence')
    body = [Paragraph('RPSL company list: DG approved shipping companies in India', h), Spacer(1, 6),
            Paragraph('%s companies with a valid RPSL licence on the official DGMA register, read on %s. The list is updated every day, with the companies that are hiring now, at '
                      '<a href="%s" color="#0E86A6">card.oceanlinkai.com/rpsl-company-list</a>. Check the live register before you apply, and never pay for a job.' % (R.n(len(rows)), date, URL), p), Spacer(1, 12)]
    data = [['No.', 'Company', 'Licence number', 'City', 'Valid until']]
    for i, r in enumerate(rows, 1):
        data.append([str(i), Paragraph(A.e(r['name']), c), lic(r['no']), Paragraph(A.e(r['city']), c), dmy(r['until']) if r['until'] else ''])
    t = Table(data, colWidths=[28, 246, 92, 86, 63], repeatRows=1)
    t.setStyle(TableStyle([('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 8), ('FONT', (0, 1), (-1, -1), 'Helvetica', 8), ('TEXTCOLOR', (0, 0), (-1, -1), ink),
                           ('TEXTCOLOR', (0, 1), (0, -1), grey), ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LINEBELOW', (0, 0), (-1, -1), 0.5, line),
                           ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4), ('LEFTPADDING', (0, 0), (-1, -1), 3), ('RIGHTPADDING', (0, 0), (-1, -1), 3)]))
    doc.build(body + [t], onFirstPage=foot, onLaterPages=foot)
    open(note, 'w').write(mark + '\n')
    return 'rebuilt'


def write_sitemap(date):
    p = os.path.join(ROOT, 'sitemap.xml')
    txt = open(p, encoding='utf-8').read()
    entry = '  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n  </url>\n' % (URL, date)
    block = re.compile(r'  <url>\s*<loc>%s</loc>.*?</url>\n' % re.escape(URL), re.S)
    txt = block.sub(entry, txt) if block.search(txt) else txt.replace('</urlset>', entry + '</urlset>')
    open(p, 'w', encoding='utf-8').write(txt)


def main():
    args = sys.argv[1:]

    def opt(name):
        return args[args.index(name) + 1] if name in args else None
    now = datetime.datetime.now(datetime.timezone.utc)
    if opt('--date'):
        now = datetime.datetime.fromisoformat(opt('--date') + 'T06:00:00+00:00')
    today = now.date()
    os.makedirs(OUT, exist_ok=True)
    reg = register(today, opt('--register'))
    rows = json.load(open(opt('--jobs'), encoding='utf-8')) if opt('--jobs') else R.fetch()
    if sum(1 for j in rows if is_open(j, now)) < 100:
        sys.exit('Only %d open vacancies came back. That looks like a broken download, so nothing was changed.' % sum(1 for j in rows if is_open(j, now)))
    agencies = json.load(open(os.path.join(HERE, 'agencies.json'), encoding='utf-8'))
    if not opt('--register'):
        link_new(reg, agencies)
    jobs = hiring(rows, agencies, now)
    title, desc, graph, body, facts = build_page(reg, agencies, jobs, today)
    write_page(title, desc, graph, body, today)
    write_csv(reg, jobs)
    pdf = write_pdf(reg, today)
    json.dump(reg, open(os.path.join(OUT, 'register.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    json.dump(dict({'date': today.isoformat(), 'register_date': reg['date']}, **facts), open(os.path.join(OUT, 'data.json'), 'w', encoding='utf-8'), indent=1)
    write_sitemap(today.isoformat())
    print('%s | register of %s | %s | pdf %s' % (title, reg['date'], facts, pdf))


if __name__ == '__main__':
    main()
