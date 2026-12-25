#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checks the built sponsorship page before it is published: python3 scripts/cadets/check_cadets.py

Stops with an error if a date that has passed is shown as open, a number does not add up, a link is malformed or
someone else's contact detail has reached the page.
"""
import datetime, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'merchant-navy-sponsorship')
sys.path.insert(0, HERE)
import build_cadets as B   # noqa: E402
problems = []


def need(ok, msg):
    if not ok:
        problems.append(msg)


page = open(os.path.join(OUT, 'index.html'), encoding='utf-8').read()
d = json.load(open(os.path.join(OUT, 'data.json'), encoding='utf-8'))
src = json.load(open(os.path.join(HERE, 'courses.json'), encoding='utf-8'))
today = datetime.date.fromisoformat(d['date'])

for r in src['rows']:
    need(set(r) >= {'id', 'page', 'kind', 'company', 'institute', 'batch', 'starts', 'apply_by', 'says', 'seats'} and r['kind'] in B.ORDER and r['page'] in src['pages'] and r['says'] in ('open', 'closed'),
         'row %s is not complete' % r.get('id'))
live = [r for r in src['rows'] if B.state(r, today) != 'started']
need(len(live) == len(d['courses']), '%d courses in data.json, %d expected' % (len(d['courses']), len(live)))
for r in live:
    if B.state(r, today) == 'open' and r['apply_by']:
        need(B.last_day(r['apply_by']) >= today, '%s is shown as open but its last date was %s' % (r['id'], r['apply_by']))
    need(datetime.date(2026, 1, 1) < B.last_day(r['starts']) < today + datetime.timedelta(days=900), '%s starts on %s' % (r['id'], r['starts']))
opened = page.split('<h2 id="open">')[1].split('<h3>')[0].split('<details')[0]
need(opened.count('Official page') == sum(1 for r in live if B.state(r, today) == 'open'), 'the "apply now" table does not hold every open course')
need(page.count('<tr>') == page.count('</tr>') and page.count('<table') == page.count('</table>'), 'a table is not closed')
need(sum(s[1] for s in B.SEATS) == 1350 and sum(s[2] for s in B.SEATS) == 560 and len(B.SEATS) == 15, 'the DNS seats do not add up to IMU\'s list')
need(0 <= d['cadet_vacancies'] <= d['vacancies'] and d['vacancies'] >= 100, 'vacancy numbers are not believable')
title = re.search(r'<title>(.*?)</title>', page).group(1)
need(d['year'] in title and len(title) <= 62, 'title: %s' % title)
need(d['read_text'] in page, 'the page does not say when it was checked')
need((today - datetime.date.fromisoformat(d['read'])).days <= 14, 'no company page could be read for 14 days')
words = re.sub(r'<[^>]+>', ' ', re.sub(r'<(script|style).*?</\1>', ' ', page, flags=re.S))
need(not re.search(r'%s|%d|None|\bnan\b', words), 'an empty value is on the page')
need(not re.search(r'href="(?:|https://oceanlinkai\.com/job/)"', page), 'there is an empty link')
for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
    need({'Article', 'FAQPage'} <= {x['@type'] for x in json.loads(block)['@graph']}, 'structured data is missing Article or FAQPage')
need(not set(re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', page)) - {'oceanlinksupport@gmail.com'}, 'someone else\'s email address is on the page')
need(not re.search(r'(?<![\d.,/=_-])(?:\+?91[- ]?)?[6-9]\d{9}(?!\d)', words), 'a phone number is on the page')

if problems:
    sys.exit('Sponsorship page check failed:\n- ' + '\n- '.join(problems))
print('sponsorship page ok: %d courses, %d open, read on %s' % (len(live), sum(1 for r in live if B.state(r, today) == 'open'), d['read']))
