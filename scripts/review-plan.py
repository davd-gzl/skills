#!/usr/bin/env python3
"""What a review round will run, from scripts/workflows/review-pipeline.json.

    ./scripts/review-plan.py [--preset light|standard|heavy|critical] [--own-pr] [--critical-path] [--model <session model>] [--suite-min N] [--compare] [--candidates N] [--topics N] [--topic <text> ...] [--group <text> --topic <text> ... ...] [--config path] [--set stage.key=value ... [--write]]
                             [--diff <worktree> <base> <head>] [--catalog file] [--material file] [--material-out file] [--diff-out file] [--risk <risk.json>] [--sections <sections.json>] [--rules-out dir] [--extra stage=path#Heading ...]

Prints one table of the stages, model, effort, the bands kept and what each reads, one row a finder the runner packs,
naming its bundle and its framing, a line counting the bundles and the critical ones, then the
projected round: agents, output tokens, cache read, cache write and minutes, from the _baseline the file carries. A
finder runs at finder.effort on a critical bundle and at finder.effort_off_critical elsewhere, as the runner runs it.
--critical-path is args.critical_path, which makes every bundle holding code critical, as a hot file makes its own. That
projection is the ceiling, every finder returning what the measured round's did, and a second line gives the floor
beneath it, one candidate per finder, which is where a diff with material for one bundle lands. --candidates N, a count from a prior round,
collapses the two to one figure. --set applies a knob to this projection alone, and --write saves every --set to the
file --config names, so `/ws:review set finder effort high` is `--config <copy> --set finder.effort=high --write`; a
value that parses as a number or a bool is stored as one, a comma list as a list. --write is refused on the skills
repository's own scripts/workflows/review-pipeline.json, a public file: it saves only to a consumer's copy.

The shape is review-pipeline.js's: no planner; the changed code of the risk table, --risk, cut into bundles of up to
finder.bundle_lines, its tests riding with their code, each bundle read by two finders, one on light; claims only on +claims, one finder
over the files whose claims change; page in its own; one finder per topic group and per loose topic, each with the
runner's label; a reflector; and a judge a bundle, its candidates in file order, a bundle split where its code files
pass verifier.budget_lines, and a judge more for each cross-family finder's candidates. The master runs
round assemble and writes the draft and the overview in the session, and the clock counts the draft at
_baseline.draft_min. The judge's wave over the other bugs it reports is not priced, until a round of this runner
measures it. A finder's turns, context and output are the baseline's whatever its bundle's lines, and the projection
says so, since one round measured them.

--diff measures the diff's material and gates the angles on it: claims a comment, a doc or a
decision record, removed a deleted line, page a file a visitor sees rendered, craft an added line; lines and reach
always run, and the catalog where --sections names a touched section, as the workflow runs it only then.
--material-out writes that measurement as JSON for the workflow's args.material, and --diff-out writes the diff itself
with twenty lines of context, which the workflow hands every stage as args.diff_file so no agent re-derives it, and a
twin beside it, args.diff_file_blank, for the finders that read the blanked tree: the same diff taken between copies of
both sides' changed files that blank-comments.py blanked, so every comment and docstring goes, no code does, and every
line number is the original's. --rules-out writes one file per stage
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
own config, or a git or file read the plan runs failing; 2, a --set key the stage holds in neither the config nor a
preset, named on stderr.
"""
import json
from pathlib import Path
import os, math, re, shutil, subprocess, sys, tempfile
# realpath: called through a consumer's link to this file, the siblings still sit beside the file itself.
HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import models  # noqa: E402  each stage's model, per Invariant 11


def workspace_root():
    """The consumer's root, as ./scripts/workspace-root beside this file prints it; None with none, and the plan then
    runs without the workspace's rates and models.json and says so."""
    r = subprocess.run([os.path.join(HERE, 'workspace-root'), sys.argv[0] if __name__ == '__main__' else __file__],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None

# The angles a preset may list, which the projection prices by count: no tests angle, since ./scripts/test-check runs
# a Go change's own tests in setup. The runner no longer deals angles by name; this list only sizes the estimate.
ANGLES = ['lines', 'reach', 'removed', 'catalog', 'rollout', 'security', 'page', 'claims', 'craft', 'design']
# The angles that read changed code alone, for the estimate.
CODE_ANGLES = ('craft', 'security')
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
            'rollout': m.get('rollout_files', 0) > 0, 'page': m.get('page_files', 0) > 0, **{a: m.get('added_lines', 0) > 0 for a in CODE_ANGLES}}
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
    cands = None; sets = []; preset = 'standard'; compare = False; diff = None; mat_out = None; mat_in = None; diff_out = None; angles = None; m = None; rules_dir = None; extras = {}; topics = 0; risk_file = None; sections_file = None; suite_min = 0; model = None; write = False; own_pr = False; critical_path = False; topic_texts = []; catalog = None; groups = []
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
        elif args[i] == '--risk': risk_file = args[i + 1]; i += 2  # round risk --json, which setup passes: the changed files, each with its kind, tier and lines
        elif args[i] == '--sections': sections_file = args[i + 1]; i += 2  # round sections --catalog, which setup passes: the touched sections and their lines
        elif args[i] == '--material-out': mat_out = args[i + 1]; i += 2
        elif args[i] == '--material': mat_in = args[i + 1]; i += 2  # a material file an earlier --material-out wrote, so a projection needs no worktree
        elif args[i] == '--own-pr': own_pr = True; i += 1  # args.own_pr: the round ends at findings.md, no draft
        elif args[i] == '--critical-path': critical_path = True; i += 1  # args.critical_path: every bundle with code is critical
        elif args[i] == '--rules-out': rules_dir = args[i + 1]; i += 2
        elif args[i] == '--extra': st, entry = args[i + 1].split('=', 1); extras.setdefault(st, []).append(entry); i += 2
        else: sys.exit(__doc__)
    empty = [g['group'] for g in groups if not g['topics']]
    if empty: sys.exit(f'review-plan: --group {empty[0]!r} carries no --topic')
    cfg = json.load(open(path))
    for kv in sets:
        k, v = kv.split('=', 1); stage, key = k.split('.', 1)
        if key in ('model', 'read_model'):
            sys.exit(f'review-plan: a model is set in models.json, as the review_{stage} task, never here')
        # A key no stage or preset entry holds is one the runner never reads, so setting it would change nothing.
        held = set(cfg.get(stage) or {}) | {x for p in cfg.get('presets', {}).values() if isinstance(p, dict) for x in (p.get(stage) or {})}
        if key not in held:
            print(f'review-plan: --set {k}: the {stage} stage holds no key {key!r}', file=sys.stderr); sys.exit(2)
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
        print(f'Diff: {m["files"]} files, +{m["added_lines"]} -{m["deleted_lines"]}, {m["test_files"]} test files, {m["prose_lines"]} comment or doc lines.\n')
        if mat_out: json.dump(m, open(mat_out, 'w')); print(f'material written to {mat_out}\n')
        # The finders follow the bundles the runner cuts from the risk table's changed files, never the angle count alone.
        if not risk_file:
            risk_json = os.path.join(tempfile.mkdtemp(prefix='review-plan-'), 'risk.json')
            if subprocess.run([os.path.join(HERE, 'round'), 'risk', *diff, '--json', risk_json], capture_output=True).returncode == 0:
                risk_file = risk_json
            else: print('Risk table: round risk failed, the finders packed over no file.\n')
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
    sections_json = json.load(open(sections_file)) if sections_file and os.path.exists(sections_file) else {}
    sections = sections_json.get('sections') or []
    excluded = set(sections_json.get('excluded') or [])
    pack_of = lambda c: finders(c, m, catalog, topics, groups, risk, sections, excluded, critical_path)
    # The judges' batches follow the bundles the runner cuts, which a preset running no code finder, critical's, still
    # cuts: counted with every code angle on, and the cross-family tail from the finders the preset runs.
    judged = lambda c: (bundles_of(pack_of({**c, 'finder': {**c.get('finder', {}), 'angles': None}}),
                                   int((c.get('verifier') or {}).get('budget_lines') or (c.get('finder') or {}).get('bundle_lines') or 400))
                        + sum(1 for p in pack_of(c) if p.get('slot') == 'A:xf'))
    if compare:
        print('| Preset | Agents | Output tokens | Opus-equivalent | Cache read | Cache write | Minutes |')
        print('| --- | --- | --- | --- | --- | --- | --- |')
        # The config's own keys, so a preset added or dropped there moves this table with it.
        for name in sorted(k for k in cfg.get('presets', {}) if not k.startswith('_')):
            # The cross-family finders run on the second provider's account, set aside as the single-preset plan does.
            c = apply(json.loads(json.dumps(cfg)), name); c['_suite_min'] = suite_min; p = [x for x in pack_of(c) if x.get('slot') != 'A:xf']
            ag, out, eq, mins, cr, cw = project(c, cands, angles, m, topics, len(p), off=off_critical(c, p), bundles=judged(c))[1:]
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
    packing = pack_of(cfg)
    # The cross-family finders run on the second provider's account, so the projection prices the session's finders
    # alone and they get a row of their own.
    xfs = [p for p in packing if p.get('slot') == 'A:xf']
    own = [p for p in packing if p.get('slot') != 'A:xf']
    n1 = len(own); off = off_critical(cfg, own)
    rows, agents, out, eq, minutes, cr, cw = project(cfg, cands, angles, m, topics, n1, off=off, bundles=judged(cfg))
    low = None if cands else project(cfg, cands, angles, m, topics, n1, floor=True, off=off, bundles=judged(cfg))
    if xfs:
        rows.insert(1, (f'cross-family finder x{len(xfs)}', (cfg.get('cross_family') or {}).get('model'), 'its harness',
                        'framing A, the reflector never waiting on it', 'skills/review-finder/SKILL.md, on its own account, outside the projection below', len(xfs)))
    b = cfg.get('_baseline', {})
    print('| Stage | Model | Effort | Knob | Reads | Agents |')
    print('| --- | --- | --- | --- | --- | --- |')
    for r in rows: print('| ' + ' | '.join(str(x) for x in r) + ' |')
    # One row a finder, which the launch reply pastes with the stage table, per Cost in skills/review.md. A test file rides
    # with its code and counts in no finder's lines, so the lines are the code's alone.
    print('\n| Finder | Label | Kind | Bundle | Files | Code lines | Framing |')
    print('| --- | --- | --- | --- | --- | --- | --- |')
    for k, p in enumerate(packing, 1):
        framing = p.get('framing') or ', '.join(a for a, _ in p['cells'])
        print(f'| {k} | {p["label"]} | {p["kind"]} | {p.get("bundle", "")} | {len(p["files"])} | {p["lines"]} | {framing} |')
    # The bundles the runner cuts, the line setup reads the cross-family finder count from before it names the trees.
    bundles = {p['bundle']: p for p in packing if p['kind'] == 'code'}
    if bundles:
        crit = sum(1 for p in bundles.values() if p['critical'])
        xf = (cfg.get('cross_family') or {}).get('model')
        nxf = sum(1 for p in packing if p.get('slot') == 'A:xf')
        print(f'\nBundles: {len(bundles)} of at most {int(cfg.get("finder", {}).get("bundle_lines") or 400)} lines of code, {crit} critical, '
              f'{nxf} cross-family finder{"" if nxf == 1 else "s"}. A critical bundle\'s B finder, or its one finder on light, also takes the bound angle'
              + (f', and one more finder on framing A runs on {xf} over each code bundle, so the round launches under run-local.mjs' if nxf else '') + '.')
    if topic_texts: print('\nTopics: ' + '; '.join(f'{i}. {t}' for i, t in enumerate(topic_texts, 1)))
    print('\n| Stage | Rules read before anything else |')
    print('| --- | --- |')
    folder = {'finder': 'skills/review-finder/SKILL.md', 'verifier': 'skills/review-judge/SKILL.md'}
    for s in ('finder', 'verifier'):
        print(f'| {s} | {folder[s]} |')
    print(f'\nProjected round{f", {len(xfs)} cross-family finder" + ("" if len(xfs) == 1 else "s") + " aside" if xfs else ""}: {agents} agents, ~{out // 1000}k output tokens, ~{eq // 1000}k opus-equivalent, ~{cr // 1000000}M cache read, ~{cw / 1e6:.1f}M cache write, {clock(minutes)} min wall clock.')
    turns, ctx = b.get('stage_turns', {}).get('finder', 30), b.get('stage_ctx', {}).get('finder', 100000)
    print(f'Each finder is priced at {turns} turns of ~{ctx // 1000}k context whatever its bundle\'s code lines: the baseline measured one round, '
          'and how a finder\'s turns grow with its lines is unmeasured. The clock scales with the added lines against 700, unmeasured too.')
    key = rate_key(SESSION[0])
    print(f'Projected cost: {usd(eq, cr, cw, key) if key else "no rates row in workspace.json for " + SESSION[0] + ", so no dollar figure"}. The launch reply carries this figure; a round costing more than CONTEXT.md of the project lets one spend unasked waits for the word of the user.')
    if not m:
        # A figure with no diff behind it prices the preset, not a target: quoted for a pull request, it is wrong.
        print('No target: this prices the preset on no diff, never a pull request. A target\'s price is --diff <worktree> <base> <head>.')
    # One judge a bundle holds the floor's agents at the ceiling's on any diff with code, so the floor shows by its output.
    if low and low[2] < out:
        print(f'That is the ceiling, every finder returning what the measured round\'s did. The floor, one candidate per finder, is {low[1]} agents, ~{low[2] // 1000}k output, ~{low[5] // 1000000}M cache read, {clock(low[4])} min: a diff with material for one bundle lands there, and the judge rows above are the count it cannot fill.')
    if minutes[1] > minutes[0]:
        print(f"The clock is a range: the low end is model time alone, the high end adds {suite_min} min of suite per run-shaped candidate the judge reruns. A round whose judge runs no suite lands at the low end.")
    elif not suite_min:
        print("The clock counts model time alone. Pass --suite-min <minutes>, the measured wall clock of one judge's checks in this project, for the range a round that reruns fixtures against a VM or an integration harness actually takes.")
    print("Not priced: the judge's wave over the other bugs it reports, whose size no round has measured yet, and the master's own round assemble, draft, prose check and overview, which run in the session and its context; the clock counts the draft at _baseline.draft_min.")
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





def finders(cfg, m=None, catalog=False, topics=0, groups=(), risk=None, sections=(), excluded=(), critical_path=False):
    """The finders review-pipeline.js packs, mirrored here so the plan and the runner count the same: the changed code
    cut into bundles as its cutBundles() cuts them, two finders a bundle, one on light, and a cross-family one on every
    code bundle where the config names that model, light aside; a bundle is critical when it holds a hot file, or holds code under
    critical_path; claims runs only on +claims,
    one finder over material.claim_files; page has a finder of its own; one finder per topic group and per loose topic.
    Each finder carries the runner's label, and a code finder its bundle, whether that bundle is critical, and its framing."""
    f = cfg.get('finder', {}); allowed = f.get('angles')
    rows = {x['path']: x for x in (risk or {}).get('files', []) if isinstance(x, dict) and 'path' in x}
    # The changed files, the runner's DIFF_FILES: the risk table's, a generated file and one only the catalog's
    # ## Excluded owns aside, since no finder reads either.
    risk_files = [x for x in rows if rows[x].get('kind') != 'generated' and x not in excluded]
    bundles = [{'id': 1, 'files': risk_files, 'added': (m or {}).get('added_lines', 0), 'deleted': (m or {}).get('deleted_lines', 0)}]
    rank = {'hot': 0, 'warm': 1, '': 2, 'cold': 3}
    bundles = sorted(bundles, key=lambda b: (rank.get(b.get('tier') or '', 2), b.get('id', 0)))
    is_test = lambda x: rows[x].get('kind') == 'test' if x in rows and rows[x].get('kind') else bool(TEST_FILE.search(x))
    is_doc = lambda x: bool(DOC_FILE.search(x))
    # A file only the catalog's ## Excluded owns is read by no finder, like a generated one, as in the runner.
    is_code = lambda x: not is_test(x) and not is_doc(x) and (rows.get(x) or {}).get('kind') != 'generated' and x not in excluded
    def code_lines(b):
        fs = b.get('files', [])
        if fs and all(x in rows for x in fs): return sum(rows[x].get('added', 0) + rows[x].get('deleted', 0) for x in fs if is_code(x))
        return round((b.get('added', 0) + b.get('deleted', 0)) * sum(1 for x in fs if is_code(x)) / max(1, len(fs)))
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
        'removed': m.get('deleted_lines', 0) > 0, 'rollout': m.get('rollout_files', 0) > 0, 'page': m.get('page_files', 0) > 0, 'catalog': bool(catalog), **{c: m.get('added_lines', 0) > 0 for c in CODE_ANGLES}}.get(a, True)
    ok_angle = lambda a: (allowed is None or a in allowed) and has(a)
    kind = lambda a: a if a in ('claims', 'page') else 'code'
    # The catalog's touched sections, round sections' output: the catalog angle runs only where one has a line.
    touched = [s for s in (sections or []) if s.get('lines')]
    def angles(b):
        mat = {('craft' if a == 'refactor' else a) for a in b['angles']} if isinstance(b.get('angles'), list) else None
        ok = lambda a: (bool(touched) if a == 'catalog' else any(is_code(x) for x in b.get('files', [])) if a in CODE_ANGLES
                        else mat is None or a in mat or a in ('lines', 'reach'))
        return [a for a in ANGLES if ok_angle(a) and kind(a) != 'claims' and ok(a)]
    cells = [(a, g) for g in out_b for a in angles(g)]
    # The claims angle runs only where the user names it, +claims in finder.angles: one finder over the files whose
    # comments, docs or test headers the diff changes.
    diff_files = sorted({x for b in bundles for x in b.get('files', [])})
    claim_files = [x for x in (m or {}).get('claim_files', []) if x in diff_files] if m and isinstance(m.get('claim_files'), list) else [x for x in diff_files if is_doc(x) or is_test(x)]
    if (allowed is None or 'claims' in allowed) and claim_files:
        cells.append(('claims', {'id': 'claims', 'files': claim_files, 'code_lines': 0}))
    # The bundles, as the runner's cutBundles() cuts them: the changed code files by directory, merged in path order up
    # to finder.bundle_lines, a change under it one bundle and a directory over it split by file, tests and docs riding
    # with the bundle whose code shares the longest directory. Each bundle takes framings A and B, one more on the
    # cross-family model where setup's config names it, and a critical one, holding a hot file, B checking its bounds;
    # light one finder of the session's model a bundle, on both framings, and no cross-family one. Claims and page one
    # finder each.
    second = (cfg.get('finder') or {}).get('second') is not False
    cap = int(f.get('bundle_lines') or 400); most = int(f.get('max_per_bundle') or 5)
    xf = (cfg.get('cross_family') or {}).get('model')
    est = {x: (b.get('added', 0) + b.get('deleted', 0)) / max(1, len(b.get('files', []))) for b in bundles for x in b.get('files', [])}
    lines_of = lambda x: rows[x].get('added', 0) + rows[x].get('deleted', 0) if x in rows else -(-est.get(x, 0) // 1)
    files_all = list(dict.fromkeys(x for b in bundles for x in b.get('files', [])))
    code = sorted(x for x in files_all if is_code(x))
    if sum(lines_of(x) for x in code) <= cap: cut = [code]
    else:
        cut, cur, n = [], [], 0
        def close():
            nonlocal cur, n
            if cur: cut.append(cur)
            cur, n = [], 0
        for d in dict.fromkeys(os.path.dirname(x) for x in code):
            ds = [x for x in code if os.path.dirname(x) == d]; size = sum(lines_of(x) for x in ds)
            if size > cap:
                close()
                for x in ds:
                    if n + lines_of(x) > cap: close()
                    cur.append(x); n += lines_of(x)
                close(); continue
            if n + size > cap: close()
            cur += ds; n += size
        close()
    cut = cut or [[]]
    cut_bundles = [{'id': i + 1, 'code': g, 'files': list(g)} for i, g in enumerate(cut)]
    for x in files_all:
        if is_code(x): continue
        anchor = tested(x) if is_test(x) else os.path.dirname(x)
        max(cut_bundles, key=lambda u: (max([depth(anchor, os.path.dirname(c)) for c in u['code']] or [-1]), -u['id']))['files'].append(x)
    def group_name(files):
        dirs = list(dict.fromkeys(os.path.dirname(x) for x in files))
        if not dirs: return 'all'
        parts = [d.split('/') if d else [] for d in dirs]
        n = 0
        while all(n < len(p) and p[n] == parts[0][n] for p in parts): n += 1
        return re.sub(r'[^a-z0-9-]+', '-', ('-'.join(parts[0][:n][-2:]) or 'root').lower())
    code_on = not isinstance(allowed, list) or any(a not in ('claims', 'page') for a in allowed)
    out = []
    for u in cut_bundles if code_on else []:
        critical = bool(u['code']) and (critical_path or any((rows.get(x) or {}).get('tier') == 'hot' for x in u['code']))
        slots = ((['A', 'B'] + (['A:xf'] if xf else [])) if second else ['AB']) if u['code'] else ['AB']
        name = group_name(u['code'])
        # The runner's checksBounds(): B, or the one finder on light, takes the bound angle on a critical bundle.
        framing = {'A': 'A', 'B': 'B', 'AB': 'A then B', 'A:xf': f'A, on {xf}'}
        # The label's angles for the slot, as the runner's slotWord writes them.
        cat = bool(catalog) and (not isinstance(allowed, list) or 'catalog' in allowed) and any(set(s.get('files', [])) & set(u['files']) for s in touched)
        def angles(s):
            bounds = critical and s in ('B', 'AB')
            reads = cat and (bounds or (s in ('A', 'AB') and not critical))
            return '+'.join({'A': ['lines', 'removed'], 'B': ['reach'], 'AB': ['lines', 'removed', 'reach'], 'A:xf': ['lines', 'removed']}[s] + (['bounds'] if bounds else []) + (['catalog'] if reads else []))
        word = {s: f'{s}-{angles(s)}' for s in ('A', 'B', 'AB')}
        word['A:xf'] = re.split(r'[-_]', str(xf))[0] + f'-A-{angles("A:xf")}'
        for s in slots[:most]:
            out.append({'kind': 'code', 'cells': [(s, u['id'])], 'files': u['files'], 'lines': sum(lines_of(x) for x in u['code']), 'code': {x: lines_of(x) for x in u['code']}, 'group': name, 'slot': s,
                        'word': word[s], 'bundle': u['id'], 'critical': critical, 'framing': framing[s] + (', bound angle' if critical and s in ('B', 'AB') else '')})
    for k in ('claims', 'page'):
        us = [(a, b) for a, b in cells if kind(a) == k]
        if not us: continue
        srcs = list({id(b): b for _, b in us}.values())
        out.append({'kind': k, 'cells': [(a, b.get('id')) for a, b in us], 'files': list(dict.fromkeys(x for b in srcs for x in b.get('files', []))),
                    'lines': 0, 'group': 'all', 'slot': k})
    taken = {}
    def uniq(base):
        taken[base] = taken.get(base, 0) + 1
        return base if taken[base] == 1 else f'{base}-{taken[base]}'
    for p in out: p['label'] = uniq(f'find:{p["group"]}:{p.get("word", p["slot"])}')
    bound = [{'kind': 'bound', 'cells': [(f'topic{i + 1}', None) for i in g['topics']], 'files': [], 'lines': 0,
              'label': uniq(f'find:bound-{k + 1}:' + '+'.join(f'topic{i + 1}' for i in g['topics']))} for k, g in enumerate(groups)]
    grouped = {i for g in groups for i in g['topics']}
    loose = [{'kind': 'topic', 'cells': [(f'topic{i + 1}', None)], 'files': [], 'lines': 0, 'label': uniq(f'find:topic:topic{i + 1}')} for i in range(topics) if i not in grouped]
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


def off_critical(cfg, packing):
    """The code finders the runner runs at finder.effort_off_critical: those on a bundle that is not critical, where the
    config sets that effort; none where it does not."""
    if not cfg.get('finder', {}).get('effort_off_critical'): return 0
    return sum(1 for p in packing if p['kind'] == 'code' and not p['critical'])


def bundles_of(packing, budget=400):
    """The judges' batches the runner's batches() cuts from a packing's code bundles: one a bundle, split where its code
    files pass budget, the changed lines one judge reads, a file never split."""
    n = 0
    for p in {p['bundle']: p for p in packing if p['kind'] == 'code'}.values():
        held = lines = 0
        for x in sorted(p.get('code') or {}):
            if held and lines + p['code'][x] > budget: n += 1; held = lines = 0
            held += 1; lines += p['code'][x]
        n += 1
    return n


def project(cfg, cands, angles=None, mat=None, topics=0, nfinders=None, floor=False, off=0, bundles=1):
    """The stage rows and the projected round: agents, output, opus-equivalent, minutes, cache read and cache write.
    off is how many of the nfinders run at finder.effort_off_critical, the rest at finder.effort."""
    b = cfg.get('_baseline', {}); price = b.get('price', {})
    f = cfg['finder']; v = cfg['verifier']
    run = [a for a in (angles or ANGLES) if f.get('angles') is None or a in f['angles']]  # [] runs no general angle, as the runner reads it
    walk = len(run) + topics
    # The finder count is the runner's packing, two finders a part and one per topic group; with no bundles named, one
    # finder per angle walked.
    nf = nfinders if nfinders is not None else walk
    on, off_effort = nf - off, f.get('effort_off_critical') or f['effort']
    effort = f['effort'] if not off else off_effort if not on else f'{f["effort"]} x{on}, {off_effort} x{off}'
    crit_only = f.get('serious_only') is True
    # The candidates: the measured round's, scaled by the angles walked, the ceiling; the floor is one per finder. A round
    # keeping Criticals and Warnings alone keeps the run-shaped share of them.
    n = cands or (nf if floor else round(b.get('candidates', 19) * walk / b.get('finders', 7)))
    if crit_only and not cands and not floor: n = round(n * b.get('run_share', 0.25))
    runs = n if crit_only else round(n * b.get('run_share', 0.25)); reads = n - runs
    budget = lambda s: f', tools {cfg[s]["tools"]}' if cfg.get(s, {}).get('tools') else ''
    running = min(topics, runs)  # bound finders that hold a run-shaped candidate; a framing finder runs nothing
    # One judge a batch, as the runner's batches() cuts them, the bundles passed in already split.
    judges = min(n, max(1, bundles)) if n else 0
    rows = [
        (f'finder x{nf}', run_on(f), effort, ('Criticals and Warnings alone' if crit_only else 'every band kept') + budget('finder'),
         ('the Warning-band checks run by the finder, the artifact written; ' if runs else '') + 'skills/review-finder/SKILL.md; the blanked copy and diff, claims and page the head', nf),
        ('verifier', run_on(v), v['effort'], 'a reflector, then a judge a bundle, its candidates in file order, each run on its own',
         'skills/review-judge/SKILL.md: the artifact rerun, the code read, the base where causal; a read for the rest', judges + 1 if n else 0),
    ]
    fo = lambda e: b.get('finder_out_high', 40000) if e in ('high', 'medium') else b.get('finder_out', 70000)
    # A finder's tokens are not scaled by the diff: the measured round's finders spent more turns on a 308-line diff
    # than the earlier baseline's on 740 lines. The one judge is priced as a measured judge agent per
    # run-shaped candidate and a measured read agent per read one: an upper bound until a one-judge round is measured.
    per = [round(on * fo(f['effort']) + off * fo(off_effort) + running * b.get('finder_run_out', 15000)),
           runs * b.get('judge_run_out', 25000) + reads * b.get('judge_read_out', 13500)]
    out = sum(per)
    eq = sum(int(t * price.get(r[1], 1.0)) for t, r in zip(per, rows))
    agents = sum(r[5] for r in rows)
    # The stage minutes were measured on a 740-line bundle; a shorter read is a shorter stage, down to the floor an agent
    # spends opening its context and reading its rules, about two fifths of the measured minute.
    added = (mat or {}).get('added_lines', 700) if mat else 700
    scale = min(1.0, max(0.4, added / 700)); wscale = min(1.0, max(0.4, n / 40))
    # The chain is the finders with their runs, the judge, then the master's draft, none on an own pull request.
    minutes = round((b.get('finder_min', 8) + (4 if runs else 0) + b.get('verifier_min', 15) * 0.5) * scale
                    + (0 if cfg.get('_own_pr') else b.get('draft_min', 16)) * wscale)
    # The clock's other half is the suite: the judges run in parallel, each rerunning its batch's checks one after another.
    minutes_high = minutes + (-(-runs // judges) if judges else 0) * int(cfg.get('_suite_min') or b.get('suite_min', 0))
    # Cache read is agents times calls times context per call, per stage; the judge's calls grow with its runs.
    turns = b.get('stage_turns', {}); ctx = b.get('stage_ctx', {})
    cr = (nf * turns.get('finder', 30) * ctx.get('finder', 100000)
          + (max(1, runs) * turns.get('verifier', 30) * ctx.get('verifier', 100000) if n else 0)
          + running * b.get('finder_run_ctx', 1000000))
    cw = round(cr * b.get('cache_write_share', 0.035))
    return rows, agents, out, eq, (minutes, minutes_high), round(cr), cw


if __name__ == '__main__':
    main()
