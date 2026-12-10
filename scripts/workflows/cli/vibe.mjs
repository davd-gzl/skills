// run-local.mjs's vibe stages: each runs as Mistral's `vibe -p --auto-approve`, always under the sandbox, on the
// Mistral key vibe keeps in the keyring, read here and passed in as MISTRAL_API_KEY; --model is a vibe model such as
// mistral-large-4-0 and --variants its thinking levels, low,medium,high there. Each stage's export.json, its cost
// included, and its session journal land in <round dir>/vibe/.
//
// The sandbox shows the workspace as an empty directory holding only the scripts a stage runs, skills/, the
// toolchains, the round's prebuilt tools, the paths args names and the round's trees with their repositories, since a
// stage on another provider reads whatever it is shown. The private-names list is never among them, so a stage that
// checks a draft against it runs on claude-*.
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'

export const sandboxAlways = true

export default function vibe({ A, ROOT, ROUND, DIRS, OUT, under, inOut, home, say, bin }) {
  // The allow list vibe stages see: each tree's repository, writable and vanishing like the tree, so a stage's own
  // worktree or index write works; the paths args names under the workspace, read-only; and the tools a stage runs.
  const gitDir = d => { try { return path.resolve(d, execFileSync('git', ['-C', d, 'rev-parse', '--git-common-dir'], { encoding: 'utf8' }).trim()) } catch { return null } }
  // Only the head and base trees carry a repository; the blanked copy, the scratch and the round directory are plain
  // directories inside the workspace's own repository.
  const REPOS = [...new Set([A.head_worktree, A.base_worktree].filter(Boolean).map(d => gitDir(path.resolve(d))).filter(Boolean))]
  // A stage reads every object the repository holds, another private branch's or a merged fix's not yet public included,
  // so it holds the target's head and merge base alone: no remote, no ref past either, no object neither reaches.
  for (const r of REPOS) {
    const git = (...a) => execFileSync('git', ['--git-dir', r, ...a], { encoding: 'utf8', maxBuffer: 1 << 30, stdio: ['ignore', 'pipe', 'pipe'] })
    const count = (...a) => git(...a).split('\n').filter(Boolean).length
    let why
    try {
      why = !A.sha || !A.base_sha ? 'is shown with no sha and base_sha in args to check it against'
        : under(path.join(ROOT, '.git'), r) ? 'sits in the workspace repository'
        : git('remote').trim() ? `carries remotes (${git('remote').trim().split('\n').join(', ')})`
        : fs.existsSync(path.join(r, 'FETCH_HEAD')) ? 'keeps a FETCH_HEAD, naming where its commits came from'
        : fs.existsSync(path.join(r, 'logs')) ? 'keeps reflogs, naming where its commits came from'
        : git('rev-list', '--all', '--not', A.sha, A.base_sha).trim() ? 'has a ref past the head and the merge base'
        : count('cat-file', '--batch-all-objects', '--batch-check=%(objectname)') !== count('rev-list', '--objects', A.sha, A.base_sha)
          ? 'holds objects neither the head nor the merge base reaches' : ''
    } catch (e) { why = `cannot be read against ${A.sha} and ${A.base_sha}: ${String(e.stderr || e.message).trim().split('\n')[0]}` }
    if (why) {
      console.error(`run-local: ${r} ${why}; a vibe stage reads all of it. Build the trees from a bare repository of the round's own holding only the target's head and its merge base.`)
      process.exit(2)
    }
  }
  const TREES = [...new Set([...DIRS.filter(d => !inOut(d)), ...REPOS])]
  // The private-names list stays out: it names exactly what a stage must not learn.
  // Every file args names at any depth, the diffs included, relative to the workspace or not, and the rules
  // directory; never another directory, which would open whole. Paths relative to the target, the changed files, the
  // material and the risk table, are skipped: resolved here they would name the workspace's own file of that name.
  const TARGET_RELATIVE = new Set(['private_names', 'files', 'material', 'risk', 'file_lines'])
  const paths = (v, k) => typeof v === 'string' ? (v && !/\s/.test(v) && v.length < 1024 ? [[v, k]] : [])
    : Array.isArray(v) ? v.flatMap(x => paths(x, k)) : v && typeof v === 'object'
      ? Object.entries(v).filter(([kk]) => !TARGET_RELATIVE.has(kk)).flatMap(([kk, x]) => paths(x, kk)) : []
  const NAMED = [...new Set(paths(A).map(([v, k]) => [path.resolve(ROOT, v), k])
    .filter(([p, k]) => under(ROOT, p) && p !== ROOT && fs.existsSync(p) && (fs.statSync(p).isFile() || k === 'rules_dir')).map(([p]) => p))]
    .filter(p => !inOut(p) && !TREES.some(t => under(t, p)))
  // The scripts a stage runs, never the workspace's whole scripts/, whose own scripts may name private repositories: a
  // link there into skills/ shows as the file it points at, and skills/ itself, which holds them, is shown whole; the
  // toolchains the round's PATH names, never the others built beside them.
  const TOOLCHAINS = [...String(A.toolchain_env || '').matchAll(/[^\s:=]*\.worktrees\/toolchain\/[^/\s:]+/g)].map(m => path.resolve(ROOT, m[0]))
  const TOOLS = [...['round', 'prose-check.py', 'sandbox-run.sh', 'keyring-filter.py'].map(s => path.join(ROOT, 'scripts', s)),
    path.join(ROOT, 'skills'), ...TOOLCHAINS, path.join(path.dirname(path.resolve(A.scratch)), 'bin'),
    ...[...String(A.toolchain_env || '').matchAll(/\bGNOROOT=['"]?([^\s;'"]+)/g)].map(m => path.resolve(ROOT, m[1]))]
    // A GNOROOT inside a tree under review is shown with that tree, whose writes a read-only mount would refuse.
    .filter(p => fs.existsSync(p) && !inOut(p) && !TREES.some(t => under(t, p)))
  // The private-names list names exactly what a stage on another provider must not learn, so a vibe round whose list sits
  // in anything the sandbox shows stops before its first stage: a round directory setup left at its default puts the list
  // inside the directory the stages write. No stage checks a draft against the list: the master drafts, in the session.
  if (A.private_names) {
    const list = path.resolve(ROOT, A.private_names)
    const shown = [...OUT, ...TREES, ...TOOLS, ...NAMED].find(d => under(d, list))
    if (shown) { console.error(`run-local: the private-names list ${list} sits in ${shown}, which a vibe stage is shown; pass setup a --round-dir under the target's own directory.`); process.exit(2) }
  }
  // sandbox-run.sh keeps its build cache there, every tree's included: a nested run gets an empty one of its own.
  const SANDBOX_STATE = path.join(ROOT, '.worktrees/sandbox')
  // vibe keeps its key in the keyring, which the sandbox hides.
  if (!process.env.MISTRAL_API_KEY) {
    try {
      process.env.MISTRAL_API_KEY = execFileSync(path.join(path.dirname(bin), 'python3'),
        ['-I', '-c', 'import keyring; print(keyring.get_password("ai.mistral.vibe", "MISTRAL_API_KEY") or "")'], { encoding: 'utf8' }).trim()
    } catch { console.error('run-local: no keyring to read vibe\'s key from; set MISTRAL_API_KEY'); process.exit(2) }
  }
  // A vibe stage keeps its sessions in a home of its own in the scratch, which outlives the sandbox's, so a resume finds them.
  const vibeHome = label => { const d = path.join(path.resolve(A.scratch), `.vibe-home-${label.replace(/[^\w.-]/g, '_')}`); fs.mkdirSync(d, { recursive: true }); return d }
  let runs = 0
  return {
    env: label => ({ ...process.env, VIBE_HOME: vibeHome(label) }),
    // The whole view, the tool's environment and the Python it was built on last, uv's own where uv installed one: a
    // vibe on the system's Python, or one pip or pipx installed, has no uv directory, which the sandbox would refuse.
    box: () => ['--empty', ROOT, ...(fs.existsSync(SANDBOX_STATE) ? ['--empty', SANDBOX_STATE] : []), ...TREES.flatMap(d => ['--tmp', d]),
      ...OUT.flatMap(d => ['--rw', d]), ...[...TOOLS, ...NAMED].flatMap(p => ['--ro', p]),
      '--ro', path.dirname(path.dirname(bin)), ...(fs.existsSync(home('.local/share/uv/python')) ? ['--ro', home('.local/share/uv/python')] : []),
      '--env', 'MISTRAL_API_KEY', '--env', 'VIBE_HOME'],
    async call({ model, variant, label, body, run, stopped }) {
      let session = '', text = '', errors = [], cost, r
      say(`start ${label} on ${model}${variant ? ' at ' + variant : ''}`)
      // A 502 from Mistral, or a connection it drops, ends the call vibe is in and not the session it journals, so the
      // stage resumes that session after the wait Mistral's error glossary asks for, 30 s and then doubled, three times,
      // before it counts as died. The model and thinking level are the session's own on a resume.
      for (let tries = 0; ; tries++) {
        const out = path.join(ROUND, 'vibe', `${label}-${++runs}`)
        r = await run(['-p', ...(tries ? ['--resume', session] : ['--model', model, ...(variant ? ['--thinking', variant] : [])]),
          '--auto-approve', '--output', 'json', '--output-dir', out, ...DIRS.flatMap(d => ['--add-dir', d])],
          tries ? 'Your last call failed on a server error. Carry on from where you stopped and finish the task as first given, ending on the answer it asks for.' : body)
        errors = []
        let entries = []; try { entries = JSON.parse(r.out) } catch { errors.push(r.out.trim().slice(-300)) }
        const last = [...entries].reverse().find(e => e.role === 'assistant')
        text = last ? (last.content || []).map(c => c.text || '').join('') : ''
        let x = {}; try { x = JSON.parse(fs.readFileSync(path.join(out, 'export.json'), 'utf8')) } catch {}
        session = x.session_id || session
        if (typeof x.cost_usd === 'number') cost = (cost || 0) + x.cost_usd
        if (x.error) errors.push(JSON.stringify(x.error).slice(0, 300))
        if (r.code === 0 && !x.error) break
        if (!/raw_status_code': 5\d\d|Server disconnected/.test(JSON.stringify(x.error || '') + r.err) || !session || tries === 3) break
        say(`${label}: Mistral answered a server error; resuming ${session} in ${30 << tries} s`)
        await new Promise(res => setTimeout(res, 30000 << tries))
        if (stopped()) break
      }
      return { r, session, text, cost, errors }
    },
  }
}
