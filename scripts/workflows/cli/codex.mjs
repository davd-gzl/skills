// A configured Codex stage uses the same isolated checkout and output mounts as other external model CLIs.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import view from './view.mjs'

export function resultFromEvents(output) {
  let session = '', text = '', usage, servedModel, servedEffort, completed = false, failed = false
  const errors = []
  for (const line of output.trim().split('\n').filter(Boolean)) {
    let event
    try { event = JSON.parse(line) } catch {
      errors.push('invalid Codex JSON event')
      failed = true
      continue
    }
    if (event?.type === 'thread.started') session = event.thread_id || ''
    if (event?.type === 'turn.started' || event?.type === 'turn.completed') {
      if (typeof event.model === 'string' && event.model) servedModel = event.model
      if (typeof event.reasoning_effort === 'string' && event.reasoning_effort) servedEffort = event.reasoning_effort
    }
    if (event?.type === 'item.completed' && event.item?.type === 'agent_message') {
      if (completed || typeof event.item.text !== 'string') {
        failed = true
        errors.push('invalid Codex agent message')
      } else text = event.item.text
    }
    if (event?.type === 'turn.completed') {
      if (completed) { failed = true; errors.push('Codex completed more than one turn') }
      completed = true
      usage = event.usage
    }
    if (event?.type === 'turn.failed') { failed = true; errors.push(event.error?.message || 'Codex turn failed') }
    if (event?.type === 'error') errors.push(event.message || 'Codex reported an error')
  }
  if (!completed) errors.push('Codex did not complete a turn')
  if (!text.trim()) errors.push('Codex did not return a final message')
  return { session, text: completed && !failed ? text.trim() : '', usage, errors, ...(servedModel ? { servedModel } : {}), ...(servedEffort ? { servedEffort } : {}) }
}

export default function codex({ A, ROOT, DIRS, OUT, under, inOut, home, say, bin }) {
  const source = A.source_only === true
  const mounts = source ? ['--empty', ROOT] : view({ A, ROOT, DIRS, OUT, under, inOut, who: 'codex' })
  const auth = path.resolve(process.env.CODEX_HOME || home('.codex'), 'auth.json')
  const withAuth = !process.env.CODEX_API_KEY && fs.existsSync(auth)
  // Each stage's CODEX_HOME is a directory of its own in the scratch, outside the sandbox's /tmp home, where Codex
  // refuses to create its helper binaries and says so first on stderr, ahead of any real failure. Codex may update
  // file-backed credentials, so each home holds its own copy of auth.json, removed when the runner exits.
  const homes = path.join(path.resolve(A.scratch || os.tmpdir()), '.codex-homes')
  fs.mkdirSync(homes, { recursive: true, mode: 0o700 })
  const copies = []
  process.on('exit', () => { for (const copy of copies) fs.rmSync(copy, { force: true }) })
  const codexHome = label => {
    const d = path.join(homes, String(label).replace(/[^\w.-]/g, '_'))
    fs.mkdirSync(d, { recursive: true, mode: 0o700 })
    if (withAuth) {
      const copy = path.join(d, 'auth.json')
      fs.copyFileSync(auth, copy)
      fs.chmodSync(copy, 0o600)
      copies.push(copy)
    }
    return d
  }
  return {
    env: label => ({ ...process.env, CODEX_HOME: codexHome(label) }),
    box: () => [...mounts, '--rw', homes, '--ro', bin, '--env', 'CODEX_API_KEY', '--env', 'CODEX_HOME'],
    async call({ model, variant, label, body, opts, run }) {
      const effectiveEffort = variant || opts.effort
      say(`start ${label} on ${model}${effectiveEffort ? ' at ' + effectiveEffort : ''}`)
      const r = await run([
        '--ask-for-approval', 'never', 'exec', '--json', '--ephemeral', '--ignore-user-config',
        '--skip-git-repo-check', '--sandbox', source ? 'read-only' : 'workspace-write', '--model', model,
        '-c', 'shell_environment_policy.exclude=["CODEX_API_KEY"]',
        ...(source ? ['--disable', 'shell_tool', '--disable', 'multi_agent', '-c', 'web_search="disabled"'] : []),
        ...(effectiveEffort ? ['-c', `model_reasoning_effort=${JSON.stringify(effectiveEffort)}`] : []),
        ...(source ? [] : DIRS.flatMap(dir => ['--add-dir', dir])), '-',
      ], body)
      return { r, effectiveEffort, ...resultFromEvents(r.out) }
    },
  }
}
