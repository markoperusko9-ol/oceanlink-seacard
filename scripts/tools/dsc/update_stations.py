"""Refresh the DSC Test Stations data from its sources.
Run from the repo root:  python3 scripts/tools/dsc/update_stations.py
Writes tools/assets/dsc/stations.json and tools/assets/dsc/r12.json. Standard library only, so it also runs
in the monthly GitHub Action.

Sources
- ITU MARS coast-station database (the online form of ITU List IV, updated daily by the ITU from what
  administrations notify): every station with the DSC-WATCH service that transmits on one of the six
  international MF/HF DSC distress and safety frequencies, with its MMSI, the site of each watch, the band
  and the watch hours. https://www.itu.int/mmsapp/coaststation/list
- ITU MARS station notes (the DCn notes an administration attaches to a station's DSC watch).
- IMO GMDSS Master Plan, GMDSS.1/Circ.22 (30 July 2018), Annex 3: the declared range of each MF DSC station
  (scripts/tools/dsc/mf_ranges_circ22.json, extracted once from the circular).
- NOAA SWPC predicted solar cycle: the 12-month smoothed sunspot number R12 used by the reach prediction.

The crawl is polite (one request at a time with a pause) and refuses to overwrite good data with a short or
broken result."""
import html, http.cookiejar, json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
OUT = os.path.join(ROOT, 'tools', 'assets', 'dsc')
BASE = 'https://mmsapp.itu.int/mmsapp/coaststation/list'
NOTES = 'https://www.itu.int/mmsapp/coastnote/download?adm=%s&cga=%s'
NOAA = 'https://services.swpc.noaa.gov/json/solar-cycle/predicted-solar-cycle.json'
FREQS = ['2187.5', '4207.5', '6312', '8414.5', '12577', '16804.5']
BAND = {'2187.5': 'MF', '4207.5': '4', '6312': '6', '8414.5': '8', '12577': '12', '16804.5': '16'}
HDR = ['Call Sign', 'Sel Call', 'MMSI', 'Latitude', 'Longitude', 'Tx Freq', 'Unit', 'Rx Freq.', 'Channel', 'Emission Class',
       'Freq. Band', 'Tx Power', 'Watch Hours', 'Remote Name', 'Num. Note', 'Remarks']
PAUSE = 3.0
FREQ_PAUSE = 20  # extra rest between the six frequency searches; ITU's firewall blocked a faster crawl (403, Dec 2026)
KEEP_DAYS = 60  # if ITU blocks the crawl, keep the last good list this long, then fail loudly
UA = 'Mozilla/5.0 (compatible; OceanLinkSeafarerTools/1.0; +https://card.oceanlinkai.com/tools/)'

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def fetch(url, data=None, tries=4):
    for a in range(tries):
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None, headers={'User-Agent': UA})
            with opener.open(req, timeout=90) as r:
                body = r.read()
            t = body.decode('utf-8', 'replace')
            if 'Azure WAF' in t[:3000]:
                raise IOError('ITU bot check page')
            return body
        except Exception as e:  # noqa: BLE001 - retried, then raised
            if a == tries - 1:
                raise
            time.sleep(10 * (a + 1))


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def form_state(page):
    st = {}
    for m in re.finditer(r'<input[^>]*name="([^"]+)"[^>]*>', page):
        tag, n = m.group(0), m.group(1)
        v = re.search(r'value="([^"]*)"', tag)
        v = html.unescape(v.group(1)) if v else ''
        if 'type="checkbox"' in tag:
            continue
        if n.startswith('Search.') or n in ('Breadcrumb', 'ScrollTopValue'):
            st.setdefault(n, v)
    for m in re.finditer(r'<select[^>]*name="([^"]+)"[^>]*>(.*?)</select>', page, re.S):
        sel = re.search(r'<option[^>]*selected[^>]*value="([^"]*)"|<option[^>]*value="([^"]*)"[^>]*selected', m.group(2))
        st[m.group(1)] = (sel.group(1) or sel.group(2)) if sel else ''
    return st


def list_rows(page):
    tb = re.findall(r'<table.*?</table>', page, re.S)
    out = []
    if tb:
        for r in re.findall(r'<tr.*?</tr>', tb[0], re.S)[1:]:
            vid = re.search(r'name="onview" value="(\d+)"', r)
            c = [clean(x) for x in re.findall(r'<td.*?</td>', r, re.S)]
            if vid and len(c) >= 6:
                out.append(dict(id=vid.group(1), name=c[1], sym=c[2], mmsi=c[3].split(), services=c[4], updated=c[5]))
    return out


def area_names(page):
    sel = re.search(r'name="Search.GeographicalArea.SelectedId"[^>]*>(.*?)</select>', page, re.S)
    names = {}
    for v, t in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', sel.group(1) if sel else ''):
        t = html.unescape(t)
        if ' - ' in t:
            k, n = t.split(' - ', 1)
            names[k.strip()] = re.sub(r'\s*\([^)]*\)', '', n).strip()
    names['G'] = 'United Kingdom'
    names['ARG'] = 'Argentina'
    names['TUR'] = 'Türkiye'
    names['USA'] = 'United States'
    return names


def crawl():
    first = fetch(BASE).decode('utf-8')
    names = area_names(first)
    found = {}
    for f in FREQS:
        page = fetch(BASE).decode('utf-8')
        st = form_state(page)
        st.update({'Search.ServiceType.SelectedId': '2', 'Search.TransmissionFrequency': f,
                   'Search.TransmissionFrequencyUnit.SelectedId': '1', 'viewCommand': 'Search'})
        page = fetch(BASE, st).decode('utf-8')
        for n in range(80):
            rows = list_rows(page)
            for r in rows:
                found.setdefault(r['id'], r)
            nxt = re.search(r'<button[^>]*name="viewCommand" value="NextPage"[^>]*>', page)
            if not rows or not nxt or 'disabled' in nxt.group(0):
                break
            st = form_state(page)
            st['viewCommand'] = 'NextPage'
            time.sleep(PAUSE)
            page = fetch(BASE, st).decode('utf-8')
        print(f, 'kHz: running total', len(found), 'stations', flush=True)
        time.sleep(FREQ_PAUSE)
    base = form_state(page)
    base.pop('viewCommand', None)
    details = {}
    for i, sid in enumerate(found):
        s = dict(base)
        s['onview'] = sid
        details[sid] = fetch(BASE, s).decode('utf-8')
        if i % 25 == 24:
            print('details', i + 1, '/', len(found), flush=True)
        time.sleep(PAUSE)
    return found, details, names


def dms(s):
    m = re.match(r"(\d+)°(\d+)'(\d+)\"([NSEW])", s.replace(' ', ''))
    if not m:
        return None
    v = int(m.group(1)) + int(m.group(2)) / 60 + int(m.group(3)) / 3600
    return round(-v if m.group(4) in 'SW' else v, 4)


def fnum(s):
    s = s.strip()
    return s.rstrip('0').rstrip('.') if '.' in s else s


def parse_detail(t, meta):
    tabs = list(re.finditer(r'<table.*?</table>', t, re.S))
    out = dict(meta, rows=[], notes=[], lat=None, lon=None)
    head = clean(t[:tabs[0].start()]) if tabs else clean(t)
    m = re.search(r'Latitude (\d+) (\d+) (\d+) ([NS]) Longitude (\d+) (\d+) (\d+) ([EW])', head)
    if m:
        g = m.groups()
        la = int(g[0]) + int(g[1]) / 60 + int(g[2]) / 3600
        lo = int(g[4]) + int(g[5]) / 60 + int(g[6]) / 3600
        out['lat'], out['lon'] = round(-la if g[3] == 'S' else la, 4), round(-lo if g[7] == 'W' else lo, 4)
    for i, tm in enumerate(tabs):
        rows = re.findall(r'<tr.*?</tr>', tm.group(0), re.S)
        if not rows or [clean(c) for c in re.findall(r'<t[hd].*?</t[hd]>', rows[0], re.S)] != HDR:
            continue
        seg = clean(t[max(0, tm.start() - 6000):tm.start()])
        nn = re.search(r'Numerical Notes (.*?) Sea Area\(s\)(.*?) Service Remarks', seg) or re.search(r'Numerical Notes (.*?)() Service Remarks', seg)
        if nn:
            out['notes'] = [x for x in nn.group(1).split() if re.match(r'^DC\d+$', x)]
        for r in rows[1:]:
            c = [clean(x) for x in re.findall(r'<td.*?</td>', r, re.S)]
            if len(c) < 16:
                continue
            d = dict(zip(HDR, c))
            if d['Unit'] != 'k':
                continue
            band = BAND.get(fnum(d['Rx Freq.'])) or BAND.get(fnum(d['Tx Freq']))
            if band:
                out['rows'].append(dict(band=band, mmsi=d['MMSI'], lat=dms(d['Latitude']), lon=dms(d['Longitude']), hours=d['Watch Hours'],
                                        site=d['Remote Name'], note=d['Num. Note']))
        break
    return out


def fetch_notes(syms):
    notes = {}
    for c in sorted(syms):
        try:
            pdf = fetch(NOTES % (c, c))
        except Exception as e:  # noqa: BLE001
            print('notes', c, 'failed:', e)
            continue
        time.sleep(PAUSE)
        if not pdf.startswith(b'%PDF'):
            continue
        tmp = os.path.join(OUT, '_notes.pdf')
        open(tmp, 'wb').write(pdf)
        try:
            import subprocess
            txt = subprocess.run(['pdftotext', '-layout', tmp, '-'], capture_output=True, text=True).stdout
        except FileNotFoundError:
            txt = ''
        os.remove(tmp)
        m = re.search(r'DSC[- ]WATCH(.*?)(?:\n\s*MED-\s*ADVICE|\n\s*RCC|\n\s*NAV ?INFO|\Z)', txt, re.S)
        d = {}
        for mm in re.finditer(r'^\s*(DC\d+)\s+(.*?)(?=^\s*DC\d+\s|\Z)', m.group(1) if m else '', re.S | re.M):
            v = re.sub(r'\s+', ' ', mm.group(2)).strip()
            v = re.split(r'\s(?:[A-Z][A-Z\- ]{1,}) - (?:Stations|Coast|VTS|Vessel|Port|Pilot|Rescue|Addresses|Charges)\b', v)[0]
            d[mm.group(1)] = v[:300].strip()
        if d:
            notes[c] = d
    return notes


SMALL = {'of', 'de', 'del', 'la', 'and', 'el', 'do', 'da'}
UPPER = {'MRCC', 'JRCC', 'MRSC', 'RCC', 'CCR', 'HQ', 'HQS', 'PNA', 'CP', 'TIM', 'ECTVM', 'NU', 'XVS', 'XVG', 'XVT', 'VTS', 'UK', 'USA', 'II', 'III', 'NOC', 'SKC', 'SPC'}


def title(s):
    out = []
    for i, w in enumerate(re.split(r'(\s+|-|/|\()', s)):
        if not w or re.match(r'\s+|-|/|\(', w):
            out.append(w)
            continue
        prev = ''.join(out).rstrip()
        if w.upper() in UPPER or re.match(r'^[A-Z0-9]{2,4}\d', w) or re.match(r'^[A-Z]{1,3}\d+$', w) or (prev.endswith('/') and (len(w) <= 3 or re.search(r'\d', w))):
            out.append(w.upper())
        elif w.lower() in SMALL and i:
            out.append(w.lower())
        else:
            out.append(w[:1].upper() + w[1:].lower())
    return ''.join(out)


def km(a, b, c, d):
    r = math.radians
    h = math.sin(r(c - a) / 2) ** 2 + math.cos(r(a)) * math.cos(r(c)) * math.sin(r(d - b) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def build(found, details, names, notes):
    mf = json.load(open(os.path.join(HERE, 'mf_ranges_circ22.json')))
    stations, skipped = [], []
    for sid, meta in found.items():
        p = parse_detail(details[sid], meta)
        coast = [x for x in p['mmsi'] if x.startswith('00')] or p['mmsi']
        sites = {}
        for r in p['rows']:
            la, lo = (r['lat'], r['lon']) if r['lat'] is not None else (p['lat'], p['lon'])
            if la is None:
                continue
            mm = r['mmsi'] or (coast[0] if coast else '')
            if not mm:
                continue
            key = (mm, la, lo)
            s = sites.setdefault(key, {'mmsi': mm, 'lat': la, 'lon': lo, 'site': title(r['site']) if r['site'] else '', 'bands': {}})
            s['bands'][r['band']] = r['hours'] or ''
        if not sites:
            skipped.append(p['name'])
            continue
        out_sites = []
        for s in sites.values():
            rng = None
            if 'MF' in s['bands']:
                cand = [x for x in mf if x['mmsi'] == s['mmsi']]
                near = [x for x in cand if x['lat'] is not None and km(x['lat'], x['lon'], s['lat'], s['lon']) < 30]
                if near:
                    rng = near[0]['range']
                elif cand:
                    rng = max(x['range'] for x in cand)
            out_sites.append([s['mmsi'], s['lat'], s['lon'], s['site'], s['bands']] + ([rng] if rng else []))
        nts = [notes.get(p['sym'], {}).get(n) for n in p['notes']]
        for r in p['rows']:
            for n in (r['note'] or '').split():
                nts.append(notes.get(p['sym'], {}).get(n))
        nts = sorted(set(x for x in nts if x))
        stations.append({'id': int(sid), 'n': title(p['name']), 'c': p['sym'], 'cn': names.get(p['sym'], p['sym']),
                         'u': '-'.join(reversed(p['updated'].split('/'))) if '/' in p['updated'] else p['updated'],
                         's': out_sites, 'nt': nts})
    sup = json.load(open(os.path.join(HERE, 'supplements.json')))
    have = set(x[0] for s in stations for x in s['s'])
    for a in sup['add']:
        if a['s'][0][0] not in have:
            stations.append(a)
    for s in stations:
        for x in s['s']:
            n = sup['notes'].get(x[0])
            if n and n not in s['nt']:
                s['nt'].append(n)
        if any(re.search(p, n, re.I) for p in sup['noTestPatterns'] for n in s['nt']):
            s['x'] = 1   # the station's own notes say it will not acknowledge a test call
    stations.sort(key=lambda s: s['n'])
    return stations, skipped


def r12():
    d = json.loads(fetch(NOAA).decode('utf-8'))
    vals = {x['time-tag']: round(x['predicted_ssn'], 1) for x in d if x.get('predicted_ssn') is not None}
    if len(vals) < 6:
        raise ValueError('NOAA prediction looks empty')
    return {'source': 'NOAA SWPC predicted solar cycle (12-month smoothed sunspot number)', 'url': NOAA,
            'retrieved': datetime.date.today().isoformat(), 'r12': vals}


def main():
    os.makedirs(OUT, exist_ok=True)
    try:
        json.dump(r12(), open(os.path.join(OUT, 'r12.json'), 'w'), separators=(',', ':'))
        print('r12.json updated')
    except Exception as e:  # noqa: BLE001
        print('R12 not updated:', e)
    if '--r12-only' in sys.argv:
        return
    try:
        found, details, names = crawl()
    except (urllib.error.HTTPError, IOError) as e:
        blocked = getattr(e, 'code', None) in (403, 429) or 'bot check' in str(e)
        if not blocked:
            raise
        try:
            last = json.load(open(os.path.join(OUT, 'stations.json')))['retrieved']
            age = (datetime.date.today() - datetime.date.fromisoformat(last)).days
        except Exception:  # noqa: BLE001 - no usable old list
            age = None
        if age is None or age > KEEP_DAYS:
            sys.exit('ITU blocked the crawl (%s) and the station list is %s days old: refresh it by hand.' % (e, age))
        print('::warning::ITU blocked the crawl (%s). Keeping the station list from %s (%d days old); the daily run tries again tomorrow.' % (e, last, age))
        return
    syms = set()
    for sid in found:
        p = parse_detail(details[sid], found[sid])
        if p['notes'] or any(r['note'] for r in p['rows']):
            syms.add(p['sym'])
    notes = fetch_notes(syms)
    stations, skipped = build(found, details, names, notes)
    hf = sum(1 for s in stations if any(b != 'MF' for x in s['s'] for b in x[4]))
    print('stations', len(stations), 'with HF', hf, 'skipped (no position or MMSI):', skipped)
    if len(stations) < 200 or hf < 70:
        sys.exit('Refusing to write: the crawl looks incomplete (%d stations, %d with HF).' % (len(stations), hf))
    data = {'source': 'ITU MARS coast-station database (List IV), DSC-WATCH on 2187.5, 4207.5, 6312, 8414.5, 12577 and 16804.5 kHz',
            'retrieved': datetime.date.today().isoformat(), 'mf_range_source': 'IMO GMDSS Master Plan, GMDSS.1/Circ.22 (2018), Annex 3',
            'stations': stations}
    json.dump(data, open(os.path.join(OUT, 'stations.json'), 'w'), separators=(',', ':'), ensure_ascii=False)
    print('stations.json written')


if __name__ == '__main__':
    main()
