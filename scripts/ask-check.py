#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Stop hook: hold once a reply that asks the user for a command to merge, push or post, so the agent first
answers for itself whether it would recommend that command as the work stands.

    ask-check.py      reads the harness's Stop JSON on stdin

A reply asks where one of its last three non-blank lines names `/ws:merge`, `/ws:push` or `/ws:post`, or
ends on a question mark and holds the word merge, push or post. The reply is the turn's, as reply-check.py's
final_reply reads it from the transcript's tail. A second stop in a row goes through, so the hook never
loops. Exit 2 with the reason on stderr where it holds, else 0.
"""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('reply_check', os.path.join(HERE, 'reply-check.py'))
reply_check = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(reply_check)

COMMAND = re.compile(r'/ws:(merge|push|post)\b')
WORD = re.compile(r'\b(merge|merging|push|pushing|post|posting)\b', re.I)


def asks(reply):
    lines = [l.rstrip(' *_`)>') for l in reply.splitlines() if l.strip()][-3:]
    return any(COMMAND.search(l) or (l.endswith('?') and WORD.search(l)) for l in lines)


def main():
    try:
        event = json.load(sys.stdin)
        if event.get('stop_hook_active') or not event.get('transcript_path'):
            return 0
        reply = reply_check.final_reply(event['transcript_path'])[0]
    except (OSError, ValueError):
        return 0
    if not asks(reply):
        return 0
    print('This reply asks the user for a command that merges, pushes or posts. Before it goes, answer for'
          ' yourself whether you would recommend that command as the work stands, every finding of this turn'
          ' set aside weighed, per the second bullet of skills/claims.md. Where you would not, fix what holds it'
          ' or say why instead of asking; where you would, send the reply again unchanged.', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
