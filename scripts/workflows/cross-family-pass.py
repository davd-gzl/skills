#!/usr/bin/env python3
"""Run a closed round's hot groups and a critical pass's bound groups again, the finders on another model family, the
judge on the session's model.

    ./scripts/workflows/cross-family-pass.py <args.json> --judge-model <claude-* session model> --word <word> [--groups <file>] [--dry-run]

<args.json> is what ./scripts/review-setup.sh wrote for the closed round, its round directory the one the pass closes;
for bounds, a pass closing a round: --preset critical, --round-dir naming the closed round, the bounds as
--group/--topic. --groups names a JSON file holding the closed round's cross_family from the runner's return, its groups
each rerun as code finders with the same angles over the same blanked inputs. A round with neither a grouped bound nor
a hot group gets no pass: this exits 0 and runs nothing. The model, its harness and its effort variants are the first available
profile of the review_cross_family task in models.json, which the user alone sets; with none this exits 2 and runs
nothing. --word is the preset the closed round ran under, or fix for a pass inside Fix. The task's after lists the
words it runs after, every one when absent; a word it leaves out exits 0 and runs nothing.

It writes xf-<n>/ beside <args.json>, n the pass's number, one past the highest critical-<k>/ in the closed round:
  repo.git      a bare repository holding the head and the merge base and nothing else, which run-local.mjs requires
                before another provider reads a tree; it sits outside every directory a stage writes;
  head/, base/  their worktrees, which replace the setup's in the args;
  args.json     the setup's args with the trees swapped, round_dir and critical_pass naming critical-<n>/, the judge
                stage's model set to --judge-model, and prior_checks and prior_applied read from beside <args.json>;
then runs node scripts/workflows/run-local.mjs on it, whose result names the round assemble command the master runs
before it folds the pass into the closed round. --dry-run prints the number and the command and writes nothing.

models.json is the workspace's: WORKSPACE_ROOT, else the directory above the scripts/ link this file was called through,
else the nearest directory at or above the current one whose skills/scripts/workflows is this file's own directory; with
none it exits 2. The runner's config and run-local.mjs are the ones beside this file.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys


def workspace_root():
    """The consumer's root: WORKSPACE_ROOT, else the directory above the scripts/ link this file was called through,
    a link to this file in scripts/workflows/ or to the workflows directory itself, else the nearest directory at or
    above the current one whose skills/scripts/workflows is this file's own directory; None with none, which refuses.
    Never a directory merely holding skills/scripts/, which a nested worktree can hold."""
    if os.environ.get('WORKSPACE_ROOT'): return os.path.realpath(os.environ['WORKSPACE_ROOT'])
    called = os.path.abspath(sys.argv[0] if __name__ == '__main__' else __file__)
    up = os.path.dirname(os.path.dirname(called))
    if os.path.realpath(called) != called and os.path.basename(os.path.dirname(called)) == 'workflows' and os.path.basename(up) == 'scripts':
        return os.path.realpath(os.path.dirname(up))
    here, d = os.path.dirname(os.path.realpath(__file__)), os.path.realpath(os.getcwd())
    while True:
        if os.path.realpath(os.path.join(d, 'skills', 'scripts', 'workflows')) == here: return d
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)


# realpath: called through a consumer's link to this file, the siblings still sit beside the file itself.
HERE = os.path.dirname(os.path.realpath(__file__))
CONFIG = os.path.join(HERE, 'review-pipeline.json')
ROOT = workspace_root()
MODELS = os.path.join(ROOT, 'models.json') if ROOT else None
PRIORS = {'prior_checks': 'prior.json', 'prior_applied': 'applied.json'}
sys.path.insert(0, os.path.dirname(HERE))
import models  # noqa: E402  per Invariant 11


def cross_family():
    """The review_cross_family task's first available profile, variants comma-joined, and its after; {} where none."""
    cfg = models.load(path=MODELS)
    if 'review_cross_family' not in cfg.get('tasks', {}):
        return {}
    tries, _, _ = models.task(cfg, 'review_cross_family')
    xf = {k: v for k, v in cfg['tasks']['review_cross_family'].items() if k == 'after'}
    if tries:
        p = tries[0]
        xf.update(model=p['model'], harness=p['harness'], **({'variants': ','.join(p['variants'])} if p.get('variants') else {}))
    return xf


def fail(msg):
    print(f'cross-family-pass: {msg}', file=sys.stderr)
    return 2


def git(*a, **kw):
    return subprocess.run(['git', *a], check=True, capture_output=True, **kw).stdout


def build_trees(src, sha, base, out):
    """A bare repository holding exactly the objects sha and base reach, and a detached worktree of each."""
    repo = os.path.join(out, 'repo.git')
    git('init', '-q', '--bare', repo)
    objects = git('-C', src, 'rev-list', '--objects', sha, base)
    pack = subprocess.run(['git', '-C', src, 'pack-objects', '-q', '--stdout'], input=objects, check=True,
                          capture_output=True).stdout
    git('--git-dir', repo, 'unpack-objects', '-q', input=pack)
    # A shallow source's history stops at its grafts; without them git walks to parents the copy never received.
    shallow = os.path.join(src, git('-C', src, 'rev-parse', '--git-common-dir', text=True).strip(), 'shallow')
    if os.path.exists(shallow):
        shutil.copy(shallow, os.path.join(repo, 'shallow'))
    git('--git-dir', repo, 'update-ref', 'refs/heads/head', sha)
    git('--git-dir', repo, 'update-ref', 'refs/heads/base', base)
    trees = {}
    for name, rev in (('head', sha), ('base', base)):
        trees[name] = os.path.join(out, name)
        git('--git-dir', repo, 'worktree', 'add', '-q', '--detach', trees[name], rev)
    return trees


def prepare(args_path, A, judge, xf, n, parent=None, groups=()):
    """Build xf-<n>/ beside args_path and return the path of the args it writes there."""
    here = os.path.dirname(os.path.abspath(args_path))
    out = os.path.join(here, f'xf-{n}')
    os.makedirs(out)
    trees = build_trees(A['head_worktree'], A['sha'], A['base_sha'], out)
    parent = parent or A['parent_round']
    A.update(head_worktree=trees['head'], base_worktree=trees['base'], critical_pass=n, parent_round=parent,
             round_dir=os.path.join(parent, f'critical-{n}'), model=xf['model'])
    A.setdefault('stages', {}).setdefault('verifier', {})['model'] = judge
    # The hot groups rerun as code finders over the closed round's blanked inputs; the planner already ran there.
    if groups: A.update(cross_groups=list(groups), planner={})
    for key, name in PRIORS.items():
        f = pathlib.Path(here, name)
        if f.exists():
            A[key] = json.loads(f.read_text())
    new_args = os.path.join(out, 'args.json')
    pathlib.Path(new_args).write_text(json.dumps(A, indent=1))
    return new_args


def main(argv):
    i = argv.index('--judge-model') if '--judge-model' in argv else -1
    w = argv.index('--word') if '--word' in argv else -1
    if not argv or argv[0].startswith('-') or i < 0 or i + 1 >= len(argv) or w < 0 or w + 1 >= len(argv):
        print(next(l.strip() for l in __doc__.splitlines() if l.strip().startswith('./scripts/')), file=sys.stderr)
        return 2
    args_path, judge, word = argv[0], argv[i + 1], argv[w + 1]
    if not judge.startswith('claude-'):
        return fail(f'--judge-model {judge}: the judge runs on `claude -p` only under a claude-* model id')
    if not ROOT:
        return fail('no workspace found: set WORKSPACE_ROOT, call this through the workspace\'s scripts/ link, or run it '
                    'from inside the workspace, since models.json is the workspace\'s')
    cfg = json.loads(pathlib.Path(CONFIG).read_text())
    try:
        xf = cross_family()
    except KeyError as e:
        return fail(f'the review_cross_family task in models.json lists profile {e}, which it does not define')
    except ValueError as e:
        return fail(str(e))
    words = [k for k in cfg.get('presets', {}) if not k.startswith('_')] + ['fix']
    after = xf.get('after', words)
    if not isinstance(after, list):
        return fail(f'review_cross_family.after in models.json is {json.dumps(after)}: a list of words, or no key for every word')
    # A word the config or the caller misspells would turn the pass off in silence.
    if unknown := [x for x in [word, *after] if x not in words]:
        return fail(f'{", ".join(unknown)}: not a word, which are {", ".join(words)}')
    if word not in after:
        print(f'cross-family-pass: review_cross_family.after in models.json leaves out {word}, so nothing runs')
        return 0
    if not xf.get('model') or not xf.get('harness'):
        return fail('the review_cross_family task in models.json has no available profile with a model and a harness')
    A = json.loads(pathlib.Path(args_path).read_text())
    # The groups the closed round's return names under cross_family, written by the master to the --groups file.
    g = argv.index('--groups') if '--groups' in argv else -1
    groups = []
    if g >= 0:
        try:
            raw = json.loads(pathlib.Path(argv[g + 1]).read_text())
        except (IndexError, OSError, ValueError) as e:
            return fail(f'--groups needs the closed round\'s cross_family as JSON: {e}')
        groups = raw.get('groups', []) if isinstance(raw, dict) else raw
        if not isinstance(groups, list) or not all(isinstance(x, dict) and x.get('angles') for x in groups):
            return fail('--groups holds no list of {group, angles, files, diff_file_blank}, the runner\'s cross_family.groups')
    bounds = A.get('preset') == 'critical' and any((x or {}).get('topics') for x in A.get('topic_groups') or [])
    # A round with neither a bound nor a hot group gets no pass.
    if not bounds and not groups:
        print('cross-family-pass: no grouped bound and no hot group, so no cross-family pass runs')
        return 0
    parent = A.get('parent_round') or (A.get('round_dir') if groups else None)
    if not parent or not os.path.isdir(parent):
        return fail(f'{args_path} names no closed round: run ./scripts/review-setup.sh with --round-dir <the closed round>, '
                    'and for bounds --preset critical with them as --group/--topic')
    # A critical-<k>/ that holds no claims.md is a run that stopped before writing, which this pass takes over.
    done = [int(m.group(1)) for d in os.listdir(parent)
            if (m := re.fullmatch(r'critical-(\d+)', d)) and os.path.exists(os.path.join(parent, d, 'claims.md'))]
    n = max(done, default=0) + 1
    out = os.path.join(os.path.dirname(os.path.abspath(args_path)), f'xf-{n}')
    cmd = ['node', os.path.join(HERE, 'run-local.mjs'), os.path.join(out, 'args.json'),
           '--harness', xf['harness'], '--model', xf['model']] + (['--variants', xf['variants']] if xf.get('variants') else [])
    if '--dry-run' in argv:
        print(f'critical-{n}: {" ".join(cmd)}')
        return 0
    if os.path.exists(out):
        return fail(f'{out} exists from an earlier run; name it to the user rather than reuse or delete it')
    prepare(args_path, A, judge, xf, n, parent, groups)
    print(' '.join(cmd))
    return subprocess.run(cmd).returncode


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
