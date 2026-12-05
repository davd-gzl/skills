#!/usr/bin/env python3
"""What a review round will run, from scripts/workflows/review-pipeline.json.

    ./scripts/review-plan.py [--preset quick|standard|deep|critical] [--own-pr] [--model <session model>] [--suite-min N] [--compare] [--candidates N] [--topics N] [--topic <text> ...] [--group <text> --topic <text> ... ...] [--config path] [--set stage.key=value ... [--write]]
                             [--diff <worktree> <base> <head>] [--catalog file] [--material file] [--material-out file] [--diff-out file] [--bundles file] [--risk <risk.json>] [--sections <sections.json>] [--rules-out dir] [--extra stage=path#Heading ...]

Prints one table of the stages, model, effort, caps and what each reads, one row a finder the runner packs, then the
projected round: agents, output tokens, cache read, cache write and minutes, from the _baseline the file carries. That
projection is the ceiling, every finder returning its cap, and a second line gives the floor beneath it, one candidate
per finder, which is where a diff with material for one bundle lands. --candidates N, a count from a prior round,
collapses the two to one figure. --set applies a knob to this projection alone, and --write saves every --set to the
file --config names, so `/ws:review set finder effort high` is `--config <copy> --set finder.effort=high --write`; a
value that parses as a number or a bool is stored as one, a comma list as a list. --write is refused on the skills
repository's own scripts/workflows/review-pipeline.json, a public file: it saves only to a consumer's copy.

The shape is review-pipeline.js's: one planner agent where the word runs one; the whole diff one part, its tests
riding with their code, read by a defects finder and, where it changes code and the preset reads craft, a craft finder; claims
only on +claims, one finder over the files whose claims change; page in its own; one finder per topic group and per
loose topic, each with the runner's label; and the judges batched by the proof they build, verifier.batch_proven,
verifier.batch_scratch and verifier.read_batch, a read judge on a hot file on the judges' own model. The master runs
round assemble and writes the draft and the overview in the session, and the clock counts the draft at
_baseline.draft_min. What only the planner knows, its parts, its question finders, the design angle and the second
wave it plans, the plan names and prices none of. The planner is priced
from the earlier pipeline's reflector, a read-only agent over the same diff; the wave over unfinished units and the
judges' wave over the other bugs they report are not priced, until a round of this runner measures them.

--diff measures the diff's material and gates the angles on it: claims a comment, a doc or a
decision record, removed a deleted line, page a file a visitor sees rendered, craft an added line; lines and reach
always run, and the catalog where --sections names a touched section, as the workflow runs it only then.
--material-out writes that measurement as JSON for the workflow's args.material, and --diff-out writes the diff itself
with twenty lines of context, which the workflow hands every stage as args.diff_file so no agent re-derives it, and a
twin beside it, args.diff_file_blank, for the finders that read the blanked tree: the same diff taken between copies of
both sides' changed files that blank-comments.py blanked, so every comment and docstring goes, no code does, and every
line number is the original's. The finder cap is flat, finder.cap, whatever the diff's size: it is sized on yield, the
confirm rate per candidate rank that ./scripts/review-retro.py --ranks prints. --rules-out writes one file per stage
whose config entry carries a skills list, the planner's today, rules-<stage>.md, holding the whole files and only the
named sections of that list, plus every --extra stage=path#Heading the parent adds; the workflow takes the directory as
args.rules_dir, since an agent told path#Heading reads the whole file. The finders and the judges read their folder
skills and get no rules file, so an --extra naming them is refused. --model names the session's model, which every stage no review_<stage> task of
models.json names runs on, for the table and the rate the cost is read at. --topic adds one topic, args.topics, counted
as --topics and listed under the table. --group <text> opens a topic group, args.topic_groups, and every --topic after
it, up to the next --group, is that group's; a topic before any --group stays ungrouped. Each group is one bound
finder carrying its topics alone, and each ungrouped topic a finder of its own.

-h or --help prints this text and exits 0.

Exit codes: 0, the plan printed, or --help; 1, any failure, with its reason on stderr: an unknown argument, which
prints this text, an unknown preset, a --group with no --topic, a model set in the config instead of models.json, a
--rules-out section no heading carries, an --extra for a stage with no rules file, --write on the skills repository's
own config, or a git or file read the plan runs failing.
"""
import json
from pathlib import Path
import os, math, re, shutil, subprocess, sys, tempfile
# realpath: called through a consumer's link to this file, the siblings still sit beside the file itself.
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import models  # noqa: E402  each stage's model, per Invariant 11


def workspace_root():
    """The consumer's root: WORKSPACE_ROOT, else the directory above the scripts/ link this file was called through,
    else the nearest directory at or above the current one whose skills/scripts is this file's own directory; None
    with none, and the plan then runs without the workspace's rates and models.json and says so. Never a directory
    merely holding skills/scripts/, which a nested worktree can hold."""
    if os.environ.get('WORKSPACE_ROOT'): return os.path.realpath(os.environ['WORKSPACE_ROOT'])
    called = os.path.abspath(sys.argv[0] if __name__ == '__main__' else __file__)
    if os.path.realpath(called) != called and os.path.basename(os.path.dirname(called)) == 'scripts':
        return os.path.realpath(os.path.dirname(os.path.dirname(called)))
    d = os.path.realpath(os.getcwd())
    while True:
        if os.path.realpath(os.path.join(d, 'skills', 'scripts')) == HERE: return d
        if os.path.dirname(d) == d: return None
        d = os.path.dirname(d)

# The runner's ALL_ANGLES, in its order.
# The runner's ALL_ANGLES, in its order: no tests angle, since ./scripts/test-check runs a Go change's own tests in setup,
# and design dealt only where the planner flags the change design-bearing, which the plan cannot know.
ANGLES = ['lines', 'reach', 'removed', 'catalog', 'rollout', 'page', 'claims', 'craft', 'design']
# The rollout angle's material: a file whose name says a guarantee may live at boot, in a sweep or in a one-shot job.
ROLLOUT_FILE = re.compile(r'(migrat|boot|startup|ready|sweep|cron|command|manage|deploy|seed|init|upgrade|install)', re.I)
# The page angle's material: a file a visitor sees rendered, a template, a stylesheet, or content under a pages or home path.
PAGE_FILE = re.compile(r'(\.(html?|tmpl|gohtml|css|scss|vue|svelte|jsx|tsx)$|(^|/)(pages?|templates?|views?|components?|public|frontend|site|home[^/]*)/|(^|/)home[^/.]*\.(md|gno)$)', re.I)
# Test code: the path rule of round risk, TEST_PATH in tools/src/round/risk.rs, which the runner's isTest() mirrors.
TEST_FILE = re.compile(r'(_test\.(go|rs|gno)$|_filetest\.gno$|(^|/)test_[^/]*\.py$|\.(test|spec)\.[cm]?[jt]sx?$|(^|/)tests?/|(^|/)testdata/)')
COMMENT = re.compile(r'^\+\s*(//|#|/\*|\*)')
# The runner's isDoc: a doc is no code file, and one the claims finder reads where the user names +claims.
DOC_FILE = re.compile(r'(\.(md|mdx|rst|adoc|txt)$|(^|/)(docs|adr|documentation)/)', re.I)


def blank_diff(worktree, base, head, *opts):
    """git diff base head over copies of the changed files blank-comments.py blanked on each side.

    Each side's changed files are blanked by their language's own tool, then committed in turn to a scratch
    repository holding the head's .gitattributes, so the paths, the renames, the function context and every line
    number match the original diff's, and a hunk whose only change was a comment drops out."""
    git = lambda *a: subprocess.run(['git', '--literal-pathspecs', '-C', worktree, *a], capture_output=True, check=True).stdout
    paths = [p for p in git('diff', '--name-only', '-z', base, head).decode().split('\0') if p]
    tmp = tempfile.mkdtemp(prefix='review-plan-blank-')
    try:
        repo = os.path.join(tmp, 'repo')
        subprocess.run(['git', 'init', '-q', repo], capture_output=True, check=True)
        g = lambda *a: subprocess.run(['git', '-C', repo, '-c', 'user.name=r', '-c', 'user.email=r@r', '-c', 'commit.gpgsign=false',
                                       '-c', 'core.hooksPath=/dev/null', *a], capture_output=True, check=True).stdout
        attrs = subprocess.run(['git', '-C', worktree, 'show', f'{head}:.gitattributes'], capture_output=True)
        if attrs.returncode == 0:
            open(os.path.join(repo, '.git', 'info', 'attributes'), 'wb').write(attrs.stdout)
        # The copy is no repository of its own, and no repository above the scratch may lend it one.
        env = dict(os.environ, GIT_CEILING_DIRECTORIES=tmp)
        for side, sha in (('base', base), ('head', head)):
            src, dst = os.path.join(tmp, side), os.path.join(tmp, side + '-blank')
            os.makedirs(src)
            have = [p for p in git('ls-tree', '-r', '-z', '--name-only', sha, '--', *paths).decode().split('\0') if p] if paths else []
            if have:
                subprocess.run(['tar', '-x', '-C', src], input=git('archive', '--format=tar', sha, '--', *have), check=True)
            subprocess.run([os.path.join(HERE, 'blank-comments.py'), src, dst],
                           capture_output=True, check=True, env=env)
            for e in os.listdir(repo):
                if e != '.git':
                    p = os.path.join(repo, e)
                    shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)
            shutil.copytree(dst, repo, symlinks=True, dirs_exist_ok=True)
            g('add', '-A'); g('commit', '-q', '--allow-empty', '-m', side)
        return g('diff', *opts, 'HEAD~1', 'HEAD').decode()
    finally:
        shutil.rmtree(tmp, True)


def material(worktree, base, head):
    run = lambda *a: subprocess.run(['git', '-C', worktree, 'diff', *a, base, head], capture_output=True, text=True, check=True).stdout
    files = [l for l in run('--name-only').split('\n') if l]
    added = deleted = 0
    for l in run('--numstat').split('\n'):
        a, d, *_ = (l.split('\t') + ['0', '0'])[:3] if l else ('0', '0')
        added += int(a) if a.isdigit() else 0; deleted += int(d) if d.isdigit() else 0
    # The files whose claims change, which the claims finder reads alone where the user names +claims: an added comment line, a test's
    # header among them, or a doc.
    prose = 0; claim = set(); cur = None
    for l in run().split('\n'):
        if l.startswith('+++ '): cur = l[6:] if l.startswith('+++ b/') else None
        elif l.startswith('+') and COMMENT.match(l):
            prose += 1
            if cur: claim.add(cur)
    prose += sum(1 for f in files if f.endswith('.md'))
    return {'files': len(files), 'added_lines': added, 'deleted_lines': deleted,
            'claim_files': sorted(claim | {f for f in files if DOC_FILE.search(f)}),
            'test_files': sum(1 for f in files if TEST_FILE.search(f)), 'prose_lines': prose,
            'rollout_files': sum(1 for f in files if ROLLOUT_FILE.search(f)), 'doc_files': sum(1 for f in files if DOC_FILE.search(f)),
            'page_files': sum(1 for f in files if PAGE_FILE.search(f))}


def gate(m):
    """The angles the diff gives material to, the runner's HAS: lines and reach always, the catalog where one is named."""
    keep = {'design': False, 'claims': m['prose_lines'] > 0 or m.get('doc_files', 0) > 0, 'removed': m['deleted_lines'] > 0,
            'rollout': m.get('rollout_files', 0) > 0, 'page': m.get('page_files', 0) > 0, 'craft': m.get('added_lines', 0) > 0}
    return [a for a in ANGLES if keep.get(a, True)]


import importlib.util as _ilu
_spec = _ilu.spec_from_file_location('sections', os.path.join(HERE, 'sections.py'))
_sections = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_sections)


def section(text, name):
    out = _sections.section(text, name)
    if out is None:
        sys.exit(f'no heading starts with {name!r}')
    return out


def ruled(cfg):
    """The stages that read a rules file: each whose config entry carries a skills list. A finder and a judge read
    their folder skill instead, so the runner hands them none."""
    return [k for k in cfg if not k.startswith('_') and k != 'presets' and isinstance(cfg[k], dict) and 'skills' in cfg[k]]


def rules_out(cfg, out_dir, extras):
    """One file per stage that reads one, rules-<stage>.md, the runner handing it as that stage's rules."""
    os.makedirs(out_dir, exist_ok=True)
    for s in ruled(cfg):
        entries = list(cfg.get(s, {}).get('skills', [])) + extras.get(s, [])
        parts = []
        for e in entries:
            path, _, head = e.partition('#'); text = open(path).read()
            parts.append(f'<!-- {e} -->\n' + (section(text, head) if head else text))
        p = os.path.join(out_dir, f'rules-{s}.md'); open(p, 'w').write('\n'.join(parts))
        print(f'{p}: {os.path.getsize(p) // 1000}k chars from {len(entries)} entries')
    print()


SESSION = ['session']


def run_on(stage):
    """A stage's model: its own key where the user set one, else the session's, which every stage inherits."""
    return stage.get('model') or SESSION[0]


def parse(v):
    if v in ('true', 'false'): return v == 'true'
    if ',' in v: return [parse(x) for x in v.split(',')]
    try: return int(v)
    except ValueError:
        try: return float(v)
        except ValueError: return v


def main():
    args = sys.argv[1:]
    if args[:1] in (['-h'], ['--help']): print(__doc__.strip()); return
    path = os.path.join(HERE, 'workflows', 'review-pipeline.json')
    cands = None; sets = []; preset = 'standard'; compare = False; diff = None; mat_out = None; mat_in = None; diff_out = None; angles = None; m = None; rules_dir = None; extras = {}; topics = 0; bundles_file = None; risk_file = None; sections_file = None; suite_min = 0; model = None; write = False; own_pr = False; topic_texts = []; catalog = None; groups = []
    i = 0
    while i < len(args):
        if args[i] == '--config': path = args[i + 1]; i += 2
        elif args[i] == '--candidates': cands = int(args[i + 1]); i += 2
        elif args[i] == '--topics': topics = int(args[i + 1]); i += 2  # /ws:review plan: one finder per topic the user named
        elif args[i] == '--topic':
            # A topic after a --group is that group's bound; one before any --group stays ungrouped, a finder of its own.
            if groups: groups[-1]['topics'].append(len(topic_texts))
            else: topics = len(topic_texts) + 1
            topic_texts.append(args[i + 1]); i += 2
        elif args[i] == '--group': groups.append({'group': args[i + 1], 'topics': []}); i += 2
        elif args[i] == '--set': sets.append(args[i + 1]); i += 2
        elif args[i] == '--write': write = True; i += 1  # saves the --set knobs; without it they shape this projection alone
        elif args[i] == '--preset': preset = args[i + 1]; i += 2
        elif args[i] == '--suite-min': suite_min = int(args[i + 1]); i += 2
        elif args[i] == '--compare': compare = True; i += 1
        elif args[i] == '--model': model = args[i + 1]; i += 2  # the session's model, which every stage without a model key runs on
        elif args[i] == '--diff': diff = args[i + 1:i + 4]; i += 4
        elif args[i] == '--catalog': catalog = args[i + 1]; i += 2  # args.catalog: the catalog angle runs only where one is named
        elif args[i] == '--diff-out': diff_out = args[i + 1]; i += 2
        elif args[i] == '--bundles': bundles_file = args[i + 1]; i += 2
        elif args[i] == '--risk': risk_file = args[i + 1]; i += 2  # round risk --json, which setup passes beside --bundles: each file's kind, tier and lines
        elif args[i] == '--sections': sections_file = args[i + 1]; i += 2  # round sections --catalog, which setup passes: the touched sections and their lines
        elif args[i] == '--material-out': mat_out = args[i + 1]; i += 2
        elif args[i] == '--material': mat_in = args[i + 1]; i += 2  # a material file an earlier --material-out wrote, so a projection needs no worktree
        elif args[i] == '--own-pr': own_pr = True; i += 1  # args.own_pr: the round ends at findings.md, no draft
        elif args[i] == '--rules-out': rules_dir = args[i + 1]; i += 2
        elif args[i] == '--extra': st, entry = args[i + 1].split('=', 1); extras.setdefault(st, []).append(entry); i += 2
        else: sys.exit(__doc__)
    empty = [g['group'] for g in groups if not g['topics']]
    if empty: sys.exit(f'review-plan: --group {empty[0]!r} carries no --topic')
    cfg = json.load(open(path))
    for kv in sets:
        k, v = kv.split('=', 1); stage, key = k.split('.', 1)
        if key in ('model', 'read_model'):
            sys.exit(f'review-plan: a model is set in models.json, as the review_{stage} or review_read task, never here')
        cfg.setdefault(stage, {})[key] = parse(v)
    # The default config is the skills repository's own, public file: --write saves only to a consumer's copy.
    if write and os.path.realpath(path) == os.path.realpath(os.path.join(HERE, 'workflows', 'review-pipeline.json')):
        sys.exit('review-plan: --write saves to the config --config names, never the skills repository\'s own '
                 'scripts/workflows/review-pipeline.json; copy it into the workspace and pass --config <that copy>')
    if sets and write:
        raw = open(path).read(); second = raw.split('\n', 2)[1] if raw.count('\n') > 1 else ''
        indent = (len(second) - len(second.lstrip(' '))) or 2  # the file's own indent, so a knob change is a one-line diff
        json.dump(cfg, open(path, 'w'), indent=indent, ensure_ascii=False); open(path, 'a').write('\n')
        print(f'{path}: {", ".join(sets)} written\n')
    elif sets:
        print(f'{", ".join(sets)} applied to this projection; --write saves them to {path}\n')
    # After the --write above, so the models.json overlay never lands in the review config.
    # The consumer's models.json, beside its workspace.json, never one beside this file's skills checkout.
    root = workspace_root()
    if root is None:
        print('No workspace found, so no workspace.json rates and no models.json: every stage priced on the session model '
              'with no dollar figure; set WORKSPACE_ROOT.\n')
    try:
        models.review_models(cfg, models.load(os.path.join(root, 'models.json')) if root else {'profiles': {}, 'tasks': {}})
    except ValueError as e:
        sys.exit(f'review-plan: {e}')
    SESSION[0] = model or 'session'
    if mat_in: m = json.load(open(mat_in))
    if diff:
        m = material(*diff); angles = gate(m)
        # The workflow adds the catalog angle only for args.catalog, so a plan with no catalog deals no finder to it.
        if not catalog: angles = [a for a in angles if a != 'catalog']
        print(f'Diff: {m["files"]} files, +{m["added_lines"]} -{m["deleted_lines"]}, {m["test_files"]} test files, {m["prose_lines"]} comment or doc lines.')
        skipped = [a for a in ANGLES if a not in angles and a not in ('catalog', 'design')]
        print(f'Angles with material: {", ".join(angles)}' + (f'; skipped for no material: {", ".join(skipped)}' if skipped else '; none skipped') + '\n')
        if mat_out: json.dump(m, open(mat_out, 'w')); print(f'material written to {mat_out}\n')
        # The finders follow the bundles round dispatch cuts, never the angle count alone.
        if not bundles_file:
            tmp = tempfile.mkdtemp(prefix='review-plan-'); risk_json = os.path.join(tmp, 'risk.json'); cut = os.path.join(tmp, 'bundles.json')
            rnd = os.path.join(HERE, 'round')
            ok = subprocess.run([rnd, 'risk', *diff, '--json', risk_json], capture_output=True).returncode == 0 and subprocess.run([rnd, 'dispatch', *diff, '--risk', risk_json, '--json', cut], capture_output=True).returncode == 0
            if ok:
                bundles_file = cut; risk_file = risk_file or risk_json
                print(f'Bundles: {len(json.load(open(cut))["bundles"])} from round dispatch, the finders packed from them.\n')
            else: print('Bundles: round dispatch failed, the finders packed over the whole diff.\n')
        if diff_out:
            body = subprocess.run(['git', '-C', diff[0], 'diff', '-U20', '--function-context', diff[1], diff[2]],
                                  capture_output=True, text=True, check=True).stdout
            head = f'# {diff[1][:9]}..{diff[2][:9]}, {m["files"]} files, +{m["added_lines"]} -{m["deleted_lines"]}\n\n'
            open(diff_out, 'w').write(f'{head}```diff\n{body}```\n')
            # The twin for the finders that read the comment-blanked tree, args.diff_file_blank: else the diff hands them the comments back.
            blank_out = diff_out[:-3] + '-blank.md' if diff_out.endswith('.md') else diff_out + '-blank'
            open(blank_out, 'w').write(f'{head}```diff\n{blank_diff(*diff, "-U20", "--function-context")}```\n')
            print(f'diff written to {diff_out}, {len(body)} chars, its comment-blanked twin to {blank_out}\n')
    risk = json.load(open(risk_file)) if risk_file and os.path.exists(risk_file) else None
    sections = (json.load(open(sections_file)).get('sections') or []) if sections_file and os.path.exists(sections_file) else []
    pack_of = lambda c: finders(bundles_file, c, m, catalog, topics, groups, risk, sections)
    if compare:
        print('| Preset | Agents | Output tokens | Opus-equivalent | Cache read | Cache write | Minutes |')
        print('| --- | --- | --- | --- | --- | --- | --- |')
        # The config's own keys, so a preset added or dropped there moves this table with it.
        for name in sorted(k for k in cfg.get('presets', {}) if not k.startswith('_')):
            c = apply(json.loads(json.dumps(cfg)), name); c['_suite_min'] = suite_min; ag, out, eq, mins, cr, cw = project(c, cands, angles, m, topics, len(pack_of(c)))[1:]
            print(f'| {name} | {ag} | ~{out // 1000}k | ~{eq // 1000}k | ~{cr // 1000000}M | ~{cw / 1e6:.1f}M | {clock(mins)} |')
        print('Opus-equivalent weighs each stage by its model price. Projections until the outcome table measures them.')
        return
    if preset:
        cfg = apply(cfg, preset)
        print(f'preset: {preset}\n')
    if rules_dir:
        if stray := sorted(set(extras) - set(ruled(cfg))):
            sys.exit(f'review-plan: --extra {", ".join(stray)}: no rules file for that stage; --extra feeds {", ".join(ruled(cfg))} alone, '
                     'since the finders and the judges read their folder skills')
        rules_out(cfg, rules_dir, extras)
        # The runner is read right after this: a template literal broken by a stray backtick fails the round at launch.
        # The Workflow tool runs the script as an async function body, so the check wraps it the same way.
        js = os.path.join(os.path.dirname(path), 'review-pipeline.js')
        r = subprocess.run(['node', '-e', 'const fs=require("fs"),vm=require("vm");new vm.Script("(async()=>{\\n"+fs.readFileSync(process.argv[1],"utf8").replace(/^export const meta/m,"const meta")+"\\n})")', js], capture_output=True, text=True)
        print(f'{js}: parses' if r.returncode == 0 else f'{js}: DOES NOT PARSE\n{r.stderr.strip()[:600]}', '\n')
    if own_pr: cfg['_own_pr'] = True
    cfg['_suite_min'] = suite_min
    if angles is not None and m:
        f = cfg.get('finder', {}); allowed = f.get('angles')
        runs = [a for a in angles if allowed is None or a in allowed]
        print(f'Angles the word runs: {", ".join(runs) or "none"}\n')
    packing = pack_of(cfg)
    n1 = len(packing)
    # The read judges on a hot file read on the judges' own model rather than read_model: priced by the hot files' share.
    tiers = {x.get('path'): x.get('tier') for x in (risk or {}).get('files', []) if isinstance(x, dict)}
    files = sorted({x for p in packing for x in p['files']})
    hot_files = [x for x in files if tiers.get(x) == 'hot']
    cfg['_hot_share'] = len(hot_files) / len(files) if files else 0
    rows, agents, out, eq, minutes, cr, cw = project(cfg, cands, angles, m, topics, n1)
    low = None if cands else project(cfg, cands, angles, m, topics, n1, floor=True)
    b = cfg.get('_baseline', {})
    print('| Stage | Model | Effort | Knob | Reads | Agents |')
    print('| --- | --- | --- | --- | --- | --- |')
    for r in rows: print('| ' + ' | '.join(str(x) for x in r) + ' |')
    # One row a finder, which the launch reply pastes with the stage table, per Cost in skills/review.md. A test file rides
    # with its code and counts in no finder's lines, so the lines are the code's alone.
    print('\n| Finder | Label | Kind | Files | Code lines | Units |')
    print('| --- | --- | --- | --- | --- | --- |')
    for k, p in enumerate(packing, 1):
        units = ', '.join(a if bid is None else f'{a} over bundle {bid}' for a, bid in p['units'])
        print(f'| {k} | {p["label"]} | {p["kind"]} | {len(p["files"])} | {p["lines"]} | {units} |')
    if any(p['kind'] == 'code' for p in packing) and not cfg.get('planner', {}).get('skip'):
        print('\nNot listed and not priced, since only the planner knows them: its parts, a defects finder and a craft finder each where it '
              'splits the change; the bounds the diff adds or changes, and on a security fix its attack questions, one bound finder per '
              'part holding any; the design angle where it flags the change '
              'design-bearing; its second call and the second wave it plans; and, where models.json names review_cross_family, '
              'the cross-family pass over each part holding a critical bound, an attack or a confirmed Critical or Warning.')
    if topic_texts: print('\nTopics: ' + '; '.join(f'{i}. {t}' for i, t in enumerate(topic_texts, 1)))
    print('\n| Stage | Rules read before anything else |')
    print('| --- | --- |')
    folder = {'finder': 'skills/review-finder/SKILL.md', 'verifier': 'skills/review-judge/SKILL.md'}
    for s in ('planner', 'finder', 'verifier'):
        print(f'| {s} | {folder.get(s) or ", ".join(cfg.get(s, {}).get("skills", []))} |')
    print(f'\nProjected round: {agents} agents, ~{out // 1000}k output tokens, ~{eq // 1000}k opus-equivalent, ~{cr // 1000000}M cache read, ~{cw / 1e6:.1f}M cache write, {clock(minutes)} min wall clock.')
    key = rate_key(SESSION[0])
    print(f'Projected cost: {usd(eq, cr, cw, key) if key else "no rates row in workspace.json for " + SESSION[0] + ", so no dollar figure"}. The launch reply carries this figure; a round costing more than CONTEXT.md of the project lets one spend unasked waits for the word of the user.')
    if not m:
        # A figure with no diff behind it prices the preset, not a target: quoted for a pull request, it is wrong.
        print('No target: this prices the preset on no diff, never a pull request. A target\'s price is --diff <worktree> <base> <head>.')
    if low and low[1] < agents:
        print(f'That is the ceiling, every finder returning its cap. The floor, one candidate per finder, is {low[1]} agents, ~{low[2] // 1000}k output, ~{low[5] // 1000000}M cache read, {clock(low[4])} min: a diff with material for one bundle lands there, and the judge rows above are the count it cannot fill.')
    if minutes[1] > minutes[0]:
        print(f"The clock is a range: the low end is model time alone, the high end adds {suite_min} min of suite per run-shaped judge. A round whose judges run no suite lands at the low end.")
        print("verifier.batch_proven and verifier.batch_scratch are the levers on that half: the run-shaped judges are the candidates over each, so halving a batch doubles its agents and roughly halves the stage at the same tokens per candidate.")
    elif not suite_min:
        print("The clock counts model time alone. Pass --suite-min <minutes>, the measured wall clock of one judge's checks in this project, for the range a round that reruns fixtures against a VM or an integration harness actually takes.")
    print("Not priced: the second wave over the units the finders leave unfinished or come back shallow on and the leads they return, and the judges' wave over the other bugs they report, whose size no round has measured yet, and the master's own round assemble, draft, prose check and overview, which run in the session and its context; the clock counts the draft at _baseline.draft_min.")
    print(f'Baseline: {b.get("measured_on", "none")}. Every number here is a projection until the outcome table measures it.')


def apply(cfg, preset):
    # A name the config does not hold applies nothing and the run still says `preset: <name>`, so a
    # word dropped from the skill survives as a row that reads cheap and costs what standard costs.
    known = [k for k in cfg.get('presets', {}) if not k.startswith('_')]
    if preset not in known and preset != 'standard':
        sys.exit(f"review-plan: no preset {preset!r} in the config; it holds {', '.join(sorted(known))}")
    for k, v in cfg.get('presets', {}).get(preset, {}).items():
        if not isinstance(v, dict): cfg[k] = v; continue  # a scalar knob of the word, budget_total, sits beside the stages
        cfg[k] = {**cfg.get(k, {}), **v}
    return cfg





def finders(path, cfg, m=None, catalog=False, topics=0, groups=(), risk=None, sections=()):
    """The finders review-pipeline.js packs before its planner speaks, mirrored here so the plan and the runner count
    the same. The whole diff is one part, all, a bundle of tests alone joining the bundle whose code shares the longest
    directory with it: a defects finder and, where the preset reads craft, a craft finder take its code angles by kind,
    each reading every file; quick keeps the defects finder alone. No line count and no load splits the first wave. Craft is a code angle; claims
    runs only on +claims, one finder over material.claim_files; page has a finder of its own; one finder per topic
    group and per loose topic. Each finder carries the runner's label."""
    f = cfg.get('finder', {}); allowed = f.get('angles')
    bundles = json.load(open(path))['bundles'] if path else [{'id': 1, 'files': [], 'added': (m or {}).get('added_lines', 0), 'deleted': (m or {}).get('deleted_lines', 0)}]
    rank = {'hot': 0, 'warm': 1, '': 2, 'cold': 3}
    bundles = sorted(bundles, key=lambda b: (rank.get(b.get('tier') or '', 2), b.get('id', 0)))
    rows = {x['path']: x for x in (risk or {}).get('files', []) if isinstance(x, dict) and 'path' in x}
    is_test = lambda x: rows[x].get('kind') == 'test' if x in rows and rows[x].get('kind') else bool(TEST_FILE.search(x))
    is_doc = lambda x: bool(DOC_FILE.search(x))
    is_code = lambda x: not is_test(x) and not is_doc(x)
    def code_lines(b):
        fs = b.get('files', [])
        if fs and all(x in rows for x in fs): return sum(rows[x].get('added', 0) + rows[x].get('deleted', 0) for x in fs if not is_test(x))
        return round((b.get('added', 0) + b.get('deleted', 0)) * sum(1 for x in fs if not is_test(x)) / max(1, len(fs)))
    # The tests ride with their code, as the runner's attachTests() does.
    def depth(a, b):
        n = 0
        for p, q in zip(a.split('/') if a else [], b.split('/') if b else []):
            if p != q: break
            n += 1
        return n
    tested = lambda p: re.sub(r'(^|/)(tests?|testdata)(/.*)?$', '', os.path.dirname(p))
    homes = [b for b in bundles if any(is_code(x) for x in b.get('files', []))]
    into = {id(b): {**b, 'files': list(b.get('files', [])), 'sources': [b]} for b in homes}
    out_b = []
    for b in bundles:
        fs = b.get('files', [])
        if id(b) in into: out_b.append(into[id(b)]); continue
        if homes and fs and all(is_test(x) for x in fs):
            score = lambda h: max(depth(tested(t), os.path.dirname(c)) for t in fs for c in h['files'] if is_code(c))
            g = into[id(max(homes, key=lambda h: (score(into[id(h)]), -homes.index(h))))]
            g['files'] += fs; g['sources'].append(b)
            if isinstance(g.get('angles'), list): g['angles'] = sorted(set(g['angles']) | set(b['angles'] if isinstance(b.get('angles'), list) else []))
            continue
        out_b.append({**b, 'sources': [b]})
    for g in out_b: g['code_lines'] = sum(code_lines(s) for s in g['sources'])
    has = lambda a: (a not in ('catalog', 'design') or (a == 'catalog' and catalog)) if not m else {'design': False, 'claims': m.get('prose_lines', 0) > 0 or m.get('doc_files', 0) > 0,
        'removed': m.get('deleted_lines', 0) > 0, 'rollout': m.get('rollout_files', 0) > 0, 'page': m.get('page_files', 0) > 0, 'catalog': bool(catalog), 'craft': m.get('added_lines', 0) > 0}.get(a, True)
    ok_angle = lambda a: (allowed is None or a in allowed) and has(a)
    kind = lambda a: a if a in ('claims', 'page') else 'code'
    # The catalog's touched sections, round sections' output: the catalog angle runs only where one has a line.
    touched = [s for s in (sections or []) if s.get('lines')]
    def angles(b):
        mat = {('craft' if a == 'refactor' else a) for a in b['angles']} if isinstance(b.get('angles'), list) else None
        ok = lambda a: (bool(touched) if a == 'catalog' else any(is_code(x) for x in b.get('files', [])) if a == 'craft'
                        else mat is None or a in mat or a in ('lines', 'reach'))
        return [a for a in ANGLES if ok_angle(a) and kind(a) != 'claims' and ok(a)]
    units = [(a, g) for g in out_b for a in angles(g)]
    # The claims angle runs only where the user names it, +claims in finder.angles: one finder over the files whose
    # comments, docs or test headers the diff changes.
    diff_files = sorted({x for b in bundles for x in b.get('files', [])})
    claim_files = [x for x in (m or {}).get('claim_files', []) if x in diff_files] if m and isinstance(m.get('claim_files'), list) else [x for x in diff_files if is_doc(x) or is_test(x)]
    if (allowed is None or 'claims' in allowed) and claim_files:
        units.append(('claims', {'id': 'claims', 'files': claim_files, 'code_lines': 0}))
    # The whole diff is one group, all: its code angles go to two finders by kind, defects and craft, the runner's
    # CRAFT_ANGLES, each reading every file; claims and page one finder each. No line count and no load splits the first
    # wave.
    craft = ('craft', 'design')
    out = []
    for k in ('code', 'claims', 'page'):
        us = [(a, b) for a, b in units if kind(a) == k]
        if not us: continue
        names = [a for a in ANGLES if any(u[0] == a for u in us)]
        kinds = [g for g in ([[a for a in names if a not in craft], [a for a in names if a in craft]] if k == 'code' else [names]) if g]
        for g in kinds:
            mine = [(a, b) for a, b in us if a in g]
            srcs = list({id(b): b for _, b in mine}.values())
            files = [x for b in srcs for x in b.get('files', [])]
            out.append({'kind': k, 'units': [(a, b.get('id')) for a, b in mine], 'files': list(dict.fromkeys(files)),
                        'lines': sum(b['code_lines'] for b in srcs), 'group': 'all'})
    code = [p for p in out if p['kind'] == 'code']
    taken = {}
    def uniq(base):
        taken[base] = taken.get(base, 0) + 1
        return base if taken[base] == 1 else f'{base}-{taken[base]}'
    for p in out:
        names = list(dict.fromkeys(a for a, _ in p['units']))
        p['label'] = uniq(f'find:all:{"+".join(names)}')
    bound = [{'kind': 'bound', 'units': [(f'topic{i + 1}', None) for i in g['topics']], 'files': [], 'lines': 0,
              'label': uniq(f'find:bound-{k + 1}:' + '+'.join(f'topic{i + 1}' for i in g['topics']))} for k, g in enumerate(groups)]
    grouped = {i for g in groups for i in g['topics']}
    loose = [{'kind': 'topic', 'units': [(f'topic{i + 1}', None)], 'files': [], 'lines': 0, 'label': uniq(f'find:topic:topic{i + 1}')} for i in range(topics) if i not in grouped]
    return bound + out + loose


def rate_key(model):
    """The rates row for the session's model: the key that ends its name, provider prefix aside, else None."""
    try:
        keys = json.load(open(Path(workspace_root()) / 'workspace.json'))['rates']['per_million']
    except Exception:
        return None
    name = str(model).split('/')[-1].split('#')[0].lower().replace('.', '-')
    return name if name in keys else None


def usd(out_tokens, cache_read, cache_write, model='claude-opus-5'):
    """The projection in dollars, at the rates workspace.json carries with the date they were read."""
    try:
        r = json.load(open(Path(workspace_root()) / 'workspace.json'))['rates']
        m = r['per_million'][model]
    except Exception:
        return 'no rate table in workspace.json'
    total = out_tokens / 1e6 * m['out'] + cache_read / 1e6 * m['read'] + cache_write / 1e6 * m['write_1h']
    return f"about ${total:,.0f} at {model} rates read {r.get('read', 'undated')}"


def clock(mins):
    """The projected minutes, a range when the judges run a suite and a point when they do not."""
    low, high = mins
    return f'~{low}' if high <= low else f'~{low} to ~{high}'


def project(cfg, cands, angles=None, mat=None, topics=0, nfinders=None, floor=False):
    """The stage rows and the projected round: agents, output, opus-equivalent, minutes, cache read and cache write."""
    b = cfg.get('_baseline', {}); price = b.get('price', {})
    f = cfg['finder']; v = cfg['verifier']; sk = cfg.get('planner', {}); plans = not sk.get('skip')
    cap = f.get('cap', 6)
    run = [a for a in (angles or ANGLES) if f.get('angles') is None or a in f['angles']]  # [] runs no general angle, as the runner reads it
    walk = len(run) + topics
    # The finder count is the runner's packing, which already holds a finder per topic and per topic group; with no
    # bundles named it is one finder per angle walked.
    nf = nfinders if nfinders is not None else walk
    # Every finder returned its cap on the last measured round, so candidates scale with the cap and the angles walked:
    # that is the ceiling, and a diff with material for one bundle cannot fill it. The floor is one candidate per
    # finder, what a stage that runs at all returns, which is what the judge rows are then sized from.
    # A preset whose caps keep no band below Warning, quick's, returns Criticals and Warnings alone: the run-shaped share
    # of what the baseline cap finds, and no read judge.
    crit_only = cap == 0 and (not f.get('missing_test') or f.get('cap_high', 12) == 0)
    n = cands or (nf if floor else round(b.get('candidates', 19) * (cap or b.get('cap', 3)) / b.get('cap', 3) * walk / b.get('finders', 7)))
    if crit_only and not cands and not floor: n = round(n * b.get('run_share', 0.25))
    # finder.small_per_round: the round's Nit and Suggestion slots shared across its finders, the finder's cap the ceiling.
    if f.get('small_per_round') and nf: cap = min(cap, max(1, int(f['small_per_round']) // nf))
    # The ceiling never exceeds what the finders can return: their Nit and Suggestion cap, their Missing test cap and the
    # Criticals and Warnings, which no cap holds and the measured share bounds.
    if not cands and not floor and not crit_only: n = min(n, nf * (cap + f.get('cap_high', 12)))
    # The judges: run-shaped candidates, a Critical, a Warning, a rewrite, run_share of the candidates; the rest read,
    # verifier.read_batch per agent. A finder runs its own Critical and Warning checks, so the projection counts every
    # run-shaped candidate proven, verifier.batch_proven per agent, the floor on judges; each one a finder could not run
    # moves to verifier.batch_scratch. The finders holding run-shaped candidates pay finder_run_out and finder_run_ctx
    # each for the runs.
    runs = n if crit_only else round(n * b.get('run_share', 0.25)); reads = n - runs
    tools = v.get('tools', 20); vb = max(1, v.get('batch_proven', 6)); vs = max(1, v.get('batch_scratch', 2)); rb = max(1, v.get('read_batch', 12))
    # verifier.max_agents caps the run-shaped judges; verifier.skip is 0; the rest ship unrun with their checks named.
    vmax = 0 if v.get('skip') else v.get('max_agents', 10**9)
    vrun = min(math.ceil(runs / vb) if runs else 0, vmax); vread = math.ceil(reads / rb) if reads else 0
    budget = lambda s: f', tools {cfg[s]["tools"]}' if cfg.get(s, {}).get('tools') else ''
    running = min(nf, runs)  # finders that hold a run-shaped candidate, at most one per candidate
    # verifier.read_model, the user's cheaper tier for the read judges; no round has measured how many PLAUSIBLEs go up.
    rm = v.get('read_model')
    rows = [
        (f'finder x{nf}', run_on(f), f['effort'], ('Criticals and Warnings alone' if crit_only else f'cap {cap}, {f.get("cap_high", 12)} Missing test, every Critical and Warning') + (f', {", ".join(run)} only' if f.get('angles') is not None else '')
         + budget('finder'),
         ('the Warning-band checks run by the finder, the artifact written; ' if runs else '') + 'skills/review-finder/SKILL.md; the blanked copy and diff, claims and page the head', nf),
        ('verifier', run_on(v), v['effort'], f'judges: {vb} with the finder\'s artifact or {vs} from scratch per agent at {tools} calls, {rb} reads per agent at {v.get("read_tools", 16)}'
         + (f', reads on {rm} but on a hot file' +('' if rm in price else ', no price row for it, so priced as opus') + f', each PLAUSIBLE judged again on {run_on(v)} and not priced' if rm else ''),
         'skills/review-judge/SKILL.md: the artifact rerun, the code read, the base where causal; a read for the rest', vrun + vread),
        ('planner', run_on(sk), sk.get('effort', 'high'), 'skipped' if not plans else budget('planner').strip(', '), 'the blanked diff, the risk table and the touched sections: the bounds the diff adds and the files read together', 1 if plans else 0),
    ]
    fo = b.get('finder_out_high', 40000) if f['effort'] in ('high', 'medium') else b.get('finder_out', 70000)
    # A budgeted judge stops early: its tokens and minutes scale with tools over the unbudgeted baseline.
    cut = min(1, tools / b.get('tools', 30))
    # The stage minutes were measured on a 740-line bundle; a shorter read is a shorter stage, down to the floor an agent
    # spends opening its context and reading its rules, about two fifths of the measured minute.
    added = (mat or {}).get('added_lines', 700) if mat else 700
    scale = min(1.0, max(0.4, added / 700)); wscale = min(1.0, max(0.4, n / 40))
    # A judge writes for the candidates it holds: a batch of one on a six-wide judge is a sixth of the measured agent, down to a floor.
    fill_run = min(1.0, max(0.3, runs / (vrun * vb))) if vrun else 0; fill_read = min(1.0, max(0.3, reads / (vread * rb))) if vread else 0
    vrun_out = round(vrun * b.get('judge_run_out', 25000) * cut * fill_run); vread_out = round(vread * b.get('judge_read_out', 13500) * fill_read)
    per = [round(nf * fo * scale + running * b.get('finder_run_out', 15000) * max(0.5, scale)), vrun_out + vread_out,
           round(b.get('planner_out', 30000) * max(0.4, scale)) if plans else 0]
    out = sum(per)
    eq = sum(int(t * price.get(r[1], 1.0)) for t, r in zip(per, rows))
    # The read judges' share priced at read_model's rate instead of the judges' own, but those on a hot file, which
    # read on the judges' own model, as the runner's hotRead() sends them.
    if rm: eq += int(vread_out * (1 - cfg.get('_hot_share', 0)) * (price.get(rm, 1.0) - price.get(run_on(v), 1.0)))
    agents = sum(r[5] for r in rows)
    # The chain is the planner, the finders with their runs, one judge, then the master's draft, none on an own pull request.
    minutes = round(((8 if plans else 0) + b.get('finder_min', 8) + (4 if runs else 0) + b.get('verifier_min', 15) * cut * 0.5) * scale
                    + (0 if cfg.get('_own_pr') else b.get('draft_min', 16)) * wscale)
    # The clock's other half is the suite, which no per-agent figure carries: a judge that reruns a fixture against a VM
    # or an integration harness spends minutes the model is not thinking in. suite_min is the measured wall clock of one
    # run-shaped judge's checks for the project, and the projection is a range, the point above and the point plus what
    # the run-shaped batches spend.
    minutes_high = minutes + vrun * int(cfg.get('_suite_min') or b.get('suite_min', 0))
    # Cache read is agents times calls times context per call, per stage; a finder's runs add finder_run_ctx each.
    turns = b.get('stage_turns', {}); ctx = b.get('stage_ctx', {})
    cr = (nf * turns.get('finder', 30) * ctx.get('finder', 100000) * scale
          + (vrun + vread) * turns.get('verifier', 30) * ctx.get('verifier', 100000) * cut * fill_run
          + (turns.get('planner', 12) * ctx.get('planner', 90000) * max(0.4, scale) if plans else 0)
          + running * b.get('finder_run_ctx', 1000000))
    cw = round(cr * b.get('cache_write_share', 0.035))
    return rows, agents, out, eq, (minutes, minutes_high), round(cr), cw


if __name__ == '__main__':
    main()
