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
  let authMount = []
  if (!process.env.CODEX_API_KEY && fs.existsSync(auth)) {
    // Codex may update file-backed credentials. Keep the mounted copy local to this runner.
    const temporary = fs.mkdtempSync(path.join(os.tmpdir(), 'review-codex-auth-'))
    process.on('exit', () => fs.rmSync(temporary, { recursive: true, force: true }))
    const copy = path.join(temporary, 'auth.json')
    fs.copyFileSync(auth, copy)
    fs.chmodSync(copy, 0o600)
    authMount = ['--file', `${copy}:.codex/auth.json`]
  }
  return {
    env: () => process.env,
    box: () => [...mounts, '--ro', bin, '--env', 'CODEX_API_KEY', ...authMount],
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
