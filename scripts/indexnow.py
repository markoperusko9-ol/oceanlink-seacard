#!/usr/bin/env python3
"""Tells Bing and the other IndexNow search engines about new and changed pages on card.oceanlinkai.com.

Run by .github/workflows/indexnow.yml after every push to main that touches a page.
  python3 scripts/indexnow.py          pages changed by the push (read from the GitHub event)
  python3 scripts/indexnow.py --all    every URL in the sitemaps listed in robots.txt
The key file must stay at the site root: /b10276fcc4768955bb59c1ba17b986a3.txt
"""
import json, os, re, sys, urllib.request

HOST = 'card.oceanlinkai.com'
KEY = 'b10276fcc4768955bb59c1ba17b986a3'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = ('media/', 'social/', 'content/', 'scripts/', '.github/', 'assets/')


def url_for(path):
    name = os.path.basename(path)
    if not path.endswith('.html') or path.startswith(SKIP) or name.startswith('_') or re.fullmatch(r'google[0-9a-f]+\.html', name):
        return None  # not a page: build files, drafts, search console verification files
    if path == 'index.html':
        return 'https://%s/' % HOST
    if path.endswith('/index.html'):
        return 'https://%s/%s' % (HOST, path[:-len('index.html')])
    return 'https://%s/%s' % (HOST, path)


def sitemap_urls():
    robots = open(os.path.join(ROOT, 'robots.txt'), encoding='utf-8').read()
    urls = []
    for sm in re.findall(r'Sitemap:\s*https://%s/(\S+)' % re.escape(HOST), robots):
        p = os.path.join(ROOT, sm)
        if os.path.exists(p):
            urls += re.findall(r'<loc>\s*([^<\s]+)\s*</loc>', open(p, encoding='utf-8').read())
    return urls


def changed_urls():
    event = json.load(open(os.environ['GITHUB_EVENT_PATH']))
    commits = event.get('commits') or []
    if len(commits) >= 20 or event.get('forced'):  # GitHub cuts the list at 20 commits: send everything instead
        return sitemap_urls()
    files = set()
    for c in commits:
        files.update(c.get('added', []) + c.get('modified', []))
    urls = [u for u in map(url_for, sorted(files)) if u]
    # A merged pull request arrives as a merge commit whose file lists are empty: send everything instead.
    return urls or sitemap_urls()


def submit(urls):
    urls = list(dict.fromkeys(u for u in urls if u.startswith('https://%s/' % HOST)))
    if not urls:
        print('nothing to submit')
        return
    for i in range(0, len(urls), 10000):
        body = json.dumps({'host': HOST, 'key': KEY, 'keyLocation': 'https://%s/%s.txt' % (HOST, KEY),
                           'urlList': urls[i:i + 10000]}).encode()
        req = urllib.request.Request('https://api.indexnow.org/indexnow', data=body,
                                     headers={'Content-Type': 'application/json; charset=utf-8'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print('submitted %d URLs: HTTP %s' % (len(urls[i:i + 10000]), r.status))
        except urllib.error.HTTPError as err:
            print('IndexNow answered HTTP %s: %s' % (err.code, err.read()[:300]))
            if err.code not in (200, 202):
                sys.exit(1)


if __name__ == '__main__':
    submit(sitemap_urls() if '--all' in sys.argv else changed_urls())
