#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reads the cadet intake dates from the companies' own pages and keeps courses.json right.

  python3 scripts/cadets/read_courses.py                read every page, update courses.json
  python3 scripts/cadets/read_courses.py --dry          show what would change, write nothing
  python3 scripts/cadets/read_courses.py --pages DIR    use saved pages, DIR/<page key>.html (for testing)
  python3 scripts/cadets/read_courses.py --date 2027-03-01   use this as today's date (for testing)

Run every day by .github/workflows/rpsl-list.yml, before build_cadets.py.

Anglo-Eastern and Fleet Management print their dates in a fixed layout, so their rows are rewritten from the page every day.
The other pages are watched: when the words we took the dates from are gone ("has"), a new intake is mentioned ("new") or the
document is a different one ("sha256"), that page is marked "changed" and our page sends readers to the company's own page
instead of showing old dates as if they were current. To clear the mark: read the page, correct its rows and its watch words in
courses.json, and set "changed" back to null.
A page that cannot be opened keeps its rows and the day it was last read. No date is ever guessed.
"""
import datetime, hashlib, html, json, os, re, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, 'courses.json')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36'
AEMA = 'Anglo-Eastern Maritime Academy, Karjat'
IMI = 'International Maritime Institute (IMI), Greater Noida'
FLEET = {'fleet-dns': ('DNS', 'selection at IMI, Greater Noida'), 'fleet-eto': ('ETO', IMI), 'fleet-gp': ('GP rating', IMI), 'fleet-ccmc': ('Catering (CCMC)', IMI)}


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url.replace(' ', '%20'), headers={'User-Agent': UA, 'Accept': '*/*'}), timeout=60) as r:
                return r.read()
        except Exception as err:
            print('%s: %s, try %d' % (url[:80], err, i + 1))
            if i + 1 < tries:
                time.sleep(6 * (i + 1))
    return None


def text(raw):
    p = raw.decode('utf-8', 'replace')
    p = re.sub(r'<!--.*?-->', ' ', p, flags=re.S)
    p = re.sub(r'<(script|style|noscript)\b.*?</\1>', ' ', p, flags=re.S | re.I)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', p))).replace('\u200b', '').strip()


def iso(s, *formats):
    for f in formats:
        try:
            d = datetime.datetime.strptime(s.strip(), f).date()
            return d.isoformat() if '%d' in f else d.strftime('%Y-%m')
        except ValueError:
            pass
    raise ValueError('not a date: %r' % s)


def day_month(s):
    return iso(s, '%d %B %Y', '%d %b %Y')


def month(s):
    return iso(s, '%B %Y', '%b %Y')


def aema(kind, t, today):
    """Every batch in the academy's admission calendar that has not started yet."""
    rows = []
    for no, seats, start, says, last in re.findall(
            r'Course / Batch : %s (\d+) ?/.{1,30}?Duration: .{1,20}?Intake: (\d+) Start Date: (\d{1,2}-[A-Za-z]{3}-\d{4}) '
            r'Application Status: (\w+) Application Last Date : (\d{1,2}-[A-Za-z]{3}-\d{4})' % kind, t):
        r = {'id': 'aema-%s-%s' % (kind.lower(), no), 'page': 'aema-' + kind.lower(), 'kind': kind, 'company': 'Anglo-Eastern', 'institute': AEMA,
             'batch': '%s %s' % (kind, no), 'starts': iso(start, '%d-%b-%Y'), 'apply_by': iso(last, '%d-%b-%Y'), 'says': says.lower(), 'seats': seats}
        if r['says'] not in ('open', 'closed'):
            return None
        if r['starts'] >= today.isoformat():
            rows.append(r)
    return rows if 'Course / Batch :' in t else None


SCREEN = r'(?:closed \(completed in (\w+ \d{4})\)|closes in (\w+ \d{4}))'


def fleet(key, t):
    base = {'page': key, 'company': 'Fleet Management', 'batch': '', 'seats': None}

    def row(id_, kind, institute, start, closed, closes):
        return dict({'id': id_, 'kind': kind, 'institute': institute, 'starts': day_month(start), 'apply_by': month(closed or closes),
                     'says': 'closed' if closed else 'open'}, **base)
    if key == 'fleet-gme':
        rows = []
        for id_, kind, name in (('fleet-gme', 'GME', 'GME'), ('fleet-btech', 'B.Tech', r'B\.Tech Marine')):
            m = re.search(name + r': next course starts \w+day, (\d{1,2} \w+ \d{4})\. Screening ' + SCREEN, t)
            if not m:
                return None
            rows.append(row(id_, kind, 'Fleet Management Training Institute', *m.groups()))
        return rows
    m = re.search(r'Next course starts: \w+day, (\d{1,2} \w+ \d{4}) Screening: ' + SCREEN, t)
    if not m:
        return None
    r = row(key, FLEET[key][0], FLEET[key][1], *m.groups())
    exact = re.search(r'Registration for this batch closed on (\d{1,2})(?:st|nd|rd|th)? (\w+ \d{4})', t)
    if exact and r['says'] == 'closed':
        r['apply_by'] = day_month('%s %s' % exact.groups())
    return [r]


def moved(page, raw, t):
    """What makes a watched page different from the day its dates were written down, or None."""
    if page.get('sha256'):
        return None if hashlib.sha256(raw).hexdigest() == page['sha256'] else 'the document is a different one'
    gone = [w for w in page.get('has', []) if w not in t]
    fresh = [w for w in page.get('new', []) if w in t]
    return ('gone: %s' % ', '.join(gone)) if gone else ('new: %s' % ', '.join(fresh)) if fresh else None


def update(d, today, fetch):
    notes = []
    for key, page in d['pages'].items():
        raw = fetch(key, page['url'])
        if not raw:
            notes.append('%s: could not be read, still showing %s' % (key, page['read']))
            continue
        t = '' if page.get('sha256') else text(raw)
        if key.startswith(('aema-', 'fleet-')):
            try:
                new = aema(key[5:].upper(), t, today) if key.startswith('aema-') else fleet(key, t)
            except ValueError as err:
                print('%s: %s' % (key, err))
                new = None
            if new is None:
                page['changed'] = page['changed'] or today.isoformat()
                notes.append('%s: the layout of the page changed' % key)
                continue
            old = [r for r in d['rows'] if r['page'] == key]
            if [dict(r, says='') for r in old] != [dict(r, says='') for r in new] or [r['says'] for r in old] != [r['says'] for r in new]:
                notes.append('%s: dates updated to %s' % (key, ', '.join('%s %s (%s, last date %s)' % (r['kind'], r['starts'], r['says'], r['apply_by']) for r in new) or 'no coming batch'))
                at = min([i for i, r in enumerate(d['rows']) if r['page'] == key] or [len(d['rows'])])
                rest = [r for r in d['rows'] if r['page'] != key]
                d['rows'] = rest[:at] + new + rest[at:]
            page['changed'] = None
        else:
            why = moved(page, raw, t)
            if why:
                page['changed'] = page['changed'] or today.isoformat()
                notes.append('%s: changed since %s (%s). Read %s and correct courses.json' % (key, page['changed'], why, page['url']))
                continue
        page['read'] = today.isoformat()
    return notes


def dump(d):
    page = ',\n'.join('  %s: %s' % (json.dumps(k), json.dumps(v, ensure_ascii=False)) for k, v in d['pages'].items())
    row = ',\n'.join('  ' + json.dumps(r, ensure_ascii=False) for r in d['rows'])
    return '{\n "pages": {\n%s\n },\n "rows": [\n%s\n ]\n}\n' % (page, row)


def main():
    args = sys.argv[1:]
    today = datetime.date.fromisoformat(args[args.index('--date') + 1]) if '--date' in args else datetime.datetime.now(datetime.timezone.utc).date()
    d = json.load(open(FILE, encoding='utf-8'))
    if '--pages' in args:
        folder = args[args.index('--pages') + 1]

        def fetch(key, url):
            p = os.path.join(folder, key + '.html')
            return open(p, 'rb').read() if os.path.exists(p) else None
    else:
        def fetch(key, url):
            return get(url)
    notes = update(d, today, fetch)
    for n in notes:
        print(('::warning::' if os.environ.get('GITHUB_ACTIONS') and ('changed' in n or 'could not' in n) else '') + 'cadet dates, ' + n)
    print('cadet dates: %d pages read today, %d rows%s' % (sum(1 for p in d['pages'].values() if p['read'] == today.isoformat()), len(d['rows']), '' if notes else ', nothing changed'))
    if '--dry' not in args:
        open(FILE, 'w', encoding='utf-8').write(dump(d))


if __name__ == '__main__':
    main()
