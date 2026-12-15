import { execFileSync, spawn, spawnSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { isDeepStrictEqual } from 'node:util'
import codex from './cli/codex.mjs'

const ROOT = process.cwd()
const HERE = path.dirname(fileURLToPath(import.meta.url))
const SCRIPTS = path.dirname(HERE)
const RULES = path.join(SCRIPTS, '../review/orchestrator.md')
const [descriptor, model, effort, phase, bin, metricsFile, harness = 'codex', profileFile] = process.argv.slice(2)
const under = (dir, p) => dir === p || p.startsWith(dir + path.sep)
const home = p => path.join(os.homedir(), p)
const resolve = p => path.resolve(ROOT, p)
const readJSON = p => JSON.parse(fs.readFileSync(p, 'utf8'))
const git = (...args) => execFileSync('git', args, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }).trim()

function directory(p) {
  if (!p || !fs.statSync(resolve(p)).isDirectory()) throw Error('expected an existing directory in review args')
  if (fs.realpathSync(resolve(p)) !== resolve(p)) throw Error(`unexpected symlink in review directory ${p}`)
  return resolve(p)
}

function file(p, optional = false) {
  const full = resolve(p)
  const stat = fs.lstatSync(full, { throwIfNoEntry: false })
  if (!stat && optional) return null
  if (!stat?.isFile() || fs.realpathSync(full) !== full) throw Error(`expected a regular review file at ${p}`)
  return full
}

function roundBinary() {
  const candidates = [
    path.join(SCRIPTS, '../tools/target/release/round'),
    path.join(ROOT, 'skills/tools/target/release/round'),
    home('bin/round'),
  ]
  for (const candidate of candidates) {
    try {
      fs.accessSync(candidate, fs.constants.X_OK)
      if (fs.statSync(candidate).isFile()) return candidate
    } catch {}
  }
  throw Error('round is not built')
}

function assertRegularOutput(dir) {
  directory(dir)
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    if (entry.isFile()) continue
    if (entry.isDirectory()) {
      if (['candidates', 'verdicts', 'tests'].includes(entry.name)) {
        for (const child of fs.readdirSync(path.join(dir, entry.name), { withFileTypes: true })) {
          if (!child.isFile() && !child.isDirectory()) throw Error(`unexpected review output at ${entry.name}/${child.name}`)
        }
      }
      continue
    }
    throw Error(`unexpected review output at ${entry.name}`)
  }
}

function writeAtomic(destination, contents) {
  const parent = directory(path.dirname(destination))
  const staging = fs.mkdtempSync(path.join(parent, '.review-file.'))
  try {
    const output = path.join(staging, 'output')
    fs.writeFileSync(output, contents, { mode: 0o600 })
    fs.renameSync(output, destination)
  } finally {
    fs.rmSync(staging, { recursive: true, force: true })
  }
}

function checkDraft(A, round, checker, temporary, result, overviewPath, stagedOverview) {
  if (result?.stopped === 'disclosure') {
    const disclosure = readJSON(file(path.join(round, 'disclosure.json')))
    if (!Array.isArray(result.disclosure) || !result.disclosure.length ||
        !isDeepStrictEqual(disclosure.disclosures, result.disclosure)) throw Error('missing or invalid disclosure record')
    return
  }
  const parent = A.parent_round && directory(A.parent_round)
  const overview = file(overviewPath, true)
  const staged = !overview && file(stagedOverview, true)
  const rounds = parent ? [round, parent] : [round]
  for (const dir of rounds) {
    assertRegularOutput(dir)
    const checked = path.join(temporary, 'check.md')
    const options = ['check', dir, '--out', checked]
    if (overview || staged) options.push('--overview', overview || staged)
    if (A.private_names) options.push('--private', file(A.private_names))
    const run = spawnSync(checker, options, { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] })
    if (run.status !== 0) {
      process.stderr.write(run.stdout || '')
      process.stderr.write(run.stderr || '')
      throw Error('host round check failed')
    }
    writeAtomic(path.join(dir, 'check.md'), fs.readFileSync(checked))
  }
  if (staged) {
    try {
      fs.linkSync(staged, overviewPath)
    } catch (e) {
      if (e.code !== 'EEXIST') throw e
    }
    fs.unlinkSync(staged)
  }
}

function tokenCount(value) {
  return Number.isSafeInteger(value) && value >= 0 ? String(value) : 'unavailable'
}

function sandbox(args, input, env) {
  return new Promise(resolve => {
    const child = spawn(path.join(SCRIPTS, 'agent-sandbox.sh'), args, { cwd: ROOT, env })
    let out = '', err = '', overflow = false
    const maxOutput = 64 * 1024 * 1024
    child.stdout.setEncoding('utf8').on('data', chunk => {
      if (out.length + chunk.length > maxOutput) {
        overflow = true
        child.kill()
      } else if (!overflow) out += chunk
    })
    child.stderr.setEncoding('utf8').on('data', chunk => {
      if (err.length + chunk.length <= maxOutput) err += chunk
    })
    child.stdin.on('error', () => {})
    child.stdin.end(input)
    child.on('error', e => { err += e.message })
    child.on('close', code => resolve({ code: overflow ? null : code, out, err }))
  })
}

async function main(temporary) {
  const A = readJSON(descriptor)
  const round = directory(A.round_dir)
  const scratch = directory(A.scratch)
  const planning = phase === 'planning'
  const parent = !planning && A.parent_round && directory(A.parent_round)
  const out = parent || round
  if ([ROOT, scratch, os.homedir(), os.tmpdir()].some(dir => under(out, dir))) {
    throw Error(`review output would open a parent of the workspace, home or scratch at ${out}`)
  }
  if (parent && parent !== path.dirname(round)) throw Error('invalid parent_round for critical pass')
  if (fs.readdirSync(out, { withFileTypes: true, recursive: true }).some(entry => entry.isSocket())) {
    throw Error('review output contains a Unix socket')
  }

  const treeArgs = {
    scratch, sha: A.sha, base_sha: A.base_sha,
    private_names: A.private_names, toolchain_env: A.toolchain_env,
  }
  let prompt = fs.readFileSync(0, 'utf8')
  const head = directory(A.head_worktree)
  const base = directory(A.base_worktree)
  if (git('-C', head, 'rev-parse', 'HEAD') !== A.sha || git('-C', base, 'rev-parse', 'HEAD') !== A.base_sha) {
    throw Error('review trees disagree with the pinned head or merge base')
  }
  const reviewTrees = [head, base, A.head_nocomments].filter(Boolean)
  let spec
  if (harness !== 'codex') {
    const pin = file(profileFile)
    if (pin !== path.join(planning ? path.dirname(round) : out, 'review-profile.json') ||
        reviewTrees.some(tree => under(fs.realpathSync(tree), pin))) {
      throw Error('expected the pinned review profile beside this round')
    }
    const profile = readJSON(pin)
    const assignment = profile[phase]
    if (profile.version !== 1 || profile.head !== A.sha || assignment?.harness !== harness ||
        assignment.model !== model || (assignment.effort || '') !== effort || !Object.hasOwn(profile.adapters || {}, harness)) {
      throw Error(`pinned review profile disagrees with the ${phase} adapter assignment`)
    }
    spec = profile.adapters[harness]
  }
  if (planning) {
    const view = path.join(temporary, 'trees')
    fs.mkdirSync(view)
    execFileSync('bash', [path.join(HERE, 'review-trees.sh'), head, A.sha, A.base_sha, view], { stdio: ['ignore', 'ignore', 'inherit'] })
    treeArgs.head_worktree = path.join(view, 'head')
    treeArgs.base_worktree = path.join(view, 'base')
    prompt = prompt.replaceAll(A.head_worktree, () => treeArgs.head_worktree)
      .replaceAll(A.base_worktree, () => treeArgs.base_worktree)
  } else {
    treeArgs.head_worktree = head
    treeArgs.base_worktree = base
  }
  let checker, result
  const overviewPath = path.join(path.dirname(parent || round), 'overview.md')
  const stagedOverview = path.join(round, '.draft-overview.md')
  const supplied = [A.description_file, A.project_agents, A.project_rules?.master, A.risk_json].filter(Boolean).map(p => file(p))
  if (A.project_agents) {
    const context = file(path.join(path.dirname(A.project_agents), 'CONTEXT.md'), true)
    if (context) supplied.push(context)
  }
  if (A.forge_dir) {
    const forge = directory(A.forge_dir)
    const reads = planning ? ['pr.json', 'threads.json'] : ['pr.json', 'threads.json', 'checks.json', 'handover.json']
    supplied.push(...reads.map(name => file(path.join(forge, name))))
  }
  const toolMounts = []
  const addTool = name => toolMounts.push('--ro', path.join(SCRIPTS, name))
  if (!planning) {
    const relative = A.result_file || path.join(round, 'result.json')
    const resultFile = file(relative, !A.result_file && !!parent) || file(path.join(parent, 'result.json'))
    if (!under(out, resultFile)) throw Error('review result is outside its round')
    result = readJSON(resultFile)
    const profile = file(path.join(out, 'review-profile.json'), true)
    if (profile) toolMounts.push('--ro', profile)
    const overview = file(overviewPath, true)
    if (overview) supplied.push(overview)
    else prompt += `\nIf the round calls for a new overview, write it to ${stagedOverview}. The host installs it at ${overviewPath}; report the final path. Pass --overview ${stagedOverview} when checking a new overview.\n`
    checker = roundBinary()
    addTool('round')
    addTool('prose-check.py')
    const sandboxChecker = path.join(temporary, 'round')
    fs.copyFileSync(checker, sandboxChecker)
    fs.chmodSync(sandboxChecker, 0o700)
    toolMounts.push('--file', `${sandboxChecker}:bin/round`)
  }
  if (A.project_agents) prompt += `\nProject instructions: ${A.project_agents}\n`
  if (A.project_rules?.master) prompt += `\nProject draft rules: ${A.project_rules.master}\n`
  prompt += `\nRun any reviewed-tree command through ${path.join(SCRIPTS, 'review-sandbox')}. Set WORKSPACE_ROOT to ${ROOT}, REVIEW_ROUND_DIR to ${round}, and REVIEW_SCRATCH to a directory under the workspace's .worktrees/.\n`
  if (!planning) {
    prompt += `\nPinned head: ${A.pr_head || A.sha}. The host runs the private-name check. Run round check without --private inside this process.\n`
  }
  const instructions = fs.readFileSync(RULES, 'utf8')
  const body = `${instructions}\n\n## Launch\n\n${prompt}`
  const DIRS = [treeArgs.head_worktree, treeArgs.base_worktree, out]
  const inOut = d => under(out, d)
  const context = { A: treeArgs, ROOT, DIRS, OUT: [out], under, inOut,
    say: message => console.error(`review-orchestrator: ${message}`) }
  const cli = harness === 'codex' ? codex({ ...context, home, bin })
    : (await import('./cli/adapter.mjs')).default({ ...context, spec, who: harness, phase, reviewTrees })
  const mounts = [...cli.box(), ...toolMounts, ...supplied.flatMap(p => ['--ro', p])]
  if (A.private_names) {
    const list = file(A.private_names)
    for (let i = 0; i < mounts.length; i += 2) {
      if (['--ro', '--rw', '--tmp'].includes(mounts[i]) && under(fs.realpathSync(mounts[i + 1]), list)) {
        throw Error('the orchestrator sandbox would open the private-names list')
      }
    }
  }
  const run = (flags, input) => sandbox([...mounts, '--', cli.bin || bin, ...flags], input, cli.env(phase))
  const started = performance.now()
  const response = await cli.call({ model, label: phase, body, opts: { effort }, run })
  const elapsed = Math.round(performance.now() - started)
  if (response.r.code !== 0 || !response.text) {
    process.stderr.write(response.r.err)
    throw Error(`${harness} returned no valid report (${response.errors.join('; ') || 'sandbox exited unsuccessfully'})`)
  }
  if (!planning) checkDraft(A, round, checker, temporary, result, overviewPath, stagedOverview)
  if (metricsFile) {
    const reportedEffort = response.servedEffort || response.effectiveEffort
    writeAtomic(metricsFile, JSON.stringify({
      model: response.servedModel || model, harness, phase, elapsed_ms: elapsed, attempts: 1,
      ...(reportedEffort ? { effort: reportedEffort } : {}),
      ...(response.usage && !Array.isArray(response.usage) && typeof response.usage === 'object' ? { usage: response.usage } : {}),
      ...(Number.isFinite(response.cost) ? { cost: response.cost } : {}),
    }) + '\n')
  }
  const { input_tokens, cached_input_tokens, output_tokens } = response.usage || {}
  const cost = Number.isFinite(response.cost) ? response.cost : 'unavailable'
  process.stdout.write(`${response.text}\nCost: ${cost}, input ${tokenCount(input_tokens)}, cached input ${tokenCount(cached_input_tokens)}, output ${tokenCount(output_tokens)}\n`)
}

const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'review-orchestrator-'))
// The shared sandbox view can exit on invalid input before it launches the model.
process.on('exit', () => fs.rmSync(temporary, { recursive: true, force: true }))
try {
  await main(temporary)
} catch (error) {
  console.error(`review-orchestrator: ${error.message}`)
  process.exitCode = 1
}
