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
