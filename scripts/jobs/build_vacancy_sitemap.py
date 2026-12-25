#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Writes /sitemap-vacancies.xml: the pages of the vacancies that are open today, with the day each one last changed.

  python3 scripts/jobs/build_vacancy_sitemap.py               download the vacancies and write the sitemap
  python3 scripts/jobs/build_vacancy_sitemap.py --save FILE   also keep the download, for the next script in the same run
  python3 scripts/jobs/build_vacancy_sitemap.py --jobs FILE   use a saved download (for testing)

Run every day by .github/workflows/rpsl-list.yml. Bubble's own sitemap lists every vacancy ever posted, without dates;
this one tells Google which are open now and which are new. The sitemap is on this site and the pages are on
oceanlinkai.com, which Google allows because both belong to the same Search Console property.
"""
import datetime, json, os, re, sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'rpsl'))
import build_report as R   # noqa: E402
import build_rpsl as L     # noqa: E402  the "is it open" rule of the job board

OUT = os.path.join(ROOT, 'sitemap-vacancies.xml')
MIN_OPEN = 100


def main():
    args = sys.argv[1:]
    rows = json.load(open(args[args.index('--jobs') + 1], encoding='utf-8')) if '--jobs' in args else R.fetch()
    if '--save' in args:
        json.dump(rows, open(args[args.index('--save') + 1], 'w', encoding='utf-8'))
    now = datetime.datetime.now(datetime.timezone.utc)
    jobs = [j for j in rows if L.is_open(j, now) and re.fullmatch(r'[a-z0-9-]+', j.get('Slug') or '')]
    if len(jobs) < MIN_OPEN:
        sys.exit('Only %d open vacancies came back. Nothing was changed.' % len(jobs))
    jobs.sort(key=lambda j: (j['Modified Date'], j['Slug']), reverse=True)
    xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    xml += ['  <url><loc>https://oceanlinkai.com/job/%s</loc><lastmod>%s</lastmod></url>' % (escape(j['Slug']), j['Modified Date'][:10]) for j in jobs]
    open(OUT, 'w', encoding='utf-8').write('\n'.join(xml) + '\n</urlset>\n')
    print('sitemap-vacancies.xml: %d open vacancies, newest change %s' % (len(jobs), jobs[0]['Modified Date'][:10]))


if __name__ == '__main__':
    main()
