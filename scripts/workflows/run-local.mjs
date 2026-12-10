#!/usr/bin/env node
//
// The review runner outside Claude Code: runs scripts/workflows/review-pipeline.js unchanged, with agent(),
// parallel(), pipeline(), log() and phase() served by `opencode run`, one headless session per stage, by
// `claude -p` under --harness claude, or by Mistral's `vibe -p` under --harness vibe.
//
//   node scripts/workflows/run-local.mjs <args.json> --model <provider/model> [--harness opencode|claude|vibe]
//        [--sandbox] [--variants high,max] [--slots 4] [--timeout-min 60] [--runner scripts/workflows/review-pipeline.js] [--keep-transcripts]
//        [--cache]
//
// A call's own opts.harness and opts.variants override --harness and --variants, so one run mixes CLIs;
// sh(cmd) runs a shell step in args.head_worktree.
//
// --harness claude runs each stage as `claude -p` on the Claude account claude is signed in to, at the stage's own
// effort, with settings, hooks, MCP and slash commands off, Bash and the file tools allowed and every rule the opencode
// config below denies passed as --disallowedTools; --variants does not apply there.
//
// --harness vibe runs each stage as `vibe -p --auto-approve`, always under --sandbox, on the Mistral key vibe keeps
// in the keyring, read here and passed in as MISTRAL_API_KEY; --model is a vibe model such as mistral-large-4-0 and
// --variants its thinking levels, low,medium,high there. Each stage's export.json, its cost included, and its session
// journal land in <round dir>/vibe/.
//
// --sandbox runs each stage's CLI inside scripts/agent-sandbox.sh: the internet and nothing listening on this machine,
// the CLI's own install and login and no GitHub or SSH credential, so git and gh have none to publish with, and the
// workspace and the trees under review taking writes that vanish with the stage, so it keeps only what it leaves in
// the target's directory, which holds the round directory and the overview, or in the scratch.
//
// Under --harness vibe the sandbox shows the workspace as an empty directory holding only the scripts a stage runs,
// skills/, the toolchains, the round's prebuilt tools, the paths args names and the round's trees with their
// repositories, since a stage on another provider reads whatever it is shown. The private-names list is never among them, so a stage
// that checks a draft against it runs on claude-*.
//
// --model is the session's model and every stage runs on it; a stage runs on another only where the user's
// models.json names one for it, per Invariant 11 in skills/core.md. A stage whose model is claude-* runs on
// `claude -p` whatever --harness says, outside the sandbox unless --sandbox, so a round can find on one
// provider and judge on another. Every `claude -p` stage runs with no GitHub token, gh config, SSH agent or git
// credential. --variants lists the effort variants the --harness model offers, lowest first; a stage's effort takes
// the lowest listed variant at or above it, else the highest, and no variant is passed when none is listed. The first
// quota or funds refusal stops every later dispatch on that CLI, so a model that cannot be paid for costs one call and
// not seven.
//
// Every stage runs as the review-stage agent of a generated config: each `ask` rule of the workspace opencode.json
// turned `deny`, since --auto approves whatever is not denied and a stage publishes nothing. The run writes
// <round dir>/models.json, the model, CLI, variant or effort and session of every stage, which the round note cites, and
// <round dir>/run-local.log.
//
// The workspace, whose opencode.json and .worktrees/ this reads and whose directory every stage runs in, is
// WORKSPACE_ROOT, else the directory above the scripts/ link this file was called through, else the nearest directory
// at or above the current one whose skills/scripts/workflows is this file's own; with none the run exits 2. The
// runner and agent-sandbox.sh are the ones beside this file, followed through a consumer's link to it.
import { execFileSync, spawn } from 'node:child_process'
import { createHash } from 'node:crypto'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const HERE = path.dirname(fs.realpathSync(new URL(import.meta.url).pathname))
// The workspace, as ./scripts/workspace-root above this file prints it for process.argv[1]; with none the run refuses.
const workspaceRoot = () => {
  try { return execFileSync(path.join(HERE, '..', 'workspace-root'), [process.argv[1] || ''], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim() }
  catch { return null }
}
const ROOT = workspaceRoot()
if (!ROOT) { console.error('run-local: no workspace found: set WORKSPACE_ROOT, call this through the workspace\'s scripts/ link, or run it from inside the workspace'); process.exit(2) }
const argv = process.argv.slice(2)
const flag = (name, dflt) => { const i = argv.indexOf(`--${name}`); return i >= 0 ? argv[i + 1] : dflt }
const argsPath = argv[0]
const MODEL = flag('model')
const HARNESS = flag('harness', 'opencode')
if (!argsPath || argsPath.startsWith('--') || !MODEL || !['opencode', 'claude', 'vibe'].includes(HARNESS)) {
  console.error('usage: run-local.mjs <args.json> --model <provider/model> [--harness opencode|claude|vibe] [--sandbox] [--variants high,max] [--slots 4] [--timeout-min 60] [--runner <file>] [--cache] [--keep-transcripts]')
  process.exit(2)
}
const LEVELS = ['low', 'medium', 'high', 'xhigh', 'max']
const VARIANTS = (flag('variants', '') || '').split(',').filter(Boolean)
const SLOTS = Math.max(1, Number(flag('slots', 4)))
const TIMEOUT = Math.max(1, Number(flag('timeout-min', 60))) * 60000
const RUNNER = flag('runner') ? path.resolve(ROOT, flag('runner')) : path.join(HERE, 'review-pipeline.js')
const A = JSON.parse(fs.readFileSync(argsPath, 'utf8'))
A.model = A.model || MODEL
// The pipeline sizes the cross-family finders' own pool by it, those finders starting outside parallel().
A.slots = SLOTS
const ROUND = A.round_dir
fs.mkdirSync(ROUND, { recursive: true })
const LOG = path.join(ROUND, 'run-local.log')
const say = s => { const line = `${new Date().toISOString().slice(11, 19)} ${s}`; console.error(line); fs.appendFileSync(LOG, line + '\n') }

// The generated config: the workspace's ask rules denied, the round's own trees readable. A workspace that runs no
// opencode keeps no opencode.json, and its stages take the publishing commands below denied, with the denials further
// down; an opencode stage there is refused below, since it runs with the launching shell's credentials.
const WS_CONFIG = path.join(ROOT, 'opencode.json')
const PUBLISH = ['git push*', 'git -C * push*', 'git -c * push*', 'gh pr create*', 'gh pr merge*', 'gh pr edit*', 'gh pr comment*',
  'gh pr review*', 'gh issue create*', 'gh issue edit*', 'gh issue comment*', 'gh api -X*', 'gh api * -X*', 'gh api --method*', 'gh api * --method*']
const ws = fs.existsSync(WS_CONFIG) ? JSON.parse(fs.readFileSync(WS_CONFIG, 'utf8'))
  : { permission: { bash: Object.fromEntries(PUBLISH.map(p => [p, 'deny'])) } }
const deny = v => v === 'ask' ? 'deny' : v
const permission = Object.fromEntries(Object.entries(ws.permission || {}).map(([k, v]) =>
  [k, typeof v === 'string' ? deny(v) : Object.fromEntries(Object.entries(v).map(([p, r]) => [p, deny(r)]))]))
// A write the workspace's rules name no pattern for is still a write: a body sent by file and any curl that sets a
// method.
const asMap = v => typeof v === 'string' ? { '*': v } : (v || {})
permission.bash = { ...asMap(permission.bash), 'gh api * --input*': 'deny', 'gh api --input*': 'deny', 'curl * -X*': 'deny', 'curl * --request*': 'deny', 'curl * -d*': 'deny', 'curl * --data*': 'deny' }
permission.external_directory = { ...asMap(permission.external_directory),
  ...Object.fromEntries([A.scratch, A.head_worktree, A.base_worktree, A.head_nocomments, ROUND].filter(Boolean)
    .map(d => [`${path.resolve(d)}/**`, 'allow'])) }
const harnessFor = model => /^claude-/.test(model) ? 'claude' : HARNESS
// A preset's stage models count too: the pipeline merges stages.presets[preset] over the stages when it starts.
const PRESET_STAGES = ((A.stages || {}).presets || {})[A.preset] || {}
// The cross-family finder runs only beside a second finder on a code bundle, as the pipeline's slotsOf packs it: light,
// second false, packs none, and a preset whose angles name no code angle, critical's, runs no code finder; its harness
// then starts nothing, so its preflight is never run.
// The angles the master added to the finder stage at launch join the preset's, as the pipeline merges them.
const FINDER = { ...(A.stages || {}).finder, ...PRESET_STAGES.finder }
const ADDED = (((A.stages || {}).finder || {}).angles) || []
if (ADDED.length && Array.isArray(FINDER.angles)) FINDER.angles = [...new Set([...FINDER.angles, ...ADDED])]
const XF_PACKED = FINDER.second !== false && (!Array.isArray(FINDER.angles) || FINDER.angles.some(a => !['claims', 'page'].includes(a)))
// A stage's own harness, models.json's for its profile, wins over the guess from its model's name.
const STAGES_RUN = [...new Set([...Object.keys(A.stages || {}), ...Object.keys(PRESET_STAGES)])].filter(k => k !== 'presets' && (k !== 'cross_family' || XF_PACKED))
  .map(k => ({ ...(A.stages || {})[k], ...PRESET_STAGES[k] })).filter(s => s.model)
// args.harnesses: every harness a workflow's own calls name, which flow's program lists ahead of the run.
const HARNESSES = new Set([harnessFor(MODEL), ...STAGES_RUN.map(s => s.harness || harnessFor(s.model)), ...(A.harnesses || [])])
const CONFIG = path.join(ROUND, 'run-local.opencode.json')
if (HARNESSES.has('opencode') && !fs.existsSync(WS_CONFIG)) { say(`an opencode stage needs ${WS_CONFIG}, whose ask rules it runs denied; none is there`); process.exit(2) }
if (HARNESSES.has('opencode')) fs.writeFileSync(CONFIG, JSON.stringify({ $schema: 'https://opencode.ai/config.json',
  agent: { 'review-stage': { description: 'one stage of a review round; publishes nothing', mode: 'primary', permission } } }, null, 1))
// The same denials for claude -p, one Bash rule each, and the round's trees beside the workspace it runs from.
const DENIED = Object.entries(permission.bash).filter(([, r]) => r === 'deny').map(([p]) => `Bash(${p})`)
const DIRS = [A.scratch, A.head_worktree, A.base_worktree, A.head_nocomments, ROUND].filter(Boolean).map(d => path.resolve(d))
// The launching session's own markers stay out, so each stage starts as a session of its own, and so do the usual
// routes to a credential git or gh could publish with: the tokens, the gh config and keyring, the global git config
// and its credential helper, the SSH agent and key files. Outside the sandbox this stops a stage reaching one by
// accident, never one that goes looking: the files stay readable as the user.
const NOCREDS = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-nocreds-'))
process.on('exit', () => fs.rmSync(NOCREDS, { recursive: true, force: true }))
const CLAUDE_ENV = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith('CLAUDECODE') &&
  !/ASKPASS|^VSCODE_GIT/.test(k) && !['CLAUDE_CODE_ENTRYPOINT', 'GH_TOKEN', 'GITHUB_TOKEN', 'SSH_AUTH_SOCK', 'MISTRAL_API_KEY', 'XDG_RUNTIME_DIR'].includes(k)))
Object.assign(CLAUDE_ENV, { GH_CONFIG_DIR: NOCREDS, GIT_CONFIG_GLOBAL: '/dev/null', DBUS_SESSION_BUS_ADDRESS: 'disabled:',
  GIT_SSH_COMMAND: 'ssh -F /dev/null -o IdentityFile=none -o IdentitiesOnly=yes -o BatchMode=yes', GIT_TERMINAL_PROMPT: '0' })
// Stages on two CLIs run side by side, so each go build takes two packages at a time unless the caller says otherwise.
if (HARNESSES.size > 1) process.env.GOFLAGS ||= '-p=2'
// What the sandbox shows the CLI beyond the workspace and the round's trees: its install, read-only, and its login,
// a file put in the sandbox's home or a variable. The CLI runs by its real path, since PATH inside keeps nothing
// under the home.
const sandboxed = h => h === 'vibe' || argv.includes('--sandbox')
const where = c => { try { return fs.realpathSync(execFileSync('sh', ['-c', `command -v ${c}`], { encoding: 'utf8' }).trim()) }
  catch { console.error(`run-local: no ${c} on PATH`); process.exit(2) } }
const BINS = Object.fromEntries([...HARNESSES].map(h => [h, sandboxed(h) ? where(h) : h]))
const home = p => path.join(os.homedir(), p)
const login = p => fs.existsSync(home(p)) ? ['--file', `${home(p)}:${p}`] : []
const SHOWN = {
  opencode: bin => ['--ro', bin, '--env', 'OPENCODE_CONFIG', '--env', 'GOFLAGS', ...login('.local/share/opencode/auth.json')],
  claude: bin => ['--ro', bin, '--env', 'GOFLAGS', ...login('.claude/.credentials.json'), ...login('.claude.json')],
  // The tool's environment and the Python it was built on, uv's own where uv installed one: a vibe on the system's
  // Python, or one pip or pipx installed, has no uv directory, which the sandbox would refuse.
  vibe: bin => ['--ro', path.dirname(path.dirname(bin)), ...(fs.existsSync(home('.local/share/uv/python')) ? ['--ro', home('.local/share/uv/python')] : []),
    '--env', 'MISTRAL_API_KEY', '--env', 'GOFLAGS', '--env', 'VIBE_HOME'],
}
// The workspace and the trees under review take writes that vanish with the stage; only the target's directory, which
// holds the round directory and the overview, and the scratch, where a stage leaves what the parent reads, keep them.
const OUT = [A.scratch, path.dirname(ROUND)].filter(Boolean).map(d => path.resolve(d))
const under = (d, p) => p === d || p.startsWith(d + path.sep)
const inOut = d => OUT.some(o => under(o, d))
// The allow list vibe stages see: each tree's repository, writable and vanishing like the tree, so a stage's own
// worktree or index write works; the paths args names under the workspace, read-only; and the tools a stage runs.
const gitDir = d => { try { return path.resolve(d, execFileSync('git', ['-C', d, 'rev-parse', '--git-common-dir'], { encoding: 'utf8' }).trim()) } catch { return null } }
// Only the head and base trees carry a repository; the blanked copy, the scratch and the round directory are plain
// directories inside the workspace's own repository.
const REPOS = [...new Set([A.head_worktree, A.base_worktree].filter(Boolean).map(d => gitDir(path.resolve(d))).filter(Boolean))]
// A stage reads every object the repository holds, another private branch's or a merged fix's not yet public included,
// so it holds the target's head and merge base alone: no remote, no ref past either, no object neither reaches.
if (HARNESSES.has('vibe')) for (const r of REPOS) {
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
if (HARNESSES.has('vibe') && A.private_names) {
  const list = path.resolve(ROOT, A.private_names)
  const shown = [...OUT, ...TREES, ...TOOLS, ...NAMED].find(d => under(d, list))
  if (shown) { console.error(`run-local: the private-names list ${list} sits in ${shown}, which a vibe stage is shown; pass setup a --round-dir under the target's own directory.`); process.exit(2) }
}
// sandbox-run.sh keeps its build cache there, every tree's included: a nested run gets an empty one of its own.
const SANDBOX_STATE = path.join(ROOT, '.worktrees/sandbox')
const BOX = h => h === 'vibe'
  ? ['--empty', ROOT, ...(fs.existsSync(SANDBOX_STATE) ? ['--empty', SANDBOX_STATE] : []), ...TREES.flatMap(d => ['--tmp', d]),
    ...OUT.flatMap(d => ['--rw', d]), ...[...TOOLS, ...NAMED].flatMap(p => ['--ro', p]), ...SHOWN.vibe(BINS.vibe)]
  : [...[ROOT, ...DIRS.filter(d => !inOut(d))].flatMap(d => ['--tmp', d]), ...OUT.flatMap(d => ['--rw', d]), ...SHOWN[h](BINS[h])]
// vibe keeps its key in the keyring, which the sandbox hides. Read after CLAUDE_ENV, which never carries it.
if (HARNESSES.has('vibe') && !process.env.MISTRAL_API_KEY) {
  try {
    process.env.MISTRAL_API_KEY = execFileSync(path.join(path.dirname(BINS.vibe), 'python3'),
      ['-I', '-c', 'import keyring; print(keyring.get_password("ai.mistral.vibe", "MISTRAL_API_KEY") or "")'], { encoding: 'utf8' }).trim()
  } catch { console.error('run-local: no keyring to read vibe\'s key from; set MISTRAL_API_KEY'); process.exit(2) }
}

const variantFor = (effort, variants = VARIANTS) => {
  if (!variants.length || !effort) return ''
  const at = LEVELS.indexOf(effort)
  return variants.find(v => LEVELS.indexOf(v) >= at) || variants[variants.length - 1]
}
const QUOTA = /usage limit|insufficient (account )?funds|quota|billing|payment required|credit balance/i
// A per-minute limit worded "quota", Gemini's 429, names the wait it lifts after: that call died, never the account.
// A daily cap may name a wait too, and still ends the harness for the round.
const RETRY_IN = /retry in \d/i
const PER_DAY = /per ?day/i
const dead = {}
const ran = {}
// models.json's key per call: the label, or the label and a count where it ran before.
const record = (label, entry) => { ran[ran[label] ? `${label}#${Object.keys(ran).length}` : label] = entry }
let vibeRuns = 0

// A vibe stage keeps its sessions in a home of its own in the scratch, which outlives the sandbox's, so a resume finds them.
const vibeHome = label => { const d = path.join(path.resolve(A.scratch), `.vibe-home-${label.replace(/[^\w.-]/g, '_')}`); fs.mkdirSync(d, { recursive: true }); return d }

function run(h, args, input, label) {
  const env = h === 'claude' ? { ...CLAUDE_ENV, GOFLAGS: process.env.GOFLAGS }
    : { ...process.env, OPENCODE_CONFIG: CONFIG, ...(h === 'vibe' ? { VIBE_HOME: vibeHome(label) } : {}) }
  return sandboxed(h)
    ? spawnGroup(path.join(HERE, '..', 'agent-sandbox.sh'), [...BOX(h), '--', BINS[h], ...args], ROOT, env, input)
    : spawnGroup(BINS[h], args, ROOT, env, input)
}

function spawnGroup(bin, args, cwd, env, input) {
  return new Promise(resolve => {
    // Its own process group, so a timeout ends the stage and every child it started, and the stage resolves on exit
    // rather than waiting for an orphan still holding its output.
    const p = spawn(bin, args, { cwd, env, detached: true })
    let out = '', err = '', done = false
    // A binary or a directory that is not there.
    p.on('error', e => { if (done) return; done = true; clearTimeout(timer); resolve({ code: 127, out: '', err: e.message }) })
    // The prompt goes in on stdin where one is given: a judge's prompt carrying every candidate outgrows one argv entry.
    // Closed either way, since `opencode run` waits on an open one. A process that exits before reading it breaks the
    // pipe, which its exit code already reports.
    p.stdin.on('error', () => {})
    p.stdin.end(input)
    const group = sig => { try { process.kill(-p.pid, sig) } catch {} }
    // A stage killed here fails whatever its exit code: the sandbox exits 0 on SIGTERM.
    let killed = false
    const timer = setTimeout(() => { killed = true; err += `\nrun-local: killed after ${TIMEOUT / 60000} min`; group('SIGTERM'); setTimeout(() => group('SIGKILL'), 10000) }, TIMEOUT)
    p.stdout.on('data', d => { out += d }); p.stderr.on('data', d => { err += d })
    p.on('exit', code => { if (done) return; done = true; clearTimeout(timer); group('SIGKILL'); setTimeout(() => resolve({ code: killed ? null : code, out, err }), 50) })
  })
}

// The answer's JSON object: the stage is told to end on it and may think aloud before, so the whole text, then the last
// fence, then the outermost object, scanned from the first brace forward so prose before it never yields an inner one.
// An object missing a key the schema requires is no answer.
function answerJson(text, schema) {
  const props = schema.properties || {}
  const fits = o => o && typeof o === 'object' && !Array.isArray(o) && (schema.required || []).every(k => k in o && o[k] !== null)
    && Object.entries(props).every(([k, p]) => !(k in o) || p.type !== 'array' || Array.isArray(o[k]))
  const tries = function* () {
    yield text
    for (const m of [...text.matchAll(/```(?:json)?\s*([\s\S]*?)```/g)].reverse()) yield m[1]
    const end = text.lastIndexOf('}')
    for (let i = text.indexOf('{'); i >= 0 && i < end; i = text.indexOf('{', i + 1)) yield text.slice(i, end + 1)
  }
  for (const t of tries()) { try { const o = JSON.parse(t); if (fits(o)) return o } catch {} }
  return null
}

// --cache keeps each finished call's answer under <round dir>/cache/, keyed by everything sent, so a rerun into the
// same round dir replays it rather than running it again.
const CACHE = argv.includes('--cache') ? path.join(ROUND, 'cache') : null
// --keep-transcripts, for a measurement run: each claude stage keeps its session, so what a finder opened can be read
// back from the session the round's models.json names; a review run keeps none.
const KEEP = argv.includes('--keep-transcripts')
const cacheFile = (...parts) => path.join(CACHE, createHash('sha256').update(JSON.stringify(parts)).digest('hex').slice(0, 24) + '.json')

globalThis.agent = async (prompt, opts = {}) => {
  const model = opts.model || MODEL
  const h = opts.harness || harnessFor(model)
  if (dead[h]) throw dead[h]
  const variant = h === 'claude' ? '' : variantFor(opts.effort, opts.variants || VARIANTS)
  const label = opts.label || 'agent'
  const body = prompt + (opts.schema ? `\n\nEnd your answer with one JSON object matching this JSON Schema, and nothing after it:\n${JSON.stringify(opts.schema)}` : '')
  const cached = CACHE && cacheFile(label, model, h, opts.effort, variant, body)
  let hit = null
  if (cached) try { hit = JSON.parse(fs.readFileSync(cached, 'utf8')) } catch {}
  if (hit) {
    record(label, { model, harness: h, cached: true })
    say(`cached ${label} on ${model}`)
    return hit.answer
  }
  const answer = await call(h, model, variant, label, body, opts)
  if (cached) { fs.mkdirSync(CACHE, { recursive: true }); fs.writeFileSync(cached, JSON.stringify({ answer })) }
  return answer
}

async function call(h, model, variant, label, body, opts) {
  let session = '', text = '', errors = [], cost, r
  if (h === 'claude') {
    say(`start ${label} on ${model}${opts.effort ? ' at ' + opts.effort : ''}`)
    r = await run(h, ['-p', '--model', model, ...(opts.effort ? ['--effort', opts.effort] : []), '--output-format', 'json',
      ...(KEEP ? [] : ['--no-session-persistence']), '--setting-sources', '', '--strict-mcp-config', '--disable-slash-commands',
      '--allowedTools', 'Bash,Read,Write,Edit,Glob,Grep', '--add-dir', ...DIRS, '--disallowedTools', ...DENIED], body)
    let e = {}; try { e = JSON.parse(r.out) } catch { errors.push(r.out.trim().slice(-300)) }
    session = e.session_id || ''; text = e.result || ''; cost = e.total_cost_usd
    if (e.is_error) errors.push(String(e.result || e.subtype).slice(0, 300))
  } else if (h === 'vibe') {
    say(`start ${label} on ${model}${variant ? ' at ' + variant : ''}`)
    // A 502 from Mistral, or a connection it drops, ends the call vibe is in and not the session it journals, so the
    // stage resumes that session after the wait Mistral's error glossary asks for, 30 s and then doubled, three times,
    // before it counts as died. The model and thinking level are the session's own on a resume.
    for (let tries = 0; ; tries++) {
      const out = path.join(ROUND, 'vibe', `${label}-${++vibeRuns}`)
      r = await run(h, ['-p', ...(tries ? ['--resume', session] : ['--model', model, ...(variant ? ['--thinking', variant] : [])]),
        '--auto-approve', '--output', 'json', '--output-dir', out, ...DIRS.flatMap(d => ['--add-dir', d])],
        tries ? 'Your last call failed on a server error. Carry on from where you stopped and finish the task as first given, ending on the answer it asks for.' : body, label)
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
      if (dead[h]) break
    }
  } else {
    say(`start ${label} on ${model}${variant ? '#' + variant : ''}`)
    r = await run(h, ['run', '--standalone', '--format', 'json', '--auto', '--agent', 'review-stage',
      '-m', variant ? `${model}#${variant}` : model, '--title', `review ${label}`, body])
    for (const line of r.out.split('\n')) {
      if (!line.trim()) continue
      let e; try { e = JSON.parse(line) } catch { continue }
      session = session || e.sessionID || ''
      if (e.type === 'text' && e.part && e.part.text) text = e.part.text
      if (e.type === 'error') errors.push(JSON.stringify(e.error || e).slice(0, 300))
    }
  }
  record(label, { model, harness: h, ...(h === 'claude' ? { effort: opts.effort } : { variant }), cost, session, code: r.code })
  const problem = [r.err, ...errors].join(' ')
  if (QUOTA.test(problem) && (!RETRY_IN.test(problem) || PER_DAY.test(problem))) { dead[h] = Object.assign(new Error(`${label}: ${model} refused for quota or funds: ${problem.trim().slice(0, 200)}`), { quota: true }); say(dead[h].message); throw dead[h] }
  if (r.code !== 0 || (!text && errors.length)) { say(`died ${label}: rc ${r.code} ${problem.trim().slice(0, 200)}`); throw new Error(`${label} died`) }
  say(`done ${label}${session ? ' ' + session : ''}`)
  if (!opts.schema) return text
  const obj = answerJson(text, opts.schema)
  if (!obj) { say(`${label}: no JSON object with the required keys in its answer`); throw new Error(`${label}: no JSON`) }
  return obj
}

// SLOTS agents at once, the rest queued, as the harness's own runner holds them.
let active = 0
const queue = []
const slot = fn => new Promise((resolve, reject) => {
  const go = () => { active++; Promise.resolve().then(fn).then(resolve, reject).finally(() => { active--; if (queue.length) queue.shift()() }) }
  active < SLOTS ? go() : queue.push(go)
})
globalThis.parallel = fns => Promise.all(fns.map(f => slot(f).catch(() => null)))
globalThis.pipeline = (xs, first, then) => Promise.all(xs.map(x => slot(() => first(x)).catch(() => null).then(r => then ? then(r, x) : r).catch(e => { say(`pipeline step failed: ${e.message}`); return null })))
globalThis.log = s => say(String(s))
// A workflow's own shell step, run in args.head_worktree, else the workspace: its exit code and the tail of what it
// printed. A step past --timeout-min is killed and fails like one that exits non-zero.
globalThis.sh = async cmd => {
  say(`run ${cmd}`)
  const r = await spawnGroup('bash', ['-c', cmd], A.head_worktree || ROOT, process.env, undefined)
  say(`ran ${cmd}: exit ${r.code}`)
  return { code: r.code ?? 1, out: (r.out + r.err).slice(-20000) }
}
globalThis.phase = s => say(`phase ${s}`)

const src = fs.readFileSync(RUNNER, 'utf8').replace(/^export const meta/m, 'const meta')
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
let result, failed = null
try { result = await new AsyncFunction('args', src)(A) } catch (e) { failed = e }
fs.writeFileSync(path.join(ROUND, 'models.json'), JSON.stringify(ran, null, 1) + '\n')
if (failed) { say(`runner stopped: ${failed.message}`); process.exit(1) }
console.log(JSON.stringify(result, null, 1))
