#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds /seafarer-jobs-report/: how many vacancies are open in Ocean Link, by rank, ship type and shown pay.

  python3 scripts/jobs/build_report.py               fetch the live vacancies and rebuild the page
  python3 scripts/jobs/build_report.py --from FILE   rebuild from a saved download (for testing)
  python3 scripts/jobs/build_report.py --date 2026-12-14   use this as the report date (for testing)

Run every week by .github/workflows/jobs-report.yml. The script only counts: no agency name, contact detail or
advert text goes on the page or into the data files. It refuses to publish a short or broken download, so a bad
day leaves last week's page in place and the next run tries again.
"""
import csv, datetime, json, os, re, statistics, sys, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'app'))
import build as A      # noqa: E402  page furniture shared with the /app/ pages
import content as C    # noqa: E402

API = 'https://oceanlinkai.com/api/1.1/obj/jobpost'
PATH = '/seafarer-jobs-report/'
OUT = os.path.join(ROOT, 'seafarer-jobs-report')
URL = A.SITE + PATH
MIN_OPEN = 200           # fewer open vacancies than this means the download is broken
PAY_MIN = 3              # a rank needs this many vacancies showing pay to get a row in the pay table

DECK = ['MASTER', 'CHIEF OFFICER', '2ND OFFICER', '3RD OFFICER', '4TH OFFICER', 'JUNIOR OFFICER']
ENGINE = ['CHIEF ENGINEER', '2ND ENGINEER', '3RD ENGINEER', '4TH ENGINEER', 'ELECTRICAL OFFICER (ETO)', 'JUNIOR ENGINEER',
          'GAS ENGINEER', 'ASSISTANT ENGINEER']
CADETS = ['DECK CADET', 'ENGINE CADET', 'ELECTRICAL CADET', 'TRAINEE']
SHORE = ['MARINE SUPERINTENDENT', 'TECHNICAL SUPERINTENDENT']
DEPTS = ['Deck officers', 'Engineer and electrical officers', 'Ratings and crew', 'Cadets and trainees', 'Shore staff']

TANKERS = ['Oil Tanker', 'Chemical Tanker', 'Product Tanker', 'LPG Tanker', 'LNG Tanker', 'Shuttle Tanker']
DRY = ['Bulk Carrier', 'Container Ship', 'General Cargo', 'PCC / PCTC (Pure Car and Truck Carrier)', 'Ro-Ro (Roll-on/Roll-off)',
       'Reefer Vessel', 'Heavy Lift Vessel', 'Feeder Vessel', 'Livestock Carrier']
PASSENGER = ['Cruise Ship', 'Passenger Ferry', 'Ro-Pax', 'Superyacht / Mega Yacht']
SHIP_GROUPS = ['Tankers', 'Dry cargo ships', 'Offshore and special vessels', 'Passenger ships', 'Ship type not stated']
NOT_STATED = 'Not stated'

CSS = """.sub{color:#8B93A0;font-size:15px;margin:-6px 0 18px}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:22px 0}
.stat{background:#0F1217;border:1px solid #FFFFFF14;border-radius:10px;padding:14px 16px}
.stat b{display:block;font-size:26px;line-height:1.25;font-weight:600;letter-spacing:-.025em;color:#F2F4F7}
.stat span{display:block;font-size:14px;line-height:1.45;color:#8B93A0;margin-top:4px}.stat b.t{font-size:20px;line-height:1.3;padding:4px 0 2px}
td.num,th.num{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}td.dim{color:#8B93A0}
td.bc{width:38%;vertical-align:middle}td.bc i{display:block;height:10px;border-radius:3px;background:#00B0D2;min-width:2px}
tr.top td.bc i{background:#00E5FF}
.mx td.z{color:#4A505A}.mx td,.mx th{text-align:right}.mx td:first-child,.mx th:first-child{text-align:left}
.dl a{display:inline-block;margin:4px 14px 4px 0}
@media(max-width:700px){.stats{grid-template-columns:1fr 1fr}.stat b{font-size:22px}.stat b.t{font-size:18px}td.bc{width:18%}}"""


# ------------------------------------------------------------------ data
def fetch():
    rows, cursor = [], 0
    while True:
        url = '%s?limit=100&cursor=%d' % (API, cursor)
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'oceanlink-jobs-report/1.0 (+%s)' % URL})
                with urllib.request.urlopen(req, timeout=60) as r:
                    resp = json.load(r)['response']
                break
            except Exception as err:  # network trouble: wait and try the same page again
                print('page at %d failed (%s), try %d' % (cursor, err, attempt + 1))
                time.sleep(10 * (attempt + 1))
        else:
            sys.exit('Could not download the vacancies (stopped at record %d). Nothing was changed.' % cursor)
        rows += resp['results']
        if not resp['results'] or resp.get('remaining', 0) <= 0:
            return rows
        cursor += len(resp['results'])


def rank_label(key):
    words = []
    for w in (key or '').split():
        words.append(w if w.startswith('(') else w.lower() if w[0].isdigit() else w.capitalize())
    return ' '.join(words) or NOT_STATED


def dept(key):
    return (DEPTS[0] if key in DECK else DEPTS[1] if key in ENGINE else DEPTS[3] if key in CADETS else DEPTS[4] if key in SHORE else DEPTS[2])


def ship_group(v):
    return (SHIP_GROUPS[4] if not v else SHIP_GROUPS[0] if v in TANKERS else SHIP_GROUPS[1] if v in DRY
            else SHIP_GROUPS[3] if v in PASSENGER else SHIP_GROUPS[2])


def licence(row):
    m = re.search(r'RPSL[:\s-]*(?:RPSL-)?([A-Z]{3}-\d+)', row.get('description') or '')
    return m.group(1) if m else None


def company_key(name):
    n = re.sub(r'[^a-z0-9 ]', '', (name or '').lower())
    return ' '.join(re.sub(r'\b(pvt|private|ltd|limited|llp|india|p)\b', '', n).split())


def ranked(counter):
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))


def count(items):
    out = {}
    for i in items:
        out[i] = out.get(i, 0) + 1
    return out


def analyse(rows, today):
    op = [r for r in rows if not r.get('closed') and r.get('rank_required')]
    if len(op) < MIN_OPEN:
        sys.exit('Only %d open vacancies came back (expected %d or more). Nothing was changed.' % (len(op), MIN_OPEN))

    # agencies: one per licence number; a vacancy without a number is matched to its agency by company name
    by_name = {}
    for r in op:
        if licence(r):
            by_name.setdefault(company_key(r.get('company_name')), licence(r))
    agencies = {licence(r) or by_name.get(company_key(r.get('company_name'))) or 'name:' + company_key(r.get('company_name')) for r in op}

    ranks = ranked(count(r['rank_required'] for r in op))
    ships = ranked(count(r.get('vessel_type') or NOT_STATED for r in op))
    ships = [s for s in ships if s[0] != NOT_STATED] + [s for s in ships if s[0] == NOT_STATED]
    cross = count((r['rank_required'], r.get('vessel_type') or NOT_STATED) for r in op)
    depts = count(dept(r['rank_required']) for r in op)
    groups = count(ship_group(r.get('vessel_type')) for r in op)

    pay, other_currency = {}, 0
    for r in op:
        s = (r.get('salary') or '').strip()
        m = re.fullmatch(r'\$(\d{3,6})', s)
        if m:
            pay.setdefault(r['rank_required'], []).append(int(m.group(1)))
        elif re.search(r'\d', s):
            other_currency += 1
    usd = sum(len(v) for v in pay.values())
    pay_rows = [{'rank': rank_label(k), 'vacancies': len(v), 'low': min(v), 'median': int(round(statistics.median(v))), 'high': max(v)}
                for k, v in pay.items() if len(v) >= PAY_MIN]
    pay_rows.sort(key=lambda p: (-p['median'], p['rank']))

    months = [int(r['contract_duration']) for r in op if isinstance(r.get('contract_duration'), (int, float)) and 0 < r['contract_duration'] <= 24]
    posted = sorted(d for d in ((r.get('date_posted') or '')[:10] for r in op) if re.fullmatch(r'\d{4}-\d\d-\d\d', d))

    def since(days):
        cut = (today - datetime.timedelta(days=days)).isoformat()
        return sum(1 for d in posted if d > cut)

    return {
        'date': today.isoformat(),
        'open_vacancies': len(op),
        'agencies': len(agencies),
        'vacancies_with_licence_number': sum(1 for r in op if licence(r)),
        'by_rank': [{'rank': rank_label(k), 'vacancies': n} for k, n in ranks],
        'by_department': [{'department': d, 'vacancies': depts.get(d, 0)} for d in DEPTS if depts.get(d)],
        'by_ship_type': [{'ship_type': k, 'vacancies': n} for k, n in ships],
        'by_ship_group': [{'group': g, 'vacancies': groups.get(g, 0)} for g in SHIP_GROUPS if groups.get(g)],
        'by_rank_and_ship_type': [{'rank': rank_label(k[0]), 'ship_type': k[1], 'vacancies': n}
                                  for k, n in sorted(cross.items(), key=lambda kv: (-kv[1], kv[0]))],
        'pay': {'vacancies_showing_monthly_usd': usd, 'vacancies_showing_other_currency': other_currency, 'by_rank': pay_rows,
                'ranks_with_fewer_than_%d' % PAY_MIN: sorted(rank_label(k) for k, v in pay.items() if len(v) < PAY_MIN)},
        'contract_months': {'vacancies_stating_length': len(months), 'median': (int(round(statistics.median(months))) if months else None),
                            'by_length': [{'months': m, 'vacancies': n} for m, n in sorted(count(months).items())]},
        'posted': {'earliest': posted[0] if posted else None, 'latest': posted[-1] if posted else None,
                   'last_7_days': since(7), 'last_14_days': since(14), 'last_30_days': since(30)},
    }


# ------------------------------------------------------------------ words
def n(x):
    return '{:,}'.format(x)


def usd(x):
    return '${:,}'.format(x)


def pct(part, whole):
    p = 100.0 * part / whole
    return '<1%' if 0 < p < 0.5 else '%d%%' % round(p)


def long_date(iso):
    d = datetime.date.fromisoformat(iso)
    return '%d %s' % (d.day, d.strftime('%B %Y'))


def month_year(iso):
    return datetime.date.fromisoformat(iso).strftime('%B %Y')


def short_ship(ship):
    return re.sub(r' (Ship|Carrier|Tanker)$', '', ship)


def bar_table(head, rows, total):
    top = max(r[1] for r in rows)
    out = ['<div class="tw"><table><thead><tr><th>%s</th><th class="num">Open vacancies</th><th class="num">Share</th><th></th></tr></thead><tbody>' % A.e(head)]
    for i, (label, v) in enumerate(rows):
        out.append('<tr%s><td>%s</td><td class="num">%s</td><td class="num dim">%s</td><td class="bc"><i style="width:%.1f%%"></i></td></tr>'
                   % (' class="top"' if i == 0 else '', A.e(label), n(v), A.e(pct(v, total)), 100.0 * v / top))
    return ''.join(out) + '</tbody></table></div>'


def build_page(d, history):
    total, date = d['open_vacancies'], long_date(d['date'])
    ranks = [(r['rank'], r['vacancies']) for r in d['by_rank']]
    ships = [(s['ship_type'], s['vacancies']) for s in d['by_ship_type']]
    groups = {g['group']: g['vacancies'] for g in d['by_ship_group']}
    depts = [(x['department'], x['vacancies']) for x in d['by_department']]
    pay, pay_n = d['pay']['by_rank'], d['pay']['vacancies_showing_monthly_usd']
    paid = {p['rank']: p for p in pay}
    r1, r2, r3 = ranks[0], ranks[1], ranks[2]
    named = [s for s in ships if s[0] != NOT_STATED]
    s1, s2, s3 = named[0], named[1], named[2]
    tank = groups.get('Tankers', 0)
    first = history[0]['date']

    title = 'Seafarer Jobs in India by Rank, Ship Type and Pay: %s' % month_year(d['date'])
    desc = ('%s open seafarer vacancies from %s Indian crewing agencies, counted on %s: vacancies by rank and ship type, and the monthly pay '
            'agencies show. Updated every week by Ocean Link.' % (n(total), n(d['agencies']), date))
    short = ('On %s, Ocean Link listed %s open seafarer vacancies from %s Indian crewing agencies and ship managers. %s is the most-wanted rank '
             'with %s vacancies, followed by %s (%s) and %s (%s). The ship type with the most vacancies is %s (%s), and tankers of all kinds '
             'account for %s of the total. %s vacancies (%s) show a monthly wage.'
             % (date, n(total), n(d['agencies']), r1[0], n(r1[1]), r2[0], n(r2[1]), r3[0], n(r3[1]), s1[0], n(s1[1]),
                pct(tank, total), n(pay_n), pct(pay_n, total)))

    def pay_line(rank):
        p = paid[rank]
        return '%s from %s to %s a month, median %s (%s vacancies)' % (rank, usd(p['low']), usd(p['high']), usd(p['median']), n(p['vacancies']))

    senior = [r for r in ('Master', 'Chief Engineer', 'Chief Officer', '2nd Engineer') if r in paid]
    junior = [r for r in ('2nd Officer', '3rd Engineer', '4th Engineer', 'Able Seaman (AB)') if r in paid]
    faq = [
        ('How many seafarer jobs are open in India right now?',
         'On %s, Ocean Link listed %s open vacancies from %s Indian crewing agencies and ship managers. %s of them were posted in the 14 days before that date.'
         % (date, n(total), n(d['agencies']), n(d['posted']['last_14_days']))),
        ('Which seafarer rank has the most vacancies in India?',
         '%s, with %s open vacancies on %s. %s is second with %s and %s third with %s. %s make up %s of all vacancies and %s make up %s.'
         % (r1[0], n(r1[1]), date, r2[0], n(r2[1]), r3[0], n(r3[1]), depts[0][0], pct(depts[0][1], total), depts[1][0].lower(), pct(depts[1][1], total))),
        ('Which ship types have the most seafarer vacancies?',
         '%s has the most, with %s open vacancies on %s, then %s (%s) and %s (%s). Tankers of all kinds together account for %s of the %s vacancies.'
         % (s1[0], n(s1[1]), date, s2[0], n(s2[1]), s3[0], n(s3[1]), pct(tank, total), n(total))),
        ('How many seafarer job adverts show the salary?',
         '%s of the %s open vacancies (%s) showed a monthly wage on %s. The rest gave no figure, a day rate, or wording such as "as per market".'
         % (n(pay_n), n(total), pct(pay_n, total), date)),
    ]
    if senior:
        faq.append(('What pay do Indian crewing agencies show for senior officers?',
                    'In the vacancies that showed a monthly wage on %s: %s. Where an agency gave a range, the lower figure is counted.'
                    % (date, '; '.join(pay_line(r) for r in senior))))
    if junior:
        faq.append(('What pay do agencies show for junior officers and ratings?',
                    'In the vacancies that showed a monthly wage on %s: %s. Where an agency gave a range, the lower figure is counted.'
                    % (date, '; '.join(pay_line(r) for r in junior))))
    faq += [
        ('Where do these numbers come from?',
         'From the job board of Ocean Link, a free career app for seafarers. Every vacancy listed as open on the report date is counted once: '
         'one rank, on one ship type, from one agency. %s of the %s vacancies carry the agency\'s RPSL licence number.'
         % (n(d['vacancies_with_licence_number']), n(total))),
        ('How often is the report updated, and can I quote it?',
         'The counts are refreshed every week and the page shows the date they were taken. You may quote the figures and reuse the data files '
         'with credit to Ocean Link and a link to this page.'),
    ]

    b = ['<div class="crumbs"><a href="/app/">Ocean Link</a> › Seafarer jobs report</div>',
         '<h1>Seafarer jobs in India: vacancies by rank, ship type and pay</h1>',
         '<p class="sub">Ocean Link Jobs Report · counted on %s · refreshed every week</p>' % date,
         '<div class="card sum"><div class="label">In short</div><p>%s</p></div>' % A.e(short),
         '<div class="stats"><div class="stat"><b>%s</b><span>open vacancies</span></div><div class="stat"><b>%s</b><span>agencies hiring</span></div>'
         '<div class="stat"><b class="t">%s</b><span>most-wanted rank, %s vacancies</span></div><div class="stat"><b>%s</b><span>of vacancies show a wage</span></div></div>'
         % (n(total), n(d['agencies']), A.e(r1[0]), n(r1[1]), pct(pay_n, total))]

    prev = history[-2] if len(history) > 1 else None
    if prev:
        diff = total - prev['open_vacancies']
        b.append('<p class="note">Change since %s: %s open vacancies (%s).</p>'
                 % (long_date(prev['date']), ('+' if diff >= 0 else '−') + n(abs(diff)), 'up' if diff > 0 else 'down' if diff < 0 else 'no change'))

    b.append('<h2 id="by-rank">Vacancies by rank</h2><p>%s is the rank agencies are looking for most, with %s open vacancies. %s account for %s of '
             'all vacancies, %s for %s and %s for %s.</p>'
             % (A.e(r1[0]), n(r1[1]), A.e(depts[0][0]), pct(depts[0][1], total), A.e(depts[1][0].lower()), pct(depts[1][1], total),
                A.e(depts[2][0].lower()), pct(depts[2][1], total)))
    b.append(bar_table('Rank', ranks, total))
    b.append(bar_table('Department', depts, total))

    b.append('<h2 id="by-ship-type">Vacancies by ship type</h2><p>The ship type with the most open vacancies is %s (%s), ahead of %s (%s) and %s (%s). Tankers of '
             'all kinds add up to %s vacancies, %s of the total.</p>'
             % (A.e(s1[0]), n(s1[1]), A.e(s2[0]), n(s2[1]), A.e(s3[0]), n(s3[1]), n(tank), pct(tank, total)))
    b.append(bar_table('Ship type', ships, total))
    b.append(bar_table('Group', [(g['group'], g['vacancies']) for g in d['by_ship_group']], total))

    top_r, top_s = [r[0] for r in ranks[:10]], [s[0] for s in named[:7]]
    cell = {(x['rank'], x['ship_type']): x['vacancies'] for x in d['by_rank_and_ship_type']}
    b.append('<h2 id="rank-and-ship-type">Rank and ship type together</h2><p>Open vacancies for the ten most-wanted ranks on the seven most common '
             'ship types. The full table is in the data file below.</p><div class="tw"><table class="mx"><thead><tr><th>Rank</th>%s</tr></thead><tbody>'
             % ''.join('<th>%s</th>' % A.e(short_ship(s)) for s in top_s))
    for r in top_r:
        b.append('<tr><td>%s</td>%s</tr>' % (A.e(r), ''.join('<td%s>%s</td>' % ((' class="z"', '–') if not cell.get((r, s)) else ('', n(cell[(r, s)]))) for s in top_s)))
    b.append('</tbody></table></div><p class="note">Column headings are shortened: %s.</p>'
             % A.e(', '.join('%s is %s' % (short_ship(s), s) for s in top_s if short_ship(s) != s)))

    b.append('<h2 id="pay">Pay, where the vacancy shows it</h2><p>Most vacancies do not show a wage: %s of %s (%s) gave a monthly figure in US dollars. '
             'The table covers only those vacancies, for ranks with at least %d of them. Where an agency gave a range, the lower figure is counted.</p>'
             % (n(pay_n), n(total), pct(pay_n, total), PAY_MIN))
    if pay:
        b.append('<div class="tw"><table><thead><tr><th>Rank</th><th class="num">Vacancies</th><th class="num">Lowest</th>'
                 '<th class="num">Median</th><th class="num">Highest</th></tr></thead><tbody>%s</tbody></table></div>'
                 '<p class="note">US dollars per month, as shown in the vacancy. These are advertised figures from a small number of vacancies, '
                 'not a wage survey: actual pay depends on the ship, the owner and your experience.</p>'
                 % ''.join('<tr><td>%s</td><td class="num">%s</td><td class="num">%s</td><td class="num">%s</td><td class="num">%s</td></tr>'
                           % (A.e(p['rank']), n(p['vacancies']), usd(p['low']), usd(p['median']), usd(p['high'])) for p in pay))

    cm = d['contract_months']
    if cm['vacancies_stating_length']:
        common = max(cm['by_length'], key=lambda x: x['vacancies'])
        b.append('<h2 id="contracts">Contract length</h2><p>%s vacancies state the length of the contract. The most common is %d months (%s vacancies) '
                 'and the median is %d months.</p>' % (n(cm['vacancies_stating_length']), common['months'], n(common['vacancies']), cm['median']))
        b.append('<div class="tw"><table><thead><tr><th>Contract</th><th class="num">Vacancies</th></tr></thead><tbody>%s</tbody></table></div>'
                 % ''.join('<tr><td>%d month%s</td><td class="num">%s</td></tr>' % (x['months'], '' if x['months'] == 1 else 's', n(x['vacancies'])) for x in cm['by_length']))

    if len(history) > 1:
        b.append('<h2 id="history">Week by week</h2><div class="tw"><table><thead><tr><th>Counted on</th><th class="num">Open vacancies</th>'
                 '<th class="num">Agencies</th><th class="num">Showing a wage</th></tr></thead><tbody>%s</tbody></table></div>'
                 % ''.join('<tr><td>%s</td><td class="num">%s</td><td class="num">%s</td><td class="num">%s</td></tr>'
                           % (long_date(h['date']), n(h['open_vacancies']), n(h['agencies']), n(h['vacancies_showing_pay'])) for h in reversed(history[-12:])))

    b.append('<h2 id="method">How the report is made</h2><ul>'
             '<li><strong>What is counted.</strong> Every vacancy listed as open on Ocean Link\'s job board on %s. One vacancy is one rank, on one ship type, from one agency.</li>'
             '<li><strong>Who is hiring.</strong> Crewing agencies and ship managers in India. %s of the %s vacancies carry the agency\'s RPSL number, the licence '
             'India\'s Directorate General of Shipping requires for recruiting seafarers. Agencies are counted once each, by licence number.</li>'
             '<li><strong>When they were posted.</strong> Between %s and %s. %s were posted in the last 14 days.</li>'
             '<li><strong>Pay.</strong> Counted only when the vacancy shows a monthly wage in US dollars. Day rates and wording such as "as per market" are left out.</li>'
             '<li><strong>Limits.</strong> A vacancy can cover more than one berth, and agencies do not always withdraw a vacancy once it is filled, so the counts '
             'show what agencies are advertising, not the exact number of jobs.</li>'
             '<li><strong>Updates.</strong> The counts are taken again every week. The first report was counted on %s.</li></ul>'
             % (date, n(d['vacancies_with_licence_number']), n(total), long_date(d['posted']['earliest']), long_date(d['posted']['latest']),
                n(d['posted']['last_14_days']), long_date(first)))
    b.append('<p>Before you apply anywhere, check the agency\'s licence: <a href="/guides/career/how-to-verify-an-rpsl-agency-before-you-apply/">'
             'How to verify an RPSL agency before you apply</a>.</p>')

    b.append('<h2 id="data">Download the data</h2><p class="dl"><a href="vacancies-by-rank-and-ship-type.csv">Vacancies by rank and ship type (CSV)</a>'
             '<a href="pay-by-rank.csv">Pay by rank (CSV)</a><a href="data.json">Everything on this page (JSON)</a></p>'
             '<p class="note">You may quote the figures and reuse these files with credit to Ocean Link and a link to this page: %s</p>' % URL)

    b.append('<h2 id="questions">Questions and answers</h2>' + A.faq_html(faq))
    b.append('<div class="card cta"><div class="label">Ocean Link · free for seafarers</div><h3>See the vacancies for your rank</h3>'
             '<p>The Ocean Link job board filters these vacancies by rank and ship type, and you apply with one button using your Ocean Link CV.</p>%s</div>' % A.stores())

    graph = [A.org(),
             A.crumbs_ld([('Ocean Link', '/app/'), ('Seafarer jobs report', PATH)]),
             {'@type': 'Article', 'headline': title, 'description': desc, 'datePublished': first, 'dateModified': d['date'], 'mainEntityOfPage': URL,
              'author': {'@id': A.ORG_ID}, 'publisher': {'@id': A.ORG_ID}, 'image': [A.OG]},
             {'@type': 'Dataset', 'name': 'Ocean Link Seafarer Jobs Report: open vacancies in India by rank, ship type and pay',
              'description': desc, 'url': URL, 'creator': {'@id': A.ORG_ID}, 'publisher': {'@id': A.ORG_ID}, 'isAccessibleForFree': True,
              'datePublished': first, 'dateModified': d['date'], 'temporalCoverage': '%s/%s' % (first, d['date']),
              'spatialCoverage': {'@type': 'Place', 'name': 'India'},
              'keywords': ['seafarer jobs', 'crewing agencies', 'India', 'RPSL', 'vacancies by rank', 'ship type', 'seafarer wages'],
              'variableMeasured': ['Open vacancies by rank', 'Open vacancies by ship type', 'Advertised monthly pay in US dollars by rank'],
              'distribution': [{'@type': 'DataDownload', 'encodingFormat': 'text/csv', 'contentUrl': URL + 'vacancies-by-rank-and-ship-type.csv'},
                               {'@type': 'DataDownload', 'encodingFormat': 'text/csv', 'contentUrl': URL + 'pay-by-rank.csv'},
                               {'@type': 'DataDownload', 'encodingFormat': 'application/json', 'contentUrl': URL + 'data.json'}]},
             A.faq_ld(faq)]
    return title, desc, graph, ''.join(b)


def write_page(title, desc, graph, body, date):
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
    foot = ('<footer><a href="/app/">About the Ocean Link app</a> · <a href="/app/best-apps-for-seafarers/">Seafarer apps compared</a> · '
            '<a href="/app/for-crewing-agencies/">For crewing agencies</a> · <a href="/rpsl-company-list/">RPSL company list</a> · <a href="/merchant-navy-sponsorship/">Cadet sponsorship dates</a> · <a href="/seafarer-jobs-report/">Jobs report</a> · <a href="/guides/">Guides</a> · <a href="/tools/">Tools</a> · '
            '<a href="/press/">Press</a> · <a href="%s">oceanlinkai.com</a> · <a href="mailto:%s">%s</a><br>Counted on %s.'
            '<span class="tm">App Store is a service mark of Apple Inc. Google Play and the Google Play logo are trademarks of Google LLC.</span></footer>\n</body></html>\n'
            % (C.WEB, C.EMAIL, C.EMAIL, long_date(date)))
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(head + bar + '<main class="wrap">' + body + '</main>\n' + foot)


def write_sitemap(date):
    p = os.path.join(ROOT, 'sitemap.xml')
    txt = open(p, encoding='utf-8').read()
    entry = '  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>\n  </url>\n' % (URL, date)
    block = re.compile(r'  <url>\s*<loc>%s</loc>.*?</url>\n' % re.escape(URL), re.S)
    txt = block.sub(entry, txt) if block.search(txt) else txt.replace('</urlset>', entry + '</urlset>')
    open(p, 'w', encoding='utf-8').write(txt)


def main():
    args = sys.argv[1:]
    today = datetime.date.fromisoformat(args[args.index('--date') + 1]) if '--date' in args else datetime.datetime.now(datetime.timezone.utc).date()
    rows = json.load(open(args[args.index('--from') + 1], encoding='utf-8')) if '--from' in args else fetch()
    d = analyse(rows, today)

    hist_path = os.path.join(OUT, 'history.json')
    history = json.load(open(hist_path, encoding='utf-8')) if os.path.exists(hist_path) else []
    earlier = [h for h in history if h['date'] < d['date']]
    if earlier and d['open_vacancies'] < 0.5 * earlier[-1]['open_vacancies']:
        sys.exit('Open vacancies fell from %d to %d since the last report. That looks like a broken download, so nothing was changed.'
                 % (earlier[-1]['open_vacancies'], d['open_vacancies']))
    history = earlier + [{'date': d['date'], 'open_vacancies': d['open_vacancies'], 'agencies': d['agencies'],
                          'vacancies_showing_pay': d['pay']['vacancies_showing_monthly_usd'],
                          'by_rank': {r['rank']: r['vacancies'] for r in d['by_rank']},
                          'by_ship_type': {s['ship_type']: s['vacancies'] for s in d['by_ship_type']}}]

    title, desc, graph, body = build_page(d, history)
    write_page(title, desc, graph, body, d['date'])
    d_out = dict(d, source=URL, note='Counts of vacancies open on the Ocean Link job board. Reuse with credit to Ocean Link and a link to the source page.')
    json.dump(d_out, open(os.path.join(OUT, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(history, open(hist_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, 'vacancies-by-rank-and-ship-type.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['counted_on', 'rank', 'ship_type', 'open_vacancies'])
        w.writerows([d['date'], x['rank'], x['ship_type'], x['vacancies']] for x in d['by_rank_and_ship_type'])
    with open(os.path.join(OUT, 'pay-by-rank.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['counted_on', 'rank', 'vacancies_showing_pay', 'lowest_usd_per_month', 'median_usd_per_month', 'highest_usd_per_month'])
        w.writerows([d['date'], p['rank'], p['vacancies'], p['low'], p['median'], p['high']] for p in d['pay']['by_rank'])
    write_sitemap(d['date'])
    print('report for %s: %d open vacancies, %d agencies, %d showing pay' % (d['date'], d['open_vacancies'], d['agencies'], d['pay']['vacancies_showing_monthly_usd']))


if __name__ == '__main__':
    main()
