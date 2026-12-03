#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Adds the App Store beside Google Play on the guide pages and the press page, and links them to /app/.

Run from anywhere:  python3 scripts/app/add_app_store.py
Safe to run again: each change is skipped where it is already in place. New guide pages added later
can be brought into line by running it once more. (Tools pages get the same from scripts/tools/build.py.)
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from content import PLAY, APPSTORE  # noqa: E402

PLAY_BTN = '<a class="btn" href="%s">Get it on Google Play</a>' % PLAY
IOS_BTN = ' <a class="btn" href="%s">Download on the App Store</a>' % APPSTORE
SAME_OLD = '"sameAs": ["https://www.linkedin.com/company/oceanlinkapp", "https://www.instagram.com/oceanlink_ai", "%s"]' % PLAY
SAME_NEW = SAME_OLD[:-1] + ', "%s"]' % APPSTORE
CSS_OLD = '.cta{border-color:#00E5FF40;text-align:left}'
CSS_NEW = CSS_OLD + '.cta .btn{margin:0 6px 8px 0}'
FOOT_OLD = '<footer>Ocean Link Seafarer Guides · <a href="/guides/">All guides</a> · '
FOOT_NEW = FOOT_OLD + '<a href="/app/">About the app</a> · '
# The header button stays one tap from a store: Google Play by default, the App Store on an iPhone.
IOS_JS = ('<script>/*ol-store*/if(/iPhone|iPad|iPod/.test(navigator.userAgent))document.querySelectorAll(\'.bar a.btn\')'
          '.forEach(function(a){a.href=\'%s\'})</script>\n' % APPSTORE)


def guide(d):
    if PLAY_BTN + IOS_BTN not in d:
        d = d.replace(PLAY_BTN, PLAY_BTN + IOS_BTN)
    d = d.replace(SAME_OLD, SAME_NEW)
    if CSS_NEW not in d:
        d = d.replace(CSS_OLD, CSS_NEW)
    if FOOT_NEW not in d:
        d = d.replace(FOOT_OLD, FOOT_NEW)
    if '/*ol-store*/' not in d:
        d = d.replace('</body></html>', IOS_JS + '</body></html>')
    return d


PRESS = [
    # hero and contact buttons
    ('<a class="btn btn-primary" href="%s">Get it on Google Play <svg class="ico"><use href="#i-arrow"/></svg></a>' % PLAY,
     '<a class="btn btn-primary" href="%s">Get it on Google Play <svg class="ico"><use href="#i-arrow"/></svg></a>\n        '
     '<a class="btn btn-primary" href="%s">Download on the App Store <svg class="ico"><use href="#i-arrow"/></svg></a>' % (PLAY, APPSTORE)),
    ('<p class="eyebrow">Press release · 15 November 2026</p>',
     '<p class="eyebrow">Press release · 15 November 2026 · App Store link added 3 December 2026</p>'),
    ('<p class="plan-price">Android <small>and any browser</small></p>', '<p class="plan-price">Android, iPhone <small>and any browser</small></p>'),
    ('<span>Any browser at oceanlinkai.com, including Safari on iPhone</span>', '<span>Any browser at oceanlinkai.com</span>'),
    ('<span>An iOS app is being prepared</span>', '<span>iPhone app on the App Store, added after this release</span>'),
    ('An iOS app is being prepared for the App Store. More lessons are being added to the Learn section.',
     'The iOS app has since launched on the App Store. More lessons are being added to the Learn section.'),
    ('available as Ocean Link AI on <a href="%s">Google Play</a> and at' % PLAY,
     'available as Ocean Link AI on <a href="%s">Google Play</a>, the <a href="%s">App Store</a> and at' % (PLAY, APPSTORE)),
    ('"dateModified": "2026-11-15"', '"dateModified": "2026-12-03"'),
]


def press(d):
    for old, new in PRESS:
        if new not in d:
            d = d.replace(old, new)
    if APPSTORE not in d.split('</script>')[0]:  # the NewsArticle block lists the stores one per line
        d = d.replace('"%s"\n' % PLAY, '"%s",\n      "%s"\n' % (PLAY, APPSTORE))
    return d


def main():
    changed = 0
    for base, _, files in os.walk(os.path.join(ROOT, 'guides')):
        for f in files:
            if f.endswith('.html'):
                p = os.path.join(base, f)
                d = open(p, encoding='utf-8').read()
                n = guide(d)
                if n != d:
                    open(p, 'w', encoding='utf-8').write(n)
                    changed += 1
    p = os.path.join(ROOT, 'press', 'index.html')
    d = open(p, encoding='utf-8').read()
    n = press(d)
    if n != d:
        open(p, 'w', encoding='utf-8').write(n)
        changed += 1
    print('updated %d pages' % changed)


if __name__ == '__main__':
    main()
