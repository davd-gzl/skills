// node --test scripts/workflows/tests/run-local.test.mjs   (from the workspace root)
// run-local.mjs's own refusals, checked before any CLI starts.
import test from 'node:test'
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const HERE = path.dirname(new URL(import.meta.url).pathname)
const RUN_LOCAL = path.resolve(HERE, '..', 'run-local.mjs')

// A workspace holding a stand-in opencode, its script body after the shebang, and a runner making one 'probe' call
// whose answer the runner's body returns; run(...flags) runs run-local.mjs on it.
const OK = 'echo \'{"type":"text","sessionID":"s","part":{"text":"{\\"ok\\":true}"}}\''
function workspace(ws, cli, body) {
  fs.writeFileSync(path.join(ws, 'opencode.json'), '{}\n')
  const bin = path.join(ws, 'bin'); fs.mkdirSync(bin)
  fs.writeFileSync(path.join(bin, 'opencode'), `#!/bin/sh\n${cli}\n`, { mode: 0o755 })
  const runner = path.join(ws, 'runner.js')
  fs.writeFileSync(runner, `const a = await agent('probe', { label: 'probe', schema: { type: 'object' } })\n${body}\n`)
  const args = path.join(ws, 'args.json')
  fs.writeFileSync(args, JSON.stringify({ round_dir: path.join(ws, 'round'), scratch: path.join(ws, 'scratch') }))
  return (...flags) => spawnSync('node', [RUN_LOCAL, args, '--model', 'fake/model', ...flags, '--runner', runner],
    { env: { ...process.env, WORKSPACE_ROOT: ws, PATH: `${bin}:${process.env.PATH}` }, encoding: 'utf8' })
}

test('under --cache an answer the CLI gave is marked live, and its replay is not', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    // A stand-in opencode that answers every call with one JSON object.
    const run = workspace(ws, OK, "return { live: !!(a && a[Symbol.for('run-local.live')]) }")
    for (const live of [true, false]) {
      const r = run('--cache')
      assert.equal(r.status, 0, r.stderr)
      assert.deepEqual(JSON.parse(r.stdout), { live })
    }
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a stage the network dropped runs again once it is back, and dies at once under --net-wait-min 0', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    // A stand-in opencode offline on its first call, answering on the next.
    const seen = path.join(ws, 'seen')
    const net = workspace(ws, `if [ ! -e ${seen} ]; then touch ${seen}; echo 'getaddrinfo EAI_AGAIN api.example' >&2; exit 1; fi\n${OK}`, 'return a')
    const run = wait => net('--net-wait-min', wait)
    const back = run('0.001')
    assert.equal(back.status, 0, back.stderr)
    assert.deepEqual(JSON.parse(back.stdout), { ok: true })
    assert.match(back.stderr, /offline probe: getaddrinfo EAI_AGAIN/)
    fs.rmSync(seen)
    const off = run('0')
    assert.equal(off.status, 1, off.stderr)
    assert.match(off.stderr, /died probe: rc 1 getaddrinfo EAI_AGAIN/)
    const bad = run('soon')
    assert.equal(bad.status, 2, bad.stderr)
    assert.match(bad.stderr, /--net-wait-min takes the minutes/)
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('--keep-transcripts beside --sandbox is refused whatever CLI the round runs on', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    fs.writeFileSync(path.join(ws, 'opencode.json'), '{}\n')
    const args = path.join(ws, 'args.json')
    fs.writeFileSync(args, JSON.stringify({ round_dir: path.join(ws, 'round'), scratch: path.join(ws, 'scratch') }))
    for (const model of ['openai/gpt-5', 'claude-opus-5-5']) {
      const r = spawnSync('node', [RUN_LOCAL, args, '--sandbox', '--keep-transcripts', '--model', model],
        { env: { ...process.env, WORKSPACE_ROOT: ws }, encoding: 'utf8' })
      assert.equal(r.status, 2, `${model}: ${r.stderr}`)
      assert.match(r.stderr, /--keep-transcripts keeps no session under --sandbox/, model)
    }
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})
