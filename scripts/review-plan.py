#!/usr/bin/env python3
"""What a review round will run, from scripts/workflows/review-pipeline.json.

    ./scripts/review-plan.py [--preset light|standard|heavy|critical] [--scope lean|normal|full] [--second-judge] [--own-pr] [--critical-path] [--model <session model>] [--suite-min N] [--compare] [--candidates N] [--topics N] [--topic <text> ...] [--group <text> --topic <text> ... ...] [--config path] [--set stage.key=value ... [--write]]
                             [--diff <worktree> <base> <head>] [--catalog file] [--material file] [--material-out file] [--diff-out file] [--risk <risk.json>] [--sections <sections.json>] [--rules-out dir] [--extra stage=path#Heading ...]

Prints one table of the stages, model, effort, the bands kept and what each reads, one row a finder the runner packs,
naming its bundle and its framing, a line counting the bundles and the hot ones, then the
projected round: agents, output tokens, cache read, cache write and minutes, from the _baseline the file carries. Each
agent runs at its line of the effort block over finder.effort, which setup's --effort reaches as --set
finder.effort=<word>, and `/ws:review set effort judge 1` is --set effort.judge=1. --scope picks the finder's
angles from finder.scopes, normal unless named; the critical preset keeps its own empty list.
--critical-path is args.critical_path, which makes every bundle holding code critical, as a hot file makes its own. That
projection is the ceiling, every finder returning what the measured round's did, and a second line gives the floor
beneath it, one candidate per finder, which is where a diff with material for one bundle lands. --candidates N, a count from a prior round,
collapses the two to one figure. --set applies a knob to this projection alone, and --write saves every --set to the
file --config names, so `/ws:review set finder effort high` is `--config <copy> --set finder.effort=high --write`; a
value that parses as a number or a bool is stored as one, a comma list as a list. --write is refused on the skills
repository's own scripts/workflows/review-pipeline.json, a public file: it saves only to a consumer's copy.

The shape is review-pipeline.js's: no planner; the changed code of the risk table, --risk, cut into bundles of up to
finder.bundle_lines times the preset's finder.bundle_scale, its tests riding with their code, each bundle read by one finder; claims on full or +claims, one finder
over the files whose claims change; page in its own; one finder per topic group and per loose topic, each with the
runner's label; a grouper, grouping the candidates naming one defect, beside a reflector adding what the finders left, priced
only where the plan sees its input, a touched section's catalog lines or a finder with the bound angle; and a judge a bundle, its candidates in file order, a bundle split where its code files
pass verifier.budget_lines, and the cross-family finders' tail cut the same way, each count read from the
runner's own plan_only return. The master runs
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
# a Go change's own tests in setup, on +coverage. The runner no longer deals angles by name; this list only sizes the estimate.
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


def is_xf(finder):
    """A finder the runner packed as a twin on the cross-family model."""
    return bool(finder.get('xf'))


def bundle_cap(finder):
    """finder.bundle_lines: a line count, or a map from model id to one, read at the finder stage's model, else its
    default key, times the importance preset's finder.bundle_scale, as the runner reads it."""
    v = finder.get('bundle_lines')
    if isinstance(v, dict): v = v.get(run_on(finder), v.get('default'))
    # Half up, as the runner's Math.round reads it, never Python's half to even.
    return max(1, int(int(v or 400) * float(finder.get('bundle_scale') or 1) + 0.5))


def parse(v):
    if v in ('true', 'false'): return v == 'true'
    if ',' in v: return [parse(x) for x in v.split(',')]
    try: return int(v)
    except ValueError:
        # A non-finite float, inf or nan, stays the string: json.dumps would write it as a bare Infinity or NaN, which
        # the runner's JSON.parse refuses, while the string reads through Number() and capn as the cap's none.
        try: f = float(v)
        except ValueError: return v
        return f if math.isfinite(f) else v


def main():
    args = sys.argv[1:]
    if args[:1] in (['-h'], ['--help']): print(__doc__.strip()); return
    path = os.path.join(HERE, 'workflows', 'review-pipeline.json')
    second_judge = False
    cands = None; sets = []; preset = 'standard'; scope = 'normal'; compare = False; diff = None; mat_out = None; mat_in = None; diff_out = None; angles = None; m = None; rules_dir = None; extras = {}; topics = 0; risk_file = None; sections_file = None; suite_min = 0; model = None; write = False; own_pr = False; critical_path = False; topic_texts = []; catalog = None; groups = []
    i = 0
    while i < len(args):
        if args[i] == '--config': path = args[i + 1]; i += 2
        elif args[i] == '--candidates': cands = int(args[i + 1]); i += 2
        elif args[i] == '--topics': topics = int(args[i + 1]); i += 2  # one finder per topic the user named
        elif args[i] == '--topic':
            # A topic after a --group is that group's bound; one before any --group stays ungrouped, a finder of its own.
            if groups: groups[-1]['topics'].append(len(topic_texts))
            else: topics = len(topic_texts) + 1
            topic_texts.append(args[i + 1]); i += 2
        elif args[i] == '--group': groups.append({'group': args[i + 1], 'topics': []}); i += 2
        elif args[i] == '--set': sets.append(args[i + 1]); i += 2
        elif args[i] == '--write': write = True; i += 1  # saves the --set knobs; without it they shape this projection alone
        elif args[i] == '--preset': preset = args[i + 1]; i += 2
        elif args[i] == '--scope': scope = args[i + 1]; i += 2
        elif args[i] == '--second-judge': second_judge = True; i += 1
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
        held = set(cfg.get(stage) or {}) | {x for p in [*cfg.get('presets', {}).values(), *(cfg.get('scope_stages') or {}).values()]
                                            if isinstance(p, dict) for x in (p.get(stage) or {})}
        if key not in held:
            moved = '; the effort block replaced effort_steps and verifier.effort, so copy it from the skills repository\'s config' if stage == 'effort' or k == 'verifier.effort' or stage == 'effort_steps' else ''
            print(f'review-plan: --set {k}: the {stage} stage holds no key {key!r}{moved}', file=sys.stderr); sys.exit(2)
        val = parse(v)
        # JSON holds no inf or nan: json.dumps would write a bare Infinity the runner's JSON.parse rejects.
        if any(isinstance(x, float) and not math.isfinite(x) for x in (val if isinstance(val, list) else [val])):
            print(f'review-plan: --set {k}={v}: JSON holds no inf or nan; give a finite number', file=sys.stderr); sys.exit(2)
        cfg.setdefault(stage, {})[key] = val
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
        if root:
            # The consumer's workspace.json replaces a config key as setup's does at launch, so a --set it overrides is
            # said, never shown as applied while the projection prices the workspace's value.
            # Each key once, however many times --set names it, so its notice prints once.
            keyed = list(dict.fromkeys(tuple(kv.split('=', 1)[0].split('.', 1)) for kv in sets))
            was = [(s, k, (cfg.get(s) or {}).get(k)) for s, k in keyed]
            models.review_workspace(cfg, root)
            for s, k, x in was:
                if (cfg.get(s) or {}).get(k) != x:
                    print(f'{s}.{k}: {os.path.join(root, "workspace.json")} replaces the --set {x!r} with {cfg[s][k]!r}, '
                          'as it does at launch; this projection prices the workspace\'s value\n')
    except ValueError as e:
        sys.exit(f'review-plan: {e}')
    # The review_cross_family model runs only on --second-judge, as setup keeps it.
    if not second_judge: cfg.pop('cross_family', None)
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
    plan_of = lambda c: runner_plan(c, m, catalog, topics, groups, risk, sections, excluded, critical_path)
    pack_of = lambda c: plan_of(c)[0]

    def shape_of(c):
        """What project() reads off the runner's plan: the judges' batches, as it cuts them at the ceiling, one a
        bundle split at the line budget and the cross-family finders' tail; of those the critical ones, judged a step
        up the effort ladder, and the second judges they take; whether it foresees the reflector's input; and each
        stage's rung of the effort ladder, each session finder's its own."""
        packing, judges, critical, efforts, reflector = plan_of(c)
        return dict(bundles=judges, critical=critical, reflector=reflector,
                    efforts={**efforts, 'finders': [p['effort'] for p in packing if not is_xf(p)]})
    if compare:
        print('| Preset | Agents | Output tokens | Opus-equivalent | Cache read | Cache write | Minutes |')
        print('| --- | --- | --- | --- | --- | --- | --- |')
        # The config's own keys, so a preset added or dropped there moves this table with it.
        for name in sorted(k for k in cfg.get('presets', {}) if not k.startswith('_')):
            # The cross-family finders run on the second provider's account, set aside as the single-preset plan does.
            c = apply(json.loads(json.dumps(cfg)), name, scope); c['_suite_min'] = suite_min; p = [x for x in pack_of(c) if not is_xf(x)]
            ag, out, eq, mins, cr, cw = project(c, cands, angles, m, topics, len(p), **shape_of(c))[1:]
            print(f'| {name} | {ag} | ~{out // 1000}k | ~{eq // 1000}k | ~{cr // 1000000}M | ~{cw / 1e6:.1f}M | {clock(mins)} |')
        print('Opus-equivalent weighs each stage by its model price. Projections until the outcome table measures them.')
        return
    if preset:
        cfg = apply(cfg, preset, scope)
        print(f'preset: {preset}, scope: {scope}\n')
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
    xfs = [p for p in packing if is_xf(p)]
    own = [p for p in packing if not is_xf(p)]
    n1 = len(own)
    # The runner caps a change with no code at high, so the projection prices the effort its ladder names, read once
    # before the word is written back, since the runner run on the capped word would name another ladder.
    shape = shape_of(cfg)
    cfg['finder']['effort'] = shape['efforts'].get('finder') or cfg['finder']['effort']
    rows, agents, out, eq, minutes, cr, cw = project(cfg, cands, angles, m, topics, n1, **shape)
    low = None if cands else project(cfg, cands, angles, m, topics, n1, floor=True, **shape)
    if xfs:
        rows.insert(1, (f'cross-family finder x{len(xfs)}', (cfg.get('cross_family') or {}).get('model'), 'its harness',
                        'a twin of each finder over a bundle, its framing and its job', 'skills/review-finder/SKILL.md, on its own account, outside the projection below', len(xfs)))
    b = cfg.get('_baseline', {})
    print('| Stage | Model | Effort | Knob | Reads | Agents |')
    print('| --- | --- | --- | --- | --- | --- |')
    for r in rows: print('| ' + ' | '.join(str(x) for x in r) + ' |')
    # One row a finder, which the launch reply pastes with the stage table, per Cost in skills/review.md. A test file rides
    # with its code and counts in no finder's lines, so the lines are the code's alone.
    # The map before launch: each finder's bundle, its zones and label, its effort and whether a second judge follows.
    print('\n| Finder | Name | Kind | Bundle | Zones | Label | Files | Code lines | Effort | Second judge | Framing |')
    print('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    for k, p in enumerate(packing, 1):
        framing = p.get('framing') or ', '.join(a for a, _ in p['cells'])
        second = '' if p.get('second_judge') is None else 'yes' if p['second_judge'] else 'no'
        print(f'| {k} | {p["label"]} | {p["kind"]} | {p.get("bundle", "")} | {", ".join(p.get("zones") or [])} | {p.get("tag") or ""} | '
              f'{len(p["files"])} | {p["lines"]} | {p.get("effort") or ""} | {second} | {framing} |')
    # The bundles the runner cuts, the line setup reads the cross-family finder count from before it names the trees.
    bundles = {p['bundle']: p for p in packing if p['kind'] == 'code'}
    if bundles:
        crit = sum(1 for p in bundles.values() if p['critical'])
        xf = (cfg.get('cross_family') or {}).get('model')
        nxf = len(xfs)
        sj = xf and any(p.get('second_judge') for p in packing)
        cut = ', '.join(f'{s} on bundle {b}' for b, p in bundles.items() for s in p.get('cut') or [])
        print(f'\nBundles: {len(bundles)} of at most {bundle_cap(cfg.get("finder", {}))} lines of code, {crit} hot, '
              f'{nxf} cross-family finder{"" if nxf == 1 else "s"}. A hot bundle\'s finder also takes the bound angle'
              + (f', each finder over a bundle has a twin on {xf}' if nxf else '')
              + (f', {xf} judges each hot batch a second time' if sj else '')
              + (', so the round launches under run-local.mjs' if nxf or sj else '') + '.')
        if cut:
            print(f'Cut: finder.max_per_bundle cuts {cut}.')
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
    # The finders' and judges' cells, the agents the projection prices by effort.
    if any('low' in r[2] for r in rows if r[0].startswith(('finder x', 'verifier'))):
        print('An agent at low is priced as at high: no round has run at low, so its figure is an upper bound.')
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


def apply(cfg, preset, scope='normal'):
    # A name the config does not hold applies nothing and the run still says `preset: <name>`, so a
    # word dropped from the skill survives as a row that reads cheap and costs what standard costs.
    known = [k for k in cfg.get('presets', {}) if not k.startswith('_')]
    if preset not in known and preset != 'standard':
        sys.exit(f"review-plan: no preset {preset!r} in the config; it holds {', '.join(sorted(known))}")
    scopes = (cfg.get('finder') or {}).get('scopes') or {}
    if scopes and scope not in scopes:
        sys.exit(f"review-plan: no scope {scope!r} in the config; it holds {', '.join(sorted(scopes))}")
    # The scope's angles, as setup writes them, before the preset: critical's empty list then replaces them.
    if scope in scopes: cfg.setdefault('finder', {})['angles'] = list(scopes[scope])
    # The scope's entry, then the preset's, as the runner lays them.
    for entry in ((cfg.get('scope_stages') or {}).get(scope) or {}, cfg.get('presets', {}).get(preset, {})):
        for k, v in entry.items():
            if not isinstance(v, dict): cfg[k] = v; continue  # a scalar knob of the word, budget_total, sits beside the stages
            cfg[k] = {**cfg.get(k, {}), **v}
    # The word itself, which runner_plan hands the runner as setup does: the critical preset's second judge reads it.
    cfg['_preset'] = preset
    return cfg





# The runner's plan_only mode run with no agent: it cuts the bundles, packs the finders and counts the judges' batches,
# and returns them, so the plan prices what the runner runs rather than a copy of it.
RUN_PLAN = """
const fs = require("fs"); const A = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(process.argv[1], "utf8").replace(/^export const meta/m, "const meta");
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const none = () => { throw new Error("plan_only launches no agent") };
new AsyncFunction("args", "agent", "parallel", "pipeline", "log", "phase", "workflow", src)(A, none, none, none, () => {}, () => {}, none)
  .then(r => process.stdout.write(JSON.stringify(r)), e => { process.stderr.write(String((e && e.stack) || e)); process.exit(1) });
"""
_PLANS = {}


def runner_plan(cfg, m=None, catalog=False, topics=0, groups=(), risk=None, sections=(), excluded=(), critical_path=False):
    """(packing, judges, critical, efforts, reflector): the finders review-pipeline.js packs, each with its label,
    kind, files, code lines and effort, a code finder with its bundle, whether that bundle is critical, its slot and its
    framing; how many judges' batches it cuts at the ceiling, a candidate on every changed code file and the
    cross-family tail; the critical batches and second judges among them; each stage's rung of the effort ladder; and
    whether the runner foresees the reflector's input. Read from the runner's plan_only return, run on the config and
    the risk table as setup hands them to it."""
    rows = {x['path']: x for x in (risk or {}).get('files', []) if isinstance(x, dict) and 'path' in x}
    texts = [f'topic{i + 1}' for i in range(max([topics] + [i + 1 for g in groups for i in g['topics']]))]
    args = {'target': 'plan', 'repo': 'plan', 'sha': 'head', 'base_sha': 'base', 'head_worktree': '/plan/head', 'base_worktree': '/plan/base',
            'round_dir': '/plan/round', 'scratch': '/plan/work', 'diff_file': '/plan/diff.md', 'diff_file_blank': '/plan/diff-blank.md',
            'head_nocomments': '/plan/head-nocomments', 'risk_file': '/plan/risk.md', 'plan_only': True, 'stages': cfg,
            # The preset, as setup hands it: the runner's SECOND_ON takes a second judge on every batch under critical.
            **({'preset': cfg['_preset']} if cfg.get('_preset') else {}),
            # The session's model, which a per-model finder.bundle_lines reads where the finder stage names none.
            **({'model': SESSION[0]} if SESSION[0] != 'session' else {}),
            'material': m, 'file_lines': {x: r.get('added', 0) + r.get('deleted', 0) for x, r in rows.items()},
            'file_kinds': {x: r['kind'] for x, r in rows.items() if r.get('kind')},
            'risk': {t: (risk or {}).get(t) or [x for x, r in rows.items() if r.get('tier') == t] for t in ('hot', 'warm', 'cold')},
            'sections': {'sections': list(sections or []), 'excluded': sorted(excluded or [])}, 'critical_path': bool(critical_path),
            **({'catalog': '/plan/catalog.md'} if catalog else {}), **({'topics': texts} if texts else {}),
            **({'topic_groups': [{'group': g['group'], 'topics': [texts[i] for i in g['topics']]} for g in groups]} if groups else {})}
    key = json.dumps(args, sort_keys=True)
    if key not in _PLANS:
        r = subprocess.run(['node', '-e', RUN_PLAN, os.path.join(HERE, 'workflows', 'review-pipeline.js')], input=key,
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f'review-plan: the runner\'s plan_only run failed: {r.stderr.strip()[-600:]}')
        _PLANS[key] = json.loads(r.stdout)
    got = _PLANS[key]
    if not got.get('plan_only'):
        sys.exit(f'review-plan: the runner stopped before its plan: {json.dumps(got)[:300]}')
    xf = (cfg.get('cross_family') or {}).get('model')
    framing = {'A': 'A', 'B': 'B', 'AB': 'A then B', 'A:xf': f'A, on {xf}', 'B:xf': f'B, on {xf}', 'AB:xf': f'A then B, on {xf}'}
    # Each code finder carries its bundle's map row: its zones, its label and whether a second judge follows; every
    # finder carries the effort the runner names for it.
    bundles = {b['id']: b for b in got.get('bundles', [])}
    # The bundle's label goes under tag, since a finder's own label is its name.
    row = lambda f: {('tag' if k == 'label' else k): bundles.get(f.get('bundle'), {}).get(k) for k in ('zones', 'label', 'second_judge', 'cut')}
    packing = [{**f, **row(f), 'framing': (framing.get(f['slot'], f['slot']) + (', bound angle' if f.get('bounds') else '')) if f['kind'] == 'code' else ', '.join(f['cells'])}
               for f in got['finders']]
    return (packing, got['judges'], (got.get('critical_judges', 0), got.get('second_judges', 0)), got.get('efforts') or {},
            bool(got.get('reflector')))


def finders(*a, **k):
    """The finders the runner packs, per runner_plan."""
    return runner_plan(*a, **k)[0]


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


def project(cfg, cands, angles=None, mat=None, topics=0, nfinders=None, floor=False, bundles=1, critical=(0, 0), reflector=False, efforts=None):
    """The stage rows and the projected round: agents, output, opus-equivalent, minutes, cache read and cache write.
    bundles counts the judges' batches, second judges included; critical is (the critical batches, the second judges
    among bundles); reflector, whether the plan sees the reflector's input, a touched section's catalog lines or a
    finder with the bound angle; efforts, each stage's rung of the runner's effort ladder, its plan_only efforts and
    finders, each session finder's own; without it every finder runs at finder.effort and every judge at high."""
    b = cfg.get('_baseline', {}); price = b.get('price', {})
    f = cfg['finder']; v = cfg['verifier']
    run = [a for a in (angles or ANGLES) if f.get('angles') is None or a in f['angles']]  # [] runs no general angle, as the runner reads it
    walk = len(run) + topics
    # The finder count is the runner's packing, two finders a part and one per topic group; with no bundles named, one
    # finder per angle walked.
    nf = nfinders if nfinders is not None else walk
    effort = f['effort']
    crit_only = f.get('serious_only') is True
    # The candidates: the measured round's, scaled by the angles walked, the ceiling; the floor is one per finder. A round
    # keeping Criticals and Warnings alone keeps the run-shaped share of them.
    n = cands or (nf if floor else round(b.get('candidates', 19) * walk / b.get('finders', 7)))
    if crit_only and not cands and not floor: n = round(n * b.get('run_share', 0.25))
    runs = n if crit_only else round(n * b.get('run_share', 0.25)); reads = n - runs
    budget = lambda s: f', tools {cfg[s]["tools"]}' if cfg.get(s, {}).get('tools') else ''
    running = min(topics, runs)  # bound finders that hold a run-shaped candidate; a framing finder runs nothing
    # One judge a batch, as the runner's batches() cuts them, the bundles passed in already split, and at least the
    # batches verifier.budget_candidates cuts from n candidates, which the runner's ceiling of one a file never reaches.
    # Read as the runner's JUDGE_CANDS reads it: any value Number() makes positive and finite, floored, never under one.
    # A critical batch's second judge reads the same candidates again, so each cap stands apart: a judge per candidate
    # at most, and a second judge per candidate at most.
    # The candidates on critical batches, read as those batches' share of the plan's, close at
    # verifier.budget_candidates_critical, which follows the general key while null, as the runner's budgetOf does;
    # each critical batch so cut takes its second judge. Each cap is read as the runner's capOf reads it: any value
    # Number() makes positive and finite, floored, never under one.
    def capn(x):
        # A map read at the verifier's model, else its default key where that key is missing or null, as the runner's ?? does.
        if isinstance(x, dict): x = x.get(run_on(v)) if x.get(run_on(v)) is not None else x.get('default')
        try: f = float(x or 0)
        except (TypeError, ValueError): return None
        return max(1, math.floor(f)) if f > 0 and math.isfinite(f) else None
    gcap = capn(v.get('budget_candidates')); ccap = capn(v.get('budget_candidates_critical')) or gcap
    jcap = gcap  # the most one judge holds, a file's candidates staying whole up to the cap whatever the target
    # verifier.budget_candidates_target closes batches below either cap, as the runner's fill does. The count holds where
    # each file carries one candidate: the plan sees no file's count, and files carrying more move the runner's batches
    # either way, to the cap's count where each carries the cap, more where each carries just over half the target.
    tcap = capn(v.get('budget_candidates_target'))
    gcap, ccap = (min(c, tcap) if c and tcap else c or tcap for c in (gcap, ccap))
    crit, seconds = critical
    planned = max(1, bundles - seconds)
    nc = round(n * min(1.0, crit / planned)); ng = n - nc
    cut = lambda k, c: -(-k // c) if c else (1 if k else 0)
    by_cap = max(1, cut(ng, gcap) + cut(nc, ccap))
    crit = max(crit, cut(nc, ccap) if ccap else 0)
    firsts = max(planned, by_cap)
    # A second judge reads every critical batch on --second-judge, the runner's second_judges, and every batch where the
    # runner counts one for each, the critical preset's pass.
    seconds = firsts if seconds >= planned else crit if seconds else 0
    judges = min(n, firsts) + min(n, seconds) if n else 0
    share = min(1.0, crit / firsts)  # the candidates on critical batches, read as those batches' share
    reread = min(1.0, seconds / firsts)  # the share of the candidates a second judge reads again
    e = efforts or {}
    ve = e.get('judge') or 'high'; ec = e.get('judge_critical') or ve
    fe = e.get('finders') if len(e.get('finders') or []) == nf else [effort] * nf
    # A stage's efforts as one cell: the one rung, or each with its count, the given one where the stage runs nobody.
    mix = lambda es, none: ', '.join(f'{x} x{es.count(x)}' for x in dict.fromkeys(es)) if len(set(es)) > 1 else (es[0] if es else none)
    j1, c1 = min(n, firsts), min(n, firsts, crit)
    # The second judges, which the model cell counts beside the first, run at the runner's judge line, never judge_hot,
    # as run-local reads it on the cross-family harness: one other than claude takes the lowest variant its profile lists
    # at or above that line, else its top one, as variantFor does; claude, or no variant listed, the line itself.
    xf = cfg.get('cross_family') or {}; xv = xf.get('variants') or []
    ladder = ['low', 'medium', 'high', 'xhigh', 'max']
    takes_effort = (xf.get('harness') or ('claude' if str(xf.get('model') or '').startswith('claude-') else None)) == 'claude'
    se = ve if takes_effort or not xv or ve not in ladder else next(
        (x for x in xv if x in ladder and ladder.index(x) >= ladder.index(ve)), xv[-1])
    se = se if se in ladder else ve
    v_effort = mix([ve] * (j1 - c1) + [ec] * c1 + [se] * (min(n, seconds) if n else 0), ve)
    xfm = xf.get('model')
    # The runner skips the grouper under two candidates, and the reflector where the finders leave it nothing to read.
    # Of its input the plan sees a touched section's catalog lines and the bounds a finder with the bound angle lists, so
    # a plan with neither prices no reflector; one a thin cell starts is one agent the projection leaves out.
    extra = (1 if n >= 2 else 0) + (1 if reflector else 0)
    rows = [
        (f'finder x{nf}', run_on(f), mix(fe, effort), ('Criticals and Warnings alone' if crit_only else 'every band kept') + budget('finder'),
         ('the Warning-band checks run by the finder, the artifact written; ' if runs else '') + 'skills/review-finder/SKILL.md; the blanked copy and diff, claims and page the head', nf),
        ('verifier', run_on(v) + (f', {xfm} x{min(n, seconds)}' if seconds and n else ''), v_effort,
         ('a grouper beside a reflector' if reflector else 'a grouper, a reflector only on a cell the finders leave thin')
         + (f' (grouper {e["grouper"]}, reflector {e["reflect"]})' if e.get('reflect') else '') + ', then a judge a bundle, its candidates in file order, each run on its own',
         'skills/review-judge/SKILL.md: the artifact rerun, the code read, the base where causal; a read for the rest', judges + extra if n else 0),
    ]
    # No round has run at low, so low is priced as high, an upper bound until one is measured.
    fo = lambda e: b.get('finder_out_high', 40000) if e in ('high', 'medium', 'low') else b.get('finder_out', 70000)
    # A finder's tokens are not scaled by the diff: the measured round's finders spent more turns on a 308-line diff
    # than the earlier baseline's on 740 lines. The one judge is priced as a measured judge agent per
    # run-shaped candidate and a measured read agent per read one: an upper bound until a one-judge round is measured.
    # A judge's output is the measured one, at high, scaled as a finder's is between two efforts for a judge above it,
    # a critical batch's at judge_hot, until a judge at that effort is measured; its second judge, on the cross-family
    # model, reads those critical candidates once more. Each finder is priced at its own rung.
    jo = runs * b.get('judge_run_out', 25000) + reads * b.get('judge_read_out', 13500)
    first = jo * (1 - share) * fo(ve) / fo('high') + jo * share * fo(ec) / fo('high')
    # The second judge runs at the judge line, the runner's JUDGE_EFFORT(false), as its harness takes it, so its output
    # scales as a judge's at that rung.
    second = jo * reread * fo(se) / fo('high')
    per = [round(sum(fo(x) for x in fe) + running * b.get('finder_run_out', 15000)), round(first + second)]
    out = sum(per)
    eq = int(per[0] * price.get(rows[0][1], 1.0)) + int(first * price.get(run_on(v), 1.0)) + int(second * price.get(xfm, 1.0))
    agents = sum(r[5] for r in rows)
    # The stage minutes were measured on a 740-line bundle; a shorter read is a shorter stage, down to the floor an agent
    # spends opening its context and reading its rules, about two fifths of the measured minute.
    added = (mat or {}).get('added_lines', 700) if mat else 700
    scale = min(1.0, max(0.4, added / 700)); wscale = min(1.0, max(0.4, n / 40))
    # The chain is the finders with their runs, then the judges, which the runner starts once the grouper returns, the
    # reflector running beside the grouper and its candidates' judges beside the first ones, so the grouper and then the
    # slowest judge overlap no finder, then the master's draft, none on an own pull request. The grouper is priced as
    # one more verifier span: an upper bound until a grouper is measured.
    minutes = round((b.get('finder_min', 8) + (4 if runs else 0) + 2 * b.get('verifier_min', 15)) * scale
                    + (0 if cfg.get('_own_pr') else b.get('draft_min', 16)) * wscale)
    # The clock's other half is the suite: the first judges run in parallel, each rerunning its batch's checks one after
    # another, and the runner packs a file's candidates into one judge, up to verifier.budget_candidates, so the slowest
    # judge can hold that many run-shaped ones; a critical batch's second judge reruns the same checks after its first,
    # so it lengthens that chain rather than splitting the runs.
    minutes_high = minutes + min(runs, jcap or runs) * (2 if seconds else 1) * int(cfg.get('_suite_min') or b.get('suite_min', 0))
    # Cache read is agents times calls times context per call, per stage; the judge's calls grow with its runs, and a
    # second judge's with the runs of the critical batches it reads again.
    turns = b.get('stage_turns', {}); ctx = b.get('stage_ctx', {})
    cr = (nf * turns.get('finder', 30) * ctx.get('finder', 100000)
          + (max(1, runs) * (1 + reread) * turns.get('verifier', 30) * ctx.get('verifier', 100000) if n else 0)
          + running * b.get('finder_run_ctx', 1000000))
    cw = round(cr * b.get('cache_write_share', 0.035))
    return rows, agents, out, eq, (minutes, minutes_high), round(cr), cw


if __name__ == '__main__':
    main()
