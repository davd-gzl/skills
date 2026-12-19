#!/usr/bin/env node
//
// The review runner outside Claude Code: runs scripts/workflows/review-pipeline.js unchanged, with agent(),
// parallel(), pipeline(), log() and phase() served by `opencode run`, one headless session per stage, by
// `claude -p`, Mistral's `vibe -p`, `codex exec`, or a configured review adapter.
//
//   node scripts/workflows/run-local.mjs <args.json> [<key>=<file.json> ...] --model <provider/model> [--harness <name>]
//        [--variants high,max] [--slots 8] [--timeout-min 60] [--runner scripts/workflows/review-pipeline.js]
//        [--cache] [--net-wait-min 60]
//
// Isolation is always on, and a --sandbox flag is ignored. --keep-transcripts is refused because a stage's
// home and its transcript are temporary.
//
// A stage that dies because the machine lost the network, no route, no DNS or no reach to the API, runs again once
// the network is back rather than dying: it waits 30 seconds, doubling to five minutes, for at most --net-wait-min
// minutes, 60 by default, 0 to die at once as before.
//
// A call's own opts.harness and opts.variants override --harness and --variants, so one run mixes CLIs;
// sh(cmd) runs a shell step in args.head_worktree.
//
// Each CLI's environment, sandbox mounts, checks and launch live in cli/<harness>.mjs beside this file, loaded for
// each CLI the round uses. cli/view.mjs is the restricted view for a sandboxed stage on another provider's model.
//
// Each stage runs inside scripts/agent-sandbox.sh: the internet and nothing listening on this machine,
// the CLI's own install and login and no GitHub or SSH credential, so git and gh have none to publish with, and the
// workspace and the trees under review taking writes that vanish with the stage, so it keeps only what it leaves in
// its own round directory or in the scratch.
//
// --model is the session's model and every stage runs on it; a stage runs on another only where the user's
// models.json names one for it, per Invariant 11 in skills/core.md. A stage whose model is claude-* runs on
// `claude -p` unless its stage explicitly names a harness, so a round can find on one provider and judge on another.
// --variants lists the effort variants the --harness model offers, lowest first. A stage takes the lowest listed
// variant at or above its effort, else the highest, and no variant is passed when none is listed. The first
// quota or funds refusal stops every later dispatch on that CLI, so a model that cannot be paid for costs one call and
// not seven.
//
// Every stage runs as the review-stage agent of a generated config: each `ask` rule of the workspace opencode.json
// turned `deny`, since --auto approves whatever is not denied and a stage publishes nothing. The run writes
// <round dir>/models.json, the model, CLI, effort, provider usage and elapsed time of each stage,
// <round dir>/run-local.log, and what the runner saves there by saveRound, the review runner's packing.json.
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
import { isDeepStrictEqual } from 'node:util'
import createAdapter from './cli/adapter.mjs'
import { named } from './cli/view.mjs'
import { DEFAULT_HARNESS, resolveTarget, SUPPORTED_HARNESSES } from './cli/target.mjs'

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
const HARNESS = flag('harness', DEFAULT_HARNESS)
if (!argsPath || argsPath.startsWith('--') || !MODEL) {
  console.error('usage: run-local.mjs <args.json> --model <provider/model> [--harness <name>] [--variants high,max] [--slots 8] [--timeout-min 60] [--runner <file>] [--cache] [--net-wait-min 60]')
  process.exit(2)
}
const NET_WAIT = Number(flag('net-wait-min', 60)) * 60000
if (!(NET_WAIT >= 0)) { console.error(`run-local: --net-wait-min takes the minutes a stage waits for the network, 0 or more; got ${flag('net-wait-min')}`); process.exit(2) }
// A sandboxed stage's home is the sandbox's own, gone when the stage ends with any session in it, whatever the CLI.
if (argv.includes('--keep-transcripts')) {
  console.error('run-local: --keep-transcripts is unavailable because stage isolation is always on and its home is temporary')
  process.exit(2)
}
const LEVELS = ['low', 'medium', 'high', 'xhigh', 'max']
const VARIANTS = (flag('variants', '') || '').split(',').filter(Boolean)
const TIMEOUT = Math.max(1, Number(flag('timeout-min', 60))) * 60000
const RUNNER = flag('runner') ? path.resolve(ROOT, flag('runner')) : path.join(HERE, 'review-pipeline.js')
const A = JSON.parse(fs.readFileSync(argsPath, 'utf8'))
// Each <key>=<file.json> sets that key from the file, as args-script.py does for the Workflow tool: a re-review
// round's prior_checks and prior_applied.
for (const pair of argv.slice(1).filter(a => /^\w+=/.test(a))) {
  const at = pair.indexOf('=')
  A[pair.slice(0, at)] = JSON.parse(fs.readFileSync(pair.slice(at + 1), 'utf8'))
}
// Every stage with no model of its own runs on --model, so the runner labels and records it under that one.
A.model = MODEL
// --slots, else the workspace.json review_slots that review-setup.sh writes as args.stages.slots, else 8. The pipeline
// sizes the cross-family finders' own pool by it, those finders starting outside parallel().
const SLOTS = Math.max(1, Number(flag('slots', (A.stages || {}).slots || 8)))
A.slots = SLOTS
const ROUND = A.round_dir
fs.mkdirSync(ROUND, { recursive: true })
// A shell step runs in the head worktree, so it reaches the round directory by this absolute path.
process.env.REVIEW_ROUND_DIR = path.resolve(ROUND)
const LOG = path.join(ROUND, 'run-local.log')
const say = s => { const line = `${new Date().toISOString().slice(11, 19)} ${s}`; console.error(line); fs.appendFileSync(LOG, line + '\n') }

// The generated config: the workspace's ask rules denied, the round's own trees readable. A workspace that runs no
// opencode keeps no opencode.json, and its stages take the publishing commands below denied, with the denials further
// down. An opencode stage still requires the workspace's permissions to be configured.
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
const targetOf = opts => resolveTarget(opts, MODEL, HARNESS)
// Apply scope then preset in the same order as review-pipeline.js. A harness-only stage still needs its CLI loaded.
const stages = A.stages || {}
const effectiveStages = { ...stages }
for (const overlay of [stages.scope_stages?.[A.scope], stages.presets?.[A.preset]]) {
  for (const [name, stage] of Object.entries(overlay || {})) {
    effectiveStages[name] = stage && typeof stage === 'object' && !Array.isArray(stage)
      ? { ...effectiveStages[name], ...stage } : stage
  }
}
const configured = Object.entries(effectiveStages)
  .filter(([name, stage]) => !['presets', 'scope_stages', 'review_adapters'].includes(name) && !name.startsWith('_') && (stage?.model || stage?.harness))
// args.harnesses declares the CLIs used by a custom workflow.
const HARNESSES = new Set([targetOf({}).harness, ...configured.map(([, stage]) => targetOf(stage).harness), ...(A.harnesses || [])])
// The round's trees, which every CLI is shown beside the workspace it runs from.
const DIRS = [A.scratch, A.head_worktree, A.base_worktree, A.head_nocomments, ROUND].filter(Boolean).map(d => path.resolve(d))
// Review stages run side by side. Limit each Go build or test to two packages unless the caller sets GOFLAGS.
process.env.GOFLAGS ||= '-p=2'
// A sandboxed CLI runs by its real path, since PATH inside keeps nothing under the home; a module's login is a file
// put in the sandbox's home or a variable.
const where = c => { try { return fs.realpathSync(execFileSync('sh', ['-c', `command -v ${c}`], { encoding: 'utf8' }).trim()) }
  catch { console.error(`run-local: no ${c} on PATH`); process.exit(2) } }
const home = p => path.join(os.homedir(), p)
const login = p => fs.existsSync(home(p)) ? ['--file', `${home(p)}:${p}`] : []
// Review workers persist writes only to this round and its scratch. Sibling profile rounds and the overview
// are outside the writable mounts.
const OUT = [A.scratch, ROUND].filter(Boolean).map(d => path.resolve(d))
const profileFile = path.resolve(ROUND, 'review-profile.json')
const profileRecord = fs.lstatSync(profileFile, { throwIfNoEntry: false })
if (profileRecord && !profileRecord.isFile()) {
  console.error('run-local: review-profile.json must be a regular file')
  process.exit(2)
}
const PINNED_PROFILE = profileRecord ? ['--ro', profileFile] : []
const adapters = stages.review_adapters || {}
if (typeof adapters !== 'object' || Array.isArray(adapters)) {
  console.error('run-local: review_adapters must be an object')
  process.exit(2)
}
if (Object.keys(adapters).length) {
  try {
    const pinned = JSON.parse(fs.readFileSync(profileFile, 'utf8'))
    if (pinned.version !== 1 || (A.sha && pinned.head !== A.sha) || !isDeepStrictEqual(pinned.adapters, adapters)) {
      throw new Error('profile mismatch')
    }
  } catch {
    console.error('run-local: review adapters must match the pinned review-profile.json')
    process.exit(2)
  }
}
const under = (d, p) => p === d || p.startsWith(d + path.sep)
const inOut = d => OUT.some(o => under(o, d))
// The paths args names outside the workspace, read-only: setup's scratch, holding the diffs, the slice pack and the
// risk table, sits above args.scratch, so neither list above shows it when it sits outside the workspace.
const NAMED = named({ A, ROOT, under, inOut, shown: DIRS }).filter(p => !under(ROOT, p))
// The author execution bridge comes from this checkout, which can sit outside the workspace overlay.
const AUTHOR_TOOLS = ['agent-os-bridge', 'review-sandbox', 'sandbox-run.sh', 'workspace-root']
  .map(name => path.join(HERE, '..', name)).filter(p => fs.existsSync(p))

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
// The machine off the network: the sandbox finding no route, a resolver finding no nameserver, a CLI unable to reach
// its API. The call ran nothing, so it runs again once the network is back.
const OFFLINE = /no IPv4 default route|Couldn't get any nameserver|EAI_AGAIN|ENOTFOUND|ENETUNREACH|Can't reach the API server|network is unreachable/i
const dead = {}
const ran = {}
// models.json's key per call: the label, or the label and a count where it ran before.
const record = (label, entry) => { ran[ran[label] ? `${label}#${Object.keys(ran).length}` : label] = entry }

// A CLI's sandbox shows the workspace and the round's trees, each write vanishing, the output directories, and what
// its module adds; a module with a box of its own decides the whole view. GOFLAGS reaches every CLI.
function run(h, args, input, label) {
  const cli = CLIS[h]
  const env = cli.env(label)
  const box = cli.box ? cli.box()
    : [...[ROOT, ...DIRS.filter(d => !inOut(d))].flatMap(d => ['--tmp', d]), ...OUT.flatMap(d => ['--rw', d]),
      ...[...new Set([...NAMED, ...AUTHOR_TOOLS])].flatMap(p => ['--ro', p]), ...cli.shown()]
  return spawnGroup(path.join(HERE, '..', 'agent-sandbox.sh'), [...box, ...PINNED_PROFILE, '--env', 'GOFLAGS', '--', cli.bin, ...args], ROOT, env, input, label)
}

function spawnGroup(bin, args, cwd, env, input, label = 'shell step') {
  return new Promise(resolve => {
    // Its own process group, so a timeout ends the stage and every child it started, and the stage resolves on exit
    // rather than waiting for an orphan still holding its output.
    const p = spawn(bin, args, { cwd, env, detached: true })
    let out = '', err = '', done = false
    const started = Date.now()
    const progress = setInterval(() => {
      say(`running ${label} for ${Math.floor((Date.now() - started) / 60000)} min`)
    }, 60000)
    progress.unref()
    const clearTimers = () => { clearTimeout(timer); clearInterval(progress) }

    // A binary or a directory that is not there.
    p.on('error', e => { if (done) return; done = true; clearTimers(); resolve({ code: 127, out: '', err: e.message }) })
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
    p.on('exit', code => { if (done) return; done = true; clearTimers(); group('SIGKILL'); setTimeout(() => resolve({ code: killed ? null : code, out, err }), 50) })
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
const cacheFile = (...parts) => path.join(CACHE, createHash('sha256').update(JSON.stringify(parts)).digest('hex').slice(0, 24) + '.json')

// Each CLI the round uses, set up before the first stage: a module's own checks stop the run here.
const CLIS = Object.create(null)
for (const h of HARNESSES) {
  if (A.source_only === true && (Object.hasOwn(adapters, h) || !['codex', 'vibe'].includes(h))) {
    console.error('run-local: source-only review requires built-in Codex or Vibe routes')
    process.exit(2)
  }
  if (!SUPPORTED_HARNESSES.includes(h)) {
    if (!Object.hasOwn(adapters, h)) {
      console.error(`run-local: no CLI named ${h}; expected a built-in harness or a pinned review adapter`)
      process.exit(2)
    }
    try { CLIS[h] = createAdapter({ spec: adapters[h], A, ROOT, DIRS, OUT, under, inOut, say, who: h }) }
    catch (error) { console.error(`run-local: ${error.message}`); process.exit(2) }
    continue
  }
  // Opencode needs the workspace's ask rules to deny.
  if (h === 'opencode' && !fs.existsSync(WS_CONFIG)) { say(`an opencode stage needs ${WS_CONFIG}, whose ask rules it runs denied; none is there`); process.exit(2) }
  const mod = await import(path.join(HERE, 'cli', `${h}.mjs`))
  const bin = where(h)
  CLIS[h] = { ...mod.default({ A, ROOT, ROUND, DIRS, OUT, under, inOut, permission, home, login, say, bin }), bin }
}

// A structured finder answer can be complete even when its file was never written.
function keepFinderRecord(record, answer) {
  if (!record) return
  const { path: name, share } = record
  if (typeof name !== 'string' || !/^(?:candidates\/find-\d+|verdicts\/(?:reflect|(?:judge|second-judge|settle)-[a-z0-9-]+))\.json$/.test(name)) {
    throw new Error('invalid stage record path')
  }
  const dir = path.join(ROUND, path.dirname(name))
  fs.mkdirSync(dir, { recursive: true })
  if (!fs.lstatSync(dir).isDirectory()) throw new Error('finder records must sit in a regular directory')
  const destination = path.join(ROUND, name)
  const existing = fs.lstatSync(destination, { throwIfNoEntry: false })
  if (existing?.isFile() && A.source_only !== true) return
  if (existing && !existing.isFile()) throw new Error('stage record must be a regular file')
  if (!answer || typeof answer !== 'object' || Array.isArray(answer)) {
    throw new Error('finder record needs a structured answer')
  }
  const temporary = fs.mkdtempSync(path.join(dir, '.record.'))
  try {
    const source = path.join(temporary, 'answer')
    fs.writeFileSync(source, JSON.stringify({ ...answer, share }, null, 2) + '\n', { mode: 0o600 })
    if (A.source_only === true) {
      fs.renameSync(source, destination)
      return
    }
    try {
      fs.linkSync(source, destination)
    } catch (error) {
      if (error.code !== 'EEXIST' || !fs.lstatSync(destination).isFile()) throw error
    }
  } finally {
    fs.rmSync(temporary, { recursive: true, force: true })
  }
}

const blockedRecords = new Set()
function saveFinderRecord(label, record, answer) {
  try {
    keepFinderRecord(record, answer)
    blockedRecords.delete(label)
  } catch (error) {
    blockedRecords.add(label)
    say(`finder record unavailable for ${label}: ${error.message}`)
  }
}

globalThis.agent = async (prompt, opts = {}) => {
  const { model, harness: h } = targetOf(opts)
  if (dead[h]) throw dead[h]
  const variant = CLIS[h]?.takesEffort ? '' : variantFor(opts.effort, opts.variants || VARIANTS)
  const cacheIdentity = CLIS[h]?.cacheIdentity
  const label = opts.label || 'agent'
  const body = prompt + (opts.schema ? `\n\nEnd your answer with one JSON object matching this JSON Schema, and nothing after it:\n${JSON.stringify(opts.schema)}` : '')
  const cached = CACHE && cacheFile(label, model, h, opts.effort, variant, body, ...(cacheIdentity ? [cacheIdentity, opts.phase] : []))
  let hit = null
  if (cached) try { hit = JSON.parse(fs.readFileSync(cached, 'utf8')) } catch {}
  if (hit) {
    record(label, { model: hit.attribution?.model || model, harness: h, effort: hit.attribution?.effort, ...hit.who, cached: true })
    saveFinderRecord(label, opts.record, hit.answer)
    say(`cached ${label} on ${model}`)
    return hit.answer
  }
  const { answer, attribution, who } = await call(h, model, variant, label, body, opts)
  if (cached) {
    fs.mkdirSync(CACHE, { recursive: true })
    fs.writeFileSync(cached, JSON.stringify({ answer, ...(cacheIdentity ? { attribution } : {}), ...(Object.keys(who).length ? { who } : {}) }))
  }
  saveFinderRecord(label, opts.record, answer)
  // Marks an answer this call ran rather than replayed, under a symbol no model's JSON can carry: a disk
  // answer marked live is the disk now, so the pipeline asks no higher Disk retry level.
  if (answer && typeof answer === 'object') answer[Symbol.for('run-local.live')] = true
  return answer
}

// A stage's reply kept under <round dir>/unparsed/, where the runner could not take its JSON from it, and its path.
function keepText(label, text) {
  const raw = path.join(ROUND, 'unparsed', `${label.replace(/[^A-Za-z0-9._-]+/g, '_')}.${Date.now()}.txt`)
  fs.mkdirSync(path.dirname(raw), { recursive: true })
  fs.writeFileSync(raw, String(text || ''))
  return raw
}

async function call(h, model, variant, label, body, opts) {
  const cli = CLIS[h]
  // A call naming a CLI no stage of the round declared finds none set up, and dies as a stage whose CLI is missing.
  if (!cli) { say(`died ${label}: ${h} is not set up for this round`); throw new Error(`${label} died`) }
  // The wait runs from the first offline death, so a stage the network dropped late keeps the whole of it.
  const started = performance.now(), startedAt = Date.now()
  let deadline = null, wait = Math.min(30000, NET_WAIT), res, problem, failed, attempts = 0
  for (;;) {
    attempts++
    res = await cli.call({ model, variant, label, body, opts, run: (args, input) => run(h, args, input, label), stopped: () => !!dead[h] })
    problem = [res.r.err, ...res.errors].join(' ')
    failed = res.r.code !== 0 || (!res.text && res.errors.length)
    // A stage killed past --timeout-min ran its whole time and is no network death, whatever its output says.
    if (!failed || res.r.code === null || !OFFLINE.test(problem) || !NET_WAIT) break
    deadline ??= Date.now() + NET_WAIT
    if (Date.now() + wait > deadline) break
    say(`offline ${label}: ${problem.trim().slice(0, 120)}; runs again in ${wait / 1000} s`)
    await new Promise(resolve => setTimeout(resolve, wait))
    wait = Math.min(wait * 2, 300000)
    // Another stage may have found the CLI refused for quota while this one waited.
    if (dead[h]) throw dead[h]
  }
  const { r, session, text, cost, usage, effectiveEffort, servedModel, servedEffort } = res
  // The models that answered, where the CLI reports them; any other than the one asked for is a silent fallback.
  const answered = [...new Set(res.answered?.length ? res.answered : servedModel ? [servedModel] : [])]
  const other = answered.filter(m => m !== model)
  if (other.length) say(`${label}: asked ${model}, answered by ${other.join(', ')}`)
  let obj = !failed && opts.schema ? answerJson(text, opts.schema) : null
  // A stage told to write its answer to a file, whose reply carries no JSON the schema fits, answers with that file where
  // this call wrote it: a judge that wrote its verdicts and closed on prose still gave them.
  // A link, or a file dated before this call or after now, is no answer of this call's.
  if (!failed && opts.schema && !obj && opts.answer_file) try {
    const st = fs.lstatSync(opts.answer_file)
    if (st.isFile() && st.mtimeMs >= startedAt && st.mtimeMs <= Date.now()) obj = answerJson(fs.readFileSync(opts.answer_file, 'utf8'), opts.schema)
    if (obj) say(`${label}: its reply had no JSON, so its answer is the file it wrote, ${opts.answer_file}; the reply is at ${keepText(label, text)}`)
  } catch {}
  // What a dead stage says: the CLI's own errors first, then its stderr without the WARNING lines a CLI opens with.
  // Codex's CODEX_HOME warning filled the first 200 characters of every dead reflector's log line and hid the error.
  const said = [...res.errors, (r.err || '').replace(/^WARNING:.*\n?/gm, '')].join(' ').trim().slice(0, 300) || problem.trim().slice(0, 300)
  const attribution = cli.cacheIdentity ? { model: servedModel || model, effort: servedEffort } : { model }
  // The models that answered, kept with a cached answer so a replay records them as the live run did.
  const who = { ...(answered.length ? { answered } : {}), ...(other.length ? { requested_model: model, answered_other: other } : {}) }
  const effort = cli.cacheIdentity ? { requested_effort: opts.effort }
    : cli.takesEffort ? { effort: opts.effort } : { variant }
  record(label, { ...attribution, harness: h, ...effort, cost, session, code: r.code,
    elapsed_ms: Math.round(performance.now() - started), attempts,
    ...(usage ? { usage } : {}),
    ...who,
    ...(effectiveEffort ? { requested_effort: opts.effort, effective_effort: effectiveEffort } : {}),
    ...(failed || (opts.schema && !obj) ? { status: 'failed' } : {}),
    ...(failed && said ? { error: said } : {}) })
  if (QUOTA.test(problem) && (!RETRY_IN.test(problem) || PER_DAY.test(problem))) { dead[h] = Object.assign(new Error(`${label}: ${model} refused for quota or funds: ${problem.trim().slice(0, 200)}`), { quota: true }); say(dead[h].message); throw dead[h] }
  if (failed) { say(`died ${label}: rc ${r.code} ${said}`); throw Object.assign(new Error(`${label} died`), { exit: r.code }) }
  // An answer with no JSON the schema fits keeps its text under <round dir>/unparsed/, which the error names, so the
  // round records what the stage said rather than losing it.
  if (opts.schema && !obj) {
    const raw = keepText(label, text)
    say(`${label}: no JSON object with the required keys in its answer; its text is at ${raw}`)
    throw Object.assign(new Error(`${label}: no JSON`), { raw })
  }
  say(`done ${label}${session ? ' ' + session : ''}`)
  return { answer: opts.schema ? obj : text, attribution, who }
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
// A JSON file of the run's own, written whole into the round directory under a plain name: packing.json.
globalThis.saveRound = (name, value) => {
  if (!/^[a-z][a-z0-9-]*\.json$/.test(name)) throw new Error(`no round file named ${name}`)
  const file = path.join(ROUND, name), temporary = `${file}.${process.pid}.new`
  fs.writeFileSync(temporary, JSON.stringify(value, null, 1) + '\n')
  fs.renameSync(temporary, file)
}

// The host reads the selected, pinned source context. Workers receive text and have no tools.
if (A.source_only === true) {
  globalThis.sourceReviewRecord = (name, answer) => saveFinderRecord(name, { path: name }, answer)
  const selected = new Set(Object.keys(A.file_lines || {}))
  const dependencies = new Set((A.guarantees || []).flatMap(guarantee => guarantee.files || []))
  const slices = fs.readFileSync(A.slice_pack, 'utf8').split(/(?=^## )/m).slice(1)
  globalThis.sourceReviewContext = files => {
    const paths = [...new Set(files)].filter(file => (selected.has(file) || dependencies.has(file)) &&
      !/(_test\.(go|gno)$|(^|\/)(?:tests?|testdata|adr|docs)\/|\.(?:md|txt|txtar)$)/i.test(file) &&
      !path.isAbsolute(file) && !file.split('/').includes('..'))
    const sections = []
    for (const file of paths) {
      const diff = path.resolve(A.diff_dir, file + '.diff')
      if (under(path.resolve(A.diff_dir), diff) && fs.lstatSync(diff, { throwIfNoEntry: false })?.isFile()) {
        sections.push(fs.readFileSync(diff, 'utf8'))
      } else if (dependencies.has(file)) {
        try {
          const source = execFileSync('git', ['-C', A.head_worktree, 'show', `${A.sha}:${file}`], { encoding: 'utf8' })
          sections.push(`Pinned dependency: ${file}\n${source.slice(0, 28000)}${source.length > 28000 ? '\n[Dependency excerpt truncated.]' : ''}`)
        } catch { sections.push(`[No pinned source available for ${file}.]`) }
      }
    }
    sections.push(...slices.filter(section => paths.some(file => section.startsWith('## ' + file + ':'))))
    const context = sections.join('\n\n')
    return context.length > 180000 ? context.slice(0, 180000) + '\n[Source pack truncated. Report omitted coverage.]' : context
  }
}

const src = fs.readFileSync(RUNNER, 'utf8').replace(/^export const meta/m, 'const meta')
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
let result, failed = null
try { result = await new AsyncFunction('args', src)(A) } catch (e) { failed = e }
fs.writeFileSync(path.join(ROUND, 'models.json'), JSON.stringify(ran, null, 1) + '\n')
if (failed) { say(`runner stopped: ${failed.message}`); process.exit(1) }
// A stage a model other than the requested one answered is named on the result, so a silent fallback shows.
const fellBack = Object.entries(ran).filter(([, v]) => v.answered_other).map(([label, v]) => ({ label, asked: v.requested_model, answered: v.answered_other }))
if (fellBack.length && result && typeof result === 'object') result = { ...result, answered_other: fellBack }
if (blockedRecords.size && !result?.stopped) {
  result = { ...result, stopped: `finder record unavailable: ${[...blockedRecords].sort().join(', ')}` }
}
console.log(JSON.stringify(result, null, 1))
