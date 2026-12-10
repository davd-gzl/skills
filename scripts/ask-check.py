#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""Stop hook: hold once a reply that asks the user for a command to merge, push or post, so the agent first
answers for itself whether it would recommend that command as the work stands.

    ask-check.py      reads the harness's Stop JSON on stdin

A reply asks where one of its last five non-blank lines names a `/ws:merge`, `/ws:push`, `/ws:post` or
`/ws:upload` command, opens on one of those words in backticks followed by a colon, as a closing block's
word line does, or holds a question mark or the word say, type, run or reply beside a publish: the word
merge, push, post or upload in any form, or opening a pull request. A line naming a publish it asks nothing
of, a report of a push done, goes through; a question about anything else that only shares a word costs one
held stop. The reply is the turn's, as reply-check.py's final_reply reads it from the transcript's tail. A
second stop in a row goes through, so the hook holds once and never loops. Exit 2 with the reason on stderr
where it holds, else 0.
"""
import importlib.util
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('reply_check', os.path.join(HERE, 'reply-check.py'))
reply_check = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(reply_check)

COMMAND = re.compile(r'/ws:(merge|push|post|upload)\b|^\W*`(merge|push|post|upload)\b[^`]*`:', re.I)
PUBLISH = re.compile(r'\b(merg|push|post|upload)\w*|\bopen\w* (the|a|its) (PR|pull request)', re.I)
ASKING = re.compile(r'\?|\b(say|type|run|reply)\b', re.I)


def asks(reply):
    lines = [l for l in reply.splitlines() if l.strip()][-5:]
    return any(COMMAND.search(l) or (ASKING.search(l) and PUBLISH.search(l)) for l in lines)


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
          ' set aside weighed, per *Claims* in skills/claims.md. Where you would not, fix what holds it or say'
          ' why instead of asking; where you would, or the reply asks for no such command, send it again'
          ' unchanged.', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main())
