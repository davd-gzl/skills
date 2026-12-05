// node --test scripts/workflows/tests/review-pipeline.test.mjs   (from the workspace root)
// review-pipeline.js through tests/harness.mjs, with review-pipeline.json as args.stages.
import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { run, baseArgs } from './harness.mjs'

const HERE = path.dirname(new URL(import.meta.url).pathname)
const SRC = fs.readFileSync(path.resolve(HERE, '..', 'review-pipeline.js'), 'utf8')
const CFG = () => JSON.parse(fs.readFileSync(path.resolve(HERE, '..', 'review-pipeline.json'), 'utf8'))
const go = (args, answer) => run(args, answer, SRC)

const MATERIAL = { files: 2, added_lines: 40, deleted_lines: 5, test_files: 0, prose_lines: 0, doc_files: 0, page_files: 0, rollout_files: 0 }
const bundle = (id, files, angles = ['lines', 'reach'], o = {}) => ({ id, name: `b${id}`, files, added: 40, deleted: 0, tier: '', angles, diff_file: `/s/b${id}.md`, diff_file_blank: `/s/b${id}-blank.md`, ...o })
const nargs = (o = {}) => baseArgs({ stages: CFG(), preset: 'standard', material: MATERIAL, bundles: [bundle(1, ['pkg/a.go', 'pkg/b.go'])],
  diff_file: '/s/diff.md', diff_file_blank: '/s/diff-blank.md', head_nocomments: '/s/head-nocomments', risk_file: '/s/risk.md', ...o })
const cand = (o = {}) => ({ file: 'pkg/a.go', line: 10, angle: 'lines', summary: 's', failure_scenario: 'f', verify_by: 'go test ./pkg', band: 'Warning', checked: true, fix_kind: 'code', ...o })
const proof = (line, o = {}) => cand({ line, run: true, evidence: '--- FAIL: TestX', repro_path: `tests/find-1-${line}_test.go`, ...o })
// The finder of job n, whose label names its group and angles, not its number: find#3, or find#3:unfinished in the
// wave over unfinished units, matches it by the prompt's own line.
const jobOf = (p, o) => { const m = /You are finder (\d+) of this round(, sent to units)?/.exec(p); return /^find2?:/.test(o.label) && m ? `find#${m[1]}${m[2] ? ':unfinished' : ''}` : null }
// An answer per label: a key matches its label exactly, a finder's job as find#<n>, or every label it opens where it
// ends on *.
const SETTLED = { file: 'pkg/a.go', line: 1, angle: 'lines', summary: 'holds', settled_by: 'a read of the guard' }
const ans = (over = {}) => (p, o, n) => {
  for (const [k, f] of Object.entries(over)) if (o.label === k || jobOf(p, o) === k || (k.endsWith('*') && o.label.startsWith(k.slice(0, -1)))) return typeof f === 'function' ? f(p, o, n) : f
  if (o.label === 'planner') return { bounds: [], read_together: [], parts: [], design: false }
  // A second planner call answers nothing unless a test says: the wave falls back to the units as they are.
  if (o.label === 'planner:wave2') return null
  // A finder that settled what it read: no candidate, one dropped row a check settled, so it is not shallow.
  if (/^find2?:/.test(o.label)) return { candidates: [], unfinished: [], dropped: [SETTLED] }
  if (o.label.startsWith('judge:')) return { verdicts: [] }
  return 'done'
}
const finds = r => r.calls.filter(c => /^find:/.test(c.opts.label))
const judges = r => r.calls.filter(c => /^judge:/.test(c.opts.label)).map(c => c.opts.label)
const echo = state => (p, o) => ({ verdicts: [...p.matchAll(/Candidate #(\d+): ([^:]+):(\d+)/g)].map(m => ({ index: +m[1], state, band: 'Warning', file: m[2], line: +m[3], tldr: 't', details: 'd', evidence: 'e', repro_path: '', base_behaves_the_same: false })) })

test('quick runs no planner; standard plans first, its files read together reshape the bundles and its bound goes to the part\'s bound finder', async () => {
  const q = await go(nargs({ preset: 'quick' }), ans())
  assert.equal(q.by('planner').length, 0, 'quick: the measured diff and the risk table set the work alone')
  const r = await go(nargs({ bundles: [bundle(1, ['pkg/a.go']), bundle(2, ['pkg/a_test.go'])] }), ans({
    planner: { bounds: [bound('pkg/a.go', { line: 3, what: 'a TTL', critical: true })], read_together: [['pkg/a.go', 'pkg/a_test.go']] } }))
  assert.equal(r.calls[0].opts.label, 'planner', 'the planner agent runs before any finder')
  assert.match(r.calls[0].prompt, /\/s\/diff-blank\.md/, 'it reads the blanked diff')
  assert.match(r.calls[0].prompt, /planner\.md/)
  assert.ok(r.logs.some(l => /planner: 1 bundles from the files read together, against round dispatch's 2/.test(l)), r.logs.join('\n'))
  assert.deepEqual(finds(r).map(c => c.opts.label).filter(l => !/:unfinished$/.test(l)), ['find:bound-1:spot1', 'find:all:lines+reach', 'find:all:craft'])
  assert.match(finds(r)[0].prompt, /Bound spot1: pkg\/a\.go:3, a TTL, on a critical path: \(a\)/)
  for (const code of finds(r).slice(1, 3)) {
    assert.match(code.prompt, /\/s\/b1-blank\.md and \/s\/b2-blank\.md/, 'the reshaped bundle reads both bundles\' blanked diffs')
  }
  const again = await go(nargs({ planner: { bounds: [], read_together: [] } }), ans())
  assert.equal(again.by('planner').length, 0, 'a relaunch carrying the planner runs none')
})

test('the planner is handed the changed code test-check found no test of the diff running, never its pin rows', async () => {
  const r = await go(nargs({ file_kinds: { 'pkg/a.go': 'code', 'pkg/a_test.go': 'test' }, test_candidates: [
    { file: 'pkg/a.go', line: 5, band: 'Missing test', summary: 'no test the diff adds or changes runs lines 5-9 of pkg/a.go' },
    { file: 'pkg/a_test.go', line: 3, band: 'Missing test', summary: 'TestA passes at the base, so it does not pin the change' }] }), ans())
  const p = r.by('planner')[0].prompt
  assert.match(p, /The changed code no test of this diff runs[^\n]*\n- no test the diff adds or changes runs lines 5-9 of pkg\/a\.go\n/)
  assert.doesNotMatch(p, /TestA passes at the base/)
  const none = await go(nargs(), ans())
  assert.doesNotMatch(none.by('planner')[0].prompt, /no test of this diff runs/)
})

test('a planner line past the end of its file is dropped, so the finder locates the bound itself', async () => {
  const r = await go(nargs({ file_length: { 'pkg/a.go': 88 } }), ans({
    planner: { bounds: [bound('pkg/a.go', { line: 263, what: 'a TTL', critical: true }), bound('pkg/a.go', { line: 20, what: 'a size check', critical: true })], read_together: [] } }))
  const b = finds(r).find(c => /^find:bound-/.test(c.opts.label))
  assert.match(b.prompt, /Bound spot1: pkg\/a\.go, a TTL, on a critical path:/)
  assert.match(b.prompt, /Bound spot2: pkg\/a\.go:20, a size check/)
  assert.ok(r.logs.some(l => /pkg\/a\.go:263 is past the file's 88 lines/.test(l)), r.logs.join('\n'))
})

test('the whole diff is one part: a defects finder and a craft finder on standard, the defects finder alone on quick, whatever the diff\'s size', async () => {
  const small = await go(nargs({ bundles: [bundle(1, ['pkg/a.go', 'docs/a.md'], ['lines', 'reach', 'removed'])] }), ans())
  assert.deepEqual(finds(small).map(c => c.opts.label), ['find:all:lines+reach+removed', 'find:all:craft'], small.logs.join('\n'))
  assert.match(finds(small)[0].prompt, /Your angles: lines, reach, removed;/)
  assert.match(finds(small)[0].prompt, /You are the defects finder over these files/)
  assert.match(finds(small)[1].prompt, /Your angles: craft;/)
  assert.match(finds(small)[1].prompt, /\/s\/head-nocomments/, 'craft reads the blanked copy like every code angle')
  const quick = await go(nargs({ preset: 'quick', bundles: [bundle(1, ['pkg/a.go'], ['lines', 'reach', 'removed'])] }), ans())
  assert.deepEqual(finds(quick).map(c => c.prompt.match(/Your angles: ([^;]+);/)[1]), ['lines, reach, removed'], 'quick: one finder, no craft')
  // A large diff, five directories of 2,000 changed lines each, still starts two finders, each over every file.
  const large = Array.from({ length: 5 }, (_, i) => bundle(i + 1, [`d${i}/a.go`, `d${i}/b.go`], ['lines', 'reach', 'removed'], { added: 2000 }))
  const wide = await go(nargs({ bundles: large }), ans())
  assert.equal(finds(wide).length, 2, wide.logs.join('\n'))
  for (const c of finds(wide)) assert.match(c.prompt, /Your files, in risk order, hot first: [^\n]*d0\/a\.go[^\n]*d4\/b\.go/)
})

// A connection package's shape: a group of two code files and a bundle of their two tests, nothing hot.
const SHAPE_CONN = o => nargs({ preset: 'deep', material: { ...MATERIAL, files: 4, test_files: 2, added_lines: 1040 },
  bundles: [bundle(1, ['pkg/conn/a.go', 'pkg/conn/b.go'], ['lines', 'reach', 'removed'], { added: 200 }),
    bundle(2, ['pkg/conn/a_test.go', 'pkg/conn/b_test.go'], ['tests'], { added: 840 })],
  file_lines: { 'pkg/conn/a.go': 100, 'pkg/conn/b.go': 100, 'pkg/conn/a_test.go': 420, 'pkg/conn/b_test.go': 420 }, ...o })

test('two finders at deep and one at quick, the tests riding with their code and never a finder of their own', async () => {
  const r = await go(SHAPE_CONN(), ans())
  assert.deepEqual(finds(r).map(c => c.opts.label), ['find:all:lines+reach+removed', 'find:all:craft'], r.logs.join('\n'))
  for (const c of finds(r)) {
    assert.match(c.prompt, /Your files, in risk order, hot first: [^\n]*a_test\.go/)
    assert.match(c.prompt, /\/s\/b1-blank\.md and \/s\/b2-blank\.md/)
    assert.doesNotMatch(c.prompt, /Your angles: [^\n]*tests/, 'no tests angle: test-check runs the tests')
  }
  assert.ok(r.logs.some(l => /200 changed lines of code/.test(l)), 'the tests\' lines count toward no finder')
  const quick = await go(SHAPE_CONN({ preset: 'quick' }), ans())
  assert.deepEqual(finds(quick).map(c => c.opts.label), ['find:all:lines+reach+removed'])
  assert.equal(r.result.cross_family, undefined, 'nothing hot and no bound: no cross-family pass')
})

const bound = (file, o = {}) => ({ file, line: 7, what: 'a cap on queued messages', critical: false, paths: 'Do both send paths pass the cap?', before: 'Is the message decoded before the cap is checked?', accepted: 'Does an oversize message close the connection?', files: [], ...o })
const PLAN_CONN = { read_together: [], parts: [], design: false, bounds: [
  bound('pkg/conn/a.go', { critical: true, what: 'a deadline on a send', files: ['pkg/switch.go'] }),
  bound('pkg/conn/b.go', { what: 'a size check on the error payload' }),
  bound('pkg/conn/b.go', { line: 30, paths: '', before: '', accepted: '' })],
  attacks: [{ file: 'pkg/conn/a.go', line: 3, critical: true, question: 'Can a caller stall the loop?', proves: 'a stalled run', disproves: 'a timeout', files: [] }] }

test('the planner splits only clearly unrelated parts, each its own pair of code finders; quick plans nothing, one finder', async () => {
  const b = [bundle(1, ['pkg/a/a.go']), bundle(2, ['lib/z/z.go'])]
  const split = { bounds: [], read_together: [], parts: [['pkg/a/a.go'], ['lib/z/z.go']], design: false }
  const r = await go(nargs({ bundles: b }), ans({ planner: split }))
  assert.deepEqual(finds(r).map(c => c.opts.label), ['find:pkg-a:lines+reach', 'find:pkg-a:craft', 'find:lib-z:lines+reach', 'find:lib-z:craft'], r.logs.join('\n'))
  for (const c of finds(r).slice(0, 2)) { assert.match(c.prompt, /pkg\/a\/a\.go/); assert.doesNotMatch(c.prompt, /lib\/z\/z\.go/) }
  const one = await go(nargs({ bundles: b }), ans())
  assert.deepEqual(finds(one).map(c => c.opts.label), ['find:all:lines+reach', 'find:all:craft'], 'no parts named: one part')
  const quick = await go(nargs({ preset: 'quick', bundles: b }), ans({ planner: split }))
  assert.equal(quick.by('planner').length, 0)
  assert.deepEqual(finds(quick).map(c => c.opts.label), ['find:all:lines+reach'])
})

test('the part\'s bounds go to one bound finder, each asked the ways a limit fails, never the planner\'s guesses', async () => {
  const stages = CFG(); stages.finder.model = 'claude-opus-5-5'
  const r = await go(SHAPE_CONN({ stages }), ans({ planner: PLAN_CONN }))
  assert.deepEqual(finds(r).map(c => c.opts.label).filter(l => !/:unfinished$/.test(l)), ['find:bound-1:spot1+spot2+spot3', 'find:all:lines+reach+removed', 'find:all:craft'], r.logs.join('\n'))
  const [q] = finds(r).filter(c => c.opts.label === 'find:bound-1:spot1+spot2+spot3')
  assert.deepEqual([q.opts.model, q.opts.effort], ['claude-opus-5-5', 'xhigh'], 'the finders\' own model and effort')
  assert.match(q.prompt, /Your skill is skills\/review-finder\/SKILL\.md/)
  assert.match(q.prompt, /Bound spot1: pkg\/conn\/a\.go:7, a deadline on a send, on a critical path: \(a\) which other paths reach the same resource[^\n]*\(d\) what does it refuse that honest callers send in normal use\? Start from pkg\/switch\.go\./)
  assert.match(q.prompt, /Bound spot2: pkg\/conn\/b\.go:7, a size check on the error payload: \(a\) which other paths/)
  assert.doesNotMatch(q.prompt, /Do both send paths/, 'the planner\'s own questions frame no finder')
  assert.doesNotMatch(finds(r).map(c => c.prompt).join('\n'), /stall the loop/, 'no free-form attack off a security fix')
  assert.doesNotMatch(r.by('planner')[0].prompt, /- attacks:/)
  const quick = await go(SHAPE_CONN({ preset: 'quick' }), ans({ planner: PLAN_CONN }))
  assert.deepEqual(finds(quick).map(c => c.opts.label), ['find:all:lines+reach+removed'], 'quick: no planner, hence no bound finder')
})

test('a security-fix round allows free-form attack questions beside the bounds', async () => {
  const r = await go(SHAPE_CONN({ security_fix: true }), ans({ planner: PLAN_CONN }))
  assert.match(r.by('planner')[0].prompt, /- attacks: this is a security fix/)
  assert.ok(r.by('planner')[0].opts.schema.required.includes('attacks'))
  const q = finds(r).find(c => /Can a caller stall the loop\?/.test(c.prompt))
  assert.equal(q.opts.label, 'find:bound-1:spot1+spot2+spot3+spot4', 'an attack rides with its part\'s bound finder')
  assert.match(q.prompt, /What would prove it: a stalled run/)
})

// Two sections of the catalog the diff touches, and a file no section maps.
const SECTIONS_CONN = { sections: [
  { name: 'P2P transport', files: ['pkg/conn/a.go'], lines: ['a peer making a read grow without bound', 'a send path that skips the deadline'] },
  { name: 'Determinism', files: ['pkg/conn/b.go'], lines: ['an output whose order depends on map iteration'] }],
  unmapped: ['pkg/conn/c.go'] }

test('a diff touching two sections hands their lines to the finder carrying the catalog angle; unmapped files stay read', async () => {
  const b = [bundle(1, ['pkg/conn/a.go', 'pkg/conn/b.go', 'pkg/conn/c.go'], ['lines', 'reach', 'removed'])]
  const r = await go(nargs({ bundles: b, catalog: '/w/catalog.md', sections: SECTIONS_CONN }), ans())
  const [f1, f2] = finds(r)
  assert.deepEqual(finds(r).map(c => c.opts.label), ['find:all:lines+reach+removed+catalog', 'find:all:craft'])
  assert.match(f1.prompt, /What the project's catalog says breaks where your files sit[^\n]*\n  - P2P transport:\n    - a peer making a read grow without bound\n    - a send path that skips the deadline\n  - Determinism:\n    - an output whose order depends on map iteration/)
  assert.doesNotMatch(f2.prompt, /catalog says breaks/, 'only the finder carrying the catalog angle')
  for (const c of [f1, f2]) assert.match(c.prompt, /Your files, in risk order, hot first: [^\n]*pkg\/conn\/c\.go/, 'an unmapped file stays read by the whole-diff finders')
  assert.match(r.by('planner')[0].prompt, /- P2P transport, pkg\/conn\/a\.go:\n  - a peer making a read grow without bound/, 'the planner gets the touched sections as context')
  assert.doesNotMatch(r.result.assemble, /--catalog/)
  const none = await go(nargs({ bundles: b, catalog: '/w/catalog.md', sections: { sections: [], unmapped: [] } }), ans())
  assert.deepEqual(finds(none).map(c => c.opts.label), ['find:all:lines+reach+removed', 'find:all:craft'], 'no section touched: no catalog angle')
})

test('a design-bearing change deals the design angle to one code finder, which alone reads the description', async () => {
  const r = await go(SHAPE_CONN({ description_file: '/s/description.md' }), ans({ planner: { ...PLAN_CONN, bounds: [], design: true } }))
  const withDesign = finds(r).filter(c => /The design angle: weigh the design/.test(c.prompt))
  assert.equal(withDesign.length, 1, finds(r).map(c => c.opts.label).join(', '))
  assert.match(withDesign[0].prompt, /\/s\/description\.md/)
  for (const c of finds(r).filter(c => !withDesign.includes(c))) assert.doesNotMatch(c.prompt, /\/s\/description\.md/)
  const plain = await go(SHAPE_CONN({ description_file: '/s/description.md' }), ans({ planner: PLAN_CONN }))
  assert.ok(!finds(plain).some(c => /The design angle/.test(c.prompt)))
})

test('leads and unfinished units go to the planner once more, which plans the second wave from them and the first wave\'s candidates', async () => {
  const wave2 = { questions: [
    { file: 'pkg/conn/b.go', line: 40, question: 'Does Close race Send?', proves: 'a -race run', disproves: 'a lock held across both', files: ['pkg/conn/b.go'], own: true },
    { file: 'pkg/conn/a.go', line: 12, question: 'Is the cap read once?', proves: 'two reads', disproves: 'one read', files: [], own: false }],
    units: [{ angle: 'reach', files: ['pkg/conn/a.go'], why: 'the budget ran out' }] }
  const r = await go(SHAPE_CONN(), ans({ planner: PLAN_CONN, 'planner:wave2': wave2,
    'find#1': { candidates: [proof(10, { file: 'pkg/conn/a.go' })], unfinished: [{ angle: 'lines', files: ['pkg/conn/a.go'], why: 'the budget ran out' }],
      leads: [{ file: 'pkg/conn/b.go', line: 40, question: 'Close may race Send' }] } }))
  const replan = r.by('planner:wave2')[0]
  assert.match(replan.prompt, /pkg\/conn\/b\.go:40: Close may race Send/, 'the lead')
  assert.match(replan.prompt, /lines over bundle 1, the budget ran out/, 'the unfinished unit')
  assert.match(replan.prompt, /#1 pkg\/conn\/a\.go:10 \[lines\] Warning/, 'the first wave\'s candidates')
  const second = r.calls.filter(c => /:unfinished$/.test(c.opts.label)).map(c => c.opts.label)
  assert.deepEqual(second, ['find:bound-1:spot1+spot2+spot3:unfinished', 'find:all:reach:unfinished'], r.logs.join('\n'))
  for (const q of [/Is the cap read once\?/, /Does Close race Send\?/]) assert.match(r.calls.find(c => c.opts.label === 'find:all:reach:unfinished').prompt, q)
  assert.ok(r.calls.findIndex(c => /^judge:/.test(c.opts.label)) > r.calls.findIndex(c => c.opts.label === 'find:all:reach:unfinished'), 'the second wave runs before the judges')
})

test('a part holding a critical bound, or one where a judge confirms a Critical or a Warning, goes to the cross-family pass', async () => {
  const r = await go(SHAPE_CONN(), ans({ planner: PLAN_CONN }))
  const g = r.result.cross_family.groups
  assert.deepEqual(g.map(x => [x.group, x.angles, x.hot.sort()]), [['all', ['lines', 'reach', 'removed', 'craft'], ['pkg/conn/a.go']]], 'the critical bound; the dealt one on b.go is no reason')
  assert.equal(g[0].diff_file_blank, '/s/b1-blank.md and /s/b2-blank.md')
  assert.equal(r.result.cross_family.bounds, false)
  const none = await go(SHAPE_CONN({ risk: { hot: ['pkg/conn/a.go'], warm: [], cold: [] } }), ans())
  assert.equal(none.result.cross_family, undefined, 'a risk-hot file with no critical bound: no pass')
  const promoted = await go(SHAPE_CONN(), ans({ 'find#1': { candidates: [proof(10, { file: 'pkg/conn/b.go' })], unfinished: [] }, 'judge:*': echo('CONFIRMED') }))
  assert.deepEqual(promoted.result.cross_family.groups.map(x => x.hot), [['pkg/conn/b.go']], 'a confirmed Warning promotes its part')
  // The pass itself: the groups as args.cross_groups, closing the round under critical-<n>/, no planner, no new pass.
  const pass = await go(SHAPE_CONN({ cross_groups: g, parent_round: '/w/reviews/1-r/1-abc1234', critical_pass: 1, planner: {} }), ans())
  assert.deepEqual(finds(pass).map(c => c.opts.label), ['find:all:lines+reach+removed+craft'])
  assert.match(finds(pass)[0].prompt, /\/s\/head-nocomments/)
  assert.match(finds(pass)[0].prompt, /\/s\/b1-blank\.md and \/s\/b2-blank\.md/)
  assert.match(pass.result.assemble, /round assemble \/w\/reviews\/1-r\/1-abc1234\/critical-1 /)
  assert.equal(pass.result.cross_family, undefined)
})

test('test-check\'s candidates reach the judges like an analyzer\'s; on quick those below Warning are dropped', async () => {
  const tc = [cand({ file: 'pkg/conn/a.go', line: 20, angle: 'tests', band: 'Missing test', index: 8001, summary: 'uncovered' }),
    cand({ file: 'pkg/conn/b.go', line: 5, angle: 'tests', band: 'Warning', index: 8002, summary: 'pins nothing' })]
  const r = await go(SHAPE_CONN({ test_candidates: tc, stages: (s => { s.finder.missing_test = true; return s })(CFG()) }), ans())
  const j = r.calls.filter(c => /^judge:/.test(c.opts.label)).map(c => c.prompt).join('\n')
  assert.match(j, /pkg\/conn\/a\.go:20 \[tests\]/); assert.match(j, /pkg\/conn\/b\.go:5 \[tests\]/)
  const quick = await go(SHAPE_CONN({ preset: 'quick', test_candidates: tc }), ans())
  const jq = quick.calls.filter(c => /^judge:/.test(c.opts.label)).map(c => c.prompt).join('\n')
  assert.doesNotMatch(jq, /a\.go:20/); assert.match(jq, /b\.go:5 \[tests\]/)
})

test('claims runs on no preset; named by +claims, one claims finder reads the files whose claims change and the description', async () => {
  const material = { ...MATERIAL, prose_lines: 3, doc_files: 1, claim_files: ['docs/a.md'] }
  const b = [bundle(1, ['pkg/a.go', 'docs/a.md'], ['lines', 'reach', 'claims'])]
  for (const preset of ['quick', 'standard', 'deep']) {
    const r = await go(nargs({ preset, material, bundles: b }), ans())
    assert.ok(!finds(r).some(c => /:claims$/.test(c.opts.label)), preset)
  }
  const stages = CFG(); stages.finder.angles = ['claims']
  const named = await go(nargs({ stages, material, bundles: b, description_file: '/s/description.md' }), ans())
  const claims = finds(named).filter(c => /:claims$/.test(c.opts.label))
  assert.deepEqual(claims.map(c => c.opts.label), ['find:all:claims'])
  assert.match(claims[0].prompt, /Your files, in risk order, hot first: docs\/a\.md\./)
  assert.match(claims[0].prompt, /\/s\/description\.md/)
})

test('a finder over code is handed the blanked copy and diff alone and never the description; the claims finder reads the head and the description', async () => {
  const stages = CFG(); stages.finder.angles = ['claims']
  const r = await go(nargs({ stages, material: { ...MATERIAL, prose_lines: 3, doc_files: 1, claim_files: ['docs/a.md'] }, description_file: '/s/description.md', threads: 'THREADS-LINE', target: 'o/r#7',
    bundles: [bundle(1, ['pkg/a.go', 'docs/a.md'], ['lines', 'reach', 'claims'])], author_points: ['the cap is per peer: it is'] }), ans())
  const code = finds(r).filter(c => !/:claims$/.test(c.opts.label)), claims = finds(r).find(c => /:claims$/.test(c.opts.label))
  assert.deepEqual(code.map(c => c.prompt.match(/Your angles: ([^;]+);/)[1]), ['lines, reach', 'craft'])
  for (const c of [...code, claims]) assert.match(c.prompt, /Your skill is skills\/review-finder\/SKILL\.md/)
  for (const c of code) {
    assert.match(c.prompt, /\/s\/head-nocomments/)
    assert.match(c.prompt, /\/s\/b1-blank\.md/)
    assert.doesNotMatch(c.prompt, /\/s\/b1\.md|\/s\/description\.md|THREADS-LINE|gh pr view 7 |the cap is per peer/)
    assert.match(c.prompt, /no gh pr view, no gh api on the pull request/)
  }
  assert.match(claims.prompt, /Your angles: claims;/)
  assert.match(claims.prompt, /You are the claims finder: the claims are your subject/)
  assert.match(claims.prompt, /\/s\/description\.md/)
  assert.match(claims.prompt, /THREADS-LINE/)
  assert.match(claims.prompt, /the cap is per peer: it is/)
  assert.match(claims.prompt, /\/s\/b1\.md/)
  assert.match(claims.prompt, /The head worktree, \/w\/head: read and grep the code there/)
  assert.match(r.by('planner')[0].prompt, /no gh pr view/, 'the planner reads no description either')
  // With no +claims, the author's points reach no finder, and the round says so.
  const none = await go(nargs({ author_points: ['the cap is per peer: it is'] }), ans())
  assert.ok(none.logs.some(l => /the user named no \+claims, so the 1 point the author weighed reach no finder/.test(l)), none.logs.join('\n'))
})

const jobCall = (r, k) => r.calls.find(c => jobOf(c.prompt, c.opts) === k)
test('the units a finder left unfinished, and a dead finder\'s, get one wave before the judges; what that wave leaves reaches the result', async () => {
  const r = await go(nargs({ bundles: [bundle(1, ['pkg/a.go', 'pkg/b.go']), bundle(2, ['pkg/c.go'])] }), ans({
    'find#1': { candidates: [], unfinished: [{ angle: 'lines', files: ['pkg/c.go'], why: 'the budget ran out' }] },
    'find#2': null,
    'find#3:unfinished': { candidates: [], unfinished: [{ angle: 'lines', files: ['pkg/c.go'], why: 'a refusal' }] },
  }))
  const order = r.calls.filter(c => /^find:/.test(c.opts.label)).map(c => jobOf(c.prompt, c.opts))
  assert.deepEqual(order, ['find#1', 'find#2', 'find#3:unfinished', 'find#4:unfinished'], r.logs.join('\n'))
  const wave = jobCall(r, 'find#3:unfinished')
  assert.equal(wave.opts.label, 'find:all:lines:unfinished')
  assert.match(wave.prompt, /lines over bundle 2, the budget ran out/)
  assert.match(jobCall(r, 'find#4:unfinished').prompt, /craft over bundle 1; craft over bundle 2/, 'the dead finder\'s units')
  assert.ok(!r.calls.some(c => c.opts.label.startsWith('judge:')), 'the wave runs before any judge, and this round has none')
  assert.deepEqual(r.result.unfinished, ['lines over bundle 2 (a refusal)'])
})

test('on standard the round is planner, finders and judges alone: no merge, gap, writer, text or overview agent, and the master gets the assemble command', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [proof(10), proof(20)], unfinished: [] }, 'judge:*': echo('CONFIRMED') }))
  const labels = r.calls.map(c => c.opts.label)
  assert.deepEqual(labels.filter(l => !/^(planner|find:|judge:)/.test(l)), [], labels.join(', '))
  for (const gone of ['merge', 'write', 'text-pass', 'overview']) assert.equal(r.by(gone).length, 0, gone)
  assert.ok(!labels.some(l => /:gap$|^write:/.test(l)))
  const j = r.calls.filter(c => /^judge:/.test(c.opts.label)).map(c => c.prompt).join('\n')
  assert.match(j, /Candidate #1: pkg\/a\.go:10/); assert.match(j, /Candidate #2: pkg\/a\.go:20/)
  assert.doesNotMatch(j, /Same root cause/, 'no merge agent folds candidates')
  assert.equal(r.result.stopped, null)
  assert.equal(r.result.confirmed, 2)
  assert.match(r.result.assemble, /^\.\/scripts\/round assemble \/w\/reviews\/1-r\/1-abc1234 --repo \/w\/head --sha abc1234def --base def5678abc --title ".*" --shape ".*" --evidence yes$/)
  assert.equal(r.result.written, undefined)
})

test('judges batch by the proof they must build: up to 6 with the finder\'s artifact, 2 from scratch, 3 under deep, reads as the preset says', async () => {
  const many = { candidates: [...Array.from({ length: 7 }, (_, i) => proof(10 + i)), ...Array.from({ length: 3 }, (_, i) => cand({ line: 50 + i })), ...Array.from({ length: 3 }, (_, i) => cand({ line: 80 + i, band: 'Nit' }))], unfinished: [] }
  const r = await go(nargs(), ans({ 'find#1': many }))
  assert.deepEqual(judges(r).sort(), ['judge:all:proven', 'judge:all:proven-2', 'judge:all:read', 'judge:all:scratch', 'judge:all:scratch-2'], r.logs.join('\n'))
  const p = r.calls.find(c => c.opts.label === 'judge:all:proven').prompt
  assert.match(p, /Your skill is skills\/review-judge\/SKILL\.md/)
  assert.match(p, /rerun that artifact at the head and at the merge base/)
  assert.match(r.calls.find(c => c.opts.label === 'judge:all:scratch').prompt, /build the smallest check that would/)
  assert.match(r.calls.find(c => c.opts.label === 'judge:all:read').prompt, /a read of the lines or a grep of the callers settles it/)
  const deep = await go(nargs({ preset: 'deep' }), ans({ 'find#1': many }))
  assert.deepEqual(judges(deep).filter(l => /proven/.test(l)), ['judge:all:proven', 'judge:all:proven-2', 'judge:all:proven-3'])
  const crit = await go(nargs({ preset: 'critical', topics: ['the guard holds on every call'] }), ans({ 'find#1': { candidates: [proof(10), proof(11), cand({ line: 12 })], unfinished: [] } }))
  assert.deepEqual(judges(crit).sort(), ['judge:topic:proven', 'judge:topic:proven-2', 'judge:topic:scratch'], 'critical: one judge per candidate')
})

test('the judge gets the description and the merge base; on the author\'s own round it writes the fix patches', async () => {
  const r = await go(nargs({ own_pr: true, target: 'o/r#9' }), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] } }))
  const p = r.calls.find(c => /^judge:/.test(c.opts.label)).prompt
  assert.match(p, /gh pr view 9 -R o\/r --json body,closingIssuesReferences/)
  assert.match(p, /merge base def5678abc, worktree \/w\/base/)
  assert.match(p, /write the patches per fixes\.md/)
  assert.match(r.result.assemble, /round assemble .* --own-pr yes --evidence yes$/)
})

test('the project\'s review notes reach each finder and judge beside its folder skill, and nothing where setup wrote none', async () => {
  const r = await go(nargs({ project_rules: { finder: '/s/project/finder.md', verifier: '/s/project/verifier.md' } }), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] } }))
  assert.match(finds(r)[0].prompt, /The project's review notes: \/s\/project\/finder\.md\. Where they and your skill differ on how to run the project's tests, the notes win\./)
  assert.doesNotMatch(finds(r)[0].prompt, /verifier\.md/)
  const j = r.calls.find(c => /^judge:/.test(c.opts.label)).prompt
  assert.match(j, /The project's review notes: \/s\/project\/verifier\.md\./)
  assert.match(j, /Your skill is skills\/review-judge\/SKILL\.md/)
  const bare = await go(nargs(), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] } }))
  assert.doesNotMatch(finds(bare)[0].prompt + bare.calls.find(c => /^judge:/.test(c.opts.label)).prompt, /review notes/)
})

test('two candidates on one line keep the higher band, with its fix and its run, so a Warning after a Nit is run', async () => {
  const stages = CFG(); stages.finder.group_lines = 50
  const r = await go(nargs({ stages, bundles: [bundle(1, ['pkg/a.go']), bundle(2, ['pkg/b.go'])] }), ans({
    'find#1': { candidates: [cand({ band: 'Nit', fix_kind: 'comment', file: 'docs/x.md' })], unfinished: [] },
    'find#2': { candidates: [proof(10, { file: 'docs/x.md', line: 10 })], unfinished: [] },
  }))
  assert.deepEqual(judges(r), ['judge:all:proven'], 'one run judge, rerunning the Warning\'s artifact')
  assert.match(r.calls.find(c => /^judge:/.test(c.opts.label)).prompt, /Finder's band: Warning\nThe finder ran it/)
})

test('a preset\'s budget_total stays a number, so the round has its ceiling', async () => {
  const r = await go(nargs({ preset: 'quick' }), ans())
  assert.ok(r.logs.some(l => /^budget: 500k output/.test(l)), r.logs.join('\n'))
})

test('round assemble runs with --evidence yes always and --combined yes on a combined round', async () => {
  const one = await go(nargs(), ans())
  assert.match(one.result.assemble, / --evidence yes$/)
  const both = await go(nargs({ combined: true }), ans())
  assert.match(both.result.assemble, / --evidence yes --combined yes$/)
})

test('a judge\'s other real bugs reach the result and its verdicts file', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] },
    'judge:all:proven': { verdicts: [], other_bugs: [{ file: 'pkg/z.go', line: 4, summary: 'a nil map write' }] } }))
  assert.deepEqual(r.result.other_bugs, [{ file: 'pkg/z.go', line: 4, summary: 'a nil map write', by: 'judge:all:proven' }])
  assert.match(r.calls.find(c => /^judge:/.test(c.opts.label)).prompt, /"other_bugs": \[each other real bug you met, \{file, line, summary\}\]/)
})

test('a judge\'s other real bug on a line no candidate holds is judged in one more wave, as a Warning of the reach angle', async () => {
  const bugs = [{ file: 'pkg/z.go', line: 4, summary: 'a nil map write' }, { file: 'pkg/a.go', line: 10, summary: 'already a candidate' }]
  const r = await go(nargs(), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] }, 'judge:*': (p, o) => ({ ...echo('CONFIRMED')(p, o), other_bugs: bugs }) }))
  const labels = judges(r)
  assert.deepEqual(labels, ['judge:all:proven', 'judge:all:scratch'], 'one more wave, and no third though its judge reports the same bugs')
  const second = r.calls.find(c => c.opts.label === 'judge:all:scratch').prompt
  assert.match(second, /Candidate #2: pkg\/z\.go:4 \[reach\]\nSummary: a nil map write/)
  assert.match(second, /Finder's band: Warning/)
  assert.match(second, /verdicts\/judge-other-1000-scratch\.json/, 'its verdict file never overwrites the first wave\'s')
  assert.doesNotMatch(second, /pkg\/a\.go:10/)
  assert.equal(r.result.candidates, 2)
})

test('the caps come from the preset and the runner applies them; on quick the finders return Criticals and Warnings alone and no read judge runs', async () => {
  const nits = { 'find#1': { candidates: [proof(50), ...Array.from({ length: 10 }, (_, i) => cand({ line: i + 1, band: 'Nit' }))], unfinished: [] } }
  const std = await go(nargs(), ans(nits))
  assert.ok(std.logs.some(l => /find:all:lines\+reach hit a cap: 11 returned, 4 kept/.test(l)), std.logs.join('\n'))
  assert.match(finds(std)[0].prompt, /every Critical and Warning goes to a judge, uncapped; at most 12 banded Missing test and at most 3 banded Nit or Suggestion/)
  const quick = await go(nargs({ preset: 'quick' }), ans(nits))
  assert.match(finds(quick)[0].prompt, /return Criticals and Warnings alone, each to a judge, uncapped; no Missing test, Suggestion or Nit/)
  assert.ok(quick.logs.some(l => /hit a cap: 11 returned, 1 kept/.test(l)), quick.logs.join('\n'))
  assert.deepEqual(judges(quick), ['judge:all:proven'], 'a quick round has no read judges')
})

test('no cap keeps a Critical or a Warning from its judge; Missing tests count against cap_high', async () => {
  const stages = CFG(); stages.finder.missing_test = true; stages.presets.standard.finder.cap_high = 2
  const r = await go(nargs({ stages }), ans({ 'find#1': { candidates: [
    ...Array.from({ length: 20 }, (_, i) => proof(i + 1)), ...Array.from({ length: 4 }, (_, i) => cand({ line: 100 + i, band: 'Missing test' }))], unfinished: [] } }))
  const judged = r.calls.filter(c => /^judge:/.test(c.opts.label)).map(c => c.prompt).join('\n')
  assert.equal((judged.match(/Finder's band: Warning/g) || []).length, 20)
  assert.equal((judged.match(/Finder's band: Missing test/g) || []).length, 2)
})

test('a judge call that throws runs once more, and one that throws twice ships its batch unrun', async () => {
  let n = 0
  const r = await go(nargs(), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] }, 'judge:*': () => { if (n++ === 0) throw new Error('overloaded'); return echo('CONFIRMED')('Candidate #1: pkg/a.go:10') } }))
  assert.equal(judges(r).length, 2)
  assert.equal(r.result.kept, 1)
  const dead = await go(nargs(), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] }, 'judge:*': () => { throw new Error('down') } }))
  assert.equal(judges(dead).length, 2)
  assert.ok(dead.logs.some(l => /failed twice, down; its candidates ship unrun/.test(l)), dead.logs.join('\n'))
  assert.equal(dead.result.candidates, 1, 'the candidate keeps an unrun row')
})

test('a judge is handed its batch\'s bundle diff and returns its evidence as fields, written to its file as the line assemble parses', async () => {
  const v = line => ({ index: line / 10, state: 'CONFIRMED', band: 'Warning', file: 'pkg/a.go', line, tldr: 't', details: 'd', how: 'unit test', where: 'head and merge base', head: 'FAIL; exit 1', base: 'FAIL', tried: '', repro_path: '', base_behaves_the_same: true })
  const r = await go(nargs(), ans({ 'find#1': { candidates: [proof(10), proof(20)], unfinished: [] }, 'judge:*': { verdicts: [v(10), v(20)] } }))
  assert.equal(r.result.confirmed, 2)
  const j = r.calls.find(c => /^judge:/.test(c.opts.label))
  assert.match(j.prompt, /The diff your batch's finder read, with its enclosing functions: \/s\/b1\.md\./)
  assert.deepEqual(j.opts.schema.properties.verdicts.items.properties.how.enum, ['read', 'grep', 'trace', 'witness', 'unit test', 'end-to-end'])
  assert.ok(j.opts.schema.properties.verdicts.items.required.includes('where'))
  assert.equal(j.opts.schema.properties.verdicts.items.properties.evidence, undefined)
  assert.match(j.prompt, /how: <how>; where: <where>; tried: <tried>; head: <head>; base: <base>; fix: <fix>/)
})

test('round assemble is never passed --pr, which it ignores', async () => {
  const r = await go(nargs({ own_pr: true, pr: 'o/r#1' }), ans())
  assert.doesNotMatch(r.result.assemble, /--pr/)
})

test('plan_only plans, packs and returns the finder table, launching no finder', async () => {
  const r = await go(nargs({ plan_only: true }), ans())
  assert.equal(r.result.plan_only, true)
  assert.equal(finds(r).length, 0)
  assert.equal(r.by('overview').length, 0)
  assert.deepEqual(r.result.finders.map(f => [f.label, f.kind]), [['find:all:lines+reach', 'code'], ['find:all:craft', 'code']])
  assert.deepEqual(r.result.judges, { batch_proven: 6, batch_scratch: 2, read_batch: 12, read_tools: 16 })
  assert.match(r.result.table, /^find:all:lines\+reach, code: 2 files, 40 changed lines of code; lines over bundle 1, reach over bundle 1\nfind:all:craft, code: 2 files, 40 changed lines of code; craft over bundle 1$/)
})

test('where setup named a sandbox, each finder and judge shell exports its round and its own scratch and finds review-sandbox; nothing otherwise', async () => {
  const env = 'export PATH=/s/bin:$PATH; export SANDBOX=/ws/scripts/sandbox-run.sh SANDBOX_BIN=/s/bin'
  const r = await go(nargs({ toolchain_env: env }), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] } }))
  assert.match(finds(r)[0].prompt, /REVIEW_ROUND_DIR=\/w\/reviews\/1-r\/1-abc1234 REVIEW_SCRATCH_ROOT=\/w\/s REVIEW_SCRATCH=\/w\/s\/sandbox-find-1 PATH="\$PATH:\/ws\/scripts"/)
  assert.match(finds(r)[0].prompt, /this round's directory read-only, and your own scratch/)
  assert.match(finds(r)[0].prompt, /An artifact goes into the round's tests\/ by your own copy, outside the sandbox/)
  assert.match(finds(r)[0].prompt, /review-sandbox <tree> -- <command>/)
  assert.match(r.calls.find(c => /^judge:/.test(c.opts.label)).prompt, /REVIEW_SCRATCH=\/w\/s\/sandbox-judge-1000-proven/)
  assert.doesNotMatch(r.by('planner')[0].prompt, /REVIEW_ROUND_DIR/, 'only a finder or a judge runs the author\'s code')
  const bare = await go(nargs(), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] } }))
  assert.doesNotMatch(finds(bare)[0].prompt, /review-sandbox|REVIEW_ROUND_DIR/)
})

test('a disclosure stops the round with its findings flagged', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand({ disclosure: true })], unfinished: [] } }))
  assert.equal(r.result.stopped, 'disclosure')
  assert.deepEqual(r.result.disclosure, [{ file: 'pkg/a.go', line: 10, by: 'find:all:lines+reach' }])
})

test('a bound left uncovered is an unfinished unit: its group\'s bound finder runs once more on it alone, then the round note names it', async () => {
  const r = await go(nargs({ preset: 'critical', topics: ['A holds', 'B holds'], topic_groups: [{ group: 'the guard', topics: ['A holds', 'B holds'] }] }), ans({
    'find#1': { candidates: [proof(10, { angle: 'topic1' })], unfinished: [] },
  }))
  const labels = finds(r).map(c => c.opts.label)
  assert.deepEqual(labels, ['find:bound-1:topic1+topic2', 'find:bound-1:topic2:unfinished'])
  assert.match(finds(r)[1].prompt, /Bound topic2: B holds/)
  assert.doesNotMatch(finds(r)[1].prompt, /Bound topic1/)
  assert.deepEqual(r.result.unfinished, ['bound topic2'])
  const dead = await go(nargs({ preset: 'critical', topics: ['A holds', 'B holds'], topic_groups: [{ group: 'the guard', topics: ['A holds', 'B holds'] }] }), ans({ 'find#1': null }))
  assert.match(finds(dead)[1].prompt, /You are the bound finder of group 1, the guard: you carry these 2 bounds/, 'a dead bound finder\'s bounds go back to their group')
})

test('a launch naming only args_file runs the round from the file, inline keys winning', async () => {
  const { execFileSync } = await import('node:child_process')
  const os = await import('node:os')
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'args-file-'))
  fs.writeFileSync(path.join(dir, 'args.json'), JSON.stringify(nargs({ notes: 'from the file', stages: undefined })))
  fs.writeFileSync(path.join(dir, 'stages.json'), JSON.stringify(CFG()))
  execFileSync('python3', [path.resolve(HERE, '..', 'args-script.py'), path.join(dir, 'args.js'), path.join(dir, 'args.json'), `stages=${path.join(dir, 'stages.json')}`])
  const r = await go({ args_file: path.join(dir, 'args.js'), notes: 'inline wins' }, ans())
  assert.ok(r.by('planner')[0], 'the round started from the file alone, on the config\'s stages')
  assert.match(finds(r)[0].prompt, /inline wins/)
  fs.rmSync(dir, { recursive: true })
})

test('a comment-fix Nit on a doc reaches a judge; on code it is dropped and logged by file:line', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [cand({ file: 'docs/x.md', line: 3, band: 'Nit', fix_kind: 'comment' }), cand({ file: 'pkg/a.go', line: 9, band: 'Nit', fix_kind: 'comment' })], unfinished: [] } }))
  const j = r.calls.filter(c => /^judge:/.test(c.opts.label)).map(c => c.prompt).join('\n')
  assert.match(j, /docs\/x\.md:3/)
  assert.doesNotMatch(j, /pkg\/a\.go:9/)
  assert.ok(r.logs.some(l => /dropped 1 SKIP-class candidate.*pkg\/a\.go:9/.test(l)))
})

test('a judge that finds the disk under the floor stops the round', async () => {
  const r = await go(nargs(), ans({ 'find#1': { candidates: [proof(10)], unfinished: [] }, 'judge:*': { verdicts: [{ index: 1, state: 'PLAUSIBLE', band: 'Warning', file: 'pkg/a.go', line: 10, tldr: 't', details: 'd', how: 'read', where: 'head only', tried: 'disk: 200 MB free', repro_path: '', base_behaves_the_same: false }] } }))
  assert.match(r.result.stopped, /disk under 1024 MB: disk: 200 MB free/)
})

test('an analyzer candidate reaches a judge beside the finders\'', async () => {
  const r = await go(nargs({ analyzer_candidates: [cand({ file: 'pkg/z.go', line: 7, angle: '', index: 9001 })] }), ans())
  assert.match(r.calls.filter(c => /^judge:/.test(c.opts.label)).map(c => c.prompt).join('\n'), /pkg\/z\.go:7 \[analyzer\]/)
})

test('a read judge runs on verifier.read_model where set, and what it leaves PLAUSIBLE is judged again on the judges\' own model', async () => {
  const stages = CFG(); stages.verifier.read_model = 'cheap'
  const r = await go(nargs({ stages }), ans({ 'find#1': { candidates: [cand({ band: 'Nit', line: 3 })], unfinished: [] }, 'judge:*': echo('PLAUSIBLE') }))
  const reads = r.calls.filter(c => /^judge:/.test(c.opts.label))
  assert.equal(reads[0].opts.model, 'cheap')
  assert.equal(reads[1].opts.label, 'judge:all:read:up')
  assert.equal(reads[1].opts.model, undefined)
})

test('a first critical round with no parent assembles in its own directory; one with a parent in critical-<n>/ inside it', async () => {
  const first = await go(nargs({ preset: 'critical', topics: ['the guard holds'] }), ans({ 'find#1': { candidates: [proof(10, { angle: 'topic1' })], unfinished: [] }, 'judge:*': echo('CONFIRMED') }))
  assert.match(first.result.assemble, /round assemble \/w\/reviews\/1-r\/1-abc1234 /)
  assert.equal(first.result.parent_round, undefined)
  assert.deepEqual(judges(first), ['judge:topic:proven'])
  const pass = await go(nargs({ preset: 'critical', topics: ['the guard holds'], critical_pass: 2, parent_round: '/w/reviews/1-r/1-abc1234' }), ans({ 'find#1': { candidates: [proof(10, { angle: 'topic1' })], unfinished: [] }, 'judge:*': echo('CONFIRMED') }))
  assert.match(pass.result.assemble, /round assemble \/w\/reviews\/1-r\/1-abc1234\/critical-2 /)
  assert.deepEqual([pass.result.parent_round, pass.result.critical_pass], ['/w/reviews/1-r/1-abc1234', 2])
})

test('a re-review round hands each finder the earlier fixes on its files, and each judge the earlier check on its line', async () => {
  const r = await go(nargs({
    bundles: [bundle(1, ['pkg/a.go']), bundle(2, ['pkg/c.go'])],
    // pkg/z.go is no file of this diff, so no finder is told of its fix.
    prior_applied: { 'pkg/a.go:10': [{ commit: 'abc1234', fixes: 'the zero TTL' }], 'pkg/z.go:5': [{ commit: 'fff0000', fixes: 'elsewhere' }] },
    prior_checks: { 'pkg/a.go:10': [{ round: '1-def5678', check: 'go test -run TestTTL ./pkg' }] },
  }), ans({ 'find#1': { candidates: [proof(10), cand({ file: 'pkg/c.go', line: 20, band: 'Nit', fix_kind: 'text' })], unfinished: [] }, 'judge:*': echo('CONFIRMED') }))
  assert.equal(finds(r).length, 2)
  for (const c of finds(r)) {
    assert.match(c.prompt, /already fixed these lines[\s\S]*pkg\/a\.go:10: abc1234/, c.opts.label)
    assert.doesNotMatch(c.prompt, /pkg\/z\.go:5/, c.opts.label)
  }
  const js = r.calls.filter(c => /^judge:/.test(c.opts.label))
  const at10 = js.filter(c => /Candidate #\d+: pkg\/a\.go:10 /.test(c.prompt))
  assert.ok(at10.length, js.map(c => c.opts.label).join(', '))
  for (const c of at10) assert.match(c.prompt, /An earlier round ran this on the same line[\s\S]*- 1-def5678: go test -run TestTTL \.\/pkg/)
  const rest = js.filter(c => !/pkg\/a\.go:10 /.test(c.prompt))
  assert.ok(rest.length, 'the read judge of pkg/c.go:20 runs apart')
  for (const c of rest) assert.doesNotMatch(c.prompt, /An earlier round ran this/, c.opts.label)
})

test('a read judge follows the area: a Nit on a hot file is read on the judges\' own model, a Nit on a cold file on read_model, never in one batch', async () => {
  const stages = CFG(); stages.verifier.read_model = 'cheap'
  const r = await go(nargs({ stages, risk: { hot: ['pkg/a.go'], warm: [], cold: ['pkg/c.go'] }, bundles: [bundle(1, ['pkg/a.go']), bundle(2, ['pkg/c.go'], ['lines', 'reach'], { added: 2000 })] }),
    ans({ 'find#1': { candidates: [cand({ band: 'Nit', line: 3 })], unfinished: [] }, 'find#2': { candidates: [cand({ file: 'pkg/c.go', band: 'Nit', line: 4 })], unfinished: [] }, 'judge:*': echo('CONFIRMED') }))
  const reads = r.calls.filter(c => /^judge:.*:read/.test(c.opts.label))
  assert.equal(reads.length, 2, reads.map(c => c.opts.label).join(', '))
  const on = file => reads.filter(c => c.prompt.includes(`${file}:`))
  assert.deepEqual(on('pkg/a.go').map(c => c.opts.model), [undefined], 'the hot file\'s Nit on the judges\' own model')
  assert.deepEqual(on('pkg/c.go').map(c => c.opts.model), ['cheap'], 'the cold file\'s Nit on read_model')
})

test('a shallow first-wave finder\'s units go once more to another finder in the second wave, and shallow twice is thin', async () => {
  const empty = { candidates: [], unfinished: [] }
  const r = await go(nargs(), ans({ 'find#1': empty, 'find#3:unfinished': empty }))
  const second = r.calls.filter(c => /:unfinished$/.test(c.opts.label))
  assert.deepEqual(second.map(c => c.opts.label), ['find:all:lines+reach:unfinished'], r.logs.join('\n'))
  assert.ok(r.logs.some(l => /find:all:lines\+reach came back shallow/.test(l)))
  assert.ok(r.calls.findIndex(c => /^judge:/.test(c.opts.label)) === -1 || r.calls.findIndex(c => /^judge:/.test(c.opts.label)) > r.calls.indexOf(second[0]))
  assert.deepEqual(r.result.thin, [
    { section: 'none', unit: 'lines', files: ['pkg/a.go', 'pkg/b.go'], why: 'shallow twice: no candidate, no settled row, nothing unfinished' },
    { section: 'none', unit: 'reach', files: ['pkg/a.go', 'pkg/b.go'], why: 'shallow twice: no candidate, no settled row, nothing unfinished' }])
  const once = await go(nargs(), ans({ 'find#1': empty }))
  assert.equal(once.result.thin, undefined, 'a shallow finder whose rerun settles something leaves nothing thin')
})

test('the return names thin cells: a unit still unfinished after the second wave and a lead it did not take', async () => {
  const b = [bundle(1, ['pkg/conn/a.go', 'pkg/conn/b.go'], ['lines', 'reach'])]
  const left = { candidates: [], dropped: [SETTLED], unfinished: [{ angle: 'lines', files: ['pkg/conn/a.go'], why: 'the budget ran out' }] }
  const r = await go(nargs({ bundles: b, sections: SECTIONS_CONN }), ans({
    'find#1': { ...left, leads: [{ file: 'pkg/other.go', line: 9, question: 'Does the dialer retry forever?' }] },
    'planner:wave2': { questions: [], units: [{ angle: 'lines', files: ['pkg/conn/a.go'], why: 'the budget ran out' }] },
    'find#3:unfinished': left }))
  assert.deepEqual(r.result.thin, [
    { section: 'P2P transport', unit: 'lines', files: ['pkg/conn/a.go'], why: 'the budget ran out' },
    { section: 'none', unit: 'Does the dialer retry forever?', files: ['pkg/other.go'], why: 'a lead the second wave did not take' }], r.logs.join('\n'))
})
