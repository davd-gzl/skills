// Runs scripts/workflows/review-pipeline.js unchanged, as run-local.mjs and the harness do, with agent() answered by a
// function the test hands in, so a test reads every prompt the runner built and every line it logged.
import fs from 'node:fs'
import path from 'node:path'

const HERE = path.dirname(new URL(import.meta.url).pathname)
export const RUNNER = path.resolve(HERE, '..', 'review-pipeline.js')

export const baseArgs = (extra = {}) => ({
  target: 'o/r#1', repo: 'o/r', sha: 'abc1234def', base_sha: 'def5678abc', head_worktree: '/w/head', base_worktree: '/w/base',
  round_dir: '/w/reviews/1-r/1-abc1234', scratch: '/w/s',
  skills: { planner: ['s.md'] },
  ...extra,
})

// answer(prompt, opts, n) returns what that agent returns; null is an agent that died, a throw one that threw. extra
// adds globals another runner reads, a sh() for one. slots, where set, makes parallel() one FIFO of that many slots, as
// run-local.mjs serves it.
export async function run(args, answer = () => null, src = fs.readFileSync(RUNNER, 'utf8'), extra = {}, slots = 0) {
  const calls = [], logs = []
  const agent = async (prompt, opts = {}) => { calls.push({ prompt, opts }); return answer(prompt, opts, calls.length) }
  let active = 0
  const queue = []
  const slot = f => !slots ? Promise.resolve().then(f) : new Promise((resolve, reject) => {
    const start = () => { active++; Promise.resolve().then(f).then(resolve, reject).finally(() => { active--; if (queue.length) queue.shift()() }) }
    active < slots ? start() : queue.push(start)
  })
  const parallel = fns => Promise.all(fns.map(f => slot(f).catch(() => null)))
  const pipeline = (xs, first, then) => Promise.all(xs.map(x => Promise.resolve().then(() => first(x)).catch(() => null)
    .then(r => then ? then(r, x) : r).catch(() => null)))
  const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
  const asBody = text => text.replace(/^export const meta/m, 'const meta')
  // workflow({scriptPath}) as the Workflow tool serves it: the child script runs and its return comes back.
  const workflow = async ref => new AsyncFunction(asBody(fs.readFileSync(ref.scriptPath, 'utf8')))()
  const result = await new AsyncFunction('args', 'agent', 'parallel', 'pipeline', 'log', 'phase', 'workflow', ...Object.keys(extra), asBody(src))(
    args, agent, parallel, pipeline, s => logs.push(String(s)), () => {}, workflow, ...Object.values(extra))
  return { result, calls, logs, by: label => calls.filter(c => c.opts.label === label) }
}
