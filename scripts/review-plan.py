#!/usr/bin/env python3
"""What a review round will run, from scripts/workflows/review-pipeline.json.

    ./scripts/review-plan.py [--preset tight|standard|wide|critical] [--scope lean|normal|full] [--second-judge] [--own-pr] [--critical-path] [--model <session model>] [--harness <name>] [--suite-min N] [--compare] [--candidates N] [--topics N] [--topic <text> ...] [--group <text> --topic <text> ... ...] [--guarantees path] [--config path] [--set stage.key=value ... [--write]]
                             [--diff <worktree> <base> <head>] [--catalog file] [--material file] [--material-out file] [--diff-out file] [--risk <risk.json>] [--sections <sections.json>] [--rules-out dir] [--extra stage=path#Heading ...] [--projection-out file]

Prints one table of the stages, model, effort, the bands kept and what each reads, one row a finder the runner packs,
naming its bundle and its framing, a line counting the bundles and the hot ones, then the
projected round: agents, output tokens, cache read, cache write and minutes, from the _baseline the file carries. Every
finder runs at finder.effort, which setup's --effort reaches as --set finder.effort=<word>. --scope picks the finder's
angles from finder.scopes, normal unless named; the critical preset keeps its own empty list.
--critical-path is args.critical_path, which makes every bundle holding code critical, as a hot file makes its own. That
projection is the ceiling, every finder returning what the measured round's did, and a second line gives the floor
beneath it, one candidate per finder, which is where a diff with material for one bundle lands. --candidates N, a count from a prior round,
collapses the two to one figure. --projection-out writes estimated_cost_usd as the same whole dollar amount the table
displays for the workers, or null if any worker model lacks usable rates. Planning and drafting have no usage
estimate. --set applies a knob to this projection alone, and --write saves every --set to the
file --config names, so `/ws:review set finder effort high` is `--config <copy> --set finder.effort=high --write`; a
value that parses as a number or a bool is stored as one, a comma list as a list. --write is refused on the skills
repository's own scripts/workflows/review-pipeline.json, a public file: it saves only to a consumer's copy.

The shape is review-pipeline.js's: no planner; the changed code of the risk table, --risk, cut into bundles of up to
finder.bundle_lines times the preset's finder.bundle_scale, its tests riding with their code, each bundle read by one finder; claims on full or +claims, one finder
over the files whose claims change; page in its own; one finder per topic group and per loose topic, each with the
runner's label; a reflector grouping the candidates naming one defect first, then adding what the finders left; and a judge a bundle, its candidates in file order, a bundle split where its code files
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
models.json names runs on, for the table and the rate the cost is read at. --harness names the same launch default
as run-local.mjs. A custom name comes from the resolved review profile. --topic adds one topic, args.topics, counted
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
from typing import NamedTuple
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
    default key, times the focus width's finder.bundle_scale, as the runner reads it."""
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


FOCUS_WIDTHS = {'heavy': 'tight', 'standard': 'standard', 'light': 'wide'}


def main():
    args = sys.argv[1:]
    if args[:1] in (['-h'], ['--help']): print(__doc__.strip()); return
    path = os.path.join(HERE, 'workflows', 'review-pipeline.json')
    second_judge = False
    projection_out = None
    harness = None
    review_profile_file = None
    guarantees = []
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
        elif args[i] == '--preset': preset = {width: p for p, width in FOCUS_WIDTHS.items()}.get(args[i + 1], args[i + 1]); i += 2
        elif args[i] == '--scope': scope = args[i + 1]; i += 2
        elif args[i] == '--second-judge': second_judge = True; i += 1
        elif args[i] == '--suite-min': suite_min = int(args[i + 1]); i += 2
        elif args[i] == '--compare': compare = True; i += 1
        elif args[i] == '--model': model = args[i + 1]; i += 2  # the session's model, which every stage without a model key runs on
        elif args[i] == '--harness':
            harness = args[i + 1] if i + 1 < len(args) else ''
            i += 2
        elif args[i] == '--review-profile-file': review_profile_file = args[i + 1]; i += 2
        elif args[i] == '--guarantees':
            try:
                with open(args[i + 1]) as manifest:
                    data = json.load(manifest)
                guarantees = data.get('guarantees') if isinstance(data, dict) else data
                if not isinstance(guarantees, list):
                    raise ValueError('expected an array of guarantees')
            except (OSError, ValueError, IndexError) as error:
                sys.exit(f'review-plan: --guarantees: {error}')
            i += 2
        elif args[i] == '--diff': diff = args[i + 1:i + 4]; i += 4
        elif args[i] == '--catalog': catalog = args[i + 1]; i += 2  # args.catalog: the catalog angle runs only where one is named
        elif args[i] == '--diff-out': diff_out = args[i + 1]; i += 2
        elif args[i] == '--projection-out': projection_out = args[i + 1]; i += 2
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
            print(f'review-plan: --set {k}: the {stage} stage holds no key {key!r}', file=sys.stderr); sys.exit(2)
        val = parse(v)
        # JSON holds no inf or nan: json.dumps would write a bare Infinity the runner's JSON.parse rejects.
        if any(isinstance(x, float) and not math.isfinite(x) for x in (val if isinstance(val, list) else [val])):
            print(f'review-plan: --set {k}={v}: JSON holds no inf or nan; give a finite number', file=sys.stderr); sys.exit(2)
        cfg.setdefault(stage, {})[key] = val
        if k == 'finder.effort':
            cfg['finder']['fixed_effort'] = True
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
        if review_profile_file:
            from review_profile import apply_profile
            apply_profile(cfg, review_profile_file)
        elif root:
            from review_profile import apply_defaults
            apply_defaults(cfg, root)
        else:
            models.review_models(cfg, {'profiles': {}, 'tasks': {}})
        for kv in sets:
            key, value = kv.split('=', 1)
            stage, key = key.split('.', 1)
            cfg[stage][key] = parse(value)
        if harness is not None and harness not in models.REVIEW_HARNESSES and harness not in cfg.get('review_adapters', {}):
            raise ValueError(f'unknown review harness {harness!r}')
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
    # The review_cross_family model runs on --second-judge in both roles, or in the profile's roles, as setup keeps it.
    if second_judge and cfg.get('cross_family'): cfg['cross_family']['roles'] = ['finder', 'judge']
    elif not (cfg.get('cross_family') or {}).get('roles'): cfg.pop('cross_family', None)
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
    plan_of = lambda c: runner_plan(c, m, catalog, topics, groups, risk, sections, excluded, critical_path, harness=harness, guarantees=guarantees)
    if compare:
        print('| Focus width or mode | Agents | Output tokens | Opus-equivalent | Cache read | Cache write | Minutes |')
        print('| --- | --- | --- | --- | --- | --- | --- |')
        # The config's own keys, so a preset added or dropped there moves this table with it.
        for name in sorted(k for k in cfg.get('presets', {}) if not k.startswith('_')):
            if name == 'critical' and guarantees:
                continue
            c = apply(json.loads(json.dumps(cfg)), name, scope)
            c['_suite_min'] = suite_min
            packing, bundles, critical, targets = plan_of(c)
            _, ag, out, eq, mins, cr, cw, _ = project(c, cands, angles, m, topics, bundles=bundles, critical=critical,
                                                     packing=packing, targets=targets)
            print(f'| {FOCUS_WIDTHS.get(name, name)} | {ag} | ~{out // 1000}k | ~{eq // 1000}k | ~{cr // 1000000}M | ~{cw / 1e6:.1f}M | {clock(mins)} |')
        if guarantees:
            print('The bound-only preset is omitted because guarantee ownership needs code finders.')
        print('Opus-equivalent uses the weights in the baseline. Projections until the outcome table measures them.')
        return
    if preset:
        cfg = apply(cfg, preset, scope)
        label = f'Focus width: {FOCUS_WIDTHS[preset]}' if preset in FOCUS_WIDTHS else f'Review mode: {preset}'
        print(f'{label}, scope: {scope}\n')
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
    packing, judge_batches, critical_batches, targets = plan_of(cfg)
    xfs = [p for p in packing if is_xf(p)]
    rows, agents, out, eq, minutes, cr, cw, estimates = project(cfg, cands, angles, m, topics, bundles=judge_batches,
                                                               critical=critical_batches, packing=packing, targets=targets)
    low = None if cands else project(cfg, cands, angles, m, topics, floor=True, bundles=judge_batches,
                                     critical=critical_batches, packing=packing, targets=targets)
    b = cfg.get('_baseline', {})
    print('| Stage | Model | Harness | Effort | Knob | Reads | Agents |')
    print('| --- | --- | --- | --- | --- | --- | --- |')
    for name, model, effort, knob, reads, count in rows:
        stage = 'cross_family' if name.startswith('cross-family ') else name.split()[0]
        if name == 'cross-family verifier' and cfg.get('second_judge'):
            stage = 'second_judge'
        cli = (next(p['launch']['harness'] for p in packing if content_job(p)) if stage == 'content_finder'
               else targets.get(stage, targets['verifier'])['harness']) or 'resolved at launch'
        print(f'| {name} | {model} | {cli} | {effort} | {knob} | {reads} | {count} |')
    print('\nReflection runs when there is coverage to check or a possible duplicate to group.')
    # One row a finder, which the launch reply pastes with the stage table, per Cost in skills/review.md. A test file rides
    # with its code and counts in no finder's lines, so the lines are the code's alone.
    # The map before launch: each finder's bundle, its zones and label, its effort and whether a second judge follows.
    print('\n| Finder | Name | Kind | Bundle | Zones | Label | Files | Code lines | Model | Harness | Review effort | Second judge | Angles | Temperature | Focus width |')
    print('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    finder = cfg.get('finder', {})
    tight_limit = bundle_cap({**finder, 'bundle_scale': 0.25})
    standard_limit = bundle_cap({**finder, 'bundle_scale': 0.5})
    for p in packing:
        framing = p.get('framing') or ', '.join(a for a, _ in p['cells'])
        if p['kind'] in ('bound', 'topic'):
            framing = 'Bound check'
        limit = p.get('line_limit')
        if limit is None:
            width = ''
        elif limit <= tight_limit:
            width = 'tight'
        elif limit <= standard_limit:
            width = 'standard'
        else:
            width = 'wide'
        second = '' if p.get('second_judge') is None else 'yes' if p['second_judge'] else 'no'
        target = finder_target(p, targets)
        model = target.get('model') or 'session'
        cli = target['harness'] or 'resolved at launch'
        print(f'| {p["job"]} | {p["label"]} | {p["kind"]} | {p.get("bundle", "")} | {", ".join(p.get("zones") or [])} | {p.get("tag") or ""} | '
              f'{len(p["files"])} | {p["lines"]} | {model} | {cli} | {p.get("effort") or ""} | {second} | {framing} | {p.get("temperature") or ""} | {width} |')
    owned = [g for finder in packing for g in finder.get('guarantees', [])]
    if owned:
        print('\n| Guarantee | Owner | Independent finder | Bundles | Evidence |')
        print('| --- | --- | --- | --- | --- |')
        def cell(value):
            return ' '.join(str(value).split()).replace('|', '\\|')
        for g in owned:
            second = f'Finder {g["second_job"]} ({cell(g["second"])})' if g.get('second_job') else '—'
            print(f'| {cell(g["id"])} — {cell(g["statement"])} | Finder {g["job"]} ({cell(g["owner"])}) | {second} | '
                  f'{", ".join(map(str, g["bundles"]))} | {cell(g["evidence"])} |')
        proofs = [(g['id'], proof) for g in owned for proof in g.get('formal_proof', [])]
        if proofs:
            print('\n| Guarantee | Formal proof tool | Coverage | Obligation | Assumptions |')
            print('| --- | --- | --- | --- | --- |')
            for id_, proof in proofs:
                print('| ' + ' | '.join(cell(v) for v in (id_, proof['tool'], proof['coverage'], proof['obligation'], proof['assumptions'])) + ' |')
    # The bundles the runner cuts, the line setup reads the cross-family finder count from before it names the trees.
    bundles = {p['bundle']: p for p in packing if p['kind'] == 'code'}
    if bundles:
        crit = sum(1 for p in bundles.values() if p['critical'])
        xf = (cfg.get('cross_family') or {}).get('model')
        nxf = len(xfs)
        sj = (cfg.get('second_judge') or {}).get('model') or xf
        sj = sj if any(p.get('second_judge') for p in packing) else None
        cut = ', '.join(f'{s} on bundle {b}' for b, p in bundles.items() for s in p.get('cut') or [])
        cap = bundle_cap(cfg.get('finder', {}))
        reported_size = max(max(p.get('line_limit') or cap, p['lines']) for p in bundles.values())
        print(f'\nBundles: {len(bundles)} of at most {reported_size} lines of code, {crit} hot, '
              f'{nxf} cross-family finder{"" if nxf == 1 else "s"}. A hot bundle\'s finder also takes the bound angle'
              + (f', each finder over a bundle has a twin on {xf}' if nxf else '')
              + (f', {sj} judges each hot batch a second time' if sj else '')
              + (', so the round launches under run-local.mjs' if nxf or sj else '') + '.')
        if cut:
            print(f'Cut: finder.max_per_bundle cuts {cut}.')
    if topic_texts: print('\nTopics: ' + '; '.join(f'{i}. {t}' for i, t in enumerate(topic_texts, 1)))
    print('\n| Stage | Rules read before anything else |')
    print('| --- | --- |')
    folder = {'finder': 'skills/review-finder/SKILL.md', 'verifier': 'skills/review-judge/SKILL.md'}
    for s in ('finder', 'verifier'):
        print(f'| {s} | {folder[s]} |')
    print(f'\nProjected round: {agents} agents, ~{out // 1000}k output tokens, ~{eq // 1000}k opus-equivalent, ~{cr // 1000000}M cache read, ~{cw / 1e6:.1f}M cache write, {clock(minutes)} min wall clock.')
    turns, ctx = b.get('stage_turns', {}).get('finder', 30), b.get('stage_ctx', {}).get('finder', 100000)
    print(f'Each finder is priced at {turns} turns of ~{ctx // 1000}k context whatever its bundle\'s code lines: the baseline measured one round, '
          'and how a finder\'s turns grow with its lines is unmeasured. The clock scales with the added lines against 700, unmeasured too.')
    show_worker_cost(estimates, root, projection_out)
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
    print("Planning, drafting and the judges that follow the reflector’s new leads have no usage estimate. "
          "The worker baseline estimates output, cache reads and one-hour cache writes. "
          "The clock counts drafting at _baseline.draft_min.")
    print(f'Baseline: {b.get("measured_on", "none")}. Every number here is a projection until the outcome table measures it.')


def apply(cfg, preset, scope='normal'):
    # Reject unrecognized preset IDs so the preview cannot silently price a different width.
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
    return cfg





# The runner's plan_only mode run with no agent: it cuts the bundles, packs the finders and counts the judges' batches,
# and returns them, so the plan prices what the runner runs rather than a copy of it.
RUN_PLAN = """
const fs = require("fs"); const { pathToFileURL } = require("node:url");
const A = JSON.parse(fs.readFileSync(0, "utf8"));
const src = fs.readFileSync(process.argv[1], "utf8").replace(/^export const meta/m, "const meta");
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor;
const none = () => { throw new Error("plan_only launches no agent") };
async function main() {
  const run = new AsyncFunction("args", "agent", "parallel", "pipeline", "log", "phase", "workflow", src);
  const plan = await run(A, none, none, none, () => {}, () => {}, none);
  const { resolveTarget } = await import(pathToFileURL(process.argv[2]));
  plan.targets = { efforts: plan.efforts, reflect_expected: plan.reflect_expected || A.stages.reflector?.always || false };
  for (const stage of ["finder", "verifier", "cross_family", "second_judge"]) {
    plan.targets[stage] = resolveTarget(A.stages[stage] || {}, A.model, A.harness);
  }
  for (const finder of plan.finders) {
    if (finder.launch) finder.launch = { ...finder.launch, ...resolveTarget(finder.launch, A.model, A.harness) };
  }
  if (plan.reflector) {
    plan.targets.reflector = { ...resolveTarget(plan.reflector, A.model, A.harness), effort: plan.reflector.effort };
  }
  process.stdout.write(JSON.stringify(plan));
}
main().catch(e => { process.stderr.write(String((e && e.stack) || e)); process.exit(1); });
"""
_PLANS = {}


def runner_plan(cfg, m=None, catalog=False, topics=0, groups=(), risk=None, sections=(), excluded=(), critical_path=False, *, harness=None, guarantees=(), candidates=None):
    """Return the packing, judge counts and resolved stage targets.

    The finders review-pipeline.js packs, each with its label, kind, files and code lines, a code
    finder with its bundle, whether that bundle is critical, its slot and its framing; and how many judges' batches it
    cuts at the ceiling, a candidate on every changed code file and the cross-family tail. Read from the runner's
    plan_only return, run on the config and the risk table as setup hands them to it."""
    rows = {x['path']: x for x in (risk or {}).get('files', []) if isinstance(x, dict) and 'path' in x}
    texts = [f'topic{i + 1}' for i in range(max([topics] + [i + 1 for g in groups for i in g['topics']]))]
    args = {'target': 'plan', 'repo': 'plan', 'sha': 'head', 'base_sha': 'base', 'head_worktree': '/plan/head', 'base_worktree': '/plan/base',
            'round_dir': '/plan/round', 'scratch': '/plan/work', 'diff_file': '/plan/diff.md', 'diff_file_blank': '/plan/diff-blank.md',
            'head_nocomments': '/plan/head-nocomments', 'risk_file': '/plan/risk.md', 'plan_only': True, 'stages': cfg,
            # The session's model, which a per-model finder.bundle_lines reads where the finder stage names none.
            **({'model': SESSION[0]} if SESSION[0] != 'session' else {}),
            **({'harness': harness} if harness else {}),
            'material': m, 'file_lines': {x: r.get('added', 0) + r.get('deleted', 0) for x, r in rows.items()},
            'file_kinds': {x: r['kind'] for x, r in rows.items() if r.get('kind')},
            'risk': {t: (risk or {}).get(t) or [x for x, r in rows.items() if r.get('tier') == t] for t in ('hot', 'warm', 'cold')},
            'sections': {'sections': list(sections or []), 'excluded': sorted(excluded or [])}, 'critical_path': bool(critical_path),
            **({'catalog': '/plan/catalog.md'} if catalog else {}), **({'topics': texts} if texts else {}),
            **({'topic_groups': [{'group': g['group'], 'topics': [texts[i] for i in g['topics']]} for g in groups]} if groups else {})}
    if guarantees: args['guarantees'] = guarantees
    if candidates is not None: args['plan_candidates'] = candidates
    key = json.dumps(args, sort_keys=True)
    if key not in _PLANS:
        r = subprocess.run(['node', '-e', RUN_PLAN, os.path.join(HERE, 'workflows', 'review-pipeline.js'),
                            os.path.join(HERE, 'workflows', 'cli', 'target.mjs')], input=key, capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f'review-plan: the runner\'s plan_only run failed: {r.stderr.strip()[-600:]}')
        _PLANS[key] = json.loads(r.stdout)
    got = _PLANS[key]
    if not got.get('plan_only'):
        sys.exit(f'review-plan: the runner stopped before its plan: {json.dumps(got)[:300]}')
    xf = (cfg.get('cross_family') or {}).get('model')
    framing = {'A': 'A', 'B': 'B', 'AB': 'A then B', 'A:xf': f'A, on {xf}', 'B:xf': f'B, on {xf}', 'AB:xf': f'A then B, on {xf}'}
    # Each code finder carries its bundle's map row: its zones, its label, its effort and whether a second judge follows.
    bundles = {b['id']: b for b in got.get('bundles', [])}
    # The bundle's label goes under tag, since a finder's own label is its name.
    row = lambda f: {('tag' if k == 'label' else k): bundles.get(f.get('bundle'), {}).get(k) for k in ('zones', 'label', 'effort', 'second_judge', 'cut', 'temperature', 'line_limit')}
    # The runtime describes each finder's launch; older runners expose a shared effort on bundles.
    effort = next((b.get('effort') for b in bundles.values()), None)
    packing = [{**f, **row(f), 'effort': (f.get('launch') or {}).get('effort') or f.get('effort') or row(f)['effort'] or effort, 'framing': (framing.get(f['slot'], f['slot']) + (', bound angle' if f.get('bounds') else '')) if f['kind'] == 'code' else ', '.join(f['cells'])}
               for f in got['finders']]
    return packing, got['judges'], (got.get('critical_judges', 0), got.get('second_judges', 0)), got['targets']


def finders(*a, **k):
    """The finders the runner packs, per runner_plan."""
    return runner_plan(*a, **k)[0]


class WorkerEstimate(NamedTuple):
    stage: str
    model: str
    agents: int
    output: float
    cache_read: float
    cache_write: float


def valid_rate(rate):
    return isinstance(rate, (int, float)) and not isinstance(rate, bool) and 0 <= rate <= sys.float_info.max


def worker_cost(estimate, rate_books):
    """Price the worker at its own model's rates and report the API-reference basis."""
    model = estimate.model
    if model == 'session':
        return None, False
    name = model.split('#', 1)[0]
    normalized = name.lower().replace('.', '-')
    keys = (model, name, normalized, name.rsplit('/', 1)[-1], normalized.rsplit('/', 1)[-1])
    row, write_key = next(((book[key], write) for key in keys for book, write in rate_books
                           if key in book and (write == 'write_1h' or key in (model, name))),
                          (None, None))
    reference = write_key == 'write'
    if not isinstance(row, dict) or (reference and not valid_rate(row.get('in'))):
        return None, reference
    total = 0.0
    for tokens, key in ((estimate.output, 'out'), (estimate.cache_read, 'read'), (estimate.cache_write, write_key)):
        if not tokens and not reference:
            continue
        rate = row.get(key)
        if not valid_rate(rate):
            return None, reference
        total += tokens / 1e6 * rate
    return (total if math.isfinite(total) else None), reference


def show_worker_cost(estimates, root, projection_out):
    try:
        rates = json.loads((Path(root) / 'workspace.json').read_text()).get('rates', {}) if root else {}
    except (OSError, ValueError):
        rates = {}
    rates = rates if isinstance(rates, dict) else {}
    rate_books = [(rates[key], write) for key, write in (('review_per_million', 'write'), ('per_million', 'write_1h'))
                  if isinstance(rates.get(key), dict)]
    print('\n| Model | Worker | Agents | Output | Cache read | Cache write | Projected USD |')
    print('| --- | --- | --- | --- | --- | --- | --- |')
    unpriced = set()
    subtotal = 0.0
    used_reference = False
    for estimate in estimates:
        cost, reference = worker_cost(estimate, rate_books)
        if cost is None:
            unpriced.add(estimate.model)
            label = 'Unavailable'
        else:
            subtotal += cost
            used_reference |= reference
            label = f'${cost:,.2f}' + (' (API reference)' if reference else '')
        print(f'| {estimate.model} | {estimate.stage} | {estimate.agents} | {estimate.output:,.0f} | '
              f'{estimate.cache_read:,.0f} | {estimate.cache_write:,.0f} | {label} |')
    if unpriced:
        total, label = None, f'missing or invalid rates for {", ".join(sorted(unpriced))}, so a complete worker estimate is unavailable'
    elif not math.isfinite(subtotal):
        total, label = None, 'the projected amount exceeds the numeric range for a worker estimate'
    else:
        total = round(subtotal)
        basis = ('using API-reference estimates where marked' if used_reference
                 else f'at the model rates read {rates.get("read", "undated")}')
        label = f'about ${total:,} for workers {basis}'
    print(f'Projected cost: {label}. The launch reply uses this worker estimate for the spending ceiling.')
    if used_reference:
        print('API-reference rows use published API rates. Account billing is separate.')
    if projection_out:
        with open(projection_out, 'w', encoding='utf-8') as output:
            json.dump({'estimated_cost_usd': total, 'cost_scope': 'workers', 'unpriced_models': sorted(unpriced)}, output)


def content_job(finder):
    return finder.get('kind') in ('claims', 'page') and bool(finder.get('launch'))


def finder_target(finder, targets):
    return finder.get('launch') or targets['cross_family' if is_xf(finder) else 'finder']


def clock(mins):
    """The projected minutes, a range when the judges run a suite and a point when they do not."""
    low, high = mins
    return f'~{low}' if high <= low else f'~{low} to ~{high}'


def project(cfg, cands, angles=None, mat=None, topics=0, nfinders=None, floor=False, bundles=1, critical=(0, 0), *, reflector=None, packing=None, targets=None):
    """The stage rows and projected agents, tokens, minutes and worker estimates.
    bundles counts the judges' batches including second judges. critical holds the critical batch count
    and the second judge count. Runtime packing supplies the finders' actual assignments."""
    b = cfg.get('_baseline', {}); price = b.get('price', {})
    targets = targets or {}
    reflector = targets.get('reflector') or reflector
    primary = targets.get('verifier', {}).get('model') or run_on(cfg['verifier'])
    cross_family = targets.get('cross_family', {}).get('model') or (cfg.get('cross_family') or {}).get('model')
    second_stage = cfg.get('second_judge') or {}
    second_model = second_stage.get('model') or cross_family
    finds_on = targets.get('finder', {}).get('model') or run_on(cfg['finder'])
    content_finders = [p for p in packing or [] if content_job(p)]
    twins = [p for p in packing or [] if is_xf(p)]
    f = cfg['finder']; v = cfg['verifier']
    run = [a for a in (angles or ANGLES) if f.get('angles') is None or a in f['angles']]  # [] runs no general angle, as the runner reads it
    walk = len(run) + topics
    # The finder count is the runner's packing, two finders a part and one per topic group; with no bundles named, one
    # finder per angle walked.
    nf = nfinders if nfinders is not None else walk
    if packing is not None:
        nf = len(packing) - len(twins)
    effort = f['effort']
    if packing is not None:
        effort = next((p['effort'] for p in packing if not is_xf(p) and not content_job(p) and p.get('effort')), effort)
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
    # verifier.budget_score replaces the candidate caps and their target, as the runner's batches() does: the plan's
    # candidates carry no effort, so each weighs 2 and a judge holds half the score; the critical score follows the
    # general one while null, as the runner's does. Candidates of effort 1 weigh 1, so one judge runs at most the score.
    sg = capn(v.get('budget_score')); sc = capn(v.get('budget_score_critical')) or sg
    if sg: gcap = max(1, sg // 2)
    if sc: ccap, jcap = max(1, sc // 2), max(sg or 0, sc)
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
    levels = targets.get('efforts', {})
    judge = levels.get('judge') or v.get('effort') or 'high'
    ec = levels.get('judge_critical') or v.get('effort_critical') or judge
    reflect = targets.get('reflect_expected', True) or n >= 2
    if reflect and not reflector and levels:
        reflector = {'model': primary, 'effort': levels['reflect']}
    j1, c1 = min(n, firsts), min(n, firsts, crit)
    v_effort = judge if not c1 or ec == judge else ec if c1 >= j1 else f'{judge} x{j1 - c1}, {ec} x{c1}'
    second_count = min(n, seconds)
    main_count = nf - len(content_finders)
    def distribution(twin):
        values = [p['effort'] for p in packing or [] if bool(is_xf(p)) == twin and not content_job(p) and p.get('effort')]
        return ', '.join(f'{level} x{values.count(level)}' for level in dict.fromkeys(values)) if len(set(values)) > 1 else next(iter(values), effort)
    rows = [
        (f'finder x{main_count}', finds_on, distribution(False), ('Criticals and Warnings alone' if crit_only else 'every band kept') + budget('finder'),
         ('the Warning-band checks run by the finder, the artifact written; ' if runs else '') + 'skills/review-finder/SKILL.md; the blanked copy and diff, claims and page the head', main_count),
    ]
    if content_finders:
        content = content_finders[0]['launch']
        rows.append(('content_finder', content.get('model') or 'session', content['effort'], 'configured claims and page checks',
                     'skills/review-finder/SKILL.md and the head', len(content_finders)))
    if twins:
        rows.append((f'cross-family finder x{len(twins)}', cross_family, distribution(True), 'a second family reads the same bundles',
                     'skills/review-finder/SKILL.md and the same bundles as the first finders', len(twins)))
    if reflect and reflector:
        rows.append(('reflector', reflector.get('model') or 'session', reflector['effort'],
                     'groups duplicate candidates, checks leads and coverage',
                     "skills/review-judge/SKILL.md and the finders' union", 1))
    judge_knob = 'a judge a bundle, its candidates in file order, each run on its own'
    if reflect and not reflector:
        judge_knob = f'a reflector grouping first, then {judge_knob}'
    rows.append(('verifier', primary, v_effort, judge_knob,
                 'skills/review-judge/SKILL.md: the artifact rerun, the code read, the base where causal; a read for the rest',
                 judges - second_count + int(reflect and not reflector)))
    second_effort = second_stage.get('effort') or (ec if levels and seconds == crit else judge)
    if second_count:
        rows.append(('cross-family verifier', second_model, second_effort, 'a second judge on each selected batch',
                     'skills/review-judge/SKILL.md and the same candidates as the first judge', second_count))
    # Low and no-effort calls inherit the high/medium baseline until measured.
    fo = lambda e: b.get('finder_out_high', 40000) if e in ('high', 'medium', 'low', 'none') else b.get('finder_out', 70000)
    # A finder's tokens are not scaled by the diff: the measured round's finders spent more turns on a 308-line diff
    # than the earlier baseline's on 740 lines. The one judge is priced as a measured judge agent per
    # run-shaped candidate and a measured read agent per read one: an upper bound until a one-judge round is measured.
    # A critical batch's judge runs at verifier.effort_critical, its output scaled as a finder's is between the same two
    # efforts until a judge at that effort is measured. Scale the second judge's reread by its own effort.
    jo = runs * b.get('judge_run_out', 25000) + reads * b.get('judge_read_out', 13500)
    first = jo * (1 - share) + jo * share * fo(ec) / fo(judge)
    second = jo * reread * fo(second_effort) / fo(judge)
    agents = sum(r[5] for r in rows)
    # The stage minutes were measured on a 740-line bundle; a shorter read is a shorter stage, down to the floor an agent
    # spends opening its context and reading its rules, about two fifths of the measured minute.
    added = (mat or {}).get('added_lines', 700) if mat else 700
    scale = min(1.0, max(0.4, added / 700)); wscale = min(1.0, max(0.4, n / 40))
    # The chain is the finders with their runs, then the judges, which the runner starts once the reflector has written
    # its groups, the reflector going on beside them and its candidates' judges beside the first ones, so the grouping and
    # then the slowest judge overlap no finder, then the master's draft, none on an own pull request. The grouping is
    # priced as one more verifier span: an upper bound until a round measures it.
    minutes = round((b.get('finder_min', 8) + (4 if runs else 0) + 2 * b.get('verifier_min', 15)) * scale
                    + (0 if cfg.get('_own_pr') else b.get('draft_min', 16)) * wscale)
    # The clock's other half is the suite: the first judges run in parallel, each rerunning its batch's checks one after
    # another, and the runner packs a file's candidates into one judge, up to verifier.budget_candidates, so the slowest
    # judge can hold that many run-shaped ones; a critical batch's second judge reruns the same checks after its first,
    # so it lengthens that chain rather than splitting the runs.
    minutes_high = minutes + min(runs, jcap or runs) * (2 if seconds else 1) * int(cfg.get('_suite_min') or b.get('suite_min', 0))
    # Partition the existing worker estimate by the model that receives each call. Use the finder
    # baseline for content jobs and the single-agent verifier baseline for the reflector.
    turns = b.get('stage_turns', {})
    ctx = b.get('stage_ctx', {})
    find_ctx = turns.get('finder', 30) * ctx.get('finder', 100000)
    verify_ctx = turns.get('verifier', 30) * ctx.get('verifier', 100000)
    work = {}
    def add(stage, model, count, out, read):
        key = (stage, model or 'session')
        agents, old_out, old_read = work.get(key, (0, 0, 0))
        work[key] = (agents + count, old_out + out, old_read + read)

    extra_out = b.get('finder_run_out', 15000)
    extra_read = b.get('finder_run_ctx', 1000000)
    if packing is None:
        if nf:
            add('Finder', finds_on, nf, nf * fo(effort) + running * extra_out, nf * find_ctx + running * extra_read)
    else:
        for finder in packing:
            if content_job(finder):
                role = 'Content finder'
            elif is_xf(finder):
                role = 'Cross-family finder'
            else:
                role = 'Finder'
            has_run = running > 0 and finder['kind'] in ('topic', 'bound')
            add(role, finder_target(finder, targets).get('model'), 1,
                fo(finder.get('effort') or effort) + (extra_out if has_run else 0),
                find_ctx + (extra_read if has_run else 0))
            running -= has_run
    if reflect:
        add('Reflector', reflector.get('model') if reflector else primary, 1, b.get('verifier_out', 25000), verify_ctx)
    if j1:
        add('Verifier', primary, j1, first, max(1, runs) * verify_ctx)
    if second_count:
        add('Cross-family verifier', second_model, second_count, second, max(1, runs) * reread * verify_ctx)
    write_share = b.get('cache_write_share', 0.035)
    estimates = [WorkerEstimate(stage, model, count, out, read, read * write_share)
                 for (stage, model), (count, out, read) in work.items()]
    out = round(sum(e.output for e in estimates))
    eq = int(sum(e.output * price.get(e.model, 1.0) for e in estimates))
    cr = round(sum(e.cache_read for e in estimates))
    cw = round(sum(e.cache_write for e in estimates))
    return rows, agents, out, eq, (minutes, minutes_high), cr, cw, estimates


if __name__ == '__main__':
    main()
