#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Builds the /app/ pages: what Ocean Link is, the seafarer apps comparison and one page per rival.

Run from anywhere:  python3 scripts/app/build.py
Edit the words in content.py, not here. The pages are plain HTML so that search engines and AI crawlers,
which do not run JavaScript, can read everything the main site says about the app.
"""
import html, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import content as C  # noqa: E402

SITE = 'https://card.oceanlinkai.com'
OG = SITE + '/press/img/og.jpg'
ORG_ID = 'https://oceanlinkai.com/#organization'

LOGO = ('<svg viewBox="0 0 32 32" width="26" height="26" aria-hidden="true"><rect x="3.4" y="21.6" width="4.6" height="4.6" rx="1.4" fill="#0B5D75"/>'
        '<rect x="8.2" y="17.4" width="5.2" height="5.2" rx="1.6" fill="#0E86A6"/><rect x="13.6" y="12.4" width="5.8" height="5.8" rx="1.8" fill="#00B0D2"/>'
        '<rect x="19.6" y="6.6" width="6.6" height="6.6" rx="2" fill="#00E5FF"/><rect x="23.4" y="13.8" width="5.4" height="5.4" rx="1.7" fill="#00B0D2"/>'
        '<rect x="18.4" y="18.6" width="4.8" height="4.8" rx="1.5" fill="#0E86A6"/></svg>')

CSS = """*{box-sizing:border-box}html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:#050609;color:#F2F4F7;font:400 17px/1.7 Inter,system-ui,sans-serif;letter-spacing:-.011em}
a{color:#00E5FF;text-decoration:none}a:hover{text-decoration:underline}img{max-width:100%;height:auto;display:block}
.bar{background:#0A0C10;border-bottom:1px solid #FFFFFF0F;position:sticky;top:0;z-index:5}
.bar .in{max-width:980px;margin:auto;padding:12px 20px;display:flex;align-items:center;gap:10px;justify-content:space-between}
.brand{display:flex;align-items:center;gap:8px;font-weight:600;letter-spacing:-.025em;color:#F2F4F7}.brand:hover{text-decoration:none}.brand b{color:#00E5FF;font-weight:600}
.btn{display:inline-block;background:#00E5FF;color:#050609;font-weight:600;border-radius:10px;padding:10px 16px;font-size:15px}.btn:hover{text-decoration:none}
.btn.ghost{background:transparent;color:#F2F4F7;border:1px solid #FFFFFF24}
.wrap{max-width:760px;margin:auto;padding:28px 20px 60px}
.crumbs{font-size:14px;color:#5F6672}.crumbs a{color:#8B93A0}
h1{font-size:34px;line-height:1.2;font-weight:600;letter-spacing:-.025em;margin:14px 0 16px}
h2{font-size:24px;line-height:1.3;font-weight:600;letter-spacing:-.025em;margin:48px 0 12px;scroll-margin-top:72px}
h3{font-size:19px;line-height:1.35;font-weight:600;letter-spacing:-.025em;margin:6px 0 8px;scroll-margin-top:72px}
p,li{color:#D5D9E0}strong{color:#F2F4F7;font-weight:600}ul{padding-left:20px}li{margin:6px 0}
.card{background:#0F1217;border:1px solid #FFFFFF14;border-radius:12px;padding:20px 22px;margin:22px 0}
.sum{border-color:#00E5FF1A}.sum p{margin:8px 0 0}.label{font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:#4FD9EE;font-weight:600}
.stores{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin:18px 0 6px;scroll-margin-top:80px}
.stores .badge{display:block;line-height:0;border-radius:8px}.stores .badge img{height:46px;width:auto;display:block}.stores .badge:hover{text-decoration:none;opacity:.9}
.stores .web{font-size:15px;color:#8B93A0;padding:0 4px}.tm{display:block;font-size:11px;color:#4A505A;margin-top:8px}
.steps{counter-reset:s;list-style:none;padding:0}.steps li{counter-increment:s;position:relative;padding:4px 0 10px 44px;margin:0}
.steps li:before{content:counter(s);position:absolute;left:0;top:4px;width:28px;height:28px;border-radius:8px;background:#0F1217;border:1px solid #00E5FF40;color:#00E5FF;font-weight:600;font-size:14px;display:flex;align-items:center;justify-content:center}
.related a{display:block;padding:6px 0}.jt{min-width:640px}.jt td:nth-child(2){min-width:300px}
.note{font-size:14px;color:#8B93A0}
.shots{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:28px 0 8px}
.shots img,.feat img,.doc img,.wide img{width:100%;border-radius:14px;border:1px solid #FFFFFF14}
figure{margin:0}figcaption{font-size:14px;color:#8B93A0;margin-top:8px}
.tw{overflow-x:auto;margin:14px 0}table{width:100%;border-collapse:collapse;font-size:15px}
th,td{border-bottom:1px solid #FFFFFF14;padding:9px 8px;text-align:left;vertical-align:top}th{color:#8B93A0;font-weight:500}
td:first-child{color:#F2F4F7;font-weight:500}.facts td:first-child{width:34%;color:#8B93A0;font-weight:400}
.mx th,.mx td{white-space:nowrap}.mx td.y{color:#00B0D2;font-weight:500}.mx td.n{color:#4A505A}
.feat{display:grid;grid-template-columns:1fr 210px;gap:26px;align-items:start;border-top:1px solid #FFFFFF0A;padding:30px 0 6px;margin-top:26px}
.feat.solo{grid-template-columns:1fr}.feat p{margin:0 0 10px}
.doc{margin:18px 0 0;max-width:520px}.wide{margin:18px 0 0}
.lessons{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:18px 0 0}.lessons img{width:100%;border-radius:10px;border:1px solid #FFFFFF14}
details{border-bottom:1px solid #FFFFFF0A;padding:12px 0}summary{cursor:pointer;font-weight:500;color:#F2F4F7}details p{margin:8px 0 0}
.cta{border-color:#00E5FF40}.cta h3{margin-top:6px;font-size:20px}.cta .stores{margin-bottom:0}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;margin:14px 0}
.grid a{background:#0F1217;border:1px solid #FFFFFF14;border-radius:10px;padding:14px 16px;color:#F2F4F7}.grid a:hover{border-color:#FFFFFF24;text-decoration:none}
.grid small{display:block;color:#8B93A0;margin-top:4px;font-size:14px}
.app{border-top:1px solid #FFFFFF0A;padding-top:26px;margin-top:30px}.app h3{font-size:21px}.app .for{color:#8B93A0;margin:0 0 6px}
.meta{font-size:14px;color:#8B93A0;margin:10px 0 0}
blockquote{margin:22px 0;padding:2px 0 2px 18px;border-left:3px solid #00E5FF;color:#F2F4F7}blockquote cite{display:block;font-style:normal;font-size:14px;color:#8B93A0;margin-top:8px}
footer{border-top:1px solid #FFFFFF0F;color:#5F6672;font-size:14px;text-align:center;padding:26px 20px}footer a{color:#8B93A0}
@media(max-width:700px){h1{font-size:28px}body{font-size:16px}.feat{grid-template-columns:1fr;gap:16px}.feat figure{max-width:250px}.shots{gap:8px}.lessons{grid-template-columns:repeat(2,1fr)}.grid.nav{grid-template-columns:1fr 1fr;gap:8px}.grid.nav a{padding:12px 14px}.grid.nav small{display:none}}"""


def e(s):
    return html.escape(s, quote=False)


def attr(s):
    return html.escape(s, quote=True)


def ld(obj):
    return '<script type="application/ld+json">%s</script>' % json.dumps(obj, ensure_ascii=False).replace('</', '<\\/')


def org():
    return {'@type': 'Organization', '@id': ORG_ID, 'name': 'Ocean Link', 'alternateName': 'Ocean Link AI', 'url': C.WEB + '/',
            'email': C.EMAIL, 'founder': {'@type': 'Person', 'name': 'Marko Peruško', 'jobTitle': 'Chief Officer'},
            'sameAs': [C.PLAY, C.APPSTORE, C.LINKEDIN, C.INSTAGRAM]}


def faq_ld(pairs):
    return {'@type': 'FAQPage', 'mainEntity': [{'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in pairs]}


def crumbs_ld(items):
    return {'@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE + p} for i, (n, p) in enumerate(items)]}


def article_ld(title, desc, path):
    return {'@type': 'Article', 'headline': title, 'description': desc, 'datePublished': C.UPDATED, 'dateModified': C.UPDATED,
            'mainEntityOfPage': SITE + path, 'author': {'@id': ORG_ID}, 'publisher': {'@id': ORG_ID}, 'image': [OG]}


def page(path, title, desc, graph, body, og_type='article'):
    url = SITE + path
    head = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>%s</title><meta name="description" content="%s"><link rel="canonical" href="%s">\n'
            '<meta property="og:title" content="%s"><meta property="og:description" content="%s"><meta property="og:type" content="%s">'
            '<meta property="og:url" content="%s"><meta property="og:site_name" content="Ocean Link">\n'
            '<meta property="og:image" content="%s"><meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#050609">\n'
            '<link rel="icon" type="image/svg+xml" href="/press/img/favicon.svg"><link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            '<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap" rel="stylesheet"><style>%s</style>%s</head>\n'
            % (e(title), attr(desc), url, attr(title), attr(desc), og_type, url, OG, CSS,
               ld({'@context': 'https://schema.org', '@graph': graph})))
    bar = ('<body>\n<div class="bar"><div class="in"><a class="brand" href="/app/">%s<span>OCEAN <b>LINK</b></span></a>'
           '<a class="btn" href="/get/">Get the app</a></div></div>\n' % LOGO)
    foot = ('<footer><a href="/app/">About the Ocean Link app</a> · <a href="/app/best-apps-for-seafarers/">Seafarer apps compared</a> · '
            '<a href="/app/for-crewing-agencies/">For crewing agencies</a> · '
            '<a href="/rpsl-company-list/">RPSL company list</a> · <a href="/merchant-navy-sponsorship/">Cadet sponsorship dates</a> · <a href="/seafarer-jobs-report/">Jobs report</a> · <a href="/guides/">Guides</a> · <a href="/tools/">Tools</a> · <a href="/press/">Press</a> · <a href="%s">oceanlinkai.com</a> · '
            '<a href="mailto:%s">%s</a><br>Page updated %s.<span class="tm">App Store is a service mark of Apple Inc. Google Play and the Google Play logo are trademarks of Google LLC.</span></footer>\n</body></html>\n' % (C.WEB, C.EMAIL, C.EMAIL, C.UPDATED_TEXT))
    out = os.path.join(ROOT, path.strip('/'), 'index.html')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'w', encoding='utf-8').write(head + bar + '<main class="wrap">' + body + '</main>\n' + foot)
    return path


def stores(id_attr=''):
    return ('<div class="stores"%s><a class="badge" href="%s"><img src="/assets/badges/app-store.svg" alt="Download on the App Store" width="138" height="46"></a>'
            '<a class="badge" href="%s"><img src="/assets/badges/google-play.svg" alt="Get it on Google Play" width="155" height="46"></a>'
            '<a class="web" href="%s">or open it in a browser</a></div>' % (id_attr, C.APPSTORE, C.PLAY, C.WEB))


def cta(heading='Get Ocean Link'):
    return ('<div class="card cta"><div class="label">Ocean Link · free for seafarers</div><h3>%s</h3>'
            '<p>Certificates, sea time, a professional CV, jobs, an agency directory, crew ratings, lessons and a seafarer network in one app.</p>%s</div>'
            % (e(heading), stores()))


def faq_html(pairs):
    return ''.join('<details><summary>%s</summary><p>%s</p></details>' % (e(q), e(a)) for q, a in pairs)


def img(name, alt, w, h):
    return '<img src="/press/img/%s" width="%d" height="%d" alt="%s" loading="lazy">' % (name, w, h, attr(alt))


LESSON_ALTS = ['Ever Given aground across the Suez Canal', 'Exxon Valdez aground', 'navigation light sectors, COLREG Rule 21',
               'look-out and safe speed, COLREG Rules 5 and 6', 'pilot ladder and accommodation ladder', 'lifeboat drill',
               'main engine parts', 'LNG carrier cargo tanks']


def count_guides_tools():
    g = sum(1 for d, _, f in os.walk(os.path.join(ROOT, 'guides')) if 'index.html' in f and os.path.relpath(d, os.path.join(ROOT, 'guides')).count(os.sep) == 1)
    t = sum(1 for n in os.listdir(os.path.join(ROOT, 'tools')) if n != 'assets' and os.path.isfile(os.path.join(ROOT, 'tools', n, 'index.html')))
    return g, t


# ---------------------------------------------------------------- /app/
def app_page():
    path = '/app/'
    title = 'Ocean Link: Free Seafarer App for Certificates, Sea Time, CV and Jobs'
    desc = ('What Ocean Link is and everything in it: certificate manager with expiry reminders, sea time tracker, free seafarer CV, '
            'jobs by rank, agency directory, crew ratings, lessons and a seafarer network. Free on Android, iPhone and the web.')
    guides, tools = count_guides_tools()
    b = []
    b.append('<h1>Ocean Link: the free career app for seafarers</h1>')
    b.append('<div class="card sum"><div class="label">Quick answer</div><p>%s</p></div>' % e(C.SUMMARY))
    b.append(stores(' id="get"'))
    b.append('<p class="note">Listed as Ocean Link AI in both stores. Free for seafarers.</p>')
    b.append('<div class="shots">%s%s%s</div><p class="note">Ocean Link on a phone: Certificates, Sea time and Sea Card. A demo profile is shown.</p>' % (
        img('app-certificates.jpg', 'Ocean Link Certificates screen with expired, expiring and valid documents', 780, 1800),
        img('app-sea-time.jpg', 'Ocean Link Sea time screen with contracts grouped by rank', 780, 1800),
        img('app-sea-card.jpg', 'Ocean Link Sea Card showing days at sea', 780, 1800)))

    b.append('<h2 id="facts">Key facts</h2><div class="tw"><table class="facts"><tbody>%s</tbody></table></div>'
             % ''.join('<tr><td>%s</td><td>%s</td></tr>' % (e(k), v) for k, v in C.KEY_FACTS))

    b.append('<h2 id="features">Everything in the app</h2><p>Nine parts of one app. Each works on its own and each feeds the others: '
             'a certificate added once shows up in the CV, in the job application and in the agency\'s view.</p>')
    b.append('<div class="grid nav">%s</div>' % ''.join('<a href="#%s">%s<small>%s</small></a>' % (f[0], e(f[1]), e(f[2])) for f in C.FEATURES))
    for fid, label, heading, intro, bullets, image, alt, kind in C.FEATURES:
        text = '<div><div class="label">%s</div><h3 id="%s">%s</h3><p>%s</p><ul>%s</ul></div>' % (
            e(label), fid, e(heading), e(intro), ''.join('<li>%s</li>' % x for x in bullets))
        if kind == 'phone':
            b.append('<section class="feat">%s<figure>%s</figure></section>' % (text, img(image, alt, 780, 1800)))
        elif kind == 'doc':
            b.append('<section class="feat solo">%s</section><figure class="doc">%s<figcaption>The Ocean Link CV, shown for a sample seafarer. '
                     'The person and every detail are made up.</figcaption></figure>' % (text, img(image, alt, 1500, 3136)))
        elif kind == 'wide':
            b.append('<section class="feat solo">%s</section><figure class="wide" style="max-width:420px">%s</figure>' % (text, img(image, alt, 780, 872)))
        elif kind == 'lessons':
            b.append('<section class="feat solo">%s</section><div class="lessons">%s</div>' % (
                text, ''.join(img('lesson-%d.jpg' % (i + 1), 'Lesson thumbnail: ' + a, 352, 264) for i, a in enumerate(LESSON_ALTS))))
        else:
            b.append('<section class="feat solo">%s</section>' % text)

    b.append('<h2 id="free-on-the-web">Free on the web, no account needed</h2><p>Ocean Link also publishes reference material that anyone can open in a browser.</p>'
             '<div class="grid"><a href="/guides/">Seafarer Guides<small>%d guides on COLREGs, ranks, STCW certificates, vessel types, ship systems and more, each with a quiz</small></a>'
             '<a href="/tools/">Seafarer Tools<small>%d calculators: true wind, CPA and TCPA, squat and UKC, compass error, draft survey and more</small></a>'
             '<a href="/rpsl-company-list/">RPSL company list<small>Every licensed shipping company in India, by city, and who is hiring. Updated every day</small></a>'
             '<a href="/seafarer-jobs-report/">Seafarer Jobs Report<small>Open vacancies in India by rank and ship type, and the pay agencies show. Recounted every week</small></a></div>' % (guides, tools))

    b.append('<h2 id="agencies">For crewing agencies</h2><p>Recruitment desk is the agency side of Ocean Link. It answers the question a crewing manager '
             'asks first: who can join on this date and stay valid until sign-off?</p><ul>%s</ul><figure class="wide">%s<figcaption>Recruitment desk in Ocean Link. '
             'Sample candidates shown.</figcaption></figure><p><a href="/app/for-crewing-agencies/">More on Ocean Link for crewing agencies</a></p>' % (''.join('<li>%s</li>' % x for x in C.AGENCY),
             img('desk.jpg', 'Recruitment desk: candidates listed with joining date, rank, vessel type, time in rank and first expiry, and how many stay valid to sign-off', 2466, 1020)))

    b.append('<h2 id="privacy">Privacy and how AI is used</h2><ul>%s</ul>' % ''.join('<li>%s</li>' % e(x) for x in C.PRIVACY))

    b.append('<h2 id="founder">Who built it</h2><p>Ocean Link was founded by Marko Peruško, a serving Chief Officer on LNG tankers. He built it while at sea, '
             'to fix two problems he had lived through himself: retyping the same career details for every agency, and certificates that expire without warning.</p>'
             '<blockquote>As a fresh 3rd Officer I typed the same details into about 50 agency websites by hand. Later, certificates expired on board without me '
             'noticing until just before joining. Ocean Link is the tool I needed then.<cite>Marko Peruško, Chief Officer and founder, Ocean Link</cite></blockquote>'
             '<p>More than 2,500 seafarers had signed up by December 2026. <a href="/press/">Read the press release</a>.</p>')

    b.append('<h2 id="compare">How it compares</h2><p>Ocean Link is not the only app for seafarers. We read the store listings of %d others and set out what each one offers.</p>'
             '<div class="grid"><a href="/app/best-apps-for-seafarers/">Seafarer apps compared<small>%d apps side by side</small></a>%s%s</div>'
             % (len(C.RIVALS), len(C.RIVALS) + 1, ''.join('<a href="/app/%s/">%s<small>%d apps compared</small></a>' % (j[0], e(j[3][0].upper() + j[3][1:]), len(job_apps(j[1]))) for j in C.JOB_PAGES),
                ''.join('<a href="/app/vs/%s/">Ocean Link vs %s<small>%s</small></a>' % (r['slug'], e(r['name']), e(r['focus'])) for r in C.RIVALS)))

    b.append('<h2 id="faq">Questions and answers</h2>' + faq_html(C.FAQ))
    b.append(cta())
    b.append('<p class="note">Follow Ocean Link on <a href="%s">LinkedIn</a> and <a href="%s">Instagram</a>. Questions: <a href="mailto:%s">%s</a>.</p>'
             % (C.LINKEDIN, C.INSTAGRAM, C.EMAIL, C.EMAIL))

    app = {'@type': 'SoftwareApplication', '@id': SITE + path + '#app', 'name': 'Ocean Link', 'alternateName': 'Ocean Link AI',
           'description': C.SUMMARY, 'applicationCategory': 'BusinessApplication', 'operatingSystem': 'Android, iOS, Web',
           'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'}, 'url': C.WEB + '/', 'installUrl': C.PLAY,
           'downloadUrl': [C.PLAY, C.APPSTORE], 'sameAs': [C.PLAY, C.APPSTORE], 'inLanguage': 'en', 'image': OG,
           'screenshot': [SITE + '/press/img/' + n for n in ('app-certificates.jpg', 'app-sea-time.jpg', 'app-sea-card.jpg', 'app-jobs.jpg')],
           'featureList': C.OL['offers'], 'publisher': {'@id': ORG_ID}, 'author': {'@id': ORG_ID}}
    web = {'@type': 'WebPage', '@id': SITE + path, 'url': SITE + path, 'name': title, 'description': desc, 'dateModified': C.UPDATED,
           'about': {'@id': SITE + path + '#app'}, 'publisher': {'@id': ORG_ID}}
    return page(path, title, desc, [org(), app, web, faq_ld(C.FAQ)], ''.join(b), og_type='website')


# ---------------------------------------------------------------- comparison helpers
COLS = [('expiry', 'Expiry reminders'), ('photo', 'Reads certificates from a photo'), ('seatime', 'Sea time record'), ('cv', 'CV'),
        ('jobs', 'Job board'), ('lessons', 'Lessons or courses'), ('community', 'Community')]
ROWS = [('expiry', 'Certificate expiry reminders'), ('photo', 'Reads certificates from a photo'), ('seatime', 'Sea time record'), ('cv', 'CV'),
        ('jobs', 'Job board'), ('lessons', 'Lessons or courses'), ('community', 'Seafarer community')]


def android_cell(r):
    return 'Yes' if r['android_id'] else 'Not found on Google Play when checked'


def rival_cell(r, key):
    if key in r['cells']:
        return r['cells'][key]
    return 'Yes' if key in r['flags'] else C.NS


def price_sentence(name, price):
    p = price.lower()
    if p == 'free':
        return '%s was free to download, with no in-app purchases shown' % name
    if p.startswith('free'):
        return '%s was free to download, with in-app purchases' % name
    if 'in-app' in p:
        return '%s cost %s to download, with in-app purchases' % (name, price.split(',')[0])
    return '%s cost %s to download' % (name, price)


def source_note(rivals):
    links = ', '.join('<a href="%s" rel="nofollow noopener">%s</a>' % (r['ios'], e(r['name'])) for r in rivals)
    return ('<h2 id="method">How this was checked</h2><p>Everything said here about another app comes from that app\'s own App Store or Google Play listing, '
            'read on %s. Prices are from the US App Store. Where a listing does not mention something, we say so; the app may still have it, '
            'so check the listing before you decide. Listings: %s.</p><p>This page is published by Ocean Link, so read what it says about Ocean Link with that in mind. '
            'If a detail about your app is out of date, write to <a href="mailto:%s">%s</a> and we will correct it.</p>'
            % (C.CHECKED_TEXT, links, C.EMAIL, C.EMAIL))


def names(rs):
    rs = list(rs)
    return rs[0] if len(rs) == 1 else ', '.join(rs[:-1]) + ' and ' + rs[-1]


# ---------------------------------------------------------------- /app/best-apps-for-seafarers/
def best_page():
    path = '/app/best-apps-for-seafarers/'
    n = len(C.RIVALS) + 1
    title = 'Best Apps for Seafarers: %d Compared (Certificates, Sea Time, CV, Jobs)' % n
    desc = ('%d seafarer apps compared from their own store listings, checked %s: %s.'
            % (n, C.CHECKED_TEXT, names(['Ocean Link'] + [r['name'] for r in C.RIVALS])))
    by = {r['slug']: r for r in C.RIVALS}
    every = [dict(C.OL, slug='ocean-link', cells={})] + C.RIVALS

    def has(key):
        return [a['name'] for a in every if key in a['flags']]

    free_plain = [a['name'] for a in every if a['price'] == 'Free']
    free_iap = [a['name'] for a in every if a['price'].startswith('Free,')]
    paid = ['%s (%s)' % (a['name'], a['price'].split(',')[0]) for a in every if a['price'].startswith('$')]
    faq = [
        ('What is the best app for seafarers?',
         'It depends on what you need it for. For certificates, sea time, a CV, jobs and lessons in one free app, Ocean Link. For the biggest network of seafarers and employers, Maritime Zone, '
         'whose listing gives 250,000+ registered seafarers and 1,500+ verified employers. For Philippine documents such as MARINA, PRC and OWWA, Seafarr. '
         'For full courses with certificates, SAIL. This comparison is published by Ocean Link and is based on each app\'s own store listing, read on %s.' % C.CHECKED_TEXT),
        ('Which seafarer apps track certificate expiry dates?',
         'The listings of %s all mention expiry reminders, alerts or tracking. Ocean Link sends reminders 90, 60 and 30 days before a certificate expires.' % names(has('expiry'))),
        ('Which seafarer apps can read a certificate from a photo?',
         '%s say they read certificate details from a photo or scan. Seaman Log and SeaSmart read other papers from a photo: logbook pages and receipts.' % names(has('photo'))),
        ('Which seafarer apps build a CV?',
         'The listings of %s mention a CV or resume builder. In Ocean Link the CV is free and builds itself from the certificates and sea time already in the app.' % names(has('cv'))),
        ('Which app has the most seafarer jobs?',
         'No app publishes a figure you can compare like for like. Maritime Zone\'s listing gives 250,000+ registered seafarers and 1,500+ verified employers, and CrewBase\'s gives 5,000+ active vacancies. '
         'Ocean Link does not publish a vacancy count; its job board is filtered by rank and vessel type.'),
        ('Which seafarer apps are free?',
         'On the US App Store on %s, %s were free with no in-app purchases shown. %s were free to download with in-app purchases. Paid downloads: %s.'
         % (C.CHECKED_TEXT, names(free_plain), names(free_iap), names(paid))),
        ('Is there one app for certificates, sea time, CV and jobs?',
         'Ocean Link covers all four, plus lessons, an agency directory and crew ratings, and is free for seafarers. CHIEF. covers certificates, sea time and CV, with jobs marked as coming soon in its listing. '
         '10ure covers certificates, sea time and jobs.'),
    ]

    b = ['<div class="crumbs"><a href="/app/">Ocean Link app</a></div>', '<h1>Best apps for seafarers: %d compared</h1>' % n]
    b.append('<div class="card sum"><div class="label">Quick answer</div><p>There is no single best app; it depends on the job. For certificates, sea time, a CV, jobs and lessons '
             'in one free app, <a href="/app/">Ocean Link</a>. For the biggest network of seafarers and employers, Maritime Zone. For Philippine documents, Seafarr. For courses with certificates, SAIL. '
             'For offshore pay tracking, Seaman Log. For yacht crew expenses, SeaSmart. The details below come from each app\'s own store listing, read on %s.</p></div>' % C.CHECKED_TEXT)
    b.append('<p class="note">Published by Ocean Link. We have tried to describe every app, including our own, by what its listing actually says. '
             '<a href="#method">How this was checked</a>.</p>')

    b.append('<h2 id="pick">Pick by what you need</h2><div class="tw"><table><thead><tr><th>If you want</th><th>Look at</th><th>Why</th></tr></thead><tbody>%s</tbody></table></div>'
             % ''.join('<tr><td>%s</td><td><a href="#%s">%s</a></td><td>%s</td></tr>' % (
                 e(need), slug, e('Ocean Link' if slug == 'ocean-link' else by[slug]['name']), e(why)) for need, slug, why in C.PICKS)
             + '<p>One job at a time: %s.</p>' % ' · '.join('<a href="/app/%s/">%s</a>' % (j[0], e(j[3])) for j in C.JOB_PAGES))

    b.append('<h2 id="table">All %d at a glance</h2>' % n + '<div class="tw"><table><thead><tr><th>App</th><th>Main focus</th><th>Price (US App Store)</th><th>Android</th><th>Listing updated</th></tr></thead><tbody>%s</tbody></table></div>'
             % ''.join('<tr><td><a href="#%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                 a['slug'], e(a['name']), e(a['focus']), e(a['price']), 'Yes' if a.get('android_id') or a['slug'] == 'ocean-link' else 'Not found', e(a['updated'])) for a in every))

    def mark(a, key):
        if key in a['flags']:
            return '<td class="y">Yes</td>'
        if 'coming soon' in a['cells'].get(key, ''):
            return '<td class="n">Coming soon</td>'
        return '<td class="n">—</td>'
    b.append('<h2 id="features">What each listing says the app does</h2><div class="tw"><table class="mx"><thead><tr><th>App</th>%s</tr></thead><tbody>%s</tbody></table></div>'
             '<p class="note">Yes means the app\'s own store listing says so. A dash means the listing does not mention it; the app may still have it.</p>'
             % (''.join('<th>%s</th>' % e(c[1]) for c in COLS),
                ''.join('<tr><td>%s</td>%s</tr>' % (e(a['name']), ''.join(mark(a, k) for k, _ in COLS)) for a in every)))

    b.append('<h2 id="apps">The apps one by one</h2>')
    b.append('<section class="app" id="ocean-link"><h3>Ocean Link</h3><p class="for">Best for certificates, sea time, a CV, jobs and lessons in one free app.</p><ul>%s</ul>'
             '<p class="meta">Free · Android, iPhone and web · <a href="/app/">Everything in Ocean Link</a></p>%s</section>'
             % (''.join('<li>%s</li>' % e(x) for x in C.OL['offers']), stores()))
    for gid, gname, gdesc in C.GROUPS:
        b.append('<h2 id="%s">%s</h2><p>%s</p>' % (gid, e(gname), e(gdesc)))
        for r in [x for x in C.RIVALS if x['group'] == gid]:
            store_name = '' if r['store_name'] == r['name'] else ' Listed as %s.' % e(r['store_name'])
            links = '<a href="%s" rel="nofollow noopener">App Store listing</a>' % r['ios']
            if r['android_id']:
                links += ' · <a href="https://play.google.com/store/apps/details?id=%s" rel="nofollow noopener">Google Play listing</a>' % r['android_id']
            b.append('<section class="app" id="%s"><h3>%s</h3><p class="for">Best for %s.</p><p>What its listing says:</p><ul>%s</ul>'
                     '<p class="meta">%s on the US App Store · Android: %s · Listing updated %s.%s</p><p class="meta">%s · <a href="/app/vs/%s/">Ocean Link vs %s</a></p></section>'
                     % (r['slug'], e(r['name']), e(r['best_for']), ''.join('<li>%s</li>' % e(x) for x in r['says']), e(r['price']),
                        'yes' if r['android_id'] else 'not found on Google Play when checked', e(r['updated']), store_name, links, r['slug'], e(r['name'])))

    b.append('<h2 id="faq">Questions and answers</h2>' + faq_html(faq))
    b.append(source_note(C.RIVALS))
    b.append(cta('Try Ocean Link'))

    items = {'@type': 'ItemList', 'name': 'Apps for seafarers', 'numberOfItems': len(every), 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': a['name'], 'url': SITE + path + '#' + a['slug']} for i, a in enumerate(every)]}
    graph = [org(), article_ld('Best apps for seafarers: %d compared' % n, desc, path), items, faq_ld(faq),
             crumbs_ld([('Ocean Link app', '/app/'), ('Seafarer apps compared', path)])]
    return page(path, title, desc, graph, ''.join(b))


# ---------------------------------------------------------------- /app/vs/<slug>/
def vs_page(r):
    path = '/app/vs/%s/' % r['slug']
    n = r['name']
    title = 'Ocean Link vs %s: Seafarer Apps Compared' % n
    desc = ('Ocean Link and %s compared from their own store listings, checked %s: price, Android and iPhone, certificates, sea time, CV, jobs and lessons.'
            % (n, C.CHECKED_TEXT))
    ol = C.OL
    rows = [('Main focus', ol['focus'], r['focus']),
            ('Price on the US App Store', ol['price'], r['price']),
            ('iPhone app', 'Yes', 'Yes'),
            ('Android app', 'Yes', android_cell(r))]
    rows += [(label, ol[key], rival_cell(r, key)) for key, label in ROWS]
    rows.append(('App Store listing updated', ol['updated'], r['updated']))
    listed = '' if r['store_name'] == n else ' (listed on the App Store as %s)' % r['store_name']
    stores_them = 'the App Store and Google Play' if r['android_id'] else 'the App Store; we did not find it on Google Play when we checked'
    faq = [
        ('What is the difference between Ocean Link and %s?' % n, r['differ']),
        ('Which should I use, Ocean Link or %s?' % n,
         'Pick %s if %s Pick Ocean Link if %s Nothing stops you using both.' % (n, r['pick_them'], r['pick_ol'])),
        ('Is %s free?' % n,
         'On the US App Store on %s, %s. Ocean Link is free for seafarers, with no in-app purchases shown.' % (C.CHECKED_TEXT, price_sentence(n, r['price']))),
        ('Are Ocean Link and %s on Android and iPhone?' % n,
         'Ocean Link is on Google Play and the App Store as Ocean Link AI, and also runs in a browser at oceanlinkai.com. %s%s is on %s.' % (n, listed, stores_them)),
    ]
    links = '<a href="%s" rel="nofollow noopener">%s on the App Store</a>' % (r['ios'], e(n))
    if r['android_id']:
        links += ' · <a href="https://play.google.com/store/apps/details?id=%s" rel="nofollow noopener">%s on Google Play</a>' % (r['android_id'], e(n))

    b = ['<div class="crumbs"><a href="/app/">Ocean Link app</a> › <a href="/app/best-apps-for-seafarers/">Seafarer apps compared</a></div>',
         '<h1>Ocean Link vs %s</h1>' % e(n),
         '<div class="card sum"><div class="label">Quick answer</div><p>%s</p></div>' % e(r['differ']),
         '<p class="note">Published by Ocean Link. What we say about %s comes from its own store listing%s, read on %s. <a href="#method">How this was checked</a>.</p>'
         % (e(n), e(listed), C.CHECKED_TEXT),
         '<h2 id="table">Side by side</h2><div class="tw"><table><thead><tr><th></th><th>Ocean Link</th><th>%s</th></tr></thead><tbody>%s</tbody></table></div>'
         % (e(n), ''.join('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (e(a), e(x), e(y)) for a, x, y in rows)),
         '<p class="note">"%s" means exactly that. The app may still have the feature, so check its listing.</p>' % C.NS,
         '<h2 id="them">What %s\'s listing says</h2><ul>%s</ul><p class="meta">%s</p>' % (e(n), ''.join('<li>%s</li>' % e(x) for x in r['says']), links),
         '<h2 id="ocean-link">What Ocean Link offers</h2><ul>%s</ul><p class="meta"><a href="/app/">Everything in Ocean Link, with screenshots</a></p>'
         % ''.join('<li>%s</li>' % e(x) for x in ol['offers']),
         '<h2 id="pick">Which one to pick</h2><ul><li><strong>Pick %s if</strong> %s</li><li><strong>Pick Ocean Link if</strong> %s</li></ul>'
         '<p>Nothing stops you using both.</p>' % (e(n), e(r['pick_them']), e(r['pick_ol'])),
         '<h2 id="faq">Questions and answers</h2>' + faq_html(faq),
         source_note([r]),
         '<h2 id="more">More comparisons</h2><div class="grid"><a href="/app/best-apps-for-seafarers/">All %d apps compared<small>One table, one page</small></a>%s</div>'
         % (len(C.RIVALS) + 1, ''.join('<a href="/app/vs/%s/">Ocean Link vs %s<small>%s</small></a>' % (x['slug'], e(x['name']), e(x['focus'])) for x in C.RIVALS if x['slug'] != r['slug'])),
         cta('Try Ocean Link')]
    graph = [org(), article_ld('Ocean Link vs %s' % n, desc, path), faq_ld(faq),
             crumbs_ld([('Ocean Link app', '/app/'), ('Seafarer apps compared', '/app/best-apps-for-seafarers/'), ('Ocean Link vs %s' % n, path)])]
    return page(path, title, desc, graph, ''.join(b))


# ---------------------------------------------------------------- one job at a time: /app/<job page>/
import re as _re

JOB_ANCHOR = {'cv': 'cv', 'expiry': 'certificates', 'seatime': 'sea-time', 'jobs': 'jobs'}
JOB_SHOT = {'cv': ('cv-view.jpg', 'An Ocean Link CV for a sample 2nd Officer', 1500, 3136),
            'expiry': ('app-certificates.jpg', 'Ocean Link Certificates screen with expired, expiring and valid documents', 780, 1800),
            'seatime': ('app-sea-time.jpg', 'Ocean Link Sea time screen with contracts grouped by rank', 780, 1800),
            'jobs': ('app-jobs.jpg', 'Ocean Link Jobs screen with vacancies listed by rank', 780, 1800)}


def job_apps(key):
    """Ocean Link first, then every rival whose own listing covers this job, in the order of C.RIVALS."""
    out = [('ocean-link', 'Ocean Link', C.JOB['ocean-link'][key], None)]
    out += [(r['slug'], r['name'], C.JOB[r['slug']][key], r) for r in C.RIVALS if key in C.JOB.get(r['slug'], {})]
    return out


def plain(s):
    return _re.sub(r'<[^>]+>', '', s)


def faq_raw(pairs):
    return ''.join('<details><summary>%s</summary><p>%s</p></details>' % (e(q), a) for q, a in pairs)


def job_page(spec):
    slug, key, title, h1, quick, faq, related = spec
    path = '/app/%s/' % slug
    apps = job_apps(key)
    names_list = names([a[1] for a in apps])
    desc = ('%d seafarer apps compared from their own store listings, checked %s: %s.' % (len(apps), C.CHECKED_TEXT, names_list))
    b = ['<div class="crumbs"><a href="/app/">Ocean Link app</a> › <a href="/app/best-apps-for-seafarers/">Seafarer apps compared</a></div>',
         '<h1>%s</h1>' % e(h1),
         '<div class="card sum"><div class="label">Quick answer</div><p>%s</p></div>' % e(quick),
         '<p class="note">Published by Ocean Link. What we say about other apps comes from each one\'s own store listing, read on %s. '
         '<a href="#method">How this was checked</a>.</p>' % C.CHECKED_TEXT]
    rows = []
    for aslug, name, line, r in apps:
        price = 'Free' if r is None else r['price']
        android = 'Yes' if (r is None or r['android_id']) else 'Not found'
        rows.append('<tr><td><a href="#%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>' % (aslug, e(name), e(line), e(price), android))
    b.append('<h2 id="table">%d apps at a glance</h2><div class="tw"><table class="jt"><thead><tr><th>App</th><th>What it offers for this</th>'
             '<th>Price (US App Store)</th><th>Android</th></tr></thead><tbody>%s</tbody></table></div>' % (len(apps), ''.join(rows)))
    b.append('<h2 id="apps">The apps one by one</h2>')
    for aslug, name, line, r in apps:
        if r is None:
            shot, alt, w, h = JOB_SHOT[key]
            fig = ('<figure class="doc" style="max-width:420px">%s</figure>' if key == 'cv' else '<figure style="max-width:230px;margin-top:14px">%s</figure>') % img(shot, alt, w, h)
            b.append('<section class="app" id="ocean-link"><h3>Ocean Link</h3><p class="for">In Ocean Link</p><p>%s</p>%s'
                     '<p class="meta">Free · Android, iPhone and web · <a href="/app/#%s">More on this in Ocean Link</a></p>%s</section>'
                     % (e(line), fig, JOB_ANCHOR[key], stores()))
        else:
            links = '<a href="%s" rel="nofollow noopener">App Store listing</a>' % r['ios']
            if r['android_id']:
                links += ' · <a href="https://play.google.com/store/apps/details?id=%s" rel="nofollow noopener">Google Play listing</a>' % r['android_id']
            b.append('<section class="app" id="%s"><h3>%s</h3><p class="for">What its listing says</p><p>%s</p>'
                     '<p class="meta">%s on the US App Store · Android: %s · Listing updated %s.</p><p class="meta">%s · <a href="/app/vs/%s/">Ocean Link vs %s</a></p></section>'
                     % (aslug, e(name), e(line), e(r['price']), 'yes' if r['android_id'] else 'not found on Google Play when checked',
                        e(r['updated']), links, r['slug'], e(name)))
    b.append('<h2 id="faq">Questions and answers</h2>' + faq_raw(faq))
    b.append('<h2 id="read">Read next</h2><div class="related">%s</div>' % ''.join('<a href="%s">%s</a>' % (u, e(t)) for u, t in related))
    b.append(source_note([a[3] for a in apps if a[3]]))
    others = [j for j in C.JOB_PAGES if j[0] != slug]
    b.append('<h2 id="more">More comparisons</h2><div class="grid"><a href="/app/best-apps-for-seafarers/">All %d apps compared<small>Every job, one page</small></a>%s</div>'
             % (len(C.RIVALS) + 1, ''.join('<a href="/app/%s/">%s<small>%d apps compared</small></a>' % (j[0], e(j[3][0].upper() + j[3][1:]), len(job_apps(j[1]))) for j in others)))
    b.append(cta('Try Ocean Link'))
    items = {'@type': 'ItemList', 'name': h1, 'numberOfItems': len(apps), 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': a[1], 'url': SITE + path + '#' + a[0]} for i, a in enumerate(apps)]}
    graph = [org(), article_ld(h1[0].upper() + h1[1:], desc, path), items, faq_ld([(q, plain(a)) for q, a in faq]),
             crumbs_ld([('Ocean Link app', '/app/'), ('Seafarer apps compared', '/app/best-apps-for-seafarers/'), (h1[0].upper() + h1[1:], path)])]
    return page(path, title, desc, graph, ''.join(b))


# ---------------------------------------------------------------- /app/for-crewing-agencies/
def agency_page():
    path = '/app/for-crewing-agencies/'
    title = 'Ocean Link for Crewing Agencies: Turn Emailed CVs into a Searchable Candidate List'
    desc = ('Recruitment desk by Ocean Link: import the CVs your crewing agency already has, see rank, sea time and certificates for each candidate, '
            'and who stays valid to sign-off for your joining date. Free to try on 20 CVs.')
    b = ['<div class="crumbs"><a href="/app/">Ocean Link app</a></div>',
         '<h1>Ocean Link for crewing agencies</h1>',
         '<div class="card sum"><div class="label">Quick answer</div><p>%s</p></div>' % e(C.AGENCY_SUMMARY),
         '<div class="stores"><a class="btn" href="%s/book_demo">Book a demo</a><a class="btn ghost" href="mailto:%s?subject=Recruitment%%20desk%%20trial">Send us 20 CVs to try it</a></div>'
         % (C.WEB, C.EMAIL),
         '<h2 id="how">How it works</h2><ol class="steps">%s</ol>' % ''.join('<li><strong>%s.</strong> %s</li>' % (e(t), e(d)) for t, d in C.AGENCY_STEPS),
         '<figure class="wide">%s<figcaption>Recruitment desk in Ocean Link. Sample candidates shown.</figcaption></figure>'
         % img('desk.jpg', 'Recruitment desk: candidates listed with joining date, rank, vessel type, time in rank and first expiry, and how many stay valid to sign-off', 2466, 1020),
         '<h2 id="what">What the desk gives you</h2><ul>%s</ul>' % ''.join('<li>%s</li>' % x for x in C.AGENCY),
         '<h2 id="not">What it does not do</h2><ul><li>It does not rank, score or match candidates. Ocean Link uses AI only to read documents.</li>'
         '<li>It does not replace your checks. Your team still verifies the original documents and makes every recruitment decision.</li></ul>',
         '<h2 id="current">Records that stay current</h2><p>Seafarers on Ocean Link keep their own certificates and sea time up to date, because the app reminds them '
         'before a certificate expires and reads each new contract from the discharge book. When one of them applies to you, the CV you open is a live link to that record, not a file from months ago.</p>',
         '<h2 id="directory">Your agency page</h2><p>Ocean Link\'s agency directory is taken from the official registers of nine countries: India, the Philippines, Ukraine, '
         'Bulgaria, Romania, Croatia, Latvia, Lithuania and Georgia. Each page shows the licence details and the register they come from. Claim your page at no cost '
         'and post vacancies on it; seafarers apply with their Ocean Link CV from their own email. <a href="%s/agencies">Find your agency</a>.</p>' % C.WEB,
         '<h2 id="privacy">Privacy</h2><ul><li>Imported candidates are visible only to the agency that imported them.</li>'
         '<li>Seafarers choose in Settings whether crewing agencies can see their profile.</li><li>Ocean Link does not sell personal data.</li></ul>',
         '<h2 id="faq">Questions and answers</h2>' + faq_html(C.AGENCY_FAQ),
         '<h2 id="read">Read next</h2><div class="related"><a href="/guides/career/how-crewing-agencies-shortlist-candidates/">How crewing agencies shortlist candidates</a>'
         '<a href="/app/">Everything in the Ocean Link app</a></div>',
         '<div class="card cta"><div class="label">Recruitment desk · free to try</div><h3>Send 20 CVs, get a searchable candidate list</h3>'
         '<p>Rank, sea time and every certificate with its dates, for the CVs already in your inbox.</p><div class="stores">'
         '<a class="btn" href="%s/book_demo">Book a demo</a><a class="btn ghost" href="mailto:%s">%s</a></div></div>' % (C.WEB, C.EMAIL, C.EMAIL)]
    web = {'@type': 'WebPage', '@id': SITE + path, 'url': SITE + path, 'name': title, 'description': desc, 'dateModified': C.UPDATED,
           'about': {'@id': SITE + '/app/#app'}, 'audience': {'@type': 'BusinessAudience', 'audienceType': 'Crewing and manning agencies'},
           'publisher': {'@id': ORG_ID}}
    graph = [org(), web, faq_ld(C.AGENCY_FAQ), crumbs_ld([('Ocean Link app', '/app/'), ('For crewing agencies', path)])]
    return page(path, title, desc, graph, ''.join(b), og_type='website')


def main():
    paths = [app_page(), best_page()] + [job_page(j) for j in C.JOB_PAGES] + [agency_page()] + [vs_page(r) for r in C.RIVALS]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += ['  <url><loc>%s%s</loc><lastmod>%s</lastmod></url>' % (SITE, p, C.UPDATED) for p in paths]
    open(os.path.join(ROOT, 'app', 'sitemap.xml'), 'w', encoding='utf-8').write('\n'.join(sm + ['</urlset>', '']))
    robots = os.path.join(ROOT, 'robots.txt')
    txt = open(robots, encoding='utf-8').read()
    line = 'Sitemap: %s/app/sitemap.xml' % SITE
    if line not in txt:
        open(robots, 'w', encoding='utf-8').write(txt.rstrip('\n') + '\n\n' + line + '\n')
    print('built %d pages' % len(paths))


if __name__ == '__main__':
    main()
