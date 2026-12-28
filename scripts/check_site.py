#!/usr/bin/env python3
"""Check the built site in dist/ for internal link, anchor and asset problems.

Usage:
    python3 scripts/check_site.py [--root dist] [--external]

Internal problems make the script exit non-zero. --external probes external
links and prints a report without failing the run.
"""

import argparse
import html
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HREF_RE = re.compile(r'(?:href|src)\s*=\s*["\']([^"\']+)["\']', re.I)
CSS_URL_RE = re.compile(r'url\(\s*["\']?([^"\')]+)')
ID_RE = re.compile(r'\bid\s*=\s*["\']([^"\']+)["\']|\bname\s*=\s*["\']([^"\']+)["\']')

REQUIRED = [
    'index.html',
    'downloads.html',
    'contribute.html',
    'license.html',
    '404.html',
    'robots.txt',
    'sitemap.xml',
    'favicon.ico',
    'doc/index.html',
    'doc/basics_quickstart.html',
    'doc/basics_installation.html',
    'doc/basics_requirements.html',
    'doc/basics_upgrade_1_3.html',
    'doc/media/images/cookbook_wp1.png',
    'static/doc/Cherokee_Contribution_Agreement_v1.pdf',
    'pagefind/pagefind.js',
]

REDIRECTS = {
    'doc/basics_install.html': 'basics_installation.html',
    'doc/basics_install_unix.html': 'basics_installation_unix.html',
    'doc/basics_run.html': 'basics_running_cherokee.html',
    'doc/basics_installation_svn.html': 'basics_installation_git.html',
}


def walk_html(root):
    out = []
    for dp, _, fn in os.walk(root):
        for f in fn:
            if f.endswith('.html'):
                out.append(os.path.join(dp, f))
    return sorted(out)


def ids_of(path):
    try:
        s = open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return set()
    res = set()
    for m in ID_RE.finditer(s):
        res.add(m.group(1) or m.group(2))
    return res


def resolve_candidates(root, srcfile, u):
    clean = u.split('#')[0].split('?')[0]
    if not clean:
        return []
    if clean.startswith('/'):
        base = os.path.normpath(os.path.join(root, clean.lstrip('/')))
    else:
        base = os.path.normpath(os.path.join(os.path.dirname(srcfile), clean))
    return [base, base + '.html', os.path.join(base, 'index.html')]


def check(root, external_check):
    errors = []
    if not os.path.isdir(root):
        return ['missing build directory: %s' % root], [], 0, 0

    for req in REQUIRED:
        if not os.path.exists(os.path.join(root, req)):
            errors.append('missing required output: %s' % req)

    pages = walk_html(root)
    external = set()
    id_cache = {}

    for f in pages:
        rel = os.path.relpath(f, root)
        s = open(f, encoding='utf-8', errors='replace').read()
        for m in HREF_RE.finditer(s):
            u = m.group(1).strip()
            if not u or u.startswith(('mailto:', 'javascript:', 'data:', '#')):
                continue
            if u.startswith('//'):
                u = 'https:' + u
            if u.startswith(('http://', 'https://')):
                external.add(u)
                continue
            if u.startswith(('irc:', 'ftp:', 'git:')):
                continue
            clean, _, anchor = u.partition('#')
            if not clean:
                continue
            candidates = resolve_candidates(root, f, u)
            found = next((c for c in candidates if os.path.isfile(c)), None)
            if not found:
                errors.append('%s: missing %s' % (rel, u))
                continue
            if anchor and found.endswith('.html'):
                ids = id_cache.setdefault(found, ids_of(found))
                if anchor not in ids:
                    errors.append('%s: missing anchor %s' % (rel, u))

    for f in pages + [os.path.join(dp, x) for dp, _, fn in os.walk(root) for x in fn if x.endswith('.css')]:
        if not f.endswith('.css'):
            continue
        rel = os.path.relpath(f, root)
        s = open(f, encoding='utf-8', errors='replace').read()
        for m in CSS_URL_RE.finditer(s):
            u = m.group(1).strip().strip('"\'')
            if u.startswith(('data:', 'http://', 'https://', '//')):
                continue
            found = next((c for c in resolve_candidates(root, f, u) if os.path.isfile(c)), None)
            if not found:
                errors.append('%s: missing %s' % (rel, u))

    for stub, target in REDIRECTS.items():
        p = os.path.join(root, stub)
        if not os.path.isfile(p):
            errors.append('missing redirect stub: %s' % stub)
            continue
        s = open(p, encoding='utf-8', errors='replace').read()
        if target not in s:
            errors.append('%s: does not redirect to %s' % (stub, target))

    xml = os.path.join(root, 'sitemap.xml')
    if os.path.isfile(xml):
        s = open(xml, encoding='utf-8', errors='replace').read()
        for loc in re.findall(r'<loc>([^<]+)</loc>', s):
            path = loc.replace('https://cherokee-project.com', '')
            if path.endswith('/') and path != '/':
                path = path + 'index.html'
            if path == '/':
                path = '/index.html'
            if path.startswith('/doc/') and path == '/doc/':
                path = '/doc/index.html'
            if not os.path.exists(os.path.join(root, path.lstrip('/'))):
                errors.append('sitemap.xml: missing target %s' % loc)

    ext_results = []
    if external_check and external:
        def probe(url):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (linkcheck)'})
                with urllib.request.urlopen(req, timeout=15) as r:
                    return url, r.status
            except urllib.error.HTTPError as e:
                return url, e.code
            except Exception:
                return url, None
        with ThreadPoolExecutor(max_workers=16) as ex:
            ext_results = list(ex.map(probe, sorted(external)))

    return errors, ext_results, len(pages), len(external)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dist'))
    ap.add_argument('--external', action='store_true')
    args = ap.parse_args()
    root = os.path.abspath(args.root)

    errors, ext, npages, nextu = check(root, args.external)
    print('checked %d html page(s), %d unique external URL(s)' % (npages, nextu))
    if args.external:
        bad = [(u, c) for u, c in ext if c is None or c >= 400]
        print('external URLs with errors: %d' % len(bad))
        for u, c in bad[:50]:
            print('  %s %s' % (c if c else 'ERR', u))
    if errors:
        print('problems: %d' % len(errors))
        for e in errors[:100]:
            print('  ' + e)
        return 1
    print('site check: OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())
