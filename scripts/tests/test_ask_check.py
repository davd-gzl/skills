#!/usr/bin/env python3
# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
"""scripts/ask-check.py: a reply asking for a merge, push or post command is held once; any other reply,
an earlier question the user answered and the hook's own second stop go through."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / 'ask-check.py'


def say(text):
    return {'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': text}]}}


class Hook(unittest.TestCase):
    def run_hook(self, *rows, active=False):
        with tempfile.NamedTemporaryFile('w', suffix='.jsonl', delete=False) as t:
            t.write('\n'.join(json.dumps(r) for r in rows) + '\n')
        try:
            return subprocess.run([str(SCRIPT)], capture_output=True, text=True,
                                  input=json.dumps({'transcript_path': t.name, 'stop_hook_active': active}))
        finally:
            os.unlink(t.name)

    def test_a_reply_asking_for_a_publish_command_is_held(self):
        for reply in ('Both are reviewed.\nMerge both, #135 first?', 'Done.\nType `/ws:push` to send it.',
                      'The draft is ready.\nShall I post it?\nTL;DR: the draft waits.', 'Say `push` to send it.',
                      'Shall I get it merged?', 'Want me to open the PR?', 'Merge both? (#135 first)',
                      'Run `/ws:upload` for the clip.', '`/ws:push` sends both branches.',
                      'Confidence: 8/10\n`push`: push `x` to o/r\nLeft: nothing\nAll good',
                      'Reply `merge` to land #135.', 'If you want it landed, say merge.'):
            r = self.run_hook(say(reply))
            self.assertEqual(r.returncode, 2, reply)
            self.assertIn('recommend that command', r.stderr)

    def test_other_replies_go_through(self):
        for reply in ('The push went to the branch; nothing waits on you.', 'Which port does the server listen on?',
                      'Should we merge later?\n\nThe tests pass.\nThe docs are updated.\nNothing else changed.\n'
                      'The bodies are up.\nNothing waits.'):
            self.assertEqual(self.run_hook(say(reply)).returncode, 0, reply)

    def test_its_own_second_stop_and_an_answered_ask_go_through(self):
        self.assertEqual(self.run_hook(say('Merge both?'), active=True).returncode, 0)
        self.assertEqual(self.run_hook(say('Merge both?'), {'type': 'user', 'message': {'content': 'yes'}},
                                       say('Merged both; the branch is gone.')).returncode, 0)


if __name__ == '__main__':
    unittest.main()
