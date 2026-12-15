// What a sandboxed stage on another provider's model is shown, a vibe stage's and a sandboxed opencode stage's: the
// workspace as an empty directory holding only the scripts a stage runs, skills/, the toolchains, the round's prebuilt
// tools, the paths args names and the round's trees with their repositories, since a stage on another provider reads
// whatever it is shown. The caller checks private names on the host. These checks stop an invalid view before the
// first stage.
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// The private-names list stays out, under any key: it names exactly what a stage must not learn.
// Every file args names at any depth, relative to the workspace or not, under the workspace or in setup's scratch,
// the directory above args.scratch that holds the diffs, the slice pack and the risk table; and the rules and the
// diffs directories, never another directory, which would open whole. Paths relative to the target, the changed
// files, the material and the risk table, are skipped: resolved here they would name the workspace's own file of that
// name. What `shown` holds already is left out.
const TARGET_RELATIVE = new Set(['private_names', 'files', 'material', 'risk', 'file_lines', 'review_adapters'])
const DIR_KEYS = new Set(['rules_dir', 'diff_dir'])
const SCRIPTS = fs.realpathSync(fileURLToPath(new URL('../../', import.meta.url)))
export function named({ A, ROOT, under, inOut, shown }) {
  const paths = (v, k) => typeof v === 'string' ? (v && !/\s/.test(v) && v.length < 1024 ? [[v, k]] : [])
    : Array.isArray(v) ? v.flatMap(x => paths(x, k)) : v && typeof v === 'object'
      ? Object.entries(v).filter(([kk]) => !TARGET_RELATIVE.has(kk)).flatMap(([kk, x]) => paths(x, kk)) : []
  // Setup names the stages' scratch <setup scratch>/work; any other args.scratch opens no directory above it.
  const setup = A.scratch && path.basename(A.scratch) === 'work' ? path.dirname(path.resolve(A.scratch)) : ''
  const bases = [ROOT, ...(setup ? [setup] : [])]
  const list = A.private_names ? path.resolve(ROOT, A.private_names) : ''
  return [...new Set(paths(A).map(([v, k]) => [path.resolve(ROOT, v), k])
    .filter(([p, k]) => bases.some(b => under(b, p) && p !== b) && fs.existsSync(p) && (fs.statSync(p).isFile() || DIR_KEYS.has(k)))
    .map(([p]) => p))]
    .filter(p => !inOut(p) && !shown.some(t => under(t, p)) && !(list && under(p, list)))
}

export default function view({ A, ROOT, DIRS, OUT, under, inOut, who }) {
  // The allow list such a stage sees: each tree's repository, writable and vanishing like the tree, so a stage's own
  // worktree or index write works; the paths args names under the workspace or in setup's scratch, read-only; and the
  // tools a stage runs.
  const gitDir = d => {
    if (!fs.lstatSync(path.join(d, '.git'), { throwIfNoEntry: false })) return null
    try {
      const dir = execFileSync('git', ['-C', d, 'rev-parse', '--path-format=absolute', '--git-common-dir'], {
        encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'],
      }).trim()
      return fs.realpathSync(dir)
    } catch {
      console.error(`run-local: cannot verify the Git repository for ${d}; a stage on ${who} reads all of it.`)
      process.exit(2)
    }
  }
  // Only the head and base trees carry a repository; the blanked copy, the scratch and the round directory are plain
  // directories, inside the workspace's own repository or outside any.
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
      console.error(`run-local: ${r} ${why}; a stage on ${who} reads all of it. Build the trees from a bare repository of the round's own holding only the target's head and its merge base.`)
      process.exit(2)
    }
  }
  const TREES = [...new Set([...DIRS.filter(d => !inOut(d)), ...REPOS])]
  const NAMED = named({ A, ROOT, under, inOut, shown: TREES })
  // The scripts a stage runs, never the workspace's whole scripts/, whose own scripts may name private repositories: a
  // link there into skills/ shows as the file it points at, and skills/ itself, which holds them, is shown whole; the
  // toolchains the round's PATH names, never the others built beside them.
  const TOOLCHAINS = [...String(A.toolchain_env || '').matchAll(/[^\s:=]*\.worktrees\/toolchain\/[^/\s:]+/g)].map(m => path.resolve(ROOT, m[0]))
  const TOOLS = [...['round', 'prose-check.py'].map(s => path.join(ROOT, 'scripts', s)),
    ...['agent-os-bridge', 'review-sandbox', 'sandbox-run.sh', 'workspace-root'].map(s => path.join(SCRIPTS, s)),
    ...['agent-os-bridge', 'review-sandbox', 'sandbox-run.sh', 'workspace-root'].map(s => path.join(ROOT, 'scripts', s)),
    path.join(ROOT, 'skills'), ...TOOLCHAINS, path.join(path.dirname(path.resolve(A.scratch)), 'bin'),
    ...[...String(A.toolchain_env || '').matchAll(/\b(?:GNOROOT|SANDBOX_GOCACHE)=['"]?([^\s;'"]+)/g)].map(m => path.resolve(ROOT, m[1]))]
    // A GNOROOT inside a tree under review is shown with that tree, whose writes a read-only mount would refuse.
    .filter(p => fs.existsSync(p) && !inOut(p) && !TREES.some(t => under(t, p)))
  // The private-names list names exactly what a stage on another provider must not learn, so a round whose list sits in
  // anything the sandbox shows stops before its first stage: a round directory setup left at its default puts the list
  // inside the directory the stages write. No stage checks a draft against the list: the master drafts, in the session.
  if (A.private_names) {
    const list = path.resolve(ROOT, A.private_names)
    const shown = [...OUT, ...TREES, ...TOOLS, ...NAMED].find(d => under(d, list))
    if (shown) { console.error(`run-local: the private-names list ${list} sits in ${shown}, which a stage on ${who} is shown; pass setup a --round-dir under the target's own directory.`); process.exit(2) }
  }
  // sandbox-run.sh keeps its build cache there, every tree's included: a nested run gets an empty one of its own.
  const SANDBOX_STATE = path.join(ROOT, '.worktrees/sandbox')
  return ['--empty', ROOT, ...(fs.existsSync(SANDBOX_STATE) ? ['--empty', SANDBOX_STATE] : []), ...TREES.flatMap(d => ['--tmp', d]),
    ...OUT.flatMap(d => ['--rw', d]), ...[...new Set(TOOLS), ...NAMED].flatMap(p => ['--ro', p])]
}
