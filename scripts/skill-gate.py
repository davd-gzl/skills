#!/usr/bin/env python3
"""The publish gate.

NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.

A command that would push, post, merge, close, delete, mark ready or force-push is
refused unless the user typed its slash command in the turn, per skills/shortcuts.md;
so is a commit whose identity is set by hand. A pre-commit hook refuses a gitlink no
remote holds and a workflow script that does not parse. Reading a skill before writing
its artifact is a rule, not something this gate checks.

  ./scripts/skill-gate.py hook-claude   Claude Code PreToolUse adapter on Bash, hook JSON on stdin:
                                        exit 2 with the reason on a refused command
  ./scripts/skill-gate.py pre-commit    the refusals on the commit staged in the repo at cwd

Another harness wires its before-command hook to `hook-claude` when its payload carries
tool_name and tool_input the same way. The commit hook holds without any harness.

Lives in the skills repository as scripts/skill-gate.py; a workspace mounting it at skills/
wires its hooks to skills/scripts/skill-gate.py, or keeps a shim at scripts/skill-gate.py.
"""

import datetime
import json
import os
import re
import shutil
import shlex
import subprocess
import sys
import urllib.parse
from pathlib import Path

WRAPPERS = {'command', 'exec', 'sudo', 'env', 'nice', 'timeout', 'nohup', 'xargs', 'setsid'}
SHELLS = {'bash', 'sh', 'zsh', 'dash'}
HEREDOC = re.compile(r'(?<!<)<<(?!<)-?\s*([\'"]?)(\w+)\1')


def root():
    """The workspace: SKILL_GATE_ROOT, else the nearest ancestor holding an AGENTS.md and the skills/ this file lives in."""
    env = os.environ.get('SKILL_GATE_ROOT')
    if env:
        return Path(env)
    here = Path(__file__).resolve()
    for d in here.parents:
        if (d / 'AGENTS.md').is_file() and (d / 'skills').is_dir():
            return d
    return here.parent.parent


def _git(cwd, *args):
    return subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, check=True).stdout


def cmd_pre_commit(cwd):
    top = Path(_git(cwd, 'rev-parse', '--show-toplevel').strip())
    staged = [line for line in _git(cwd, 'diff', '--cached', '--name-only', '--diff-filter=ACMR').splitlines() if line]
    refused = runner_parse_errors(top, staged) + unpushed_gitlinks(top, cwd)
    for line in refused:
        print(f'refused: {line}', file=sys.stderr)
    return 1 if refused else 0


def runner_parse_errors(top, staged):
    """A staged workflow script that does not parse, wrapped as the async function body the harness runs it as: a bare
    backtick in a prompt string once shipped and every launch died before an agent ran, and `node --check` on the raw
    file fails on the top-level return a healthy script carries. Nothing is checked when node is absent."""
    scripts = [p for p in staged if p.startswith('scripts/workflows/') and p.endswith('.js')]
    if not scripts or shutil.which('node') is None:
        return []
    out = []
    for p in scripts:
        src = (top / p).read_text()
        wrapped = '(async()=>{' + re.sub(r'^export const meta', 'const meta', src, count=1, flags=re.M) + '})'
        run = subprocess.run(['node', '-e', 'new (require("vm").Script)(require("fs").readFileSync(0, "utf8"))'],
                             input=wrapped, capture_output=True, text=True)
        if run.returncode != 0:
            first = next((l for l in run.stderr.splitlines() if l.strip()), 'syntax error')
            out.append(f'{p} does not parse as a workflow script: {first.strip()}')
    return out


def _own_repo_env():
    """The environment minus every variable that ties git to the repository at hand, as `git rev-parse --local-env-vars`
    lists them: a hook in a linked worktree gets an absolute GIT_DIR, and a `git -C <submodule>` under it reads the
    parent's object store."""
    local = set(subprocess.run(['git', 'rev-parse', '--local-env-vars'], capture_output=True, text=True).stdout.split())
    local = local or {'GIT_DIR', 'GIT_INDEX_FILE', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_OBJECT_DIRECTORY'}
    return {k: v for k, v in os.environ.items() if k not in local}


def unpushed_gitlinks(top, cwd):
    """A staged submodule pointer at a commit no remote branch of that submodule holds: a clone cannot resolve it and
    every later push of this repository is refused over it, so the submodule is pushed first."""
    out = []
    env = _own_repo_env()
    for line in _git(cwd, 'diff', '--cached', '--raw').splitlines():
        parts = line.split('\t')
        if len(parts) != 2 or not parts[0].startswith(':'):
            continue
        meta, path = parts[0].split(), parts[1]
        if len(meta) < 4 or meta[1] != '160000':
            continue
        sha = meta[3]
        sub = top / path
        if not (sub / '.git').exists():
            continue
        def held():
            r = subprocess.run(['git', '-C', str(sub), 'branch', '-r', '--contains', sha], capture_output=True, text=True,
                               env=env)
            return r.returncode == 0 and r.stdout.strip()
        if held():
            continue
        # A fresh worktree's submodule carries the remote-tracking refs of its clone, stale until fetched.
        # Bounded and non-interactive: the hook runs on every commit, network or not.
        quiet = {**env, 'GIT_TERMINAL_PROMPT': '0', 'GIT_SSH_COMMAND': 'ssh -o BatchMode=yes -o ConnectTimeout=10'}
        try:
            subprocess.run(['git', '-C', str(sub), 'fetch', '-q', 'origin'], capture_output=True, env=quiet,
                           stdin=subprocess.DEVNULL, timeout=20)
        except subprocess.TimeoutExpired:
            pass
        if not held():
            out.append(f'{path} points at {sha[:9]}, which no remote branch of that submodule holds: push the submodule '
                       'first, or fetch it where the push already landed')
    return out


# What the user typed this turn: the prompt that opened it and every message queued into it
# while it ran. A publish, a push outside the standing list and a forced push each wait for
# their word there, per Invariants 1, 2, 3 and 8 of skills/core.md.
#
# This is a net for an honest agent's slip, read from the command's text, and never a sandbox: a
# shell can send a push in more forms than a reading can follow, a script generated at run time
# for one. Where the reading cannot place a push it asks for the word; the words themselves, in
# consent.md and the workspace's standing words, stay the control.
NOT_TYPED = ('<task-notification', '<command-', '<local-command-', '<system-reminder', '[SYSTEM NOTIFICATION',
             'Another Claude session sent a message:', '<cross-session-message', '<side-sessions-event',
             '<ci-monitor-event', 'Background (from the session that started this one)')
LEADING_REMINDERS = re.compile(r'\s*(?:<system-reminder>.*?</system-reminder>\s*)+', re.S)
COMMAND = '\x1f'  # opens the line turn_text writes for a typed slash command, a character no keyboard types
UNTYPED = '\x0e'  # opens a line turn_text keeps from a message nobody typed, whose prose gives no word; no line break
COMMAND_NAME = re.compile(r'<command-name>(/[\w:-]+)</command-name>')
COMMAND_ARGS = re.compile(r'<command-args>(.*?)</command-args>', re.S)
COMMAND_TAGS = re.compile(r'(?:\s*<command-(message|name|args)>.*?</command-\1>)+\s*', re.S)


def _rows(transcript):
    """The transcript's rows and their raw lines, or None when it cannot be read."""
    try:
        lines = open(transcript, encoding='utf-8', errors='replace').read().split('\n')
    except (OSError, TypeError):
        return None
    rows, raws = [], []
    for line in lines:
        line = line.strip().strip('\x00')
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
            raws.append(line)
    return rows, raws


def _start(e):
    """What the user typed to open a turn at this row, or None where the row opens none."""
    if e.get('type') == 'user' and not e.get('isMeta') and not e.get('isCompactSummary'):
        return _said(e)
    return None


def _queued(e):
    """What the user typed while a turn ran, queued at this row, or None."""
    a = e.get('attachment') or {}
    if e.get('type') == 'attachment' and a.get('type') == 'queued_command' and (a.get('origin') or {}).get('kind') == 'human':
        queued = str(a.get('prompt', '')).replace(COMMAND, '').replace(UNTYPED, '')
        return COMMAND + ' '.join(queued.split()) if queued.startswith('/') else queued
    return None


def turn_text(transcript, read=None):
    """The user's typed text this turn, or None when the transcript cannot be read; `read` is its _rows, read already."""
    read = read or _rows(transcript)
    if read is None:
        return None
    rows, raws = read
    starts = [(i, typed) for i, e in enumerate(rows) if (typed := _start(e)) is not None]
    if not starts:
        return ''
    # A turn the API killed never finished: a retry typed after it resumes that turn, so the
    # words given there still hold, however many retries it took. A question asked while the
    # request's work still runs ends no word either, per skills/consent.md.
    k = len(starts) - 1
    while k > 0 and (RETRY.match(starts[k][1]) and _died(rows[starts[k - 1][0]:starts[k][0]])
                     or _status_question(starts[k][1]) and _still_running(rows, raws, starts[k][0])):
        k -= 1
    parts = []
    for n, (start, first) in enumerate(starts[k:], k):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(rows)
        # Prose gives a word only where the user typed it: a session's prompt, a subagent's, a compaction summary and an
        # SDK start carry no human origin, so their lines but the slash command ones open on UNTYPED.
        human = (rows[start].get('origin') or {}).get('kind') == 'human' and not rows[start].get('isSidechain')
        parts.append(first if human else '\n'.join(x if x.startswith(COMMAND) else UNTYPED + x for x in first.splitlines()))
        parts += [q for e in rows[start + 1:end] if (q := _queued(e)) is not None]
    return '\n'.join(parts)


# A review the user started with `/ws:review ai <target>` posts its round's draft whatever the user types since, until
# a later `/ws:review` of that target without `ai`, per skills/commands/ws/review.md: a post-review.sh call needs
# `post`, or that word for a draft of such a target's latest round.
POST_REVIEW_VALUES = {'--args', '--band', '--only', '--preface', '--words', '--link', '--event'}
# review-start.sh's own options that take a value, read past before its words, as the script reads them.
REVIEW_START_VALUES = {'--model', '--profile', '--guarantees', '--expect-head', '--base', '--output-root'}
# Read as review-start.sh reads a target, so every review it runs is seen: a URL anywhere in the word, or the short form.
REVIEW_TARGET = re.compile(r'(?i)github\.com/([\w.-]+)/([\w.-]+)/pull/(\d+)|^([\w.-]+)/([\w.-]+)#(\d+)$')
# Read as post-review.sh reads line 1, the last link on it.
DRAFT_TARGET = re.compile(r'^# .*\[#[0-9]+\]\(https://github\.com/([^/]+)/([^/]+)/pull/([0-9]+)\)')


def _target(word):
    """`owner/repo#n`, lowercased, from a pull request's URL or its short form, else ''."""
    m = REVIEW_TARGET.search(word)
    return f'{(m[1] or m[4]).lower()}/{(m[2] or m[5]).lower()}#{m[3] or m[6]}' if m else ''


def _stamp(e):
    """A row's time in seconds since the epoch, 0 where it carries none."""
    try:
        return datetime.datetime.fromisoformat(str(e.get('timestamp'))).timestamp()
    except ValueError:
        return 0.0


def _review_words(words):
    """The leading flags of a review's words, lowercased, and the target the first other word names, else ''."""
    led, n = _lead('review', words)
    return led, _target(words[n].strip('\'"')) if len(words) > n else ''


def _review_start_targets(cmd):
    """The targets a command runs `review-start.sh [<option> <value>]... <flags with ai> <target>` on, a round it starts: no
    --help, no `plan`, and the target its last word, as the script reads it. A line only naming the script holds none."""
    found = []
    for part in re.split(r'&&|\|\||[;|\n]', _strip_heredocs(cmd).replace('\\\n', ' ')):
        try:
            t = shlex.split(part)
        except ValueError:
            continue
        t = t[1:] if t[:1] and t[0] in SHELLS else t
        if not t or os.path.basename(t[0]) != 'review-start.sh':
            continue
        words = t[1:]
        while words:
            if words[0] in ('--past-ceiling', '--design-heard'):
                words = words[1:]
            elif words[0] in REVIEW_START_VALUES and len(words) > 1 and words[1] and not words[1].startswith('-'):
                words = words[2:]
            elif words[0] == '--harness' and len(words) > 1 and words[1] in ('opencode', 'claude', 'vibe', 'codex'):
                words = words[2:]
            else:
                break
        led, n = _lead('review', words, values=False)
        target = _target(words[n]) if len(words) == n + 1 else ''
        if 'ai' in led and 'plan' not in led and target:
            found.append(target)
    return found


def _refused_calls(rows):
    """The ids of tool calls whose result came back as an error, a call the user rejected included."""
    refused = set()
    for e in rows:
        content = (e.get('message') or {}).get('content')
        if e.get('type') == 'user' and isinstance(content, list):
            refused |= {b.get('tool_use_id') for b in content
                        if isinstance(b, dict) and b.get('type') == 'tool_result' and b.get('is_error')}
    return refused


def review_ai_targets(rows):
    """Each target the session's `review ai` word holds, with the time it took hold, read from the transcript's rows.
    `ai` holds the target alone, the first word past the flags; a `/ws:review` without it ends the word for every word
    that reads as a target, a condition after the target included. `review ai all` holds each target the session then
    starts a round on with `ai`, from that call's time, a call that failed or was rejected aside; a `review all` without
    `ai` ends every word."""
    held, every, refused = {}, None, _refused_calls(rows)
    for e in rows:
        if e.get('isSidechain'):
            continue
        typed = _start(e)
        for line in (typed if typed is not None else _queued(e) or '').splitlines():
            name, *args = line[len(COMMAND):].split() if line.startswith(COMMAND) else ['']
            if _command(name.lower()) != 'review':
                continue
            led, target = _review_words(args)
            if 'ai' not in led and 'all' in led:
                held.clear()
                every = None
            elif 'ai' not in led:
                for t in filter(None, map(_target, args)):
                    held.pop(t, None)
            elif target:
                held[target] = _stamp(e)
            elif 'all' in led:
                every = _stamp(e)
        content = (e.get('message') or {}).get('content')
        if every is not None and e.get('type') == 'assistant' and isinstance(content, list):
            for b in content:
                if isinstance(b, dict) and b.get('type') == 'tool_use' and b.get('name') == 'Bash' \
                        and b.get('id') not in refused:
                    held.update(dict.fromkeys(_review_start_targets(str((b.get('input') or {}).get('command', ''))),
                                              _stamp(e)))
    return held


def _post_review_draft(t, cwd):
    """The absolute path of the draft a post-review.sh call names, or ''."""
    for i, x in enumerate(t[1:], 1):
        if not x.startswith('-') and t[i - 1] not in POST_REVIEW_VALUES:
            return os.path.normpath(os.path.join(cwd or os.getcwd(), os.path.expanduser(x)))
    return ''


def _round_draft(draft):
    """The `owner/repo#n` line 1 links and the draft's time, for the workspace's
    `projects/<repo>/reviews/<slug>/<n>-<sha>/comment_<model>.md` of the target's latest round where no draft beside it
    is posted yet, else None: the word covers one post, and a head takes one review."""
    draft = os.path.realpath(draft)
    here = os.path.dirname(draft)
    n = re.match(r'(\d+)-', os.path.basename(here))
    try:
        parts = Path(draft).relative_to(root().resolve() / 'projects').parts
    except ValueError:
        return None
    if not (n and len(parts) == 5 and parts[1] == 'reviews' and re.fullmatch(r'comment_.+\.md', parts[4])):
        return None
    try:
        rounds = [int(m[1]) for d in os.listdir(os.path.dirname(here)) if (m := re.match(r'(\d+)-', d))]
        posted = any(re.search(r'(?m)^Posted:', Path(here, f).read_text(encoding='utf-8', errors='replace'))
                     for f in os.listdir(here) if re.fullmatch(r'comment_.+\.md', f))
        with open(draft, encoding='utf-8', errors='replace') as f:
            m = DRAFT_TARGET.match(f.readline())
        when = os.path.getmtime(draft)
    except OSError:
        return None
    if posted or not m or int(n[1]) != max(rounds):
        return None
    return f'{m[1].lower()}/{m[2].lower()}#{m[3]}', when


def held_reviews(reviews, rows):
    """The needs the session's `review ai` word fills: of the post-review.sh calls (need index, draft, --as-ai), one
    alone on its line, since two drafts both read as unposted, whose draft is of the latest round of a target the word
    holds and was written after it took hold."""
    if len(reviews) != 1:
        return set()
    (i, draft, _), = reviews
    found = draft and _round_draft(draft)
    if not found:
        return set()
    targets = review_ai_targets(rows)
    return {i} if found[0] in targets and found[1] >= targets[found[0]] else set()


RETRY = re.compile(r'(?i)^\s*(try again|retry)\W*$')


def _died(rows):
    """The turn these rows hold ended on an API error rather than a reply."""
    last = next((e for e in reversed(rows) if e.get('type') == 'assistant'), None)
    return bool(last and last.get('isApiErrorMessage'))


# A question about the work in flight: one line, ending on `?` or opening on a word that asks.
ASKS = re.compile(r'(?i)(?:why|what|how|did|does|is|are|where|when|wyd|hello|status|all good|ag|still)\b')
NOTIFIED = re.compile(r'<task-id>([\w-]+)</task-id>|<agent-message from="([\w-]+)"')


def _status_question(text):
    t = text.strip()
    return bool(t) and '\n' not in t and (t.endswith('?') or bool(ASKS.match(t)))


def _still_running(rows, raws, at):
    """Work launched before row `at` reports after it: a notification names a task an earlier row holds."""
    for e in rows[at + 1:]:
        for task in _notified(e):
            if any(task in r for r in raws[:at]):
                return True
    return False


def _notified(e):
    """The tasks a harness notification names; a typed message and a tool result name none."""
    a = e.get('attachment') or {}
    if e.get('type') == 'attachment' and a.get('type') == 'queued_command':
        if (a.get('origin') or {}).get('kind') == 'human':
            return []
        text = str(a.get('prompt', ''))
    elif e.get('type') == 'user':
        if _said(e) is not None:
            return []
        text = _typed(e) or ''
    else:
        return []
    return [x or y for x, y in NOTIFIED.findall(text)]


def _said(e):
    """What the user typed in a user entry, past the reminders the app puts in front of it; None where nobody typed."""
    text = _typed(e)
    if text is None:
        return None
    lead = LEADING_REMINDERS.match(text)
    if lead:
        # A session's message or an event follows a reminder too, and only the human origin tells them apart.
        if (e.get('origin') or {}).get('kind') != 'human' or lead.end() == len(text):
            return None
        text = text[lead.end():]
    # A slash command the user typed reaches the transcript as tags, which turn_text keeps as one COMMAND line; tags
    # it cannot read still open a turn, which then gives nothing, and another session's never count.
    if text.lstrip().startswith('<command-'):
        name = COMMAND_NAME.search(text) if COMMAND_TAGS.fullmatch(text) else None
        if not name or (e.get('origin') or {}).get('kind') not in (None, 'human'):
            return ''
        args = COMMAND_ARGS.search(text)
        return COMMAND + name.group(1) + ' ' + ' '.join((args.group(1) if args else '').split())
    return None if text.lstrip().startswith(NOT_TYPED) else text.replace(COMMAND, '').replace(UNTYPED, '')


def _typed(e):
    """A user entry's typed text: a string, or the text blocks of a list holding no tool result."""
    c = (e.get('message') or {}).get('content')
    if isinstance(c, str):
        return c
    if isinstance(c, list) and c and not any(isinstance(b, dict) and b.get('type') == 'tool_result' for b in c):
        return '\n'.join(b.get('text', '') for b in c if isinstance(b, dict) and b.get('type') == 'text')
    return None


# The slash commands that give the gate's words, per skills/shortcuts.md, each under the NAMESPACE that
# commands/<namespace>/ gives it; typed prose gives only the PROSE verbs below. Each leading argument that is one of the command's FLAGS,
# the arguments its file lists, gives its words too, and the first other word, a target, ends them:
# `/ws:push delete` pushes and deletes, `/ws:review ai o/r#5` posts, `/ws:fix merge conflict` merges nothing.
# `/ws:push` pushes what the closing block named and posts nothing; `/ws:post` pushes what its draft links, then posts.
NAMESPACE = 'ws:'
COMMANDS = {
    'push': {'push'}, 'post': {'post', 'push'}, 'upload': {'upload'}, 'merge': {'merge', 'ready'}, 'close': {'close'},
    'delete': {'delete'}, 'ready': {'ready'}, 'review': set(), 'fix': set(),
}
FLAGS = {
    'push': {'review': set(), 'loop': set(), 'force': {'force'},
             **{w: {w} for w in ('delete', 'close', 'ready')}, 'merge': {'merge', 'ready'}},
    'post': {'ai': {'ai'}, 'all': set()},
    'review': {'ai': {'post', 'ai'}, **dict.fromkeys(('quick', 'lean', 'normal', 'full', 'medium', 'high', 'xhigh', 'tight', 'standard',
                                                'wide', 'light', 'heavy', 'mistral', 'all', 'plan', 'branch', 'public'), set())},
    'fix': {'ai': {'push', 'post'}, 'quick': {'push', 'post', 'own-merge'}},
}
# A leading option that takes one value gives no word, and the gate reads past it and its value before the first flag, as
# commands/ws/review.md places it: `/ws:review --profile local ai o/r#5` posts. One after a flag, with no value, or with a
# value read as an option ends the leading arguments.
VALUE_FLAGS = {'review': {'--profile', '--guarantees'}}
# own-merge allows a plain `gh pr merge` on a repository the user's login owns and nothing else a merge word allows:
# no push, no --auto, no --admin, no branch delete. It holds only beside the command's leading arguments listed here.
PINNED_MERGE_BESIDE = {'fix': {'quick'}}


def _command(word):
    """A command's name without its slash and namespace; a name outside the namespace is no command."""
    word = word[1:] if word.startswith('/') else word
    return word[len(NAMESPACE):] if word.startswith(NAMESPACE) else ''


def _lead(name, args, values=True):
    """A command's leading arguments, lowercased, each one of its FLAGS, up to the first other word, and how many of
    args they span, each VALUE_FLAGS option before the first flag and its value included; values=False reads none."""
    led, n = [], 0
    while n < len(args):
        a = args[n].lower()
        if values and not led and a in VALUE_FLAGS.get(name, set()):
            if n + 1 >= len(args) or args[n + 1].startswith('-'):
                break
            n += 2
        elif a in FLAGS.get(name, {}):
            led.append(a)
            n += 1
        else:
            break
    return led, n


def _leading(name, args):
    """A command's leading arguments, lowercased, each one of its FLAGS, up to the first other word."""
    return _lead(name, args)[0]


# Prose the user typed naming a publish gives what its command gives, per Invariant 2 of skills/core.md: `post it`,
# `push`, `merge 247`. Only these three verbs: `edit the file` or `delete the temp file` names no publish. A bare yes
# gives nothing, and neither does a verb in a question, after a negation or a `before` in its sentence, after an
# article (`the merge conflict`), or in what the user quotes: pasted content, a `>` line, a code span or a quoted
# string. Leaning the other way is the design: a missed word asks again, a wrong one publishes.
PROSE = {w: COMMANDS[w] for w in ('post', 'push', 'merge')}
PROSE_VERB = re.compile(r"(?i)(?<![\w'’/.:-])(" + '|'.join(PROSE) + r")(?![\w'’/.-])")
NOT_ASKED = re.compile(r"(?i)\b(?:don['’]?t|do\s+not|never|not|no|nothing|nor|neither|can['’]?t|cannot|won['’]?t|"
                       r"shouldn['’]?t|wouldn['’]?t|avoid|hold\s+off|wait|stop|before|until|unless|without|instead)\b")
NOUN = re.compile(r"(?i)\b(?:the|a|an|this|that|my|your|its|our|their|any|each|every)\s+$")
QUESTION = re.compile(r"(?i)^\W*(?:who|what|why|how|when|where|which|whether|if|did|does|is|are|was|were|has|have|"
                      r"should|would|could)\b")
QUOTED = re.compile(r'<pasted_content\b([^>]*)>.*?(?:</pasted_content\1>|\Z)|^[ \t]*>.*$|`[^`\n]*`|"[^"\n]*"|“[^”\n]*”',
                    re.S | re.M | re.I)
SENTENCE = re.compile(r'(?<=[.!?;])\s+|\n\s*\n')


def prose_words(text):
    """The words the user's own prose gives, per PROSE: each verb asked for in a sentence that is no question."""
    given = set()
    for sentence in SENTENCE.split(QUOTED.sub(' ', text)):
        if sentence.rstrip().endswith('?') or QUESTION.match(sentence):
            continue
        given.update(*(PROSE[m[1].lower()] for m in PROSE_VERB.finditer(sentence)
                       if not NOT_ASKED.search(sentence[:m.start()]) and not NOUN.search(sentence[:m.start()])))
    return given


def command_words(text):
    """The gate's words the turn gives: its slash commands, read from the lines turn_text marks with COMMAND, and the
    publish verbs its typed prose names."""
    lines = text.splitlines()
    given = prose_words('\n'.join(line for line in lines if not line.startswith((COMMAND, UNTYPED))))
    for line in lines:
        if line.startswith(COMMAND):
            name, *args = line[len(COMMAND):].lower().split() or ['']
            name = _command(name)
            if name not in COMMANDS:
                continue
            led, n = _lead(name, args)
            words = set(COMMANDS[name]).union(*(FLAGS[name][a] for a in led))
            # `/ws:fix quick` merges the fix it finishes: beside another argument or a `set` it merges nothing.
            if set(led) - PINNED_MERGE_BESIDE.get(name, set()) or args[n:n + 1] == ['set']:
                words -= {'own-merge'}
            given |= words
    return given


def gives_force(text):
    """The turn approves a forced push: `/ws:push force`."""
    return 'force' in command_words(text)


def gives(text, word):
    """The turn gives the word: one of its slash commands or its prose verbs gives it."""
    return word in command_words(text)


# A Co-authored-by trailer is refused only where it names a model or a bot: a human reviewer whose
# fix a commit applies is credited with one, per *Commit identity* in skills/git.md.
MARKER = re.compile(r'(?i)co-authored-by:[^\n"]*(?:claude|anthropic|copilot|openai|chatgpt|gemini|\bai\b|\[bot\])'
                    r'|generated with \[?claude|assisted by ai|\U0001F916')
SHELL_LEAD = {'do', 'then', 'else', 'elif', 'if', 'while', 'until', '{', '(', '!', 'and', 'or', 'not'}
RUNNERS = {'bash', 'sh', 'zsh', 'fish', 'python', 'python3'}
# A wrapper and the options it takes a value for; its first bare word after them may be its own argument.
WRAPPERS = {'timeout': ({'-s', '--signal', '-k', '--kill-after'}, 1), 'nice': ({'-n', '--adjustment'}, 0),
            'sudo': ({'-u', '-g', '-C', '-h', '-p', '-U'}, 0), 'env': ({'-u', '--unset', '-C', '--chdir'}, 0),
            'xargs': ({'-I', '-L', '-n', '-P', '-d', '-E', '-s', '-a'}, 0), 'time': ({'-f', '-o'}, 0),
            'stdbuf': ({'-i', '-o', '-e'}, 0), 'nohup': (set(), 0), 'exec': ({'-a'}, 0), 'command': (set(), 0)}


SHELLS = {'bash', 'sh', 'zsh', 'fish', 'dash'}
POST_SCRIPTS = {'post', 'post-review.sh', 'post-replies', 'post-fix.sh', 'post-pr-review.py', 'pr-body-apply', 'renote'}


def _names(cmd):
    """The shell variables a line assigns, NAME=value, for filling a path or a repository."""
    return dict(re.findall(r'(?:^|[\s;&|(])([A-Za-z_][A-Za-z0-9_]*)=["\']?([^\s;&|()"\']+)', cmd))


def _fill(v, names):
    for _ in range(4):
        v = re.sub(r'\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?', lambda m: names.get(m.group(1), os.environ.get(m.group(1), m.group(0))), v)
    return os.path.expanduser(v.strip('"\''))


def _shell_script(cmd, path, cwd=None):
    """What a shell runs from a file or from stdin: the file, the heredoc this line writes into it,
    or the heredoc fed straight to the shell. The workspace's own scripts/ are its tooling, governed
    by their own words, and are not read."""
    names = _names(cmd)
    if path:
        full = os.path.realpath(os.path.join(cwd or os.getcwd(), _fill(path, names)))
        tooling = [str(root() / 'scripts'), str(root() / 'skills' / 'scripts')]
        if any(full.startswith(d + os.sep) for d in tooling):
            return None
        try:
            if os.path.isfile(full):
                return _to_exit(open(full, encoding='utf-8', errors='replace').read())
        except (OSError, ValueError):
            pass
        for m in re.finditer(r'>\s*(\S+)\s*<<-?\s*([\'"]?)(\w+)\2.*?\n(.*?)\n\s*\3\b', cmd, re.S):
            if os.path.realpath(os.path.join(cwd or os.getcwd(), _fill(m.group(1), names))) == full:
                return _to_exit(m.group(4))
        return None
    bodies = [m.group(4) for m in re.finditer(r'\b(bash|sh|zsh|dash)\b[^\n]*?<<-?\s*([\'"]?)(\w+)\2.*?\n(.*?)\n\s*\3\b', cmd, re.S)]
    return '\n'.join(bodies) or None


def _to_exit(script):
    """A script up to its first top-level exit: what follows it never runs as shell."""
    m = re.search(r'^exit\b.*$', script, re.M)
    return script[:m.start()] if m else script


def _strip_heredocs(cmd):
    out, lines, i = [], cmd.split('\n'), 0
    while i < len(lines):
        out.append(lines[i])
        m = HEREDOC.search(lines[i])
        i += 1
        if m:
            while i < len(lines) and lines[i].strip() != m.group(2):
                i += 1
            i += 1
    return '\n'.join(out)


def _split(cmd, ops=False):
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=';&|\n()<>')
    lex.whitespace = ' \t\r'
    lex.whitespace_split = True
    seg = []
    try:
        for tok in lex:
            if tok and set(tok) <= set(';&|\n()'):
                if seg:
                    yield seg
                seg = []
                if ops:
                    for ch in tok:
                        if ch in '()':
                            yield ['\x00' + ch]
            else:
                seg.append(tok)
    except ValueError:
        for line in cmd.split('\n'):
            for part in re.split(r'&&|\|\||;|\||\(|\)', line):
                if part.split():
                    yield part.split()
        return
    if seg:
        yield seg


def _shell_files(t):
    """A shell's operands past its options: -o, -O, +o and +O take a value, and so does a cluster ending in o or O."""
    out, i = [], 1
    while i < len(t):
        x = t[i]
        if x in ('-o', '+o', '-O', '+O') or re.match(r'^[-+][A-Za-z]*[oO]$', x):
            i += 2
            continue
        if not x.startswith(('-', '+')):
            out.append(x)
        i += 1
    return out


def _segments(cmd, depth=0, ops=False, cwd=None, collect=None):
    """The simple commands of a shell line: heredoc bodies dropped, split outside quotes, a leading
    keyword, environment assignment or $( stripped, and a `bash -c` string read as its own line."""
    here = cwd
    for t in _split(_strip_heredocs(cmd), ops):
        if t and t[0].startswith('\x00'):
            yield t
            continue
        if len(t) >= 2 and t[0] in ('cd', 'pushd') and here:
            here = os.path.join(here, _fill(t[1], _names(cmd)))
        t = [x.rstrip('$').lstrip('`') for x in t]
        t = [x for x in t if x]
        while t:
            head = os.path.basename(t[0])
            if t[0] in SHELL_LEAD or re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', t[0]):
                t = t[1:]
            elif head in WRAPPERS:
                takes, bare = WRAPPERS[head]
                i = 1
                while i < len(t) and (t[i].startswith('-') or re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', t[i])):
                    i += 2 if t[i] in takes else 1
                t = t[i + bare:]
            else:
                break
        kept, drop = [], False
        for x in t:
            if drop:
                drop = False
            elif x and set(x) <= set('<>&-') and ('<' in x or '>' in x):
                # A redirection: the operator, its target and a file-descriptor number before it.
                if kept and kept[-1].isdigit():
                    kept.pop()
                drop = True
            else:
                kept.append(x)
        t = kept
        if not t:
            continue
        files = _shell_files(t) if os.path.basename(t[0]) in SHELLS else [x for x in t[1:] if not x.startswith('-')]
        if os.path.basename(t[0]) in SHELLS and any(re.match(r'^-[A-Za-z]*n[A-Za-z]*$', x) for x in t[1:]):
            continue  # -n reads a script for syntax and runs nothing
        if os.path.basename(t[0]) in SHELLS and files and os.path.basename(files[0]) in POST_SCRIPTS:
            t = t[t.index(files[0]):]
        elif os.path.basename(t[0]) in SHELLS and depth < 3 and not any(re.match(r'^-[A-Za-z]*c[A-Za-z]*$', x) for x in t[1:]):
            if any(re.match(r'^-[A-Za-z]*n[A-Za-z]*$', x) for x in t[1:]):
                continue  # -n reads the script for syntax and runs nothing
            script = _shell_script(cmd, files[0] if files else None, here)
            if script:
                if collect is not None:
                    collect.append(script)
                # A script runs in a shell of its own: its cd ends with it.
                if ops:
                    yield ['\x00(']
                yield from _segments(script, depth + 1, ops, here, collect)
                if ops:
                    yield ['\x00)']
            continue
        if t[0] == 'eval' and depth < 3:
            yield from _segments(' '.join(t[1:]), depth + 1)
            continue
        if os.path.basename(t[0]) in RUNNERS and depth < 3:
            i, script = 1, None
            while i < len(t) and t[i].startswith(('-', '+')):
                if t[i] in ('-o', '+o', '-O', '+O') or re.match(r'^[-+][A-Za-z]*[oO]$', t[i]):
                    i += 2
                    continue
                if re.match(r'^-[A-Za-z]*c[A-Za-z]*$', t[i]) and i + 1 < len(t):
                    script = t[i + 1]
                    break
                i += 1
            if script is not None:
                yield from _segments(script, depth + 1, ops)
                continue
        if os.path.basename(t[0]) in RUNNERS and len(t) > 1 and not t[1].startswith('-'):
            t = t[1:]
        t[0] = os.path.basename(t[0]) if t[0].endswith(('/gh', '/git')) else t[0]
        yield t


def _dry(tokens):
    return any(x in ('--dry-run', '--help', '-h', '--list') for x in tokens)


# gh's built-in groups holding a verb this gate waits on: cobra reads their help flag before it runs
# anything, where an alias or an extension takes its arguments raw. -h is the homepage on repo create
# and repo edit, so there only --help is.
GH_HELP_GROUPS = {'pr', 'issue', 'release', 'gist', 'repo', 'api', 'alias', 'cache', 'codespace', 'gpg-key',
                  'label', 'project', 'run', 'secret', 'ssh-key', 'variable'}


def _gh_help(t, r, line):
    """Whether a gh verb only prints its help: the help flag last, after a token no flag takes as its value, no `--`,
    and every token, read before any variable is filled, a literal the shell leaves as written: a glob, a brace, a
    variable or a quote may become a flag taking the help flag as its value, a later `--help=false` cancels it, and
    xargs, parallel or find -exec on the line append or substitute arguments the gate never sees."""
    if r[0] not in GH_HELP_GROUPS or re.search(r'\b(?:xargs|parallel)\b|-exec(?:dir)?\b', line):
        return False
    flags = ('--help',) if (r[0], r[1]) in {('repo', 'create'), ('repo', 'edit')} else ('--help', '-h')
    return (t[-1] in flags and '--' not in t and not t[-2].startswith('-')
            and all(re.fullmatch(r'[A-Za-z0-9_./:%+,=@-]+', x) for x in t))


def _git_sub(t):
    """git's subcommand, past -C <dir>, -c <k=v> and other global options."""
    i = 1
    while i < len(t) and t[i].startswith('-'):
        i += 2 if t[i] in ('-C', '-c', '--git-dir', '--work-tree', '--namespace') else 1
    return (t[i], i) if i < len(t) else (None, i)


def _gh_verb(t):
    """gh's two-word verb past -R <repo> and other global flags."""
    rest, i = [], 1
    while i < len(t):
        if t[i] in ('-R', '--repo', '--hostname'):
            i += 2
            continue
        # The joined forms, `--repo=x` and `-Rx`, carry their value in the same word.
        if t[i].startswith(('--repo=', '--hostname=')) or (t[i].startswith('-R') and len(t[i]) > 2):
            i += 1
            continue
        rest.append(t[i])
        i += 1
    return rest


def _field_values(t):
    out = []
    for i, x in enumerate(t):
        if x in ('-f', '-F', '--field', '--raw-field') and i + 1 < len(t):
            out.append(t[i + 1])
        elif x.startswith(('-f', '-F')) and len(x) > 2 and not x.startswith('--'):
            out.append(x[2:])
        elif x.startswith(('--field=', '--raw-field=')):
            out.append(x.split('=', 1)[1])
    return out


def _read_at(value):
    if value.startswith('@'):
        try:
            return open(os.path.expanduser(value[1:]), encoding='utf-8', errors='replace').read()
        except OSError:
            return value
    return value


def every_change_repos():
    try:
        return {norm_repo(r) for r in json.loads((root() / 'workspace.json').read_text()).get('word_for_every_change', [])}
    except (OSError, ValueError):
        return set()


def norm_repo(x):
    x = re.sub(r'^(https?://)?(www\.)?github\.com[:/]', '', x.strip().strip('"\'')).rstrip('/')
    x = re.sub(r'\.git$', '', x)
    return '/'.join(x.split('/')[:2]).lower()


def _gh_repos(t, cwd, line=''):
    out = {norm_repo(v) for v in re.findall(r'\bGH_REPO=(\S+)', line)}
    for i, x in enumerate(t):
        if x in ('-R', '--repo') and i + 1 < len(t):
            out.add(norm_repo(t[i + 1]))
        elif x.startswith('--repo='):
            out.add(norm_repo(x.split('=', 1)[1]))
        elif x.startswith('-R') and len(x) > 2:
            out.add(norm_repo(x[2:]))
        m = re.match(r'https://github\.com/([^/\s]+/[^/\s]+)/pull/\d+', x)
        if m:
            out.add(norm_repo(m.group(1)))
    if not out and cwd:
        out |= _remote_repos(cwd)
    return out


def _remote_repos(cwd):
    remotes = subprocess.run(['git', '-C', cwd, 'remote', '-v'], capture_output=True, text=True).stdout
    return {norm_repo(f'{a}/{b}') for a, b in re.findall(r'github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?\s', remotes)}


def own_login():
    try:
        return json.loads((root() / 'workspace.json').read_text())['identities']['public']['name'].lower()
    except (OSError, ValueError, KeyError, TypeError):
        return None


def merges_off():
    """Whether the consumer's workspace.json sets `merges` to anything but true: then this gate refuses every merge
    command no `merge` word of the turn asks for, and every auto-merge it can read.
    With the key left out, or no workspace.json, merges stay on; a misspelt value, or a
    workspace.json that is not a valid JSON object, turns them off."""
    try:
        return json.loads((root() / 'workspace.json').read_text()).get('merges', True) is not True
    except OSError:
        return False
    except (ValueError, AttributeError):
        return True


# The programs beside gh that reach GitHub's API from a command line: curl, wget and httpie's http and https.
HTTP_CLIENTS = ('curl', 'wget', 'http', 'https')
# GitHub's API as those programs reach it: github.com's API and upload hosts, or an enterprise server's /api path.
GITHUB_API = re.compile(r'\b(api|uploads)\.github\.com\b|/api/(v3|graphql)\b', re.I)


def _runs(cmd, names, cwd=None):
    """Whether a command of the line, past the wrappers and shell syntax _segments strips, runs one of these programs."""
    return any(t and os.path.basename(t[0]) in names for t in _segments(cmd, cwd=cwd))
# A GraphQL mutation that merges a pull request, now or once its checks pass.
MERGE_MUTATION = re.compile(r'\b(mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest|mergeBranch)\b')
# A GraphQL query the gate cannot read: any command substitution, or a field read from a file under a key that is not a
# plain name other than query. A variable read from a file, `-F body=@review.md`, is no such query.
UNREAD_QUERY = r'\bgh\s+api\s+graphql\b[^|;&\n]*(\$\(|`|[\s=](query|[^\s=]*[^\w\s=][^\s=]*)=@)'
# A command reaching GitHub that names a merge by any route, or a GraphQL query the gate cannot read.
MERGE_ROUTE = re.compile(r'pulls/[^/\s"\']+/merge\b|\b(mergePullRequest|enablePullRequestAutoMerge|enqueuePullRequest|'
                         r'mergeBranch)\b|\bgh\s+pr\s+merge\b|' + UNREAD_QUERY)
UNMERGE_ONLY = re.compile(r'^\s*gh\s+pr\s+merge\b[^|;&\n]*--disable-auto[^|;&\n]*$')
# A merge that lands later on its own, or a GraphQL query the gate cannot read: no `merge` word lets it through.
AUTO_MERGE = re.compile(r'--auto\b|\b(enablePullRequestAutoMerge|enqueuePullRequest)\b|' + UNREAD_QUERY +
                        r'|\b(curl|wget|https?)\b[^|;&\n]*/graphql\b')


def merge_refused(cmd, needs, payload):
    """The refusal under merges off, else None: the user's own `merge` still merges now, and turning auto-merge off is
    no merge and stays allowed."""
    if UNMERGE_ONLY.match(cmd) or not merges_off():
        return None
    if not (any('merge' in n for n in needs) or (MERGE_ROUTE.search(cmd) and _runs(cmd, ('gh',) + HTTP_CLIENTS))):
        return None
    if not AUTO_MERGE.search(cmd) and gives(turn_text(payload.get('transcript_path') or '') or '', 'merge'):
        return None
    return ('a merge no `merge` of this turn asks for, or an auto-merge, which workspace.json turns off with '
            '"merges": false, per Invariant 1 of skills/core.md; the user types merge, merges by hand '
            'or sets the key back.')


def _own_unforked(repo):
    """Whether the user's login owns the repository and GitHub says it is no fork; a failed lookup says no."""
    login = own_login()
    return bool(login and repo) and repo.split('/')[0] == login and _gh_api(f'repos/{repo}', '.fork') == 'false\n'


def _closes_own_quietly(t, cwd, line=''):
    """Whether a gh pr close targets only the user's own repositories and says nothing and deletes nothing."""
    login, repos = own_login(), _gh_repos(t, cwd, line)
    loud = any(x.split('=')[0] in ('-c', '--comment', '-d', '--delete-branch') for x in t)
    return bool(login and repos) and not loud and all(r.split('/')[0] == login for r in repos)


def standing_publish_draft():
    """The repositories where the user's own draft pull request, its text and its comments go up unasked."""
    try:
        return {norm_repo(r) for r in json.loads((root() / 'workspace.json').read_text()).get('standing_publish_draft', [])}
    except (OSError, ValueError):
        return set()


def standing_issue_edit():
    """The issues, each `owner/repo#number`, whose body goes up unasked."""
    try:
        return {x.lower() for x in json.loads((root() / 'workspace.json').read_text()).get('standing_issue_edit', [])}
    except (OSError, ValueError):
        return set()


def standing_all():
    """The repositories, each `owner/repo`, where every gh verb on a pull request, an issue or a label goes up unasked."""
    try:
        return {norm_repo(r) for r in json.loads((root() / 'workspace.json').read_text()).get('standing_all', [])}
    except (OSError, ValueError):
        return set()


# What on a line can point gh at another repository, host or account than its -R shows: gh's and git's own variables,
# a config home, a changed directory, an expansion, and a file or string the shell runs in place.
ELSEWHERE = re.compile(r'\bGH_|\bGITHUB_|\bGIT_|XDG_CONFIG_HOME|\bHOME=|--chdir|\benv\b[^;&|]*\s-C|[$`]'
                       r'|\b(?:source|eval|export)\b|(?:^|[;&|(]\s*)\.\s')


def _on_standing_all(t, cwd, line=''):
    """Whether a gh verb acts only on a repository standing_all lists and word_for_every_change does not: one
    `-R owner/repo`, after no flag that could take it as its value, so gh never falls back to a checkout's remote; no
    target naming another repository; nothing on the line that sends gh elsewhere."""
    flags = [i for i, x in enumerate(t) if x.startswith(('-R', '--repo'))]
    if len(flags) != 1 or t[flags[0]] not in ('-R', '--repo') or flags[0] + 1 >= len(t) \
            or t[flags[0] - 1].startswith('-') or ELSEWHERE.search(re.sub(r'["\'\\]', '', line)):
        return False
    repo = t[flags[0] + 1]
    return re.fullmatch(r'[\w.-]+/[\w.-]+', repo) is not None and norm_repo(repo) in standing_all() - every_change_repos() \
        and not any('://' in x or 'github.' in x.lower() or re.fullmatch(r'[\w.-]+/[\w.-]+#\d+', x) for x in t)


def standing_issue_close():
    """The repositories, each `owner/repo`, where an issue a merged pull request fixes closes unasked."""
    try:
        return {norm_repo(r) for r in json.loads((root() / 'workspace.json').read_text()).get('standing_issue_close', [])}
    except (OSError, ValueError):
        return set()


def _own_draft(repo, number):
    """Whether a pull request is an open draft the user authored; a failed read keeps the word."""
    out = _gh_api(f'repos/{repo}/pulls/{number}', '[.state, .draft, .user.login] | map(tostring | ascii_downcase) | @tsv')
    return bool(out) and out.split() == ['open', 'true', own_login()]


def _own_open(repo, number):
    """Whether a pull request is open and the user authored it; a failed read keeps the word."""
    out = _gh_api(f'repos/{repo}/pulls/{number}', '[.state, .user.login] | map(tostring | ascii_downcase) | @tsv')
    return bool(out) and out.split() == ['open', own_login()]


def _pr_argument(t):
    """The pull request a gh pr verb acts on: its own first argument, a number or a pull request URL, never a URL
    some flag's value carries; None where it names none."""
    r = _gh_verb(t)
    arg = r[2] if len(r) > 2 and not r[2].startswith('-') else ''
    m = re.fullmatch(r'(?:https://github\.com/[^/\s]+/[^/\s]+/pull/)?(\d+)', arg)
    return m.group(1) if m else None


def _body_edit_target(t, line=''):
    """The one `owner/repo#n` a `gh issue edit <n> -R <owner/repo>` that sets only the body acts on, else None. It
    walks the raw tokens as gh does: --body, -b, --body-file, -F, -R and --repo each take the next token whatever it
    is, so a flag word given as a body hides nothing; any other flag, a second target, a URL or another host is None.
    The tokens no longer show quoting, so a line with anything bash could expand or glob into another word is None."""
    if t[:3] != ['gh', 'issue', 'edit'] or ELSEWHERE.search(re.sub(r'["\'\\]', '', line)) or re.search(r'[{}*?\[~]', line):
        return None
    repos, targets, i = [], [], 3
    while i < len(t):
        name, eq, value = t[i].partition('=')
        if name in ('--body', '-b', '--body-file', '-F', '-R', '--repo'):
            if not eq:
                if i + 1 >= len(t):
                    return None
                value, i = t[i + 1], i + 1
            if name in ('-R', '--repo'):
                repos.append(value)
        elif t[i].startswith('-') and t[i] != '-':
            return None
        else:
            targets.append(t[i])
        i += 1
    if len(targets) != 1 or not targets[0].isdigit() or len(repos) != 1 \
            or not re.fullmatch(r'[\w.-]+/[\w.-]+', repos[0]):
        return None
    return f'{norm_repo(repos[0])}#{targets[0]}'


def _gh_target(t):
    """The pull request or issue number a gh verb names: its URL, or its first argument that no flag takes."""
    for x in t:
        m = re.match(r'https://github\.com/[^/\s]+/[^/\s]+/(?:pull|issues)/(\d+)', x)
        if m:
            return m.group(1)
    r = _gh_verb(t)
    return next((x for i, x in enumerate(r) if i > 1 and x.isdigit() and not r[i - 1].startswith('-')), None)


def _closes_listed_issue(t, cwd, line=''):
    """Whether a gh line is `gh issue close <number> -R <repo>` alone, the repo one `standing_issue_close` names:
    no URL, no comment and no reason, so its text goes up through `gh issue comment` and that verb's checks."""
    repos = _gh_repos(t, cwd, line)
    r = _gh_verb(t)
    # gh sends -R host/owner/repo, or any repo under GH_HOST, to another host.
    flag = [t[i + 1] for i, x in enumerate(t[:-1]) if x in ('-R', '--repo')]
    return len(flag) == 1 and re.fullmatch(r'[\w.-]+/[\w.-]+', flag[0]) is not None and 'GH_HOST' not in line \
        and len(r) == 3 and r[2].isdigit() and len(repos) == 1 and repos <= standing_issue_close()


def _drafts_only(t, cwd, line=''):
    """Whether a gh verb posts only on the user's own draft, on a repository whose standing word covers one."""
    repos, number = _gh_repos(t, cwd, line), _gh_target(t)
    return bool(number and repos) and repos <= standing_publish_draft() and all(_own_draft(r, number) for r in repos)


# A line bash reads exactly as written: a path, plain words, and output sent to a stream or a plain file. No quote, $,
# backtick, glob, #, <, (, ;, | or & anywhere, so nothing on it runs first or hands post-fix.sh other directories.
POST_FIX_LINE = re.compile(r'([A-Za-z0-9_./-]+)((?: [A-Za-z0-9_./@:+,=-]+)+)(?: [12]?>&[12]| [12]?>[A-Za-z0-9_./-]+)*')


def _post_fix_script():
    return os.path.realpath(root() / 'scripts' / 'post-fix.sh')


def _is_post_fix(typed, cwd):
    """Whether typed runs the workspace's post-fix.sh from the workspace's scripts/, which it runs its helpers from:
    never a bare name, which bash looks up on PATH, nor a link to it from another directory."""
    path = Path(cwd or os.getcwd(), typed)
    return '/' in typed and os.path.realpath(path) == _post_fix_script() \
        and os.path.realpath(path.parent) == os.path.dirname(_post_fix_script())


def _post_fix_opens_pr(cmd, cwd, repos):
    """Whether cmd is the workspace's post-fix.sh alone, opening only a pull request on one of repos."""
    line = POST_FIX_LINE.fullmatch(cmd.strip())
    if not line or not _is_post_fix(line.group(1), cwd):
        return False
    words = line.group(2).split()
    if '--issue-only' in words:
        return False
    dirs = [Path(cwd or os.getcwd(), x) for x in words if not x.startswith('-')]
    if not dirs or not all(d.is_dir() for d in dirs) \
            or ('--pr-only' not in words and any((d / 'issue.md').is_file() for d in dirs)):
        return False
    try:
        bodies = [(d / 'pr-body.md').read_bytes() for d in dirs if (d / 'pr-body.md').is_file()]
    except OSError:
        return False
    # The first Target line by newline alone, as post-fix.sh reads it.
    targets = [next((x for x in b.split(b'\n') if x.startswith(b'Target:')), b'') for b in bodies]
    heads = [re.match(rb'Target:\s*https://github\.com/([^/\s]+/[^/\s]+)/compare/', x) for x in targets]
    return bool(heads) and all(m and norm_repo(m.group(1).decode()) in repos for m in heads)


def _post_fix_alone_opens_pr(cmd, cwd):
    """Whether a post-fix.sh segment of cmd, alone on its line and by the workspace's path, would open a pull request
    the standing word covers: one chained with other commands, or a copy in a worktree, say."""
    repos = (standing_publish() - every_change_repos()) | standing_publish_draft()
    for t in _segments(cmd, cwd=cwd):
        if len(t) >= 2 and t[0] in ('cd', 'pushd'):
            cwd = os.path.join(cwd or os.getcwd(), os.path.expanduser(t[1].strip('"\'')))
        elif os.path.basename(t[0]) == 'post-fix.sh' and _post_fix_opens_pr(' '.join([_post_fix_script()] + t[1:]), cwd, repos):
            return True
    return False


def _edits_beyond_body(t):
    """Whether a gh pr edit sets anything but the body: a flag's value, `-` for stdin among them, is skipped."""
    free, i = ('--body', '-b', '--body-file', '-F', '-R', '--repo'), 3
    while i < len(t):
        x = t[i]
        if x.split('=')[0] in free:
            i += 1 if '=' in x else 2
            continue
        if x.startswith('-') and x != '-':
            return True
        i += 1
    return False


def http_client_words(cmd):
    """The word a curl, wget or httpie call to GitHub's API needs, read off the whole line with no option parsed, so no
    option shape or shell expansion hides it: merge for a merge route or mutation, post and merge for GraphQL, whose
    body may hold a merge, delete for DELETE, close for a state set to closed, else post. A read of GitHub goes through
    `gh api`, which the gate reads."""
    if MERGE_ROUTE.search(cmd) or MERGE_MUTATION.search(cmd):
        return [{'merge'}]
    if re.search(r'/graphql\b', cmd):
        return [{'post'}, {'merge'}]
    if re.search(r'delete\b', cmd, re.I):
        return [{'delete'}]
    if re.search(r'state\\?"?\s*[:=]\s*\\?"?closed', cmd):
        return [{'close'}]
    return [{'post'}]


def publish_words(cmd, cwd=None, reviews=None):
    """Each set is one publish on the line, satisfied by any of its words; every set needs its own. `reviews` gathers
    each post-review.sh call as (its need's index, its draft's path, whether it carries --as-ai)."""
    needs = []
    strict = every_change_repos()
    own = standing_publish() - strict
    read = []
    list(_segments(cmd, cwd=cwd, collect=read))
    names = _names('\n'.join([cmd] + read))
    if GITHUB_API.search(cmd) and _runs(cmd, HTTP_CLIENTS, cwd):
        needs.extend(http_client_words(cmd))
    for t in _segments(cmd, cwd=cwd):
        raw = t
        t = [_fill(x, names) if '$' in x and not x.startswith('$(') else x for x in t]
        if len(t) >= 2 and t[0] in ('cd', 'pushd'):
            cwd = os.path.join(cwd or os.getcwd(), os.path.expanduser(t[1].strip('"\'')))
            continue
        name = os.path.basename(t[0])
        # A pull request on a repository standing_publish lists and word_for_every_change does not, or a draft on one in
        # standing_publish_draft, waits for no word, per the workspace's *Standing words*.
        if name == 'post-fix.sh' and _post_fix_opens_pr(cmd, cwd, own | standing_publish_draft()):
            continue
        # The positional arguments, past each flag and the value a value flag takes: post-replies' --head <sha>.
        pos = [x for i, x in enumerate(t[1:], 1) if not x.startswith('-') and t[i - 1] != '--head']
        # --record-read writes the body's hash into the local draft and exits before any call to GitHub.
        if name == 'post-fix.sh' and '--record-read' in t and _is_post_fix(t[0], cwd):
            continue
        if name == 'post-replies' and len(pos) >= 2 and (norm_repo(pos[0]) in own or (
                norm_repo(pos[0]) in standing_publish_draft() and _own_draft(norm_repo(pos[0]), pos[1]))):
            continue
        if name in POST_SCRIPTS - {'pr-body-apply'} and not _dry(t):
            if name == 'post-review.sh' and reviews is not None:
                reviews.append((len(needs), _post_review_draft(t, cwd), '--as-ai' in t))
            needs.append({'post', 'upload'})
        # pr-body-apply needs no word: it refuses a pull request the signed-in account
        # did not author, and a revised body on the user's own one is a standing word.
        if t[0] != 'gh':
            continue
        r = _gh_verb(t)
        if len(r) < 2 or _gh_help(raw, r, '\n'.join([cmd] + read)):
            continue
        verb = (r[0], r[1])
        # On a repository standing_all lists, every pull request, issue and label verb waits for no word, a merge, a
        # close and a delete included; the repository itself, its settings, an api call and a forced push still do.
        if r[0] in ('pr', 'issue', 'label') and verb != ('issue', 'transfer') and _on_standing_all(t, cwd, cmd):
            continue
        # Opening, editing, commenting on or readying a pull request on the user's own repository
        # waits for no word; a merge, a close and a delete still do.
        if own and verb in {('pr', 'create'), ('pr', 'comment'), ('pr', 'review'), ('pr', 'edit'), ('pr', 'ready'),
                            ('issue', 'comment')}:
            repos = _gh_repos(t, cwd, cmd)
            if repos and repos <= own:
                continue
        # A new issue on a repository the user's login owns, no fork, waits for no word, per consent.md.
        if verb == ('issue', 'create'):
            repos = _gh_repos(t, cwd, cmd)
            if repos and all(_own_unforked(r) for r in repos):
                continue
        if verb == ('pr', 'create') and {'--draft', '-d'} & set(t):
            repos = _gh_repos(t, cwd, cmd)
            if repos and repos <= standing_publish_draft():
                continue
        if verb in {('pr', 'comment'), ('pr', 'edit'), ('issue', 'comment')} and _drafts_only(t, cwd, cmd):
            continue
        if verb == ('issue', 'edit') and _body_edit_target(t, cmd) in standing_issue_edit():
            continue
        if verb in {('pr', 'create'), ('pr', 'comment'), ('pr', 'review'), ('pr', 'reopen'), ('issue', 'create'),
                    ('issue', 'comment'), ('issue', 'reopen'), ('issue', 'edit'), ('issue', 'lock'), ('issue', 'transfer'),
                    ('release', 'create'), ('release', 'upload'), ('gist', 'create'), ('repo', 'create'), ('repo', 'edit')}:
            needs.append({'post'})
        elif verb == ('pr', 'ready'):
            needs.append({'post', 'ready'})
        elif verb == ('pr', 'merge'):
            flags = [a.split('=')[0] for a in t]
            unwatched = any(a in ('--auto', '--admin', '--delete-branch', '--disable-auto') or re.fullmatch(r'-[a-zA-Z]*d[a-zA-Z]*', a)
                            for a in flags) or '--match-head-commit' not in flags
            repos = _gh_repos(t, cwd, cmd)
            owned = bool(repos) and all(_own_unforked(r) for r in repos)
            needs.append({'merge'} if unwatched else {'merge'} | ({'own-merge'} if owned else set()))
        elif verb == ('pr', 'close') and _closes_own_quietly(t, cwd, cmd):
            # The fork's pull request closes unasked once the upstream one opens, per *Presenting the
            # change* in skills/change.md: a close with no comment on the user's own repository.
            continue
        elif verb == ('issue', 'close') and _closes_listed_issue(t, cwd, cmd):
            # An issue a merged pull request fixes closes unasked, per the Automatic list of skills/consent.md.
            continue
        elif verb in {('pr', 'close'), ('issue', 'close')}:
            needs.append({'close'})
        elif r[1] == 'delete':
            needs.append({'delete'})
        elif verb == ('repo', 'sync'):
            # A sync writes a branch of the user's repository: a push, and with --force a reset,
            # which Invariant 8 never allows.
            needs.append({'\x00never'} if '--force' in t else {'push'})
        elif verb == ('pr', 'edit') and (_gh_repos(t, cwd, cmd) & strict or _edits_beyond_body(t)
                                         or not ((n := _pr_argument(t)) and (rs := _gh_repos(t, cwd, cmd))
                                                 and all(_own_open(r, n) for r in rs))):
            # consent.md lets the body of the user's own open pull request go up unasked; anyone else's, a closed
            # one, a title, a label, a reviewer or a base, and any change where every change takes the word, wait
            # for post.
            needs.append({'post'})
        elif r[0] == 'api':
            method = None
            for i, x in enumerate(t):
                if x in ('-X', '--method') and i + 1 < len(t):
                    method = t[i + 1].upper()
                elif x.startswith('--method='):
                    method = x.split('=', 1)[1].upper()
                elif x.startswith('-X') and len(x) > 2:
                    method = x[2:].upper()
            fields = _field_values(t)
            has_input = '--input' in t
            path = next((x for x in r[1:] if not x.startswith('-') and ('/' in x or x in ('graphql', 'markdown'))), '')
            # The endpoint alone: `pulls/5/merge?merge_method=squash` is the merge endpoint like `pulls/5/merge`.
            path = path.split('?', 1)[0]
            if path.lstrip('/').split('/')[0] == 'markdown':
                continue
            if path == 'graphql':
                base = cwd or os.getcwd()
                sources = [v.split('=', 1)[1] for v in fields if v.startswith('query=')]
                if has_input and t.index('--input') + 1 < len(t):
                    sources.append('@' + t[t.index('--input') + 1])
                query, unreadable = '', False
                for src in sources:
                    # A GraphQL variable, `($org: String!)` or `login: $org`, follows `(`, `,`, `:` or `[`;
                    # a `$` anywhere else is the shell's, and what it expands to is unread.
                    if '$' in re.sub(r'([(,:\[]\s*)\$[A-Za-z_]\w*', r'\1', src) or '`' in src:
                        unreadable = True
                    elif src.startswith('@'):
                        path_ = os.path.join(base, os.path.expanduser(src[1:]))
                        if os.path.isfile(path_):
                            query += _read_at('@' + path_)
                        else:
                            unreadable = True
                    else:
                        query += src
                bodies = ' '.join(m.group(3) for m in re.finditer(r'<<-?\s*([\'"]?)(\w+)\1.*?\n(.*?)\n\s*\2\b', cmd, re.S))
                if unreadable or re.search(r'\bmutation\b', query) or re.search(r'\bmutation\b', bodies):
                    needs.append({'post'})
                # A merge by mutation keeps the merge's own word, as the REST merge below does, and so does a query
                # the gate cannot read, which may be one.
                if unreadable or MERGE_MUTATION.search(query + bodies):
                    needs.append({'merge'})
                continue
            method = method or ('POST' if fields or has_input else 'GET')
            if method == 'GET':
                continue
            # An open pull request's own body or title edit goes up unasked, per skills/consent.md.
            keys = {v.split('=', 1)[0] for v in fields}
            repo = norm_repo('/'.join(path.lstrip('/').split('/')[1:3])) if path.lstrip('/').startswith('repos/') else ''
            candidates = {repo}
            if '{owner}' in path or '{repo}' in path:
                here_repos = _remote_repos(cwd) if cwd else set()
                repo = next(iter(here_repos & strict), next(iter(here_repos), ''))
                # gh picks one of the remotes, so the pull request must be the user's own open one on each.
                candidates = here_repos
            if method == 'PATCH' and (m := re.search(r'/pulls/(\d+)/?$', path)) and keys and keys <= {'body'} \
                    and repo not in strict and candidates and all(_own_open(x, m.group(1)) for x in candidates):
                continue
            if method == 'PUT' and '/contents/' in path:
                # A file written to a repository's branch is a push: free on a standing repository, but on its
                # default branch, where no `branch` field names another, when standing_push_branches lists it.
                # One plain `branch` field the gate can read, or the write may land on the default branch: a field read
                # from a file, two of them, or an --input body can each name it.
                named = [v.split('=', 1)[1] for v in fields if v.startswith('branch=')]
                branch = named[0] if len(named) == 1 and not named[0].startswith('@') and not has_input else None
                on_default = repo in standing_push_branches() and (not branch or branch == _default_branch(repo))
                if repo in {norm_repo(x) for x in standing_push()} and not on_default:
                    continue
                needs.append({'upload', 'push'})
                continue
            # Taking a label, an assignee or a reviewer off an issue or a pull request edits it:
            # post, as adding one does. Any other DELETE removes the thing itself.
            edit = re.search(r'/issues/[^/]+/(labels|assignees)(/|$)|/pulls/[^/]+/requested_reviewers/?$', path)
            if method == 'DELETE' and not edit:
                needs.append({'delete'})
            # A merge and a close keep their own words on the user's repositories too, and so does a new
            # issue on any repository the user's login does not own or that is a fork.
            elif re.search(r'/pulls/[^/]+/merge/?$', path):
                needs.append({'merge'})
            elif 'state=closed' in fields or re.search(r'"state"\s*:\s*"closed"', body := (
                    _read_at('@' + t[t.index('--input') + 1]) if has_input and t.index('--input') + 1 < len(t) else '')):
                needs.append({'close'})
            elif body.startswith('@'):
                # an --input file the gate cannot read could carry anything
                needs.append({'post'})
            elif method == 'POST' and re.search(r'/issues/?$', path):
                # `{owner}/{repo}` may resolve to any remote, so every one must be the user's own.
                targets = _remote_repos(cwd) if ('{owner}' in path or '{repo}' in path) and cwd else {repo}
                if not (targets and all(_own_unforked(r) for r in targets)):
                    needs.append({'post'})
            elif repo in own and re.search(r'/(pulls|issues)(/|$)', path):
                continue
            elif repo in standing_publish_draft() and not keys & {'state', 'draft', 'base'} \
                    and (m := re.search(r'/(?:pulls|issues)/(\d+)(?:/(?:comments(?:/\d+/replies)?|labels(?:/[^/]+)?))?/?$', path)) \
                    and _own_draft(repo, m.group(1)):
                continue
            else:
                needs.append({'post'})
    return needs


def commit_messages(cmd):
    out = []
    for t in _segments(cmd):
        is_git_commit = t[0] == 'git' and _git_sub(t)[0] == 'commit'
        is_gh_write = t[0] == 'gh' and len(_gh_verb(t)) > 1 and _gh_verb(t)[1] in ('create', 'comment', 'review', 'edit')
        if not (t[0].endswith('scripts/commit') or is_git_commit or is_gh_write):
            continue
        for i, x in enumerate(t):
            if x in ('-m', '--message', '--body', '-b', '--title', '-t', '--trailer', '-am') and i + 1 < len(t):
                out.append(t[i + 1])
            elif x.startswith(('--message=', '--body=', '--title=', '--trailer=')):
                out.append(x.split('=', 1)[1])
            elif x.startswith('-m') and len(x) > 2 and not x.startswith('--'):
                out.append(x[2:])
            elif x in ('--body-file', '-F', '--file') and i + 1 < len(t) and t[i + 1] != '-':
                out.append(_read_at('@' + t[i + 1]))
            elif x.startswith(('--file=', '--body-file=')):
                out.append(_read_at('@' + x.split('=', 1)[1]))
    for t in _segments(cmd):
        commits = t and (t[0].endswith('scripts/commit') or (t[0] == 'git' and _git_sub(t)[0] == 'commit'))
        from_heredoc = any('<<' in x or x == 'cat' for x in t) or any(
            x in ('-F', '--file') and i + 1 < len(t) and t[i + 1] == '-' for i, x in enumerate(t))
        if commits and from_heredoc:
            # A message written through $(cat <<EOF ...) or -F - <<EOF lives in the heredoc body the
            # segmenter drops, so the bodies on this line are read for the marker.
            out.extend(m.group(0) for m in re.finditer(r'<<-?\s*([\'"]?)(\w+)\1.*?\n(.*?)\n\s*\2\b', cmd, re.S))
    return out


def push_targets(cmd, cwd):
    """(repository, forced, deleted, branches) for each git push on the line; repository is owner/name or None, and
    branches the remote branch each refspec writes, or None where one cannot be named."""
    out = []
    here = cwd or os.getcwd()
    here_raw = ''
    read = []
    list(_segments(cmd, cwd=here, collect=read))
    cmd_all = '\n'.join([cmd] + read)
    names = dict(re.findall(r'(?:^|[\s;&|(])([A-Za-z_][A-Za-z0-9_]*)=["\']?([^\s;&|()"\']+)', cmd_all))

    def fill(v):
        for _ in range(4):  # a name defined through another name, R=...; C=$R/x
            v = re.sub(r'\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?', lambda m: names.get(m.group(1), os.environ.get(m.group(1), m.group(0))), v)
        return os.path.expanduser(v.strip('"\''))
    stack = []
    temp_names = set(re.findall(r'([A-Za-z_][A-Za-z0-9_]*)=["\']?\$\(mktemp\b', cmd))
    made = set()
    for t in _segments(cmd):
        if t[0] == 'git' and _git_sub(t)[0] in ('init', 'clone'):
            dests = [x for x in t[_git_sub(t)[1] + 1:] if not x.startswith('-')]
            if dests:
                made.add(dests[-1].rstrip('/'))

    # A line that points a remote, a git dir or a repository somewhere, runs a function or pops a
    # directory can send a push anywhere: every push on it waits for the word.
    # Read outside quotes and heredoc bodies, so an email address or a sentence never counts.
    bare = re.sub(r"'[^']*'|\"(?:\\.|[^\"\\])*\"", ' ', _strip_heredocs(cmd))
    unsure = bool(re.search(r'\bremote\s+(add|set-url)\b|--git-dir|\bGIT_DIR=|'
                            r'\bGIT_WORK_TREE=|\bpopd\b|\(\)\s*\{|(^|[;&|\n])\s*function\s+\w', bare))
    for t in _segments(cmd):
        if t[0] == 'git' and _git_sub(t)[0] == 'config':
            rest_c = t[_git_sub(t)[1] + 1:]
            if not any(x in ('--get', '--get-all', '--get-regexp', '--list', '-l', '--show-origin', '--show-scope')
                       for x in rest_c) and len([x for x in rest_c if not x.startswith('-')]) >= 2:
                unsure = True
        if t[0] == 'git' and _git_sub(t)[0] == 'clone':
            src = [x for x in t[_git_sub(t)[1] + 1:] if not x.startswith('-')]
            if src and re.match(r'^(https?://|ssh://|git@|[\w.-]+@[\w.-]+:)', src[0]):
                unsure = True

    def scratch(raw):
        raw = raw.strip('"\'').rstrip('/')
        if unsure or '..' in raw.split('/'):
            return False
        head = re.match(r'^\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?', raw)
        return bool(head and head.group(1) in temp_names) or any(raw == d or raw.startswith(d + '/') for d in made)
    for t in _segments(cmd, ops=True, cwd=cwd or os.getcwd()):
        if t == ['\x00(']:
            stack.append((here, here_raw))
            continue
        if t == ['\x00)']:
            here, here_raw = stack.pop() if stack else (here, here_raw)
            continue
        if len(t) >= 2 and t[0] in ('cd', 'pushd'):
            here, here_raw = os.path.join(here, fill(t[1])), t[1]
            continue
        if t[0] != 'git':
            continue
        sub, at = _git_sub(t)
        if sub != 'push':
            continue
        where, raw = here, here_raw
        for i, x in enumerate(t[:at]):
            if x == '-C' and i + 1 < len(t):
                where, raw = os.path.join(here, fill(t[i + 1])), t[i + 1]
            elif x.startswith('-C') and len(x) > 2:
                where, raw = os.path.join(here, fill(x[2:])), x[2:]
        rest, drop = [], False
        for x in t[at + 1:]:
            if drop:
                drop = False
            elif x in ('>', '>>', '<', '2>', '1>', '&>', '2>>'):
                drop = True
            elif not re.match(r'^\d*[<>]', x):
                rest.append(x)
        if '--dry-run' in rest or '-n' in rest:
            continue
        if any(x.startswith('--recurse-submodules') and not x.endswith(('=no', '=check')) for x in rest):
            out.append((None, False, False, None))
        forced = any(x in ('--force', '--mirror') or x.startswith(('--force-with-lease', '--force-if-includes'))
                     or (x.startswith('-') and not x.startswith('--') and 'f' in x[1:]) for x in rest) \
            or any(x.startswith('+') for x in rest if not x.startswith('-'))
        args, skip, repo_flag = [], None, None
        for x in rest:
            if skip:
                if skip == '--repo':
                    repo_flag = x
                skip = None
            elif x in ('-o', '--push-option', '--repo', '--receive-pack', '--exec'):
                skip = x
            elif x.startswith('--repo='):
                repo_flag = x.split('=', 1)[1]
            elif not x.startswith('-'):
                args.append(x)
        remote = fill(repo_flag or (args[0] if args else 'origin'))
        url = subprocess.run(['git', '-C', where, 'remote', 'get-url', remote], capture_output=True, text=True).stdout.strip()
        if not url and ('/' in remote or ':' in remote):
            url = remote
        # A push to a path on this machine publishes nothing, and neither does one to a repository
        # this same line creates with no GitHub URL on it.
        if url.startswith(('file://', '/', './', '../')) or (url and os.path.isdir(os.path.join(where, url))) \
                or (not url and scratch(raw)):
            continue
        deleted = '--delete' in rest or '-d' in rest or any(x.startswith(':') for x in args[1:])
        m = re.search(r'github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$', url)
        # --all, --branches, --tags and --mirror write branches no refspec names: none the gate can list.
        every = any(x in ('--all', '--branches', '--tags', '--mirror') for x in rest)
        out.append((None if unsure or not m else norm_repo(f'{m.group(1)}/{m.group(2)}'), forced, deleted,
                    None if every else pushed_branches([fill(x) for x in (args if repo_flag else args[1:])], where)))
    for t in _segments(cmd):
        # git subtree push, and a git alias defined on the line, push where the gate cannot read.
        if t[0] == 'git' and _git_sub(t)[0] in ('subtree', 'submodule') and 'push' in t:
            out.append((None, False, False, None))
    return out


def pushed_branches(refspecs, where):
    """The remote branch each refspec writes, the checked-out one for a bare push or HEAD; None when any writes no
    branch the gate can name: a tag, a wildcard, a shell value, a detached HEAD."""
    out = []
    for x in refspecs or ['HEAD']:
        dst = x.lstrip('+').split(':', 1)[-1]
        if dst == 'HEAD':
            dst = subprocess.run(['git', '-C', where, 'symbolic-ref', '-q', '--short', 'HEAD'],
                                 capture_output=True, text=True).stdout.strip()
        dst = re.sub(r'^(refs/)?heads/', '', dst)
        if not dst or dst.startswith('refs/') or re.search(r'[*$`\s]', dst):
            return None
        out.append(dst)
    return out


def standing_push():
    try:
        return set(json.loads((root() / 'workspace.json').read_text()).get('standing_push', []))
    except (OSError, ValueError):
        return set()


def standing_push_draft():
    """The repositories whose word covers a draft pull request's branch alone: a ready one's waits for push."""
    try:
        return {norm_repo(r) for r in json.loads((root() / 'workspace.json').read_text()).get('standing_push_draft', [])}
    except (OSError, ValueError):
        return set()


def standing_push_branches():
    """The standing repositories whose word covers every branch but the default one."""
    try:
        return {norm_repo(r) for r in json.loads((root() / 'workspace.json').read_text()).get('standing_push_branches', [])}
    except (OSError, ValueError):
        return set()


def _default_branch(repo):
    """The repository's default branch, `main` where GitHub cannot be asked."""
    out = _gh_api(f'repos/{repo}', '.default_branch')
    return out.strip() if out and out.strip() else 'main'


PR_LOOKUP_TIMEOUT = 5


def _gh_api(path, jq):
    """gh api's output, or None when the call fails, times out or gh is absent."""
    try:
        run = subprocess.run(['gh', 'api', path, '--jq', jq], capture_output=True, text=True, timeout=PR_LOOKUP_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return run.stdout if run.returncode == 0 else None


def head_pr_state(repo, branches):
    """`draft` when every pushed branch heads an open draft pull request, on the repository or its parent; `ready` when
    any heads a ready one; None when one heads none, or GitHub cannot be asked, and the standing list decides."""
    parent = _gh_api(f'repos/{repo}', '.parent.full_name // empty')
    if parent is None:
        return None
    states = set()
    for branch in branches:
        drafts = []
        for base in dict.fromkeys([repo] + parent.split()):
            q = urllib.parse.quote(f'{repo.split("/")[0]}:{branch}', safe='')
            out = _gh_api(f'repos/{base}/pulls?state=open&per_page=100&head={q}',
                          f'.[] | select(.head.repo.full_name | ascii_downcase == "{repo}") | .draft')
            if out is None:
                return None
            drafts += out.split()
        states.add('ready' if 'false' in drafts else 'draft' if drafts else None)
    return 'ready' if 'ready' in states else 'draft' if states == {'draft'} else None


def standing_publish():
    """The user's own repositories where a pull request, its text and its comments go up unasked."""
    try:
        return {norm_repo(r) for r in json.loads((root() / 'workspace.json').read_text()).get('standing_publish', [])}
    except (OSError, ValueError):
        return set()


def refusal(cmd, payload):
    """Why this command waits for a word the turn does not carry, or None."""
    for msg in commit_messages(cmd):
        if MARKER.search(msg):
            return ('an AI-authorship marker in a commit or post message: no Co-Authored-By naming a model, no "Generated with", '
                    'no "Assisted by AI", per Invariant 7 of skills/core.md.')
    reviews = []
    needs = publish_words(cmd, payload.get('cwd'), reviews)
    if {'\x00never'} in needs:
        return 'a forced sync resets a remote branch, which Invariant 8 of skills/core.md never allows.'
    if why := merge_refused(cmd, needs, payload):
        return why
    standing = {norm_repo(x) for x in standing_push()}
    draft_only, branch_only, login = standing_push_draft(), standing_push_branches(), own_login()
    pushes = []
    for r, f, d, branches in push_targets(cmd, payload.get('cwd')):
        # On a repository standing_push_branches lists, the standing word covers every branch but the default one; a
        # push whose branch the gate cannot read may be to it.
        default = (r in standing or r in draft_only) and r in branch_only and (not branches or _default_branch(r) in branches)
        # A draft pull request's branch goes up unasked on a repository standing_push_draft lists, and a ready one's
        # waits for push there, per the workspace's standing words; every other push outside standing_push waits for
        # push. The state on the user's own repository is still read, so `merge` can give push for its merge commit.
        state = None
        if not (f or d) and r and branches and (r in draft_only or (r not in standing and r.split('/')[0] == login)):
            state = head_pr_state(r, branches)
        if f or d or state == 'ready' or default or (r not in standing and not (r in draft_only and state == 'draft')):
            # `merge` gives push for the merge commit it resolves onto an open pull request's branch, on the user's own
            # repository, per Invariant 2; nothing else it pushes.
            own_head = bool(state) and r.split('/')[0] == login
            pushes.append((r, f, d, state == 'ready' and r in standing, own_head, default))
    if not needs and not pushes:
        return None
    read = _rows(payload.get('transcript_path') or '')
    text = turn_text(None, read) if read else None
    if text is None:
        return 'the transcript is unreadable, so the word this command waits for cannot be confirmed.'
    words = command_words(text)
    posting = [w for w in (command_words(x) for x in text.splitlines() if x.startswith(COMMAND)) if 'post' in w]
    marked = bool(posting) and all('ai' in w for w in posting)
    # Read the session's `review ai` word only where it can change the answer.
    held = held_reviews(reviews, read[0]) if any(not needs[i] & words or not (ai or marked)
                                                 for i, _, ai in reviews) else set()
    for i, need in enumerate(needs):
        if not (need & words or i in held):
            hint = (f' A standing word opens a pull request only through {_post_fix_script()} <dir> --pr-only alone on its '
                    'line, run by that path: no cd, &&, ; or pipe.' if _post_fix_alone_opens_pr(cmd, payload.get('cwd')) else '')
            return (f'a publish waiting for its word, {" or ".join(sorted(need))}, which this turn does not carry, '
                    f'per Invariants 1 and 2 of skills/core.md. Show the draft and name the word.{hint}')
    # `ai` posts the review behind the AI marker: a draft the session's `review ai` word holds, or any draft where every
    # command of the turn that gives post carries `ai`, goes up with --as-ai.
    if any(not ai and (marked or i in held) for i, _, ai in reviews):
        return ('a review posted under ai without --as-ai, which drops the AI marker that ai asks for, per '
                '*Posting* in skills/review-comment.md. Add --as-ai.')
    for repo, forced, deleted, ready, own_head, default in pushes:
        if deleted and not gives(text, 'delete'):
            return 'a branch delete, which waits for its word, delete, per Invariant 1 of skills/core.md.'
        if forced and not gives_force(text):
            return 'a forced push, which waits for approval in the turn, per Invariant 8 of skills/core.md.'
        pushed = gives(text, 'push') or (own_head and not (forced or deleted) and gives(text, 'merge'))
        if ready and not pushed:
            return (f'a push to {repo}, the head branch of a ready pull request, which waits for push: the standing word '
                    'covers a draft pull request\'s branch alone, per the workspace\'s standing words.')
        if default and not pushed:
            return (f'a push to the default branch of {repo}, which waits for push: the standing word covers its other '
                    'branches alone, per the workspace\'s standing words.')
        if repo not in standing and not pushed:
            return (f'a push to {repo or "a repository it cannot resolve"}, which no standing word covers and this '
                    'turn does not name with push, per skills/consent.md.')
    return None


def cmd_hook_claude(stdin, stdout):
    """A Bash command that would publish, push or force without the user's command in the turn is refused."""
    payload = json.load(stdin)
    tool = payload.get('tool_name', '')
    inp = payload.get('tool_input', {}) or {}
    if tool == 'Bash':
        cmd = inp.get('command', '')
        # The invocation itself, never a message quoting the words: `git -c user.name=... commit` or
        # `git commit ... --author=`, on one command line.
        if (re.search(r'\bgit\b[^\n|;&]*?\s-c\s*user\.(name|email)=[^\n|;&]*\bcommit\b', cmd)
                or re.search(r'\bgit\b[^\n|;&]*\bcommit\b[^\n|;&]*\s--author[= ]', cmd)):
            print('Refused: a git commit that sets user.name, user.email or --author by hand. The identity is the '
                  'checkout\'s pin and the verb: ./scripts/commit -m <message> <path>..., per Commit identity in skills/git.md.', file=sys.stderr)
            return 2
        try:
            why = refusal(cmd, payload)
        except Exception as e:  # a parse the gate cannot finish: refuse what may publish, pass the rest
            why = (f'the gate could not read this command ({type(e).__name__}); it may publish or push, so name the word.'
                   if re.search(r'\b(push|gh|post|merge|curl)\b', cmd) else None)
        if why:
            print(f'Refused: {why}', file=sys.stderr)
            return 2
    return 0


def main(argv, stdin=None, stdout=None, cwd=None):
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    op, args = argv[0], argv[1:]
    try:
        if op == 'pre-commit':
            return cmd_pre_commit(cwd or os.getcwd())
        if op == 'hook-claude':
            return cmd_hook_claude(stdin or sys.stdin, stdout or sys.stdout)
    except Exception as e:  # a hook that cannot decide says so and never blocks
        print(f'skill-gate: {e}', file=sys.stderr)
        return 0
    print(f'unknown command: {" ".join(argv)}', file=sys.stderr)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
