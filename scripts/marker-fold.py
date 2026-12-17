#!/usr/bin/env python3
"""Fold a review's finders and judges under its AI marker line, for post-review.sh --as-ai.

    marker-fold.py <draft> <first-section-line> <marker-line>

Prints the marker as the summary of a blockquoted <details> holding the draft's
section from its first `### Finders` heading outside a fence to the line before
its first `## ` section, its whole-line HTML comments left out, or the marker
unchanged where the draft has none. GitHub renders only HTML links in a summary,
so the marker's markdown links become <a> tags; a link into the round's own files
is dead on GitHub, so it keeps its text alone. Code spans and images are left as
written.
"""
import html
import re
import sys

URL = r'((?:[^()\s]|\([^()\s]*\))*)'   # a URL, one level of balanced parentheses allowed
LINK = re.compile(r'(?<!!)\[([^\]]*)\]\(' + URL + r'\)')


def section(text, first):
    # Lines split on '\n' alone, as post-review.sh counts the first section's line.
    out, on, fence = [], False, False
    for line in text.split('\n')[:first - 1]:
        if re.match(r'\s*(```|~~~)', line):
            fence = not fence
        elif not fence and not on and line.startswith('### Finders'):
            on = True
        if on and (fence or not re.fullmatch(r'### Finders and judges\s*|\s*<!--(?:(?!-->).)*-->\s*', line)):
            out.append(line)
    return '\n'.join(out).strip('\n')


def links(text, repl):
    """Rewrite each markdown link outside a code span with repl."""
    parts = re.split(r'(`[^`\n]*`)', text)
    return ''.join(p if i % 2 else LINK.sub(repl, p) for i, p in enumerate(parts))


def main():
    draft, first, marker = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    runs = section(open(draft).read(), first)
    if not runs:
        print(marker)
        return
    summary = links(marker.removeprefix('> '), lambda m: f'<a href="{html.escape(m[2], quote=True)}">{m[1]}</a>')
    runs = links(runs, lambda m: m[0] if re.match(r'https?://', m[2]) else m[1])
    quoted = '\n'.join('> ' + l if l.strip() else '>' for l in runs.split('\n'))
    print(f'> <details><summary>{summary}</summary>\n>\n{quoted}\n>\n> </details>')


if __name__ == '__main__':
    main()
