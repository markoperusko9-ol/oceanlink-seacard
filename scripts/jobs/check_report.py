#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checks the built jobs report before it is published: python3 scripts/jobs/check_report.py

Stops with an error if a total does not add up, the page does not show the numbers in the data file,
or anything that looks like a contact detail has reached the page or the data files.
"""
import datetime, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'seafarer-jobs-report')
problems = []


def need(ok, msg):
    if not ok:
        problems.append(msg)


d = json.load(open(os.path.join(OUT, 'data.json'), encoding='utf-8'))
page = open(os.path.join(OUT, 'index.html'), encoding='utf-8').read()
total = d['open_vacancies']

for key in ('by_rank', 'by_department', 'by_ship_type', 'by_ship_group', 'by_rank_and_ship_type'):
    need(sum(x['vacancies'] for x in d[key]) == total, '%s adds up to %d, not %d' % (key, sum(x['vacancies'] for x in d[key]), total))
need(total >= 200, 'only %d open vacancies' % total)
need(0 < d['agencies'] <= total, 'agency count %r is not believable' % d['agencies'])
need(d['vacancies_with_licence_number'] <= total, 'more licence numbers than vacancies')
need(d['pay']['vacancies_showing_monthly_usd'] <= total, 'more vacancies showing pay than vacancies')
for p in d['pay']['by_rank']:
    need(p['vacancies'] >= 3 and 100 <= p['low'] <= p['median'] <= p['high'] <= 60000, 'pay row for %s looks wrong: %r' % (p['rank'], p))

date = datetime.date.fromisoformat(d['date'])
need('%d %s' % (date.day, date.strftime('%B %Y')) in page, 'the page does not show the report date')
need('{:,}'.format(total) in page, 'the page does not show the total')
need(d['by_rank'][0]['rank'] in page, 'the page does not name the top rank')
for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
    types = [x['@type'] for x in json.loads(block)['@graph']]
    need('Dataset' in types and 'FAQPage' in types, 'structured data is missing Dataset or FAQPage')

# no contact details: the only email address allowed on the page is Ocean Link's own
emails = set(re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', page)) - {'oceanlinksupport@gmail.com'}
need(not emails, 'email addresses on the page: %s' % sorted(emails))
for name in ('data.json', 'history.json', 'vacancies-by-rank-and-ship-type.csv', 'pay-by-rank.csv'):
    txt = open(os.path.join(OUT, name), encoding='utf-8').read()
    need('@' not in txt and 'RPSL-' not in txt, '%s holds something that looks like a contact or licence number' % name)

if problems:
    sys.exit('Jobs report check failed:\n- ' + '\n- '.join(problems))
print('jobs report ok: %d open vacancies, counted %s' % (total, d['date']))
