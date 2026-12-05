"""cross-family-pass: the trees another provider reads hold the head and the merge base alone and sit outside what a
stage writes, and the args it writes put the pass in the next critical-<n>/ with the judge on the session's model."""
import contextlib, importlib.util, io, json, pathlib, shutil, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
_s = importlib.util.spec_from_file_location('cross_family_pass', ROOT / 'scripts' / 'workflows' / 'cross-family-pass.py')
xfp = importlib.util.module_from_spec(_s); _s.loader.exec_module(xfp)
XF = {'model': 'm-large', 'harness': 'vibe', 'variants': 'low,high'}


def git(*a):
    return subprocess.run(['git', *a], check=True, capture_output=True, text=True).stdout.strip()


class Pass(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.src = src = self.tmp / 'src'
        git('init', '-q', str(src))
        for name in ('root', 'base', 'head', 'other'):
            if name == 'other':
                git('-C', str(src), 'checkout', '-q', '-b', 'other', self.base)
            (src / f'{name}.txt').write_text(name)
            git('-C', str(src), 'add', '.')
            git('-C', str(src), '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-q', '-m', name)
            setattr(self, name, git('-C', str(src), 'rev-parse', 'HEAD'))
        git('-C', str(src), 'remote', 'add', 'origin', 'https://example.invalid/x.git')
        self.parent = self.tmp / 'round'
        (self.parent / 'critical-1').mkdir(parents=True)
        (self.parent / 'critical-1' / 'claims.md').write_text('')
        (self.parent / 'claims.md').write_text('')
        # review-setup.sh's layout: args.json and prior.json in its scratch, the stages' scratch under it.
        self.setup = self.tmp / 'setup'
        (self.setup / 'work').mkdir(parents=True)
        (self.setup / 'prior.json').write_text(json.dumps({'a.go:1': [{'round': '1', 'check': 'go test'}]}))
        self.args = self.setup / 'args.json'
        self.write_args(src)
        xfp.CONFIG = str(self.tmp / 'cfg.json')
        xfp.ROOT = str(self.tmp); xfp.MODELS = str(self.tmp / 'models.json')
        pathlib.Path(xfp.CONFIG).write_text(json.dumps({'presets': {'_doc': '', 'quick': {}, 'standard': {}, 'deep': {}, 'critical': {}}}))
        self.config(XF)

    def write_args(self, tree, **over):
        A = {'preset': 'critical', 'parent_round': str(self.parent), 'topics': ['b1'],
             'topic_groups': [{'group': 'g', 'topics': ['b1']}], 'scratch': str(self.setup / 'work'),
             'head_worktree': str(tree), 'base_worktree': str(tree), 'sha': self.head, 'base_sha': self.base,
             'round_dir': str(self.parent), 'stages': {}}
        A.update(over)
        self.args.write_text(json.dumps({k: v for k, v in A.items() if v is not None}))

    def config(self, xf):
        """models.json with xf's model as the task's one profile, variants a list as the file keeps them, and its
        after on the task; an empty xf writes no task."""
        prof = {k: (v.split(',') if k == 'variants' else v) for k, v in xf.items() if k != 'after'}
        task = {**({'try': ['x']} if prof else {}), **({'after': xf['after']} if 'after' in xf else {})}
        pathlib.Path(xfp.MODELS).write_text(json.dumps({'profiles': {'x': prof} if prof else {},
                                                        'tasks': {'review_cross_family': task} if xf else {}}))

    def prepare(self, n=2):
        return json.loads(pathlib.Path(xfp.prepare(str(self.args), json.loads(self.args.read_text()), 'claude-x', XF, n)).read_text())

    def main(self, *extra, word='standard'):
        return xfp.main([str(self.args), '--judge-model', 'claude-x', '--word', word, *extra])

    def test_the_args_put_the_pass_in_its_own_directory_with_the_judge_on_the_session_model(self):
        A = self.prepare()
        self.assertEqual((A['critical_pass'], A['round_dir']), (2, str(self.parent / 'critical-2')))
        self.assertEqual((A['stages']['verifier']['model'], A['model']), ('claude-x', 'm-large'))
        self.assertIn('a.go:1', A['prior_checks'])

    def test_the_trees_sit_outside_what_a_stage_writes(self):
        A = self.prepare()
        for tree in (A['head_worktree'], A['base_worktree']):
            self.assertTrue(tree.startswith(str(self.setup / 'xf-2')))
            self.assertFalse(tree.startswith(A['scratch']) or tree.startswith(str(self.parent)))

    def test_the_repository_holds_the_head_and_base_alone(self):
        self.prepare()
        repo = str(self.setup / 'xf-2' / 'repo.git')
        self.assertEqual(git('--git-dir', repo, 'remote'), '')
        self.assertFalse((self.setup / 'xf-2' / 'repo.git' / 'FETCH_HEAD').exists())
        self.assertEqual(git('--git-dir', repo, 'rev-list', '--all', '--not', self.head, self.base), '')
        held = git('--git-dir', repo, 'cat-file', '--batch-all-objects', '--batch-check=%(objectname)').split()
        reached = git('--git-dir', repo, 'rev-list', '--objects', self.head, self.base).split('\n')
        self.assertEqual(len(held), len(reached))
        self.assertEqual(git('-C', str(self.setup / 'xf-2' / 'base'), 'rev-parse', 'HEAD'), self.base)
        # One pack, no loose object: every object as a file of its own costs a large head seconds and its size again.
        count = dict(l.split(': ') for l in git('--git-dir', repo, 'count-objects', '-v').splitlines())
        self.assertEqual((count['count'], count['packs']), ('0', '1'))

    def test_a_shallow_source_still_walks(self):
        clone = self.tmp / 'shallow'
        git('clone', '-q', '--depth', '2', f'file://{self.src}', str(clone))
        self.head = self.base = git('-C', str(clone), 'rev-parse', 'HEAD')
        self.write_args(clone, sha=self.head, base_sha=self.base)
        self.prepare()
        repo = str(self.setup / 'xf-2' / 'repo.git')
        self.assertTrue(git('--git-dir', repo, 'rev-list', '--objects', self.head))

    def test_a_dry_run_writes_nothing(self):
        self.assertEqual(self.main('--dry-run'), 0)
        self.assertEqual(sorted(p.name for p in self.setup.iterdir()), ['args.json', 'prior.json', 'work'])

    def test_a_stopped_run_with_no_claims_is_taken_over(self):
        (self.parent / 'critical-2').mkdir()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(self.main('--dry-run'), 0)
        self.assertTrue(out.getvalue().startswith('critical-2: '))

    def test_refusals_run_nothing(self):
        for setup in (lambda: self.config({}), lambda: self.write_args(self.src, parent_round=None)):
            with self.subTest(setup=setup):
                self.write_args(self.src); self.config(XF); setup()
                self.assertEqual(self.main(), 2)
                self.assertFalse((self.setup / 'xf-2').exists())

    def test_a_round_with_neither_bounds_nor_hot_groups_gets_no_pass(self):
        self.write_args(self.src, preset='standard', topic_groups=None, parent_round=None)
        self.assertEqual(self.main(), 0)
        self.assertEqual(self.main('--groups', str(self.groups_file({'groups': []}))), 0)
        self.assertFalse(any(self.setup.glob('xf-*')))

    def groups_file(self, obj):
        p = self.setup / 'cross-family.json'; p.write_text(json.dumps(obj)); return p

    HOT = {'groups': [{'group': 'all', 'angles': ['lines', 'reach'], 'files': ['a.go'], 'hot': ['a.go'], 'diff_file_blank': '/s/b1-blank.md'}], 'bounds': False}

    def test_hot_groups_rerun_as_code_finders_closing_the_round(self):
        # A standard round, no bounds: the pass closes its round directory under critical-<n>/.
        self.write_args(self.src, preset='standard', topic_groups=None, parent_round=None)
        self.assertEqual(self.main('--dry-run', '--groups', str(self.groups_file(self.HOT))), 0)
        A = json.loads(self.args.read_text())
        out = json.loads(pathlib.Path(xfp.prepare(str(self.args), A, 'claude-x', XF, 2, str(self.parent), self.HOT['groups'])).read_text())
        self.assertEqual(out['cross_groups'], self.HOT['groups'])
        self.assertEqual((out['parent_round'], out['round_dir'], out['planner']), (str(self.parent), str(self.parent / 'critical-2'), {}))
        self.assertEqual(out['stages']['verifier']['model'], 'claude-x', 'the judge stays on the session model')

    def test_a_groups_file_of_another_shape_refuses(self):
        self.assertEqual(self.main('--groups', str(self.groups_file({'groups': [{'group': 'all'}]}))), 2)

    def test_the_judge_must_be_a_claude_model_and_given(self):
        self.assertEqual(xfp.main([str(self.args), '--judge-model', 'opus', '--word', 'deep']), 2)
        self.assertEqual(xfp.main([str(self.args), '--word', 'deep', '--judge-model']), 2)

    def test_the_word_must_be_given(self):
        self.assertEqual(xfp.main([str(self.args), '--judge-model', 'claude-x']), 2)

    def test_every_word_runs_with_after_absent(self):
        for word in ('quick', 'standard', 'deep', 'critical', 'fix'):
            with self.subTest(word=word):
                self.assertEqual(self.main('--dry-run', word=word), 0)

    def test_a_word_after_leaves_out_runs_nothing_even_with_no_model(self):
        for xf in ({**XF, 'after': ['deep']}, {'after': []}):
            with self.subTest(xf=xf):
                self.config(xf)
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    self.assertEqual(self.main(), 0)
                self.assertIn('leaves out standard', out.getvalue())
                self.assertFalse((self.setup / 'xf-2').exists())

    def test_a_listed_word_runs(self):
        self.config({**XF, 'after': ['deep', 'fix']})
        self.assertEqual(self.main('--dry-run', word='fix'), 0)

    def test_a_misspelt_word_refuses(self):
        self.assertEqual(self.main('--dry-run', word='depp'), 2)
        self.config({**XF, 'after': ['depp']})
        self.assertEqual(self.main('--dry-run', word='deep'), 2)

    def test_an_after_that_is_not_a_list_refuses(self):
        for after in (None, 'deep'):
            with self.subTest(after=after):
                self.config({**XF, 'after': after})
                self.assertEqual(self.main('--dry-run', word='deep'), 2)

    def test_an_unavailable_profile_refuses_and_the_command_takes_the_task_profile(self):
        self.config({**XF, 'available': False})
        self.assertEqual(self.main('--dry-run'), 2)
        self.config(XF)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(self.main('--dry-run'), 0)
        self.assertTrue(out.getvalue().rstrip().endswith('--harness vibe --model m-large --variants low,high'))

    def test_an_earlier_runs_trees_are_never_reused(self):
        (self.setup / 'xf-2').mkdir()
        self.assertEqual(self.main(), 2)


if __name__ == '__main__':
    unittest.main()
