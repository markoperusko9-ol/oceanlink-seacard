#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checks that the live Bubble site (oceanlinkai.com) names both stores after a deploy.

Run from anywhere:  python3 scripts/app/check_bubble_stores.py
It reads each public page the way a browser starts to: the page HTML, then the page's app bundles,
and looks for the wording and links set on Main on 6 Dec 2026 (App Store + Google Play, the
card.oceanlinkai.com/get/ link). It changes nothing. Exit code 0 = everything is live, 1 = something is missing.
"""
import json, re, sys, urllib.request

BASE = 'https://oceanlinkai.com/'
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36'}
GET = 'card.oceanlinkai.com/get/'
NEW_FAQ = 'Yes. Ocean Link AI is on the App Store for iPhone and on Google Play for Android. It also works in any browser at oceanlinkai.com.'

# page -> (strings that must be there, strings that must be gone)
PAGES = {
    '': (['Free · iPhone and Android · No card needed', 'ol-stores-hero', 'ol-stores-cta', 'app-store-badge.svg',
          'google-play-badge.svg', GET + '?utm_source=oceanlinkai.com&utm_medium=header', "fbq('init', '1263447309105855')"],
         ['Free · Android app · No card needed', 'utm_campaign%3Dandroid_button']),
    'contact_us': (['Ocean Link for iPhone and Android', 'ol-stores-foot', 'Mobile app', 'utm_medium=contact'],
                   ['Ocean Link for Android']),
    'lm_cert': (['works in the iPhone and Android apps', 'utm_medium=lm_cert'], ['Get the Android app', 'works in the Android app']),
    'lm_digital_cv_': (['utm_medium=lm_digital_cv'], ['Get the Android app']),
    'all_in_1': (['Available on iPhone and Android', 'utm_medium=all_in_1'], ['Available on Android · Google Play']),
    'book_demo': (['utm_medium=book_demo'], []),
    'seafarer-guides': (['Free on iPhone, Android and in any browser.'], ['Free on Android and in any browser.']),
    'seafarer-tools': (['Free on iPhone, Android and in any browser.'], ['Free on Android and in any browser.']),
    'guides': (['Free on iPhone, Android and in any browser.'], ['Free on Android and in any browser.']),
    'seafeed': (['on iPhone, Android and in any browser.'], [', on Android and in any browser.']),
    'ocean-link-faq': ([NEW_FAQ], ['Not yet. Ocean Link is on Android through Google Play']),
    'join': (['utm_source=seacard&utm_medium=link', "utm_source=seacard&utm_medium='+src+'&utm_campaign='+ref;"],
             ['Get the Android app', "&referrer='+encodeURIComponent('utm_source=seacard"]),
}


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read().decode('utf-8', 'replace')


def page_text(name):
    """The page HTML plus its app bundles, with JSON string escapes undone so plain wording can be searched."""
    html = fetch(BASE + name)
    parts = [html]
    for src in sorted(set(re.findall(r'src="(/package/(?:static_js|dynamic_js)/[^"]+)"', html))):
        parts.append(fetch(BASE.rstrip('/') + src))
    raw = '\n'.join(parts)
    plain = raw.replace('\\\\', '\\').replace('\\"', '"').replace("\\'", "'").replace('\\/', '/').replace('\\u00b7', '·')
    return html, raw + '\n' + plain


def main():
    bad = 0
    for name, (want, gone) in PAGES.items():
        try:
            html, text = page_text(name)
        except Exception as e:
            print('ERROR  /%s: %s' % (name, e)); bad += 1; continue
        missing = [w for w in want if w not in text]
        left = [g for g in gone if g in text]
        if name == 'ocean-link-faq':  # the FAQ schema in the page head must still be valid JSON
            m = re.search(r'<script type="application/ld\+json">(\{"@context":"https://schema.org","@type":"FAQPage".*?)</script>', html, flags=re.S)
            try:
                q = {x['name']: x['acceptedAnswer']['text'] for x in json.loads(m.group(1))['mainEntity']}
                if q.get('Is there an iPhone app?') != NEW_FAQ or len(q) != 8:
                    missing.append('FAQ schema: iPhone answer')
            except Exception:
                missing.append('FAQ schema: valid JSON')
        ok = not missing and not left
        bad += 0 if ok else 1
        print('%s  /%s' % ('OK    ' if ok else 'NOT YET', name or '(home)'))
        for w in missing: print('         missing: %s' % w[:90])
        for g in left: print('         still there: %s' % g[:90])
    print('\n%s' % ('All pages name both stores.' if not bad else '%d of %d pages are not updated yet (deploy Main to Live, then run again).' % (bad, len(PAGES))))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
