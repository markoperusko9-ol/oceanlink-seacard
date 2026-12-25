#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Checks the built RPSL list before it is published: python3 scripts/rpsl/check_rpsl.py

Stops with an error if a number does not add up, a company is missing, a link is malformed, or a contact detail
from the register has reached the page or the files.
"""
import csv, datetime, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, 'rpsl-company-list')
problems = []


def need(ok, msg):
    if not ok:
        problems.append(msg)


page = open(os.path.join(OUT, 'index.html'), encoding='utf-8').read()
d = json.load(open(os.path.join(OUT, 'data.json'), encoding='utf-8'))
reg = json.load(open(os.path.join(OUT, 'register.json'), encoding='utf-8'))
agencies = json.load(open(os.path.join(HERE, 'agencies.json'), encoding='utf-8'))
rows = list(csv.DictReader(open(os.path.join(OUT, 'rpsl-company-list.csv'), encoding='utf-8-sig')))
fmt = '{:,}'.format

need(d['valid'] == len(reg['active']) >= 400, 'valid companies: %s against %s on the register copy' % (d['valid'], len(reg['active'])))
need(d['inactive'] == len(reg['inactive']) and d['suspended'] == len(reg['suspended']), 'inactive or suspended counts differ')
need(sum(d['areas'].values()) == d['valid'], 'the areas add up to %d, not %d' % (sum(d['areas'].values()), d['valid']))
need(0 < d['hiring'] < d['valid'] and d['vacancies'] >= d['hiring'], 'hiring numbers are not believable: %r' % d)
need(len(rows) == d['valid'] + d['inactive'] + d['suspended'], 'the CSV has %d rows' % len(rows))
need(sum(1 for r in rows if r['status'] == 'valid' and r['open_vacancies_on_ocean_link'] not in ('', '0')) == d['hiring'], 'the CSV shows a different number of companies hiring')

# every valid company is on the page once in its city table (the "hiring now" table repeats 25 of them, marked data-t)
listed = re.findall(r'<tr data-k="[^"]*" data-j="(\d+)">', page)
need(len(listed) == d['valid'], '%d companies in the city tables, %d expected' % (len(listed), d['valid']))
need(sum(map(int, listed)) == d['vacancies'], 'the vacancies in the tables add up to %d, not %d' % (sum(map(int, listed)), d['vacancies']))
title = re.search(r'<title>(.*?)</title>', page).group(1)
need(fmt(d['valid']) in title and fmt(d['hiring']) in title, 'the title does not show today\'s numbers: %s' % title)
date = datetime.date.fromisoformat(reg['date'])
need('%d %s' % (date.day, date.strftime('%B %Y')) in page, 'the page does not show the date of the register')
need((datetime.date.fromisoformat(d['date']) - date).days <= 14, 'the register copy is more than 14 days old (%s): dgma.gov.in cannot be read' % reg['date'])

slugs = {v['slug'] for v in agencies.values()}
for s in set(re.findall(r'href="https://oceanlinkai\.com/agency/([^"]*)"', page)):
    need(s in slugs, 'link to an unknown company page: %s' % s)
need(not re.search(r'href="(?:|https://oceanlinkai\.com/(?:job|agency)/)"', page), 'there is an empty link')
for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S):
    types = [x['@type'] for x in json.loads(block)['@graph']]
    need('Dataset' in types and 'FAQPage' in types, 'structured data is missing Dataset or FAQPage')

emails = set(re.findall(r'[\w.+-]+@[\w-]+\.[\w.-]+', page)) - {'oceanlinksupport@gmail.com'}
need(not emails, 'email addresses on the page: %s' % sorted(emails)[:5])
for name in ('register.json', 'rpsl-company-list.csv', 'data.json'):
    txt = open(os.path.join(OUT, name), encoding='utf-8').read()
    need('@' not in txt and not re.search(r'(?<!\d)(?:\+?91[- ]?)?[6-9]\d{9}(?!\d)', txt), '%s holds something that looks like a contact detail' % name)
need(os.path.getsize(os.path.join(OUT, 'rpsl-company-list.pdf')) > 20000, 'the PDF is missing or empty')

if problems:
    sys.exit('RPSL list check failed:\n- ' + '\n- '.join(problems))
print('rpsl list ok: %d valid, %d hiring, %d vacancies, register of %s' % (d['valid'], d['hiring'], d['vacancies'], reg['date']))
