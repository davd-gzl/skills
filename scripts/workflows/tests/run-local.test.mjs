// node --test scripts/workflows/tests/run-local.test.mjs   (from the workspace root)
// Fixture CLI dispatch, policy refusals, and resume behavior.
import test from 'node:test'
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const HERE = path.dirname(new URL(import.meta.url).pathname)
const RUN_LOCAL = path.resolve(HERE, '..', 'run-local.mjs')
const REVIEW_PLAN = path.resolve(HERE, '..', '..', 'review-plan.py')
const PLAN_CONFIG = path.resolve(HERE, '..', 'review-pipeline.json')

// A workspace holding a stand-in opencode, its script body after the shebang, and a runner making one 'probe' call
// whose answer the runner's body returns; run(...flags) runs run-local.mjs on it.
const OK = 'echo \'{"type":"text","sessionID":"s","part":{"text":"{\\"ok\\":true}"}}\''
function workspace(ws, cli, body, { options = {}, config = {}, env = {} } = {}) {
  fs.writeFileSync(path.join(ws, 'opencode.json'), '{}\n')
  const bin = path.join(ws, 'bin'); fs.mkdirSync(bin)
  const bridge = path.join(bin, 'agent-os-fixture')
  const check = '[ "$RUN_LOCAL_TEST_BRIDGE" = 1 ] || exit 90'
  fs.writeFileSync(bridge, `#!/bin/sh
[ "$1" = model ] || exit 91
if [ -n "$WORKFLOW_TEST_MOUNTS" ]; then printf '%s\n' "$@" > "$WORKFLOW_TEST_MOUNTS"; fi
while [ "$#" -gt 0 ] && [ "$1" != -- ]; do shift; done
[ "$#" -gt 0 ] || exit 92
shift
export RUN_LOCAL_TEST_BRIDGE=1
exec "$@"
`, { mode: 0o755 })
  fs.writeFileSync(path.join(bin, 'opencode'), `#!/bin/sh\n${check}\n${cli}\n`, { mode: 0o755 })
  const events = [
    { type: 'thread.started', thread_id: 'fixture' },
    { type: 'item.completed', item: { type: 'agent_message', text: JSON.stringify({ ok: true }) } },
    { type: 'turn.completed' },
  ].map(e => JSON.stringify(e)).join('\n')
  fs.writeFileSync(path.join(bin, 'codex'), `#!/bin/sh
${check}
printf '%s\\n' '${events}'
`, { mode: 0o755 })
  const runner = path.join(ws, 'runner.js')
  fs.writeFileSync(runner, `const a = await agent('probe', ${JSON.stringify({ label: 'probe', schema: { type: 'object' }, ...options })})\n${body}\n`)
  const args = path.join(ws, 'args.json')
  fs.writeFileSync(args, JSON.stringify({ round_dir: path.join(ws, 'round'), scratch: path.join(ws, 'scratch'), ...config }))
  return (...flags) => spawnSync('node', [RUN_LOCAL, args, '--model', 'fake/model', ...flags, '--runner', runner],
    { env: { ...process.env, ...env, WORKSPACE_ROOT: ws, CODEX_HOME: ws, AGENT_OS_BIN: bridge,
      PATH: `${bin}:${process.env.PATH}` }, encoding: 'utf8' })
}

test('a runner saves a JSON file of its own into the round under a plain name, and no other path', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const run = workspace(ws, OK, `saveRound('packing.json', { finders: [{ label: 'find:b1:A' }] })
const refused = []
for (const name of ['../escape.json', 'sub/x.json', 'packing.txt']) { try { saveRound(name, {}) } catch { refused.push(name) } }
return { refused }`)
    const r = run()
    assert.equal(r.status, 0, r.stderr)
    assert.deepEqual(JSON.parse(r.stdout).refused, ['../escape.json', 'sub/x.json', 'packing.txt'])
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(ws, 'round', 'packing.json'), 'utf8')), { finders: [{ label: 'find:b1:A' }] })
    assert.ok(!fs.existsSync(path.join(ws, 'escape.json')))
    assert.deepEqual(fs.readdirSync(path.join(ws, 'round')).filter(f => f.endsWith('.new')), [], 'no temporary file is left')
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('an answer with no JSON the schema fits keeps its text in the round and names it', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const prose = 'echo \'{"type":"text","sessionID":"s","part":{"text":"all verdicts written to the file"}}\''
    const run = workspace(ws, prose, 'return a', { options: { schema: { type: 'object', required: ['verdicts'] } } })
    const r = run()
    assert.equal(r.status, 1)
    const dir = path.join(ws, 'round', 'unparsed')
    const [file] = fs.readdirSync(dir)
    assert.match(file, /^probe\.\d+\.txt$/)
    assert.equal(fs.readFileSync(path.join(dir, file), 'utf8'), 'all verdicts written to the file')
    assert.match(r.stderr, new RegExp(`its text is at ${path.join(dir, file).replace(/[.]/g, '\\.')}`))
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('under --cache an answer the CLI gave is marked live, and its replay is not', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    // A stand-in opencode that answers every call with one JSON object.
    const run = workspace(ws, OK, "return { live: !!(a && a[Symbol.for('run-local.live')]) }")
    for (const live of [true, false]) {
      const r = run('--cache')
      assert.equal(r.status, 0, r.stderr)
      assert.deepEqual(JSON.parse(r.stdout), { live })
      const call = JSON.parse(fs.readFileSync(path.join(ws, 'round', 'models.json'), 'utf8')).probe
      if (live) {
        assert.equal(call.attempts, 1)
        assert.ok(Number.isInteger(call.elapsed_ms) && call.elapsed_ms >= 0)
      } else {
        assert.equal(call.cached, true)
        assert.equal(call.elapsed_ms, undefined)
      }
    }
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a pinned adapter receives a structured request and preserves real attribution on a cache hit', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-adapter-test-'))
  try {
    const round = path.join(ws, 'round')
    const executable = path.join(ws, 'adapter')
    const mounts = path.join(ws, 'mounts.log')
    const pin = path.join(round, 'review-profile.json')
    const head = 'a'.repeat(40)
    const adapters = { fixture: { argv: [executable, 'literal $(unused)'], env: ['FIXTURE_API_KEY'] } }
    const run = workspace(ws, OK, "return { ...a, live: !!a[Symbol.for('run-local.live')] }", {
      options: { model: 'claude-fixture', effort: 'high', phase: 'Find' },
      config: { sha: head, stages: { review_adapters: adapters } },
      env: { WORKFLOW_TEST_MOUNTS: mounts, FIXTURE_API_KEY: 'fixture-model-key' },
    })
    fs.mkdirSync(round)
    fs.writeFileSync(pin, JSON.stringify({ version: 1, head, adapters }))
    const writeAdapter = generation => fs.writeFileSync(executable, `#!/usr/bin/env node
const fs = require('node:fs')
const request = JSON.parse(fs.readFileSync(0, 'utf8'))
if (process.env.RUN_LOCAL_TEST_BRIDGE !== '1') process.exit(91)
const text = JSON.stringify({generation: ${generation}, request, flag: process.argv[2]})
console.log(JSON.stringify({text, model: 'served-fixture', effort: 'medium', usage: {input_tokens: 19}, cost: 0}))
`, { mode: 0o755 })
    writeAdapter(1)
    for (const live of [true, false]) {
      const result = run('--harness', 'fixture', '--cache')
      assert.equal(result.status, 0, result.stderr)
      const { answered_other: swapped, ...out } = JSON.parse(result.stdout)
      if (live) assert.deepEqual(swapped, [{ label: "probe", asked: "claude-fixture", answered: ["served-fixture"] }], "the adapter answered by another model than asked")
      assert.deepEqual(out, {
        generation: 1, live, flag: 'literal $(unused)',
        request: { model: 'claude-fixture', effort: 'high', label: 'probe', phase: 'Find',
          prompt: 'probe\n\nEnd your answer with one JSON object matching this JSON Schema, and nothing after it:\n{"type":"object"}' },
      })
      const models = JSON.parse(fs.readFileSync(path.join(round, 'models.json'), 'utf8'))
      assert.equal(models.probe.model, 'served-fixture')
      assert.equal(models.probe.effort, 'medium')
      assert.equal(models.probe.cached, live ? undefined : true)
      if (live) assert.deepEqual(models.probe.usage, { input_tokens: 19 })
    }
    const options = fs.readFileSync(mounts, 'utf8').split('\n')
    const values = key => options.flatMap((option, i) => option === key ? [options[i + 1]] : [])
    assert.ok(values('--ro').includes(executable))
    assert.deepEqual(values('--env'), ['FIXTURE_API_KEY', 'GOFLAGS'])
    assert.ok(!options.includes('fixture-model-key'))
    writeAdapter(2)
    const changed = run('--harness', 'fixture', '--cache')
    assert.equal(changed.status, 0, changed.stderr)
    assert.equal(JSON.parse(changed.stdout).generation, 2)
    assert.equal(JSON.parse(changed.stdout).live, true)
    fs.writeFileSync(pin, JSON.stringify({ version: 1, head, adapters: { fixture: { argv: [executable] } } }))
    const mismatched = run('--harness', 'fixture')
    assert.equal(mismatched.status, 2)
    assert.match(mismatched.stderr, /must match the pinned review-profile/)
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a custom stage rejects a reviewed executable and redacts error output from an allowed adapter', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-adapter-test-'))
  try {
    const round = path.join(ws, 'round')
    const target = path.join(ws, 'target')
    const adapter = path.join(ws, 'link')
    const declared = { fixture: { argv: [adapter], env: ['FIXTURE_API_KEY'] } }
    const run = workspace(ws, OK, 'return a', {
      options: { harness: 'fixture' },
      config: { head_worktree: target, stages: { finder: { harness: 'fixture' }, review_adapters: declared } },
      env: { FIXTURE_API_KEY: 'fixture-model-key' },
    })
    fs.mkdirSync(round)
    fs.mkdirSync(target)
    fs.writeFileSync(path.join(round, 'review-profile.json'), JSON.stringify({ version: 1, adapters: declared }))
    const reviewedFile = path.join(target, 'adapter')
    const installedFile = path.join(ws, 'installed')
    for (const executable of [reviewedFile, installedFile]) {
      fs.writeFileSync(executable, '#!/bin/sh\nprintf failed-%s "$FIXTURE_API_KEY" >&2\nexit 7\n', { mode: 0o755 })
    }
    fs.symlinkSync(reviewedFile, adapter)
    const blocked = run()
    assert.equal(blocked.status, 2)
    assert.match(blocked.stderr, /executable must be outside review worktrees/)
    fs.unlinkSync(adapter)
    fs.symlinkSync(installedFile, adapter)
    const failed = run()
    assert.equal(failed.status, 1)
    assert.match(failed.stderr, /failed-\[redacted\]/)
    assert.doesNotMatch(failed.stderr, /fixture-model-key/)
    const args = path.join(ws, 'args.json')
    const descriptor = JSON.parse(fs.readFileSync(args, 'utf8'))
    const pin = path.join(round, 'review-profile.json')
    declared.fixture.argv.push(`--script=${reviewedFile}`)
    descriptor.stages.review_adapters = declared
    fs.writeFileSync(args, JSON.stringify(descriptor))
    fs.writeFileSync(pin, JSON.stringify({ version: 1, adapters: declared }))
    const reviewedDependency = run()
    assert.equal(reviewedDependency.status, 2)
    assert.match(reviewedDependency.stderr, /arguments must use dependencies outside review worktrees/)
    declared.fixture.argv.pop()
    fs.writeFileSync(pin, JSON.stringify({ version: 1, adapters: declared }))
    fs.writeFileSync(args, JSON.stringify({ ...descriptor, private_names: installedFile }))
    const privateFile = run()
    assert.equal(privateFile.status, 2)
    assert.match(privateFile.stderr, /cannot open the private-names list/)
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a completed finder keeps its empty record and restores it on a cache hit', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const answer = { candidates: [], unfinished: [] }
    const share = { model: 'fake/model', effort: 'low', skills: '1234567' }
    const event = JSON.stringify({ type: 'text', sessionID: 's', part: { text: JSON.stringify(answer) } })
    const providerCalls = path.join(ws, 'calls')
    const body = "return args.disclosure ? { ...a, stopped: 'disclosure' } : a"
    const run = workspace(ws, `printf call >> "${providerCalls}"\nprintf '%s\n' '${event}'`, body, {
      options: {
        schema: { type: 'object', required: ['candidates', 'unfinished'] },
        record: { path: 'candidates/find-1.json', share },
      },
    })
    const saved = path.join(ws, 'round', 'candidates', 'find-1.json')
    for (const phase of ['live', 'existing', 'missing']) {
      const expected = phase === 'existing' ? { ...answer, share, disk_record: true } : { ...answer, share }
      if (phase === 'existing') fs.writeFileSync(saved, JSON.stringify(expected))
      if (phase === 'missing') fs.unlinkSync(saved)
      const result = run('--cache')
      assert.equal(result.status, 0, result.stderr)
      assert.deepEqual(JSON.parse(result.stdout), answer)
      assert.deepEqual(JSON.parse(fs.readFileSync(saved, 'utf8')), expected)
    }
    assert.equal(fs.readFileSync(providerCalls, 'utf8'), 'call')
    fs.unlinkSync(saved)
    fs.symlinkSync(providerCalls, saved)
    const unavailable = run('--cache')
    assert.equal(unavailable.status, 0, unavailable.stderr)
    assert.deepEqual(JSON.parse(unavailable.stdout), { ...answer, stopped: 'finder record unavailable: probe' })
    const models = JSON.parse(fs.readFileSync(path.join(ws, 'round', 'models.json'), 'utf8'))
    assert.equal(models.probe.cached, true)
    const args = path.join(ws, 'args.json')
    fs.writeFileSync(args, JSON.stringify({ ...JSON.parse(fs.readFileSync(args, 'utf8')), disclosure: true }))
    const held = run('--cache')
    assert.equal(held.status, 0, held.stderr)
    assert.deepEqual(JSON.parse(held.stdout), { ...answer, stopped: 'disclosure' })
    assert.equal(fs.readFileSync(providerCalls, 'utf8'), 'call')
    assert.ok(fs.lstatSync(saved).isSymbolicLink())
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a single-harness review caps Go package jobs unless the caller overrides it', () => {
  for (const [GOFLAGS, expected] of [['', '-p=2'], ['-p=3 -mod=readonly', '-p=3 -mod=readonly']]) {
    const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
    try {
      const run = workspace(ws, `test "$GOFLAGS" = '${expected}' || exit 17\n${OK}`, 'return a', { env: { GOFLAGS } })
      const result = run()
      assert.equal(result.status, 0, result.stderr)
      assert.deepEqual(JSON.parse(result.stdout), { ok: true })
    } finally { fs.rmSync(ws, { recursive: true, force: true }) }
  }
})

test('workers can persist only their own review output and open the pinned profile read-only', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const slug = path.join(ws, 'reviews')
    const round = path.join(slug, '1-123456789')
    const profile = path.join(round, 'review-profile.json')
    const mounts = path.join(ws, 'mounts.log')
    fs.mkdirSync(round, { recursive: true })
    fs.writeFileSync(profile, '{}')
    const run = workspace(ws, OK, 'return a', {
      config: { round_dir: round }, env: { WORKFLOW_TEST_MOUNTS: mounts },
    })
    assert.equal(run().status, 0)
    const options = fs.readFileSync(mounts, 'utf8').split('\n')
    const values = key => options.flatMap((option, i) => option === key ? [options[i + 1]] : [])
    assert.ok(values('--rw').includes(round))
    assert.ok(!values('--rw').includes(slug))
    assert.ok(values('--ro').includes(profile))
    fs.unlinkSync(profile)
    fs.symlinkSync(mounts, profile)
    const blocked = run()
    assert.equal(blocked.status, 2)
    assert.match(blocked.stderr, /review-profile.json must be a regular file/)
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a waiting worker reports progress and stops reporting after it exits', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const hook = path.join(ws, 'short-interval.mjs')
    fs.writeFileSync(hook, `const set = globalThis.setInterval
globalThis.setInterval = (fn, ms) => set(fn, ms === 60000 ? 30 : ms)
`)
    const run = workspace(ws, `sleep 0.12\n${OK}`, 'return a', { env: { NODE_OPTIONS: `--import=${hook}` } })
    const r = run()
    assert.equal(r.status, 0, r.stderr)
    assert.match(r.stderr, /running probe for \d+ min/)
    assert.match(r.stderr.trim().split('\n').at(-1), /done probe/)
    assert.deepEqual(JSON.parse(r.stdout), { ok: true })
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

test('--keep-transcripts is refused before a CLI starts, with and without --sandbox', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    fs.writeFileSync(path.join(ws, 'opencode.json'), '{}\n')
    const args = path.join(ws, 'args.json')
    fs.writeFileSync(args, JSON.stringify({ round_dir: path.join(ws, 'round'), scratch: path.join(ws, 'scratch') }))
    for (const flags of [[], ['--sandbox']]) {
      const r = spawnSync('node', [RUN_LOCAL, args, ...flags, '--keep-transcripts', '--model', 'fake/model'],
        { env: { ...process.env, WORKSPACE_ROOT: ws }, encoding: 'utf8' })
      assert.equal(r.status, 2, r.stderr)
      assert.match(r.stderr, /--keep-transcripts is unavailable because stage isolation is always on/)
    }
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('the launch default and a harness-only scope or preset agree with dispatch', () => {
  const rows = [
    { fallback: 'codex', expected: 'codex' },
    { fallback: 'opencode', scope: 'codex', expected: 'codex' },
    { fallback: 'opencode', scope: 'claude', preset: 'codex', expected: 'codex' },
    { fallback: 'codex', scope: 'opencode', expected: 'opencode' },
  ]
  for (const { fallback, scope, preset, expected } of rows) {
    const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
    try {
      const stages = JSON.parse(fs.readFileSync(PLAN_CONFIG, 'utf8'))
      if (scope) (stages.scope_stages.lean ||= {}).finder = { harness: scope }
      if (preset) stages.presets.standard.finder = { ...stages.presets.standard.finder, harness: preset }
      const config = path.join(ws, 'pipeline.json')
      fs.writeFileSync(config, JSON.stringify(stages))
      const material = path.join(ws, 'material.json')
      fs.writeFileSync(material, JSON.stringify({ files: 1, added_lines: 8, deleted_lines: 0, prose_lines: 0 }))
      const risk = path.join(ws, 'risk.json')
      fs.writeFileSync(risk, JSON.stringify({ files: [{ path: 'change.js', kind: 'code', added: 8, deleted: 0 }] }))
      const run = workspace(ws, OK, 'return a', {
        options: { harness: preset || scope },
        config: { stages, scope: 'lean', preset: 'standard' },
      })
      const plan = spawnSync(REVIEW_PLAN, ['--config', config, '--scope', 'lean', '--model', 'fake/model', '--harness', fallback,
        '--material', material, '--risk', risk], { env: { ...process.env, WORKSPACE_ROOT: ws }, encoding: 'utf8' })
      assert.equal(plan.status, 0, plan.stderr)
      const rows = plan.stdout.split('\n')
      const target = `| fake/model | ${expected} |`
      assert.ok(rows.find(line => line.startsWith('| finder x') && line.includes(target)), plan.stdout)
      assert.ok(rows.find(line => line.startsWith('| 1 | find:') && line.includes(target)), plan.stdout)
      const dispatched = run('--harness', fallback)
      assert.equal(dispatched.status, 0, dispatched.stderr)
      const log = JSON.parse(fs.readFileSync(path.join(ws, 'round', 'models.json'), 'utf8'))
      assert.equal(log.probe.harness, expected)
      assert.equal(log.probe.model, 'fake/model')
    } finally { fs.rmSync(ws, { recursive: true, force: true }) }
  }
})

test('a missing host launcher stops a stage without starting its CLI', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const marker = path.join(ws, 'cli-executed')
    const run = workspace(ws, `touch "${marker}"\n${OK}`, 'return a')
    fs.rmSync(path.join(ws, 'bin', 'agent-os-fixture'))
    const r = run()
    assert.equal(r.status, 1, r.stderr)
    assert.match(r.stderr, /install the host launcher or set AGENT_OS_BIN/)
    assert.equal(fs.existsSync(marker), false)
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a stage whose reply holds no JSON answers with the file it was told to write, where this call wrote it', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const file = path.join(ws, 'round', 'verdicts', 'judge-g1.json')
    const prose = `mkdir -p "${path.dirname(file)}"; echo '{"verdicts":[],"other_bugs":[]}' > "${file}"\n` +
      'echo \'{"type":"text","sessionID":"s","part":{"text":"verdicts written to the file"}}\''
    const schema = { type: 'object', required: ['verdicts', 'other_bugs'] }
    const r = workspace(ws, prose, 'return a', { options: { schema, answer_file: file } })()
    assert.equal(r.status, 0, r.stderr)
    assert.deepEqual(JSON.parse(r.stdout), { verdicts: [], other_bugs: [] })
    assert.match(r.stderr, /its reply had no JSON, so its answer is the file it wrote/)
    // The reply itself is kept: a bug it named outside the file is not lost.
    const kept = fs.readdirSync(path.join(ws, 'round', 'unparsed'))
    assert.equal(fs.readFileSync(path.join(ws, 'round', 'unparsed', kept[0]), 'utf8'), 'verdicts written to the file')
    // A file an earlier call wrote, one dated in the future, and a link are no answer of this one.
    const proseOnly = 'echo \'{"type":"text","sessionID":"s","part":{"text":"prose"}}\''
    const again = () => workspace(fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-')), proseOnly, 'return a', { options: { schema, answer_file: file } })()
    fs.utimesSync(file, new Date(0), new Date(0))
    assert.equal(again().status, 1)
    fs.utimesSync(file, new Date(Date.now() + 3600e3), new Date(Date.now() + 3600e3))
    assert.equal(again().status, 1)
    const other = path.join(ws, 'other.json')
    fs.renameSync(file, other)
    fs.symlinkSync(other, file)
    fs.utimesSync(other, new Date(), new Date())
    assert.equal(again().status, 1)
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a dead stage logs its own error, not the WARNING lines its CLI opened with, and the record keeps it', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const run = workspace(ws, 'echo "WARNING: proceeding, even though we could not create PATH aliases: ' + 'x'.repeat(300) + '" >&2\necho "stream disconnected before completion" >&2\nexit 1', 'return a')
    const r = run()
    assert.equal(r.status, 1)
    assert.match(r.stderr, /died probe: rc 1 stream disconnected before completion/)
    assert.doesNotMatch(r.stderr, /PATH aliases/)
    assert.match(JSON.parse(fs.readFileSync(path.join(ws, 'round', 'models.json'), 'utf8')).probe.error, /stream disconnected/)
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})

test('a claude stage another model answered is named in its record, the log and the result', () => {
  const ws = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-test-'))
  try {
    const run = workspace(ws, OK, 'return { a }', { options: { harness: 'claude', model: 'claude-opus-5-5', schema: { type: 'object' } } })
    const reply = { result: '{"ok":true}', session_id: 's', usage: {}, modelUsage: { 'claude-opus-5-5': {}, 'claude-sonnet-5-5': {} } }
    fs.writeFileSync(path.join(ws, 'bin', 'claude'), `#!/bin/sh\n[ "$RUN_LOCAL_TEST_BRIDGE" = 1 ] || exit 90\ncat <<'EOF'\n${JSON.stringify(reply)}\nEOF\n`, { mode: 0o755 })
    const r = run('--harness', 'claude')
    assert.equal(r.status, 0, r.stderr)
    const probe = JSON.parse(fs.readFileSync(path.join(ws, 'round', 'models.json'), 'utf8')).probe
    assert.deepEqual([probe.requested_model, probe.answered, probe.answered_other], ['claude-opus-5-5', ['claude-opus-5-5', 'claude-sonnet-5-5'], ['claude-sonnet-5-5']])
    assert.match(r.stderr, /probe: asked claude-opus-5-5, answered by claude-sonnet-5-5/)
    assert.deepEqual(JSON.parse(r.stdout).answered_other, [{ label: 'probe', asked: 'claude-opus-5-5', answered: ['claude-sonnet-5-5'] }])
    // A replay under --cache records it as the live run did.
    for (const time of [1, 2]) {
      const c = run('--harness', 'claude', '--cache')
      assert.equal(c.status, 0, c.stderr)
      assert.deepEqual(JSON.parse(c.stdout).answered_other, [{ label: 'probe', asked: 'claude-opus-5-5', answered: ['claude-sonnet-5-5'] }], `run ${time}`)
    }
    assert.equal(JSON.parse(fs.readFileSync(path.join(ws, 'round', 'models.json'), 'utf8')).probe.cached, true)
  } finally { fs.rmSync(ws, { recursive: true, force: true }) }
})
