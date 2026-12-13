#!/usr/bin/env python3
"""review-start.sh: the checkout a target's repository is fetched from."""
import json, os, pathlib, shutil, stat, subprocess, tempfile, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / 'scripts' / 'review-start.sh'
# Answers the login and the pull request read from GH_PULL through the real jq filter; any later read exits 9, which
# stops the run once the checkout has fetched.
FAKE_GH = """#!/usr/bin/env bash
jqf=${@: -1}
case "$*" in
  "api user --jq .login") echo me ;;
  "api repos/"*"/pulls/"*" --jq "*) printf '%s' "$GH_PULL" | jq -r "$jqf" ;;
  *) exit 9 ;;
esac
"""
GIT = ['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-c', 'init.defaultBranch=main']


class ReviewStart(unittest.TestCase):
    def setUp(self):
        self.d = pathlib.Path(tempfile.mkdtemp(prefix='review-start-test-')).resolve()
        self.addCleanup(shutil.rmtree, self.d, True)
        (self.d / 'bin').mkdir()
        gh = self.d / 'bin' / 'gh'
        gh.write_text(FAKE_GH); gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        self.ws = self.d / 'ws'
        self.ws.mkdir()

    def checkout(self, project, repo):
        """A checkout whose remote shows github.com/<repo> and fetches from a local source holding pull/5."""
        src = self.d / 'src' / project
        subprocess.run([*GIT, 'init', '-q', str(src)], check=True)
        subprocess.run([*GIT, '-C', str(src), 'commit', '-q', '--allow-empty', '-m', 'base'], check=True)
        subprocess.run([*GIT, '-C', str(src), 'commit', '-q', '--allow-empty', '-m', 'pr'], check=True)
        sha = subprocess.run(['git', '-C', str(src), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(['git', '-C', str(src), 'update-ref', 'refs/pull/5/head', sha], check=True)
        subprocess.run(['git', '-C', str(src), 'reset', '-q', '--hard', 'HEAD~1'], check=True)
        co = self.ws / 'projects' / project / 'checkout'
        subprocess.run([*GIT, 'init', '-q', str(co)], check=True)
        subprocess.run(['git', '-C', str(co), 'remote', 'add', 'origin', str(src)], check=True)
        subprocess.run(['git', '-C', str(co), 'remote', 'set-url', '--push', 'origin', f'https://github.com/{repo}.git'], check=True)
        return co, sha

    def run_start(self, target, pull):
        env = dict(os.environ, PATH=f"{self.d / 'bin'}:{os.environ['PATH']}", WORKSPACE_ROOT=str(self.ws),
                   GH_PULL=json.dumps(pull))
        return subprocess.run([str(SCRIPT), '--model', 'm', target], capture_output=True, text=True, env=env)

    @staticmethod
    def fetched(co):
        return subprocess.run(['git', '-C', str(co), 'rev-parse', '-q', '--verify', 'refs/remotes/origin/pr-5'],
                              capture_output=True, text=True).returncode == 0

    def test_a_dotted_repository_takes_its_own_checkout_alone(self):
        # aXb/cXd's checkout comes first in glob order; a dot in a.b/c.d matches a dot alone.
        other, _ = self.checkout('a', 'aXb/cXd')
        own, sha = self.checkout('b', 'a.b/c.d')
        r = self.run_start('a.b/c.d#5', {'author_association': 'MEMBER', 'user': {'login': 'x'}, 'base': {'ref': 'main'},
                                         'head': {'sha': sha}, 'title': 'fix(x): y'})
        self.assertEqual((self.fetched(other), self.fetched(own)), (False, True), r.stderr)


if __name__ == '__main__':
    unittest.main()
