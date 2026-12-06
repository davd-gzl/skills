#!/usr/bin/env python3
"""Write a round's args as a workflow script the review runner loads by path.

    ./scripts/workflows/args-script.py <out.js> <args.json> [<key>=<file.json> ...]

A workflow script reads no file, and the Workflow tool passes `args` inline, so a
launch that names args.json still has the parent retype every byte of it. The
runner's one door to a file is `workflow({scriptPath})`, which runs another
script and returns what it returns: this writes that script, args.json with each
<key>=<file.json> set from the file, `prior_checks=<scratch>/prior.json` for one.
Launch with `args: {"args_file": "<out.js>"}`; a key passed inline beside it wins
over the file's. Re-run it after any edit to args.json.
"""
import json
import sys


def main(argv):
    if len(argv) < 2 or argv[0].startswith('-'):
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2
    out, base, extra = argv[0], argv[1], argv[2:]
    args = json.load(open(base))
    for pair in extra:
        key, sep, path = pair.partition('=')
        if not sep or not key or not path:
            print(f'args-script: {pair}: expected <key>=<file.json>', file=sys.stderr)
            return 2
        args[key] = json.load(open(path))
    with open(out, 'w') as f:
        # meta is a pure literal, as the Workflow tool requires of every script; JSON is a JS expression.
        f.write("export const meta = { name: 'review-args', description: 'the args of one review round, for review-pipeline.js' }\n")
        f.write('return ' + json.dumps(args, indent=1) + '\n')
    print(f'args script at {out}; launch with args {{"args_file": "{out}"}}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
