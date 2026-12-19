// node --test scripts/workflows/tests/review-pipeline.test.mjs   (from the workspace root)
// review-pipeline.js through tests/harness.mjs, with review-pipeline.json as args.stages.
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { run, baseArgs } from './harness.mjs'

const HERE = path.dirname(new URL(import.meta.url).pathname)
const SRC = fs.readFileSync(path.resolve(HERE, '..', 'review-pipeline.js'), 'utf8')
// The config as it ships with the normal scope's angles, as setup writes them, one finder a bundle; CFG sets
// finder.second, the pair shape and its cross-family finder the mechanics below exercise.
const SHIPPED = (scope = 'normal') => { const c = JSON.parse(fs.readFileSync(path.resolve(HERE, '..', 'review-pipeline.json'), 'utf8')); c.finder.angles = [...c.finder.scopes[scope]]; return c }
// Every preset at scale 1 too, so those mechanics read the same bundles whatever the importance word.
const CFG = () => { const c = SHIPPED(); c.finder.second = true; for (const p of Object.values(c.presets)) if (p.finder && p.finder.bundle_scale) p.finder.bundle_scale = 1; return c }
// The critical preset's stages as setup writes them: no scope's angles, which the runner would join to its empty list.
const NO_SCOPE = () => { const c = CFG(); delete c.finder.angles; return c }
// Tests of the reflector's prompt and retries require a call even on empty input.
const reflecting = () => { const stages = CFG(); stages.reflector.always = true; return stages }
const HOT_A = { risk: { hot: ['pkg/a.go'], warm: [], cold: [] } }
// r.by(label) matches a label without the @<model>/<effort> it ends on.
const go = (args, answer, extra = {}) => run(args, answer, SRC, extra).then(r => ({ ...r, by: label => r.calls.filter(c => nameOf(c.opts) === label) }))

const MATERIAL = { files: 2, added_lines: 40, deleted_lines: 5, test_files: 0, prose_lines: 0, doc_files: 0, page_files: 0, rollout_files: 0 }
const nargs = (o = {}) => baseArgs({ stages: CFG(), preset: 'standard', material: MATERIAL, file_lines: { 'pkg/a.go': 20, 'pkg/b.go': 20 },
  diff_file: '/s/diff.md', diff_file_blank: '/s/diff-blank.md', head_nocomments: '/s/head-nocomments', risk_file: '/s/risk.md', ...o })
const cand = (o = {}) => ({ file: 'pkg/a.go', line: 10, angle: 'A', summary: 's', quote: 'x := y[i]', mechanism: 'm', trigger: 't', failure_scenario: 'f', verify_by: 'go test ./pkg', band: 'Warning', fix_kind: 'code', ...o })
// The finder of job n, whose label names its bundle and slot, not its number: find#3 matches it by the prompt's own line.
const jobOf = (p, o) => { const m = /You are finder (\d+) of this round/.exec(p); return /^find:/.test(o.label) && m ? `find#${m[1]}` : null }
const SETTLED = { file: 'pkg/a.go', line: 1, angle: 'A', summary: 'holds', settled_by: 'a read of the guard' }
// An answer per label: a key matches its label exactly, a finder's job as find#<n>, or every label it opens where it
// ends on *.
// A label without the @<model>/<effort> it ends on, which one test pins.
const nameOf = o => o.label.replace(/@[^@]*$/, '')
const ans = (over = {}) => (p, o, n) => {
  for (const [k, f] of Object.entries(over)) if (nameOf(o) === k || jobOf(p, o) === k || (k.endsWith('*') && nameOf(o).startsWith(k.slice(0, -1)))) return typeof f === 'function' ? f(p, o, n) : f
  if (/^find:/.test(o.label)) return { candidates: [], unfinished: [], dropped: [SETTLED] }
  if (nameOf(o) === 'reflect') return { other_bugs: [] }
  if (o.label.startsWith('judge')) return { verdicts: [] }
  return 'done'
}
const finds = r => r.calls.filter(c => /^find:/.test(c.opts.label)).map(c => ({ ...c, opts: { ...c.opts, label: nameOf(c.opts) } }))
const judges = r => r.calls.filter(c => /^judge/.test(c.opts.label)).map(c => nameOf(c.opts))
// The Disk retry level a judge's prompt opens on, 0 where it has none.
const level = p => Number((/Disk retry (\d+)\./.exec(p) || [])[1] || 0)
// A verdict per candidate the prompt lists; state may be a function of the candidate's file, a batch spanning files.
const echo = st => p => ({ verdicts: [...p.matchAll(/Candidate #(\d+): ([^:]+):(\d+)/g)].map(m => [m, typeof st === 'function' ? st(m[2]) : st]).map(([m, state]) => ({ index: +m[1], state, band: 'Warning', file: m[2], line: +m[3], tldr: 't', details: 'd', how: 'unit test', where: 'head and merge base', head: 'FAIL', refuted_by: state === 'REFUTED' ? 'a.go:3 `if i < len(y)`' : '', repro_path: '', base_behaves_the_same: false })) })
const sizes = o => ({ file_lines: o })

test('a source-only judge reads the candidates merged into its own, a disclosure mark included', async () => {
  const r = await go(nargs({ stages: SHIPPED(), source_only: true }), ans({
    'find#1': { candidates: [cand({ line: 10 }), cand({ line: 30, angle: 'B', mechanism: 'the same cap, reworded', disclosure: true })], unfinished: [] },
    reflect: { groups: [[{ index: 1, file: 'pkg/a.go', line: 10 }, { index: 2, file: 'pkg/a.go', line: 30 }]], other_bugs: [] },
    'judge*': echo('CONFIRMED'),
  }), { sourceReviewContext: () => 'Pinned fixture source', sourceReviewRecord: () => {} })
  const p = r.calls.find(c => /^judge/.test(nameOf(c.opts))).prompt
  assert.match(p, /Candidate #1: pkg\/a\.go:10 [^\n]*\nAlso raised as #2 pkg\/a\.go:30: s \(marked a disclosure/)
})

test('source-only preserves A and B, the independent route and a pending check without run claims', async () => {
  const stages = SHIPPED()
  stages.cross_family = { model: 'mistral-large-4-0', harness: 'vibe' }
  const records = new Map()
  const r = await go(nargs({ stages, source_only: true, critical_path: true }), ans({
    'find#1': { candidates: [cand({ verify_by: 'Evidence of the resulting value' })], unfinished: [], walked: ['pkg/a.go', 'pkg/b.go'] },
    'judge*': echo('CONFIRMED'),
  }), { sourceReviewContext: () => 'Pinned fixture source', sourceReviewRecord: (name, answer) => records.set(name, answer) })
  assert.equal(r.result.source_only, true)
  assert.equal(r.result.plausible, 1)
  assert.equal(r.result.stopped, null)
  assert.ok(finds(r).some(c => c.opts.model === 'mistral-large-4-0'))
  assert.ok(finds(r).every(c => /Walk A .* then B/.test(c.prompt)))
  assert.ok(r.calls.every(c => c.prompt.includes('Pinned fixture source') && !c.prompt.includes('build each artifact')))
  const verdicts = [...records.values()].flatMap(record => record.verdicts || [])
  assert.equal(verdicts.length, 2)
  assert.ok(verdicts.every(v => v.state === 'PLAUSIBLE' && v.head === '' && v.base === ''))
})

test('a live run saves its packing before any agent starts, the bundles and finders a plan prints', async () => {
  const events = [], saved = []
  const answer = (p, o, n) => { events.push('agent'); return ans()(p, o, n) }
  const r = await go(nargs(), answer, { saveRound: (name, value) => { events.push('save'); saved.push([name, value]) } })
  assert.deepEqual(saved.map(([name]) => name), ['packing.json'])
  assert.equal(events[0], 'save', 'written before the first agent')
  const packing = saved[0][1]
  assert.equal(packing.sha, nargs().sha)
  assert.deepEqual(packing.finders.map(f => f.label).sort(), finds(r).map(c => c.opts.label).sort(), 'the labels the log names')
  const plan = await go(nargs({ plan_only: true }), ans())
  assert.deepEqual(packing.bundles, plan.result.bundles, 'the bundles a plan prints')
  assert.deepEqual(packing.finders, plan.result.finders)
})

test('a change under the bundle cap is one bundle read by one finder carrying framings A then B at every split; finder.second gives two; no planner runs', async () => {
  const r = await go(nargs(), ans())
  assert.deepEqual(finds(r).map(c => c.opts.label), ['find:pkg:A-lines+removed', 'find:pkg:B-reach'])
  assert.equal(r.calls.filter(c => c.opts.label === 'planner').length, 0)
  assert.match(finds(r)[0].prompt, /Your framing: What the change does wrong/)
  assert.match(finds(r)[1].prompt, /Your framing: Who the change reaches/)
  assert.match(finds(r)[0].prompt, /Another finder reads these files: walk them whole on your own framing/)
  for (const preset of ['light', 'standard', 'heavy']) {
    const one = await go(nargs({ stages: SHIPPED(), preset }), ans())
    assert.deepEqual(finds(one).map(c => c.opts.label), ['find:pkg:AB-lines+removed+reach'], preset)
    assert.match(finds(one)[0].prompt, /What the change does wrong[\s\S]*Then: Who the change reaches/)
  }
})

test('claims and rendered-page finders use an independent profile and record their routed launch', async () => {
  const stages = SHIPPED('full')
  Object.assign(stages.finder, { model: 'code-model', harness: 'opencode', variants: ['high'] })
  const args = nargs({ material: { ...MATERIAL, page_files: 1, doc_files: 1 },
    file_lines: { 'pkg/a.go': 20, 'docs/x.md': 5 } })
  const defaultRun = await go({ ...args, stages: structuredClone(stages) }, ans())
  const defaultPlan = await go({ ...args, stages: structuredClone(stages), plan_only: true }, ans())
  assert.equal(defaultPlan.result.finders.filter(f => f.launch).length, 0)
  assert.deepEqual(finds(defaultRun).map(c => [c.opts.model, c.opts.effort]),
    [['code-model', 'high'], ['code-model', 'high'], ['code-model', 'high']])

  stages.content_finder = { model: 'codex-light', harness: 'codex', effort: 'low', variants: ['low', 'medium'] }
  const run = await go({ ...args, stages: structuredClone(stages) }, ans())
  const plan = await go({ ...args, stages: structuredClone(stages), plan_only: true }, ans())
  const launch = ({ model, harness, effort, variants }) => ({ model, harness, effort, variants })
  assert.deepEqual(plan.result.finders.map(f => f.label), defaultPlan.result.finders.map(f => f.label))
  assert.deepEqual(plan.result.bundles, defaultPlan.result.bundles)
  assert.equal(plan.calls.length, 0)
  for (const finder of plan.result.finders.filter(f => f.kind !== 'code')) {
    assert.deepEqual(finder.launch, stages.content_finder)
    const call = run.by(finder.label)[0]
    assert.deepEqual(launch(call.opts), finder.launch)
    assert.match(call.prompt, /"model":"codex-light","effort":"low"/)
  }
  assert.deepEqual(launch(finds(run)[0].opts),
    { model: 'code-model', harness: 'opencode', effort: 'high', variants: ['high'] })
})

test('a content finder with its own effort inherits the route and caps its effort for docs-only changes', async () => {
  const stages = SHIPPED('full')
  Object.assign(stages.finder, { model: 'finder-model', harness: 'codex', variants: ['high', 'max'] })
  stages.content_finder = { effort: 'max' }
  const args = nargs({ stages, material: { ...MATERIAL, page_files: 1, doc_files: 1 },
    file_lines: { 'docs/x.md': 5 } })
  const plan = await go({ ...args, plan_only: true }, ans())
  assert.deepEqual(plan.result.finders.map(f => [f.kind, f.launch]),
    [['claims', { model: 'finder-model', harness: 'codex', effort: 'high', variants: ['high', 'max'] }]])
  const run = await go(args, ans())
  assert.deepEqual(finds(run).map(c => [c.opts.label, c.opts.effort]), [['find:all:claims', 'high']])
})

test('the importance word scales the bundles, light all of finder.bundle_lines, standard half and heavy a quarter', async () => {
  const three = sizes({ 'a/x.go': 80, 'b/y.go': 80, 'c/z.go': 80 })
  const count = async preset => finds(await go(nargs({ stages: SHIPPED(), preset, ...three }), ans())).length
  assert.deepEqual([await count('light'), await count('standard'), await count('heavy')], [1, 2, 3], '240 lines at 400, 200 and 100')
})

test('temperature widens cold and warm focuses without changing complexity or critical-path checks', async () => {
  const stages = SHIPPED()
  stages.finder.effort = 'xhigh'
  const file_lines = { 'hot/a.go': 80, 'hot/b.go': 80, 'warm/a.go': 80, 'warm/b.go': 80,
    'cold/a.go': 130, 'cold/b.go': 130, 'cold/a_test.go': 600 }
  const risk = { hot: ['hot/a.go', 'hot/b.go'], warm: ['warm/a.go', 'warm/b.go'],
    cold: ['cold/a.go', 'cold/b.go', 'cold/a_test.go'] }
  const r = await go(nargs({ stages, preset: 'heavy', plan_only: true, critical_path: true, file_lines, risk }), ans())
  const hotConfig = await go(nargs({ stages, preset: 'heavy', plan_only: true,
    file_lines: { 'cold/a.go': 130, 'cold/app.toml': 2 },
    file_kinds: { 'cold/app.toml': 'config' },
    risk: { hot: ['cold/app.toml'], cold: ['cold/a.go'] } }), ans())
  assert.deepEqual(hotConfig.result.bundles.map(b => [b.temperature, b.line_limit, b.critical]), [['cold', 400, true]])
  const nearby = await go(nargs({ stages, preset: 'heavy', plan_only: true,
    file_lines: { 'pkg/a.go': 80, 'pkg/b.go': 80, 'pkg/c.go': 3 },
    risk: { hot: ['pkg/a.go', 'pkg/b.go'], cold: ['pkg/c.go'] } }), ans())
  assert.deepEqual(nearby.result.bundles.map(b => [b.files, b.line_limit]), [
    [['pkg/a.go', 'pkg/c.go'], 100], [['pkg/b.go'], 100],
  ])
  assert.deepEqual(r.result.bundles.map(b => [b.temperature, b.line_limit, b.code_lines, b.effort, b.critical]), [
    ['hot', 100, 80, 'xhigh', true],
    ['hot', 100, 80, 'xhigh', true],
    ['warm', 200, 160, 'xhigh', true],
    ['cold', 400, 260, 'xhigh', true],
  ])
  assert.deepEqual(r.result.bundles[3].files, ['cold/a.go', 'cold/b.go', 'cold/a_test.go'])
  assert.equal(r.calls.length, 0)
})

test('a guarantee has one primary owner across bundles and the plan launches no extra finder', async () => {
  const stages = CFG()
  stages.finder.bundle_lines = 100
  stages.cross_family = { model: 'mistral-large-4-0' }
  const base = { stages, file_lines: { 'store/a.go': 80, 'load/b.go': 80 } }
  const files = ['store/a.go', 'load/b.go']
  const guarantee = { id: 'reload', statement: 'Loaded state preserves the stored value',
    files, evidence: 'Compare the write and reload paths', requires_run: false, independent: true }
  const proofs = [
    { tool: 'Z3', obligation: 'Preserve the object key', assumptions: 'Unique object keys', coverage: 'partial' },
    { tool: 'tminus', obligation: 'Preserve the value across restart', assumptions: 'Store contract matches the implementation', coverage: 'full' },
  ]
  const runCheck = { ...guarantee, id: 'restart', requires_run: true, evidence: 'Passing restart test', formal_proof: proofs }
  const args = nargs({ ...base, guarantees: [guarantee, runCheck] })
  const plan = await go({ ...args, plan_only: true }, ans())
  const owner = plan.result.finders.find(f => f.guarantees)
  assert.equal(plan.calls.length, 0)
  assert.equal(plan.result.finders.length, 8)
  assert.deepEqual(plan.result.finders.filter(f => f.guarantees), [owner])
  assert.equal(owner.slot, 'B')
  assert.equal(owner.xf, false)
  assert.deepEqual(owner.guarantees.map(g => g.bundles), [[1, 2], [1, 2]])
  assert.deepEqual(owner.guarantees[1].formal_proof, proofs)
  const second = owner.guarantees[0].second
  assert.equal(plan.result.finders.find(f => f.job === owner.guarantees[0].second_job).label, second)
  const run = await go(args, ans({ [second]: {
    candidates: [], unfinished: [], walked: files,
    dropped: [{ ...SETTLED, file: files[1], angle: 'guarantee:reload', settled_by: 'The reader uses the same field' }],
  }, [owner.label]: {
    candidates: [],
    dropped: [
      { ...SETTLED, file: files[0], angle: 'guarantee:reload', settled_by: 'Writer and reader use the same field' },
      { ...SETTLED, file: files[0], angle: 'guarantee:restart' },
    ],
    unfinished: [{ angle: 'guarantee:restart', files, why: 'Needs the test' }],
    walked: files,
  } }))
  assert.equal(finds(run).filter(f => f.prompt.includes('You own these guarantees')).length, 1)
  assert.match(run.by(owner.label)[0].prompt, /Read store\/a.go, load\/b.go/)
  assert.match(run.by(second)[0].prompt, /Read these guarantees independently/)
  assert.match(run.by(second)[0].prompt, /Evidence \(read\): Compare the write and reload paths/)
  for (const label of [owner.label, second, 'reflect']) {
    const prompt = run.by(label)[0].prompt
    assert.match(prompt, /Formal proof options \(unrun\): Z3 \(partial coverage\): Preserve the object key/)
    assert.match(prompt, /tminus \(full coverage\): Preserve the value across restart/)
  }
  assert.deepEqual(run.result.guarantees.map(g => [g.id, g.status]), [['reload', 'settled'], ['restart', 'open']])
  assert.deepEqual(run.result.guarantees[1].formal_proof, proofs)
  const open = run.result.thin.filter(c => c.unit.startsWith('guarantee:'))
  assert.equal(open.length, 1)
  assert.match(open[0].why, /Evidence needed: Passing restart test/)
  assert.match(open[0].why, /assumptions: Unique object keys/)
  assert.match(run.by('reflect')[0].prompt, /guarantee:reload \(settled, Finder/)
  const partial = await go(args, ans({ [owner.label]: { candidates: [], unfinished: [], walked: [files[0]],
    dropped: [{ ...SETTLED, file: files[0], angle: 'guarantee:reload' }] } }))
  assert.equal(partial.result.guarantees[0].status, 'open')
  await assert.rejects(go({ ...args, guarantees: [guarantee, guarantee], plan_only: true }, ans()), /unique lowercase id/)
  await assert.rejects(go({ ...args, guarantees: [{ ...guarantee, files: ['absent.go'] }], plan_only: true }, ans()), /needs an anchor/)
  await assert.rejects(go({ ...args, guarantees: [{ ...runCheck, formal_proof: [{ ...proofs[0], coverage: 'unknown' }] }], plan_only: true }, ans()), /formal_proof needs an array/)
})

test('zones come first: a catalog section gathers its files across directories, small zones merge, a file no section holds takes its directory', async () => {
  const s = (name, files) => ({ name, files, lines: [`${name} breaks`] })
  const sections = { sections: [s('VM', ['vm/a.go', 'store/b.go']), s('P2P', ['p2p/c.go'])], unmapped: [] }
  const r = await go(nargs({ stages: SHIPPED(), preset: 'standard', sections, catalog: '/s/catalog.md', ...sizes({ 'p2p/c.go': 150, 'store/b.go': 90, 'vm/a.go': 90, 'zz/d.go': 30 }) }), ans())
  const files = finds(r).map(c => c.prompt.match(/Your files, in risk order, hot first: ([^\n]*)\./)[1].split(', ').sort())
  assert.deepEqual(files, [['store/b.go', 'vm/a.go'], ['p2p/c.go', 'zz/d.go']], 'VM first, in the catalog\'s order; P2P and the loose directory merge under 200')
  assert.match(finds(r)[1].prompt, /P2P:\n    - P2P breaks/, 'the second finder carries its zone\'s catalog lines')
  const big = { sections: [s('KEEP', ['k/a.go']), s('VM', ['vm/x/a.go', 'vm/x/b.go'])], unmapped: [] }
  const m = await go(nargs({ stages: SHIPPED(), preset: 'standard', sections: big, catalog: '/s/catalog.md', ...sizes({ 'k/a.go': 10, 'vm/x/a.go': 150, 'vm/x/b.go': 150 }) }), ans())
  assert.equal(finds(m).length, 2, 'a small zone merges into the first piece of a zone over the size')
})

test('a config-only or docs-only change gets one finder at most at high, and on full the claims finder alone', async () => {
  const xhigh = scope => { const c = SHIPPED(scope); c.finder.effort = 'xhigh'; return c }
  const conf = await go(nargs({ stages: xhigh(), file_lines: { 'deploy/app.toml': 30 }, file_kinds: { 'deploy/app.toml': 'config' } }), ans())
  assert.deepEqual(finds(conf).map(c => [c.opts.label, c.opts.effort]), [['find:all:AB-lines+removed+reach', 'high']])
  const adr = await go(nargs({ stages: xhigh('full'), material: { ...MATERIAL, doc_files: 1, page_files: 1 }, file_lines: { 'docs/adr/x.md': 60 } }), ans())
  assert.deepEqual(finds(adr).map(c => [c.opts.label, c.opts.effort]), [['find:all:claims', 'high']], 'one agent on a decision record')
  const mixed = await go(nargs({ stages: xhigh(), file_lines: { 'pkg/a.go': 20, 'pkg/app.toml': 10 }, file_kinds: { 'pkg/app.toml': 'config' } }), ans())
  assert.deepEqual(finds(mixed).map(c => c.opts.effort), ['xhigh'], 'config rides with code, the code keeps the word')
  assert.match(finds(mixed)[0].prompt, /Your files, in risk order, hot first: [^\n]*pkg\/app\.toml/, 'and its finder reads it')
  const hotConf = await go(nargs({ stages: SHIPPED(), file_lines: { 'pkg/a.go': 20, 'pkg/app.toml': 10 }, file_kinds: { 'pkg/app.toml': 'config' }, risk: { hot: ['pkg/app.toml'], warm: [], cold: [] } }), ans())
  assert.match(finds(hotConf)[0].opts.label, /\+bounds/, 'config the risk table ranks hot makes its bundle hot')
  const wf = await go(nargs({ stages: xhigh('full'), material: { ...MATERIAL, doc_files: 1, claim_files: ['.github/workflows/release.yml'] }, file_lines: { '.github/workflows/release.yml': 30 }, file_kinds: { '.github/workflows/release.yml': 'config' } }), ans())
  assert.ok(finds(wf).some(c => /^find:all:AB/.test(c.opts.label)), 'on full a config change keeps its finder beside the claims one')
})

test('the scope picks the angles: full adds craft to each code finder and a claims and a page finder; normal none of them', async () => {
  const normal = await go(nargs({ stages: SHIPPED() }), ans())
  assert.deepEqual(finds(normal).map(c => c.opts.label), ['find:pkg:AB-lines+removed+reach'])
  assert.doesNotMatch(finds(normal)[0].prompt, /craft/)
  const full = await go(nargs({ stages: SHIPPED('full'), material: { ...MATERIAL, page_files: 1, doc_files: 1 }, file_lines: { 'pkg/a.go': 20, 'docs/x.md': 5 } }), ans())
  assert.deepEqual(finds(full).map(c => c.opts.label), ['find:pkg:AB-lines+removed+reach+craft', 'find:all:claims', 'find:all:page'])
  assert.match(full.by('find:pkg:AB-lines+removed+reach+craft')[0].prompt, /The craft angle too, per craft\.md[\s\S]*Criticals and Warnings, likeliest first, then each Nit/)
})

test('the lean scope, laid over the stages from args.scope, keeps Criticals and Warnings alone; normal keeps the Nits a finder meets', async () => {
  const round = scope => go(nargs({ stages: SHIPPED(scope), scope }), ans())
  assert.match(finds(await round('lean'))[0].prompt, /Criticals and Warnings alone/)
  assert.match(finds(await round('normal'))[0].prompt, /then each Nit your walk met/)
})

test('past the cap the code splits by directory, merged in path order up to 400 lines, tests riding with their code; one directory over the cap splits by file', async () => {
  const r = await go(nargs(sizes({ 'a/x/x.go': 300, 'a/y/y.go': 90, 'b/z/z.go': 200, 'b/z/z_test.go': 500 })), ans())
  assert.deepEqual(finds(r).map(c => c.opts.label), ['find:a:A-lines+removed', 'find:a:B-reach', 'find:b-z:A-lines+removed', 'find:b-z:B-reach'], r.logs.join('\n'))
  assert.match(finds(r)[2].prompt, /Your files, in risk order, hot first: [^\n]*b\/z\/z_test\.go/)
  assert.ok(r.logs.some(l => /^split: 4 finders over 2 bundles of at most 400 lines of code/.test(l)), r.logs.join('\n'))
  const big = await go(nargs(sizes({ 'p/a.go': 300, 'p/b.go': 300, 'p/c.go': 300 })), ans())
  assert.equal(finds(big).length, 6, 'one package of 900 lines: three bundles of one file')
  const small = await go(nargs(sizes({ 'a/x.go': 150, 'b/y.go': 150, 'c/z.go': 90 })), ans())
  assert.deepEqual(finds(small).map(c => c.opts.label), ['find:root:A-lines+removed', 'find:root:B-reach'], 'under the cap, never split')
  const gen = await go(nargs({ ...sizes({ 'a/x.go': 300, 'a/x.pb.go': 300 }), file_kinds: { 'a/x.go': 'code', 'a/x.pb.go': 'generated' } }), ans())
  assert.equal(finds(gen).length, 2, 'a generated file counts toward no bundle')
  assert.doesNotMatch(finds(gen)[0].prompt, /x\.pb\.go/, 'and reaches no finder')
  const excl = await go(nargs({ ...sizes({ 'a/x.go': 300, 'tools/gen.go': 300 }), sections: { sections: [], excluded: ['tools/gen.go'], unmapped: [] } }), ans())
  assert.equal(finds(excl).length, 2, 'a file only the catalog\'s Excluded owns counts toward no bundle')
  assert.doesNotMatch(finds(excl)[0].prompt, /tools\/gen\.go/, 'and reaches no finder')
})

test('+claims on the critical preset turns no code finder on', async () => {
  const stages = CFG()
  stages.finder = { ...stages.finder, angles: ['claims'] }
  const r = await go(nargs({ stages, preset: 'critical', topics: ['A holds'], topic_groups: [{ group: 'g', topics: ['A holds'] }] }), ans())
  assert.deepEqual(finds(r).filter(c => /^find:pkg:/.test(c.opts.label)).map(c => c.opts.label), [], 'no framing finder')
})

test('on a critical bundle B also checks the bounds against the catalog, and each finder has a cross-family twin on its framing that the reflector waits on; elsewhere framing A reads the catalog', async () => {
  const stages = CFG(); stages.cross_family = { model: 'mistral-large-4-0' }
  const sections = { sections: [{ name: 'VM', files: ['pkg/a.go'], lines: ['a cap one path skips'] }], unmapped: [] }
  const order = []
  const r = await go(nargs({ stages, critical_path: true, sections, catalog: '/s/catalog.md' }), ans({
    'find:pkg:mistral-A-lines+removed': async () => { await new Promise(res => setTimeout(res, 30)); order.push('xf'); return { candidates: [], unfinished: [], dropped: [SETTLED] } },
    reflect: () => { order.push('reflect'); return { other_bugs: [] } } }))
  assert.deepEqual(finds(r).map(c => [c.opts.label, c.opts.model]), [['find:pkg:A-lines+removed', undefined], ['find:pkg:B-reach+bounds+catalog', undefined], ['find:pkg:mistral-A-lines+removed', 'mistral-large-4-0'], ['find:pkg:mistral-B-reach+bounds+catalog', 'mistral-large-4-0']])
  assert.match(r.by('find:pkg:mistral-B-reach+bounds+catalog')[0].prompt, /Your framing: Who the change reaches[^\n]*also take the bound angle[\s\S]*- a cap one path skips/, 'a twin takes the framing, the bounds and the catalog of the finder it doubles')
  const b = r.by('find:pkg:B-reach+bounds+catalog')[0].prompt
  assert.match(b, /Your framing: Who the change reaches[^\n]*This bundle is on the critical path, so also take the bound angle\. 1\. List under bounds every bound/)
  assert.match(b, /each a question to ask of the changed code[\s\S]*under catalog_line:\n  - VM:\n    - a cap one path skips/)
  assert.doesNotMatch(r.by('find:pkg:A-lines+removed')[0].prompt, /a cap one path skips|check its bounds/, 'one catalog reader a bundle')
  assert.doesNotMatch(r.by('find:pkg:mistral-A-lines+removed')[0].prompt, /a cap one path skips/)
  assert.deepEqual(order, ['xf', 'reflect'], 'the reflector waits for every finder, the cross-family one included')
  const offCritical = await go(nargs({ stages }), ans())
  assert.deepEqual(finds(offCritical).map(c => c.opts.label), ['find:pkg:A-lines+removed', 'find:pkg:B-reach', 'find:pkg:mistral-A-lines+removed', 'find:pkg:mistral-B-reach'], 'every finder takes a twin')
  const oneXf = SHIPPED(); oneXf.cross_family = { model: 'mistral-large-4-0' }
  const shipped = await go(nargs({ stages: oneXf }), ans())
  assert.deepEqual(finds(shipped).map(c => [c.opts.label, c.opts.model]), [['find:pkg:AB-lines+removed+reach', undefined], ['find:pkg:mistral-AB-lines+removed+reach', 'mistral-large-4-0']], 'one finder a bundle takes one twin')
  const hot = await go(nargs({ risk: { hot: ['pkg/a.go'], warm: [], cold: [] } }), ans())
  assert.deepEqual(finds(hot).map(c => c.opts.label), ['find:pkg:A-lines+removed', 'find:pkg:B-reach+bounds'],'a hot file is critical; no cross-family model, no extra finder')
  assert.deepEqual(finds(hot).map(c => c.opts.effort), ['xhigh', 'xhigh'], 'hot code steps up')
  const word = SHIPPED(); word.finder.effort = 'xhigh'
  assert.deepEqual(finds(await go(nargs({ stages: word, ...HOT_A }), ans())).map(c => c.opts.effort), ['xhigh'], 'the effort word reaches every finder')
  const plain = await go(nargs({ sections, catalog: '/s/catalog.md' }), ans())
  assert.match(plain.by('find:pkg:A-lines+removed+catalog')[0].prompt, /- a cap one path skips/, 'a bundle off the critical path gets the catalog too')
  const light = await go(nargs({ stages: SHIPPED(), preset: 'light', sections, catalog: '/s/catalog.md' }), ans())
  assert.match(light.by('find:pkg:AB-lines+removed+reach+catalog')[0].prompt, /- a cap one path skips/)
})

test('light keeps one finder on a critical bundle; a bound listed twice is kept once; an unjudged round still stops on a disclosure', async () => {
  const light = await go(nargs({ stages: SHIPPED(), preset: 'light', critical_path: true }), ans())
  assert.deepEqual(finds(light).map(c => c.opts.label), ['find:pkg:AB-lines+removed+reach+bounds'])
  const bound = { file: 'pkg/a.go', line: 3, guards: 'cap' }
  const r = await go(nargs({ critical_path: true, skip_judges: true }), ans({ 'find:pkg:B-reach+bounds': { candidates: [cand({ disclosure: true })], unfinished: [], bounds: [bound, bound] } }))
  assert.deepEqual(r.result.bounds, [{ ...bound, reports: [{ finder: 2 }] }])
  assert.equal(r.result.stopped, 'disclosure')
  assert.ok(r.result.candidates.every(c => !c.disclosure || c.summary === undefined), 'a disclosure row carries no words')
})

test('a code file a finder never read goes to the reflector as unread', async () => {
  const walked = (w, o = {}) => ({ candidates: [], unfinished: [], dropped: [SETTLED], walked: w, ...o })
  const r = await go(nargs(), ans({ 'find:pkg:A-lines+removed': walked(['/w/h/pkg/a.go', '/w/h/pkg/xb.go']),
    'find:pkg:B-reach': walked(['pkg/a.go'], { unfinished: [{ angle: 'B', files: ['/w/h/pkg/b.go'], why: 'budget' }] }) }))
  const p = r.by('reflect')[0].prompt
  assert.match(p, /- A: pkg\/b\.go, no run of A read it/, 'xb.go is not b.go')
  assert.doesNotMatch(p, /no run of B read it/, 'a file named unfinished is not reported again')
  const none = await go(nargs(), ans({ 'find:pkg:A-lines+removed': { candidates: [], unfinished: [], dropped: [SETTLED] } }))
  assert.equal(none.by('reflect').length, 0, 'no known gap or grouping work')
})
const lead = (file, question) => ({ file, line: 1, question })
test('a lead the reflector settles or raises leaves thin, the settled one on the result with its line; one it leaves stays thin', async () => {
  const r = await go(nargs(), ans({ 'find:pkg:A-lines+removed': { candidates: [], unfinished: [], dropped: [SETTLED], leads: [lead('pkg/a.go', 'qa'), lead('pkg/b.go', 'qb'), lead('pkg/c.go', 'qc')] },
    reflect: { other_bugs: [{ file: 'pkg/b.go', line: 1, summary: 'n', check: 'go test ./pkg', lead: 'L2' }], settled: [{ lead: 'L1', why: 'pkg/a.go:1 `if x`' }] } }))
  assert.match(r.by('reflect')[0].prompt, /- L1, qa: pkg\/a\.go, a lead/)
  assert.deepEqual(r.result.thin.map(t => t.unit), ['qc'])
  assert.deepEqual(r.result.leads_settled.map(t => [t.unit, t.settled]), [['qa', 'pkg/a.go:1 `if x`']])
})
for (const bad of [{ line: '1' }, { file: '' }]) test(`a lead raised in an entry carrying ${JSON.stringify(bad)}, which reaches no judge, stays thin`, async () => {
  const r = await go(nargs(), ans({ 'find:pkg:A-lines+removed': { candidates: [], unfinished: [], dropped: [SETTLED], leads: [lead('pkg/a.go', 'qa'), lead('pkg/b.go', 'qb')] },
    reflect: { other_bugs: [{ file: 'pkg/b.go', line: 1, summary: 'n', check: 'c', lead: 'L2', ...bad }] } }))
  assert.ok(r.result.thin.map(t => t.unit).includes('qb'), 'lead L2 vanished: off thin and judged by no one')
})

test('a cross-family finder that returns nothing after its retry leaves a thin cell naming its model, its error and its bundle', async () => {
  const stages = CFG(); stages.cross_family = { model: 'mistral-large-4-0' }
  const r = await go(nargs({ stages, critical_path: true }), ans({ 'find:pkg:mistral-A-lines+removed': () => { throw new Error('404 model_not_found') } }))
  assert.equal(r.by('find:pkg:mistral-A-lines+removed').length, 2, 'it runs once more first')
  const cell = r.result.thin.find(c => /xf/.test(c.unit))
  assert.equal(cell.unit, 'A:xf on mistral-large-4-0')
  assert.equal(cell.why, 'the cross-family finder on mistral-large-4-0 returned nothing after its retry, 404 model_not_found, so bundle 1 ran without that twin')
  assert.ok(r.logs.some(l => l === `find:pkg:mistral-A-lines+removed: ${cell.why}`), r.logs.join('\n'))
})

test('the returned assemble command runs the round tool setup checked, ./scripts/round where setup named none', async () => {
  assert.match((await go(nargs(), ans())).result.assemble, /^\.\/scripts\/round assemble /)
  assert.match((await go(nargs({ round_bin: '/k/skills/scripts/round' }), ans())).result.assemble, /^\/k\/skills\/scripts\/round assemble \/w\/reviews\/1-r\/1-abc1234 /)
})

test('only_finders runs the finders it names and no other', async () => {
  const stages = CFG(); stages.cross_family = { model: 'mistral-large-4-0', harness: 'vibe' }
  const r = await go(nargs({ stages, critical_path: true, finders_only: true, only_finders: ['find:pkg:A-lines+removed', 'find:pkg:mistral-A-lines+removed'] }), ans())
  assert.deepEqual(finds(r).map(c => [c.opts.label, c.opts.model, c.opts.harness]), [['find:pkg:A-lines+removed', undefined, undefined], ['find:pkg:mistral-A-lines+removed', 'mistral-large-4-0', 'vibe']])
})

test('args.agent_type runs every stage as that type, each prompt naming core.md and claims.md first; without it neither', async () => {
  const answer = ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': echo('CONFIRMED') })
  const typed = await go(nargs({ stages: reflecting(), agent_type: 'review-reader' }), answer)
  assert.ok(typed.calls.some(c => c.opts.label.startsWith('judge')) && typed.calls.some(c => nameOf(c.opts) === 'reflect'))
  for (const c of typed.calls) {
    assert.equal(c.opts.agentType, 'review-reader', c.opts.label)
    assert.match(c.prompt, /read skills\/core\.md, skills\/claims\.md and then it, each whole before anything else/, c.opts.label)
  }
  const plain = await go(nargs(), answer)
  for (const c of plain.calls) {
    assert.equal(c.opts.agentType, undefined, c.opts.label)
    assert.doesNotMatch(c.prompt, /skills\/core\.md/, c.opts.label)
  }
})

test('a reflector line past the end of its file at the head goes to a thin cell, never to a judge; a file outside the diff passes', async () => {
  const r = await go(nargs({ skip_judges: true, file_length: { 'pkg/a.go': 20, 'pkg/b.go': 20 } }), ans({ 'find:pkg:A-lines+removed': { candidates: [], unfinished: [], dropped: [SETTLED], leads: [lead('pkg/b.go', 'qb')] },
    reflect: { other_bugs: [{ file: 'pkg/a.go', line: 99, summary: 'past', check: 'c' }, { file: 'pkg/a.go', line: 5, summary: 'in', check: 'c' },
      { file: 'pkg/z.go', line: 400, summary: 'outside', check: 'c' }, { file: 'pkg/b.go', line: 50, summary: 'lead past', check: 'c', lead: 'L1' }] } }))
  assert.deepEqual(r.result.candidates.map(c => [c.file, c.line]), [['pkg/a.go', 5], ['pkg/z.go', 400]], 'only the lines inside their file, or in a file with no length, reach the judges')
  assert.deepEqual(r.result.thin.map(t => [t.unit, t.why]), [['qb', 'a lead find:pkg:A-lines+removed returned'], ['past', 'the reflector placed it at line 99, past the 20 lines of pkg/a.go at the head']])
  assert.ok(r.logs.includes('reflect: pkg/a.go:99 not judged, the reflector placed it at line 99, past the 20 lines of pkg/a.go at the head'), r.logs.join('\n'))
})

test('under lean a reflector entry outside the diff reaches no judge and goes on the result under outside_diff; normal judges it', async () => {
  const bugs = [{ file: 'pkg/a.go', line: 5, summary: 'in', check: 'c' }, { file: 'lib/z.sh', line: 40, summary: 'outside', check: 'c2' }]
  const answers = () => ans({ 'find:pkg:A-lines+removed': { candidates: [], unfinished: [], dropped: [SETTLED] }, reflect: { other_bugs: bugs } })
  const lean = await go(nargs({ stages: reflecting(), skip_judges: true, scope: 'lean' }), answers())
  assert.deepEqual(lean.result.candidates.map(c => [c.file, c.line]), [['pkg/a.go', 5]], 'only the entry in the diff reaches a judge')
  assert.deepEqual(lean.result.outside_diff, [{ file: 'lib/z.sh', line: 40, summary: 'outside', check: 'c2' }])
  assert.ok(lean.logs.includes('reflect: lib/z.sh:40 not judged, outside the diff under lean'), lean.logs.join('\n'))
  const normal = await go(nargs({ stages: reflecting(), skip_judges: true }), answers())
  assert.deepEqual(normal.result.candidates.map(c => [c.file, c.line]), [['pkg/a.go', 5], ['lib/z.sh', 40]])
  assert.equal(normal.result.outside_diff, undefined)
})

test('skip_judges runs the finders and the reflector, judges nothing, and returns every candidate unjudged', async () => {
  const r = await go(nargs({ skip_judges: true }), ans({ 'find#1': { candidates: [cand(), cand({ line: 20, mechanism: 'n' })], unfinished: [] },
    reflect: { other_bugs: [{ file: 'pkg/z.go', line: 4, summary: 'n', check: 'go test ./pkg' }] } }))
  assert.equal(judges(r).length, 0); assert.equal(r.by('reflect').length, 1); assert.equal(r.by('group').length, 0)
  assert.deepEqual(r.result.candidates.map(c => [c.file, c.line, c.by]), [['pkg/a.go', 10, 'find:pkg:A-lines+removed'], ['pkg/a.go', 20, 'find:pkg:A-lines+removed'], ['pkg/z.go', 4, 'reflect']])
  assert.equal(r.result.skip_judges, true)
})

test('discovered bounds reach the reflector with both finders’ evidence and distinct properties at one line', async () => {
  const size = { file: 'pkg/a.go', line: 23, guards: 'Capacity stays within the declared limit' }
  const length = { ...size, guards: 'Length never exceeds capacity' }
  const source = 'pkg/a.go:23 checks capacity before assigning it'
  const independent = 'pkg/a.go:24 stores the checked capacity'
  const r = await go(nargs({ critical_path: true }), ans({
    'find#1': { candidates: [], unfinished: [], bounds: [{ ...size, settled_by: source }, length] },
    'find#2': { candidates: [], unfinished: [], bounds: [{ ...size, settled_by: independent }] },
  }))
  assert.match(r.by('reflect')[0].prompt, /pkg\/a\.go:23, Capacity stays within the declared limit\. Finder 1 cites evidence, Finder 2 cites evidence/)
  assert.deepEqual(r.result.bounds, [
    { ...size, reports: [{ finder: 1, settled_by: source }, { finder: 2, settled_by: independent }] },
    { ...length, reports: [{ finder: 1 }] },
  ])
  assert.equal(r.result.thin, undefined, 'verified bounds alone keep an answer from being marked shallow')
})

test('the reflector asks each catalog line of a touched section, and a line\'s hits come back on the result', async () => {
  const sections = { sections: [{ name: 'VM', files: ['pkg/a.go'], lines: ['a cap one path skips'] }, { name: 'p2p', files: ['p2p/x.go'], lines: ['a peer floods'] }], unmapped: [] }
  const r = await go(nargs({ sections, catalog: '/s/catalog.md' }), ans({
    'find#1': { candidates: [cand({ catalog_line: 'a cap one path skips' })], unfinished: [] },
    reflect: { other_bugs: [{ file: 'pkg/b.go', line: 4, summary: 'n', check: 'go test -run TestN ./pkg', catalog_line: 'a cap one path skips' }] },
    'judge*': echo(file => file === 'pkg/b.go' ? 'REFUTED' : 'CONFIRMED') }))
  const p = r.by('reflect')[0].prompt
  assert.match(p, /Ask it of each catalog line below that no candidate covers[\s\S]*- VM:\n  - a cap one path skips/)
  assert.doesNotMatch(p, /a peer floods/, 'an untouched section stays out')
  assert.deepEqual(r.result.catalog_hits.map(h => [h.catalog_line, h.file, h.state]), [['a cap one path skips', 'pkg/a.go', 'CONFIRMED'], ['a cap one path skips', 'pkg/b.go', 'REFUTED']])
})

test('a finder reports Criticals and Warnings and the Nits it met, each quoted, and runs nothing; it gets the slice pack, the whole change\'s map and its share row', async () => {
  const r = await go(nargs({ slice_pack: '/s/slices.md', file_lines: { 'pkg/a.go': 25, 'pkg/b.go': 15 }, skills_sha: '2c8b107' }), ans())
  const p = finds(r)[0].prompt
  assert.match(p, /Return Criticals and Warnings, likeliest first, then each Nit your walk met without hunting for it: each with its line quoted/)
  assert.match(p, /Run no test and build no repro: a judge runs the check you name/)
  assert.match(p, /A property of the change itself that only a run settles never goes under dropped/, 'a claimed property goes to a judge')
  assert.match(p, /List every new bound you verify under bounds/, 'a verified bound stays in the coverage list')
  assert.match(p, /\. What you are handed:\n/)
  assert.doesNotMatch(p, /as \*What you are handed\* in your skill lists it/, 'the prompt is the inventory')
  assert.match(p, /A question about what the change itself does is a candidate, never a lead/)
  assert.doesNotMatch(p, /worktree add/)
  assert.match(p, /The slice pack, written once for the round: \/s\/slices\.md/)
  assert.match(p, /The whole change, for context: pkg\/a\.go \(25, code, yours\); pkg\/b\.go \(15, code, yours\)/)
  assert.match(p, /plus share, this object copied as given: \{"model":"[^"]+","effort":"[a-z]+","skills":"2c8b107","slot":"A","lines":40\}/, 'the share names the effort and the skills commit the finder ran on')
  assert.deepEqual(finds(r)[0].opts.schema.properties.candidates.items.properties.band.enum, ['Critical', 'Warning', 'Nit'])
  const serious = CFG(); serious.finder.serious_only = true
  const s = await go(nargs({ stages: serious }), ans())
  assert.deepEqual(finds(s)[0].opts.schema.properties.candidates.items.properties.band.enum, ['Critical', 'Warning'], 'serious_only leaves no Nit unjudged in a finder\'s file')
})

test('the critical preset runs bound finders by group, each covered only by a quoted run, and a first critical round assembles in its own directory', async () => {
  const first = await go(nargs({ stages: NO_SCOPE(), preset: 'critical', topics: ['A holds', 'B holds'], topic_groups: [{ group: 'the guard', topics: ['A holds', 'B holds'] }] }),
    ans({ 'find#1': { candidates: [cand({ angle: 'topic1', run: true, evidence: '--- FAIL' })], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(finds(first).map(c => c.opts.label), ['find:bound-1:topic1+topic2'])
  assert.match(finds(first)[0].prompt, /worktree add --detach/, 'a bound finder runs its bound')
  assert.deepEqual(first.result.thin.map(c => [c.unit, c.why]), [['bound topic2: B holds', 'no run covered it']])
  assert.match(first.result.assemble, /round assemble \/w\/reviews\/1-r\/1-abc1234 /)
  const pass = await go(nargs({ stages: NO_SCOPE(), preset: 'critical', topics: ['the guard holds'], critical_pass: 2, parent_round: '/w/reviews/1-r/1-abc1234' }), ans())
  assert.match(pass.result.assemble, /round assemble \/w\/reviews\/1-r\/1-abc1234\/critical-2 /)
})

test('the first judges start once the reflector has written its groups, its candidates judged in a second wave beside them; one judge takes a bundle\'s candidates in file and line order, across finders, a file outside every bundle joining the nearest one, and a bundle splits only past verifier.budget_lines, never inside a file', async () => {
  const order = []
  // A gate opened by a step of the run, or after a second where that step never comes, so a wrong order fails the
  // assertion below rather than hanging the suite.
  const gate = () => { let open; const p = new Promise(resolve => { open = resolve; setTimeout(resolve, 1000).unref() }); return { p, open } }
  const judgeStarted = gate(), secondStarted = gate()
  const answer = ans({
    'find#1': { candidates: [cand({ line: 40, mechanism: 'p' }), cand({ line: 10 }), cand({ line: 20, mechanism: 'n' })], unfinished: [] },
    'find#2': { candidates: [cand({ file: 'pkg/b.go', line: 35, mechanism: 'o' }), cand({ file: 'pkg/b.go', line: 30, mechanism: 'r' })], unfinished: [] },
    // The reflector answers only once a first judge has started: a pipeline waiting on it would judge after it.
    reflect: async () => { await judgeStarted.p; order.push('reflect')
      return { other_bugs: [{ file: 'pkg/c.go', line: 8, summary: 'u', check: 'go test ./pkg', mechanism: 'u' }, { file: 'pkg/c.go', line: 5, summary: 'v', check: 'go test ./pkg', mechanism: 'v' }] } },
    // A first-wave judge ends only once the second wave has started: a second wave queued behind the first would not.
    'judge*': async p => {
      if (/pkg\/c\.go/.test(p)) { order.push('judge c'); secondStarted.open(); return echo('CONFIRMED')(p) }
      order.push('judge'); judgeStarted.open(); await secondStarted.p; order.push('judge done'); return echo('CONFIRMED')(p) } })
  // The reflector's group file parses at once, as one written before its leads: the wait on it returns.
  const sh = async cmd => { if (/until g=/.test(cmd)) { order.push('group'); return { code: 0, out: '{"groups":[]}\n' } } return { code: 0, out: '' } }
  const uncapped = CFG(); uncapped.verifier = { ...uncapped.verifier, budget_candidates: null }
  const r = await go(nargs({ stages: uncapped }), answer, { sh })
  assert.equal(CFG().verifier.budget_lines, null, 'the judges\' budget follows finder.bundle_lines')
  assert.deepEqual(r.result.group_sizes, [5, 2], 'one bundle: the finders\' five on one judge, the reflector\'s two, pkg/c.go outside the diff, on the second wave\'s')
  assert.deepEqual(order, ['group', 'judge', 'reflect', 'judge c', 'judge done'], 'the first judge launches on the reflector\'s group file, before the reflector returns, and the second wave beside it')
  const [p, q] = r.calls.filter(c => /^judge/.test(c.opts.label)).map(c => c.prompt)
  assert.match(p, /You are the judge of 5 candidates on pkg\/a\.go, pkg\/b\.go[\s\S]*: pkg\/a\.go:10\n[\s\S]*: pkg\/a\.go:20\n[\s\S]*: pkg\/a\.go:40\n[\s\S]*: pkg\/b\.go:30\n[\s\S]*: pkg\/b\.go:35\n/)
  assert.match(q, /You are the judge of 2 candidates on pkg\/c\.go[\s\S]*: pkg\/c\.go:5\n[\s\S]*: pkg\/c\.go:8\n/)
  assert.doesNotMatch(p + q, /\[(A|B|reflect)\]/, 'the judge never learns who raised a candidate')
  assert.match(p, /each gets a check, a run and a verdict of its own, and a run for one never settles another/)
  assert.equal(r.result.confirmed, 7)
  assert.deepEqual((await go(nargs(), answer)).result.group_sizes, [3, 2, 2], 'three candidates a judge by default, a file never split under the cap')
  const perModel = CFG(); perModel.verifier = { ...perModel.verifier, budget_candidates: { default: 3, 'big-judge': 7 }, model: 'big-judge' }
  assert.deepEqual((await go(nargs({ stages: perModel }), answer)).result.group_sizes, [5, 2], 'a map reads the cap at the verifier\'s model')
  const stages = CFG(); stages.verifier = { ...stages.verifier, budget_lines: 20 }
  const split = await go(nargs({ stages }), answer)
  assert.deepEqual(split.result.group_sizes, [3, 2, 2], 'a.go\'s 20 lines fill one judge; b.go starts the next, and c.go\'s, counting no lines, pass the three-candidate cap')
  assert.equal(split.result.confirmed, 7)
  const two = await go(nargs(sizes({ 'a/x.go': 300, 'b/y.go': 300 })), ans({
    'find#1': { candidates: [cand({ file: 'a/x.go' }), cand({ file: 'b/y.go', line: 3 })], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(two.result.group_sizes, [1, 1], 'two bundles, one judge each, under the budget')
  const wide = CFG(); wide.verifier = { ...wide.verifier, budget_lines: 1000 }
  const apart = await go(nargs({ stages: wide, ...sizes({ 'a/x.go': 300, 'b/y.go': 300 }) }), ans({
    'find#1': { candidates: [cand({ file: 'a/x.go' }), cand({ file: 'b/y.go', line: 3 })], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(apart.result.group_sizes, [1, 1], 'a budget wide enough for both still keeps two bundles apart')
  const tested = await go(nargs(sizes({ 'pkg/a.go': 300, 'pkg/a_test.go': 200 })), ans({
    'find#1': { candidates: [cand({ file: 'pkg/a.go' }), cand({ file: 'pkg/a_test.go', line: 3 })], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(tested.result.group_sizes, [2], 'a test file counts no lines against the judge\'s budget, as against the bundle\'s')
})

test('a judge that settles part of its batch hands the rest to a continuation, again while each settles one; one settling none ships the rest unrun', async () => {
  const three = { candidates: [cand({ line: 10 }), cand({ line: 20, mechanism: 'n' }), cand({ line: 30, mechanism: 'p' })], unfinished: [] }
  const oneAtATime = p => ({ verdicts: echo('CONFIRMED')(p).verdicts.slice(0, 1) })
  const r = await go(nargs(), ans({ 'find#1': three, 'judge*': oneAtATime }))
  assert.equal(r.result.confirmed, 3, 'three calls, one verdict each')
  assert.equal(judges(r).length, 3)
  const stuck = await go(nargs(), ans({ 'find#1': three, 'judge*': (p, o) => /:more/.test(o.label) ? { verdicts: [] } : oneAtATime(p) }))
  assert.equal(stuck.result.confirmed, 1)
  assert.equal(judges(stuck).length, 2, 'a continuation that settles nothing is the last')
})


test('candidates the reflector groups as one defect are judged once, the others absorbed into the lowest number at the highest band', async () => {
  const r = await go(nargs(), ans({
    'find#1': { candidates: [cand({ line: 10, band: 'Nit' })], unfinished: [] },
    'find#2': { candidates: [cand({ line: 30, angle: 'B', mechanism: 'the same cap, reworded', catalog_line: 'a cap one path skips' })], unfinished: [] },
    reflect: { groups: [[{ index: 2, file: 'pkg/a.go', line: 30 }, { index: 1, file: 'pkg/a.go', line: 10 }]], other_bugs: [] },
    'judge*': echo('CONFIRMED') }))
  assert.deepEqual(judges(r), ['judge:a.go:A-lines+removed'])
  const p = r.by('judge:a.go:A-lines+removed')[0].prompt
  assert.match(p, /You are the judge of candidate #1 [\s\S]*Candidate #1: pkg\/a\.go:10\n[\s\S]*Finder's band: Warning\nAlso raised as #2 pkg\/a\.go:30: s/)
  assert.doesNotMatch(p, /same-judge/)
  assert.doesNotMatch(p, /marked a disclosure/, 'an ordinary merged candidate carries no disclosure line')
  const disclosed = await go(nargs(), ans({
    'find#1': { candidates: [cand({ line: 10 })], unfinished: [] },
    'find#2': { candidates: [cand({ line: 30, angle: 'B', mechanism: 'the same cap, reworded', disclosure: true })], unfinished: [] },
    reflect: { groups: [[{ index: 1, file: 'pkg/a.go', line: 10 }, { index: 2, file: 'pkg/a.go', line: 30 }]], other_bugs: [] },
    'judge*': echo('CONFIRMED') }))
  const d = disclosed.by('judge:a.go:A-lines+removed')[0].prompt
  assert.match(d, /Also raised as #2 pkg\/a\.go:30: s \(marked a disclosure: your verdict must also settle this security claim\)/,
    'the judge of a group is told which merged claim is a disclosure')
  const m = (index, line) => ({ index, file: 'pkg/a.go', line })
  const chained = await go(nargs(), ans({
    'find#1': { candidates: [cand({ line: 10 }), cand({ line: 20, mechanism: 'n' }), cand({ line: 30, mechanism: 'o' }), cand({ line: 40, mechanism: 'p' })], unfinished: [] },
    reflect: { groups: [[m(2, 20), m(3, 30)], [m(1, 10), m(2, 20)], [m(4, 99)], [m(4, 40)]], other_bugs: [] },
    'judge*': echo('CONFIRMED') }))
  const q = chained.by('judge:a.go:A-lines+removed')[0].prompt
  assert.match(q, /You are the judge of 2 candidates on pkg\/a\.go[\s\S]*Candidate #1: [^\n]*\n[\s\S]*Also raised as #2 [\s\S]*Also raised as #3 [\s\S]*Candidate #4: pkg\/a\.go:40/, 'groups sharing #2 join; a member listed at another line and a group of one fold nothing')
  assert.ok(r.logs.some(l => /group: 1 candidate folded into another naming the same defect/.test(l)), r.logs.join('\n'))
  assert.equal(r.by('group').length, 0, 'no agent but the reflector groups')
  assert.match(r.by('reflect')[0].prompt, /First, group: [^\n]*verdicts\/group\.json before anything else/)
  // Under a runner with sh(), the wave starts on the group file the reflector wrote, a file an earlier run left cleared first.
  const cmds = []
  const sh = async cmd => { cmds.push(cmd); return /until g=/.test(cmd) ? { code: 0, out: JSON.stringify({ groups: [[{ index: 2, file: 'pkg/a.go', line: 30 }, { index: 1, file: 'pkg/a.go', line: 10 }]] }) } : { code: 0, out: '' } }
  const filed = await go(nargs(), ans({
    'find#1': { candidates: [cand({ line: 10, band: 'Nit' })], unfinished: [] },
    'find#2': { candidates: [cand({ line: 30, angle: 'B', mechanism: 'the same cap, reworded' })], unfinished: [] },
    reflect: { groups: [], other_bugs: [] }, 'judge*': echo('CONFIRMED') }), { sh })
  assert.deepEqual(judges(filed), ['judge:a.go:A-lines+removed'], 'the file\'s groups fold the two, whatever the reflector returns later')
  assert.match(cmds[0], /rm -f "\$REVIEW_ROUND_DIR\/verdicts\/group\.json"/)
  assert.ok(cmds.some(c => /touch "\$REVIEW_ROUND_DIR\/verdicts\/\.reflect-done"/.test(c)), 'the reflector\'s end ends the wait')
  // Once the reflector ends, the groups the wave folded by are written back as group.json, the file round assemble
  // reads, and the end mark leaves the round.
  const wrote = cmds.find(c => /base64 -d > "\$REVIEW_ROUND_DIR\/verdicts\/group\.json" && rm -f "\$REVIEW_ROUND_DIR\/verdicts\/\.reflect-done"/.test(c))
  assert.ok(wrote, cmds.join('\n'))
  assert.ok(cmds.indexOf(wrote) > cmds.findIndex(c => /touch /.test(c)), 'written after the reflector has ended')
  assert.deepEqual(JSON.parse(Buffer.from(wrote.match(/printf '%s' '([^']*)'/)[1], 'base64').toString()),
    { groups: [[{ index: 2, file: 'pkg/a.go', line: 30 }, { index: 1, file: 'pkg/a.go', line: 10 }]] })
  // A file that parses with no groups array, a bare [] among them, falls back on the groups the reflector returned,
  // and a group that is no list folds nothing rather than stopping the run.
  const pair = { 'find#1': { candidates: [cand({ line: 10 })], unfinished: [] }, 'find#2': { candidates: [cand({ line: 30, angle: 'B', mechanism: 'the same cap, reworded' })], unfinished: [] }, 'judge*': echo('CONFIRMED') }
  const both = [{ index: 1, file: 'pkg/a.go', line: 10 }, { index: 2, file: 'pkg/a.go', line: 30 }]
  const bare = await go(nargs(), ans({ ...pair, reflect: { groups: [both], other_bugs: [] } }), { sh: async c => ({ code: 0, out: /until g=/.test(c) ? '[]\n' : '' }) })
  assert.deepEqual(judges(bare), ['judge:a.go:A-lines+removed'], 'a bare [] is no group file: the returned groups fold the two')
  const flat = await go(nargs(), ans({ ...pair, reflect: { groups: both, other_bugs: [] } }))
  assert.deepEqual(judges(flat), ['judge:a.go:2'], 'a flat list of members groups nothing and the run goes on')
  assert.deepEqual(flat.by('reflect')[0].opts.schema.required, ['other_bugs'], 'an answer leaving groups out keeps its other bugs')
  // A wait that ends with no file, the reflector done without writing one, falls back on the groups it returned.
  const none = await go(nargs(), ans({
    'find#1': { candidates: [cand({ line: 10 })], unfinished: [] },
    'find#2': { candidates: [cand({ line: 30, angle: 'B', mechanism: 'the same cap, reworded' })], unfinished: [] },
    reflect: { groups: [[{ index: 1, file: 'pkg/a.go', line: 10 }, { index: 2, file: 'pkg/a.go', line: 30 }]], other_bugs: [] }, 'judge*': echo('CONFIRMED') }),
    { sh: async () => ({ code: 1, out: '' }) })
  assert.deepEqual(judges(none), ['judge:a.go:A-lines+removed'])
  const quiet = []
  const one = await go(nargs(), ans({ 'find#1': { candidates: [cand({ line: 10 })], unfinished: [] }, 'judge*': echo('CONFIRMED') }), { sh: async c => { quiet.push(c); return { code: 0, out: '' } } })
  assert.deepEqual(quiet, [], 'one candidate has nothing to group with: no wait on a group file')
  assert.equal(one.result.confirmed, 1)
  assert.equal(r.result.confirmed, 1)
})

test('a twin that returns last still leaves its unread file on thin, apart from the finder it doubles', async () => {
  const stages = CFG(); stages.cross_family = { model: 'mistral-large-4-0' }
  const r = await go(nargs({ stages }), ans({
    'find:pkg:mistral-A-lines+removed': async () => { await new Promise(res => setTimeout(res, 30)); return { candidates: [], unfinished: [], dropped: [SETTLED], walked: ['pkg/a.go'] } },
    'find*': { candidates: [], unfinished: [], dropped: [SETTLED], walked: ['pkg/a.go', 'pkg/b.go'] } }))
  assert.deepEqual(r.result.thin.filter(c => /no run of A:xf read it/.test(c.why)).map(c => c.files), [['pkg/b.go']])
})

test('under run-local\'s slots the cross-family finders hold none, so the session\'s finders never queue behind them', async () => {
  // Five bundles of one 300-line file, two finders and their two twins each; one slot, as run-local.mjs serves parallel().
  const stages = CFG(); stages.cross_family = { model: 'mistral-large-4-0' }
  const file_lines = Object.fromEntries('abcde'.split('').map(d => [`${d}/x.go`, 300]))
  let own = 0, release
  const held = new Promise(res => { release = res })
  await run(nargs({ stages, file_lines }), (p, o) => {
    if (/^find:/.test(o.label) && o.model) return held.then(() => ({ candidates: [], unfinished: [], dropped: [SETTLED] }))
    if (/^find:/.test(o.label)) { if (++own === 10) release(); return { candidates: [], unfinished: [], dropped: [SETTLED] } }
    if (nameOf(o) === 'reflect') return { other_bugs: [] }
    return { verdicts: [] }
  }, SRC, {}, 1)
  assert.equal(own, 10, 'all ten of the session\'s finders ran while every cross-family finder still held its own slot')
})

test('the cross-family finders run at most four at once, and no more than run-local\'s --slots', async () => {
  const peak = async extra => {
    const stages = CFG(); stages.cross_family = { model: 'mistral-large-4-0' }
    const file_lines = Object.fromEntries('abcdef'.split('').map(d => [`${d}/x.go`, 300]))
    let now = 0, max = 0
    await run(nargs({ stages, file_lines, ...extra }), async (p, o) => {
      if (/^find:/.test(o.label) && o.model) { max = Math.max(max, ++now); await new Promise(res => setTimeout(res, 20)); now--; return { candidates: [], unfinished: [], dropped: [SETTLED] } }
      if (/^find:/.test(o.label)) return { candidates: [], unfinished: [], dropped: [SETTLED] }
      if (nameOf(o) === 'reflect') return { other_bugs: [] }
      return { verdicts: [] }
    }, SRC, {}, 1)
    return max
  }
  assert.equal(await peak({}), 4)
  assert.equal(await peak({ slots: 1 }), 1)
})

test('an unfinished entry naming its files as one string still lets the finder\'s candidates reach a judge', async () => {
  const r = await go(nargs(), ans({ 'find:pkg:A-lines+removed': { candidates: [cand()], unfinished: [{ angle: 'A', files: 'pkg/a.go', why: 'budget' }], dropped: [] } }))
  assert.ok(judges(r).length > 0)
  assert.ok(!r.logs.some(l => /cannot read/.test(l)))
})

test('a null among a finder\'s entries is dropped, its readable candidates still reach a judge, and the round reaches the reflector', async () => {
  const r = await go(nargs({ stages: reflecting() }), ans({
    'find:pkg:A-lines+removed': { candidates: [cand(), null], unfinished: [null] },
    'find:pkg:B-reach': { candidates: [cand({ angle: 'B' })], unfinished: [] } }))
  assert.equal(r.by('reflect').length, 1)
  assert.ok(judges(r).length > 0, 'the candidate both finders raised is judged')
  assert.ok(r.logs.some(l => /find:pkg:A-lines\+removed returned 2 entries that are no object, dropped/.test(l)))
})

test('the judge asks whether the candidate is real, checks its quote, runs it at the head and the merge base, and reads the description and the slice pack', async () => {
  const r = await go(nargs({ description_file: '/s/description.md', slice_pack: '/s/slices.md' }), ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))
  const p = r.by('judge:a.go:A-lines+removed')[0].prompt
  assert.match(p, /You are the judge of candidate #1 of this round, never the finder of it\. What you are handed:\n/)
  assert.match(p, /Your question is whether the candidate is real, never whether to remove it\. First check its quoted line stands/)
  assert.match(p, /a check you could not build never demotes it/)
  assert.match(p, /Quoted line: x := y\[i\]\nSummary: s\nMechanism: m\nTrigger: t/)
  assert.match(p, /merge base def5678abc, worktree \/w\/base/)
  assert.match(p, /\/s\/description\.md/); assert.match(p, /The slice pack: \/s\/slices\.md/)
  assert.doesNotMatch(p, /fixes\.md/)
  const own = await go(nargs({ own_pr: true }), ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))
  assert.match(own.by('judge:a.go:A-lines+removed')[0].prompt, /write the patch per fixes\.md/)
})

test('a REFUTED verdict quoting neither a check\'s output nor a disproving line ships UNVERIFIED; a refuted critical finding stays on the result', async () => {
  const v = (o = {}) => ({ verdicts: [{ index: 1, state: 'REFUTED', band: 'Warning', file: 'pkg/a.go', line: 10, tldr: 't', details: 'd', how: 'read', where: 'head only', repro_path: '', base_behaves_the_same: false, ...o }] })
  const bare = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': v() }))
  assert.equal(bare.result.unverified, 1)
  assert.ok(bare.logs.some(l => /REFUTED #1 quotes no check output and no disproving line/.test(l)))
  const quoted = await go(nargs({ critical_path: true }), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': v({ refuted_by: 'a.go:3 `if i < len(y)`' }) }))
  assert.equal(quoted.result.refuted, 1)
  assert.deepEqual(quoted.result.refuted_critical.map(x => [x.file, x.line]), [['pkg/a.go', 10]])
})

test('a judge reads its own files\' diffs where setup wrote them, the whole diff only for what leads outside them', async () => {
  const r = await go(nargs({ diff_dir: '/s/diffs' }), ans({ 'find#1': { candidates: [cand(), cand({ line: 30, mechanism: 'o' })], unfinished: [] } }))
  const p = r.by('judge:a.go:A-lines+removed')[0].prompt
  assert.match(p, /Each of your candidates' files' diff with its enclosing functions: \/s\/diffs\/pkg\/a\.go\.diff;/)
  assert.match(p, /The whole change's diff, \/s\/diff\.md, only where a hunk leads outside your files/)
  assert.match(p, /df -Pm [^\n]*in the same message as your first reads/)
  const old = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))
  assert.match(old.by('judge:a.go:A-lines+removed')[0].prompt, /- The diff with its enclosing functions: \/s\/diff\.md\./)
})

test('a judge call that throws runs once more, and one that throws twice keeps its candidate, unrun', async () => {
  let n = 0
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': p => { if (n++ === 0) throw new Error('overloaded'); return echo('CONFIRMED')(p) } }))
  assert.equal(judges(r).length, 2); assert.equal(r.result.confirmed, 1)
  const dead = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': () => { throw new Error('down') } }))
  assert.ok(dead.logs.some(l => /failed twice, down/.test(l)), dead.logs.join('\n'))
  assert.deepEqual([dead.result.candidates, dead.result.unverified, dead.result.plausible], [1, 1, 0], 'the candidate is kept, unverified')
})

test('a judge answer that never parses is recorded with its text and holds the post on a thin cell', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] },
    'judge*': () => { throw Object.assign(new Error('judge: no JSON'), { raw: '/w/reviews/1-r/1-abc1234/unparsed/judge.txt' }) } }))
  // The batch's judge, then the continuation that takes its candidate, each failing twice.
  assert.deepEqual(r.result.judges_failed.map(j => [j.verdicts, j.candidates, j.unparsed]),
    [['verdicts/judge-g1.json', [1], '/w/reviews/1-r/1-abc1234/unparsed/judge.txt'], ['verdicts/judge-g1-more.json', [1], '/w/reviews/1-r/1-abc1234/unparsed/judge.txt']])
  const cell = r.result.thin.find(t => t.unparsed)
  assert.ok(cell && /^Judge answer unparsed: judge:a\.go/.test(cell.unit) && cell.files[0] === 'pkg/a.go', JSON.stringify(r.result.thin))
  // A judge that died twice is recorded, its exit kept, and leaves no thin cell: its candidates ship unrun.
  const dead = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': () => { throw Object.assign(new Error('down'), { exit: 1 }) } }))
  assert.deepEqual(dead.result.judges_failed.map(j => j.exit), [1, 1])
  assert.ok(!(dead.result.thin || []).some(t => t.unparsed))
})

test('a reflector that throws is recorded on the result and leaves one thin cell', async () => {
  const r = await go(nargs({ stages: reflecting() }), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, reflect: () => { throw Object.assign(new Error('reflect died'), { exit: 1 }) }, 'judge*': echo('CONFIRMED') }))
  assert.equal(r.result.reflector, 'failed, exit 1')
  assert.deepEqual(r.result.thin.filter(t => t.unit === 'Reflector coverage').length, 1)
  const ok = await go(nargs({ stages: reflecting() }), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.equal(ok.result.reflector, undefined)
})

test('a reflector that dies once runs once more, and its answer then counts', async () => {
  let calls = 0
  const r = await go(nargs({ stages: reflecting() }), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': echo('CONFIRMED'),
    reflect: () => { if (++calls === 1) throw Object.assign(new Error('reflect died'), { exit: 1 }); return { other_bugs: [] } } }))
  assert.equal(calls, 2)
  assert.equal(r.result.reflector, undefined)
  assert.ok(!(r.result.thin || []).some(t => t.unit === 'Reflector coverage'))
})

test('each judge call records its label beside the verdict file it writes', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(r.result.judges.map(j => [nameOf({ label: j.label }).startsWith('judge:'), j.verdicts]), [[true, 'verdicts/judge-g1.json']])
})

test('the reflector reads the union once the finders return: its additions are judged like the rest, and every judge files other bugs', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand({ line: 10 })], unfinished: [] }, 'find#2': { candidates: [cand({ line: 20, angle: 'B', mechanism: 'm2' })], unfinished: [] },
    reflect: { other_bugs: [{ file: 'pkg/z.go', line: 4, summary: 'a nil map write', check: 'go test -run TestNilMap ./pkg', mechanism: 'the unchecked length' }] },
    'judge*': echo('CONFIRMED') }))
  const p = r.by('reflect')[0].prompt
  assert.match(p, /You are the reflector of this round: do \*Reflect\* in your skill and nothing else/)
  assert.match(p, /#1 pkg\/a\.go:10 \[A\] Warning: s Mechanism: m\n#2 pkg\/a\.go:20 \[B\] Warning: s Mechanism: m2/)
  assert.match(p, /First, group: /, 'the reflector groups before its leads')
  assert.deepEqual(judges(r), ['judge:a.go:2', 'judge:z.go:reflect'], 'the finders\' candidates on one judge, the reflector\'s on the second wave\'s')
  assert.match(r.by('judge:z.go:reflect')[0].prompt, /pkg\/z\.go:4\n[\s\S]*Mechanism: the unchecked length[\s\S]*Check named by the finder: go test -run TestNilMap/)
  assert.ok(r.by('judge:z.go:reflect')[0].opts.schema.required.includes('other_bugs'))
  assert.equal(r.result.groups, undefined)
  assert.equal(r.result.confirmed, 3)
})

test('a finder that dies runs once more; what one leaves unfinished and its leads go to the reflector, never to a rerun', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [], unfinished: [{ angle: 'A', files: ['pkg/b.go'], why: 'budget' }], leads: [{ file: 'pkg/c.go', line: 4, question: 'Does c keep the cap?' }] }, 'find#2': null }))
  assert.deepEqual(finds(r).map(c => c.opts.label), ['find:pkg:A-lines+removed', 'find:pkg:B-reach', 'find:pkg:B-reach'])
  const p = r.by('reflect')[0].prompt
  assert.match(p, /- A: pkg\/b\.go, budget/)
  assert.match(p, /- L1, Does c keep the cap\?: pkg\/c\.go, a lead find:pkg:A-lines\+removed returned/)
  assert.match(p, /each lead and unfinished cell above you read as a real defect becomes a candidate under other_bugs/)
})

test('a finder retry uses the same record path and preserves an empty structured result', async () => {
  const stages = CFG()
  Object.assign(stages.finder, { model: 'codex-finder', harness: 'codex', effort: 'medium' })
  const args = () => nargs({ model: 'claude-opus-test', skills_sha: 'abcdef0', finders_only: true,
    stages: structuredClone(stages) })
  const plan = await go({ ...args(), plan_only: true }, ans())
  assert.equal(plan.calls.length, 0)
  assert.ok(plan.result.finders.every(f => !f.record))

  let tries = 0
  const r = await go(args(), ans({
    'find#1': () => {
      if (++tries === 1) throw new Error('interrupted')
      return { candidates: [], unfinished: [], dropped: [SETTLED] }
    },
  }))
  const calls = r.by('find:pkg:A-lines+removed')
  assert.equal(calls.length, 2)
  assert.equal(calls[0].prompt, calls[1].prompt)
  const record = {
    path: 'candidates/find-1.json',
    share: { model: 'codex-finder', effort: 'medium', skills: 'abcdef0', slot: 'A', lines: 40 },
  }
  for (const { opts } of calls) {
    assert.deepEqual([opts.model, opts.harness, opts.effort], ['codex-finder', 'codex', 'medium'])
    assert.deepEqual(opts.record, record)
  }
  assert.deepEqual(r.result.candidates, [])
  assert.ok(r.logs.some(line => line.includes('find:pkg:A-lines+removed returned 0, 0 unfinished')),
    r.logs.join('\n'))
})

test('finders_only stops once the finders return: their candidates by finder, the thin cells, no judge and no reflector', async () => {
  const r = await go(nargs({ finders_only: true }), ans({ 'find#1': { candidates: [cand({ line: 10 })], unfinished: [{ angle: 'A', files: ['pkg/a.go'], why: 'the budget ran out' }] }, 'find#2': { candidates: [cand({ line: 30 })], unfinished: [] } }))
  assert.equal(judges(r).length, 0); assert.equal(r.by('reflect').length, 0)
  assert.deepEqual(r.result.candidates.map(c => [c.line, c.by]), [[10, 'find:pkg:A-lines+removed'], [30, 'find:pkg:B-reach']])
  assert.deepEqual(r.result.thin.map(c => c.unit), ['A'])
})

test('judge_from launches no finder: the saved results go to the reflector and the judges, and a job with none saved reads as died', async () => {
  const r = await go(nargs({ judge_from: { 1: { candidates: [cand({ line: 10 })], unfinished: [] } } }), ans({ 'judge*': echo('CONFIRMED') }))
  assert.equal(finds(r).length, 0)
  assert.equal(r.by('reflect').length, 1)
  assert.deepEqual(judges(r), ['judge:a.go:A-lines+removed'])
  assert.ok(r.result.thin.some(c => /find:pkg:B-reach.* died/.test(c.why)), JSON.stringify(r.result.thin))
  assert.match(r.result.shape, /finders taken from a past run's saved results, none started/, 'the round says its finds came from a past run')
})

test('a judge\'s other real bug on a line no candidate holds goes to one more judge', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] },
    'judge:a.go:A-lines+removed': p => ({ ...echo('CONFIRMED')(p), other_bugs: [{ file: 'pkg/q.go', line: 7, summary: 'q', check: 'go test -run TestQ ./pkg' }] }), 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(judges(r), ['judge:a.go:A-lines+removed', 'judge:q.go:other'])
  assert.match(r.by('judge:q.go:other')[0].prompt, /reported by judge:a\.go:A-lines\+removed/)
  assert.deepEqual(r.result.other_bugs.map(b => [b.file, b.by]), [['pkg/q.go', 'judge:a.go:A-lines+removed']])
})

test('a judge answering verdicts [null] leaves its candidate unverified, never dropped', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand({ line: 10 })], unfinished: [] }, 'judge*': { verdicts: [null], other_bugs: [] } }))
  assert.equal(r.result.candidates, 1)
  assert.equal(r.result.unverified, 1)
})

test('a judge that finds the disk under the floor stops every later judge', async () => {
  const low = { verdicts: [{ index: 1, state: 'PLAUSIBLE', band: 'Warning', file: 'pkg/a.go', line: 10, tldr: 't', details: 'd', how: 'read', where: 'head only', tried: 'disk: 200 MB free', repro_path: '', base_behaves_the_same: false }], other_bugs: [{ file: 'pkg/q.go', line: 7, summary: 'q', check: 'c' }] }
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand({ line: 10 })], unfinished: [] }, 'judge:a.go:A-lines+removed': low }))
  assert.deepEqual(judges(r), ['judge:a.go:A-lines+removed'],'the other bug gets no judge on a full disk')
  assert.match(r.result.stopped, /disk under 1024 MB: disk: 200 MB free/)
  assert.deepEqual([r.result.plausible, r.result.unverified], [0, 2], 'a disk stop is no judge reading, nor the other bug left unjudged')
})

test('a judge’s separate questions stay open with the appropriate handover owner', async () => {
  const q = { candidate: 1, file: 'pkg/a.go', line: 10, question: 'Does the count always fit?', check: '' }
  const r = await go(nargs(), ans({
    'find#1': { candidates: [cand()], unfinished: [] },
    'judge*': p => ({
      ...echo('CONFIRMED')(p),
      questions: [
        q, { ...q, check: 'Prove the count fits the declared range' },
        { ...q, file: 'pkg/b.go', line: 20, question: 'Which return owns the release?' },
        { ...q, file: 'other/c.go', line: 30, question: 'Which caller owns the release?' },
        { ...q, candidate: 99, question: 'Unrelated candidate' },
      ],
    }),
  }))
  assert.equal(r.result.confirmed, 1)
  assert.equal(finds(r).length, 2)
  assert.deepEqual(judges(r), ['judge:a.go:A-lines+removed'])
  const questions = r.result.thin.filter(c => c.unit.startsWith('Judge question:'))
  assert.deepEqual(questions.map(c => [c.files[0], c.owner, c.next, c.line, c.check]), [
    ['other/c.go', 'Round lead', 'finder', 30, ''],
    ['pkg/a.go', 'Round lead', 'judge', 10, 'Prove the count fits the declared range'],
    ['pkg/b.go', 'Finder 2 (find:pkg:B-reach)', 'finder', 20, ''],
  ])
  assert.ok(questions.every(c => c.candidate === 1 && c.raised_by === 'judge:a.go:A-lines+removed' && !c.settled))
})

test('a distinct question raised by both judges keeps both reporters for independent assignment', async () => {
  const q = { candidate: 1, file: 'pkg/a.go', line: 10, question: 'Does the count always fit?', check: '' }
  const r = await go(nargs({ stages: XFS(), ...HOT }), ans({
    'find#1': { candidates: [cand()], unfinished: [] },
    'judge:a.go:A-lines+removed:second': p => ({
      ...echo('CONFIRMED')(p), questions: [{ ...q, check: 'Check the declared integer range' }],
    }),
    'judge*': p => ({ ...echo('CONFIRMED')(p), questions: [q] }),
  }))
  const [followUp] = r.result.thin.filter(c => c.unit.startsWith('Judge question:'))
  assert.deepEqual(followUp.reporting_judges, ['judge:a.go:A-lines+removed', 'judge:a.go:A-lines+removed:second'])
  assert.equal(followUp.owner, 'Round lead')
  assert.equal(followUp.next, 'judge')
  assert.equal(followUp.check, 'Check the declared integer range')
  assert.equal(judges(r).length, 2)
})

test('args.disk_retry reaches only a judge whose answer one level lower named the disk floor; a judge that answered is asked once, as before the stop', async () => {
  // The judge on c.go answers the floor until Disk retry 2; the judges on a.go and b.go answer at the first ask.
  const judge = p => /pkg\/c\.go/.test(p) && level(p) < 2
    ? { verdicts: [{ index: +/Candidate #(\d+)/.exec(p)[1], state: 'PLAUSIBLE', band: 'Warning', file: 'pkg/c.go', line: 30, tldr: 't', details: 'd', how: 'read', where: 'head only', tried: 'disk: 200 MB free', repro_path: '', base_behaves_the_same: false }], other_bugs: [] }
    : echo('CONFIRMED')(p)
  // One candidate a judge, so each file's judge is asked on its own.
  const stages = CFG(); stages.verifier = { ...stages.verifier, budget_candidates: 1 }
  const r = await go(nargs({ stages, disk_retry: 2, file_lines: { 'pkg/a.go': 20, 'pkg/b.go': 20, 'pkg/c.go': 20 } }), ans({
    'find#1': { candidates: [cand({ line: 10 }), cand({ file: 'pkg/b.go', line: 20, mechanism: 'n' }), cand({ file: 'pkg/c.go', line: 30, mechanism: 'o' })], unfinished: [] },
    'judge*': judge }))
  // The levels each file's judge was asked at, in order.
  const asked = file => r.calls.filter(c => /^judge/.test(c.opts.label) && new RegExp(`Candidate #\\d+: pkg/${file}:`).test(c.prompt)).map(c => level(c.prompt))
  assert.deepEqual([asked('a.go'), asked('b.go')], [[0], [0]], 'a judge that finished is asked as before the stop, so the cache replays it')
  assert.deepEqual(asked('c.go'), [0, 1, 2], 'the judge the floor stopped replays each disk answer, then runs under the raised level')
  assert.equal(r.result.stopped, null)
  assert.equal(r.result.confirmed, 3)
  assert.ok(finds(r).every(c => !/Disk retry/.test(c.prompt)), 'no finder carries it')
})

test('under the shipped batching a judge whose answer names the disk floor for any one candidate is asked again at the next level, its whole batch with it', async () => {
  // One judge over a.go, b.go and c.go answers every candidate, c.go's with the disk line below Disk retry 1.
  const judge = p => ({ verdicts: echo('CONFIRMED')(p).verdicts.map(v => v.file === 'pkg/c.go' && level(p) < 1 ? { ...v, state: 'PLAUSIBLE', how: 'read', where: 'head only', head: '', tried: 'disk: 200 MB free' } : v), other_bugs: [] })
  const r = await go(nargs({ disk_retry: 1, file_lines: { 'pkg/a.go': 20, 'pkg/b.go': 20, 'pkg/c.go': 20 } }), ans({
    'find#1': { candidates: [cand({ line: 10 }), cand({ file: 'pkg/b.go', line: 20, mechanism: 'n' }), cand({ file: 'pkg/c.go', line: 30, mechanism: 'o' })], unfinished: [] },
    'judge*': judge }))
  const asked = r.calls.filter(c => /^judge/.test(c.opts.label)).map(c => [[...c.prompt.matchAll(/Candidate #\d+: pkg\/(\w+\.go):/g)].map(m => m[1]).join('+'), level(c.prompt)])
  assert.deepEqual(asked, [['a.go+b.go+c.go', 0], ['a.go+b.go+c.go', 1]], 'one disk verdict in the batch raises the level')
  assert.equal(r.result.stopped, null)
  assert.equal(r.result.confirmed, 3)
})

test('a judge still on the disk floor at args.disk_retry is asked once at each level up to it, then stops the round', async () => {
  const low = { verdicts: [{ index: 1, state: 'PLAUSIBLE', band: 'Warning', file: 'pkg/a.go', line: 10, tldr: 't', details: 'd', how: 'read', where: 'head only', tried: 'disk: 200 MB free', repro_path: '', base_behaves_the_same: false }], other_bugs: [] }
  const r = await go(nargs({ disk_retry: 2 }), ans({ 'find#1': { candidates: [cand({ line: 10 })], unfinished: [] }, 'judge*': low }))
  assert.deepEqual(r.calls.filter(c => /^judge/.test(c.opts.label)).map(c => level(c.prompt)), [0, 1, 2], 'no level past args.disk_retry')
  assert.match(r.result.stopped, /disk under 1024 MB: disk: 200 MB free/)
})

test('a floor answer the runner marks live asks no higher Disk retry level, so a judge new to the resume runs once', async () => {
  const low = () => ({ verdicts: [{ index: 1, state: 'PLAUSIBLE', band: 'Warning', file: 'pkg/a.go', line: 10, tldr: 't', details: 'd', how: 'read', where: 'head only', tried: 'disk: 200 MB free', repro_path: '', base_behaves_the_same: false }], other_bugs: [], [Symbol.for('run-local.live')]: true })
  const r = await go(nargs({ disk_retry: 2 }), ans({ 'find#1': { candidates: [cand({ line: 10 })], unfinished: [] }, 'judge*': low }))
  assert.deepEqual(r.calls.filter(c => /^judge/.test(c.opts.label)).map(c => level(c.prompt)), [0])
  assert.match(r.result.stopped, /disk under 1024 MB: disk: 200 MB free/)
})

test('a disclosure stops the round with its findings flagged', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand({ disclosure: true })], unfinished: [] } }))
  assert.equal(r.result.stopped, 'disclosure')
  assert.deepEqual(r.result.disclosure, [{ file: 'pkg/a.go', line: 10, by: 'find:pkg:A-lines+removed' }])
})

test('under disclosure_in_review a disclosure is listed and the round closes, its assemble carrying the flag', async () => {
  const r = await go(nargs({ disclosure_in_review: true }), ans({ 'find#1': { candidates: [cand({ disclosure: true })], unfinished: [] } }))
  assert.equal(r.result.stopped, null)
  assert.deepEqual(r.result.disclosure, [{ file: 'pkg/a.go', line: 10, by: 'find:pkg:A-lines+removed' }])
  assert.match(r.result.assemble, / --disclosure-in-review yes$/)
})

test('analyzer and test-check candidates reach judges like a finder\'s, below Warning too at every split', async () => {
  const tc = [cand({ line: 20, angle: 'tests', band: 'Missing test', index: 8001, summary: 'uncovered' }), cand({ file: 'pkg/b.go', line: 5, angle: 'tests', index: 8002, summary: 'pins nothing' })]
  const r = await go(nargs({ test_candidates: tc, analyzer_candidates: [cand({ file: 'pkg/z.go', line: 7, angle: '', index: 9001 })] }), ans())
  const j = r.calls.filter(c => /^judge/.test(c.opts.label)).map(c => c.prompt).join('\n')
  assert.match(j, /pkg\/z\.go:7\n/); assert.match(j, /pkg\/a\.go:20\n/); assert.match(j, /pkg\/b\.go:5\n/)
  assert.doesNotMatch(j, /\[(analyzer|tests)\]/)
  const light = await go(nargs({ preset: 'light', test_candidates: tc }), ans())
  const jq = light.calls.filter(c => /^judge/.test(c.opts.label)).map(c => c.prompt).join('\n')
  assert.match(jq, /a\.go:20\n/); assert.match(jq, /b\.go:5\n/)
})

test('only an exact duplicate merges before judging; two mechanisms on one line each get a verdict, counted per line, and each confirmed finding names its finder', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'find#2': { candidates: [cand({ angle: 'B', mechanism: 'M.' })], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(judges(r), ['judge:a.go:A-lines+removed'], 'the same mechanism once case and punctuation drop')
  const two = await go(nargs(), ans({ 'find#1': { candidates: [cand({ band: 'Critical', mechanism: 'a zero ttl never expires' })], unfinished: [] },
    'find#2': { candidates: [cand({ mechanism: 'an honest write is refused' })], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(judges(two), ['judge:a.go:2'], 'two finders\' candidates on one line share one judge')
  assert.deepEqual(two.result.candidates_per_line, { 'pkg/a.go:10': 2 })
  assert.deepEqual(two.result.confirmed_by.map(v => [v.index, v.by]), [[1, 'find:pkg:A-lines+removed'], [2, 'find:pkg:B-reach']])
})

test('claims runs only on +claims, one finder over the files whose claims change, reading the description', async () => {
  const material = { ...MATERIAL, prose_lines: 3, doc_files: 1, claim_files: ['docs/a.md'] }
  const b = { 'pkg/a.go': 20, 'docs/a.md': 20 }
  const r = await go(nargs({ material, file_lines: b }), ans())
  assert.ok(!finds(r).some(c => /:claims$/.test(c.opts.label)))
  const stages = CFG(); stages.finder.angles = ['claims']
  const named = await go(nargs({ stages, material, file_lines: b, description_file: '/s/description.md' }), ans())
  const claims = finds(named).filter(c => /:claims$/.test(c.opts.label))
  assert.deepEqual(claims.map(c => c.opts.label), ['find:all:claims'])
  assert.match(claims[0].prompt, /Your files, in risk order, hot first: docs\/a\.md\./)
  assert.match(claims[0].prompt, /\/s\/description\.md/)
  for (const c of finds(named).filter(c => !/:claims$/.test(c.opts.label))) assert.doesNotMatch(c.prompt, /description\.md/)
  // With no description file, on a pull request target, nothing tells the stage to fetch what the sandbox cannot reach.
  const bare = await go(nargs({ stages, material, file_lines: b, target: 'o/r#1' }), ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))
  const prompts = [finds(bare).find(c => /:claims$/.test(c.opts.label)), ...bare.calls.filter(c => /^judge/.test(c.opts.label))].map(c => c.prompt)
  assert.ok(prompts.length >= 2)
  for (const p of prompts) {
    assert.match(p, /No pull request description was handed to this run: read what the change does from the diff\./)
    assert.doesNotMatch(p, /gh pr view|the comments and the review threads|has no pull request description/)
  }
})

test('every prompt opens on the user\'s own words where the master passes them', async () => {
  const words = 'review #1 deep, look at the cap'
  const r = await go(nargs({ stages: reflecting(), user_words: words }), ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))
  assert.ok(r.calls.some(c => /^judge/.test(c.opts.label)) && r.calls.some(c => nameOf(c.opts) === 'reflect'))
  for (const c of r.calls) assert.ok(c.prompt.startsWith(`The user's words for this review, verbatim: "${words}"\n`), c.opts.label)
  for (const c of (await go(nargs(), ans())).calls) assert.match(c.prompt, /^Target /)
})

test('round assemble runs with --evidence yes always, --combined yes on a combined round, --pr on a pull request but the author\'s own, which takes --own-pr yes', async () => {
  assert.match((await go(nargs(), ans())).result.assemble, / --evidence yes$/)
  assert.match((await go(nargs({ combined: true }), ans())).result.assemble, / --evidence yes --combined yes$/)
  assert.match((await go(nargs({ pr: 'o/r#1' }), ans())).result.assemble, / --sha \S+ --pr o\/r#1 /)
  const own = await go(nargs({ own_pr: true, pr: 'o/r#1' }), ans())
  assert.match(own.result.assemble, / --own-pr yes --evidence yes$/); assert.doesNotMatch(own.result.assemble, /--pr /)
})

test('a launch naming only args_file runs the round from the file, inline keys winning', async () => {
  const { execFileSync } = await import('node:child_process')
  const os = await import('node:os')
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'args-file-'))
  fs.writeFileSync(path.join(dir, 'args.json'), JSON.stringify(nargs({ notes: 'from the file', stages: undefined })))
  fs.writeFileSync(path.join(dir, 'stages.json'), JSON.stringify(CFG()))
  execFileSync('python3', [path.resolve(HERE, '..', 'args-script.py'), path.join(dir, 'args.js'), path.join(dir, 'args.json'), `stages=${path.join(dir, 'stages.json')}`])
  const r = await go({ args_file: path.join(dir, 'args.js'), notes: 'inline wins' }, ans())
  assert.match(finds(r)[0].prompt, /inline wins/)
  fs.rmSync(dir, { recursive: true })
})

test('where setup named a sandbox, each finder, judge and the reflector shell exports its round and its own scratch', async () => {
  const env = 'export PATH=/s/bin:$PATH; export SANDBOX=/ws/scripts/sandbox-run.sh SANDBOX_BIN=/s/bin'
  const r = await go(nargs({ toolchain_env: env }), ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))
  assert.match(finds(r)[0].prompt, /REVIEW_ROUND_DIR=\/w\/reviews\/1-r\/1-abc1234 REVIEW_SCRATCH_ROOT=\/w\/s REVIEW_SCRATCH=\/w\/s\/sandbox-find-1 PATH="\$PATH:\/ws\/scripts"/)
  assert.match(r.by('judge:a.go:A-lines+removed')[0].prompt, /REVIEW_SCRATCH=\/w\/s\/sandbox-judge-g1/)
})

test('the project\'s review notes reach each finder and judge beside its folder skill, and nothing where setup wrote none', async () => {
  const r = await go(nargs({ project_rules: { finder: '/s/project/finder.md', verifier: '/s/project/verifier.md' } }), ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))
  for (const c of finds(r)) { assert.match(c.prompt, /The project's review notes: \/s\/project\/finder\.md/); assert.doesNotMatch(c.prompt, /verifier\.md/) }
  assert.match(r.by('judge:a.go:A-lines+removed')[0].prompt, /The project's review notes: \/s\/project\/verifier\.md/)
  assert.match(r.by('judge:a.go:A-lines+removed')[0].prompt, /Your skill is skills\/review-judge\/SKILL\.md/)
  assert.doesNotMatch((await go(nargs(), ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))).calls.map(c => c.prompt).join('\n'), /project's review notes/)
})

test('a re-review round hands each finder the earlier fixes on its files, and the judge the earlier check on its line', async () => {
  const r = await go(nargs({ prior_applied: { 'pkg/a.go:10': [{ commit: 'abc1234', round: '1-r', what: 'the cap' }] }, prior_checks: { 'pkg/a.go:10': [{ round: '1-r', check: 'go test -run TestCap ./pkg' }] } }),
    ans({ 'find#1': { candidates: [cand()], unfinished: [] } }))
  assert.match(finds(r)[0].prompt, /pkg\/a\.go:10: abc1234 in 1-r, the cap/)
  assert.match(r.by('judge:a.go:A-lines+removed')[0].prompt, /1-r: go test -run TestCap \.\/pkg/)
})

test('finder.bundle_lines as a map takes the finder model\'s count, else its default', async () => {
  const stages = CFG(); stages.finder.bundle_lines = { default: 400, small: 40 }
  const cut = model => go(nargs({ plan_only: true, model, stages, file_lines: { 'p/a.go': 30, 'q/b.go': 30 } }), ans()).then(r => r.result.bundles.map(u => u.code_lines))
  assert.deepEqual(await cut('small'), [30, 30])
  assert.deepEqual(await cut('big'), [60])
})

test('setup\'s file_kinds wins over the docs/ path rule: code under a docs/ directory sizes its bundle', async () => {
  const kinds = { 'src/features/docs/a.ts': 'code', 'src/features/docs/b.ts': 'code' }
  const r = await go(nargs({ plan_only: true, file_lines: { 'src/features/docs/a.ts': 30, 'src/features/docs/b.ts': 10 }, file_kinds: kinds }), ans())
  assert.deepEqual(r.result.bundles.map(u => u.code_lines), [40])
  assert.match(r.result.table, /^find:[^,]+, code: 2 files, 40 changed lines of code;/)
  const doc = await go(nargs({ plan_only: true, file_lines: { 'pkg/a.go': 20, 'pkg/notes.go': 20 }, file_kinds: { 'pkg/a.go': 'code', 'pkg/notes.go': 'doc' } }), ans())
  assert.deepEqual(doc.result.bundles.map(u => u.code_lines), [20], 'a file setup marks doc counts toward no bundle')
})

test('plan_only returns the bundles and the finder table, launching no agent', async () => {
  const r = await go(nargs({ plan_only: true, critical_path: true }), ans())
  assert.equal(r.calls.length, 0)
  assert.deepEqual(r.result.bundles, [{ id: 1, files: ['pkg/a.go', 'pkg/b.go'], code_lines: 40, critical: true, label: 'hot', temperature: 'unrated', line_limit: 400, zones: ['pkg'], effort: 'xhigh', second_judge: false, cut: [] }])
  assert.deepEqual(r.result.finders.map(f => f.label), ['find:pkg:A-lines+removed', 'find:pkg:B-reach+bounds'])
  assert.deepEqual(r.result.finders.map(f => f.cells), [['A'], ['B']])
  assert.match(r.result.table, /^find:pkg:A-lines\+removed, code: 2 files, 40 changed lines of code, critical; A\n/)
})

test('a finder\'s leads and a shallow finder\'s cells go to the thin cells; no second wave runs', async () => {
  const r = await go(nargs({ sections: { sections: [{ name: 'P2P', files: ['pkg/a.go'], lines: ['x'] }], unmapped: [] } }), ans({
    'find#1': { candidates: [], unfinished: [], leads: [{ file: 'pkg/other.go', line: 9, question: 'Does the dialer retry forever?' }] } }))
  assert.deepEqual(r.result.thin.map(c => [c.unit, c.why]), [['Does the dialer retry forever?', 'a lead find:pkg:A-lines+removed+catalog returned'],['A', 'shallow: no candidate, no settled row, nothing unfinished']])
  assert.equal(finds(r).length, 2)
})

test('each finder, judge and the reflector launches with a label ending on the model and effort its options carry, a stage\'s own model winning over args.model', async () => {
  const one = { 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': echo('CONFIRMED') }
  const runsOn = c => `@${(c.opts.model || 'claude-opus-5-5').replace(/^claude-/, '')}/${c.opts.effort}`
  const r = await go(nargs({ stages: reflecting(), model: 'claude-opus-5-5' }), ans(one))
  assert.deepEqual(r.calls.map(c => c.opts.label).sort(), ['find:pkg:A-lines+removed@opus-5-5/high', 'find:pkg:B-reach@opus-5-5/high', 'judge:a.go:A-lines+removed@opus-5-5/high', 'reflect@opus-5-5/xhigh'])
  for (const c of r.calls) assert.ok(c.opts.label.endsWith(runsOn(c)), c.opts.label)
  const stages = reflecting(); stages.verifier = { ...stages.verifier, model: 'claude-sonnet-5-0' }
  const own = await go(nargs({ stages: reflecting(), model: 'claude-opus-5-5', stages }), ans(one))
  assert.deepEqual(own.calls.map(c => c.opts.label).sort(), ['find:pkg:A-lines+removed@opus-5-5/high', 'find:pkg:B-reach@opus-5-5/high', 'judge:a.go:A-lines+removed@sonnet-5-0/high', 'reflect@sonnet-5-0/xhigh'])
  for (const c of own.calls) assert.ok(c.opts.label.endsWith(runsOn(c)), c.opts.label)
})


test('the reflector has its own launch options after scope and preset overlays, even without candidates', async () => {
  const stages = CFG()
  Object.assign(stages.verifier, { model: 'a-judge', harness: 'opencode', variants: ['high'] })
  stages.reflector = { always: true, model: 'codex-light', harness: 'codex', effort: 'high', variants: ['low', 'medium'] }
  stages.scope_stages.lean.reflector = { effort: 'medium' }
  stages.presets.standard.reflector = { effort: 'low' }
  const args = () => nargs({ scope: 'lean', stages: structuredClone(stages) })
  const options = { model: 'codex-light', harness: 'codex', effort: 'low', variants: ['low', 'medium'] }
  const plan = await go({ ...args(), plan_only: true }, ans())
  assert.deepEqual(plan.result.reflector, options)
  assert.equal(plan.calls.length, 0)
  const withoutCandidates = await go(args(), ans())
  assert.equal(withoutCandidates.by('reflect').length, 1)
  assert.equal(judges(withoutCandidates).length, 0)
  const withJudge = await go(args(), ans({ 'find#1': { candidates: [cand()], unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  const launch = ({ model, harness, effort, variants }) => ({ model, harness, effort, variants })
  assert.deepEqual(launch(withJudge.by('reflect')[0].opts), options)
  assert.deepEqual(launch(withJudge.by('judge:a.go:A-lines+removed')[0].opts),
    { model: 'a-judge', harness: 'opencode', effort: 'high', variants: ['high'] })
})

test('a reflector effort alone inherits the verifier route and a separate model resolves its own route', async () => {
  const stages = CFG()
  Object.assign(stages.verifier, { model: 'a-judge', harness: 'opencode', variants: ['high'] })
  const plan = reflector => go(nargs({ stages: { ...stages, reflector }, plan_only: true }), ans()).then(r => r.result.reflector)
  assert.deepEqual(await plan({ effort: 'low' }), { model: 'a-judge', harness: 'opencode', effort: 'low', variants: ['high'] })
  assert.deepEqual(await plan({ model: 'claude-example' }), { model: 'claude-example', effort: 'xhigh' })
  assert.equal(await plan(undefined), undefined)
})

const HOT = { risk: { hot: ['pkg/a.go'], warm: [], cold: [] } }
// Setup keeps stages.cross_family on --second-judge alone, where the second judge runs.
const XFS = () => { const s = CFG(); s.cross_family = { model: 'mistral-large-4-0' }; return s }
const critical = (second, settle) => (p, o) => {
  if (jobOf(p, o) === 'find#1') return { candidates: [cand()], unfinished: [] }
  if (/^find:/.test(o.label)) return { candidates: [], unfinished: [], dropped: [SETTLED] }
  if (nameOf(o) === 'reflect') return { other_bugs: [] }
  if (/:second$/.test(nameOf(o))) return echo(second)(p)
  if (/:settle$/.test(nameOf(o))) return echo(settle)(p)
  return echo('CONFIRMED')(p)
}

test('an independent second judge keeps the original finder twin', async () => {
  const stages = XFS()
  stages.cross_family.roles = ['finder']
  stages.second_judge = { model: 'another-judge', harness: 'codex' }
  const r = await go(nargs({ stages, ...HOT }), critical('CONFIRMED'))
  assert.ok(finds(r).some(c => c.opts.model === stages.cross_family.model))
  const second = r.calls.find(c => nameOf(c.opts).endsWith(':second'))
  assert.equal(second.opts.model, 'another-judge')
  assert.equal(second.opts.harness, 'codex')
  assert.equal(r.result.second_judges.agreed, 1)
})

test('where setup keeps the cross-family model each critical batch takes a second judge on it, its judges at the hot rung; without it none', async () => {
  const r = await go(nargs({ stages: XFS(), ...HOT }), critical('CONFIRMED'))
  const js = r.calls.filter(c => /^judge/.test(c.opts.label))
  assert.deepEqual(js.map(c => [nameOf(c.opts), c.opts.model, c.opts.effort]).sort(), [
    ['judge:a.go:A-lines+removed', undefined, 'xhigh'], ['judge:a.go:A-lines+removed:second', 'mistral-large-4-0', 'xhigh']])
  assert.deepEqual(r.result.second_judges, { agreed: 1, disagreed: [], unjudged: [] })
  assert.equal(judges(await go(nargs({ stages: XFS() }), critical('CONFIRMED'))).length, 1, 'a bundle off the critical path takes none')
  assert.equal(judges(await go(nargs({ stages: CFG(), ...HOT }), critical('CONFIRMED'))).length, 1, 'no cross-family model, no second judge')
  const one = SHIPPED(); one.cross_family = { model: 'mistral-large-4-0' }; one.finder.effort = 'xhigh'
  assert.equal(judges(await go(nargs({ stages: one, preset: 'light', ...HOT }), critical('CONFIRMED'))).length, 2, 'one finder a bundle takes it')
  const docs = await go(nargs({ stages: one, file_lines: { 'docs/adr/x.md': 30 } }), critical('CONFIRMED'))
  assert.deepEqual([finds(docs).map(c => c.opts.effort), judges(docs).length], [['high', 'high'], 1], 'a change with no code runs at high, its twin too, and takes no second judge')
})

test('plan_only counts a twin for each finder and a second judge for each critical batch alone', async () => {
  const plan = async extra => (await go(nargs({ plan_only: true, stages: XFS(), ...extra }), ans())).result
  const off = await plan({})
  assert.deepEqual(off.finders.map(f => f.slot), ['A', 'B', 'A:xf', 'B:xf'], 'as many twins as the session\'s finders')
  assert.deepEqual([off.bundles.map(u => u.second_judge), off.second_judges, off.judges], [[false], 0, 1])
  const hot = await plan(HOT)
  assert.deepEqual([hot.bundles.map(u => u.second_judge), hot.second_judges, hot.judges], [[true], hot.critical_judges, 2 * hot.critical_judges])
  const pass = await plan({ preset: 'critical', topics: ['A holds'], topic_groups: [{ group: 'g', topics: ['A holds'] }] })
  assert.deepEqual([pass.bundles.map(u => u.second_judge), pass.second_judges, pass.judges], [[true], 1, 2], 'a critical pass judges every batch twice, hot or not')
  const capped = XFS(); capped.finder.max_per_bundle = 3
  const cut = await go(nargs({ plan_only: true, stages: capped }), ans())
  assert.deepEqual(cut.result.finders.map(f => f.slot), ['A', 'B', 'A:xf'])
  assert.ok(cut.logs.some(l => l === 'bundle 1: finder.max_per_bundle 3 cuts B:xf'), cut.logs.join('\n'))
  assert.deepEqual(cut.result.bundles[0].cut, ['B:xf'])
})

test('a stage\'s own harness and variants reach its agents and never the cross-family finder or the second judge', async () => {
  const stages = XFS()
  for (const k of ['finder', 'verifier']) Object.assign(stages[k], { model: 'opencode/glm-5.3', harness: 'opencode', variants: ['low', 'high'] })
  const r = await go(nargs({ stages, ...HOT }), critical('CONFIRMED'))
  const opts = r.calls.filter(c => /^(find|judge)/.test(c.opts.label)).map(c => [nameOf(c.opts), c.opts.model, c.opts.harness, c.opts.variants])
  assert.deepEqual(opts.filter(([l]) => /mistral|:second$/.test(l)).map(o => o.slice(1)),
    [['mistral-large-4-0', undefined, undefined], ['mistral-large-4-0', undefined, undefined], ['mistral-large-4-0', undefined, undefined]])
  assert.ok(opts.filter(([l]) => !/mistral|:second$/.test(l)).every(([, m, h, v]) => m === 'opencode/glm-5.3' && h === 'opencode' && v.join() === 'low,high'))
})

test('a disagreement goes to a third judge handed both verdicts and their evidence; round assemble, not the runner, reads the outcome', async () => {
  const r = await go(nargs({ stages: XFS(), ...HOT }), critical('REFUTED', 'REFUTED'))
  assert.match(r.by('judge:a.go:A-lines+removed:settle')[0].prompt, /Two judges disagree on this candidate[\s\S]*The first judge read CONFIRMED[\s\S]*The second judge, of another model family, read REFUTED[\s\S]*Disproving line: a\.go:3/)
  assert.equal(r.result.refuted, 1, 'the runner\'s counts follow the settle judge, as round assemble does')
  assert.match(r.result.shape, /; 1 refuted\./)
  assert.deepEqual(r.result.second_judges.disagreed.map(d => [d.first, d.second, d.settled]), [['CONFIRMED', 'REFUTED', 'REFUTED']])
  const open = await go(nargs({ stages: XFS(), ...HOT }), critical('REFUTED', 'PLAUSIBLE'))
  assert.deepEqual(open.result.second_judges.disagreed.map(d => d.settled), [null])
})

test('verifier.budget_candidates splits one file\'s candidates in line order; a critical bundle takes the critical key', async () => {
  const five = { candidates: [1, 2, 3, 4, 5].map(n => cand({ line: n * 10, summary: `s${n}` })), unfinished: [] }
  const batchLines = r => r.calls.filter(c => /^judge/.test(c.opts.label)).map(c => [...c.prompt.matchAll(/Candidate #\d+: pkg\/a\.go:(\d+)/g)].map(m => +m[1]))
  const stages = CFG(); stages.verifier = { ...stages.verifier, budget_candidates: 2, budget_candidates_critical: 1 }
  const plain = await go(nargs({ stages }), ans({ 'find#1': five, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(batchLines(plain), [[10, 20], [30, 40], [50]])
  const hot = await go(nargs({ stages, ...HOT }), ans({ 'find#1': five, 'judge*': echo('CONFIRMED') }))
  assert.equal(batchLines(hot).length, 5)
})

test('verifier.budget_candidates_target closes a batch before a file past it, a file staying whole up to the cap', async () => {
  // One candidate on a.go, three on b.go, four on c.go: the cap of 5 packs a.go with b.go, a target of 3 closes before
  // b.go, and c.go's four stay in one batch under the cap.
  const on = (file, n) => [...Array(n).keys()].map(i => cand({ file, line: i + 1, summary: `${file}${i}` }))
  const files = { candidates: [...on('pkg/a.go', 1), ...on('pkg/b.go', 3), ...on('pkg/c.go', 4)], unfinished: [] }
  const stages = CFG(); stages.verifier = { ...stages.verifier, budget_candidates: 5 }
  const capped = await go(nargs({ stages }), ans({ 'find#1': files, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(capped.result.group_sizes, [4, 4])
  stages.verifier.budget_candidates_target = 3
  const aimed = await go(nargs({ stages }), ans({ 'find#1': files, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(aimed.result.group_sizes, [1, 3, 4])
  // A file past the cap still fills it, its tail left for the next file, target or none.
  const six = await go(nargs({ stages }), ans({ 'find#1': { candidates: on('pkg/c.go', 6), unfinished: [] }, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(six.result.group_sizes, [5, 1])
  // A critical bundle aims at the target under its own cap.
  stages.verifier.budget_candidates_critical = 5
  const hot = await go(nargs({ stages, ...HOT }), ans({ 'find#1': files, 'judge*': echo('CONFIRMED') }))
  assert.deepEqual(hot.result.group_sizes, [1, 3, 4])
})

test('automatic effort follows each bundle, the override keeps coverage and independent judge settings', async () => {
  for (const [tier, level] of [['cold','medium'], ['warm','high'], ['hot','xhigh'], ['unrated','high']]) {
    const stages = SHIPPED()
    const risk = { cold: [], warm: [], hot: [] }
    if (tier !== 'unrated') risk[tier] = ['pkg/a.go']
    const args = () => nargs({ stages: structuredClone(stages), risk, file_lines: { 'pkg/a.go': 10 } })
    const plan = (await go({ ...args(), plan_only: true }, ans())).result
    assert.deepEqual(plan.finders.map(f => f.effort), [level])
    const live = await go(args(), ans())
    assert.deepEqual(finds(live).map(c => c.opts.effort), [level])
    assert.equal(live.by('reflect').length, 0)
    stages.finder.fixed_effort = true
    stages.finder.effort = 'medium'
    stages.effort.judge_min = 'low'
    const pinned = (await go({ ...args(), plan_only: true }, ans())).result
    assert.deepEqual(pinned.finders.map(f => f.effort), ['medium'])
    assert.equal(pinned.efforts.judge_critical, 'xhigh')
  }
})
