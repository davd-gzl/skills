# NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
#
# Behaviour of scripts/skill-gate.py: the refusal of a command that publishes while its
# switch is off or that no switch covers, and the pre-commit refusals.
#
#   python3 -m unittest discover -s skills/scripts/tests

import importlib.util
import io
import json
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / 'skill-gate.py'
spec = importlib.util.spec_from_file_location('skill_gate', SCRIPT)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)

SKILLS = ['review', 'review-comment', 'writing-style', 'shortcuts', 'short-form', 'issue',
          'pr-body', 'change', 'authoring', 'git']


class GateCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        (self.root / 'skills').mkdir()
        for name in SKILLS:
            (self.root / 'skills' / f'{name}.md').write_text(f'# {name}\n')
        (self.root / 'projects' / 'meet').mkdir(parents=True)
        (self.root / 'projects' / 'meet' / 'AGENTS.md').write_text('# meet\n')
        (self.root / 'projects' / 'bare').mkdir(parents=True)
        (self.root / 'workspace.md').write_text('# workspace\n')
        os.environ['SKILL_GATE_ROOT'] = str(self.root)
        os.environ['CLAUDE_CODE_SESSION_ID'] = 'session-a'

    def tearDown(self):
        os.environ.pop('SKILL_GATE_ROOT', None)
        os.environ.pop('CLAUDE_CODE_SESSION_ID', None)
        self.tmp.cleanup()


class ClaudeHook(GateCase):
    def test_a_malformed_payload_warns_and_lets_it_through(self):
        err = io.StringIO()
        with redirect_stderr(err):
            rc = gate.main(['hook-claude'], stdin=io.StringIO('not json'))
        self.assertEqual(rc, 0)
        self.assertIn('skill-gate', err.getvalue())

    def run_hook(self, payload):
        err, out = io.StringIO(), io.StringIO()
        with redirect_stderr(err), redirect_stdout(out):
            rc = gate.main(['hook-claude'], stdin=io.StringIO(json.dumps(payload)), stdout=out)
        text = out.getvalue()
        return rc, json.loads(text)['hookSpecificOutput']['additionalContext'] if text else ''


    def test_other_tools_pass(self):
        rc, _ = self.run_hook({'tool_name': 'Read', 'tool_input': {'file_path': 'x'}})
        self.assertEqual(rc, 0)



# A stand-in with ws-grant's contract, used where no real ws-grant is at hand: `check <switch>` exits 0 when the
# switch file's last line for it says on, 3 otherwise.
STAND_IN = '''#!/usr/bin/env bash
file=${WS_GRANTS:-$HOME/.config/ws/grants}
[ "${1:-}" = check ] && [ $# -eq 2 ] || exit 2
[ -f "$file" ] || exit 3
awk -v s="$2" '$1 == s { v = $2 } END { exit (v == "on") ? 0 : 3 }' "$file"
'''


def real_ws_grant():
    """The real ws-grant: $WS_GRANT, else the one the enclosing workspace's workspace.json names, else None."""
    if os.environ.get('WS_GRANT'):
        return pathlib.Path(os.environ['WS_GRANT'])
    for d in pathlib.Path(__file__).resolve().parents:
        try:
            rel = json.loads((d / 'workspace.json').read_text()).get('publish_switch_command')
        except (OSError, ValueError, AttributeError):
            continue
        if rel and (d / rel).is_file():
            return d / rel
    return None


class Switches(GateCase):
    """A publish runs while the user's switch for it is on; one no switch covers is refused outright."""

    BIN = 'tools/switches/bin'

    def setUp(self):
        super().setUp()
        self.bin = self.root / self.BIN
        self.bin.mkdir(parents=True)
        grant = self.bin / 'ws-grant'
        real = real_ws_grant()
        if real:
            shutil.copy(real, grant)
        else:
            grant.write_text(STAND_IN)
        grant.chmod(0o755)
        for name in ('ws-push', 'ws-pr', 'ws-comment', 'ws-issue', 'ws-merge'):
            (self.bin / name).write_text('#!/bin/sh\nexit 0\n')
            (self.bin / name).chmod(0o755)
        self.grants = self.root / 'grants'
        self.enterContext(mock.patch.dict(os.environ, {'WS_GRANTS': str(self.grants)}))
        self.conf({})
        # GitHub, as the gate asks it whether a repository is private: me/private is, anything else is not.
        self.enterContext(mock.patch.object(gate, '_gh_api', lambda path, jq: (
            'true\n' if path == 'repos/me/private' else 'false\n') if jq == '.private' else None))

    def conf(self, extra):
        (self.root / 'workspace.json').write_text(json.dumps({'publish_switch_command': f'{self.BIN}/ws-grant', **extra}))

    def on(self, *switches):
        """The switch file with these switches on and every other off."""
        self.grants.write_text(''.join(f'{s} {"on" if s in switches else "off"}\n' for s in gate.SWITCHES))

    def all_on(self):
        self.on(*gate.SWITCHES)

    def hook(self, command, cwd=None, tool='Bash', tool_input=None):
        err = io.StringIO()
        payload = {'tool_name': tool, 'tool_input': tool_input or {'command': command}, 'cwd': cwd or str(self.root)}
        with redirect_stderr(err), redirect_stdout(io.StringIO()):
            rc = gate.main(['hook-claude'], stdin=io.StringIO(json.dumps(payload)), stdout=io.StringIO())
        return rc, err.getvalue()

    def rc(self, command, **kw):
        return self.hook(command, **kw)[0]

    def repo(self, url, name='r'):
        repo = self.root / name
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        subprocess.run(['git', '-C', str(repo), 'remote', 'add', 'origin', url], check=True)
        return str(repo)

    def assertRefused(self, command, says, **kw):
        rc, err = self.hook(command, **kw)
        self.assertEqual(rc, 2, command)
        self.assertIn(says, err, command)
        self.assertEqual(len(err.strip().splitlines()), 1, f'one line: {err!r}')


class SwitchRefusals(Switches):
    EACH = {'push': f'{Switches.BIN}/ws-push projects/app main', 'pr': 'gh pr create -R o/r -t x -b y',
            'comment': 'gh pr comment 5 -R o/r -b hi', 'issue': 'gh issue create -R o/r -t x -b y',
            'merge': 'gh pr merge 5 -R o/r --squash'}

    def test_each_switch_off_refuses_naming_it_and_on_allows(self):
        for switch, command in self.EACH.items():
            self.on()
            self.assertRefused(command, f'Refused: {switch} is off. The user turns it on with its button or '
                                        f'ws-grant {switch} on.')
            self.on(*(s for s in gate.SWITCHES if s != switch))
            self.assertRefused(command, f'{switch} is off', )
            self.on(switch)
            self.assertEqual(self.rc(command), 0, f'{command} with {switch} on')

    def test_a_command_needing_two_switches_needs_both(self):
        both = 'gh pr comment 5 -R o/r -b x && gh pr merge 5 -R o/r'
        self.on()
        self.assertRefused(both, 'comment and merge are off. The user turns them on with their buttons or '
                                 'ws-grant comment on, ws-grant merge on.')
        self.on('comment')
        self.assertRefused(both, 'Refused: merge is off.')
        self.on('merge')
        self.assertRefused(both, 'Refused: comment is off.')
        self.on('comment', 'merge')
        self.assertEqual(self.rc(both), 0)

    def test_a_missing_switch_command_reads_every_switch_as_off(self):
        self.all_on()
        command = self.EACH['comment']
        self.assertEqual(self.rc(command), 0)
        (self.root / 'workspace.json').write_text('{}')
        self.assertRefused(command, 'comment is off')
        self.conf({'publish_switch_command': 'tools/nowhere/ws-grant'})
        self.assertRefused(command, 'comment is off')
        (self.root / 'workspace.json').write_text('{not json')
        self.assertRefused(command, 'comment is off')
        self.grants.unlink()
        self.conf({})
        self.assertRefused(command, 'comment is off', )

    def test_a_forced_push_is_refused_with_push_on(self):
        self.all_on()
        mine = self.repo('https://github.com/me/private.git')
        self.assertEqual(self.rc(f'git -C {mine} push origin HEAD:main'), 0)
        for flags in ('--force origin HEAD:main', '--force-with-lease origin HEAD:main', 'origin +HEAD:main', '-f origin x',
                      '-uf origin x', '--mirror origin'):
            self.assertRefused(f'git -C {mine} push {flags}', 'a forced push, which Invariant 8')
        self.assertRefused('gh repo sync me/private --force', 'Invariant 8')

    def test_a_raw_push_to_a_public_repository_goes_through_ws_push(self):
        self.all_on()
        public = self.repo('https://github.com/me/public.git')
        rc, err = self.hook(f'git -C {public} push origin HEAD:main')
        self.assertEqual(rc, 2)
        self.assertIn(f'push through {os.path.realpath(self.bin / "ws-push")} <checkout> <branch>', err)
        self.assertEqual(self.rc(f'{self.BIN}/ws-push {public} main'), 0, 'through ws-push, by its path')
        self.assertEqual(self.rc(f'{self.bin}/ws-push {public} main', cwd='/'), 0, 'by its absolute path')
        self.assertEqual(self.rc(f'bash {self.BIN}/ws-push {public} main'), 0, 'run by a shell')
        (self.root / 'elsewhere').mkdir()
        shutil.copy(self.bin / 'ws-push', self.root / 'elsewhere' / 'ws-push')
        self.assertRefused(f'elsewhere/ws-push {public} main', 'a ws-push other than the workspace\'s own')
        self.assertEqual(self.rc(f'ws-push {public} main'), 0, 'a bare name runs the copy on PATH')
        self.on()
        self.assertRefused(f'{self.BIN}/ws-push {public} main', 'push is off')

    def test_a_raw_push_needs_the_repository_shown_private(self):
        self.all_on()
        mine = self.repo('https://github.com/me/private.git')
        self.assertEqual(self.rc(f'git -C {mine} push origin HEAD:main'), 0)
        with mock.patch.object(gate, '_gh_api', lambda path, jq: None):
            self.assertRefused(f'git -C {mine} push origin HEAD:main', 'does not show private')
        self.assertRefused(f'git -C {mine} push --recurse-submodules=on-demand origin main', 'cannot resolve')
        self.assertRefused('git --git-dir=/elsewhere/.git push origin HEAD', 'cannot resolve')
        self.on()
        self.assertRefused(f'git -C {mine} push origin HEAD:main', 'push is off')

    def test_a_branch_delete_is_refused_with_push_on(self):
        self.all_on()
        mine = self.repo('https://github.com/me/private.git')
        for flags in ('origin --delete old', 'origin :old', 'origin -d old', '--prune origin'):
            self.assertRefused(f'git -C {mine} push {flags}', 'a branch delete: no switch covers it')

    def test_the_agent_never_flips_a_switch(self):
        self.all_on()
        grant = f'{self.BIN}/ws-grant'
        for command in (f'{grant} push on', f'{grant} merge off', f'bash {grant} push on', f'env A=1 {grant} pr on',
                        f'echo push on | xargs {grant}', f'{grant} check push && {grant} merge on',
                        f'{grant} --json x', f'{grant} check nothing', f'S=push; {grant} $S on'):
            self.assertRefused(command, 'a command that sets a switch, which only the user does')
        for command in (grant, f'{grant} --json', f'{grant} check push', f'{self.bin}/ws-grant check merge'):
            self.assertEqual(self.rc(command), 0, command)
        self.on()
        self.assertEqual(self.rc(f'{grant} --json'), 0, 'reading the switches needs none of them')

    def test_nothing_writes_the_switch_file(self):
        self.all_on()
        g = str(self.grants)
        for command in ('echo push on > "$WS_GRANTS"', 'echo push on >> ${WS_GRANTS}', 'echo x > ~/.config/ws/grants',
                        f'echo merge on >{g}', f'printf "push on\\n" | tee {g}', f'printf x | tee -a {g} >/dev/null',
                        f'cp /tmp/x {g}', f'mv /tmp/x {g}', f'ln -sf /tmp/x {g}', f'sed -i s/off/on/ {g}',
                        f'sed -Ei s/off/on/ {g}', f'rm -f {g}', 'rm ~/.config/ws/grants',
                        f'python3 -c "open(\'{g}\', \'w\').write(\'push on\')"',
                        f"bash -c 'echo merge on > {g}'", f'cat > {g} <<EOF\npush on\nEOF',
                        f'cd {self.root} && echo push on > grants'):
            self.assertRefused(command, 'writes the switch file')
        for command in (f'cat {g}', f'grep push {g}', 'echo push on > /tmp/notes'):
            self.assertEqual(self.rc(command), 0, command)
        for tool, inp in (('Write', {'file_path': g, 'content': 'push on\n'}),
                          ('Edit', {'file_path': g, 'old_string': 'off', 'new_string': 'on'}),
                          ('NotebookEdit', {'notebook_path': g, 'new_source': 'x'})):
            rc, err = self.hook('', tool=tool, tool_input=inp)
            self.assertEqual(rc, 2, tool)
            self.assertIn('a write to the switch file', err)
        self.assertEqual(self.rc('', tool='Write', tool_input={'file_path': str(self.root / 'x.md'), 'content': 'x'}), 0)

    def test_a_publish_no_switch_covers_is_refused_with_every_switch_on(self):
        self.all_on()
        api = 'https://api.github.com/repos/o/r'
        for command in ('gh api -X POST repos/o/r/hooks -f name=web', 'gh api -X DELETE repos/o/r/git/refs/heads/x',
                        'gh api -X PUT repos/o/r/contents/a.md -f content=x -f message=m', 'gh api -X DELETE repos/o/r',
                        'gh api -X DELETE repos/o/r/labels/bug', 'gh api -X POST user/repos -f name=x',
                        "gh api graphql -f query='mutation { deleteRef(input: {}) { clientMutationId } }'",
                        "gh api graphql -f query='mutation { mergeBranch(input: {}) { clientMutationId } }'",
                        'gh api graphql -f query="$(cat q.graphql)"', 'gh api graphql -F query=@nowhere.graphql',
                        'gh api graphql -F "$K"=@q.graphql', 'gh api graphql $(cat args.txt)',
                        f'curl -X POST {api}/issues -d x', f'curl {api}/issues', f'http PATCH {api}/issues/5 state=closed',
                        'gh release create v1 -R o/r', 'gh release upload v1 f.tgz', 'gh gist create --public f.md',
                        'gh repo edit o/r --visibility public', 'gh repo create x', 'gh repo delete o/r --yes',
                        'gh repo sync me/fork', 'gh label create x -R o/r', 'gh issue delete 5 -R o/r --yes',
                        'gh issue transfer 5 o/x -R o/r', 'gh secret set X -R o/r', 'gh pr merge 5 -R o/r --admin',
                        'gh pr merge 5 -R o/r --delete-branch', 'gh pr merge 5 -R o/r -sd', 'gh pr close 5 -R o/r -d',
                        'gh pr update-branch 5 -R o/r'):
            self.assertRefused(command, 'no switch covers it')

    def test_an_ai_marker_is_refused_with_every_switch_on(self):
        self.all_on()
        for command in ('git commit -m "fix\n\nCo-Authored-By: Claude <noreply@anthropic.com>"',
                        'git commit --message="x\n\nCo-Authored-By: Claude"', 'git commit -m"Co-Authored-By: Copilot"',
                        'git commit -am "Co-Authored-By: a <noreply@anthropic.com>"',
                        'git commit -m x --trailer "Co-authored-by: dependabot[bot] <a@b>"',
                        'gh pr create -R o/r -t x -b "Generated with Claude Code"',
                        'git commit -m "$(cat <<\'EOF\'\nfix\n\nCo-Authored-By: Claude <noreply@anthropic.com>\nEOF\n)"'):
            self.assertRefused(command, 'Invariant 7')
        self.assertEqual(self.rc('git commit -m "fix\n\nCo-authored-by: Alex Doe <123+alexdoe@users.noreply.github.com>"'), 0)
        self.assertEqual(self.rc('./scripts/todo add "refuse Co-Authored-By: lines" && ./scripts/commit -m "TODO: a line" TODO.md'), 0)


class SwitchMapping(Switches):
    """Which switch each publish needs, as publish_needs reads it."""

    def needs(self, command, cwd=None):
        return gate.publish_needs(command, cwd or str(self.root))

    def test_gh_verbs(self):
        for command, needs in (
                ('gh pr create -R o/r -t x -b y', ['pr']), ('gh pr edit 5 -R o/r --title t --add-label l', ['pr']),
                ('gh pr edit 5 -R o/r --body x', ['pr']), ('gh pr ready 5 -R o/r', ['pr']), ('gh pr close 5 -R o/r', ['pr']),
                ('gh pr close 5 -R o/r -c bye', ['pr', 'comment']), ('gh pr reopen 5', ['pr']),
                ('gh pr comment 5 -b x', ['comment']), ('gh pr review 5 --approve', ['comment']),
                ('gh issue comment 5 -b x', ['comment']), ('gh pr merge 5 --squash --match-head-commit abc', ['merge']),
                ('gh pr merge 5 --auto', ['an auto-merge, which merges later with nobody watching']),
                ('gh pr merge 5 --disable-auto', ['merge']),
                ('gh pr new -t x -b y', ['pr']), ('gh pr revert 5', ['pr']), ('gh issue new -t x', ['issue']),
                ('gh project item-create 18 --owner o --title t', ['issue']),
                ('gh workflow run deploy.yml', ['gh workflow run']), ('gh alias set pc "pr comment"', ['gh alias set']),
                ('./scripts/sync-push.sh a.md', ['push']), ('./scripts/push app', ['push']), ('./scripts/todo add "x" b.md', ['issue']),
                ('./scripts/post-replies o/r 5 d', ['comment', 'pr']),
                ('gh issue create -t x -b y', ['issue']), ('gh issue edit 5 -b x', ['issue']),
                ('gh issue close 5 --reason "not planned"', ['issue']), ('gh issue close 5 -c x', ['issue', 'comment']),
                ('gh issue reopen 5', ['issue']), ('gh issue lock 5', ['issue']),
                ('gh -R o/r pr comment 5 -b x', ['comment']), ('gh --repo=o/r pr merge 5', ['merge'])):
            self.assertEqual(self.needs(command), needs, command)

    def test_api_writes(self):
        for command, needs in (
                ('gh api repos/o/r/issues/1/comments -f body=x', ['comment']),
                ('gh api -X POST repos/o/r/pulls/5/comments/9/replies -f body=x', ['comment']),
                ('gh api -X POST repos/o/r/pulls/5/reviews -f event=COMMENT', ['comment']),
                ('gh api -X PATCH repos/o/r/issues/comments/9 -f body=x', ['comment']),
                ('gh api -X PUT repos/o/r/pulls/5/merge', ['merge']),
                ('gh api -X PUT "repos/o/r/pulls/5/merge?merge_method=squash"', ['merge']),
                ('gh api -X POST repos/o/r/pulls -f title=x -f head=a -f base=b', ['pr']),
                ('gh api -X PATCH repos/o/r/pulls/5 -F body=@b.md', ['pr']),
                ('gh api -X PATCH repos/o/r/pulls/5 -f state=closed', ['pr']),
                ('gh api -X DELETE repos/o/r/pulls/5/requested_reviewers -f "reviewers[]=a"', ['pr']),
                ('gh api -X POST repos/o/r/issues -f title=x', ['issue']),
                ('gh api -X POST repos/{owner}/{repo}/issues -f title=x', ['issue']),
                ('gh api -X PATCH repos/o/r/issues/5 -f state=closed', ['pr', 'issue']),
                ('gh api -X DELETE repos/o/r/issues/5/labels/class:hardfork', ['pr', 'issue']),
                ('R=o/r; gh api -X POST repos/$R/issues/5/comments -f body=x', ['comment']),
                ("gh api graphql -f query='mutation { addComment(input: {}) { clientMutationId } }'", ['comment']),
                ("gh api graphql -f query='mutation($id:ID!,$b:String!){updatePullRequestReview(input:"
                 "{pullRequestReviewId:$id,body:$b}){pullRequestReview{state}}}' -f id=PRR_x -F b=@review.md", ['comment']),
                ('gh api graphql -f query="mutation { m: mergePullRequest(input: {}) { clientMutationId } }"', ['merge']),
                ("gh api graphql -f query='mutation { disablePullRequestAutoMerge(input: {}) { clientMutationId } "
                 "addComment(input: {body: \"}\"}) { clientMutationId } }'", ['merge', 'comment']),
                ("gh api graphql -f query='mutation { enablePullRequestAutoMerge(input: {}) { clientMutationId } }'",
                 ['the GraphQL mutation enablePullRequestAutoMerge'])):
            self.assertEqual(self.needs(command), needs, command)

    def test_a_graphql_query_read_from_a_file(self):
        (self.root / 'q.graphql').write_text('query { viewer { login } }')
        self.assertEqual(self.needs('gh api graphql -F query=@q.graphql'), [])
        (self.root / 'm.graphql').write_text('mutation { createIssue(input: {}) { issue { url } } }')
        self.assertEqual(self.needs('gh api graphql -F query=@m.graphql'), ['issue'])
        (self.root / 'm.json').write_text(json.dumps({'query': 'mutation { closeIssue(input: {}) { clientMutationId } }'}))
        self.assertEqual(self.needs('gh api graphql --input m.json'), ['issue'])

    def test_post_scripts(self):
        for command, needs in (
                ('./scripts/post-review.sh d.md', ['comment']), ('./scripts/post-review.sh d.md --as-ai', ['comment']),
                ('./scripts/post-replies o/r 5 d --no-rerequest', ['comment']), ('./scripts/renote o/r 5 --worktree w', ['comment']),
                ('python3 scripts/post-pr-review.py 5 d.md', ['comment']), ('bash scripts/post-review.sh d.md', ['comment']),
                ('./scripts/post d.md', ['comment', 'push']), ('./scripts/pr-body-apply b.md', ['pr']),
                ('./scripts/pr-body-apply --pull b.md', []), ('./scripts/post-fix.sh c --pr-only', ['pr']),
                ('./scripts/post-fix.sh c --issue-only', ['issue']), ('./scripts/post-fix.sh a b', ['pr', 'issue']),
                ('./scripts/post-fix.sh c --record-read', []), ('./scripts/post-review.sh d.md --dry-run', []),
                ('./scripts/renote o/r 5 --worktree w --dry-run', []), ('./scripts/post --help', []),
                ('./scripts/post-review.sh -h', []), ('./scripts/post-replies o/r 5 d --dry-run', []),
                (f'{self.BIN}/ws-pr c', ['pr']), (f'{self.BIN}/ws-comment o/r 5 d.md', ['comment']),
                (f'{self.BIN}/ws-issue d', ['issue']), (f'{self.BIN}/ws-merge o/r 5', ['merge']),
                (f'{self.BIN}/ws-push c main', ['push'])):
            self.assertEqual(self.needs(command), needs, command)


class SwitchReading(Switches):
    """What the gate reads as a publish, every switch off: a read passes, anything that may publish is refused."""

    def setUp(self):
        super().setUp()
        self.on()

    def test_reads_dry_runs_and_ordinary_work_pass(self):
        for command in ('gh pr view 5 -R o/r', 'gh api repos/o/r/pulls/5/comments --paginate',
                        "gh api graphql -f query='query{viewer{login}}'", './scripts/post-review.sh d.md --dry-run',
                        'git commit -m "quote gh pr comment | x"', 'git stash push -q -u -m wip',
                        'git stash push -m "a push note"', "cat > n.md <<'X'\ngh pr close 5 --comment x\nX",
                        'git push --dry-run origin HEAD:main', 'gh api --method=GET repos/o/r/pulls -f state=open',
                        "gh api graphql -f query='query{x}' --jq '.mutation'", 'echo "the merge-base looks off"',
                        'gh api markdown -f text=hi', 'gh api markdown/raw --input f.md', 'gh api /markdown -f text=hi',
                        'curl -X POST https://example.com/hook -d x', 'echo https://api.github.com/repos/o/r/issues',
                        'git log --grep curl https://api.github.com/repos/o/r',
                        'git commit -m "gate: (curl, wget) to api.github.com need a switch" x.py',
                        "rg -n '(curl|wget).*api.github.com' scripts/", 'grep -n "gh pr merge" notes.md',
                        "gh api graphql -f query='query($org: String!, $first: Int = 50) { organization(login: $org) "
                        "{ projectV2(number: 3) { fields(first: $first) { nodes { ... on ProjectV2Field { name } } } } } }'"):
            self.assertEqual(self.rc(command), 0, command)

    def test_a_gh_verbs_help_is_a_read(self):
        for command in ('gh pr merge --help', 'gh pr ready -h', 'gh -R o/r pr merge 5 --help', 'gh repo create --help',
                        'gh pr create -t title --help', 'gh pr merge --help 2>&1 | head -40'):
            self.assertEqual(self.rc(command), 0, command)
        # What the shell or gh turns into a write: a glob, a brace, a variable, a cancelled help flag, xargs.
        for command in ('touch -- -b && gh pr comment 5 [-]b --help', 'gh pr comment 5 ?-body --help',
                        'gh pr comment 5 {-b,} --help', 'gh pr merge 5 {--auto,} --help',
                        'X=\\-\\-body; gh pr comment 5 $X --help', 'X=\\-b; gh pr comment 5 "$X" --help',
                        'gh pr merge 5 --help --help=false', 'gh pr merge 5 -h --help=false',
                        'printf -- --body | xargs -I{} gh pr comment 5 {} --help',
                        "printf -- '-b x --help=false' | xargs gh pr comment 5 --help",
                        'gh pr merge 5', 'gh pr comment 5 --body -h', 'gh pr comment 5 -b --help',
                        'gh issue create -t --help -b x', 'gh pr merge 5 -- --help', 'gh pr merge 5 --squash --dry-run',
                        'gh pr comment 5 "$(printf -- --body)" --help', 'gh pr comment 5 $BODYFLAG --help'):
            self.assertEqual(self.rc(command), 2, command)

    def test_wrapped_and_flagged_publishes_are_seen(self):
        for command in ('gh -R o/r pr comment 5 -b x', 'env GH_REPO=o/r gh pr comment 5 -b x',
                        'GH_REPO=o/r gh pr comment 5 -b x', 'command gh pr comment 5 -b x', '/usr/bin/gh pr comment 5 -b x',
                        "bash -c 'gh pr comment 5 -b x'", 'for n in 1 2; do gh pr comment $n -b x; done',
                        'x=$(gh pr comment 5 -b x)', '(gh pr comment 5 -b x)', 'timeout 30 gh pr comment 5 -b x',
                        'nice -n 5 gh pr comment 5 -b x', 'sudo -u me gh pr comment 5 -b x', 'eval gh pr comment 5 -b x',
                        "fish -c 'gh pr comment 5 -b x'", "bash -lc 'gh pr comment 5 -b x'",
                        "bash -e -c 'gh pr comment 5 -b x'", "bash -o pipefail -c 'gh pr comment 5 -b x'",
                        'test -d .git; and gh pr comment 5 -b x'):
            self.assertRefused(command, 'comment is off')

    def test_a_script_file_or_heredoc_run_by_a_shell_is_read(self):
        self.on('push')
        other = self.repo('https://github.com/me/public.git')
        (self.root / 'p.sh').write_text(f'cd {other}\ngit push origin HEAD:x\n')
        self.assertEqual(self.rc(f'bash {self.root}/p.sh'), 2)
        self.assertEqual(self.rc(f"cat > {self.root}/q.sh <<'SH'\ncd {other}\ngit push origin HEAD:x\nSH\nbash {self.root}/q.sh"), 2)
        self.assertEqual(self.rc(f"bash <<'EOF'\ncd {other}\ngit push origin fix-x\nEOF"), 2)
        for command in (f'bash -euo pipefail {self.root}/p.sh', f'bash -O extglob {self.root}/p.sh',
                        f"bash -eo pipefail -c 'cd {other} && git push origin fix-x'"):
            self.assertEqual(self.rc(command), 2, command)
        (self.root / 'ok.sh').write_text('echo hello\n')
        self.assertEqual(self.rc(f'bash {self.root}/ok.sh'), 0)
        self.assertEqual(self.rc(f'bash -n {self.root}/p.sh'), 0, 'a syntax check runs nothing')
        (self.root / 'scripts').mkdir(exist_ok=True)
        (self.root / 'scripts' / 'verb.sh').write_text(f'cd {other}\ngit push origin HEAD:x\n')
        self.assertEqual(self.rc(f'bash {self.root}/scripts/verb.sh'), 0, "the workspace's own tooling is not read")
        py = f"python3 - <<'PY'\nimport os\nos.system('git push')\nPY\nbash -n {self.root}/p.sh"
        self.assertEqual(self.rc(py), 0, 'a python heredoc is not a shell script')
        (self.root / 'sub').mkdir()
        (self.root / 'sub' / 'p.sh').write_text(f'cd {other}\ngit push origin HEAD:x\n')
        self.assertEqual(self.rc(f'cd {self.root}/sub && bash ./p.sh', cwd='/'), 2, 'a relative script resolves')
        (self.root / 't.sh').write_text("echo ok\nexit 0\npost = read_post(readme)\ngh pr comment 5 -b x\n")
        self.assertEqual(self.rc(f'sh {self.root}/t.sh'), 0, 'text after exit is not shell')

    def test_an_unreadable_path_neither_hangs_nor_crashes(self):
        fifo = self.root / 'fifo'
        os.mkfifo(fifo)
        self.assertEqual(self.rc(f'bash {fifo}'), 0)
        self.assertIn(self.rc('bash /tmp/a\x00b.sh; git push origin x'), (0, 2))


class SwitchPushPlace(Switches):
    """Where a raw push lands, push on: a private repository passes, one the gate cannot place is refused."""

    def setUp(self):
        super().setUp()
        self.on('push')
        self.mine = self.repo('https://github.com/me/private.git')

    def test_a_directory_in_a_shell_variable_resolves(self):
        mine = self.mine
        for command in (f'G={mine}; git -C $G push origin main', f'R={self.root}; C=$R/r; git -C "$C" push -q origin main',
                        f'W={mine}; cd $W && git push origin main', f'git -C{mine} push origin main',
                        f'git -C {mine} push -o ci.skip origin main', f'cd {mine} && git push 2>&1 | tail -3',
                        f'cd {mine} && git push >/dev/null 2>&1', f'cd {mine} && git add a.config.ts && git push origin main',
                        f'cd {mine} && git push origin main && git config --get user.name',
                        f'cd {mine} && (cd /tmp && true); git push origin main'):
            self.assertEqual(self.rc(command), 0, command)

    def test_a_push_to_this_machine_publishes_nothing(self):
        self.on()
        bare = self.root / 'bare.git'
        subprocess.run(['git', 'init', '-q', '--bare', str(bare)], check=True)
        repo = self.repo(str(bare), name='local')
        self.assertEqual(self.rc(f'git -C {repo} push origin main'), 0)
        for command in ('S=$(mktemp -d); git init -q --bare $S/r.git; git clone -q $S/r.git $S/w; git -C $S/w push origin HEAD:main',
                        'S=$(mktemp -d); git init -q $S/w; git -C $S/w push origin main',
                        'git clone -q /tmp/src /tmp/dst-probe && git -C /tmp/dst-probe/sub push origin main',
                        'git init -q --bare /tmp/rp.git && git clone -q /tmp/rp.git /tmp/rp-w 2>/dev/null && git -C /tmp/rp-w push origin HEAD'):
            self.assertEqual(self.rc(command), 0, command)

    def test_every_way_to_point_a_push_elsewhere_is_refused(self):
        mine = self.mine
        other = self.repo('https://github.com/me/public.git', name='o2')
        (self.root / 'cdws.sh').write_text(f'cd {mine}\n')
        for command in ('git clone https://github.com/me/public y; cd y; git push origin HEAD:x',
                        'T=$(mktemp -d); cd $T; git init; git remote add origin https://github.com/me/public; git push origin HEAD',
                        'T=$(mktemp -d); git -C $T/../../etc push origin HEAD', 'git init x; git -C x/../elsewhere push origin HEAD',
                        'T=$(mktemp -d); git -C $T push --repo=https://github.com/me/public',
                        'git --git-dir=/elsewhere/.git push origin HEAD', 'GIT_DIR=/elsewhere/.git git push origin HEAD',
                        'T=$(mktemp -d); pushd $T; popd; git push origin HEAD', 'f(){ cd /elsewhere; }; cd /tmp; f; git push origin HEAD',
                        'git subtree push --prefix d origin main', f'cd {mine} && git submodule foreach git push origin main',
                        f'cd {mine} && git config remote.origin.url https://x && git push',
                        f'cd {other} && (cd {mine} && git status); git push origin main',
                        f'cd {other} && bash {self.root}/cdws.sh && git push origin fix-x',
                        'T=$(mktemp -d); D=$(ls -d nowhere); git -C "$D" push origin x',
                        'git init -q /tmp/x-probe && git -C "$(pwd)/nowhere" push origin x',
                        'git -C "$(pwd)/nowhere" push origin x; mktemp'):
            self.assertEqual(self.rc(command), 2, command)

    def test_a_push_in_a_gate_parse_failure_is_refused(self):
        with mock.patch.object(gate, 'publish_needs', side_effect=RuntimeError('x')):
            self.assertRefused(f'git -C {self.mine} push origin main', 'could not read this command')
            self.assertEqual(self.rc('ls'), 0)


class PreCommitRefusals(GateCase):
    def _repo(self):
        repo = self.root
        subprocess.run(['git', 'init', '-q', str(repo)], check=True)
        return repo

    def test_a_workflow_script_with_a_bare_backtick_is_refused(self):
        if shutil.which('node') is None:
            self.skipTest('node absent')
        repo = self._repo()
        script = repo / 'scripts/workflows/x.js'
        script.parent.mkdir(parents=True)
        script.write_text('export const meta = { name: "x" }\nconst p = `a ` b`\nreturn p\n')
        subprocess.run(['git', '-C', str(repo), 'add', 'scripts/workflows/x.js'], check=True)
        err = io.StringIO()
        with redirect_stderr(err):
            rc = gate.main(['pre-commit'], cwd=str(repo))
        self.assertEqual(rc, 1)
        self.assertIn('scripts/workflows/x.js does not parse as a workflow script', err.getvalue())
        script.write_text('export const meta = { name: "x" }\nconst p = `a \\` b`\nreturn p\n')
        subprocess.run(['git', '-C', str(repo), 'add', 'scripts/workflows/x.js'], check=True)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(['pre-commit'], cwd=str(repo)), 0, 'a top-level return parses once wrapped')

    def test_a_gitlink_no_remote_holds_is_refused(self):
        repo = self._repo()
        sub = repo / 'sub'
        subprocess.run(['git', 'init', '-q', str(sub)], check=True)
        (sub / 'f').write_text('x')
        env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@x', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@x'}
        subprocess.run(['git', '-C', str(sub), 'add', 'f'], check=True)
        subprocess.run(['git', '-C', str(sub), 'commit', '-qm', 'one'], check=True, env=env)
        sha = subprocess.run(['git', '-C', str(sub), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(['git', '-C', str(repo), 'update-index', '--add', '--cacheinfo', f'160000,{sha},sub'], check=True)
        err = io.StringIO()
        with redirect_stderr(err):
            rc = gate.main(['pre-commit'], cwd=str(repo))
        self.assertEqual(rc, 1)
        self.assertIn('sub points at', err.getvalue())
        self.assertIn('push the submodule first', err.getvalue())
        subprocess.run(['git', '-C', str(sub), 'update-ref', 'refs/remotes/origin/main', sha], check=True)
        with redirect_stderr(io.StringIO()):
            self.assertEqual(gate.main(['pre-commit'], cwd=str(repo)), 0, 'held by a remote branch, the pointer passes')

    def test_a_gitlink_the_remote_holds_passes_once_stale_refs_are_fetched(self):
        repo = self._repo()
        env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@x', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@x'}
        origin = self.root / 'origin'
        subprocess.run(['git', 'init', '-q', '-b', 'main', str(origin)], check=True)
        subprocess.run(['git', '-C', str(origin), 'commit', '-q', '--allow-empty', '-m', 'one'], check=True, env=env)
        sub = repo / 'sub'
        subprocess.run(['git', 'clone', '-q', str(origin), str(sub)], check=True)
        # the remote moves after the clone: the submodule's refs do not know the new commit yet
        subprocess.run(['git', '-C', str(origin), 'commit', '-q', '--allow-empty', '-m', 'two'], check=True, env=env)
        sha = subprocess.run(['git', '-C', str(origin), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(['git', '-C', str(repo), 'update-index', '--add', '--cacheinfo', f'160000,{sha},sub'], check=True)
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(gate.main(['pre-commit'], cwd=str(repo)), 0, err.getvalue())

    def test_a_held_gitlink_passes_from_a_linked_worktree(self):
        repo = self._repo()
        env = {**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@x', 'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@x'}
        subprocess.run(['git', '-C', str(repo), 'commit', '-q', '-n', '--allow-empty', '-m', 'base'], check=True, env=env)
        wt = self.root / 'wt'
        subprocess.run(['git', '-C', str(repo), 'worktree', 'add', '-q', '--detach', str(wt)], check=True)
        sub = wt / 'sub'
        subprocess.run(['git', 'init', '-q', str(sub)], check=True)
        subprocess.run(['git', '-C', str(sub), 'commit', '-q', '--allow-empty', '-m', 'one'], check=True, env=env)
        sha = subprocess.run(['git', '-C', str(sub), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(['git', '-C', str(sub), 'update-ref', 'refs/remotes/origin/main', sha], check=True)
        subprocess.run(['git', '-C', str(wt), 'update-index', '--add', '--cacheinfo', f'160000,{sha},sub'], check=True)
        # What git hands a pre-commit hook in a linked worktree: an absolute GIT_DIR and index.
        hook_env = {'GIT_DIR': str(repo / '.git' / 'worktrees' / 'wt'),
                    'GIT_INDEX_FILE': str(repo / '.git' / 'worktrees' / 'wt' / 'index')}
        err = io.StringIO()
        with mock.patch.dict(os.environ, hook_env), redirect_stderr(err):
            rc = gate.main(['pre-commit'], cwd=str(wt))
        self.assertEqual(rc, 0, err.getvalue())


class HookCase(GateCase):
    def setUp(self):
        super().setUp()
        (self.root / 'skills' / 'writing-style.md').write_text('# Writing style\n\n## The rules\n\n- rule\n')
        (self.root / 'skills' / 'short-form.md').write_text('# Short form\n\nClipped, every reply.\n')
        (self.root / 'scripts').mkdir()
        self.sync = self.root / 'scripts' / 'sync.sh'
        self.sync.write_text('#!/bin/sh\necho synced here\n')
        self.sync.chmod(0o755)
        (self.root / 'projects' / 'gno').mkdir()
        (self.root / 'projects' / 'gno' / 'AGENTS.md').write_text('# gno delta\n')
        (self.root / 'projects' / 'gno-other').mkdir()
        (self.root / 'projects' / 'gno-other' / 'AGENTS.md').write_text('# gno-other delta\n')
        (self.root / '.gitmodules').write_text(
            '[submodule "projects/meet/checkout"]\n\tpath = projects/meet/checkout\n'
            '\turl = https://github.com/suitenumerique/meet.git\n')

    def run_hook(self, op, payload):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = gate.main([op], stdin=io.StringIO(payload), stdout=out)
        text = out.getvalue()
        return rc, json.loads(text)['hookSpecificOutput']['additionalContext'] if text else ''


if __name__ == '__main__':
    unittest.main()


class IdentityRefusal(unittest.TestCase):
    def run_hook(self, command):
        out = io.StringIO()
        payload = {'tool_name': 'Bash', 'tool_input': {'command': command}}
        return gate.main(['hook-claude'], stdin=io.StringIO(json.dumps(payload)), stdout=out)

    def test_a_hand_set_identity_is_refused(self):
        self.assertEqual(self.run_hook('git -c user.name=x commit -m hi'), 2)
        self.assertEqual(self.run_hook('git commit -m hi --author="x <x@y>"'), 2)

    def test_a_message_quoting_the_words_passes(self):
        self.assertEqual(self.run_hook('./scripts/commit -m "gate: a commit that sets user.name or --author is refused" a.md'), 0)


