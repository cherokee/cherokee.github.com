#!/usr/bin/env python3
"""Render the Cherokee manual from the webserver repo for the Astro site.

Usage:
    python3 scripts/render_docs.py [--webserver PATH]

The webserver checkout defaults to $CHEROKEE_WEBSERVER or ../webserver.
It reads doc/*.txt with the webserver's vendored AsciiDoc, writes HTML
fragments and metadata into src/generated/docs/, copies the doc images
and writes redirect stubs for retired page names plus sitemap.xml.
"""

import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CONF = os.path.join(HERE, 'asciidoc-site.conf')
NAV_FILE = os.path.join(HERE, 'doc_nav.json')
GEN = os.path.join(ROOT, 'src', 'generated', 'docs')
PUBLIC_DOC = os.path.join(ROOT, 'public', 'doc')

START = '<!--asciidoc-body-start-->'
END = '<!--asciidoc-body-end-->'

REDIRECTS = {
    'basics_install.html': 'basics_installation.html',
    'basics_install_easy.html': 'basics_installation.html',
    'basics_install_git.html': 'basics_installation_git.html',
    'basics_install_osx.html': 'basics_installation_osx.html',
    'basics_install_unix.html': 'basics_installation_unix.html',
    'basics_install_windows.html': 'basics_installation.html',
    'basics_installation_easy-install.html': 'basics_installation.html',
    'basics_installation_svn.html': 'basics_installation_git.html',
    'basics_installation_windows.html': 'basics_installation.html',
    'basics_run.html': 'basics_running_cherokee.html',
    'config_market.html': 'index.html',
    'distro.html': 'index.html',
    'distro_dev_intro.html': 'index.html',
    'screencast_django_flup.html': 'index.html',
    'screencast_django_uwsgi.html': 'index.html',
    'screencast_intro.html': 'index.html',
    'screencast_php.html': 'index.html',
    'screencast_ror.html': 'index.html',
    'screencast_streaming.html': 'index.html',
    'screencast_wordpress.html': 'index.html',
}

REDIRECT_STUB = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Redirecting</title>
<meta name="robots" content="noindex">
<meta http-equiv="refresh" content="0; url={target}">
<link rel="canonical" href="{target}">
</head>
<body>
<p>This page moved to <a href="{target}">{target}</a>.</p>
</body>
</html>
"""

STATIC_PAGES = [
    '',
    'downloads.html',
    'contribute.html',
    'license.html',
    'doc/',
]


def find_webserver(arg):
    ws = arg or os.environ.get('CHEROKEE_WEBSERVER') or os.path.join(ROOT, '..', 'webserver')
    ws = os.path.abspath(ws)
    if not os.path.isdir(os.path.join(ws, 'doc', 'build', 'asciidoc')):
        sys.exit('webserver checkout not found at %s (use --webserver)' % ws)
    return ws


def git_head(ws):
    try:
        out = subprocess.check_output(['git', '-C', ws, 'rev-parse', '--short', 'HEAD'],
                                      stderr=subprocess.DEVNULL, text=True)
        return out.strip()
    except Exception:
        return 'unknown'


def strip_tags(text):
    text = re.sub(r'<[^>]+>', '', text)
    return html.unescape(text).strip()


def render_page(ws, src):
    env = dict(os.environ)
    env['PYTHONPATH'] = os.path.join(ws, 'doc', 'build')
    proc = subprocess.run(
        [sys.executable, '-m', 'asciidoc.asciidoc',
         '--conf-file=' + CONF, '-o', '-', src],
        capture_output=True, text=True, env=env)
    if proc.returncode != 0 or proc.stderr.strip():
        raise RuntimeError('%s: %s' % (os.path.basename(src),
                                       proc.stderr.strip() or 'asciidoc failed'))
    body = proc.stdout
    if START in body and END in body:
        body = body.split(START, 1)[1].split(END, 1)[0]
    body = body.strip()
    # asciidoc misparses image:: directly after a list continuation and
    # leaves a stray leading colon on the src path.
    body = body.replace('src=":media/', 'src="media/')
    return body


def page_title(src, text):
    m = re.search(r'^= (.+)$', text, re.M)
    if not m:
        raise RuntimeError('%s: missing "= Title" line' % src)
    return m.group(1).strip()


def page_headings(body):
    out = []
    for m in re.finditer(r'<h([23])\s+id="([^"]+)"[^>]*>(.*?)</h\1>', body, re.S | re.I):
        out.append({'level': int(m.group(1)), 'id': m.group(2),
                    'text': strip_tags(m.group(3))})
    return out


def write_redirects():
    for name, target in REDIRECTS.items():
        path = os.path.join(PUBLIC_DOC, name)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(REDIRECT_STUB.format(target=target))


def sync_images(ws):
    src = os.path.join(ws, 'doc', 'media', 'images')
    dst = os.path.join(PUBLIC_DOC, 'media', 'images')
    if not os.path.isdir(src):
        raise RuntimeError('missing media images directory: %s' % src)
    shutil.copytree(src, dst, dirs_exist_ok=True)
    return sum(len(files) for _, _, files in os.walk(dst))


def write_sitemap(slugs, base='https://cherokee-project.com'):
    urls = [base + '/' + p if p else base + '/' for p in STATIC_PAGES]
    urls = [u if not u.endswith('/') or u == base + '/' else u + '/' for u in urls]
    for slug in slugs:
        if slug == 'index':
            continue
        urls.append('%s/doc/%s.html' % (base, slug))
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        lines.append('  <url><loc>%s</loc></url>' % u)
    lines.append('</urlset>')
    with open(os.path.join(ROOT, 'public', 'sitemap.xml'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(lines) + '\n')
    return len(urls)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--webserver')
    ap.add_argument('--quiet', action='store_true')
    args = ap.parse_args()

    ws = find_webserver(args.webserver)
    srcdir = os.path.join(ws, 'doc')
    sources = sorted(f for f in os.listdir(srcdir) if f.endswith('.txt'))
    if not sources:
        sys.exit('no doc/*.txt in %s' % srcdir)

    if os.path.isdir(GEN):
        shutil.rmtree(GEN)
    os.makedirs(GEN)
    if os.path.isdir(PUBLIC_DOC):
        shutil.rmtree(PUBLIC_DOC)
    os.makedirs(PUBLIC_DOC)

    pages = {}
    for name in sources:
        slug = name[:-4]
        src = os.path.join(srcdir, name)
        text = open(src, encoding='utf-8').read()
        body = render_page(ws, src)
        title = page_title(name, text)
        with open(os.path.join(GEN, slug + '.html'), 'w', encoding='utf-8') as fh:
            fh.write(body)
        pages[slug] = {
            'slug': slug,
            'title': title,
            'source': name,
            'headings': page_headings(body),
            'url': ('/doc/' if slug == 'index' else '/doc/%s.html' % slug),
        }

    nav_cfg = json.load(open(NAV_FILE, encoding='utf-8'))
    seen = set()
    order = []
    nav = []
    for section in nav_cfg:
        sec = {'title': section['title'], 'href': section['href'], 'pages': []}
        for slug in section['pages']:
            if slug not in pages:
                sys.exit('nav lists unknown page: %s' % slug)
            if slug in seen:
                sys.exit('nav lists page twice: %s' % slug)
            seen.add(slug)
            sec['pages'].append({'slug': slug, 'title': pages[slug]['title']})
            order.append(slug)
        nav.append(sec)
    # Append pages that are only reachable from their section page.
    for slug in sorted(pages):
        if slug != 'index' and slug not in seen:
            order.append(slug)
    for i, slug in enumerate(order):
        prev_slug = order[i - 1] if i > 0 else None
        next_slug = order[i + 1] if i + 1 < len(order) else None
        pages[slug]['prev'] = prev_slug
        pages[slug]['next'] = next_slug

    head = git_head(ws)
    manifest = {
        'commit': head,
        'pages': pages,
        'nav': nav,
        'redirects': REDIRECTS,
    }
    with open(os.path.join(GEN, 'manifest.json'), 'w', encoding='utf-8') as fh:
        json.dump(manifest, fh, indent=1, sort_keys=True)

    write_redirects()
    n_img = sync_images(ws)
    n_urls = write_sitemap(list(pages.keys()))

    if not args.quiet:
        print('rendered %d doc page(s), %d redirect(s), %d image(s), %d sitemap URL(s) from %s@%s'
              % (len(pages), len(REDIRECTS), n_img, n_urls, ws, head))
    return 0


if __name__ == '__main__':
    sys.exit(main())
