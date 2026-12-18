#!/usr/bin/env python3
"""The publish gate.

NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.

A command that would push, open or edit a pull request, comment, open or edit an issue, or merge runs only while
the user's switch for it is on: push, pr, comment, issue, merge, each read with `ws-grant check <switch>`, the
command workspace.json's `publish_switch_command` names. A publish no switch covers is refused outright: a forced
push, a branch delete, a release, a repository's settings, a gh api write the gate cannot place. So is a raw git push
to a repository not shown private, which goes through ws-push and its scrub, any command that flips a switch or
writes the switch file, an AI-authorship marker, and a commit whose identity is set by hand. A pre-commit hook
refuses a gitlink no remote holds and a workflow script that does not parse.

  ./scripts/skill-gate.py hook-claude   Claude Code PreToolUse adapter, hook JSON on stdin: exit 2 with the reason
                                        on a refused Bash command, or a Write, Edit or NotebookEdit of the switch file
  ./scripts/skill-gate.py pre-commit    the refusals on the commit staged in the repo at cwd

Another harness wires its before-command hook to `hook-claude` when its payload carries
tool_name and tool_input the same way. The commit hook holds without any harness.

Lives in the skills repository as scripts/skill-gate.py; a workspace mounting it at skills/
wires its hooks to skills/scripts/skill-gate.py, or keeps a shim at scripts/skill-gate.py.
"""

import json
import os
import re
import shutil
import shlex
import subprocess
import sys
from pathlib import Path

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



# The user's five publish switches, per Invariants 1 and 2 of skills/core.md: a publish runs while its switch is on.
# The user flips them, with a button or `ws-grant <switch> on|off`; the agent only reads them.
#
# This is a net for an honest agent's slip, read from the command's text, and never a sandbox: a shell can send a
# push in more forms than a reading can follow, a script generated at run time for one. Where the reading cannot place
# a publish it refuses it.
SWITCHES = ('push', 'pr', 'comment', 'issue', 'merge')
# The ws-* commands beside ws-grant, each of which publishes only while its switch is on.
SWITCH_PROGRAMS = {'ws-push': 'push', 'ws-pr': 'pr', 'ws-comment': 'comment', 'ws-issue': 'issue', 'ws-merge': 'merge',
                   'ws-grant': None}
SWITCH_TIMEOUT = 5


def _conf():
    """The consumer's workspace.json, {} where it is missing or no JSON object."""
    try:
        conf = json.loads((root() / 'workspace.json').read_text())
    except (OSError, ValueError):
        return {}
    return conf if isinstance(conf, dict) else {}


def switch_command():
    """ws-grant, as workspace.json's `publish_switch_command` names it relative to the workspace, or None where the key
    or the command is missing: then every switch reads as off."""
    rel = _conf().get('publish_switch_command')
    if not isinstance(rel, str) or not rel:
        return None
    path = root() / rel
    return path if path.is_file() and os.access(path, os.X_OK) else None


def switch_on(name):
    """Whether the user's switch is on: `ws-grant check <name>` exits 0. A missing command, a failure or a hang is off."""
    cmd = switch_command()
    if cmd is None:
        return False
    try:
        run = subprocess.run([str(cmd), 'check', name], capture_output=True, text=True, timeout=SWITCH_TIMEOUT,
                             stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return run.returncode == 0


def switch_program(name):
    """The real path of a ws-* command beside ws-grant, or None where no switch command is set."""
    rel = _conf().get('publish_switch_command')
    if not isinstance(rel, str) or not rel:
        return None
    return os.path.realpath(root() / Path(rel).parent / name)


def grants_file():
    """The switch file ws-grant writes: $WS_GRANTS, by default ~/.config/ws/grants."""
    return Path(os.environ.get('WS_GRANTS') or '~/.config/ws/grants').expanduser()


def _is_grants(word, names, cwd):
    """Whether a word names the switch file: its path in any spelling, filled, or written into it as code would."""
    g = grants_file()
    if re.search(r'\$\{?WS_GRANTS\b', word) or '.config/ws/grants' in word:
        return True
    filled = _fill(word, names)
    if any(v in filled for v in {str(g), os.path.realpath(g)}):
        return True
    try:
        return os.path.realpath(os.path.join(cwd or os.getcwd(), filled)) == os.path.realpath(g)
    except ValueError:
        return False


def _resolve_program(word, cwd):
    """The real path a command word runs: a path against the directory it stands in, a bare name on PATH."""
    if '/' in word:
        return os.path.realpath(os.path.join(cwd or os.getcwd(), os.path.expanduser(word)))
    found = shutil.which(word)
    return os.path.realpath(found) if found else None


# The programs that write a file they name: the switch file named to one of them is written.
GRANTS_WRITERS = {'tee', 'cp', 'mv', 'ln', 'rm', 'install', 'truncate', 'dd', 'rsync', 'touch', 'chmod', 'chown',
                  'shred', 'unlink', 'python', 'python3', 'perl', 'ruby', 'node', 'awk', 'gawk'}
# A line whose words another program appends or substitutes: xargs, parallel, find -exec.
APPENDS = re.compile(r'\b(?:xargs|parallel)\b|-exec(?:dir)?\b')


def _flips(args, line):
    """Whether a ws-grant call does more than read: anything but no argument, --json or check <switch>, or a call on a
    line that appends arguments the gate never sees."""
    reads = args in ([], ['--json']) or (len(args) == 2 and args[0] == 'check' and args[1] in SWITCHES)
    return not reads or bool(APPENDS.search(line))


def switch_tampering(cmd, cwd):
    """Why a command touches the switches, or None: the agent reads a switch and never flips one."""
    read, redirects = [], []
    segments = list(_segments(cmd, cwd=cwd, collect=read, redirects=redirects))
    line = '\n'.join([cmd] + read)
    names = _names(line)
    why = ('a command that {}, which only the user does, with its button or ws-grant <switch> on|off, per Invariant 1 '
           'of skills/core.md.')
    for target in redirects:
        if _is_grants(target, names, cwd):
            return why.format('writes the switch file')
    for t in segments:
        if t[0].startswith('\x00'):
            continue
        name = os.path.basename(t[0])
        if name == 'ws-grant' and _flips(t[1:], line):
            return why.format('sets a switch')
        if _writer(t) and any(_is_grants(x, names, cwd) for x in t[1:]):
            return why.format('writes the switch file')
    # The same, read off the line as written, where an interpreter's code string names the file: `python3 -c "..."`.
    for t in _split(_strip_heredocs(line)):
        if any(_writer(t[i:]) for i in range(len(t))) and any(_is_grants(x, names, cwd) for x in t):
            return why.format('writes the switch file')
    return None


def _writer(t):
    """Whether a command's program writes a file it names: one of GRANTS_WRITERS, or sed editing in place."""
    name = os.path.basename(t[0]) if t else ''
    return name in GRANTS_WRITERS or (name == 'sed' and any(
        x == '--in-place' or x.startswith('--in-place=') or re.match(r'^-[a-zA-Z]*i', x) for x in t[1:]))


def switches_off(needs):
    """The refusal naming the switches the needs hold that are off, or None."""
    off = [s for s in SWITCHES if s in needs and not switch_on(s)]
    if not off:
        return None
    if len(off) == 1:
        return f'{off[0]} is off. The user turns it on with its button or ws-grant {off[0]} on.'
    return (f'{", ".join(off[:-1])} and {off[-1]} are off. The user turns them on with their buttons or '
            + ', '.join(f'ws-grant {s} on' for s in off) + '.')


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
    by their own switches, and are not read."""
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


def _segments(cmd, depth=0, ops=False, cwd=None, collect=None, redirects=None):
    """The simple commands of a shell line: heredoc bodies dropped, split outside quotes, a leading
    keyword, environment assignment or $( stripped, and a `bash -c` string read as its own line. `redirects` gathers
    the target of each redirection that writes."""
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
        kept, drop, drop_writes = [], False, False
        for x in t:
            if drop:
                drop = False
                if redirects is not None and drop_writes:
                    redirects.append(x)
            elif x and set(x) <= set('<>&|-') and ('<' in x or '>' in x):
                drop_writes = '>' in x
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
        if os.path.basename(t[0]) in SHELLS and files and os.path.basename(files[0]) in POST_SCRIPTS | set(SWITCH_PROGRAMS):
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
                yield from _segments(script, depth + 1, ops, here, collect, redirects)
                if ops:
                    yield ['\x00)']
            continue
        if t[0] == 'eval' and depth < 3:
            yield from _segments(' '.join(t[1:]), depth + 1, redirects=redirects)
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
                yield from _segments(script, depth + 1, ops, redirects=redirects)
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
            with open(os.path.expanduser(value[1:]), encoding='utf-8', errors='replace') as f:
                return f.read()
        except OSError:
            return value
    return value



def norm_repo(x):
    x = re.sub(r'^(https?://)?(www\.)?github\.com[:/]', '', x.strip().strip('"\'')).rstrip('/')
    x = re.sub(r'\.git$', '', x)
    return '/'.join(x.split('/')[:2]).lower()



# The programs beside gh that reach GitHub's API from a command line: curl, wget and httpie's http and https.
HTTP_CLIENTS = ('curl', 'wget', 'http', 'https')
# GitHub's API as those programs reach it: github.com's API and upload hosts, or an enterprise server's /api path.
GITHUB_API = re.compile(r'\b(api|uploads)\.github\.com\b|/api/(v3|graphql)\b', re.I)


def _runs(cmd, names, cwd=None):
    """Whether a command of the line, past the wrappers and shell syntax _segments strips, runs one of these programs."""
    return any(t and os.path.basename(t[0]) in names for t in _segments(cmd, cwd=cwd))


# A GraphQL query the gate cannot read: any command substitution, or a field read from a file under a key that is not a
# plain name. A variable read from a file, `-F body=@review.md`, is no such query.
UNREAD_QUERY = re.compile(r'\bgh\s+api\s+graphql\b[^|;&\n]*(\$\(|`|[\s=][^\s=]*[^\w\s=][^\s=]*=@)')
# Each GraphQL mutation the gate places, and the switches it needs; any other is refused. A label on an issue or a pull
# request, both of which GraphQL labels the same way, needs both of their switches.
MUTATIONS = {
    **dict.fromkeys(('addComment', 'updateIssueComment', 'addPullRequestReview', 'submitPullRequestReview',
                     'updatePullRequestReview', 'addPullRequestReviewComment', 'updatePullRequestReviewComment',
                     'addPullRequestReviewThread', 'addPullRequestReviewThreadReply', 'resolveReviewThread',
                     'unresolveReviewThread'), ('comment',)),
    **dict.fromkeys(('createPullRequest', 'updatePullRequest', 'markPullRequestReadyForReview',
                     'convertPullRequestToDraft', 'requestReviews', 'closePullRequest', 'reopenPullRequest'), ('pr',)),
    **dict.fromkeys(('createIssue', 'updateIssue', 'closeIssue', 'reopenIssue'), ('issue',)),
    **dict.fromkeys(('addLabelsToLabelable', 'removeLabelsFromLabelable'), ('pr', 'issue')),
    # enablePullRequestAutoMerge and enqueuePullRequest merge later with nobody watching, so they are left out and
    # refused as unknown mutations, as `gh pr merge --auto` is.
    **dict.fromkeys(('mergePullRequest', 'disablePullRequestAutoMerge', 'dequeuePullRequest'), ('merge',)),
}


def _mutation_fields(doc):
    """The top-level fields of each mutation a GraphQL document holds, aliases aside; a JSON body's `query` is read."""
    try:
        body = json.loads(doc)
        if isinstance(body, dict) and isinstance(body.get('query'), str):
            doc = body['query']
    except ValueError:
        pass
    fields, i, depth, paren, op = [], 0, 0, 0, None
    while i < len(doc):
        c = doc[i]
        if doc.startswith('"""', i):
            end = doc.find('"""', i + 3)
            i = len(doc) if end < 0 else end + 3
            continue
        if c == '"':
            i += 1
            while i < len(doc) and doc[i] != '"':
                i += 2 if doc[i] == '\\' else 1
            i += 1
            continue
        if c == '#':
            end = doc.find('\n', i)
            i = len(doc) if end < 0 else end
            continue
        word = re.match(r'[_A-Za-z]\w*', doc[i:])
        if word:
            w = word.group(0)
            if depth == 0 and paren == 0 and w in ('query', 'mutation', 'subscription', 'fragment'):
                op = w
            elif depth == 1 and paren == 0 and op == 'mutation' and not doc[i + len(w):].lstrip().startswith(':'):
                fields.append(w)
            i += len(w)
            continue
        if c == '(':
            paren += 1
        elif c == ')':
            paren -= 1
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                op = None
        i += 1
    return fields


def _graphql_needs(t, fields, has_input, cmd, cwd):
    """The switches a `gh api graphql` call needs, read off its query, a refusal where it cannot be placed."""
    base = cwd or os.getcwd()
    sources = [v.split('=', 1)[1] for v in fields if v.startswith('query=')]
    if has_input and t.index('--input') + 1 < len(t):
        sources.append('@' + t[t.index('--input') + 1])
    query, unreadable = '', bool(UNREAD_QUERY.search(cmd))
    for src in sources:
        # A GraphQL variable, `($org: String!)` or `login: $org`, follows `(`, `,`, `:` or `[`;
        # a `$` anywhere else is the shell's, and what it expands to is unread.
        if '$' in re.sub(r'([(,:\[]\s*)\$[A-Za-z_]\w*', r'\1', src) or '`' in src:
            unreadable = True
        elif src.startswith('@'):
            path_ = os.path.join(base, os.path.expanduser(src[1:]))
            if os.path.isfile(path_):
                query += '\n' + _read_at('@' + path_)
            else:
                unreadable = True
        else:
            query += '\n' + src
    if unreadable:
        return ['a GraphQL query the gate cannot read']
    bodies = [m.group(3) for m in re.finditer(r'<<-?\s*([\'"]?)(\w+)\1.*?\n(.*?)\n\s*\2\b', cmd, re.S)]
    needs = []
    for doc in [query] + bodies:
        found = _mutation_fields(doc)
        if re.search(r'\bmutation\b', doc) and not found:
            return ['a GraphQL mutation the gate cannot read']
        for f in found:
            if f not in MUTATIONS:
                return [f'the GraphQL mutation {f}']
            needs.extend(MUTATIONS[f])
    return needs


# Each REST write the gate places under a repository, `repos/<owner>/<repo>/<rest>`: the rest, its methods and the
# switches it needs. An issue's number may be a pull request's, so an edit through issues/ needs both switches.
REST = (
    (r'pulls/[^/]+/merge', {'PUT'}, ('merge',)),
    (r'pulls', {'POST'}, ('pr',)),
    (r'pulls/[^/]+', {'PATCH'}, ('pr',)),
    (r'pulls/[^/]+/requested_reviewers', {'POST', 'DELETE'}, ('pr',)),
    (r'pulls/[^/]+/(comments|reviews)', {'POST'}, ('comment',)),
    (r'pulls/[^/]+/comments/[^/]+/replies', {'POST'}, ('comment',)),
    (r'pulls/[^/]+/reviews/[^/]+(/events)?', {'PUT', 'POST'}, ('comment',)),
    (r'pulls/comments/[^/]+', {'PATCH'}, ('comment',)),
    (r'issues', {'POST'}, ('issue',)),
    (r'issues/[^/]+/comments', {'POST'}, ('comment',)),
    (r'issues/comments/[^/]+', {'PATCH'}, ('comment',)),
    (r'issues/[^/]+', {'PATCH'}, ('pr', 'issue')),
    (r'issues/[^/]+/(labels|assignees)(/[^/]+)?', {'POST', 'PUT', 'DELETE'}, ('pr', 'issue')),
)


def _api_needs(t, r, cmd, cwd):
    """The switches a `gh api` call needs: none for a read or a markdown render, a refusal for a write it cannot place."""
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
    path = path.split('?', 1)[0].strip('/')
    if path.split('/')[0] == 'markdown':
        return []
    if path == 'graphql':
        return _graphql_needs(t, fields, has_input, cmd, cwd)
    method = method or ('POST' if fields or has_input else 'GET')
    if method == 'GET':
        return []
    m = re.fullmatch(r'repos/[^/]+/[^/]+/(.+)', path)
    for rest, methods, switches in REST:
        if m and method in methods and re.fullmatch(rest, m.group(1)):
            return list(switches)
    return [f'a gh api {method} the gate cannot place, {path or "on an unread path"}']


# What each gh verb needs: a switch, or None where no switch covers it and the verb is refused.
GH_VERBS = {
    **dict.fromkeys((('pr', 'create'), ('pr', 'new'), ('pr', 'revert'), ('pr', 'edit'), ('pr', 'ready'),
                     ('pr', 'reopen'), ('pr', 'close'), ('pr', 'lock'), ('pr', 'unlock')), 'pr'),
    **dict.fromkeys((('pr', 'comment'), ('pr', 'review'), ('issue', 'comment')), 'comment'),
    ('pr', 'merge'): 'merge',
    **dict.fromkeys((('project', 'item-create'), ('project', 'item-edit'), ('project', 'item-add')), 'issue'),
    **dict.fromkeys((('issue', 'create'), ('issue', 'new'), ('issue', 'edit'), ('issue', 'close'), ('issue', 'reopen'), ('issue', 'lock'),
                     ('issue', 'unlock'), ('issue', 'pin'), ('issue', 'unpin')), 'issue'),
    **dict.fromkeys((('pr', 'update-branch'), ('issue', 'transfer'), ('issue', 'develop'),
                     ('release', 'create'), ('release', 'upload'), ('release', 'edit'), ('release', 'delete-asset'),
                     ('gist', 'create'), ('gist', 'edit'), ('gist', 'rename'),
                     ('repo', 'create'), ('repo', 'edit'), ('repo', 'rename'), ('repo', 'archive'),
                     ('repo', 'unarchive'), ('repo', 'fork'), ('repo', 'sync'), ('label', 'create'), ('label', 'edit'),
                     ('label', 'clone'), ('secret', 'set'), ('variable', 'set'), ('alias', 'set'), ('alias', 'import'),
                     ('workflow', 'run'), ('workflow', 'enable'), ('workflow', 'disable'), ('run', 'rerun'),
                     ('run', 'cancel'), ('project', 'create'), ('project', 'edit'), ('project', 'close'),
                     ('project', 'copy'), ('project', 'link'), ('project', 'unlink'), ('project', 'item-archive'),
                     ('project', 'field-create'), ('project', 'mark-template')), None),
}


def _gh_needs(t, r):
    """The switches a gh verb needs, a refusal where no switch covers it."""
    verb = (r[0], r[1])
    if verb == ('repo', 'sync') and '--force' in t:
        return ['a forced sync, which resets a remote branch and which Invariant 8 of skills/core.md never allows']
    if r[1] == 'delete' or (verb == ('repo', 'deploy-key') and r[2:3] in (['add'], ['delete'])):
        return [f'gh {r[0]} {r[1]}']
    if verb not in GH_VERBS:
        return []
    switch = GH_VERBS[verb]
    if switch is None:
        return [f'gh {r[0]} {r[1]}']
    flags = [a.split('=')[0] for a in t]
    if verb in (('pr', 'merge'), ('pr', 'close')) and any(
            a in ('--admin', '--delete-branch') or re.fullmatch(r'-[a-zA-Z]*d[a-zA-Z]*', a)
            for a in flags):
        return [f'gh pr {r[1]} with --admin or a branch delete']
    if verb == ('pr', 'merge') and '--auto' in flags:
        return ['an auto-merge, which merges later with nobody watching']
    needs = [switch]
    if verb in (('pr', 'close'), ('issue', 'close')) and ('-c' in flags or '--comment' in flags):
        needs.append('comment')
    return needs


def _script_needs(name, t):
    """The switches one of the workspace's post scripts needs."""
    if name == 'post':
        return ['comment', 'push']
    if name == 'pr-body-apply':
        return [] if '--pull' in t else ['pr']
    if name == 'post-fix.sh':
        # --record-read writes the body's hash into the local draft and opens nothing.
        if '--record-read' in t:
            return []
        return ['pr'] if '--pr-only' in t else ['issue'] if '--issue-only' in t else ['pr', 'issue']
    if name == 'post-replies':
        # It also re-requests reviews, a pull request write.
        return ['comment'] if '--no-rerequest' in t else ['comment', 'pr']
    return ['comment']


def publish_needs(cmd, cwd=None):
    """What each publish on the line needs: a switch's name, or the reason it is refused whatever the switches say."""
    needs = []
    read = []
    list(_segments(cmd, cwd=cwd, collect=read))
    line = '\n'.join([cmd] + read)
    names = _names(line)
    if GITHUB_API.search(cmd) and _runs(cmd, HTTP_CLIENTS, cwd):
        needs.append('a curl, wget or httpie call to GitHub\'s API, which goes through gh or a ws-* command instead')
    for t in _segments(cmd, cwd=cwd):
        raw = t
        t = [_fill(x, names) if '$' in x and not x.startswith('$(') else x for x in t]
        if len(t) >= 2 and t[0] in ('cd', 'pushd'):
            cwd = os.path.join(cwd or os.getcwd(), os.path.expanduser(t[1].strip('"\'')))
            continue
        name = os.path.basename(t[0])
        if name in SWITCH_PROGRAMS:
            real = switch_program(name)
            # A bare name runs the copy on PATH, which every checkout's sessions share; a path must be this one's.
            if real and '/' in t[0] and _resolve_program(t[0], cwd) != real:
                needs.append(f'a {name} other than the workspace\'s own, {real}')
            elif SWITCH_PROGRAMS[name]:
                needs.append(SWITCH_PROGRAMS[name])
            continue
        if name in POST_SCRIPTS and not _dry(t):
            needs.extend(_script_needs(name, t))
        if name == 'sync-push.sh' or t[0].endswith('scripts/push'):
            needs.append('push')
        if t[0].endswith('scripts/todo') and t[1:2] == ['add']:
            needs.append('issue')
        if t[0] != 'gh':
            continue
        r = _gh_verb(t)
        if len(r) < 2 or _gh_help(raw, r, line):
            continue
        needs.extend(_api_needs(t, r, cmd, cwd) if r[0] == 'api' else _gh_needs(t, r))
    return needs


def _private(repo):
    """Whether GitHub says the repository is private; a failed lookup says no."""
    return _gh_api(f'repos/{repo}', '.private') == 'true\n'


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
    """(repository, forced, deleted) for each git push on the line; repository is owner/name, or None where the gate
    cannot resolve it."""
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
    # directory can send a push anywhere: no push on it resolves.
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
            out.append((None, False, False))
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
        deleted = '--delete' in rest or '-d' in rest or '--prune' in rest or any(x.startswith(':') for x in args[1:])
        m = re.search(r'github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?/?$', url)
        out.append((None if unsure or not m else norm_repo(f'{m.group(1)}/{m.group(2)}'), forced, deleted))
    for t in _segments(cmd):
        # git subtree push, and a git alias defined on the line, push where the gate cannot read.
        if t[0] == 'git' and _git_sub(t)[0] in ('subtree', 'submodule') and 'push' in t:
            out.append((None, False, False))
    return out


PR_LOOKUP_TIMEOUT = 5


def _gh_api(path, jq):
    """gh api's output, or None when the call fails, times out or gh is absent."""
    try:
        run = subprocess.run(['gh', 'api', path, '--jq', jq], capture_output=True, text=True, timeout=PR_LOOKUP_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return run.stdout if run.returncode == 0 else None


def refusal(cmd, payload):
    """Why this command may not run as the switches stand, or None."""
    for msg in commit_messages(cmd):
        if MARKER.search(msg):
            return ('an AI-authorship marker in a commit or post message: no Co-Authored-By naming a model, no "Generated with", '
                    'no "Assisted by AI", per Invariant 7 of skills/core.md.')
    cwd = payload.get('cwd')
    if why := switch_tampering(cmd, cwd):
        return why
    needs = publish_needs(cmd, cwd)
    raw_pushes = []
    for repo, forced, deleted in push_targets(cmd, cwd):
        if forced:
            return 'a forced push, which Invariant 8 of skills/core.md never allows.'
        needs.append('a branch delete' if deleted else 'push')
        if not deleted:
            raw_pushes.append(repo)
    never = [n for n in needs if n not in SWITCHES]
    if never:
        return f'{never[0]}: no switch covers it, so the gate refuses it; the user runs it by hand.'
    if why := switches_off(needs):
        return why
    # A raw push reaches a public repository without the scrub ws-push runs first.
    for repo in raw_pushes:
        if not (repo and _private(repo)):
            ws_push = switch_program('ws-push') or 'ws-push'
            return (f'a raw git push to {repo or "a repository the gate cannot resolve"}, which GitHub does not show '
                    f'private: push through {ws_push} <checkout> <branch>, which scrubs a public repository first.')
    return None


def cmd_hook_claude(stdin, stdout):
    """A Bash command that would publish while its switch is off, or that no switch covers, is refused, and so is a
    file tool writing the switch file."""
    payload = json.load(stdin)
    tool = payload.get('tool_name', '')
    inp = payload.get('tool_input', {}) or {}
    if tool in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
        target = str(inp.get('file_path') or inp.get('notebook_path') or '')
        if target and _is_grants(target, {}, payload.get('cwd')):
            print('Refused: a write to the switch file, which only the user sets, with its button or ws-grant '
                  '<switch> on|off, per Invariant 1 of skills/core.md.', file=sys.stderr)
            return 2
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
            why = (f'the gate could not read this command ({type(e).__name__}); it may publish or push, so it is refused.'
                   if re.search(r'\b(push|gh|post|merge|curl|ws-\w+)\b|grants', cmd) else None)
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
