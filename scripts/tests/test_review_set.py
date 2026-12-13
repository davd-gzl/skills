#!/usr/bin/env python3
"""review-set.sh: the targets a review's words name, each launched alone through review-start.sh."""
import json, os, pathlib, shutil, stat, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / 'scripts' / 'review-set.sh'
# Answers the reads the script makes from the JSON in GH_PULLS and GH_REVIEWS, through the real jq filters.
FAKE_GH = """#!/usr/bin/env bash
jqf=${@: -1}
case "$*" in
  "api user --jq .login") echo me ;;
  "api --paginate repos/$GH_REPO/pulls?state=open&per_page=100 --jq "*) printf '%s' "$GH_PULLS" | jq -r "$jqf" ;;
  "api --paginate repos/$GH_REPO/pulls/"*"/reviews --jq "*)
    n=${3#repos/"$GH_REPO"/pulls/}; n=${n%/reviews}
    printf '%s' "$GH_REVIEWS" | jq -c --arg n "$n" '.[$n] // []' | jq -r "$jqf" ;;
  *) exit 9 ;;
esac
"""


def pull(n, login, assoc='MEMBER', draft=False, title='fix(x): y', kind='User', repo='o/r'):
    return {'number': n, 'user': {'login': login, 'type': kind}, 'draft': draft, 'author_association': assoc,
            'title': title, 'base': {'repo': {'full_name': repo}}}


class ReviewSet(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='review-set-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        (self.d / 'bin').mkdir()
        gh = self.d / 'bin' / 'gh'
        gh.write_text(FAKE_GH); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        self.ws = self.d / 'ws'
        (self.ws / 'projects' / 'p' / 'reviews').mkdir(parents=True)

    def round(self, slug, files):
        d = self.ws / 'projects' / 'p' / 'reviews' / slug
        for name, text in files.items():
            (d / name).parent.mkdir(parents=True, exist_ok=True)
            (d / name).write_text(text)

    def run_set(self, pulls, reviews=None, *args, repo='o/r'):
        env = dict(os.environ, PATH=f"{self.d / 'bin'}:{os.environ['PATH']}", WORKSPACE_ROOT=str(self.ws),
                   GH_PULLS=json.dumps(pulls), GH_REVIEWS=json.dumps(reviews or {}), GH_REPO=repo)
        r = subprocess.run([str(SCRIPT), repo, *args], capture_output=True, text=True, env=env)
        return r.returncode, r.stdout.split(), r.stderr

    def test_an_author_intent_resolves_to_their_unreviewed_pull_requests(self):
        # The state `/ws:review ai all pr of <author> in <repo> we didn't do` met: two of four reviewed.
        self.round('24-a', {'overview.md': '# t\nPR: [O/R#24](https://github.com/O/R/pull/24)\n'})
        self.round('22-b', {'1-abc/result.json': '{\n "target": "o/r#22"\n}\n'})
        self.round('9-c', {'1-abc/comment_m.md': '# Review: [#9](https://github.com/o/r/pull/9)\n'})
        pulls = [pull(24, 'author1'), pull(23, 'author1'), pull(22, 'author1'), pull(21, 'author1'), pull(9, 'author1'),
                 pull(8, 'author1'), pull(30, 'other')]
        rc, kept, err = self.run_set(pulls, {'8': [{'user': {'login': 'Me'}}]}, '--author', 'Author1')
        self.assertEqual((rc, kept), (0, ['o/r#23', 'o/r#21']))
        for n, why in ((24, 'a round'), (22, 'a round'), (9, 'a round'), (8, 'the user reviewed it on the forge')):
            self.assertIn(f'drop o/r#{n}: {why}', err)
        self.assertNotIn('#30', err, 'another author is not read')

    def test_all_drops_drafts_bots_wip_own_and_external_authors(self):
        pulls = [pull(1, 'a', draft=True), pull(2, 'dependabot[bot]', kind='Bot'), pull(3, 'a', title='[WIP] x'),
                 pull(4, 'me'), pull(5, 'ext', assoc='CONTRIBUTOR'), pull(6, 'a', title='wipe the cache'), pull(7, 'a')]
        rc, kept, err = self.run_set(pulls)
        self.assertEqual((rc, kept), (0, ['o/r#6', 'o/r#7']))
        for n, why in ((1, 'a draft'), (2, "a bot's"), (3, 'a WIP title'), (4, "the user's own"), (5, 'an external')):
            self.assertIn(f'drop o/r#{n}: {why}', err)
        rc, kept, _ = self.run_set(pulls, None, '--author', 'ext')
        self.assertEqual(kept, ['o/r#5'], 'an external contributor the user names is kept')

    def test_a_target_keeps_the_forge_spelling_and_every_pull_request_an_overview_names_counts(self):
        self.round('two-prs', {'overview.md': 'PR: [x/y#3](https://github.com/x/y/pull/3), [O/R#2](https://github.com/O/R/pull/2)\n'})
        rc, kept, err = self.run_set([pull(n, 'a', repo='O/R') for n in (1, 2)])
        self.assertEqual((rc, kept), (0, ['O/R#1']))
        self.assertIn('drop O/R#2: a round', err)

    def test_a_round_in_a_checkout_tree_at_any_depth_counts(self):
        nested = self.ws / 'projects' / 'q' / 'checkout' / 'reviews' / 'pr' / '1xxx' / '11-slug' / '1-abc'
        nested.mkdir(parents=True)
        (nested / 'comment_m.md').write_text('# PR [#11](https://github.com/o/r/pull/11): fix [#4](https://x/y/pull/4)\n')
        (nested / 'result.json').write_text('{"target": "o/r#12 and a stacked branch"}\n')
        rc, kept, err = self.run_set([pull(n, 'a') for n in (11, 12, 13)])
        self.assertEqual((rc, kept), (0, ['o/r#13']))
        self.assertIn('drop o/r#11: a round', err)
        self.assertIn('drop o/r#12: a round', err)

    def test_a_slug_directory_counts_whatever_it_holds_in_a_tree_of_the_repository(self):
        tree = self.ws / 'projects' / 'q' / 'checkout' / 'reviews'
        (tree / 'pr' / '1xxx' / '14-empty' / '1-abc1234').mkdir(parents=True)
        (tree / 'README.md').write_text('# Reviews\n\nReview rounds on [o/r](https://github.com/o/r).\n')
        other = self.ws / 'projects' / 'p' / 'reviews'
        (other / '15-x' / '1-abc1234').mkdir(parents=True)
        (other / '16-y').mkdir(parents=True)
        (other / '16-y' / 'notes.md').write_text('About o/r#16.\n')
        rc, kept, err = self.run_set([pull(n, 'a') for n in (14, 15, 16)])
        self.assertEqual((rc, kept), (0, ['o/r#15']), 'a slug in another tree naming nothing is no round of o/r')
        for n in (14, 16):
            self.assertIn(f'drop o/r#{n}: a round', err)

    def test_a_slug_naming_another_repositorys_pull_request_is_no_round_of_this_one(self):
        tree = self.ws / 'projects' / 'q' / 'checkout' / 'reviews'
        tree.mkdir(parents=True)
        (tree / 'README.md').write_text('# Reviews\n\nReview rounds on [o/r](https://github.com/o/r).\n')
        (tree / '18-w').mkdir()
        (tree / '18-w' / 'overview.md').write_text('PR: [x/y#18](https://github.com/x/y/pull/18)\n')
        (tree / '19-v').mkdir()
        (tree / '19-v' / 'overview.md').write_text('PR: [x/y#19](https://github.com/x/y/pull/19), redone in o/r#19\n')
        other = self.ws / 'projects' / 'p' / 'reviews' / '17-z'
        other.mkdir(parents=True)
        (other / 'overview.md').write_text('PR: [x/y#17](https://github.com/x/y/pull/17), see '
                                           'https://github.com/o/r/blob/main/a.go and o/r#170\n')
        (other.parent / '20-u').mkdir()
        (other.parent / '20-u' / 'notes.md').write_text('About xo/r#20.\n')
        (other.parent / '21-t').mkdir()
        (other.parent / '21-t' / 'notes.md').write_text('About https://github.com/o/r/pull/210.\n')
        rc, kept, err = self.run_set([pull(n, 'a') for n in (17, 18, 19, 20, 21)])
        self.assertEqual((rc, kept), (0, ['o/r#17', 'o/r#18', 'o/r#20', 'o/r#21']),
                         'a link to the repository, another repository ending in its name or a longer number names none')
        self.assertIn('drop o/r#19: a round', err)

    def test_a_dotted_repository_matches_its_own_name_alone(self):
        self.round('5-x', {'notes.md': 'About a.b/c.d#5.\n'})
        self.round('6-y', {'notes.md': 'About aXb/cXd#6.\n'})
        self.round('7-z', {'notes.md': 'See https://github.com/A.B/c.d/pull/7 here.\n'})
        self.round('8-w', {'notes.md': 'See https://github.com/aXb/cXd/pull/8 here.\n'})
        rc, kept, err = self.run_set([pull(n, 'a', repo='a.b/c.d') for n in (5, 6, 7, 8)], repo='a.b/c.d')
        self.assertEqual((rc, kept), (0, ['a.b/c.d#6', 'a.b/c.d#8']), 'a dot in the name matches a dot alone: ' + err)
        for n in (5, 7):
            self.assertIn(f'drop a.b/c.d#{n}: a round', err)

    def test_a_dotted_repository_owns_the_tree_of_its_own_checkout_alone(self):
        # aXb/cXd's checkout comes first in glob order; its empty slug is no round of a.b/c.d.
        for project, remote in (('a', 'aXb/cXd'), ('b', 'a.b/c.d')):
            co = self.ws / 'projects' / project / 'checkout'
            subprocess.run(['git', 'init', '-q', str(co)], check=True)
            subprocess.run(['git', '-C', str(co), 'remote', 'add', 'origin', f'https://github.com/{remote}.git'], check=True)
        (self.ws / 'projects' / 'a' / 'reviews' / '5-x').mkdir(parents=True)
        (self.ws / 'projects' / 'b' / 'reviews' / '6-y').mkdir(parents=True)
        rc, kept, err = self.run_set([pull(n, 'a', repo='a.b/c.d') for n in (5, 6)], repo='a.b/c.d')
        self.assertEqual((rc, kept), (0, ['a.b/c.d#5']), err)
        self.assertIn('drop a.b/c.d#6: a round', err)

    def test_a_pull_request_or_review_with_no_user_drops_nothing_else(self):
        rc, kept, err = self.run_set([{**pull(1, 'a'), 'user': None}, pull(2, 'a')], {'2': [{'user': None}]})
        self.assertEqual((rc, kept), (0, ['o/r#2']), err)
        self.assertIn('drop o/r#1: no author on the forge', err)

    def test_a_round_directory_with_a_suffix_is_no_slug(self):
        tree = self.ws / 'projects' / 'q' / 'checkout' / 'reviews'
        (tree / '40-slug' / '3-abc1234-rerun').mkdir(parents=True)
        (tree / '5' / '1-abc1234').mkdir(parents=True)
        (tree / 'some-branch' / '1-abc1234').mkdir(parents=True)
        (tree / 'some-branch' / '1-abc1234' / 'notes.md').write_text('x\n')
        (tree / '41-deadbeef-cache').mkdir()
        (tree / 'pr' / '4xxx' / '42-defaced-page' / '1-abc1234').mkdir(parents=True)
        (tree / 'README.md').write_text('# Reviews\n\nReview rounds on [o/r](https://github.com/o/r).\n')
        rc, kept, err = self.run_set([pull(n, 'a') for n in (1, 3, 40, 41, 42)])
        self.assertEqual((rc, kept), (0, ['o/r#1', 'o/r#3']), 'a slug whose title opens on a hex word stays one: ' + err)

    def test_a_usage_error_exits_2(self):
        for args in ([], ['o/r', '--author'], ['o/r', 'author1'], ['not a repo']):
            r = subprocess.run([str(SCRIPT), *args], capture_output=True, text=True,
                               env=dict(os.environ, WORKSPACE_ROOT=str(self.ws)))
            self.assertEqual(r.returncode, 2, args)


if __name__ == '__main__':
    unittest.main()
