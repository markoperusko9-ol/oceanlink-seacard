#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds /merchant-navy-sponsorship/: cadet intakes backed by a shipping company, with dates, marks, seats and fees.

  python3 scripts/cadets/build_cadets.py                build from courses.json and the live vacancies
  python3 scripts/cadets/build_cadets.py --jobs FILE    use a saved download of the vacancies
  python3 scripts/cadets/build_cadets.py --date 2027-03-01   use this as today's date (for testing)

Dates come from courses.json, which read_courses.py checks against the companies' own pages every day. A last date that has
passed is never shown as open. The marks, fees and seats below were read from the documents linked next to them.
data.json is read by the cadet rank pages on oceanlinkai.com, so those pages change without a deploy.
"""
import datetime, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for folder in ('app', 'jobs', 'rpsl'):
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), folder))
import build as A            # noqa: E402  page furniture shared with the /app/ pages
import build_report as R     # noqa: E402  vacancies, rank names, dates
import build_rpsl as L       # noqa: E402  the job board's "is it open" rule, licence of a vacancy
import content as C          # noqa: E402

APP = 'https://oceanlinkai.com'
PATH = '/merchant-navy-sponsorship/'
OUT = os.path.join(ROOT, 'merchant-navy-sponsorship')
URL = A.SITE + PATH
FIRST = '2026-12-25'
STALE = 7                    # a page we could not open for this many days gets a note
IMU = 'https://www.imu.edu.in/imunew/uploads/files/admissions/2026/Prospectus_2026-27_19032026.pdf'
AEMA = 'https://www.aema.edu.in/'
AEMA_FILES = AEMA + 'wp-content/uploads/2026/06/'
GE = 'https://www.geinstitute.com/uploads/content/'
HIMT = 'https://www.himtcollege.com/'
ORDER = ['DNS', 'GME', 'B.Tech', 'ETO', 'GP rating', 'Catering (CCMC)']
FULL = {'DNS': 'DNS (deck cadet)', 'GME': 'GME (engine, for graduates)', 'B.Tech': 'B.Tech Marine Engineering', 'ETO': 'ETO course (electrical)',
        'GP rating': 'GP rating course', 'Catering (CCMC)': 'Catering course (CCMC)'}

WHO = {'aema': 'Anglo-Eastern', 'fleet': 'Fleet Management', 'sims': 'Samundra (ESM)', 'bsm-dns': 'BSM at HIMT College', 'ge': 'Great Eastern', 'msc': 'MSC'}

# IMU prospectus 2026-27, pages 5 and 6: institutes approved for DNS and their seats (August batch, February batch)
SEATS = [('Anglo-Eastern Maritime Academy, Mumbai', 160, 120), ('International Maritime Institute (IMI), New Delhi', 160, 40), ('Great Eastern Institute of Maritime Studies, Pune', 80, 80),
         ('HIMT College, Chennai', 120, 40), ('Maritime Training Institute (SCI), Mumbai', 120, 40), ('Samundra Institute of Maritime Studies, Mumbai', 120, 40),
         ('Seven Islands Maritime Training Institute, Raigad', 80, 80), ('Tolani Maritime Institute, Pune', 120, 40), ('Training Ship Rahaman, Mumbai', 120, 40),
         ('Yak Education Trust, Navi Mumbai', 120, 0), ('Euro Tech Maritime Academy, Kochi', 40, 0), ('Mangalore Marine College and Technology, Mangalore', 0, 40),
         ('Southern Academy of Maritime Studies, Chennai', 40, 0), ('Sriram Institute of Marine Studies, New Delhi', 40, 0),
         ('Dr. Ambedkar Institute of Technology, Andaman and Nicobar', 30, 0)]

# minimum marks for entry: company, link, marks, age and body
MARKS = {
    'DNS': [
        ('Lowest marks allowed (IMU)', IMU, 'PCM 60% average. English 50% in Class 10 or 12. SC/ST: 5% less in PCM.', 'Up to 25, women up to 27, more for OBC and SC/ST. Eyes 6/6 and 6/9 without glasses.'),
        ('Samundra (ESM)', 'sims', 'PCM 60%, Class 12 total 60%, Physics and Maths 50% each and 60% together. English 50% in Class 10 or 12. Passed at the first attempt.', '17 to 20 after Class 12. Boys: eyes 6/6 and up to 6/9 without glasses, height 157 cm. Girls: glasses allowed within limits, height 152 cm. BMI up to 27.'),
        ('BSM drive at HIMT College', 'bsm-dns', 'PCM above 60%, English above 60% in Class 12. IMU CET rank under 10,000.', 'Up to 21. Eyes 6/6 and 6/9 without glasses.'),
        ('MSC (2026 rules)', 'msc', 'PCM 65%. English 50% in Class 10 or 12.', '17 to 19 after Class 12, up to 22 after a B.Sc.'),
        ('Anglo-Eastern', 'aema-dns', 'PCM 70%, Class 12 total 65%. English 60% in Class 10 or 12.', '17 to 25. Eyes 6/6 without glasses.'),
        ('Fleet Management', 'fleet-dns', 'PCM 70%, English 70%, Class 12 passed in 2026. No open school or distance learning.', 'Up to 20. Eyes 6/6 without glasses. Height 160 cm. BMI up to 25.'),
    ],
    'GME': [
        ('Lowest marks allowed (IMU\'s own course, Mumbai)', IMU, 'Mechanical or naval architecture degree with 50% in the final year. English 50%. SC/ST: 5% less in the degree.', 'Up to 28, women up to 30, more for OBC and SC/ST. Eyes 6/12 each, or 6/9 and 6/18, without glasses.'),
        ('Great Eastern', GE + 'GME-67-December-2026.pdf', 'As the DGMA guidelines. No open backlogs in the degree.', 'Up to 28. Eyes 6/12 each, or 6/9 and 6/18. Height 157 cm, weight 48 kg.'),
        ('BSM drive at HIMT College', HIMT + 'bsm-gme/', 'Mechanical degree above 60%. PCM above 65% or diploma above 60%. English above 65% in Class 12.', 'Up to 25. Eyes 6/12 without glasses.'),
        ('Anglo-Eastern', 'aema-gme', 'Mechanical or naval architecture degree 65%, final year 65%. PCM 65% or diploma 65%. English 50%.', 'Up to 28. Eyes 6/12 each without glasses.'),
        ('Fleet Management', 'fleet-gme', 'Mechanical degree 70% or 7 CGPA. PCM 70%, English 70% in Class 12, passed within the last 5 years.', 'Up to 24. Eyes 6/9 without glasses. Height 160 cm. BMI up to 25.'),
    ],
    'ETO': [
        ('Anglo-Eastern', 'aema-eto', 'Electrical or electronics degree 65%, final year 65%. PCM 65% or diploma 65%. English 50%.', 'Up to 28. Eyes 6/12 each without glasses.'),
        ('Fleet Management', 'fleet-eto', 'Electrical or electronics degree. PCM or diploma 70%, English 70%.', 'Up to 27. Height 157 cm. BMI 17.5 to 25.'),
    ],
}

# what the cadet pays: course, where, amount, note, link
FEES = [
    ('DNS', 'Anglo-Eastern', '₹8,00,000', 'August 2026 batch. Plus ₹25,000 deposit you get back and ₹40,000 to IMU.', AEMA_FILES + 'DNS-34-Fee-Structure.pdf'),
    ('DNS', 'Samundra', '₹7,85,000', 'From January 2027. Girls ₹6,51,800. Plus ₹40,000 to IMU.', 'sims'),
    ('DNS', 'HIMT (BSM drive)', '₹5,51,000', 'January 2027. Plus ₹20,000 deposit you get back and IMU fees.', 'bsm-dns'),
    ('GME', 'Anglo-Eastern', '₹6,85,000', 'September 2026 batch. Plus ₹20,000 deposit you get back.', AEMA_FILES + 'GME-49-Fee-structure.pdf'),
    ('GME', 'Great Eastern', '₹6,40,000', 'Approximate, says the brochure.', GE + 'GME-67-December-2026.pdf'),
    ('ETO', 'Anglo-Eastern', '₹4,10,000', 'September 2026 batch. Plus ₹15,000 deposit you get back.', AEMA_FILES + 'ETO-20-Fee-structure.pdf'),
    ('GP rating', 'Great Eastern', '₹4,86,000', 'January 2027 batch, food and hostel included.', GE + 'GPR-17-Jan-2027.pdf'),
]

CSS = R.CSS + """
.ct td small{display:block;font-size:13px;font-weight:400;color:#8B93A0;margin-top:2px}.ct td.d,.ct th.d{white-space:nowrap}.ct .w{color:#F5A524}
.ct td:first-child{width:46%}.mk td:first-child{width:30%}.ct tr.sec td{background:#0A0C10;color:#8B93A0;font-size:13px;padding:7px 8px}
.jump{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 0}.jump a{border:1px solid #FFFFFF14;background:#0F1217;border-radius:8px;padding:7px 11px;font-size:14px;color:#D5D9E0}
.nv{list-style:none;padding:0}.nv li{margin:0;padding:9px 0;border-bottom:1px solid #FFFFFF14}.nv small{display:block;color:#8B93A0;font-size:14px}
@media(max-width:700px){.ct{font-size:14px}.ct th,.ct td{padding:9px 5px}}"""


# ------------------------------------------------------------------ dates and states
def last_day(s):
    """2027-03-15 is that day, 2027-03 is the last day of March"""
    if len(s) == 10:
        return datetime.date.fromisoformat(s)
    y, m = map(int, s.split('-'))
    return (datetime.date(y + m // 12, m % 12 + 1, 1)) - datetime.timedelta(days=1)


def show(s):
    return L.dmy(s) if len(s) == 10 else R.month_year(s + '-01')


def state(r, today):
    """started, open, ask (the page says open but its last date has passed), later (not open yet) or closed"""
    if last_day(r['starts']) < today:
        return 'started'
    in_time = not r.get('apply_by') or last_day(r['apply_by']) >= today
    if r['says'] == 'open':
        return 'open' if in_time else 'ask'
    return 'later' if r.get('apply_by') and in_time else 'closed'


def starts(r):
    return show(r['starts']) + (' <small>tentative</small>' if r.get('tentative') else '')


def note(page, today):
    if page['changed']:
        return ' <small class="w">Their page changed on %s. Open it for the current date.</small>' % L.dmy(page['changed'])
    if (today - datetime.date.fromisoformat(page['read'])).days > STALE:
        return ' <small class="w">Last read on %s.</small>' % L.dmy(page['read'])
    return ''


def course_rows(rows, pages, today):
    out = []
    for r in rows:
        page = pages[r['page']]
        small = ' · '.join(x for x in (r['batch'], r['institute'], '%s seats' % r['seats'] if r['seats'] else '') if x)
        out.append('<tr><td>%s: %s<small>%s</small><small><a href="%s" rel="noopener">Official page</a></small>%s</td><td class="d">%s</td><td class="d">%s</td></tr>'
                   % (A.e(r['kind']), A.e(r['company']), A.e(small[0].upper() + small[1:]), A.attr(page['url']), note(page, today), (show(r['apply_by']) + (' <small>%s</small>' % A.e(r['by_note']) if r.get('by_note') else '')) if r['apply_by'] else 'not printed', starts(r)))
    return ''.join(out)


def courses(rows, pages, today, head='Apply by'):
    return ('<div class="tw"><table class="ct"><thead><tr><th>Course and company</th><th class="d">%s</th><th class="d">Starts</th></tr></thead><tbody>%s</tbody></table></div>'
            % (head, course_rows(rows, pages, today)))


def names(rows):
    n = list(dict.fromkeys(r['company'] for r in rows))
    return n[0] if len(n) == 1 else ', '.join(n[:-1]) + ' and ' + n[-1] if n else ''


def link(ref, pages):
    return pages[ref]['url'] if ref in pages else ref


def pick_year(rows, today):
    y = [r['starts'][:4] for r in rows] or [str(today.year + (today.month > 9))]
    return max(sorted(set(y)), key=y.count)


# ------------------------------------------------------------------ the page
def build_page(d, jobs, agencies, valid, today, now):
    pages = d['pages']
    rows = [dict(r, state=state(r, today)) for r in d['rows']]
    rows = [r for r in rows if r['state'] != 'started']
    rank = {k: i for i, k in enumerate(ORDER)}
    by_date = sorted(rows, key=lambda r: (last_day(r['apply_by']) if r['apply_by'] else datetime.date.max, r['starts'], rank[r['kind']]))
    op = [r for r in by_date if r['state'] == 'open']
    ask = sorted([r for r in rows if r['state'] == 'ask'], key=lambda r: (rank[r['kind']], r['starts']))
    later = [r for r in by_date if r['state'] == 'later']
    closed = sorted([r for r in rows if r['state'] == 'closed'], key=lambda r: (rank[r['kind']], r['starts'], r['company']))
    year = pick_year(op, today)
    read = R.long_date(max(p['read'] for p in pages.values()))
    dns_done = [r for r in rows if r['kind'] == 'DNS' and r['state'] in ('closed', 'ask')]
    dns_next = [r for r in rows if r['kind'] == 'DNS' and r['starts'] >= '2027-06']
    cet = pages['imu']['changed']

    board = [j for j in jobs if L.is_open(j, now)]
    cadets = sorted([j for j in board if j['rank_required'] in R.CADETS and re.fullmatch(r'[a-z0-9-]+', j.get('Slug') or '')],
                    key=lambda j: (j.get('date_posted') or j['Created Date']), reverse=True)

    title = 'Merchant Navy Sponsorship %s: DNS, GME and ETO Dates' % year
    desc = ('Who is open for %s: company-sponsored DNS, GME, ETO and B.Tech intakes with last dates, seats, minimum marks and fees. Checked on %s.' % (year, read))
    first = ''
    if op:
        first = ' First to close: %s %s, last date %s' % (op[0]['company'], FULL[op[0]['kind']].split(' (')[0], show(op[0]['apply_by']))
        first += ', then %s %s, %s.' % (op[1]['company'], FULL[op[1]['kind']].split(' (')[0], show(op[1]['apply_by'])) if len(op) > 1 else '.'
    short = 'On %s, %s backed by a shipping company %s still open for applications.%s' % (read, L.plural(len(op), 'intake', 'intakes'), 'was' if len(op) == 1 else 'were', first)
    if dns_done:
        short += ' The last date for the January %s DNS has passed at %s.' % (dns_done[0]['starts'][:4], names(dns_done))
    if not dns_next:
        short += ' No company on this page has printed its August 2027 DNS dates yet.'

    b = ['<div class="crumbs"><a href="/app/">Ocean Link</a> › Merchant navy sponsorship</div>',
         '<h1>Merchant navy sponsorship %s: dates, marks and fees by company</h1>' % year,
         '<p class="sub">Read from each company\'s own page on %s</p>' % read,
         '<div class="card sum"><div class="label">In short</div><p>%s</p></div>' % A.e(short),
         '<div class="jump"><a href="#open">Open now</a><a href="#august">DNS August 2027</a><a href="#marks">Minimum marks</a><a href="#fees">Fees</a><a href="#seats">Seats by institute</a>'
         '<a href="#vacancies">Cadet vacancies</a><a href="#fake">Fake offers</a></div>']

    b.append('<h2 id="open">Sponsored courses you can apply for now</h2>')
    b.append('<p>The nearest date comes first. DNS and B.Tech also need an IMU CET rank.</p>' + courses(op, pages, today) if op else '<p>None of the companies on this page takes applications today.</p>')
    fresh = {}
    for key, page in pages.items():
        if page['changed'] and key not in ('imu', 'synergy'):
            fresh.setdefault(WHO.get(key) or WHO[key.split('-')[0]], page)
    if fresh:
        b.append('<div class="card"><div class="label">Just changed</div><p>These companies changed their page after we last read it, so there may be a new batch: %s.</p></div>'
                 % ', '.join('<a href="%s" rel="noopener">%s</a> (%s)' % (A.attr(p['url']), A.e(w), L.dmy(p['changed'])) for w, p in fresh.items()))
    if ask:
        b.append('<h3>Ask the academy first</h3><p>The last date printed for these has passed, but the page still says "Open". Write to the academy before you pay anything.</p>'
                 + courses(ask, pages, today, 'Last date'))
    if later:
        b.append('<h3>Opens later</h3>' + courses(later, pages, today, 'Last date'))
    if closed:
        b.append('<details id="closed"><summary>Closed intakes (%d): %s</summary><p>The same companies select again for their next batch.</p>%s</details>'
                 % (len(closed), A.e(names(closed)), courses(closed, pages, today, 'Closed on')))

    b.append('<h2 id="august">DNS August 2027: what to get ready now</h2>')
    if dns_next:
        b.append('<p>These companies have printed their dates for the next DNS batch.</p>' + courses(sorted(dns_next, key=lambda r: r['starts']), pages, today, 'Last date'))
    b.append('<p>%sAugust is the bigger intake: IMU lists %s DNS seats for August against %s for February. The dates below are from 2026. Use them to plan, not as 2027 dates.</p>'
             % ('' if dns_next else 'No company has printed its August 2027 dates yet. ', R.n(sum(s[1] for s in SEATS)), R.n(sum(s[2] for s in SEATS))))
    b.append('<div class="tw"><table class="ct"><thead><tr><th>Step</th><th>When it was in 2026</th></tr></thead><tbody>'
             '<tr><td>IMU CET registration<small><a href="%s" rel="noopener">IMU prospectus</a></small></td><td>5 February to 24 April, as planned in the prospectus</td></tr>'
             '<tr><td>MSC sponsorship exam<small><a href="%s" rel="noopener">Official page</a></small>%s</td><td>Registration 23 March to 22 April, online exam 27 April to 3 May</td></tr>'
             '<tr><td>IMU CET exam<small><a href="%s" rel="noopener">IMU prospectus</a></small></td><td>24 May</td></tr>'
             '<tr><td>Anglo-Eastern DNS, 160 seats<small><a href="%s" rel="noopener">Official page</a></small></td><td>Last date 15 July, course started 1 August</td></tr></tbody></table></div>'
             % (IMU, A.attr(pages['msc']['url']), note(pages['msc'], today), IMU, A.attr(pages['aema-dns']['url'])))
    b.append('<ul><li><strong>You need a new IMU CET rank for August 2027.</strong> The 2026 rank counts for the August 2026 and February 2027 DNS batches only.</li>'
             '<li><strong>IMU CET 2027:</strong> %s</li>'
             '<li><strong>Samundra</strong> plans 80 DNS seats for August 2027. Its prospectus gives no dates yet.</li>'
             '<li><strong>Synergy</strong> runs its own entrance exam on <a href="%s" rel="noopener">synergyseastar.in</a>. %s</li></ul>'
             % ('IMU published something about it on or before %s. Open <a href="%s" rel="noopener">imu.edu.in</a>.' % (L.dmy(cet), pages['imu']['url']) if cet
                else 'not announced on %s. Watch <a href="%s" rel="noopener">imu.edu.in</a>.' % (R.long_date(pages['imu']['read']), pages['imu']['url']),
                pages['synergy']['url'], 'Its page now mentions 2027: open it for the dates.' if pages['synergy']['changed'] else 'No 2027 date there on %s.' % R.long_date(pages['synergy']['read'])))

    b.append('<h2 id="marks">Minimum marks: which company takes you</h2><p>Sorted from the lowest marks to the highest. PCM means Physics, Chemistry and Maths in Class 12.</p>')
    for kind in ('DNS', 'GME', 'ETO'):
        b.append('<h3 id="marks-%s">%s</h3><div class="tw"><table class="ct mk"><thead><tr><th>Company</th><th>Marks</th><th>Age and body</th></tr></thead><tbody>%s</tbody></table></div>'
                 % (kind.lower(), A.e(FULL[kind]), ''.join('<tr><td><a href="%s" rel="noopener">%s</a>%s</td><td>%s</td><td>%s</td></tr>'
                    % (A.attr(link(u, pages)), A.e(c), note(pages[u], today) if u in pages and pages[u]['changed'] else '', A.e(m), A.e(a)) for c, u, m, a in MARKS[kind])))
    b.append('<p class="note">Read on 25 December 2026. A company can change its rules for the next batch, so open its page before you apply. Colour blindness rules you out at nearly all of them.</p>')

    b.append('<h2 id="fees">What a sponsored course costs</h2><p>Sponsored does not mean free. The company picks you and sends you to its academy. You pay the course fee. '
             'Great Eastern, for example, says its sponsorship letter is what you take to the bank for a loan.</p>')
    b.append('<div class="tw"><table class="ct"><thead><tr><th>Course</th><th class="d">Fee</th><th>Note</th></tr></thead><tbody>%s</tbody></table></div>'
             % ''.join('<tr><td>%s, %s<small><a href="%s" rel="noopener">Official document</a></small></td><td class="d">%s</td><td>%s</td></tr>' % (A.e(k), A.e(w), A.attr(link(u, pages)), f, A.e(n)) for k, w, f, n, u in FEES))
    b.append('<p>Read the bond before you sign. Great Eastern writes that a trainee who is offered a job after the exam must serve on its ships for three years. '
             'Samundra promises every cadet a placement with its parent company, Executive Ship Management (ESM), after the course. IMU also lists a Maritime Training Trust scholarship of ₹1,00,000 for Indian women seafarers.</p>')

    aug, feb = sum(s[1] for s in SEATS), sum(s[2] for s in SEATS)
    b.append('<h2 id="seats">Where the DNS seats are</h2><p>IMU\'s prospectus for 2026-27 lists %d affiliated institutes with %s DNS seats a year: %s in August and %s in February. '
             'It also says that DNS admission at these institutes is <strong>only for candidates sponsored by a ship owning or managing company</strong> who have an IMU CET rank. '
             'IMU also runs DNS at its own campuses in Chennai and Navi Mumbai, with admission by IMU CET rank.</p>' % (len(SEATS), R.n(aug + feb), R.n(aug), R.n(feb)))
    b.append('<div class="tw"><table class="ct"><thead><tr><th>Institute</th><th class="num">August</th><th class="num">February</th></tr></thead><tbody>%s<tr><td>All %d institutes</td><td class="num">%s</td><td class="num">%s</td></tr></tbody></table></div>'
             % (''.join('<tr><td>%s</td><td class="num">%s</td><td class="num">%s</td></tr>' % (A.e(n), x or '–', y or '–') for n, x, y in SEATS), len(SEATS), R.n(aug), R.n(feb)))
    b.append('<p class="note">Source: <a href="%s" rel="noopener">IMU prospectus 2026-27</a>, pages 5 to 7. Samundra\'s own 2027 prospectus splits its 160 seats as 80 and 80.</p>' % IMU)

    b.append('<h2 id="vacancies">Cadet vacancies open today</h2><p><strong>%s of the %s open vacancies on Ocean Link today are for cadets and trainees.</strong> '
             'That is why sponsorship matters. The company gives a sponsored cadet the ship. Everyone else competes for these few.</p>' % (R.n(len(cadets)), R.n(len(board))))
    company = L.finder(agencies)
    lines = []
    for j in cadets:
        key = company(j)
        if key in valid:                                # only companies on the government's register with a valid licence
            lines.append('<li><a href="%s/job/%s">%s%s</a><small>%s · posted %s</small></li>'
                         % (APP, A.attr(j['Slug']), A.e(R.rank_label(j['rank_required'])), A.e(', ' + j['vessel_type'] if j.get('vessel_type') else ''), A.e(valid[key]['name']),
                            L.dmy((j.get('date_posted') or j['Created Date'])[:10])))
    if lines:
        b.append('<ul class="nv">%s</ul>' % ''.join(lines[:20]))
    b.append('<p>All of them: <a href="%s/jobs_portal_main/deck-cadet">deck cadet vacancies</a>, <a href="%s/jobs_portal_main/engine-cadet">engine cadet vacancies</a>.</p>' % (APP, APP))

    b.append('<h2 id="fake">How to spot a fake sponsorship offer</h2><p>Anglo-Eastern, Great Eastern and Samundra all warn about it on the pages linked above: people offer "admission" or a "sponsorship letter" for a large sum, on copied letterheads. '
             'All three say they have not appointed anyone to do this.</p><ol class="steps">'
             '<li><strong>Apply only on the company\'s own website.</strong> Every course on this page links to it.</li>'
             '<li><strong>Selection comes first.</strong> A real sponsor makes you sit a test, an interview and a medical. An offer without any test is a warning sign.</li>'
             '<li><strong>Check the company.</strong> Whoever recruits you in India needs a valid RPSL licence. Look it up in the <a href="/rpsl-company-list/">RPSL company list</a>.</li>'
             '<li><strong>Pay only into the account in the official admission letter,</strong> never to a person or an agent.</li></ol>')

    faq = [
        ('When does the DNS course start in 2027?',
         'The January batch has the same start date almost everywhere: 18 January 2027 at Anglo-Eastern, Fleet Management and Samundra (tentative), and for BSM\'s cadets at HIMT College. The other DNS batch of the year starts in August.'),
        ('Do I need IMU CET for a DNS sponsorship?',
         'Yes. The company\'s selection does not replace it. For the batch that starts in January or February 2027 the IMU CET 2026 rank counts and there is no separate exam. For August 2027 you need a rank from IMU CET 2027.'),
        ('When is IMU CET 2027?',
         ('IMU has published something about IMU CET 2027. Open imu.edu.in for the dates.' if cet else 'IMU had not announced it on %s.' % R.long_date(pages['imu']['read']))
         + ' In 2026 the registration opened on 5 February and closed on 24 April, and the exam was on 24 May.'),
        ('Can I do DNS without a sponsorship?',
         'Not at an affiliated institute: IMU says DNS admission there is open only to candidates sponsored by a ship owning or managing company. IMU\'s own campuses in Chennai and Navi Mumbai admit by IMU CET rank.'),
        ('Which company takes 60% in PCM?',
         'Samundra asks for 60% in PCM and 60% in total. The BSM drive at HIMT College asked for above 60%. MSC asked for 65%. Anglo-Eastern and Fleet Management ask for 70%. The lowest average IMU allows for DNS is 60%.'),
        ('Does the company pay the course fee?',
         'Usually not. The fees printed for DNS are between about ₹5.5 lakh and ₹8 lakh, and the cadet pays them. Ask for the full amount and the bond in writing before you accept.'),
        ('How often is this page checked?', 'Every day. A last date that has passed is never shown as open, and a company page that has changed is marked until we have read it again.'),
    ]
    b.append('<h2 id="questions">Questions and answers</h2>' + A.faq_html(faq))
    b.append('<div class="card cta"><div class="label">Ocean Link · free for seafarers</div><h3>Get told when a cadet vacancy is posted</h3><p>Set your rank to Deck Cadet or Engine Cadet and Ocean Link sends you an alert when a company posts one. '
             'Your certificates and your CV are ready in the same app.</p>%s</div>' % A.stores())
    b.append('<p class="note">Ocean Link is not a recruitment agency, is not connected with the companies on this page and earns nothing when you apply to them. Something wrong or missing? Write to <a href="mailto:%s">%s</a>.</p>' % (C.EMAIL, C.EMAIL))
    g = '/guides/career/'
    b.append('<div class="related"><h2>Read next</h2>'
             '<a href="%scadetship-sponsorship-how-company-sponsored-cadetships-work/">How company-sponsored cadetships work</a>'
             '<a href="%simu-cet-the-entrance-exam-for-merchant-navy-courses/">IMU CET: the entrance exam explained</a>'
             '<a href="%sdns-diploma-in-nautical-science-explained/">DNS explained: eligibility and steps</a>'
             '<a href="%sgme-graduate-marine-engineering-course-explained/">GME explained: for mechanical graduates</a>'
             '<a href="%show-to-get-your-first-ship-as-a-deck-cadet-in-india/">How to get your first ship as a deck cadet</a>'
             '<a href="%smerchant-navy-medical-fitness-test-in-india-dg-approved-doctors/">The medical test and approved doctors</a></div>' % ((g,) * 6))

    graph = [A.org(), A.crumbs_ld([('Ocean Link', '/app/'), ('Merchant navy sponsorship', PATH)]),
             {'@type': 'Article', 'headline': title, 'description': desc, 'datePublished': FIRST, 'dateModified': today.isoformat(), 'mainEntityOfPage': URL,
              'author': {'@id': A.ORG_ID}, 'publisher': {'@id': A.ORG_ID}, 'image': [A.OG]}, A.faq_ld(faq)]

    def brief(r):
        return {'course': r['kind'], 'company': r['company'], 'where': r['institute'], 'starts': show(r['starts']) + (' (tentative)' if r.get('tentative') else ''),
                'by': show(r['apply_by']) if r['apply_by'] else '', 'seats': r['seats'] or '', 'state': r['state'], 'changed': bool(pages[r['page']]['changed']), 'url': pages[r['page']]['url']}
    data = {'date': today.isoformat(), 'read': max(p['read'] for p in pages.values()), 'read_text': read, 'year': year, 'url': URL, 'cadet_vacancies': len(cadets), 'vacancies': len(board),
            'courses': [brief(r) for r in op + ask + later + closed]}
    return title, desc, graph, ''.join(b), data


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
    foot = ('<footer><a href="/app/">About the Ocean Link app</a> · <a href="/rpsl-company-list/">RPSL company list</a> · <a href="/seafarer-jobs-report/">Jobs report</a> · '
            '<a href="/guides/">Guides</a> · <a href="/tools/">Tools</a> · <a href="/press/">Press</a> · <a href="%s">oceanlinkai.com</a> · <a href="mailto:%s">%s</a><br>Updated %s.'
            '<span class="tm">App Store is a service mark of Apple Inc. Google Play and the Google Play logo are trademarks of Google LLC.</span></footer>\n</body></html>\n'
            % (C.WEB, C.EMAIL, C.EMAIL, R.long_date(today.isoformat())))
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

    def opt(name):
        return args[args.index(name) + 1] if name in args else None
    now = datetime.datetime.now(datetime.timezone.utc)
    if opt('--date'):
        now = datetime.datetime.fromisoformat(opt('--date') + 'T06:00:00+00:00')
    today = now.date()
    d = json.load(open(os.path.join(HERE, 'courses.json'), encoding='utf-8'))
    jobs = json.load(open(opt('--jobs'), encoding='utf-8')) if opt('--jobs') else R.fetch()
    if sum(1 for j in jobs if L.is_open(j, now)) < 100 and not opt('--date'):
        sys.exit('Only a few open vacancies came back. That looks like a broken download, so nothing was changed.')
    agencies = json.load(open(os.path.join(ROOT, 'scripts', 'rpsl', 'agencies.json'), encoding='utf-8'))
    reg = json.load(open(os.path.join(ROOT, 'rpsl-company-list', 'register.json'), encoding='utf-8'))
    valid = {r['no']: r for r in reg['active']}
    title, desc, graph, body, data = build_page(d, jobs, agencies, valid, today, now)
    write_page(title, desc, graph, body, today)
    json.dump(data, open(os.path.join(OUT, 'data.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    write_sitemap(today.isoformat())
    states = [c['state'] for c in data['courses']]
    print('%s | %s | %d of %d vacancies are for cadets' % (title, ', '.join('%s %d' % (s, states.count(s)) for s in ('open', 'ask', 'later', 'closed')), data['cadet_vacancies'], data['vacancies']))


if __name__ == '__main__':
    main()
