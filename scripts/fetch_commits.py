#!/usr/bin/env python3
"""Fetch the latest cherokee/webserver commits for the home page.

Writes src/generated/commits.json. Network or API failures are non-fatal:
an empty list is written and the site simply omits the commits panel.
"""

import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, 'src', 'generated', 'commits.json')
API = 'https://api.github.com/repos/cherokee/webserver/commits?sha=master&per_page=6'


def fetch():
    headers = {
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'cherokee-website-build',
    }
    token = os.environ.get('GITHUB_TOKEN')
    if token:
        headers['Authorization'] = 'Bearer ' + token
    req = urllib.request.Request(API, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.load(resp)


def main():
    commits = []
    try:
        data = fetch()
        for c in data:
            commit = c.get('commit', {})
            author = commit.get('author') or {}
            message = (commit.get('message') or '').splitlines()[0].strip()
            if len(message) > 88:
                message = message[:85].rstrip() + '...'
            user = c.get('author') or {}
            commits.append({
                'sha': c.get('sha', '')[:7],
                'message': message,
                'author': user.get('login') or author.get('name') or 'contributor',
                'date': (author.get('date') or '')[:10],
                'url': c.get('html_url') or '',
            })
    except Exception as exc:
        sys.stderr.write('warning: could not fetch commits (%s); home page will omit the panel\n' % exc)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as fh:
        json.dump({'commits': commits}, fh, indent=1)
    print('fetched %d commit(s)' % len(commits))
    return 0


if __name__ == '__main__':
    sys.exit(main())
