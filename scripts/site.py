#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
#
"""Build the GitHub Pages site under docs/ from README.md and knowledge/blog/*.md.

    ./scripts/site.py [--check]

Every page is a copy with Jekyll front matter, its relative links rewritten to the
repository's blob URLs so a link that works on GitHub works on the site. --check
exits 1 when docs/ differs from what the sources would build, for the gate.
"""
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def repository():
    """owner and name from the origin remote, so the site follows whichever fork or clone builds it."""
    url = subprocess.run(['git', '-C', ROOT, 'remote', 'get-url', 'origin'], capture_output=True, text=True).stdout.strip()
    m = re.search(r'github\.com[:/]([^/]+)/([^/.]+)', url)
    if not m:
        sys.exit(f'site: origin is not a GitHub remote: {url!r}')
    return m.group(1), m.group(2)


OWNER, NAME = repository()


def default_branch():
    """The branch GitHub serves, read from the remote and never from this checkout's HEAD: a page
    generated on a working branch links every file at a ref no reader can resolve, and the links
    404 for everyone while rendering correctly for whoever generated them."""
    run = subprocess.run(['git', '-C', ROOT, 'rev-parse', '--abbrev-ref', 'origin/HEAD'],
                         capture_output=True, text=True)
    head = run.stdout.strip() if run.returncode == 0 else ''
    return head.split('/', 1)[1] if head.startswith('origin/') else 'main'


BRANCH = default_branch()
REPO_URL = f'https://github.com/{OWNER}/{NAME}'
BLOB = f'{REPO_URL}/blob/{BRANCH}/'
LINK = re.compile(r'\]\((?!https?://|#|mailto:)([^)\s]+)\)')


def rewrite(text, base):
    """Relative links to the repository, resolved from the source file's directory."""
    def one(m):
        target = m.group(1)
        path = os.path.normpath(os.path.join(base, target)).replace(os.sep, '/')
        return '](' + BLOB + path + ')'
    return LINK.sub(one, text)


def page(src, title, permalink, date=None):
    body = open(os.path.join(ROOT, src)).read()
    body = rewrite(body, os.path.dirname(src))
    body = re.sub(r'^# .*\n', '', body, count=1)
    front = f'---\nlayout: default\ntitle: "{title}"\npermalink: {permalink}\n' + (f'date: {date}\n' if date else '') + '---\n\n'
    return front + body


def title_of(src):
    for line in open(os.path.join(ROOT, src)):
        if line.startswith('# '):
            return line[2:].strip().replace('"', '')
    return os.path.basename(src)


def config():
    """_config.yml from the remote: the title is the repository's name, the URL its Pages address."""
    return f'''title: {NAME}
description: A skill corpus for AI code review and the tools it runs on, with what each rule was measured on.
url: https://{OWNER}.github.io
baseurl: /{NAME}
repository_url: {REPO_URL}
markdown: kramdown
kramdown:
  input: GFM
  syntax_highlighter_opts:
    disable: true
defaults:
  - scope:
      path: ""
    values:
      layout: default
exclude:
  - Gemfile
  - Gemfile.lock
'''


def build():
    out = {}
    out['docs/_config.yml'] = config()
    out['docs/index.md'] = page('README.md', title_of('README.md'), '/')
    posts = sorted(f for f in os.listdir(os.path.join(ROOT, 'knowledge/blog')) if f.endswith('.md'))
    index = ['---\nlayout: default\ntitle: "Blog"\npermalink: /blog/\n---\n', 'One post per day the workflow was measured, newest first.\n']
    for f in reversed(posts):
        slug = f[:-3]
        out[f'docs/blog/{slug}.md'] = page(f'knowledge/blog/{f}', title_of(f'knowledge/blog/{f}'), f'/blog/{slug}/', date=slug[:10])
        index.append(f'- [{title_of(f"knowledge/blog/{f}")}](/blog/{slug}/), {slug[:10]}')
    out['docs/blog/index.md'] = '\n'.join(index) + '\n'
    return out


def main():
    want = build()
    check = '--check' in sys.argv
    stale = []
    for rel, text in want.items():
        path = os.path.join(ROOT, rel)
        have = open(path).read() if os.path.exists(path) else None
        if have != text:
            stale.append(rel)
            if not check:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                open(path, 'w').write(text)
    if check:
        print('docs/ is current' if not stale else 'stale: ' + ', '.join(stale))
        return 1 if stale else 0
    print(f'{len(want)} pages, {len(stale)} written')
    return 0


if __name__ == '__main__':
    sys.exit(main())
