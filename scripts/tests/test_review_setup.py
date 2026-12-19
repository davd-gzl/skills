"""review-setup.sh: the fixed part of a review launch, run over a two-commit repository in a stand-in workspace that
mounts this repository as skills/."""
import json, os, pathlib, re, shutil, signal, subprocess, tempfile, time, unittest
# The skills repository, whatever path the test was reached by.
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def git(cwd, *a):
    env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@t'}
    return subprocess.run(['git', '-C', str(cwd), *a], capture_output=True, text=True, check=True, env=env).stdout.strip()


class Setup(unittest.TestCase):
    def setUp(self):
        # The scratch dir is refused under /tmp, so the whole fixture lives where the runtime or the cache dir is.
        base = os.environ.get('XDG_RUNTIME_DIR') or str(pathlib.Path.home() / '.cache')
        self.dir = pathlib.Path(tempfile.mkdtemp(prefix='review-setup-test-', dir=base))
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.root = self.dir / 'ws'; self.root.mkdir()
        (self.root / 'workspace.json').write_text('{}\n')
        self.stand_in_skills(); self.round_usage('[--evidence yes] [--combined yes] [--disclosure-in-review yes]')
        self.head = self.dir / 'head'; self.head.mkdir()
        git(self.head, 'init', '-q')
        (self.head / 'a.go').write_text('package a\n\nfunc A() int { return 1 }\n'); git(self.head, 'add', '.'); git(self.head, 'commit', '-qm', 'base')
        (self.head / 'a.go').write_text('package a\n\n// A returns two.\nfunc A() int { return 2 }\n'); git(self.head, 'commit', '-qam', 'head')
        self.base = self.dir / 'base'; git(self.head, 'worktree', 'add', '-q', str(self.base), 'HEAD~1')
        self.scratch = self.dir / 'scratch'

    def setup(self, *extra, env=None):
        # The stand-in workspace is found from the directory setup runs in, never from a WORKSPACE_ROOT the caller set.
        base = {k: v for k, v in os.environ.items() if k != 'WORKSPACE_ROOT'}
        launcher = self.dir / 'fixture-agent-os'
        if launcher.exists():
            base['AGENT_OS_BIN'] = str(launcher)
        # A go that fetches nothing, so a pin with no toolchain never reaches the network; a test may set its own.
        nogo = self.dir / 'no-fetch'; nogo.mkdir(exist_ok=True)
        (nogo / 'go').write_text('#!/bin/sh\n[ "$1 $2" = "env GOROOT" ] && exit 1\nexec "$REAL_GO" "$@"\n'); (nogo / 'go').chmod(0o755)
        base['PATH'] = f'{nogo}:{base["PATH"]}'
        base['REAL_GO'] = shutil.which('go', path=os.environ['PATH']) or 'false'
        return subprocess.run([str(self.root / 'scripts' / 'review-setup.sh'), str(self.head), str(self.base), str(self.scratch), *extra],
                              cwd=self.root, capture_output=True, text=True, env={**base, **(env or {})})

    def stand_in_skills(self):
        """The workspace's skills/, as a consumer mounts it: every entry of this repository linked, but scripts/, a copy a
        test may edit, and a stand-in review.md carrying the sections the runner's config names where this repository's
        review.md predates them; and the workspace's scripts/, one relative link per script into skills/scripts/."""
        s = self.root / 'skills'; s.mkdir()
        for p in ROOT.iterdir():
            if p.name != 'scripts' and not p.name.startswith('.'): (s / p.name).symlink_to(p)
        shutil.copytree(ROOT / 'scripts', s / 'scripts', symlinks=True, ignore=shutil.ignore_patterns('__pycache__'))
        (self.root / 'scripts').mkdir()
        for p in (s / 'scripts').iterdir(): (self.root / 'scripts' / p.name).symlink_to(pathlib.Path('..', 'skills', 'scripts', p.name))
        if '## Planner' not in (ROOT / 'review.md').read_text():
            (s / 'review.md').unlink()
            heads = ['Words', 'Planner', 'The draft', 'The evidence each verdict carries', 'Output', 'Links and citations']
            (s / 'review.md').write_text('# Review\n\n' + ''.join(f'## {h}\n{h.upper().replace(" ", "-")}-MARK\n\n' for h in heads))

    def round_usage(self, line):
        # The round binary these tests reach may predate --evidence, which a launch refuses: the copy's shim, the round
        # setup runs from beside itself, answers the usage check with the line given and runs the real binary for
        # everything else.
        shim = self.root / 'skills' / 'scripts' / 'round'; real = self.root / 'skills' / 'scripts' / 'round.real'
        if not real.exists(): shim.rename(real)
        shim.write_text(f'#!/bin/sh\nif [ "$1" = assemble ] && [ $# -eq 1 ]; then echo "round assemble <round dir> {line}"; exit 2; fi\nexec "{real}" "$@"\n')
        shim.chmod(0o755)

    def round_sections(self, obj):
        # The shim answers round sections with obj, as the tool would print it, and the usage check as before.
        shim = self.root / 'skills' / 'scripts' / 'round'; real = self.root / 'skills' / 'scripts' / 'round.real'
        shim.write_text(f'#!/bin/sh\nif [ "$1" = assemble ] && [ $# -eq 1 ]; then echo "round assemble <round dir> [--evidence yes] [--combined yes] [--disclosure-in-review yes]"; exit 2; fi\n'
                        f"if [ \"$1\" = sections ]; then echo '{json.dumps(obj)}'; exit {1 if obj.get('unmapped') else 0}; fi\nexec \"{real}\" \"$@\"\n")

    def test_the_catalog_s_touched_sections_reach_the_args_and_the_finder_table(self):
        catalog = self.dir / 'catalog.md'; catalog.write_text('# Catalog\n\n## P2P transport\n')
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: sections: no catalog, so args.sections is empty and no catalog angle runs', r.stdout)
        self.assertEqual(json.load(open(self.scratch / 'args.json'))['sections'], {'sections': [], 'unmapped': []})
        self.round_sections({'sections': [], 'unmapped': ['a.go']})
        r = self.setup('--catalog', str(catalog))
        self.assertIn(':: sections: the catalog has no section this diff touches, so', r.stdout)
        sections = {'sections': [{'name': 'P2P transport', 'files': ['a.go'], 'lines': ['a peer making a read grow without bound']}], 'unmapped': []}
        self.round_sections(sections)
        r = self.setup('--catalog', str(catalog))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: sections: 1 touched, 1 lines for the catalog angle, 0 unmapped files', r.stdout)
        self.assertEqual(json.load(open(self.scratch / 'args.json'))['sections'], sections)

    def test_the_launch_writes_its_stages_its_rules_and_its_finder_table(self):
        r = self.setup('--topic', 'A never returns zero')
        self.assertEqual(r.returncode, 0, r.stderr)
        args = json.load(open(self.scratch / 'args.json'))
        self.assertIn('planner', args['stages'])
        for gone in ('triage', 'solo', 'reflector', 'writer', 'text', 'overview'):
            self.assertNotIn(gone, args['stages']); self.assertNotIn(gone, args)
        self.assertNotIn('model_notes', args)
        self.assertEqual(args['topics'], ['A never returns zero'])
        (self.root / 'workspace.json').write_text(json.dumps({'review_bundle_lines': {'default': 400, 'some-model': 800}, 'review_slots': 12}))
        self.assertEqual(self.setup().returncode, 0)
        stages = json.load(open(self.scratch / 'args.json'))['stages']
        self.assertEqual(stages['finder']['bundle_lines'], {'default': 400, 'some-model': 800})
        self.assertEqual(stages['slots'], 12)
        diffs = sorted(p.relative_to(args['diff_dir']).as_posix() for p in pathlib.Path(args['diff_dir']).rglob('*.diff'))
        self.assertTrue(diffs, 'each changed file gets a diff of its own')
        self.assertTrue(all(pathlib.Path(args['diff_dir'], d).read_text().startswith('diff --git') for d in diffs), diffs)
        launch = r.stdout[r.stdout.index('| Stage | Model'):]
        self.assertIn('| Finder | Name | Kind | Bundle | Zones | Label | Files | Code lines | Model | Harness | Review effort | Second judge | Angles |', launch)
        self.assertNotIn('| planner |', launch)
        self.assertNotIn('Angles the word runs', r.stdout)
        self.assertIn('Topics: 1. A never returns zero', r.stdout)
        self.assertNotIn('No target', r.stdout)

    def test_setup_persists_the_guarantees_it_previews(self):
        manifest = self.dir / 'guarantees.json'
        guarantee = {'id': 'result', 'statement': 'The result is the expected value',
                     'files': ['a.go', 'caller.go'], 'evidence': 'Trace the return and caller'}
        manifest.write_text(json.dumps({'guarantees': [guarantee]}))
        run = self.setup('--guarantees', str(manifest), '--plan-only')
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn('| result — The result is the expected value | Finder 1 ', run.stdout)
        self.assertEqual(json.loads((self.scratch / 'args.json').read_text())['guarantees'], [guarantee])

    def test_the_agent_type_is_set_only_where_the_consumer_defines_it(self):
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('agent_type', json.load(open(self.scratch / 'args.json')))
        (self.root / '.claude' / 'agents').mkdir(parents=True)
        (self.root / '.claude' / 'agents' / 'review-reader.md').write_text('---\nname: review-reader\n---\n')
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.load(open(self.scratch / 'args.json'))['agent_type'], 'review-reader')

    def test_the_critical_path_and_the_round_tool_reach_the_args_and_the_trees_line_names_the_second_judge(self):
        (self.root / 'models.json').write_text(json.dumps({'profiles': {'x': {'model': 'other-large', 'harness': 'vibe'}},
                                                            'tasks': {'review_cross_family': {'try': ['x']}}}))
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('cross_family', json.load(open(self.scratch / 'args.json'))['stages'], 'no other family without --second-judge')
        self.assertNotIn(':: trees:', r.stdout)
        r = self.setup('--second-judge')
        self.assertEqual(r.returncode, 0, r.stderr)
        args = json.load(open(self.scratch / 'args.json'))
        self.assertEqual(args['round_bin'], os.path.realpath(self.root / 'skills' / 'scripts' / 'round'), 'the round setup checked')
        self.assertNotIn('critical_path', args)
        self.assertIn(':: trees: 1 more finder runs on other-large, a twin of each finder over a bundle, so launch', r.stdout)
        self.assertNotIn('judges each hot batch a second time', r.stdout, 'no hot bundle, no second judge')
        self.assertIn('A then B, on other-large', r.stdout, 'one finder a bundle, and its twin on the other family')
        r = self.setup('--critical-path', '--preset', 'light')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIs(json.load(open(self.scratch / 'args.json'))['critical_path'], True)
        self.assertIn('A then B, bound angle', r.stdout)

    def test_the_scope_and_the_effort_reach_the_finder_and_a_wrong_word_refuses(self):
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        f = json.load(open(self.scratch / 'args.json'))['stages']['finder']
        self.assertEqual((f['angles'], f['effort']), (f['scopes']['normal'], 'high'), 'normal and high unless named')
        r = self.setup('--scope', 'full', '--effort', 'xhigh')
        self.assertEqual(r.returncode, 0, r.stderr)
        f = json.load(open(self.scratch / 'args.json'))['stages']['finder']
        self.assertEqual((f['angles'], f['effort']), (f['scopes']['full'], 'xhigh'))
        for bad in (('--scope', 'deep'), ('--effort', 'max')):
            shutil.rmtree(self.scratch, ignore_errors=True)
            r = self.setup(*bad)
            self.assertEqual(r.returncode, 2, bad)
            self.assertFalse(self.scratch.exists(), bad)

    def test_a_worktree_setup_did_not_make_in_the_trees_dir_is_refused_and_kept(self):
        (self.root / 'models.json').write_text(json.dumps({'profiles': {'x': {'model': 'other-large', 'harness': 'vibe'}},
                                                            'tasks': {'review_cross_family': {'try': ['x']}}}))
        r = self.setup('--second-judge')
        self.assertEqual(r.returncode, 0, r.stderr)
        # Another repository's worktree, under a name of its own, under the name of setup's own head, and inside setup's
        # own base and bare repository.
        trees = self.scratch / 'trees'
        for name in ('x', 'head', 'base/agent', 'repo.git/agent'):
            with self.subTest(worktree=name):
                shutil.rmtree(trees / name, ignore_errors=True)
                git(self.head, 'worktree', 'add', '-q', '--detach', str(trees / name), 'HEAD')
                r = self.setup('--second-judge')
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn(f'review-setup: {trees} holds what setup did not make, so it is not removed: {trees / name};', r.stderr)
                self.assertTrue((trees / name / 'a.go').exists())
                self.assertIn(str(trees / name), git(self.head, 'worktree', 'list'))
                git(self.head, 'worktree', 'remove', '--force', str(trees / name))

    def test_a_delta_hands_the_finders_the_judges_and_the_master_their_sections_alone(self):
        delta = self.dir / 'delta.md'
        delta.write_text('# Delta\n\n## Run tests\nRUN-TESTS-MARK\n\n### A step\nSTEP-MARK\n\n## Review the diff\nREVIEW-MARK\n\n'
                         '## Output\nOUTPUT-MARK\n')
        r = self.setup('--delta', str(delta))
        self.assertEqual(r.returncode, 0, r.stderr)
        rules = json.load(open(self.scratch / 'args.json'))['project_rules']
        finder, verifier = (pathlib.Path(self.root / rules[s]).read_text() for s in ('finder', 'verifier'))
        self.assertIn('REVIEW-MARK', finder); self.assertNotIn('RUN-TESTS-MARK', finder)
        self.assertIn('RUN-TESTS-MARK', verifier); self.assertIn('STEP-MARK', verifier, 'a subsection stays with its section')
        for text in (finder, verifier):
            self.assertNotIn('OUTPUT-MARK', text); self.assertNotIn('WORDS-MARK', text, 'no corpus section, an --extra included')
        # The master drafts: the draft's sections go to its own notes.
        master = pathlib.Path(self.root / rules['master']).read_text()
        self.assertIn('OUTPUT-MARK', master); self.assertNotIn('RUN-TESTS-MARK', master); self.assertNotIn('WORDS-MARK', master)

    def test_a_launch_without_a_delta_names_no_project_notes(self):
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('project_rules', json.load(open(self.scratch / 'args.json')))

    def test_no_stage_gets_a_rules_file_and_an_extra_for_one_is_refused(self):
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        rules = self.scratch / 'rules'
        self.assertEqual(sorted(p.name for p in rules.iterdir()) if rules.exists() else [], [], 'a finder and a judge read their folder skill, and no planner runs')
        r = self.setup('--extra', 'finder=skills/review.md#Words')
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn('--extra finder: no rules file for that stage', r.stderr)

    TOOLS = '# Demo\n\n## Review tools\n\nTOOLS-MARK: go test -race.\n\n### A tool\nSUB-MARK\n\n## Other\nOTHER-MARK\n'

    def test_the_project_s_review_tools_reach_the_judges(self):
        # The project holding the round directory: its tools join the judges' notes, after the delta's own sections.
        (self.root / 'projects' / 'demo').mkdir(parents=True); (self.root / 'projects' / 'demo' / 'AGENTS.md').write_text(self.TOOLS)
        delta = self.dir / 'delta.md'; delta.write_text('# Delta\n\n## Run tests\nRUN-TESTS-MARK\n')
        rd = f'projects/demo/reviews/x/1-{git(self.head, "rev-parse", "HEAD")[:8]}'
        for extra, first in (((), 'TOOLS-MARK'), (('--delta', str(delta)), 'RUN-TESTS-MARK')):
            r = self.setup('--round-dir', rd, *extra)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(':: review tools: projects/demo/AGENTS.md reaches the judges', r.stdout)
            rules = json.load(open(self.scratch / 'args.json'))['project_rules']
            text = pathlib.Path(rules['verifier']).read_text()
            self.assertTrue(text.index(first) <= text.index('TOOLS-MARK'), text)
            self.assertEqual(text.count('TOOLS-MARK'), 1, 'a re-run writes the file afresh')
            self.assertIn('SUB-MARK', text); self.assertNotIn('OTHER-MARK', text)
            self.assertNotIn('finder', rules)

    def test_the_tools_follow_the_head_s_main_checkout(self):
        # A head that is a worktree of a checkout under projects/demo2, with its round directory elsewhere.
        (self.root / 'projects' / 'demo2').mkdir(parents=True); (self.root / 'projects' / 'demo2' / 'AGENTS.md').write_text(self.TOOLS)
        checkout = self.root / 'projects' / 'demo2' / 'checkout'
        subprocess.run(['git', 'clone', '-q', str(self.head), str(checkout)], check=True)
        self.head = self.dir / 'wt'; git(checkout, 'worktree', 'add', '-q', '--detach', str(self.head), 'HEAD')
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('TOOLS-MARK', pathlib.Path(json.load(open(self.scratch / 'args.json'))['project_rules']['verifier']).read_text())

    def test_a_project_with_no_review_tools_adds_nothing(self):
        (self.root / 'projects' / 'demo').mkdir(parents=True); (self.root / 'projects' / 'demo' / 'AGENTS.md').write_text('# Demo\n\n## Other\nx\n')
        r = self.setup('--round-dir', f'projects/demo/reviews/x/1-{git(self.head, "rev-parse", "HEAD")[:8]}')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('project_rules', json.load(open(self.scratch / 'args.json')))

    def test_a_stale_round_binary_stops_the_launch_before_anything_is_written(self):
        self.round_usage('[--title <text>] [--shape <text>]')
        r = self.setup()
        self.assertEqual(r.returncode, 2)
        self.assertIn('has no --evidence: the round binary is stale; rebuild the tools', r.stderr)
        self.assertFalse(self.scratch.exists())
        self.round_usage('[--evidence yes] [--combined yes]')
        r = self.setup()
        self.assertEqual(r.returncode, 2)
        self.assertIn('has no --disclosure-in-review: the round binary is stale', r.stderr)

    def test_the_old_shape_s_options_are_refused(self):
        for gone in (('--solo',), ('--finders', '2'), ('--brief', 'x'), ('--config', 'scripts/workflows/review-pipeline.json'), ('--shape', 'solo')):
            with self.subTest(option=gone[0]):
                r = self.setup(*gone)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertFalse((self.scratch / 'args.json').exists())

    def runner_finders(self):
        """The first-wave finders the runner starts from the args.json setup wrote, as [label, prompt], through the harness,
        each label without the @<model>/<effort> the runner appends at launch, which the plan does not print."""
        js = ('import fs from "node:fs"; const { run } = await import(process.argv[1]);'
              'const r = await run(JSON.parse(fs.readFileSync(process.argv[2], "utf8")), (p, o) => String(o.label).startsWith("find:") ? { candidates: [], unfinished: [] } : null);'
              'console.log(JSON.stringify(r.calls.filter(c => /^find2?:/.test(String(c.opts.label)) && !/:unfinished$/.test(String(c.opts.label))).map(c => [String(c.opts.label).replace(/@[^@]*$/, ""), c.prompt])))')
        harness = self.root / 'scripts' / 'workflows' / 'tests' / 'harness.mjs'
        r = subprocess.run(['node', '--input-type=module', '-e', js, str(harness), str(self.scratch / 'args.json')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        return json.loads(r.stdout)

    @staticmethod
    def finder_rows(out):
        # The finder table runs from its header to the first blank line; a table below it may have numbered rows too.
        table = out[out.index('| Finder | Name | Kind'):].split('\n\n', 1)[0]
        return [l for l in table.splitlines() if re.match(r'\| \d+ \| ', l)]

    @unittest.skipUnless(shutil.which('node'), 'no node')
    def test_the_plan_prints_the_finders_the_runner_starts(self):
        # The catalog angle runs only where a catalog is named, so the plan's finder rows and the runner's finders agree
        # with and without one, on every general preset.
        catalog = self.dir / 'catalog.md'; catalog.write_text('# Catalog\n\n## Bounds\nEvery bound is proven.\n')
        for extra in ((*p, *c) for p in (('--preset', 'light'), ('--preset', 'standard'), ('--preset', 'heavy')) for c in ((), ('--catalog', str(catalog)))):
            r = self.setup(*extra)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual([l.split('|')[2].strip() for l in self.finder_rows(r.stdout)], [label for label, _ in self.runner_finders()], f'{extra}: {r.stdout}')

    GROUPED = ('--group', 'GROUP-A', '--topic', 'BOUND-A1', '--topic', 'BOUND-A2', '--topic', 'BOUND-A3', '--group', 'GROUP-B', '--topic', 'BOUND-B1')

    @unittest.skipUnless(shutil.which('node'), 'no node')
    def test_each_topic_group_runs_a_bound_finder_carrying_its_topics_alone(self):
        r = self.setup('--preset', 'critical', '--topic', 'BOUND-LOOSE', *self.GROUPED)
        self.assertEqual(r.returncode, 0, r.stderr)
        args = json.load(open(self.scratch / 'args.json'))
        self.assertEqual(args['topics'], ['BOUND-LOOSE', 'BOUND-A1', 'BOUND-A2', 'BOUND-A3', 'BOUND-B1'])
        self.assertEqual(args['topic_groups'], [{'group': 'GROUP-A', 'topics': ['BOUND-A1', 'BOUND-A2', 'BOUND-A3']},
                                                {'group': 'GROUP-B', 'topics': ['BOUND-B1']}])
        self.assertIn('2 of them bound finders, one per topic group', r.stdout)
        self.assertEqual([l.split('|')[3].strip() for l in self.finder_rows(r.stdout)], ['bound', 'bound', 'topic'], r.stdout)
        prompts = [p for _, p in self.runner_finders()]
        self.assertEqual(len(prompts), 3)
        holder = lambda t: [i for i, p in enumerate(prompts) if t in p]
        self.assertEqual([holder(t) for t in ('BOUND-A1', 'BOUND-A2', 'BOUND-A3', 'BOUND-B1')], [[0], [0], [0], [1]])
        self.assertEqual(len(holder('BOUND-LOOSE')), 1); self.assertNotIn(holder('BOUND-LOOSE')[0], (0, 1))

    def test_a_group_without_topics_refuses_before_anything_is_written(self):
        r = self.setup('--group', 'EMPTY', '--group', 'GROUP-B', '--topic', 'B1')
        self.assertEqual(r.returncode, 2); self.assertIn("--group 'EMPTY' carries no --topic", r.stderr)
        self.assertFalse((self.scratch / 'args.json').exists())

    def fake_df(self, *mb):
        # A df answering mb[i] MB available on its i-th call, the last value from then on.
        b = self.dir / 'fakebin'; b.mkdir(exist_ok=True)
        answers = ' '.join(map(str, mb))
        (b / 'df').write_text(f'#!/bin/sh\nn=$(cat "$0.n" 2>/dev/null || echo 0); echo $((n + 1)) > "$0.n"\nset -- {answers}\n'
                              f'while [ "$n" -gt 0 ] && [ $# -gt 1 ]; do shift; n=$((n - 1)); done\n'
                              'echo "Filesystem 1048576-blocks Used Available Capacity Mounted on"\necho "fake 9999 9000 $1 90% /"\n')
        (b / 'df').chmod(0o755)
        return {'PATH': f'{b}:{os.environ["PATH"]}'}

    def test_a_scratch_disk_under_the_judges_floor_refuses_before_anything_is_written(self):
        r = self.setup(env=self.fake_df(774))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('774 MB', r.stderr)
        self.assertFalse(self.scratch.exists())

    def test_a_disk_setup_takes_under_the_floor_refuses_before_args_are_written(self):
        # Over the floor before setup's own writes, the blanked head copy among them, and under it after.
        r = self.setup(env=self.fake_df(1100, 1000))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn('1000 MB', r.stderr)
        self.assertFalse((self.scratch / 'args.json').exists())

    def test_the_floor_is_the_one_the_runner_holds(self):
        # The floor is read from the runner, so lowering it there lets the same disk through.
        js = self.root / 'scripts' / 'workflows' / 'review-pipeline.js'
        text = js.read_text()
        js.write_text(text.replace('const DISK_MB = ', 'const DISK_MB = 700 // ', 1))
        r = self.setup(env=self.fake_df(774))
        self.assertEqual(r.returncode, 0, r.stderr)
        js.write_text(text.replace('const DISK_MB = 1024', 'const DISK_MB = 700; // MB', 1))
        r = self.setup(env=self.fake_df(774))
        self.assertEqual(r.returncode, 0, r.stderr)
        # A floor that is no bare integer is refused, never read as its leading digits.
        for floor in ('2 * 1024', '1_024'):
            js.write_text(text.replace('const DISK_MB = 1024', f'const DISK_MB = {floor}', 1))
            r = self.setup()
            self.assertEqual(r.returncode, 2, f'{floor}: {r.stdout}{r.stderr}')
            self.assertIn('review-pipeline.js', r.stderr)

    def fake_go(self, body):
        """A go on PATH whose `go env GOROOT` runs body; returns the env that puts it first."""
        d = self.dir / 'fake-go'; d.mkdir(exist_ok=True)
        (d / 'go').write_text(f'#!/bin/sh\n{body}\n'); (d / 'go').chmod(0o755)
        return {'PATH': f'{d}:{os.environ["PATH"]}'}

    def test_a_pin_with_no_toolchain_is_fetched_into_the_workspace(self):
        (self.head / 'go.mod').write_text('module a\n\ngo 1.25.9\n')
        sdk = self.dir / 'sdk'; (sdk / 'bin').mkdir(parents=True)
        (sdk / 'bin' / 'go').write_text('#!/bin/sh\necho go1.20.14\n'); (sdk / 'bin' / 'go').chmod(0o755)
        # A Go older than 1.21 ignores GOTOOLCHAIN and names its own root: nothing is installed under the pin's name.
        r = self.setup(env=self.fake_go(f'[ "$1 $2" = "env GOROOT" ] && echo {sdk}'))
        self.assertIn('could not fetch go1.25.9', r.stdout)
        self.assertFalse((self.root / '.worktrees' / 'toolchain' / 'go1.25.9').exists())
        (sdk / 'bin' / 'go').write_text('#!/bin/sh\n[ "$GOTOOLCHAIN $1 $2" = "local env GOVERSION" ] && echo go1.25.9\n')
        r = self.setup(env=self.fake_go(f'[ "$GOTOOLCHAIN" = go1.25.9 ] && [ "$1 $2" = "env GOROOT" ] && echo {sdk}'))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((self.root / '.worktrees' / 'toolchain' / 'go1.25.9' / 'bin' / 'go').exists(), r.stdout)
        self.assertIn('fetched go1.25.9', r.stdout)
        self.assertIn(f'export PATH={self.root}/.worktrees/toolchain/go1.25.9/bin:', json.load(open(self.scratch / 'args.json'))['toolchain_env'])
        self.assertTrue((self.scratch / 'bin').is_dir(), 'the round bin the PATH names exists')

    def go_head(self, gomod, version):
        """Writes the head's go.mod, unpacks no toolchain, then the one setup should pick, and returns both setups."""
        (self.head / 'go.mod').write_text(f'module a\n\n{gomod}\n')
        bare = self.setup(env=self.fake_go('exit 1'))
        self.assertEqual(bare.returncode, 0, bare.stderr)
        self.assertNotIn('.worktrees/toolchain', json.load(open(self.scratch / 'args.json'))['toolchain_env'])
        (self.root / '.worktrees' / 'toolchain' / f'go{version}' / 'bin').mkdir(parents=True)
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        env = json.load(open(self.scratch / 'args.json'))['toolchain_env']
        self.assertIn(f'export PATH={self.root}/.worktrees/toolchain/go{version}/bin:', env)
        return bare, r

    def test_a_go_head_runs_its_pinned_toolchain_first(self):
        bare, _ = self.go_head('go 1.25.9', '1.25.9')
        self.assertIn("per the project's AGENTS.md", bare.stdout)

    def test_a_go_line_with_no_patch_names_the_first_release(self):
        # From Go 1.21 a go line of 1.N is the release 1.N.0, the name its download carries.
        self.go_head('go 1.25', '1.25.0')

    def test_a_go_line_naming_a_release_candidate_keeps_it(self):
        self.go_head('go 1.26rc1', '1.26rc1')

    def test_a_toolchain_line_is_named_beside_the_go_line(self):
        _, r = self.go_head('go 1.25.9\n\ntoolchain go1.25.11', '1.25.9')
        self.assertIn('toolchain go1.25.11', r.stdout)

    def test_a_round_dir_outside_any_repository_launches(self):
        # The round directory's remote is read to keep a private target's own name; outside a repository there is none.
        r = self.setup('--round-dir', str(self.dir / 'outside' / f'1-{git(self.head, "rev-parse", "HEAD")[:8]}'))
        self.assertEqual(r.returncode, 0, r.stdout[-300:] + r.stderr)

    def rounds_on_the_branch(self):
        # A round on an earlier head of this branch, under a slug made before the pull request had a number, and a
        # round of another change at the base.
        old = git(self.head, 'rev-parse', 'HEAD'); base = git(self.base, 'rev-parse', 'HEAD')
        (self.head / 'a.go').write_text('package a\n\n// A returns three.\nfunc A() int { return 3 }\n'); git(self.head, 'commit', '-qam', 'more')
        for slug, sha in (('api-timeout', old), ('other-change', base)):
            d = self.root / 'projects' / 'demo' / 'reviews' / slug / f'1-{sha[:8]}'; d.mkdir(parents=True); (d / 'claims.md').write_text('# Claims\n')
        return git(self.head, 'rev-parse', 'HEAD')

    def test_a_round_on_an_earlier_head_of_the_branch_is_the_prior_round(self):
        new = self.rounds_on_the_branch()
        r = self.setup('--round-dir', f'projects/demo/reviews/17-api-timeout/1-{new[:8]}')
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn('api-timeout', r.stderr); self.assertNotIn('other-change', r.stderr)

    def test_a_blind_round_counts_in_its_own_slug(self):
        new = self.rounds_on_the_branch()
        r = self.setup('--blind', '--round-dir', f'eval/17/1-{new[:8]}')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: blind: earlier rounds of this change in projects/demo/reviews/api-timeout stay unread', r.stdout)
        self.assertIn(':: slug eval/17, no earlier round of this change; this is round 1', r.stdout)

    def test_the_slug_holding_the_prior_round_is_printed(self):
        new = self.rounds_on_the_branch()
        r = self.setup('--round-dir', f'projects/demo/reviews/api-timeout/2-{new[:8]}')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: slug projects/demo/reviews/api-timeout, earlier rounds 1-', r.stdout)

    def test_a_round_of_the_branch_before_a_rewrite_is_the_prior_round(self):
        # The branch was rewritten since round 1, so its sha is no ancestor; its claims heading names the branch.
        git(self.head, 'checkout', '-qb', 'fix/api-timeout')
        old = git(self.head, 'rev-parse', 'HEAD'); git(self.head, 'commit', '-q', '--amend', '-m', 'head, reworded')
        d = self.root / 'projects' / 'demo' / 'reviews' / 'api-timeout' / f'1-{old[:8]}'; d.mkdir(parents=True)
        (d / 'claims.md').write_text('# Claims: fix/api-timeout on o/r round 1, d4dd7d440, solo review\n')
        new = git(self.head, 'rev-parse', 'HEAD')
        r = self.setup('--round-dir', f'projects/demo/reviews/17-api-timeout/1-{new[:8]}')
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn('api-timeout (1-', r.stderr)

    def older_round(self):
        # A round under the older naming, in a nested review tree: no claims.md, no comment_*.md, a sha the head lacks.
        slug = self.root / 'projects' / 'w' / 'checkout' / 'reviews' / 'pr' / '5xxx' / '5000-details'
        (slug / '1-76ccef0').mkdir(parents=True); (slug / '1-76ccef0' / 'review_m_u.md').write_text('# PR\n')
        return slug.relative_to(self.root), git(self.head, 'rev-parse', 'HEAD')[:8]

    def test_a_round_dir_numbered_beside_an_older_round_is_refused(self):
        slug, sha = self.older_round()
        r = self.setup('--round-dir', f'{slug}/1-{sha}')
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn('holds rounds up to 1, so this round is 2-', r.stderr)

    def test_an_older_round_counts_whatever_files_it_holds(self):
        slug, sha = self.older_round()
        r = self.setup('--round-dir', f'{slug}/2-{sha}')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f':: slug {slug}, earlier rounds 1-76ccef0; this is round 2', r.stdout)

    def test_profile_preview_and_setup_use_the_pinned_stage_assignments(self):
        (self.head / 'README.md').write_text('# Fixture\n\nA returns two.\n')
        (self.head / 'fixture.html').write_text('<main>Fixture</main>\n')
        git(self.head, 'add', 'README.md', 'fixture.html')
        git(self.head, 'commit', '-qm', 'visible documentation')
        head = git(self.head, 'rev-parse', 'HEAD')
        slug = self.root / 'projects/demo/reviews/7-fixture'
        models_path = self.root / 'models.json'
        models = {
            'profiles': {
                'base': {'model': 'claude-fixture'},
                'found': {'model': 'gpt-fixture', 'harness': 'codex', 'effort': 'medium'},
                'checked': {'model': 'gpt-check', 'harness': 'codex', 'effort': 'low'},
                'content': {'model': 'gpt-content', 'harness': 'codex', 'effort': 'low'},
            },
            'tasks': {'orchestrator': {'try': ['base']}},
            'review_profiles': {'profile': {
                'review_finder': {'try': ['found']},
                'review_content_finder': {'try': ['content']},
                'review_verifier': {'try': ['checked']},
            }},
        }
        models_path.write_text(json.dumps(models))
        helpers = self.root / 'skills/scripts'
        def pin(*selection):
            result = subprocess.run(
                ['python3', str(helpers / 'review_profile.py'), str(models_path),
                 str(helpers / 'workflows/review-pipeline.json'), str(slug), head,
                 str(self.scratch), *selection],
                check=True, capture_output=True, text=True,
            )
            return json.loads(result.stdout)
        chosen = pin('--name', 'profile')
        other = pin()
        snapshot = pathlib.Path(chosen['file']).read_bytes()
        models_path.unlink()
        live_args = ('--scope', 'full', '--model', 'claude-fixture',
                     '--round-dir', chosen['round_dir'], '--review-profile-file', chosen['file'])
        preview = self.setup(*live_args, '--plan-only')
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertRegex(preview.stdout, r'\| finder[^|]*\| gpt-fixture \| codex \| medium \|')
        self.assertRegex(preview.stdout, r'\| verifier[^|]*\| gpt-check \| codex \| low \|')
        for kind in ('claims', 'page'):
            self.assertRegex(preview.stdout, rf'\| \d+ \| [^|]+ \| {kind} \| [^\n]*\| gpt-content \| codex \| low \|')
        preview_args = json.loads((self.scratch / 'args.json').read_text())
        self.assertNotEqual(preview_args['round_dir'], chosen['round_dir'])
        launched = self.setup(*live_args)
        self.assertEqual(launched.returncode, 0, launched.stderr)
        args = json.loads((self.scratch / 'args.json').read_text())
        self.assertEqual(args['round_dir'], chosen['round_dir'])
        self.assertEqual(args['stages'], preview_args['stages'])
        self.assertIsNone(args['stages']['verifier']['effort_critical'])
        self.assertEqual(args['stages']['effort']['judge_hot'], 1)
        self.assertEqual(args['stages']['content_finder']['model'], 'gpt-content')
        self.assertEqual(pathlib.Path(chosen['file']).read_bytes(), snapshot)
        self.assertTrue(pathlib.Path(other['file']).is_file())

    def test_own_commits_measure_their_diffs_alone(self):
        # The parent's change to b.go lands between the two own commits, as a stacked parent's merge would.
        first = git(self.head, 'rev-parse', 'HEAD')
        (self.head / 'b.go').write_text('package a\n\nfunc B() int { return 7 }\n'); git(self.head, 'add', '.'); git(self.head, 'commit', '-qm', 'parent')
        (self.head / 'a.go').write_text('package a\n\n// A returns four.\nfunc A() int { return 4 }\n'); git(self.head, 'commit', '-qam', 'own')
        r = self.setup('--own-commits', first, git(self.head, 'rev-parse', 'HEAD'))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: own commits 2', r.stdout)
        self.assertEqual([f['path'] for f in json.load(open(self.scratch / 'risk.json'))['files']], ['a.go'])

    def test_plan_writes_args_without_running_target_builds_or_tests(self):
        gradle = self.head / 'gradlew'
        gradle.write_text('#!/bin/sh\nexit 17\n')
        gradle.chmod(0o755)
        (self.head / 'go.mod').write_text('module example.com/plan-only\n\ngo 1.24.0\n')
        check = self.root / 'skills' / 'scripts' / 'test-check'
        check.write_text('#!/bin/sh\necho unexpected-target-test >&2\nexit 17\n')
        check.chmod(0o755)

        result = self.setup('--plan-only', '--coverage', '--gradle-warm', ':core:testDebugUnitTest')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(':: args at ', result.stdout)
        self.assertNotIn('unexpected-target-test', result.stdout + result.stderr)
        self.assertFalse((self.root / '.worktrees' / 'gocache-warm').exists())
        self.assertFalse((self.scratch / 'gradle-warm.pid').exists())
        args = json.loads((self.scratch / 'args.json').read_text())
        self.assertTrue(args['review_sandbox'].endswith('/scripts/review-sandbox'))

    def test_a_gradle_head_warms_its_unit_test_task_in_the_background(self):
        (self.head / 'gradlew').write_text('#!/bin/sh\necho "ran $*"\n'); (self.head / 'gradlew').chmod(0o755)
        r = self.setup('--gradle-warm', ':core:testDebugUnitTest')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: gradle warm-up: ./gradlew :core:testDebugUnitTest', r.stdout)
        log = self.scratch / 'gradle-warm.log'
        for _ in range(50):
            if log.exists() and log.read_text().endswith('exit 0\n'): break
            subprocess.run(['sleep', '0.1'])
        self.assertEqual(log.read_text(), 'ran --console=plain :core:testDebugUnitTest\nexit 0\n')
        self.scratch.joinpath('gradle-warm.log').unlink()
        r = self.setup('--gradle-warm', 'no')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(log.exists())

    def test_an_outside_authors_gradlew_never_warms(self):
        (self.head / 'gradlew').write_text('#!/bin/sh\necho "ran $*"\n'); (self.head / 'gradlew').chmod(0o755)
        b = self.dir / 'fakebin'; b.mkdir()
        for assoc, warms in (('NONE', False), ('FIRST_TIME_CONTRIBUTOR', False), ('', False), ('MEMBER', True)):
            (b / 'gh').write_text(f'#!/bin/sh\ncase "$1 $2" in "api repos/o/r/pulls/7") echo "{assoc}";; "api user") echo bob;; esac\n')
            (b / 'gh').chmod(0o755)
            self.scratch.joinpath('gradle-warm.log').unlink(missing_ok=True)
            r = self.setup('--repo', 'o/r', '--target', '7', env={'PATH': f'{b}:{os.environ["PATH"]}'})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(':: gradle warm-up: ./gradlew' in r.stdout, warms, assoc)
            self.assertEqual(':: gradle warm-up skipped' in r.stdout, not warms, assoc)

    def test_the_launch_words_name_their_presets(self):
        for word, preset in (('review', 'standard'), ('light review', 'light'), ('heavy', 'heavy'),
                             ('wide', 'light'), ('standard', 'standard'), ('tight', 'heavy')):
            r = self.setup('--preset', word)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.load(open(self.scratch / 'args.json'))['preset'], preset)

    def test_help_prints_the_options_and_every_exit_code_and_writes_nothing(self):
        r = subprocess.run([str(self.root / 'scripts' / 'review-setup.sh'), '--help'], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('[--delta <path>]', r.stdout)
        for gone in ('--config', '--solo', '--finders', '--brief', '--shape'):
            self.assertNotIn(gone, r.stdout)
        self.assertIn('Exit codes: 0, setup done and args.json written; 1,', r.stdout)
        self.assertNotIn('set -euo pipefail', r.stdout)
        self.assertFalse(self.scratch.exists())

    def test_every_script_the_master_names_answers_help_with_its_exit_codes(self):
        for s in ('review-setup.sh', 'review-plan.py', 'prose-check.py', 'review-sandbox', 'sandbox-run.sh', 'blank-comments.py',
                  'round-stop', 'review-retro.py', 'review-outcomes.py', 'repin-links.py'):
            with self.subTest(script=s):
                r = subprocess.run([str(ROOT / 'scripts' / s), '--help'], cwd=ROOT, capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 0, r.stderr[-300:])
                self.assertIn('Exit codes', r.stdout)

    def test_an_unknown_preset_refuses_before_the_scratch_is_written(self):
        r = self.setup('--preset', 'thorough')
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(self.scratch.exists())

    def test_the_pull_request_head_is_recorded_and_a_mismatch_printed(self):
        # A forge whose pull request head is not the commit the head worktree holds.
        b = self.dir / 'fakebin'; b.mkdir()
        (b / 'gh').write_text('#!/bin/sh\ncase "$1 $2" in "pr view") echo "alice fix/x 1111111111111111111111111111111111111111";; "api user") echo bob;; esac\n')
        (b / 'gh').chmod(0o755)
        r = self.setup('--repo', 'o/r', '--target', '7', env={'PATH': f'{b}:{os.environ["PATH"]}'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.load(open(self.scratch / 'args.json'))['pr_head'], '1' * 40)
        self.assertIn('pull request head 1111111111111111111111111111111111111111 differs from', r.stdout)
        self.assertNotIn('disclosure_in_review', json.load(open(self.scratch / 'args.json')))
        (self.root / 'workspace.json').write_text(json.dumps({'disclosure_in_review': ['o/r']}))
        r = self.setup('--repo', 'o/r', '--target', '7', env={'PATH': f'{b}:{os.environ["PATH"]}'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIs(json.load(open(self.scratch / 'args.json'))['disclosure_in_review'], True)
        # The reviewer's own pull request takes no hold either: its loop fixes the disclosure on the pull request.
        r = self.setup('--repo', 'o/r', '--target', '7', '--own-pr', 'yes', env={'PATH': f'{b}:{os.environ["PATH"]}'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIs(json.load(open(self.scratch / 'args.json'))['own_pr'], True)
        self.assertIs(json.load(open(self.scratch / 'args.json'))['disclosure_in_review'], True)

    def test_an_early_exit_leaves_no_forge_read_or_warm_build_running(self):
        # A forge whose pull request matches the head, so both background reads start, and whose every other call hangs;
        # a Go head whose warm build hangs too; an own commit that resolves to nothing then stops setup before any of
        # them is drained.
        (self.head / 'go.mod').write_text('module a\n\ngo 1.25.9\n')
        tc = self.root / 'skills' / 'scripts' / 'test-check'; tc.unlink()
        tc.write_text('#!/bin/sh\nexec sleep 31.7\n'); tc.chmod(0o755)
        b = self.dir / 'fakebin'; b.mkdir()
        head = git(self.head, 'rev-parse', 'HEAD')
        (b / 'gh').write_text(f'#!/bin/sh\ncase "$1 $2" in "pr view") echo "alice fix/x {head} t";; '
                              f'"api user") echo bob;; *) exec sleep 31.7;; esac\n')
        (b / 'gh').chmod(0o755)
        # Output to a file, not a pipe: a pipe stays open while a read runs, so capturing it would wait the read out. A
        # session of its own, so every process setup started, and nothing else, is in the process group checked after.
        out = self.dir / 'out.txt'
        env = {**{k: v for k, v in os.environ.items() if k != 'WORKSPACE_ROOT'}, 'PATH': f'{b}:{os.environ["PATH"]}'}
        with open(out, 'w') as f:
            p = subprocess.Popen([str(self.root / 'scripts' / 'review-setup.sh'), str(self.head), str(self.base), str(self.scratch),
                                  '--repo', 'o/r', '--target', '7', '--own-commits', 'nosuchsha'],
                                 cwd=self.root, stdout=f, stderr=subprocess.STDOUT, env=env, start_new_session=True)
            rc = p.wait(timeout=25)
        time.sleep(0.3)
        try:
            os.killpg(p.pid, signal.SIGKILL)
            left = True
        except ProcessLookupError:
            left = False
        self.assertEqual(rc, 2, out.read_text())
        self.assertIn('own commit nosuchsha resolves to nothing', out.read_text())
        self.assertFalse(left, 'a forge read or the warm build outlived setup')

    def test_related_pull_requests_are_searched_open_first_then_closed_then_in_full_text(self):
        # A forge holding an open pull request on the changed file, a merged and a closed one, one on another file, and
        # full-text hits, one in another repository; every call is logged, so the flags each search ran with are read back.
        b = self.dir / 'fakebin'; b.mkdir(); log = self.dir / 'gh.log'
        opened = json.dumps([{'number': 7, 'state': 'OPEN', 'title': 'self', 'files': [{'path': 'a.go'}]},
                             {'number': 6, 'state': 'OPEN', 'title': 'an open twin', 'files': [{'path': 'a.go'}]},
                             {'number': 5, 'state': 'OPEN', 'title': 'elsewhere', 'files': [{'path': 'b.go'}]}])
        closed = json.dumps([{'number': 3, 'state': 'MERGED', 'title': 'an older fix', 'files': [{'path': 'a.go'}]},
                             {'number': 4, 'state': 'CLOSED', 'title': 'a dropped fix', 'files': [{'path': 'a.go'}]}])
        found = json.dumps([{'number': 7, 'state': 'open', 'title': 'self', 'repository': {'nameWithOwner': 'o/r'}},
                            {'number': 9, 'state': 'closed', 'title': 'A returns two too', 'repository': {'nameWithOwner': 'o/r'}},
                            {'number': 7, 'state': 'open', 'title': 'a fork', 'repository': {'nameWithOwner': 'x/r'}}])
        (b / 'gh').write_text(f'''#!/bin/sh
printf '%s\\n' "$*" >> {log}
case "$*" in
  "pr view"*) echo "alice fix/x 1111111111111111111111111111111111111111 fix(a): A returns two repo:other/repo";;
  "api user"*) echo bob;;
  "pr list -R o/r --state open"*) echo '{opened}';;
  "pr list -R o/r --state closed"*) echo '{closed}';;
  "search prs"*) echo '{found}';;
esac
''')
        (b / 'gh').chmod(0o755)
        r = self.setup('--repo', 'o/r', '--target', '7', env={'PATH': f'{b}:{os.environ["PATH"]}'})
        self.assertEqual(r.returncode, 0, r.stderr)
        calls = log.read_text().splitlines()
        self.assertIn('pr list -R o/r --state open --limit 300 --json number,state,title,files', calls)
        self.assertIn('pr list -R o/r --state closed --limit 300 --json number,state,title,files', calls)
        self.assertIn('search prs --repo o/r --limit 30 --json number,state,title,repository -- A returns two', calls)
        # The title comes with the author and the head, in the one pull request read.
        self.assertEqual(len([c for c in calls if c.startswith('pr view')]), 1, calls)
        rows =[l for l in r.stdout.splitlines() if 'also changes' in l or 'title words' in l]
        self.assertEqual(rows, [':: open o/r#6 also changes 1 of these files, a.go: an open twin',
                                ':: merged o/r#3 also changes 1 of these files, a.go: an older fix',
                                ':: closed o/r#4 also changes 1 of these files, a.go: a dropped fix',
                                ':: closed o/r#9 carries the title words in its text: A returns two too',
                                ':: open x/r#7 carries the title words in its text: a fork'])

    def test_a_language_left_on_the_full_line_rule_is_named(self):
        (self.head / 'bad.py').write_text('x = (1,\n'); git(self.head, 'add', '.'); git(self.head, 'commit', '-qm', 'bad')
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('1 Python file(s) on the full-line rule, tokenize refused them', r.stdout)
        self.assertIn('files blanked, line counts kept', r.stdout)

    def fake_gno(self, root):
        # A prebuilt gno whose `gno env GNOROOT` answers the source path compiled into it.
        launcher = self.dir / 'fixture-agent-os'
        launcher.write_text('#!/bin/sh\n[ "$1" = exec ] && [ "$3" = -- ] || exit 99\n'
                            'shift 3\n[ "$*" = "gno env GNOROOT" ] || exit 99\n'
                            'exec "$SANDBOX_BIN/gno" env GNOROOT\n')
        launcher.chmod(0o755)
        b = self.scratch / 'bin'; b.mkdir(parents=True, exist_ok=True)
        (b / 'gno').write_text(f'#!/bin/sh\n[ "$1 $2" = "env GNOROOT" ] && echo "${{GNOROOT:-{root}}}"\n'); (b / 'gno').chmod(0o755)

    def test_a_prebuilt_gno_whose_root_is_gone_refuses_the_launch(self):
        self.fake_gno(self.dir / 'removed-worktree')
        r = self.setup('--prebuilt', 'gno', env={'GNOROOT': ''})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('GNOROOT', r.stderr)

    def test_a_prebuilt_gno_has_its_root_pinned_in_the_toolchain(self):
        (self.head / 'gnovm' / 'stdlibs').mkdir(parents=True)
        self.fake_gno(self.head)
        r = self.setup('--prebuilt', 'gno', env={'GNOROOT': ''})
        self.assertEqual(r.returncode, 0, r.stderr)
        env = json.load(open(self.scratch / 'args.json'))['toolchain_env']
        self.assertIn(f'export GNOROOT={self.head.resolve()}', env)

    def test_a_prebuilt_gno_from_a_gno_head_naming_a_root_outside_it_refuses_the_launch(self):
        # The binary is the author's, so a gno tree it names outside the head, however spelled, is never pinned.
        (self.head / 'gnovm').mkdir()
        outside = self.dir / 'gno-src'; (outside / 'gnovm' / 'stdlibs').mkdir(parents=True)
        other = self.dir / f'{self.head.name}-other'; (other / 'gnovm' / 'stdlibs').mkdir(parents=True)
        (self.head / 'link').symlink_to(outside / 'gnovm')
        for root in (outside, other, self.head / 'link' / '..'):
            self.fake_gno(root)
            r = self.setup('--prebuilt', 'gno', env={'GNOROOT': ''})
            self.assertEqual(r.returncode, 2, f'{root}: {r.stderr}')
            self.assertIn('outside the head worktree', r.stderr)

    def test_a_prebuilt_gno_naming_a_directory_inside_a_head_given_through_a_link_is_pinned(self):
        (self.head / 'gnovm').mkdir()
        inside = self.head / 'vendor' / 'gno'; (inside / 'gnovm' / 'stdlibs').mkdir(parents=True)
        self.fake_gno(inside)
        link = self.dir / 'head-link'; link.symlink_to(self.head)
        self.head = link
        r = self.setup('--prebuilt', 'gno', env={'GNOROOT': ''})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'export GNOROOT={inside.resolve()}', json.load(open(self.scratch / 'args.json'))['toolchain_env'])

    def test_a_prebuilt_gno_for_a_head_given_by_a_relative_path_is_pinned(self):
        (self.head / 'gnovm' / 'stdlibs').mkdir(parents=True)
        self.fake_gno(self.head.resolve())
        absolute, self.head = self.head, pathlib.Path(os.path.relpath(self.head, self.root))
        r = self.setup('--prebuilt', 'gno', env={'GNOROOT': ''})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'export GNOROOT={absolute.resolve()}', json.load(open(self.scratch / 'args.json'))['toolchain_env'])

    def test_a_prebuilt_gno_for_a_head_without_gno_source_keeps_its_pinned_build_root(self):
        # The round's own gno, built at a pinned revision in a worktree of its own, pinned by its resolved path.
        root = self.dir / 'gno-pinned'; (root / 'gnovm' / 'stdlibs').mkdir(parents=True)
        (self.dir / 'gno-link').symlink_to(root)
        self.fake_gno(self.dir / 'gno-link')
        r = self.setup('--prebuilt', 'gno', env={'GNOROOT': ''})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'export GNOROOT={root.resolve()}', json.load(open(self.scratch / 'args.json'))['toolchain_env'])

    def fake_test_check(self, code, candidates=(), writes=True):
        # A test-check that logs its arguments and the warm cache its sandbox reads, writes its candidates to the round's
        # candidates/tests.json unless writes is false, as a crash writes nothing, and exits code.
        tc = self.root / 'skills' / 'scripts' / 'test-check'; tc.unlink()
        write = f"printf '%s' '{json.dumps({'candidates': list(candidates)})}' > \"$3/candidates/tests.json\"\n" if writes else ''
        tc.write_text(f'#!/bin/sh\necho "$@" > {self.dir}/tc.args\necho "$SANDBOX_GOCACHE" > {self.dir}/tc.cache\n'
                      f'mkdir -p "$3/candidates"\n{write}echo \'its last line\'\nexit {code}\n')
        tc.chmod(0o755)

    def test_a_go_head_runs_test_check_under_the_sandbox_and_its_candidates_reach_the_judges(self):
        c = {'file': 'a.go', 'line': 4, 'angle': 'tests', 'band': 'Missing test', 'index': 8001, 'summary': 'uncovered'}
        self.fake_test_check(1, [c])
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('test_candidates', json.load(open(self.scratch / 'args.json')), 'no go.mod, no test-check')
        self.assertFalse((self.dir / 'tc.args').exists())
        (self.head / 'go.mod').write_text('module a\n\ngo 1.25.9\n')
        # A Go head runs no test without --coverage, the round's +coverage: test-check builds the warm cache alone.
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: test-check: no coverage run, the round names no +coverage', r.stdout)
        self.assertIn('--warm-only', (self.dir / 'tc.args').read_text())
        self.assertNotIn('test_candidates', json.load(open(self.scratch / 'args.json')))
        (self.dir / 'tc.args').unlink()
        r = self.setup('--coverage')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.load(open(self.scratch / 'args.json'))['test_candidates'], [c])
        self.assertIn(':: test-check: 1 candidate over the change\'s own tests go to the judges', r.stdout)
        self.assertIn(f'--sandbox {self.root}/skills/scripts/sandbox-run.sh', (self.dir / 'tc.args').read_text())
        self.assertNotIn('--warm-only', (self.dir / 'tc.args').read_text())
        self.fake_test_check(3)
        r = self.setup('--coverage')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: test-check ran nothing, exit 3: its last line', r.stdout)
        self.assertNotIn('test_candidates', json.load(open(self.scratch / 'args.json')))
        # A crash exits 1 and writes nothing, so the tests.json the runs above left is older than it.
        self.fake_test_check(1, writes=False)
        r = self.setup('--coverage')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(':: test-check ran nothing, exit 1 with no tests.json from this run: its last line', r.stdout)
        self.assertNotIn('test_candidates', json.load(open(self.scratch / 'args.json')))

    def test_each_head_names_the_author_launcher_and_only_go_pins_a_warm_cache(self):
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        args = json.loads((self.scratch / 'args.json').read_text())
        self.assertEqual(args['review_sandbox'], str(self.root / 'skills' / 'scripts' / 'review-sandbox'))
        self.assertIn(f'SANDBOX={self.root}/skills/scripts/sandbox-run.sh', args['toolchain_env'])
        self.assertNotIn('SANDBOX_GOCACHE', args['toolchain_env'])
        (self.head / 'go.mod').write_text('module a\n\ngo 1.25.9\n')
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        env = json.load(open(self.scratch / 'args.json'))['toolchain_env']
        # The workspace the sandbox finds, and the script beside setup's own file, followed through the workspace's link.
        self.assertIn(f'export WORKSPACE_ROOT={self.root} SANDBOX={self.root}/skills/scripts/sandbox-run.sh SANDBOX_BIN={self.scratch.resolve()}/bin', env)

    def test_a_go_head_s_warm_cache_is_built_by_test_check_and_named_to_every_sandbox_even_where_nothing_built_it(self):
        (self.head / 'go.mod').write_text('module a\n\ngo 1.25.9\n')
        self.fake_test_check(2)
        warm = self.root.resolve() / '.worktrees' / 'gocache-warm' / 'a'
        # With no +coverage test-check builds it alone; a build that fails is named, the launch goes on, and it exists
        # all the same.
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f'--warm {warm}', (self.dir / 'tc.args').read_text())
        self.assertIn('--warm-only', (self.dir / 'tc.args').read_text())
        self.assertIn('its last line\n:: warm: no Go cache built, test-check exit 2\n', r.stdout)
        self.assertTrue(warm.is_dir())
        r = self.setup('--coverage')
        self.assertEqual(r.returncode, 0, r.stderr)
        # The coverage run reads the warm cache the warm build left, and builds none of its own.
        self.assertNotIn('--warm', (self.dir / 'tc.args').read_text())
        self.assertEqual((self.dir / 'tc.cache').read_text(), f'{warm}\n')
        self.assertIn(f'SANDBOX_GOCACHE={warm}', json.load(open(self.scratch / 'args.json'))['toolchain_env'])
        # The fake built nothing, and sandbox-run refuses a SANDBOX_GOCACHE that does not exist.
        self.assertTrue(warm.is_dir())

    def test_the_warm_cache_is_one_per_go_module_and_kept_across_rounds(self):
        # A module line with quotes, a comment and a character no directory name should carry.
        (self.head / 'go.mod').write_text('module "example.com/x y/m" // the module\n\ngo 1.25.9\n')
        self.fake_test_check(0)
        warm = self.root.resolve() / '.worktrees' / 'gocache-warm' / 'example.com_x'
        # Built by a round four days ago, which the sweep takes unless this round marks it; beside it another module's
        # cache unmarked for 3.5 days, with a read-only directory only a chmod lets rm take, and one marked 2.5 days ago.
        warm.mkdir(parents=True); (warm / 'kept').write_text('an earlier round built this\n')
        stale, recent = warm.parent / 'stale', warm.parent / 'recent'
        self.addCleanup(subprocess.run, ['chmod', '-R', 'u+rwx', str(self.dir)])
        for c, days in ((warm, 4), (stale, 3.5), (recent, 2.5)):
            (c / 'ro').mkdir(parents=True); (c / 'ro' / 'zz').write_text('x'); (c / 'ro').chmod(0o500)
            os.utime(c, (time.time() - days * 86400,) * 2)
        for scratch in ('scratch', 'scratch2'):
            self.scratch = self.dir / scratch
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f'--warm {warm} --warm-only', (self.dir / 'tc.args').read_text())
        self.assertTrue((warm / 'kept').is_file(), 'a later round keeps what an earlier one built')
        self.assertLess(time.time() - warm.stat().st_mtime, 600, 'the round marks the cache it uses')
        self.assertFalse(stale.exists(), 'a module cache unmarked for three days is swept')
        self.assertTrue(recent.is_dir())
        self.assertEqual(list(warm.parent.glob('.trash.*')), [], 'what the sweep renamed is deleted')
        # Another module gets a cache of its own, and a name with a leading dot, which could climb out of the
        # directory or name one the sweep deletes, gets a fixed one.
        for name in ('..', '.trash.x'):
            (self.head / 'go.mod').write_text(f'module {name}\n\ngo 1.25.9\n')
            r = self.setup()
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f'--warm {warm.parent}/unnamed --warm-only', (self.dir / 'tc.args').read_text())

    def test_the_open_and_the_closed_pull_requests_are_read_at_once(self):
        b = self.dir / 'fakebin'; b.mkdir(); log = self.dir / 'gh.log'
        (b / 'gh').write_text(f'''#!/bin/sh
case "$*" in
  "pr view"*) echo "alice fix/x 1111111111111111111111111111111111111111 a title";;
  "pr list"*) echo "start $5" >> {log}; sleep 1; echo "end $5" >> {log}; echo '[]';;
esac
''')
        (b / 'gh').chmod(0o755)
        r = self.setup('--repo', 'o/r', '--target', '7', env={'PATH': f'{b}:{os.environ["PATH"]}'})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual([l.split()[0] for l in log.read_text().splitlines()], ['start', 'start', 'end', 'end'])

    def test_a_critical_round_folds_into_a_parent_only_where_its_claims_are_on_disk(self):
        rd = f'projects/demo/reviews/1-guard/1-{git(self.head, "rev-parse", "HEAD")[:8]}'
        crit = ('--preset', 'critical', '--topic', 'A never returns zero', '--round-dir', rd)
        r = self.setup(*crit)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('parent_round', json.load(open(self.scratch / 'args.json')))
        self.assertIn(':: critical: no claims.md under the round directory', r.stdout)
        self.assertTrue((self.root / rd).is_dir(), 'setup makes the round directory a finder writes into')
        (self.root / rd / 'claims.md').write_text('# Claims\n')
        r = self.setup(*crit)
        self.assertEqual(r.returncode, 0, r.stderr)
        args = json.load(open(self.scratch / 'args.json'))
        self.assertEqual((args['parent_round'], args['critical_pass']), (rd, 1))
        self.assertTrue((self.root / rd / 'critical-1').is_dir())
        # A second pass numbers itself after the first, never overwriting it.
        r = self.setup(*crit)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.load(open(self.scratch / 'args.json'))['critical_pass'], 2)
        self.assertTrue((self.root / rd / 'critical-2').is_dir())
        self.assertIn('recorded under critical-2/ inside it', r.stdout)

    def test_a_critical_round_with_no_bound_refuses_before_anything_is_written(self):
        r = self.setup('--preset', 'critical')
        self.assertEqual(r.returncode, 2)
        self.assertIn('--preset critical runs only the bounds it is given', r.stderr)
        self.assertFalse(self.scratch.exists())

    def test_suite_min_reaches_the_plan(self):
        r = self.setup('--preset', 'heavy', '--suite-min', '45')
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('45', r.stdout + r.stderr)

    def under_toolchain(self, code):
        """Runs python code in a shell opened with the toolchain_env setup wrote, as a stage's shell opens."""
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        env = json.load(open(self.scratch / 'args.json'))['toolchain_env']
        return subprocess.run(['bash', '-c', f'{env}; python3 -c "$0"', code], capture_output=True, text=True)

    def test_the_cap_lets_a_reservation_through(self):
        # WebAssembly memory and headless Chromium reserve address space they never write: RAM's worth, PROT_NONE.
        r = self.under_toolchain('import mmap, os; mmap.mmap(-1, os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"), flags=mmap.MAP_PRIVATE, prot=0); print("reserved")')
        self.assertIn('reserved', r.stdout, r.stderr[-300:])

    def test_the_cap_still_refuses_writable_memory_past_a_fifth(self):
        # RAM's worth of writable private memory, mapped and never touched, so an absent cap costs nothing to find.
        r = self.under_toolchain('import mmap, os\ntry: mmap.mmap(-1, os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"), flags=mmap.MAP_PRIVATE); print("mapped")\nexcept OSError: print("refused")')
        self.assertIn('refused', r.stdout, r.stderr[-300:])

    @unittest.skipUnless(shutil.which('node'), 'no node')
    def test_webassembly_instantiates_under_the_cap(self):
        r = self.setup()
        env = json.load(open(self.scratch / 'args.json'))['toolchain_env']
        js = 'WebAssembly.instantiate(new Uint8Array([0,97,115,109,1,0,0,0,5,3,1,0,1])).then(()=>console.log("wasm ok"),e=>console.log(e.message))'
        r = subprocess.run(['bash', '-c', f'{env}; node -e "$0"', js], capture_output=True, text=True)
        self.assertIn('wasm ok', r.stdout)

    def test_a_second_finder_on_another_provider_reads_trees_from_a_bare_repository_of_the_two_commits(self):
        (self.root / 'models.json').write_text(json.dumps({'profiles': {'second': {'model': 'other-large', 'harness': 'vibe'}},
                                                            'tasks': {'review_cross_family': {'try': ['second']}}}))
        r = self.setup('--second-judge')
        self.assertEqual(r.returncode, 0, r.stderr)
        a = json.load(open(self.scratch / 'args.json'))
        self.assertEqual(a['stages']['cross_family'], {'model': 'other-large', 'harness': 'vibe', 'roles': ['finder', 'judge']})
        self.assertEqual(a['head_worktree'], str(self.scratch / 'trees' / 'head'))
        self.assertEqual(git(a['head_worktree'], 'rev-list', '--all', '--count'), '2')
        self.assertEqual(git(a['base_worktree'], 'rev-parse', 'HEAD'), git(self.head, 'rev-parse', 'HEAD~1'))
        (self.root / 'models.json').write_text(json.dumps({'profiles': {'second': {'model': 'claude-x'}}, 'tasks': {'review_cross_family': {'try': ['second']}}}))
        self.setup('--second-judge')
        self.assertEqual(json.load(open(self.scratch / 'args.json'))['head_worktree'], str(self.head), 'a Claude second finder reads the trees as they are')

    def test_any_stage_off_claude_reads_trees_from_a_bare_repository(self):
        (self.root / 'models.json').write_text(json.dumps({'profiles': {'j': {'model': 'opencode/glm-5.3', 'harness': 'opencode'}},
                                                            'tasks': {'review_verifier': {'try': ['j']}}}))
        r = self.setup()
        self.assertEqual(r.returncode, 0, r.stderr)
        a = json.load(open(self.scratch / 'args.json'))
        self.assertEqual(a['stages']['verifier']['harness'], 'opencode')
        self.assertEqual(a['head_worktree'], str(self.scratch / 'trees' / 'head'))
        self.assertIn(':: trees: a stage runs off claude;', r.stdout)

    def test_configured_non_claude_model_prepares_restricted_trees_without_a_session_model(self):
        (self.root / 'models.json').write_text(json.dumps({
            'profiles': {'other': {'model': 'provider/model'}},
            'tasks': {'review_finder': {'try': ['other']}},
        }))
        result = self.setup('--plan-only')
        self.assertEqual(result.returncode, 0, result.stderr)
        args = json.loads((self.scratch / 'args.json').read_text())
        self.assertEqual(args['head_worktree'], str(self.scratch / 'trees' / 'head'))

    def own_forge(self, tip, author='me'):
        """A forge where the pull request's author is the given login, signed in as me, its base's tip at tip."""
        b = self.dir / 'fakebin'; b.mkdir(exist_ok=True)
        head = git(self.head, 'rev-parse', 'HEAD')
        (b / 'gh').write_text(f'''#!/bin/sh
case "$*" in
  "pr view"*) echo "{author} fix/x {head} {tip} a title";;
  "api user"*) echo me;;
  "api repos/"*) echo 0;;
  "pr list"*|"search prs"*) echo '[]';;
esac
''')
        (b / 'gh').chmod(0o755)
        return {'PATH': f'{b}:{os.environ["PATH"]}'}

    def own_round(self, n, *extra, tip=None, author='me', name=None, loop=True):
        """Setup over round n of the own-PR slug, a loop round unless loop is false, the round directory a passing run
        made removed again."""
        env = self.own_forge(tip or git(self.head, 'rev-parse', 'HEAD~1'), author)
        rd = self.root / 'projects' / 'demo' / 'reviews' / 'own' / (name or f'{n}-{git(self.head, "rev-parse", "HEAD")[:8]}')
        made = not rd.exists()
        r = self.setup('--repo', 'o/r', '--target', '7', '--round-dir', str(rd.relative_to(self.root)), *(['--loop'] if loop else []), *extra, env=env)
        if made: shutil.rmtree(rd, True)
        return r

    def earlier(self, k, loop=True):
        """An earlier round k in the own-PR slug, marked as the loop's unless loop is false."""
        d = self.root / 'projects' / 'demo' / 'reviews' / 'own' / f'{k}-abcdef{k}'; d.mkdir(parents=True)
        if loop: (d / 'loop').write_text('')
        return d

    def test_the_loop_s_first_round_behind_its_base_is_refused_and_a_later_one_says_so(self):
        moved = git(self.head, 'commit-tree', 'HEAD~1^{tree}', '-p', 'HEAD~1', '-m', 'the base moved')
        r = self.own_round(1, tip=moved)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('1 commit behind its base', r.stderr)
        r = self.own_round(1, tip='2' * 40)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('not in this clone: fetch it', r.stderr)
        r = self.own_round(1)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('own-PR loop: round 1 of at most 5', r.stdout)
        # A fix's own round, step 10 of Fix, carries no --loop: no count, no check, whatever its base.
        r = self.own_round(1, tip=moved, loop=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('own-PR loop', r.stdout)
        self.assertNotIn('behind its base', r.stdout)
        # Nor does it make the loop's first round a later one.
        self.earlier(1, loop=False)
        r = self.own_round(2, tip=moved)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('1 commit behind its base', r.stderr)
        # A later loop round on the last round's head, not the base, still measures the head against the tip.
        self.earlier(2)
        snap = self.dir / 'snapshot'; git(self.head, 'worktree', 'add', '-q', '--detach', str(snap), 'HEAD')
        (self.head / 'a.go').write_text('package a\n\nfunc A() int { return 3 }\n'); git(self.head, 'commit', '-qam', 'the fix')
        self.base = snap
        r = self.own_round(3, tip=moved)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('own-PR loop: round 2 of at most 5', r.stdout)
        self.assertIn('1 commit behind its base', r.stdout)

    def test_a_loop_round_marks_its_directory(self):
        rd = self.root / 'projects' / 'demo' / 'reviews' / 'own' / f'1-{git(self.head, "rev-parse", "HEAD")[:8]}'
        r = self.setup('--repo', 'o/r', '--target', '7', '--round-dir', str(rd.relative_to(self.root)), '--loop',
                       env=self.own_forge(git(self.head, 'rev-parse', 'HEAD~1')))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((rd / 'loop').is_file())

    def test_a_loop_round_past_the_cap_waits_for_the_user_s_word(self):
        slug = self.root / 'projects' / 'demo' / 'reviews' / 'own'
        for k in range(1, 6): self.earlier(k)
        r = self.own_round(6)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('round 6', r.stderr)
        self.assertIn('--past-cap', r.stderr)
        r = self.own_round(6, '--past-cap')
        self.assertEqual(r.returncode, 0, r.stderr)
        # A critical pass closing the fifth round is the sixth.
        (slug / '5-abcdef5' / 'claims.md').write_text('# Claims\n')
        r = self.own_round(5, '--preset', 'critical', '--topic', 'A never returns zero', name='5-abcdef5')
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('round 6', r.stderr)
        # A loop's critical pass inside a round counts as a round of its own.
        shutil.rmtree(slug / '5-abcdef5'); (slug / '4-abcdef4' / 'critical-1').mkdir(); (slug / '4-abcdef4' / 'critical-1' / 'loop').write_text('')
        r = self.own_round(5)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('round 6', r.stderr)
        # Rounds no --loop marked, a fix's own, count for nothing.
        for k in range(1, 5): (slug / f'{k}-abcdef{k}' / 'loop').unlink()
        r = self.own_round(5)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('own-PR loop: round 2 of at most 5', r.stdout)

    def test_the_cap_counts_the_change_s_loop_rounds_in_another_slug(self):
        # Four marked rounds filed under another slug, each draft linking the pull request, and one in this slug.
        other = self.root / 'projects' / 'demo' / 'reviews' / 'older'
        for k in range(1, 5):
            d = other / f'{k}-abcdef{k}'; d.mkdir(parents=True); (d / 'loop').write_text('')
            (d / 'comment_m.md').write_text('[PR](https://github.com/o/r/pull/7)\n')
        self.earlier(1)
        r = self.own_round(2)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('round 6', r.stderr)

    def test_a_loop_round_without_a_round_dir_is_refused(self):
        env = self.own_forge(git(self.head, 'rev-parse', 'HEAD~1'))
        r = self.setup('--repo', 'o/r', '--target', '7', '--loop', env=env)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('--round-dir', r.stderr)
        r = self.setup('--repo', 'o/r', '--target', '7', env=env)
        self.assertEqual(r.returncode, 0, r.stderr)

    def machinery(self, base_touches=False, consumer=False):
        """A skills head whose branch adds a line to scripts/workflows/run-local.mjs, or, with base_touches, a branch
        touching no script whose base worktree sits on a newer base that does; with consumer, a workspace whose
        scripts/review-setup.sh links into its skills/."""
        self.head = self.dir / 'head2'; self.head.mkdir()
        git(self.head, 'init', '-q')
        (self.head / 'scripts' / 'workflows').mkdir(parents=True)
        (self.head / 'scripts' / 'workflows' / 'run-local.mjs').write_text('// runner\n')
        (self.head / 'tools').mkdir(); (self.head / 'tools' / 'Cargo.toml').write_text('[package]\n')
        if consumer:
            (self.head / 'skills' / 'scripts').mkdir(parents=True); (self.head / 'skills' / 'scripts' / 'review-setup.sh').write_text('# setup\n')
            (self.head / 'scripts' / 'review-setup.sh').symlink_to('../skills/scripts/review-setup.sh')
        else: (self.head / 'scripts' / 'review-setup.sh').write_text('# setup\n')
        (self.head / 'a.go').write_text('package a\n'); git(self.head, 'add', '.'); git(self.head, 'commit', '-qm', 'base')
        start = git(self.head, 'rev-parse', 'HEAD')
        if base_touches:
            (self.head / 'scripts' / 'workflows' / 'run-local.mjs').write_text('// runner, newer\n'); git(self.head, 'commit', '-qam', 'newer base')
            newer = git(self.head, 'rev-parse', 'HEAD'); git(self.head, 'checkout', '-q', start)
            git(self.head, 'checkout', '-qb', 'branch')
            (self.head / 'a.go').write_text('package a\n\nfunc A() {}\n'); git(self.head, 'commit', '-qam', 'head')
            self.base = self.dir / 'base2'; git(self.head, 'worktree', 'add', '-q', str(self.base), newer)
        else:
            (self.head / 'scripts' / 'workflows' / 'run-local.mjs').write_text('// runner, changed\n'); git(self.head, 'commit', '-qam', 'head')
            self.base = self.dir / 'base2'; git(self.head, 'worktree', 'add', '-q', str(self.base), start)

    def test_a_change_to_the_review_scripts_runs_the_branch_s_own_copy(self):
        self.machinery()
        r = self.own_round(1, tip=git(self.head, 'rev-parse', 'HEAD~1'))
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn(f'{self.head}/scripts/review-setup.sh', r.stderr)
        # Someone else's pull request runs none of its own code, even under a forced --own-pr yes.
        r = self.own_round(1, '--own-pr', 'yes', tip=git(self.head, 'rev-parse', 'HEAD~1'), author='alice')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_later_round_reading_one_fix_still_runs_the_branch_s_own_copy(self):
        # The branch changed a script earlier; this round's base worktree is the last round's head, its fix touching a.go.
        self.machinery()
        start = git(self.head, 'rev-parse', 'HEAD~1')
        snap = self.dir / 'last-head'; git(self.head, 'worktree', 'add', '-q', '--detach', str(snap), 'HEAD')
        (self.head / 'a.go').write_text('package a\n\nfunc A() {}\n'); git(self.head, 'commit', '-qam', 'the fix')
        self.base = snap
        self.earlier(1)
        r = self.own_round(2, tip=start)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn('review machinery', r.stderr)

    def test_a_workspace_s_own_scripts_are_not_the_review_machinery(self):
        self.machinery(consumer=True)
        r = self.own_round(1, tip=git(self.head, 'rev-parse', 'HEAD~1'))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_newer_base_s_script_change_is_not_the_branch_s(self):
        self.machinery(base_touches=True)
        r = self.own_round(1, tip=git(self.head, 'rev-parse', 'HEAD~1'))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn('review machinery', r.stderr)


if __name__ == '__main__': unittest.main()
