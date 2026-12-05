export const meta = {
  name: 'review-pipeline',
  description: 'One review round for skills/review.md: a planner agent, finders packed by work on skills/review-finder, one wave the planner plans over what they left unfinished and the leads they returned, judges on skills/review-judge batched by the proof each must build; it returns the round assemble command, and the master writes the draft',
  whenToUse: 'A review round the master skills/review.md runs.',
  phases: [
    { title: 'Planner', detail: 'one agent reads the blanked diff with the risk table and the material and writes planner.md and planner.json: the bounds the diff adds or changes, each with its three questions, the files read together, the parts where the change splits into clearly unrelated ones, and whether it bears a design; none on quick or critical' },
    { title: 'Find', detail: 'finders on skills/review-finder/SKILL.md: by default the whole diff one part, its tests riding with their code, each part read by a defects finder and, where it changes code, a craft and design finder, one on quick; the catalog lines of the touched sections to the defects finder; the bounds of each part, and the attack questions of a security fix, to one bound finder of that part, each bound covered by a run of its own; the design angle to the craft finder where the planner flags the change design-bearing; claims only where the user names it, page in its own' },
    { title: 'Unfinished', detail: 'where the finders left units unfinished or returned leads, the planner plans one more wave from them, the plan and the candidates; what is still left goes on the result for the round note' },
    { title: 'Verify', detail: 'judges on skills/review-judge/SKILL.md: a finder\'s kept artifact rerun by verifier.batch_proven, a proof built from scratch by verifier.batch_scratch, a read by verifier.read_batch; then one wave over the other bugs they report' },
  ],
}

// The runner of skills/review.md: a planner stage, finders and judges on the folder skills review-finder and
// review-judge, the finders following the work rather than a count and the judges batching by the proof they must
// build. Past the judges it returns the round assemble command, and the master runs it and writes the draft and the
// overview itself.
//
// args, as ./scripts/review-setup.sh writes them to args.json:
//   target, repo, sha, base_sha, head_worktree, base_worktree, round_dir, scratch   the round, required
//   toolchain_env   the line every finder's and judge's shell opens on: PATH, GNOROOT, SANDBOX= for a Go head
//   material, bundles, file_lines, file_kinds, risk, risk_file, risk_json   the measured diff, material.claim_files
//                   among it, its bundles, each file's lines and kind from the risk table, and its risk tiers
//   file_length     each changed file's length in lines at the head
//   diff_file, diff_file_blank, head_nocomments   the diff, its comment-blanked twin and the blanked head copy
//   catalog, blind, threads, private, notes, prebuilt, model, preset, own_pr, blob_url, claims_title, pr_head
//   sections        round sections over the catalog: the touched sections, their files and lines, and the unmapped files
//   security_fix    true where the master reads the description as a security fix: the planner may add attack questions
//   topics, topic_groups, parent_round, critical_pass   a critical pass's bounds and the round it closes
//   prior_checks, prior_applied   what earlier rounds ran on these lines and closed, never their verdicts
//   cross_groups    a cross-family pass's groups, the closed round's cross_family.groups, set by cross-family-pass.py: each
//                   {group, angles, files, diff_file, diff_file_blank}, rerun as code finders on another model family
//   analyzer_candidates   the project's analyzers' new findings, numbered from 9001, judged like a finder's
//   test_candidates   ./scripts/test-check's candidates over a Go change's own tests, numbered from 8001, judged alike
//   free_mb, disk_retry, budget_total, verifier_tools, rules_dir, skills
//   stages          scripts/workflows/review-pipeline.json, the models.json review_<stage> tasks laid over it
//   planner        what an earlier run's planner stage returned, {bounds, read_together, parts, design}, passed back on the relaunch
//                   after the orchestrator's first stop as planner=<round dir>/planner.json, so no second planner runs
//   plan_only       true: plan, pack the finders, return the plan with its table and stop, launching no finder: the
//                   orchestrator's first stop, step 6 of The round in skills/review.md
//   description_file the pull request's description and its linked issue, written by the master: the judges and the
//                   claims finder read it, and no other finder is told it exists
//   author_points   the points the description tabulates as weighed, each with the author's answer: claims units
//   combined        true on a pull request combining several reviewed apart, a backport or a release branch: round
//                   assemble then ships every band below Warning SKIP; false where absent
//   project_rules   {finder, verifier}: the project's own review notes for each, cut by setup from its --delta file and
//                   never from the corpus, handed beside the folder skill
//   review_sandbox  the path of scripts/review-sandbox, where toolchain_env names no SANDBOX= to find it beside
if (args && args.args_file && typeof workflow !== 'function') throw new Error('args.args_file needs the Workflow tool\'s workflow(); run-local.mjs takes args.json itself')
const A = args && args.args_file ? { ...(await workflow({ scriptPath: args.args_file })), ...args } : args
// args.topic_groups, normalized once as setup writes them: an empty group dropped, and args.topics every ungrouped topic
// then every grouped one in group order, so a grouped topic's key, taken by its position from the tail, names its text.
if (A && Array.isArray(A.topic_groups)) {
  A.topic_groups = A.topic_groups.filter(g => g && (g.topics || []).length)
  const loose = [...(A.topics || [])]
  for (const g of A.topic_groups) for (const t of g.topics) { const i = loose.indexOf(t); if (i >= 0) loose.splice(i, 1) }
  A.topics = [...loose, ...A.topic_groups.flatMap(g => g.topics)]
}
// The critical pass, and a cross-family pass, close a round rather than writing one: the record goes to critical-<n>/
// inside the round closed, and the master folds the result into that round's claims.md and draft, per
// review/critical-pass.md; the result names both directories.
const PARENT_ROUND = ((A.preset === 'critical' && A.topics && A.topics.length) || Array.isArray(A.cross_groups)) && A.parent_round ? A.parent_round : null
if (PARENT_ROUND) A.round_dir = `${PARENT_ROUND}/critical-${A.critical_pass || 1}`
const need = ['target', 'repo', 'sha', 'base_sha', 'head_worktree', 'base_worktree', 'round_dir', 'scratch']
for (const k of need) if (!A || A[k] === undefined) throw new Error(`args.${k} missing`)
// A finder and a judge read their folder skill whole, never a cut of it: the skill names the side files of its own
// folder each reads when its work needs them, per Invariant 13. The planner reads the sections of
// skills/review.md its entry in the config names, cut to one file by setup under args.rules_dir.
const FOLDER = { finder: 'skills/review-finder/SKILL.md', verifier: 'skills/review-judge/SKILL.md' }
const skillsFor = stage => FOLDER[stage] ? [FOLDER[stage]] : A.rules_dir ? [`${A.rules_dir}/rules-${stage}.md`] : (A.skills && A.skills[stage]) || ((A.stages || {})[stage] || {}).skills || []
const env = A.toolchain_env || 'export PATH=$HOME/bin:$PATH'
const FILE = name => String(name).replace(/[^A-Za-z0-9._-]+/g, '-')
const SAVE = (dir, name, what) => `Before returning, write ${what || 'the same object you return'}, as JSON, to ${A.round_dir}/${dir}/${FILE(name)}.json, creating the directory if needed: the round's record is on disk and ./scripts/round assemble reads it.`
// A preset, args.preset, lays its entry under args.stages.presets over each stage's: the caps, the batches, the calls,
// the angles. No agent counts any of them: the runner applies each, per Presets in skills/review.md.
if (A.preset && A.stages && A.stages.presets && A.stages.presets[A.preset]) {
  // A stage's entry merges over the stage; a scalar beside the stages, budget_total, stays a scalar. An angle the master
  // added to the finder stage at launch, +claims, joins the preset's list rather than giving way to it.
  const added = (A.stages.finder && A.stages.finder.angles) || []
  for (const [k, v] of Object.entries(A.stages.presets[A.preset])) A.stages[k] = v && typeof v === 'object' && !Array.isArray(v) ? { ...(A.stages[k] || {}), ...v } : v
  if (added.length && A.stages.finder && Array.isArray(A.stages.finder.angles)) A.stages.finder.angles = [...new Set([...A.stages.finder.angles, ...added])]
}
const DEFAULT_EFFORT = { planner: 'high', finder: 'xhigh', verifier: 'high' }
const stageOpts = stage => {
  const s = (A.stages && A.stages[stage]) || {}
  return { model: s.model || undefined, effort: s.effort || DEFAULT_EFFORT[stage] }
}
const RUNS_ON = stage => ((A.stages || {})[stage] || {}).model || A.model || 'the session model'
const SKIP = s => !!(((A.stages || {})[s] || {}).skip)
const FCFG = (A.stages && A.stages.finder) || {}
const VCFG = (A.stages && A.stages.verifier) || {}

// The caps, by band: every Critical and Warning reaches a judge, uncapped; Missing test up to finder.cap_high, Nit and
// Suggestion up to finder.cap, so a Nit never takes a slot above it; finder.small_per_round shares the round's Nit and
// Suggestion slots across its finders.
// A cap of 0 is the preset's: quick's finders return Criticals and Warnings alone.
const CAP = FCFG.cap ?? 6
const CAP_HIGH = FCFG.cap_high ?? 12
const SERIOUS = new Set(['Critical', 'Warning'])
let FINDER_COUNT = 1
const capSmall = () => FCFG.small_per_round ? Math.min(CAP, Math.max(1, Math.floor(FCFG.small_per_round / Math.max(1, FINDER_COUNT)))) : CAP
// No band below Warning kept: a Missing test is dropped where finder.missing_test is off or cap_high is 0.
const CRIT_ONLY = () => capSmall() === 0 && (!FCFG.missing_test || CAP_HIGH === 0)
const isDoc = f => /\.(md|mdx|rst|adoc|txt)$/i.test(f) || /(^|\/)(docs|adr|documentation)\//i.test(f)
// finder.skip_classes off: a Nit or Suggestion whose fix_kind is comment or none on code would ship SKIP and is dropped
// here before a judge reads it; on a doc the text is what ships, so it is judged.
const skipClass = c => !FCFG.skip_classes && !isDoc(c.file || '') && (c.band === 'Nit' || c.band === 'Suggestion') && (c.fix_kind === 'comment' || c.fix_kind === 'none')
// A disclosure is never capped away: it stops the round's draft, per Disclosures and older defects.
const capped = cs => { let h = 0, l = 0; return cs.filter(c => c.disclosure === true || SERIOUS.has(c.band) || ((c.band !== 'Missing test' || FCFG.missing_test) && !skipClass(c) && (c.band === 'Missing test' ? h++ < CAP_HIGH : l++ < capSmall()))) }

// The token ceiling: past finder.share no finder launches, and past the floor no judge but a
// Critical's or a Warning's.
const FLOOR = (A.stages && A.stages.budget_floor) || 150000
const HAS_BUDGET = typeof budget !== 'undefined' && !!budget
const TOTAL = (HAS_BUDGET && budget.total) || (A.budget_total > 0 ? A.budget_total : null) || ((A.stages || {}).budget_total > 0 ? A.stages.budget_total : null)
const spentNow = () => HAS_BUDGET ? budget.spent() : 0
const SPENT0 = spentNow()
const remaining = () => TOTAL ? Math.max(0, TOTAL - (spentNow() - SPENT0)) : Infinity
const atFloor = () => !!TOTAL && remaining() < FLOOR
const FSHARE = Math.min(0.9, Math.max(0.05, Number(FCFG.share) || 0.35))
const RESERVE = TOTAL ? Math.max(FLOOR, TOTAL - Math.round(FSHARE * TOTAL)) : FLOOR
const atReserve = () => !!TOTAL && remaining() < RESERVE
const unrun = (c, why = 'the round reached its token target before this candidate') => ({ state: 'PLAUSIBLE', band: c.band, file: c.file, line: c.line, tldr: c.summary, details: c.failure_scenario || '', repro_path: '', base_behaves_the_same: false,
  evidence: `not run: ${why}; the check still to run: ${c.verify_by || 'the cited lines'}`, angle: c.angle, index: c.index, finder_summary: c.summary, unrun: true })

const BLIND = A.blind === true || A.blind === 'true'
const blind = BLIND
  ? 'BLIND ROUND: never read PR comments, review threads or reviews (no issues/<n>/comments, pulls/<n>/comments, pulls/<n>/reviews, no --comments). Never read a round directory under projects/<repo>/reviews or any reviews/ tree, the PR dump under .worktrees/*-pr/, or git log, git show or git blame beyond the head and merge-base commits named above: each carries the findings and the fixes a blind round is measured against. The PR body, its files and its diff are allowed.'
  : (A.threads || 'The PR body and every comment and review thread are in scope.')
// What a finder reads of the author's words: nothing, on every target, the user's own included, per Launch in
// skills/review.md. The claims finder alone reads the description, and each finder its own copy of the code.
const NO_WORDS = 'You get no pull request description, commit message, issue, thread or author claim, and you read none: no gh pr view, no gh api on the pull request or its issues, no git log, no git show of a commit, no git blame, and no round directory under any reviews/ tree. You judge what the code means, never what its author says it does.'
// The project's own review notes, args.project_rules, a line of a finder's or a judge's handed list where setup wrote one.
const NOTES = stage => (A.project_rules || {})[stage] ? `- The project's review notes: ${A.project_rules[stage]}. Where they and your skill differ on how to run the project's tests, the notes win.` : ''
const PR_N = (String(A.target).match(/#(\d+)/) || [])[1]
const DESCRIPTION = A.description_file
  ? `The pull request's description and its linked issue are at ${A.description_file}.`
  : PR_N ? `Read the pull request's description and the issue it links: gh pr view ${PR_N} -R ${A.repo} --json body,closingIssuesReferences, then gh issue view on each issue it names.` : 'The target has no pull request description: the problem is what the diff fixes.'
const priv = A.private ? 'The repository is private: no blob links anywhere, paths are worktree-relative.' : ''

// review-sandbox, per Steps in skills/review-judge/SKILL.md: where setup named a sandbox, a Go head's today, each finder and
// judge runs the author's code through scripts/review-sandbox, which shows that code its tree, the round's directory and
// the agent's own scratch and nothing else of the workspace. The runner reads no filesystem, so it finds the script
// beside the sandbox-run.sh toolchain_env names, puts that directory at the end of PATH, where it shadows nothing,
// and exports the two directories the script mounts.
const SANDBOX_AT = (String(A.toolchain_env || '').match(/\bSANDBOX=['"]?([^'"\s;]+)\/sandbox-run\.sh/) || [])[1]
const SCRIPTS = A.review_sandbox ? String(A.review_sandbox).replace(/\/[^/]+$/, '') : SANDBOX_AT
const SANDBOXED = !!SCRIPTS && (!!SANDBOX_AT || !!A.review_sandbox)
const PRELUDE = (stage, who) => SANDBOXED && FOLDER[stage] ? `${env}; export REVIEW_ROUND_DIR=${A.round_dir} REVIEW_SCRATCH_ROOT=${A.scratch} REVIEW_SCRATCH=${A.scratch}/sandbox-${FILE(who)} PATH="$PATH:${SCRIPTS}"` : env
const SANDBOX = SANDBOXED ? ' Every test, and every tool built from the head, the merge base or a scratch copy of either, runs code the author wrote: run each as review-sandbox <tree> -- <command>; a go build stays outside, since it runs nothing and a build inside keeps no output. It shows the command that tree, the pinned toolchains, the executables in the round\'s bin directory, GNOROOT, the module cache, this round\'s directory read-only, and your own scratch, $REVIEW_SCRATCH, writable; no other round\'s directory, no home, no network and no token. An artifact goes into the round\'s tests/ by your own copy, outside the sandbox. What the command writes in the tree is gone when it ends, so make every edit to the tree outside it, a mutation and a copy of an artifact into your scratch worktree included, and run git outside it too. A module it lacks fails on GOPROXY=off: run GOPROXY=https://proxy.golang.org go mod download in the tree outside the sandbox, which runs none of the module, then retry.' : ''
const BUILD = (A.prebuilt ? `${A.prebuilt} on PATH is built from the head worktree: run it and never rebuild it: no go build, make or go run, since a named test compiles what it needs.` : "Build the project's own tool from that tree, never an installed binary.") + SANDBOX

const BUDGET = (stage, tools) => {
  const n = tools || (stage === 'verifier' && A.verifier_tools) || ((A.stages || {})[stage] || {}).tools
  if (!n) return ''
  const tail = stage === 'verifier' ? 'PLAUSIBLE with the check still to run when nothing decided it. Run one package or one fixture at a time, and read the baseline logs the notes name before re-running a suite.'
    : stage === 'finder' ? 'the candidates ranked so far, and every unit you did not finish under unfinished.' : 'the artifact as it stands, naming in the return what is unwritten.'
  return `Budget: ${n} tool calls, then stop and return what you have, ${tail}`
}
// The part of every prompt no stage differs on. words is what the stage reads of the author's: the blind line, the
// threads line, or a finder's NO_WORDS.
const common = (stage, { tools, who = stage, words = blind } = {}) => `Target ${A.target} in ${A.repo}, head ${A.sha}, merge base ${A.base_sha}. The user's message may name other targets, each reviewed by its own round in parallel: this agent serves ${A.target} alone and never stops over the others.
Never switch branches in a shared worktree, never gh pr checkout; a worktree of your own goes where your instructions name it.
Every shell starts with: ${PRELUDE(stage, who)}
Never type a cd in front of a command, or put text you compose into a file from a Bash command line through inline python, node or perl, sed -i, or a heredoc or echo, since such a line stops the run until the user approves it. Write that text with the Write or Edit tool, and run a command in a directory with git -C, go -C, make -C or env -C <dir>. Everything else stays as it was: git, cp, ./scripts/ tools, a command's own output redirected to a file, and a script file run as bash <file>, whatever it holds.
${words}
${priv}
${FOLDER[stage] ? `Your skill is ${FOLDER[stage]}: read it whole before anything else, and each side file of its folder when it sends you there. Read nothing else from the rule corpus.` : `Rules to read before anything else${A.rules_dir ? ', whole, the sections this stage needs and nothing else' : ', in order, each whole, or the named section only where a path carries #Heading'}: ${skillsFor(stage).join(', ')}. Read nothing else from the rule corpus.`}
${A.notes || ''}
Issue every independent read in one message: a turn carrying one grep re-reads your whole context for the next one, so batch the greps, the file reads and the listings that do not depend on each other. Reads of at most 500 lines and searches of at most 100 hits: a wide read costs every later turn.
${BUDGET(stage, tools)}`

// The measured material, args.material from ./scripts/review-plan.py --diff: an angle with nothing to work on stays off.
const M = A.material
const SIZE = M ? (M.added_lines || 0) + (M.deleted_lines || 0) : 0
// The tests angle is gone: ./scripts/test-check runs a Go change's own tests in setup, its candidates judged like an
// analyzer's. design is dealt by the packing, never by a bundle: to one code finder where the planner flags the change
// design-bearing.
const ALL_ANGLES = ['lines', 'reach', 'removed', 'catalog', 'rollout', 'page', 'claims', 'craft', 'design']
// The catalog's sections this diff touches, args.sections from round sections: {sections: [{name, files, lines}],
// unmapped: [file]}, each line one thing that breaks there. The catalog angle checks the diff against them, and runs
// only where the diff touches a section.
const SECTIONS = (A.sections && Array.isArray(A.sections.sections) ? A.sections.sections : []).filter(s => s && (s.lines || []).length)
const sectionName = s => s.section || s.name || s.title || 'a section'
const HAS = a => !M ? (a !== 'catalog' || !!A.catalog) : ({ claims: (M.prose_lines || 0) > 0 || (M.doc_files || 0) > 0, removed: M.deleted_lines > 0, rollout: (M.rollout_files || 0) > 0, page: (M.page_files || 0) > 0, catalog: !!A.catalog, craft: (M.added_lines || 0) > 0 }[a] ?? true)
// finder.angles, the preset's list: the angles a round may run, the user's named one added by the master.
const ALLOWED = a => !FCFG.angles || FCFG.angles.includes(a)

// The bundles: what round dispatch wrote to args.bundles, else the whole diff as one.
const WHOLE = { id: 1, name: 'the whole diff', files: Object.keys(A.file_lines || {}), added: SIZE, deleted: 0, tier: '', diff_file: A.diff_file, diff_file_blank: A.diff_file_blank }
const CUT = Array.isArray(A.bundles) && A.bundles.length ? A.bundles : [WHOLE]
const TIER_RANK = { hot: 0, warm: 1, '': 2, cold: 3 }
const tierOf = f => ['hot', 'warm', 'cold'].find(t => ((A.risk || {})[t] || []).includes(f)) || ''

// The topics: a grouped one is a bound of a security fix, attacked with a run by the bound finder of its group; an
// ungrouped one is the user's place to read, from plan review, a finder of its own.
const TOPIC = (t, key) => `Bound ${key}: ${t} The fix claims it holds; build the input that breaks it rather than reading the code and agreeing. Take the extremes of every input the fix reads, the type's maximum and minimum, zero, empty, one past each limit, against the deployed or configured limit the guard compares with, through every path into the guarded value: each caller, decoder and entry point that reaches it, the ones that skip the guard first. Build that input and run it in your own scratch worktree, whatever band you expect. Where the bound breaks, return a candidate with angle ${key}, run true, whatever its band, whose evidence is the run's command and its output, quoted. List each bound that held under dropped with angle ${key}, anchored on the guard's file and line, its settled_by the command you ran and its output the line that run printed, quoted; a row settled by a read leaves output empty and covers nothing, so the bound runs again.`
const USER_TOPIC = t => `The user's topic: ${t} Read what it names in the diff and around it, and return what breaks it as candidates with the check that settles each; what holds yields nothing.`
const GROUPS = A.topic_groups || []
const TOPIC_KEYS = (A.topics || []).map((t, i) => ({ key: `topic${i + 1}`, topic: t }))
let NEXT_TAIL = (A.topics || []).length - GROUPS.reduce((n, g) => n + g.topics.length, 0)
const BOUND_JOBS = GROUPS.map((g, k) => ({
  group: g.group || `group ${k + 1}`, k,
  topics: g.topics.map((t, j) => { const i = NEXT_TAIL++; const tk = TOPIC_KEYS[i]; if (tk) tk.taken = true; return { key: tk ? tk.key : `group${k + 1}-topic${j + 1}`, topic: t } }),
}))
const LOOSE_TOPICS = TOPIC_KEYS.filter(t => !t.taken)
const angleKeys = c => String((c && c.angle) || '').split(/\s*\+\s*/)
// A grouped bound is covered when one of its candidates carrying the bound's key was run with its evidence quoted, or
// one of its dropped rows quotes its run's output. An uncovered bound is an unfinished unit like any other.
const uncovered = (topics, cands, rows) => topics.filter(b => !cands.some(c => angleKeys(c).includes(b.key) && c.run === true && String(c.evidence || '').trim()) &&
  !rows.some(d => angleKeys(d).includes(b.key) && String(d.settled_by || '').trim() && String(d.output || '').trim()))

// The planner, per Planner in skills/review.md: on standard and deep, one thin agent before any finder. It lists the
// bounds the diff adds or changes, each with the three fixed bound questions filled in for it, plus the files read
// together, the parts and the design flag, and decides nothing else; the catalog's lines of the touched sections,
// args.sections from round sections, are context, checked by the catalog angle. Free-form attack questions only on
// a security fix, args.security_fix, which the master sets from the description. quick and critical set planner.skip:
// there the measured diff and the risk table, or the bounds, set the work alone. args.planner, an earlier run's answer,
// runs none.
const SECURITY_FIX = A.security_fix === true
const QUESTION = { question: { type: 'string', description: 'the one question a finder walks to its end, in the reader\'s words' },
  proves: { type: 'string', description: 'what would prove the defect the question asks about: the input, the run or the line that shows it' },
  disproves: { type: 'string', description: 'what would disprove it: the guard, the caller or the run that rules it out' },
  files: { type: 'array', items: { type: 'string' }, description: 'the files the question starts from, a starting set and never a limit, outside the diff where it leads' } }
// The three fixed bound questions, generic; the planner fills each in for its bound.
// The ways past findings showed a limit failing: the bound finder asks each of every bound the planner lists, and works
// out the specifics from the code itself, so the planner's guesses frame no finder.
const BOUND_QUESTIONS = {
  paths: 'which other paths reach the same resource, and does each pass through this bound?',
  before: 'what work runs before or without the charge or deadline on each path?',
  accepted: 'what hostile input is accepted while the connection or call is kept, rather than refused or dropped?',
  refused: 'what does it refuse that honest callers send in normal use?',
}
const PLANNER = { type: 'object', properties: {
  bounds: { type: 'array', items: { type: 'object', properties: {
    file: { type: 'string' }, line: { type: 'integer' },
    what: { type: 'string', description: 'the bound the diff adds: a cap, a gas charge, a deadline, a size check, a permission check' },
    critical: { type: 'boolean', description: 'the bound sits on a critical path, funds, consensus, authentication, cryptography or data loss: its files read first, its part to the cross-family pass' },
    files: { type: 'array', items: { type: 'string' }, description: 'the files the bound guards or is reached from, outside the diff too' } },
    required: ['file', 'what', 'critical', 'files'] } },
  ...(SECURITY_FIX ? { attacks: { type: 'array', description: 'a security fix alone: free-form attack questions beyond the bounds', items: { type: 'object', properties: {
    file: { type: 'string' }, line: { type: 'integer' }, critical: { type: 'boolean' }, ...QUESTION }, required: ['file', 'critical', 'question', 'proves', 'disproves', 'files'] } } } : {}),
  read_together: { type: 'array', items: { type: 'array', items: { type: 'string' } }, description: 'groups of changed files a finder reads together, paths as the risk table lists them; empty where the bundles below already read right' },
  parts: { type: 'array', items: { type: 'array', items: { type: 'string' } }, description: 'the change split into parts only where they are clearly unrelated, each its changed files; empty for one part, the default' },
  design: { type: 'boolean', description: 'the change bears a design: a new feature, an API or format change, a new module, a refactor' },
}, required: ['bounds', 'read_together', 'parts', 'design', ...(SECURITY_FIX ? ['attacks'] : [])] }
const cutList = CUT.map(b => `- bundle ${b.id}, ${(b.added || 0) + (b.deleted || 0)} changed lines: ${(b.files || []).join(', ')}`).join('\n')
// The changed code ranges ./scripts/test-check found no test of the diff running, args.test_candidates on code files:
// where a bound sits on one, nothing checks it.
const uncoveredList = (A.test_candidates || []).filter(c => c && c.file && (A.file_kinds || {})[c.file] !== 'test' && c.summary).map(c => `- ${c.summary}`).join('\n')
const sectionList = SECTIONS.map(s => `- ${sectionName(s)}, ${(s.files || []).join(', ')}:\n${(s.lines || []).map(l => `  - ${l}`).join('\n')}`).join('\n')
let SC = A.planner && typeof A.planner === 'object' ? A.planner : null
const TOPICAL = (A.topics || []).length > 0
const CAN_PLAN = !SKIP('planner') && !TOPICAL && !!A.material
if (!SC && CAN_PLAN) {
  phase('Planner')
  SC = await agent(`${common('planner', { words: NO_WORDS })}
You are the planner agent of this round: before any finder runs, point at where to attack and decide nothing else: no verdict, no band. Read the diff with its comment lines blanked at ${A.diff_file_blank || A.diff_file}, the code in ${A.head_nocomments || A.head_worktree}, a copy of the head with every comment line blanked and line numbers unchanged, and the risk table at ${A.risk_file || 'none'}. Run nothing that writes but the two files below.
What the project's catalog says breaks in the sections this diff touches, which the catalog angle checks; context for you, never a question to restate:
${sectionList || '- none: the catalog has no section this diff touches, or there is no catalog'}
${uncoveredList ? `The changed code no test of this diff runs, measured in setup; a bound on one of these lines is untested, so it comes first:\n${uncoveredList}\n` : ''}
- bounds: every bound the diff adds or changes, a cap, a gas charge, a deadline, a size check or a permission check, each with its file and line, what it guards, and the files it guards or is reached from, outside the diff too; critical where it sits on a path touching funds, consensus, authentication, cryptography or data loss. Where it is, never how it breaks: no question and no guess, since the bound finder asks each the ways a limit fails and works them out from the code.
${SECURITY_FIX ? '- attacks: this is a security fix, so also the free-form attack questions the fix must survive, each with what would prove it, what would disprove it and the files it starts from.\n' : ''}- read_together: the changed files a finder must read together, a test with the code it tests, a caller with the callee whose contract the diff changes, one package or module, never a line count. Round dispatch cut these bundles, which stand where you name nothing:
${cutList}
- parts: the whole change is one part, read by the same code finders; split it only where two sets of files are clearly unrelated, sharing no caller, type, state or format, each part its changed files. When in doubt, one part.
- design: true where the change bears a design, a new feature, an API or format change, a new module or a refactor, so one code finder also weighs the design against the description.
Write ${A.round_dir}/planner.md, the bounds with their questions, one line each in the reader's words, then the files read together and the parts; and write the object you return, as JSON, to ${A.round_dir}/planner.json, which a relaunch passes back so no second planner runs.`, { label: 'planner', phase: 'Planner', schema: PLANNER, ...stageOpts('planner') }).catch(() => null)
  if (!SC) log('planner: the agent died; the catalog\'s sections and the bundles round dispatch cut set the work alone')
}
// The planner's questions: each bound the diff adds with its three, and on a security fix each attack question. No item
// without a question.
const BOUNDS = ((SC && Array.isArray(SC.bounds)) ? SC.bounds : []).filter(b => b && b.file && String(b.what || '').trim()).map(b => ({ ...b, bound: true }))
const ATTACKS = SECURITY_FIX && SC && Array.isArray(SC.attacks) ? SC.attacks.filter(a => a && a.file && String(a.question || '').trim()) : []
// A planner line past the end of a changed file is one it never read: the line is dropped, the file kept, and the
// finder finds the bound itself.
const anchored = h => {
  const n = (A.file_length || {})[h.file]
  if (!h.line || !n || Number(h.line) <= n) return h
  log(`planner: ${h.file}:${h.line} is past the file's ${n} lines, so the finder locates that bound itself`)
  const { line, ...rest } = h
  return rest
}
const SPOTS = [...BOUNDS, ...ATTACKS].map(anchored).map((h, i) => ({ ...h, k: i + 1 }))
const CRIT = new Set(SPOTS.filter(h => h.critical).map(h => h.file))
// Risk order: a file on a critical bound first, then hot, warm, cold, so a finder whose budget runs out leaves a cold file unread.
const byRisk = files => files.slice().sort((x, y) => (CRIT.has(y) - CRIT.has(x)) || (TIER_RANK[tierOf(x)] ?? 2) - (TIER_RANK[tierOf(y)] ?? 2))

// The bundles reshaped by the files planner.md names as read together: each group a bundle of its own, its files taken
// out of the bundles dispatch put them in, reading those bundles' diffs; a file it leaves out keeps its bundle.
function reshape(cut, groups) {
  if (!groups || !groups.length) return cut
  const home = new Map(cut.flatMap(b => (b.files || []).map(f => [f, b])))
  const lines = f => { const n = (A.file_lines || {})[f]; if (Number.isFinite(n)) return n; const b = home.get(f); return Math.ceil(((b.added || 0) + (b.deleted || 0)) / Math.max(1, b.files.length)) }
  const taken = new Set(), sets = []
  for (const g of groups) {
    const files = [...new Set(g || [])].filter(f => home.has(f) && !taken.has(f))
    files.forEach(f => taken.add(f))
    if (files.length) sets.push({ files })
  }
  for (const b of cut) { const rest = (b.files || []).filter(f => !taken.has(f)); if (rest.length) sets.push({ files: rest, kept: b }) }
  const out = sets.map((g, i) => {
    if (g.kept && g.kept.files.length === g.files.length) return { ...g.kept, id: i + 1 }
    const src = [...new Set(g.files.map(f => home.get(f)))]
    const angles = src.every(b => Array.isArray(b.angles)) ? [...new Set(src.flatMap(b => b.angles))] : undefined
    return { id: i + 1, name: src.map(b => b.name).join(' + ') + (src.some(b => b.files.some(f => !g.files.includes(f))) ? ', part' : ''),
      files: g.files, added: g.files.reduce((m, f) => m + lines(f), 0), deleted: 0,
      tier: src.map(b => b.tier || '').sort((x, y) => (TIER_RANK[x] ?? 2) - (TIER_RANK[y] ?? 2))[0], angles,
      diff_file: src.map(b => b.diff_file).filter(Boolean).join(' and '), diff_file_blank: src.map(b => b.diff_file_blank).filter(Boolean).join(' and ') }
  })
  log(`planner: ${out.length} bundles from the files read together, against round dispatch's ${cut.length}`)
  return out
}
const BUNDLES = reshape(CUT, SC && SC.read_together).slice().sort((x, y) => (TIER_RANK[x.tier || ''] ?? 2) - (TIER_RANK[y.tier || ''] ?? 2) || x.id - y.id)

// Test code, by the path rule of round risk, TEST_PATH in tools/src/round/risk.rs, or the risk table's own kind where
// setup passed args.file_kinds. A test file never gets a finder of its own: it rides with the code it tests.
const TEST_PATH = /(_test\.(go|rs|gno)$|_filetest\.gno$|(^|\/)test_[^/]*\.py$|\.(test|spec)\.[cm]?[jt]sx?$|(^|\/)tests?\/|(^|\/)testdata\/)/
const isTest = f => (A.file_kinds && A.file_kinds[f]) ? A.file_kinds[f] === 'test' : TEST_PATH.test(f)
const isCode = f => !isTest(f) && !isDoc(f)
const dirOf = f => f.includes('/') ? f.slice(0, f.lastIndexOf('/')) : ''
// The directory a test exercises: its own, or the package above the tests/ or testdata/ directory it sits in.
const testedDir = f => dirOf(f).replace(/(^|\/)(tests?|testdata)(\/.*)?$/, '')
const sharedDepth = (x, y) => { const a = x ? x.split('/') : [], b = y ? y.split('/') : []; let n = 0; while (n < a.length && n < b.length && a[n] === b[n]) n++; return n }
// A bundle's changed lines without its tests', which never count toward a group's size: from the risk table's per-file
// counts where setup passed them, else dispatch's count shared evenly over the bundle's files.
function codeLines(b) {
  const fs = b.files || [], known = fs.every(f => Number.isFinite((A.file_lines || {})[f]))
  if (known && fs.length) return fs.filter(f => !isTest(f)).reduce((n, f) => n + A.file_lines[f], 0)
  return Math.round(((b.added || 0) + (b.deleted || 0)) * fs.filter(f => !isTest(f)).length / Math.max(1, fs.length))
}
// Each bundle holding only tests joins the bundle whose code shares the longest directory with them, in that bundle's
// group, read by its finders beside the code; a change with no code keeps its tests where they are.
function attachTests(bundles) {
  const homes = bundles.filter(b => (b.files || []).some(isCode))
  const into = new Map(homes.map(b => [b, { ...b, files: [...(b.files || [])], sources: [b] }]))
  if (homes.length) for (const b of bundles) {
    if (into.has(b) || !(b.files || []).length || !(b.files || []).every(isTest)) continue
    const score = h => Math.max(...b.files.flatMap(t => h.files.filter(isCode).map(c => sharedDepth(testedDir(t), dirOf(c)))))
    const g = into.get(homes.reduce((best, h) => score(h) > score(best) ? h : best, homes[0]))
    g.files.push(...b.files); g.sources.push(b)
    g.angles = Array.isArray(g.angles) ? [...new Set([...g.angles, ...(Array.isArray(b.angles) ? b.angles : [])])] : g.angles
    into.set(b, null)
  }
  const out = bundles.map(b => into.has(b) ? into.get(b) : { ...b, sources: [b] }).filter(Boolean)
  for (const g of out) {
    g.code_lines = g.sources.reduce((n, s) => n + codeLines(s), 0)
    if (g.sources.length > 1) {
      g.name = g.sources.map(s => s.name).filter(Boolean).join(' + ')
      g.diff_file = g.sources.map(s => s.diff_file).filter(Boolean).join(' and ')
      g.diff_file_blank = g.sources.map(s => s.diff_file_blank).filter(Boolean).join(' and ')
    }
  }
  const joined = bundles.length - out.length
  if (joined) log(`tests: ${joined} bundle${joined === 1 ? '' : 's'} of tests alone ride with the code they test`)
  return out
}
const CODE_GROUPS = attachTests(BUNDLES)

// The work units, per Words in skills/review.md: each angle the diff gives material to, over each bundle. A bundle's
// angles are round dispatch's measure of what it carries, its refactor folded into craft; lines and reach always, the
// catalog where the project has one, craft where the bundle changes code.
function bundleAngles(b) {
  const mat = Array.isArray(b.angles) ? new Set(b.angles.map(a => a === 'refactor' ? 'craft' : a)) : null
  return ALL_ANGLES.filter(a => ALLOWED(a) && HAS(a) && KIND(a) !== 'claims' &&
    (a === 'catalog' ? SECTIONS.length > 0 : a === 'craft' ? (b.files || []).some(isCode) : a === 'design' ? false
      : (!mat || mat.has(a) || a === 'lines' || a === 'reach')))
}
// The kind sets who shares a finder: claims reads the head and the description, so it has a finder of its own; page
// reads the head, since a blanked # line is a markdown heading; the rest, craft among them, read the blanked copy, one
// code finder per group.
const KIND = a => a === 'claims' ? 'claims' : a === 'page' ? a : 'code'
const UNITS = CODE_GROUPS.flatMap(b => bundleAngles(b).map(angle => ({ angle, bundle: b })))
// The claims angle runs on no preset, only where the user names it at launch, +claims, which the master adds to
// finder.angles. Then one claims finder reads only the files whose claims it checks: each file the diff adds or changes
// a comment, a doc or a test header in, material.claim_files as review-plan.py measured it, else the docs and tests,
// plus the description and the author's weighed points. It takes no whole group.
const DIFF_FILES = [...new Set(BUNDLES.flatMap(b => b.files || []))]
const CLAIM_FILES = M && Array.isArray(M.claim_files) ? M.claim_files.filter(f => DIFF_FILES.includes(f)) : DIFF_FILES.filter(f => isDoc(f) || isTest(f))
const homeOf = f => BUNDLES.find(b => (b.files || []).includes(f))
const AUTHOR_POINTS = Array.isArray(A.author_points) ? A.author_points.filter(Boolean) : []
if (ALLOWED('claims') && (CLAIM_FILES.length || AUTHOR_POINTS.length)) {
  const files = CLAIM_FILES.length ? CLAIM_FILES : DIFF_FILES
  const src = [...new Set(files.map(homeOf).filter(Boolean))]
  UNITS.push({ angle: 'claims', bundle: { id: 'claims', name: 'the files whose claims change', files, added: files.reduce((n, f) => n + ((A.file_lines || {})[f] || 0), 0), deleted: 0, code_lines: 0,
    diff_file: src.map(b => b.diff_file).filter(Boolean).join(' and ') || A.diff_file, diff_file_blank: src.map(b => b.diff_file_blank).filter(Boolean).join(' and ') || A.diff_file_blank } })
} else if (AUTHOR_POINTS.length) log(`claims: the user named no +claims, so the ${AUTHOR_POINTS.length} point${AUTHOR_POINTS.length === 1 ? '' : 's'} the author weighed reach no finder`)

// The packing, per Presets in skills/review.md: by default the whole diff is one part; the planner splits it only where
// it judges parts clearly unrelated, naming them in planner.json, and the parts set the round's size. Each part is read
// by a defects finder carrying lines, reach, removed, catalog and rollout, and, where the part changes code and the
// preset reads craft, a craft finder carrying craft and the design angle where the planner flags the change
// design-bearing, which alone also reads the description; quick keeps the defects finder alone. Each part's bounds go to
// one bound finder of that part. No line count and no load splits the first wave: a finder that runs out returns its
// unfinished units, and the planner plans the wave after it. Claims, where the user named it, and page each get one
// finder. No finder is dedicated to byte-identity or output checks: the catalog's lines cover them.
const linesOf = b => Number.isFinite(b.code_lines) ? b.code_lines : (b.added || 0) + (b.deleted || 0)
const filesOf = f => [...new Set(f.units.flatMap(u => (u.bundle && u.bundle.files) || []))]
let JOB = 0
// Every label is unique: a repeat takes -2, -3.
const TAKEN = new Map()
const uniq = base => { const n = (TAKEN.get(base) || 0) + 1; TAKEN.set(base, n); return n === 1 ? base : `${base}-${n}` }
const anglesOf = f => [...new Set(f.units.filter(u => !u.spot && !u.design).map(u => u.angle))]
// A part's short name, from the common directory of its code files: its last two parts, p2p-conn for tm2/pkg/p2p/conn.
function groupName(files) {
  const dirs = [...new Set((files || []).map(f => isTest(f) ? testedDir(f) : dirOf(f)))]
  if (!dirs.length) return 'all'
  const parts = dirs.map(d => d ? d.split('/') : [])
  let n = 0; while (parts.every(p => n < p.length && p[n] === parts[0][n])) n++
  return (parts[0].slice(0, n).slice(-2).join('-') || 'root').toLowerCase().replace(/[^a-z0-9-]+/g, '-')
}
// The planner's parts over the bundles: a bundle joins the part holding most of its files, and one no part names joins
// the first; with no parts named, one part, all.
function partsOf(groups) {
  const named = ((SC && SC.parts) || []).filter(p => Array.isArray(p) && p.length)
  if (named.length < 2) return [{ bundles: groups, name: 'all' }]
  const out = named.map(() => [])
  for (const g of groups) {
    const score = named.map(p => (g.files || []).filter(f => p.includes(f)).length)
    const best = score.indexOf(Math.max(...score))
    out[Math.max(0, best)].push(g)
  }
  const kept = out.filter(bs => bs.length)
  return kept.map(bs => ({ bundles: bs, name: kept.length === 1 ? 'all' : groupName(bs.flatMap(b => (b.files || []).filter(isCode))) }))
}
const PARTS = partsOf(CODE_GROUPS)
const partOfFile = f => PARTS.find(p => p.bundles.some(b => (b.files || []).includes(f))) || PARTS[0]
const DESIGN = !!(SC && SC.design) && ALLOWED('design')
// A unit over files that may lie outside the diff: the bundles holding those that do give its diffs.
const filesBundle = (files, id) => {
  const src = CODE_GROUPS.filter(b => (b.files || []).some(f => files.includes(f)))
  return { id, name: id, files, added: files.reduce((n, f) => n + ((A.file_lines || {})[f] || 0), 0), deleted: 0,
    diff_file: src.map(b => b.diff_file).filter(Boolean).join(' and ') || A.diff_file, diff_file_blank: src.map(b => b.diff_file_blank).filter(Boolean).join(' and ') || A.diff_file_blank }
}
// A planner question, a bound's three or an attack's: a critical one a question finder of its own, the rest a unit
// dealt to a code finder of its part.
const spotUnit = h => ({ angle: `spot${h.k}`, spot: h, bundle: filesBundle([...new Set([h.file, ...(h.files || [])])], `spot-${h.k}`), ...(h.shallow ? { shallow: h.shallow } : {}) })
const dealtOf = u => u.spot
const fileOf = u => u.spot.file
const named = (f, tail = '') => { f.label = uniq(`find:${f.group}:${anglesOf(f).join('+') || 'questions'}${tail}`); return f }
// A part's code angles go to two finders by kind, defects and craft, one where the part has only one kind; a wave-2
// question rides with the defects finder, the design angle with the craft finder.
const CRAFT_ANGLES = ['craft', 'design']
function pack(units, parts = null) {
  const out = []
  for (const kind of ['code', 'claims', 'page']) {
    const all = units.filter(u => !dealtOf(u) && KIND(u.angle) === kind)
    const sets = kind === 'code' && parts ? parts.map(p => [p, all.filter(u => p.bundles.includes(u.bundle))]) : [[null, all]]
    for (const [p, us] of sets) {
      if (!us.length) continue
      const name = p ? p.name : (parts && parts.length > 1 ? kind : 'all')
      const angles = ALL_ANGLES.filter(a => us.some(u => u.angle === a))
      const kinds = kind === 'code' ? [angles.filter(a => !CRAFT_ANGLES.includes(a)), angles.filter(a => CRAFT_ANGLES.includes(a))].filter(g => g.length) : [angles]
      const mine = kinds.map(g => ({ kind, group: name, part: p, units: us.filter(u => g.includes(u.angle)), ...(kinds.length > 1 ? { dealt: g.includes('craft') ? 'craft' : 'defects' } : {}) }))
      if (kind === 'code' && p) {
        units.filter(u => dealtOf(u) && partOfFile(fileOf(u)) === p).forEach(u => mine[0].units.push(u))
        if (DESIGN) (mine.find(f => f.dealt === 'craft') || mine[mine.length - 1]).units.push({ angle: 'design', bundle: p.bundles[0], design: true })
      }
      out.push(...mine.map(f => ({ ...f, lines: [...new Set(f.units.filter(u => !dealtOf(u) && !u.design).map(u => u.bundle))].reduce((m, b) => m + linesOf(b), 0) })))
    }
  }
  // A dealt unit with no code finder in its part rides with the first code finder.
  const placed = new Set(out.flatMap(f => f.units.filter(dealtOf)))
  const first = out.find(f => f.kind === 'code')
  const stray = units.filter(u => dealtOf(u) && !placed.has(u))
  if (first) first.units.push(...stray)
  else if (stray.length) out.push({ kind: 'code', group: 'all', units: stray, lines: 0 })
  return out.map(f => ({ ...f, job: ++JOB }))
}
// The read judges' test: a file the risk table ranks hot, or one a critical bound sits in.
const hotFile = x => tierOf(x) === 'hot' || CRIT.has(x)
const boundFinder = (job, again) => { const f = { kind: 'bound', job: ++JOB, group: job.group, k: job.k, topics: job.topics, units: job.topics.map(t => ({ angle: t.key, topic: t.topic, bound: true, group: job.group, k: job.k })), again }; f.label = uniq(`find:bound-${job.k + 1}:${job.topics.map(t => t.key).join('+')}${again ? ':unfinished' : ''}`); return f }
const topicFinder = (t, again) => ({ kind: 'topic', job: ++JOB, topic: t, group: 'topic', units: [{ angle: t.key, topic: t.topic }], label: uniq(`find:topic:${t.key}${again ? ':unfinished' : ''}`) })
const at = h => `${h.file}${h.line ? `:${h.line}` : ''}`
const ASKS = Object.values(BOUND_QUESTIONS).map((q, i) => `(${'abcd'[i]}) ${q}`).join(' ')
const BOUND_TEXT = h => `the bound the diff adds at ${at(h)}, ${h.what}: ${ASKS}`
const QUESTION_TEXT = h => h.bound ? `${BOUND_TEXT(h)} Return each candidate it raises with angle spot${h.k}.`
  : `${at(h)}${h.what ? `, ${h.what}` : ''}: ${h.question} What would prove it: ${h.proves || 'name it yourself before you look'}. What would disprove it: ${h.disproves || 'name it yourself before you look'}. Return each candidate it raises with angle spot${h.k}.`
// A cross-family pass, args.cross_groups from the round's return, reruns each part's code finders on another model
// family: the same angles over the same blanked inputs, beside the bound finders of any grouped bounds.
const CROSS = Array.isArray(A.cross_groups) ? A.cross_groups : null
const crossFinder = g => named({ kind: 'code', job: ++JOB, group: g.group, lines: 0, units: (g.angles || []).map(angle => ({ angle, bundle: { id: g.group, name: g.group, files: g.files || [], diff_file: g.diff_file, diff_file_blank: g.diff_file_blank } })) })
// Each part's planner questions, its bounds and on a security fix its attacks, go to one bound finder of that part, each
// walked and covered by a run of its own, as a grouped bound of the critical preset is.
const SPOT_TOPIC = h => `${at(h)}${h.what ? `, ${h.what}` : ''}${h.critical ? ', on a critical path' : ''}: ${h.bound
  ? ASKS
  : `${h.question} What would prove it: ${h.proves || 'name it yourself before you look'}. What would disprove it: ${h.disproves || 'name it yourself before you look'}.`}${(h.files || []).length ? ` Start from ${h.files.join(', ')}.` : ''}`
const PLAN_JOBS = CROSS ? [] : PARTS.map(p => [p, SPOTS.filter(h => partOfFile(h.file) === p)]).filter(([, hs]) => hs.length)
  .map(([p, hs], i) => ({ group: p.name, k: BOUND_JOBS.length + i, topics: hs.map(h => ({ key: `spot${h.k}`, topic: SPOT_TOPIC(h) })) }))
const PACKED = CROSS ? CROSS.map(crossFinder) : pack(UNITS, PARTS).map(f => named(f))
const FINDERS = [...[...BOUND_JOBS, ...PLAN_JOBS].map(j => boundFinder(j)), ...PACKED, ...(CROSS ? [] : LOOSE_TOPICS.map(t => topicFinder(t)))]
FINDER_COUNT = FINDERS.length
const unitText = u => u.bound ? `bound ${u.angle}` : u.spot ? `question ${u.spot.k}` : u.design ? 'design' : u.bundle ? `${u.angle} over bundle ${u.bundle.id}` : u.angle
const ROW = f => `${f.label}, ${f.kind}: ${f.kind === 'bound' ? `group ${f.group}, ${f.topics.length} bound${f.topics.length === 1 ? '' : 's'}` : f.kind === 'topic' ? f.topic.topic : `${filesOf(f).length} files, ${f.lines} changed lines of code`}; ${f.units.map(unitText).join(', ')}`
log(`${FINDERS.length} finder${FINDERS.length === 1 ? '' : 's'} over ${UNITS.length} units in ${PARTS.length} part${PARTS.length === 1 ? '' : 's'} of ${CODE_GROUPS.length} bundle${CODE_GROUPS.length === 1 ? '' : 's'}${SPOTS.length ? `, ${SPOTS.length} question${SPOTS.length === 1 ? '' : 's'} from the planner` : ''}${DESIGN ? ', design-bearing' : ''}:\n${FINDERS.map(ROW).join('\n')}`)
const skipped = ALL_ANGLES.filter(a => !UNITS.some(u => u.angle === a) && !(a === 'design' && DESIGN))
// A part's entry for the cross-family pass: its code finders' angles over its files and the blanked inputs.
const crossGroup = (p, hot) => {
  const mine = PACKED.filter(f => f.kind === 'code' && f.group === p.name)
  return { group: p.name, angles: ALL_ANGLES.filter(a => a !== 'design' && mine.some(f => anglesOf(f).includes(a))), files: byRisk([...new Set(p.bundles.flatMap(b => b.files || []))]), hot,
    diff_file: p.bundles.map(b => b.diff_file).filter(Boolean).join(' and ') || A.diff_file, diff_file_blank: p.bundles.map(b => b.diff_file_blank).filter(Boolean).join(' and ') || A.diff_file_blank }
}
// The parts the cross-family pass takes after the round, per review/critical-pass.md: each holding a critical bound or
// an attack question; a part where a judge confirms a Critical or a Warning joins them after the judges.
const SPOT_FILES = new Set(SPOTS.filter(h => h.critical || !h.bound).map(h => h.file))

// The judges' batches, set by the preset and applied here, never counted by an agent: by the proof each judge builds.
const VB_PROVEN = Math.max(1, VCFG.batch_proven || 6)
const VB_SCRATCH = Math.max(1, VCFG.batch_scratch || 2)
const RBATCH = Math.max(1, VCFG.read_batch || 12)
const RTOOLS = VCFG.read_tools || 16

// The orchestrator's first stop: the plan, its table and the planner, and no finder launched. The relaunch passes
// args.planner back, so the same packing runs.
if (A.plan_only === true) {
  return { target: A.target, sha: A.sha, plan_only: true, planner: SC, skipped,
    finders: FINDERS.map(f => ({ job: f.job, label: f.label, kind: f.kind, files: f.kind === 'bound' || f.kind === 'topic' ? [] : byRisk(filesOf(f)), units: f.units.map(unitText), lines: f.lines || 0 })),
    table: FINDERS.map(ROW).join('\n'),
    judges: { batch_proven: VB_PROVEN, batch_scratch: VB_SCRATCH, read_batch: RBATCH, read_tools: RTOOLS },
    caps: { cap_high: CAP_HIGH, cap: capSmall() } }
}

const CANDIDATE = {
  type: 'object',
  properties: {
    file: { type: 'string' }, line: { type: 'integer' }, angle: { type: 'string' },
    summary: { type: 'string', description: 'one line, what is wrong or unproven' },
    failure_scenario: { type: 'string', description: 'concrete inputs or state, then the wrong output, crash or cost' },
    verify_by: { type: 'string', description: 'the exact check that proves it false: the command, the mutation, the input, the grep' },
    fix_kind: { type: 'string', enum: ['code', 'test', 'comment', 'none'] },
    band: { type: 'string', enum: ['Critical', 'Warning', 'Nit', 'Suggestion', 'Missing test'] },
    checked: { type: 'boolean', description: 'whether you ran the read-shaped half of verify_by yourself' },
    run: { type: 'boolean', description: 'whether you ran the check itself, in your scratch worktree' },
    evidence: { type: 'string', description: 'what the run showed, the key output quoted; empty when not run' },
    repro_path: { type: 'string', description: 'the artifact under the round directory, tests/find-<job>-<slug>.<ext>; empty when none' },
    disclosure: { type: 'boolean', description: 'exploitable in merged or deployed code: returned alone, with no repro steps' },
  },
  required: ['file', 'line', 'angle', 'summary', 'failure_scenario', 'verify_by', 'band', 'checked'],
}
// unfinished: each unit of the finder's list it did not finish, so another finder goes there before the merge.
const UNFINISHED = { type: 'array', items: { type: 'object', properties: {
  angle: { type: 'string', description: 'the unit\'s angle, or the bound\'s key' },
  files: { type: 'array', items: { type: 'string' }, description: 'the files of the unit left unread or unwalked, hot first' },
  why: { type: 'string', description: 'what stopped it: the budget, a refusal, a check that would not run' } }, required: ['angle'] } }
const CANDIDATES = {
  type: 'object',
  properties: {
    candidates: { type: 'array', items: CANDIDATE },
    dropped: { type: 'array', items: { type: 'object', properties: {
      file: { type: 'string' }, line: { type: 'integer' }, angle: { type: 'string' }, summary: { type: 'string' },
      settled_by: { type: 'string', description: 'the command you ran and the line it returned that settles it' },
      output: { type: 'string', description: 'a bound held: the line your run printed that shows it holding, quoted verbatim' } }, required: ['file', 'line', 'angle', 'summary', 'settled_by'] } },
    unfinished: UNFINISHED,
    leads: { type: 'array', description: 'places your walk met that no unit of yours covers and that need a question of their own', items: { type: 'object', properties: {
      file: { type: 'string' }, line: { type: 'integer' }, question: { type: 'string' } }, required: ['file', 'question'] } },
  },
  required: ['candidates', 'unfinished'],
}
// The checks round assemble ranks, strongest last.
const EVIDENCE_HOW = ['read', 'grep', 'trace', 'witness', 'unit test', 'end-to-end']
const VERDICT = {
  type: 'object',
  properties: {
    index: { type: 'integer', description: 'the candidate number this verdict answers' },
    state: { type: 'string', enum: ['CONFIRMED', 'PLAUSIBLE', 'REFUTED', 'UNVERIFIED'] },
    band: { type: 'string', enum: ['Critical', 'Warning', 'Nit', 'Suggestion', 'Missing test', ''] },
    file: { type: 'string' }, line: { type: 'integer' }, angle: { type: 'string' },
    tldr: { type: 'string' }, details: { type: 'string', description: '2-4 sentences, then a sentence starting Fix:' },
    questions: { type: 'object', description: 'the four questions of your skill\'s standard, each with the file:line that answered it' },
    // The evidence as fields, which the runner composes into the one line round assemble parses, so no judge's wording
    // can fail its parse.
    how: { type: 'string', enum: EVIDENCE_HOW, description: 'the strongest check that settled it' },
    where: { type: 'string', enum: ['head only', 'head and merge base'] },
    tried: { type: 'string', description: 'each of the four questions with the file:line that answered it' },
    head: { type: 'string', description: 'the head run\'s key output, quoted; empty where nothing ran' },
    base: { type: 'string', description: 'the merge-base run\'s key output, quoted; empty where nothing ran' },
    fix: { type: 'string', description: 'fixed, still fails or inconclusive, with the rerun\'s key line; empty where no fix was checked' },
    repro_path: { type: 'string' }, base_behaves_the_same: { type: 'boolean' }, disclosure: { type: 'boolean' },
    mechanism: { type: 'string', description: 'Critical or Warning only: a short kebab-case slug naming the defect class' },
    refuted_by: { type: 'string' }, verify_by: { type: 'string', description: 'the check the finder named, copied' },
  },
  required: ['index', 'state', 'band', 'file', 'line', 'tldr', 'details', 'how', 'where', 'repro_path', 'base_behaves_the_same'],
}
// The evidence line round assemble reads, `how: …; where: …; tried: …; head: …; base: …; fix: …`, composed from the
// verdict's fields, a part's own semicolons turned to commas so it splits only where a part ends. A verdict without
// fields, one the runner wrote itself as unrun, keeps its own line.
const EVIDENCE_PARTS = ['how', 'where', 'tried', 'head', 'base', 'fix']
const evidenceOf = v => v.how ? EVIDENCE_PARTS.filter(k => String(v[k] ?? '').trim()).map(k => `${k}: ${String(v[k]).replace(/;/g, ',').replace(/\s+/g, ' ').trim()}`).join('; ') : String(v.evidence || '')
// other_bugs: a real bug the judge met that no candidate names; a judge files no candidate, so it reaches the master here.
const VERDICTS = { type: 'object', properties: { verdicts: { type: 'array', items: VERDICT },
  other_bugs: { type: 'array', items: { type: 'object', properties: { file: { type: 'string' }, line: { type: 'integer' }, summary: { type: 'string' } }, required: ['file', 'line', 'summary'] } } }, required: ['verdicts'] }

// What an earlier round already fixed, from ./scripts/round prior --applied, for the finders over those files.
const APPLIED = files => {
  const set = files ? new Set(files) : null
  const rows = Object.entries(A.prior_applied || {}).filter(([anchor]) => !set || set.has(anchor.slice(0, anchor.lastIndexOf(':'))))
  return rows.length
    ? `An earlier round already fixed these lines and its commit is in the tree you are reading. Report what the fix left open or introduced, never the defect the commit closes:\n${rows.map(([anchor, fixes]) => `- ${anchor}: ${fixes.map(f => `${f.commit} in ${f.round}, ${f.what}`).join('; ')}`).join('\n')}`
    : ''
}
// An earlier round's command for this line, never its verdict.
const PRIOR = c => {
  const rows = (A.prior_checks || {})[`${c.file}:${c.line}`] || []
  return rows.length
    ? `An earlier round ran this on the same line. Re-run it before building your own, and report what it returns now; no earlier verdict is given to you, and you reach your own:\n${rows.map(r => `- ${r.round}: ${r.check}`).join('\n')}`
    : ''
}

// A finder's prompt: exactly what *What you are handed* in skills/review-finder/SKILL.md lists, and its caps. A finder
// over code reads the blanked copy and the blanked diff alone and never hears of the description; the claims finder
// reads the description first, and the page finder reads the head, told of no description.
let NO_BLANK_LOGGED = false
function finderPrompt(f, wave = '') {
  const own = f.kind === 'claims' || f.kind === 'page'
  const bundles = [...new Set(f.units.map(u => u.bundle).filter(Boolean))]
  const files = byRisk([...new Set(bundles.flatMap(b => b.files || []))])
  const diffs = bundles.length ? bundles.map(b => own ? (b.diff_file || A.diff_file) : b.diff_file_blank).filter(Boolean) : [own ? A.diff_file : A.diff_file_blank].filter(Boolean)
  const blankDiffs = own ? diffs : (diffs.length ? diffs : [A.diff_file_blank].filter(Boolean))
  if (!own && !blankDiffs.length && !NO_BLANK_LOGGED) { NO_BLANK_LOGGED = true; log('setup wrote no blanked diff: the finders over code walk the blanked copy and the changed files with no diff') }
  const tree = A.head_nocomments || ''
  const mySections = SECTIONS.filter(s => (s.files || []).some(x => files.includes(x)))
  const angles = [...new Set(f.units.filter(u => !u.spot && !u.design).map(u => u.angle))]
  const questions = f.units.filter(u => u.spot).map(u => u.spot)
  const handed = [
    `- Round directory: ${A.round_dir}. Job number: ${f.job}. Write what you return to ${A.round_dir}/candidates/find-${f.job}.json, holding candidates, dropped and unfinished.`,
    `- Head commit ${A.sha}, merge base ${A.base_sha}.`,
    own ? `- The head worktree, ${A.head_worktree}: read and grep the code there.`
      : `- The head worktree, ${A.head_worktree}, which you never read: your scratch worktree for the checks you run comes from it.${tree ? '' : ' No blanked copy exists this round, so read the changed files there and skip every comment line.'}`,
    !own && tree ? `- The copy with every comment line blanked and line numbers unchanged, ${tree}: read and grep the code there; a file:line there is the same at the head.` : '',
    blankDiffs.length ? `- The diff${own ? '' : ' with its comment lines blanked'}, with its enclosing functions: ${blankDiffs.join(' and ')}. Read it there rather than deriving it, and from those, the hunks of your files alone.` : '',
    files.length ? `- Your files, in risk order, hot first: ${files.join(', ')}. Read them and the code they call or are called by.` : '',
    ['bound', 'topic'].includes(f.kind) ? '' : `- Your angles: ${angles.join(', ')}; your units, one angle over one bundle each: ${f.units.filter(u => !u.spot && !u.design).map(u => `${u.angle} over bundle ${u.bundle.id}${u.why ? `, ${u.why}` : ''}`).join('; ')}.`,
    questions.length ? `- The questions the planner dealt you, each walked to its end beside your angles:\n${questions.map(h => `  - ${QUESTION_TEXT(h)}`).join('\n')}` : '',
    f.units.some(u => u.design) ? '- The design angle: weigh the design the change sets out, against the description and its linked issue, and raise only a concern a check can settle.' : '',
    angles.includes('catalog') && mySections.length ? `- What the project's catalog says breaks where your files sit; check the diff against each line, following its call paths outside the diff too:\n${mySections.map(s => `  - ${sectionName(s)}:\n${(s.lines || []).map(l => `    - ${l}`).join('\n')}`).join('\n')}` : '',
    NOTES('finder'),
  ].filter(Boolean).join('\n')
  // The claims finder reads the head and the description; the code finder carrying design reads the description alone of
  // the author's words, beside the blanked code.
  const words = f.units.some(u => u.design)
    ? `You carry the design angle, which reads what the change sets out to do: ${DESCRIPTION} No other author's word reaches you: no thread, no comment, no commit message.`
    : f.kind === 'claims'
    ? `${blind}\nYou are the claims finder: the claims are your subject, so read them first. ${DESCRIPTION} Then the comments and the review threads, unless the line above rules them out${AUTHOR_POINTS.length ? `, then the points the author weighed, each a unit of yours with the author's answer:\n${AUTHOR_POINTS.map(p => `- ${p}`).join('\n')}` : ''}.`
    : NO_WORDS
  const body = f.kind === 'bound'
    ? `You are the bound finder of group ${f.k + 1}, ${f.group}: you carry ${f.topics.length > 1 ? `these ${f.topics.length} bounds` : 'this bound'} alone and no general angle. A bound you carry is always run, whatever band you give it, and one that held goes under dropped with its run.\n\n${f.topics.map(t => TOPIC(t.topic, t.key)).join('\n\n')}`
    : f.kind === 'topic' ? `${USER_TOPIC(f.topic.topic)} Return each candidate with angle ${f.topic.key}.`
    : ''
  return `${common('finder', { who: `find-${f.job}`, words })}
You are finder ${f.job} of this round${wave}.${f.dealt ? ` You are the ${f.dealt} finder over these files: another finder walks the other kind of angle independently, so walk yours whole and leave theirs.` : ''} What you are handed, as *What you are handed* in your skill lists it:
${handed}
${CRIT_ONLY() ? 'This round\'s caps: return Criticals and Warnings alone, each to a judge, uncapped; no Missing test, Suggestion or Nit, since the runner keeps none this round.' : `This round's caps: every Critical and Warning goes to a judge, uncapped; at most ${CAP_HIGH} banded Missing test and at most ${capSmall()} banded Nit or Suggestion, each of those lists ordered by how likely a judge confirms it, likeliest first, since the runner keeps nothing past a cap.`}
Your scratch worktree for a check: git -C ${A.head_worktree} worktree add --detach ${A.scratch}/find-${f.job} ${A.sha}, removed at the end. ${BUILD}
${APPLIED(files.length ? files : null)}
Under leads, return each place your walk met that needs a question of its own and that no unit of yours covers, its file, line and question: the planner plans the next wave from them.
${body}
${SAVE('candidates', `find-${f.job}`)}`
}
const finderAgent = (f, wave) => agent(finderPrompt(f, wave ? ', sent to units an earlier finder left unfinished' : ''), { label: f.label, phase: 'Find', schema: CANDIDATES, ...stageOpts('finder') }).catch(() => null)
let finderStopped = false
const finderGuarded = (f, wave) => {
  if (!atReserve()) return finderAgent(f, wave)
  if (!finderStopped) { finderStopped = true; log(`budget: ${Math.round(remaining() / 1000)}k output left, under the ${Math.round(RESERVE / 1000)}k held for the judges; the finders left do not launch`) }
  return Promise.resolve(null)
}

// Every candidate gets a number, one line one candidate whatever the angle count; analyzer candidates join by line.
const seen = new Map()
const keyOf = c => `${c.file}:${c.line}`
const RANK = { Critical: 0, Warning: 1, 'Missing test': 2, Suggestion: 3, Nit: 4 }
function merge(c) {
  const k = keyOf(c), prev = seen.get(k)
  if (!prev) { seen.set(k, { ...c, index: seen.size + 1 }); return seen.get(k) }
  prev.angle += ` + ${c.angle}`
  prev.summary += ` | ${c.summary}`
  prev.verify_by += ` | ${c.verify_by}`
  if (c.disclosure === true) prev.disclosure = true
  // The higher band wins the line, with its own fix and run, so a Warning merged after a Nit still goes to a run judge.
  if ((RANK[c.band] ?? 3) < (RANK[prev.band] ?? 3)) Object.assign(prev, { band: c.band, fix_kind: c.fix_kind, run: c.run, evidence: c.evidence, repro_path: c.repro_path, checked: c.checked })
  else if (!prev.run && c.run && c.band === prev.band) Object.assign(prev, { run: true, evidence: c.evidence, repro_path: c.repro_path })
  return null
}
const dropped = []
const DISCLOSED = []
// The judges' other real bugs, which no judge files as a candidate: the master reads them off the result.
const OTHER_BUGS = []
// What one wave's finders returned: the candidates kept by the caps, the dropped rows, and the units left unfinished: a
// finder that died leaves every unit it carried, and a bound finder every bound it left uncovered.
// Each finder's plain bundle diffs, by job, handed to the judges of its candidates.
const FINDER_DIFF = new Map()
function collect(finders, results) {
  const fresh = [], left = [], leads = [], shallow = []
  finders.forEach((f, i) => {
    const own = [...new Set(f.units.map(u => u.bundle).filter(Boolean).map(b => b.diff_file).filter(Boolean))]
    if (own.length) FINDER_DIFF.set(f.job, own)
    let r = results[i]
    if (r && !Array.isArray(r.candidates)) { log(`${f.label} returned no candidates list`); r = null }
    if (!r) { log(`${f.label} died; its ${f.units.length} unit${f.units.length === 1 ? '' : 's'} count as unfinished`); left.push(...f.units.map(u => ({ ...u, from: f.job }))); return }
    for (const l of Array.isArray(r.leads) ? r.leads : []) if (l && l.file && String(l.question || '').trim()) leads.push({ ...l, from: f.job })
    if (r.dropped && r.dropped.length) dropped.push(...r.dropped.map(d => ({ ...d, angle: d.angle || f.kind })))
    for (const c of r.candidates.filter(c => c.disclosure === true)) DISCLOSED.push({ file: c.file, line: c.line, by: `${f.label}` })
    const skippedClass = r.candidates.filter(skipClass)
    if (skippedClass.length) log(`${f.label} dropped ${skippedClass.length} SKIP-class candidate${skippedClass.length === 1 ? '' : 's'}, a wording or nothing to do: ${skippedClass.map(keyOf).join(', ')}`)
    const kept = capped(r.candidates)
    if (kept.length < r.candidates.length - skippedClass.length) log(`${f.label} hit a cap: ${r.candidates.length} returned, ${kept.length} kept`)
    fresh.push(...kept.map(c => ({ ...c, finder: f.job })).map(merge).filter(Boolean))
    if (f.kind === 'bound') {
      const still = uncovered(f.topics, r.candidates, r.dropped || [])
      left.push(...still.map(t => ({ angle: t.key, topic: t.topic, bound: true, group: f.group, k: f.k, from: f.job })))
    }
    for (const u of r.unfinished || []) {
      const angle = String(u.angle || '').trim()
      if (!angle || (f.kind === 'bound' && f.topics.some(t => t.key === angle))) continue
      // A dealt question left unfinished goes back whole, as the unit it was.
      const mine = f.units.find(x => x.spot && `spot${x.spot.k}` === angle)
      if (mine) { left.push({ ...mine, why: u.why, from: f.job }); continue }
      const t = f.kind === 'topic' ? f.topic : null
      const files = (u.files || []).filter(Boolean)
      const src = f.units.map(x => x.bundle).filter(Boolean)
      // One bundle an id: a wave's unit carries a bundle rebuilt from the one it left, under the same id.
      const byId = bs => [...new Map(bs.map(b => [String(b.id), b])).values()]
      const home = byId(files.length ? src.filter(b => (b.files || []).some(x => files.includes(x))) : src)
      const bundle = home.length ? { id: home.map(b => b.id).join('+'), name: home.map(b => b.name).join(' + '), files: files.length ? files : [...new Set(home.flatMap(b => b.files || []))], added: home.reduce((n, b) => n + linesOf(b), 0), deleted: 0,
        diff_file: home.map(b => b.diff_file).filter(Boolean).join(' and '), diff_file_blank: home.map(b => b.diff_file_blank).filter(Boolean).join(' and ') } : null
      left.push(t ? { angle: t.key, topic: t.topic, from: f.job, why: u.why } : { angle, bundle: bundle || WHOLE, why: u.why, from: f.job })
    }
    // Shallow: no candidate, no dropped row a check settled and nothing unfinished. Its units go once more to another
    // finder in the second wave; a bound finder's or a topic finder's are judged by their bounds instead.
    const settled = (r.dropped || []).some(d => String((d && d.settled_by) || '').trim())
    if (!r.candidates.length && !settled && !(r.unfinished || []).length && !['bound', 'topic'].includes(f.kind)) {
      log(`${f.label} came back shallow: no candidate, no settled row, nothing unfinished; its ${f.units.length} unit${f.units.length === 1 ? '' : 's'} go once more to another finder`)
      shallow.push(...f.units.map(u => ({ ...u, shallow: (u.shallow || 0) + 1, from: f.job })))
    }
    log(`${f.label} returned ${r.candidates.length}, ${(r.unfinished || []).length} unfinished`)
  })
  return { fresh, left, leads, shallow }
}
// A wave over units: the bounds of one group back to one bound finder, a topic to its own, the rest packed by kind.
function waveOf(units) {
  const bounds = units.filter(u => u.bound), topics = units.filter(u => !u.bound && /^topic\d+$/.test(u.angle)), rest = units.filter(u => !u.bound && !/^topic\d+$/.test(u.angle))
  const byGroup = new Map(); for (const u of bounds) byGroup.set(u.k, [...(byGroup.get(u.k) || []), u])
  return [...[...byGroup.entries()].map(([k, us]) => boundFinder({ group: us[0].group, k, topics: us.map(u => ({ key: u.angle, topic: u.topic })) }, true)),
    ...topics.map(u => topicFinder({ key: u.angle, topic: u.topic }, true)), ...pack(rest.map(u => ({ ...u, angle: u.angle === 'refactor' ? 'craft' : u.angle }))).map(f => named(f, ':unfinished'))]
}

phase('Find')
if (TOTAL && !HAS_BUDGET) log(`ceiling: ${Math.round(TOTAL / 1000)}k output is the word's and no counter runs under it, since the harness counts only from +<n> on the word: this round's ceiling is a projection and every stage launches`)
if (TOTAL) log(`budget: ${Math.round(TOTAL / 1000)}k output, of which ${Math.round(RESERVE / 1000)}k is held for the judges`)
const first = collect(FINDERS, await parallel(FINDERS.map(f => () => finderGuarded(f))))
let cands = [...first.fresh]
// One wave after the first, per Handover in skills/review.md: where the finders left units unfinished or returned
// leads, the planner plans it once more from them, the plan and the first wave's candidates, dropping what the first
// wave answered and merging duplicates; with no planner, quick's or one that died, the unfinished units go back as they
// are and each lead becomes a question dealt to that wave's code finder. Bounds and topics go back to their own
// finders. What the wave leaves is named in the round note, and no third wave goes.
const REPLAN = { type: 'object', properties: {
  questions: { type: 'array', items: { type: 'object', properties: { file: { type: 'string' }, line: { type: 'integer' }, ...QUESTION },
    required: ['file', 'question', 'proves', 'disproves', 'files'] } },
  units: { type: 'array', items: { type: 'object', properties: { angle: { type: 'string', enum: ALL_ANGLES }, files: { type: 'array', items: { type: 'string' } }, why: { type: 'string' } }, required: ['angle', 'files'] } },
}, required: ['questions', 'units'] }
let NEXT_K = SPOTS.length
const asQuestion = q => ({ ...q, k: ++NEXT_K })
async function replan(left, leads, cands, shallow = []) {
  // A shallow finder's units go once more as they are, to another finder, packed beside the planned units.
  const shallowSpots = shallow.filter(u => u.spot).map(u => ({ ...u.spot, shallow: u.shallow }))
  const shallowUnits = shallow.filter(u => !u.spot)
  const own = left.filter(u => !u.bound && !/^topic\d+$/.test(String(u.angle)))
  const rest = left.filter(u => !own.includes(u))
  let plan = null
  if (SC && CAN_PLAN && !CROSS) {
    plan = await agent(`${common('planner', { words: NO_WORDS })}
You are the planner agent of this round, called once more after the first wave of finders: plan the second and last wave, and decide nothing else. Your plan of the first wave:
${JSON.stringify(SC)}
What the first wave left unfinished, each unit with why:
${own.map(u => `- ${unitText(u)}${u.why ? `, ${u.why}` : ''}: ${((u.bundle && u.bundle.files) || [u.spot && u.spot.file].filter(Boolean)).join(', ')}`).join('\n') || '- none'}
The leads its finders returned, places needing a question of their own:
${leads.map(l => `- ${l.file}${l.line ? `:${l.line}` : ''}: ${l.question}`).join('\n') || '- none'}
The candidates the first wave raised, which the judges settle:
${cands.map(c => `- #${c.index} ${c.file}:${c.line} [${c.angle}] ${c.band}: ${c.summary}`).join('\n') || '- none'}
Return the second wave: questions, each with what would prove it, what would disprove it and the files it starts from, each carried by a code finder beside its angles; and units, an angle over the files it still has to walk. Drop what a candidate above already answers, merge duplicates, and leave out what no file of the change bears on.`,
    { label: 'planner:wave2', phase: 'Unfinished', schema: REPLAN, ...stageOpts('planner') }).catch(() => null)
    if (!plan) log('planner: the second call died; the unfinished units go back as they are')
  }
  const questions = plan ? (plan.questions || []).filter(q => q && q.file && String(q.question || '').trim()).map(asQuestion)
    : leads.map(l => asQuestion({ file: l.file, line: l.line, question: l.question, proves: '', disproves: '', files: [l.file] }))
  const units = plan ? (plan.units || []).filter(u => u && ALL_ANGLES.includes(u.angle) && (u.files || []).length).map((u, i) => ({ angle: u.angle, bundle: filesBundle(u.files, `wave-${i + 1}`), why: u.why }))
    : own.filter(u => !u.spot)
  const spots = plan ? [] : own.filter(u => u.spot).map(u => u.spot)
  log(`second wave: ${plan ? 'the planner planned' : 'no planner, so'} ${questions.length} question${questions.length === 1 ? '' : 's'} and ${units.length} unit${units.length === 1 ? '' : 's'}${rest.length ? `, beside ${rest.length} bound or topic unit${rest.length === 1 ? '' : 's'}` : ''}`)
  return [...waveOf(rest), ...pack([...units, ...shallowUnits, ...[...spots, ...questions, ...shallowSpots].map(spotUnit)]).map(f => named(f, ':unfinished'))]
}
let LEFT = []
let WAVE2 = []
// The thin cells the round returns: each unit still unfinished after the second wave, each unit whose shallow rerun
// came back shallow again, and each lead the second wave did not take; section none where no section owns the file.
const THIN = []
const sectionOfFile = f => SECTIONS.find(s => (s.files || []).includes(f))
const thinCell = (u, why) => {
  const files = u.spot ? [...new Set([u.spot.file, ...(u.spot.files || [])])] : ((u.bundle && u.bundle.files) || [])
  const s = sectionOfFile(files[0])
  return { section: s ? sectionName(s) : 'none', unit: u.spot ? (u.spot.question || (u.spot.bound ? `bound: ${u.spot.what}` : `spot${u.spot.k}`)) : u.topic || u.angle, files, why }
}
if (first.left.length || first.leads.length || first.shallow.length) {
  phase('Unfinished')
  WAVE2 = await replan(first.left, first.leads, cands, first.shallow)
  log(`second wave: ${WAVE2.length} finder${WAVE2.length === 1 ? '' : 's'}: ${WAVE2.map(f => f.label).join(', ')}`)
  const again = collect(WAVE2, await parallel(WAVE2.map(f => () => finderGuarded(f, 'unfinished'))))
  cands.push(...again.fresh)
  LEFT = again.left
  THIN.push(...LEFT.map(u => thinCell(u, u.why || 'left unfinished by the second wave')))
  THIN.push(...again.shallow.filter(u => (u.shallow || 0) >= 2).map(u => thinCell(u, 'shallow twice: no candidate, no settled row, nothing unfinished')))
  // A lead is taken where a second-wave unit or question reads its file.
  const taken = new Set(WAVE2.flatMap(f => f.units.flatMap(u => [u.spot && u.spot.file, ...((u.bundle && u.bundle.files) || [])])).filter(Boolean))
  THIN.push(...first.leads.filter(l => !taken.has(l.file)).map(l => {
    const s = sectionOfFile(l.file)
    return { section: s ? sectionName(s) : 'none', unit: l.question, files: [l.file], why: 'a lead the second wave did not take' }
  }))
}
// args.analyzer_candidates, the project's analyzers run at the head against the merge base before the finders: each
// reaches the judges like a finder's, merged per line.
cands.push(...(A.analyzer_candidates || []).map(c => merge({ ...c, angle: c.angle || 'analyzer' })).filter(Boolean))
// args.test_candidates, ./scripts/test-check's run of a Go change's own tests in setup, what they leave uncovered and
// what they fail to pin: each reaches the judges like an analyzer's, the bands below Warning dropped on a round that
// keeps none.
const TEST_CANDS = (A.test_candidates || []).filter(c => !CRIT_ONLY() || SERIOUS.has(c.band))
if (TEST_CANDS.length < (A.test_candidates || []).length) log(`tests: ${(A.test_candidates || []).length - TEST_CANDS.length} test-check candidate${(A.test_candidates || []).length - TEST_CANDS.length === 1 ? '' : 's'} below Warning dropped on a round keeping Criticals and Warnings alone`)
cands.push(...TEST_CANDS.map(c => merge({ ...c, angle: c.angle || 'tests' })).filter(Boolean))

// No merge agent and no gap wave: merge() above already gives one line one candidate, and the master answers the
// completeness question as it writes the draft, per The draft in skills/review.md.

// The judges, on skills/review-judge/SKILL.md: a Critical, a Warning or a rewrite is run-shaped, and its batch follows the
// proof the judge must build: up to verifier.batch_proven where its finder ran the check and kept the artifact, the
// judge rerunning a proof that exists; verifier.batch_scratch where the judge proves it from scratch. A Missing test, a
// Suggestion and a Nit are read-shaped, by verifier.read_batch. A merged group is one candidate in a batch.
const rewrite = c => /^(refactor|craft)\b/.test(String(c.angle || '')) && c.band === 'Suggestion' && c.fix_kind === 'code'
const needsRun = c => c.band === 'Critical' || c.band === 'Warning' || rewrite(c)
const proven = c => c.run === true && !!String(c.repro_path || '').trim() && !!String(c.evidence || '').trim()
const DISK_MB = 1024
const DISK = what => `Before your first write or worktree, run df -Pm on ${A.scratch} and on the nearest existing directory of ${A.round_dir}: where either shows under ${DISK_MB} MB available, write nothing and return at once, ${what}, starting with "disk:" and the MB free.`
const diskLow = t => /^\s*disk:/i.test(String(t || ''))
let DISK_LOW = ''
const members = g => g.flatMap(c => [c, ...(c.also_at || []).map(m => ({ ...m, failure_scenario: c.failure_scenario, verify_by: c.verify_by }))])
const PROOF = {
  proven: 'Each candidate below is a Critical, a Warning or a rewrite whose finder ran its check and kept the artifact named under it: rerun that artifact at the head and at the merge base, per step 1 of your skill\'s Steps, and build your own check only where it does not reproduce the claim.',
  scratch: 'Each candidate below is a Critical, a Warning or a rewrite no finder artifact proves: build the smallest check that would, per step 1 of your skill\'s Steps, and run it at the head and at the merge base.',
  read: 'Each candidate below is a Missing test, a Suggestion or a Nit: a read of the lines or a grep of the callers settles it, never a mutation or a base run. Read in the head worktree, create no worktree and run nothing that writes.',
}
function judgePrompt(group, k, mode) {
  const run = mode !== 'read'
  const item = c => `Candidate #${c.index}: ${c.file}:${c.line} [${c.angle}]\nSummary: ${c.summary}\nFailure scenario: ${c.failure_scenario}\nCheck named by the finder: ${c.verify_by}\nFinder's band: ${c.band}${c.run ? `\nThe finder ran it. Its evidence: ${c.evidence || ''}${c.repro_path ? `\nIts artifact: ${c.repro_path}` : ''}` : '\nThe finder did not run it.'}${c.also_at && c.also_at.length ? `\nSame root cause, ${c.root_cause}, also at: ${c.also_at.map(m => `#${m.index} ${m.file}:${m.line} [${m.band}] ${m.summary}`).join('; ')}. Run the check once, read each of these lines far enough to say whether the mechanism reaches it, and return a verdict for each under its own number.` : ''}\n${PRIOR(c)}`
  const name = `judge-${k}-${mode}`
  // The bundle diff of the finder that raised the batch, else the whole diff.
  const diffs = FINDER_DIFF.get(group[0].finder) || [A.diff_file].filter(Boolean)
  return `${common('verifier', { tools: run ? undefined : RTOOLS, who: name })}
You are a judge of this round over ${group.length} candidate${group.length === 1 ? '' : 's'} on ${[...new Set(members(group).map(c => c.file))].join(', ')}, never the finder of any of them, and you file no candidate of your own. What you are handed, as *What you are handed* in your skill lists it:
- Your batch, below, each with its index.
- Round directory: ${A.round_dir}. Write your verdicts to ${A.round_dir}/verdicts/${name}.json as {"verdicts": [each in your skill's shape, with its index, angle and verify_by copied from its candidate], "other_bugs": [each other real bug you met, {file, line, summary}]}. Each verdict there carries how, where, tried, head, base and fix as you return them, and an evidence line composed from them exactly as how: <how>; where: <where>; tried: <tried>; head: <head>; base: <base>; fix: <fix>, an empty part left out and no semicolon inside a part.
- Head ${A.sha}, worktree ${A.head_worktree}; merge base ${A.base_sha}, worktree ${A.base_worktree}.${run ? ` Your scratch worktree: git -C ${A.head_worktree} worktree add --detach ${A.scratch}/judge-${k} ${A.sha}, restored between candidates and removed at the end.` : ''}
${diffs.length ? `- The diff your batch's finder read, with its enclosing functions: ${diffs.join(' and ')}.\n` : ''}- ${DESCRIPTION}
${NOTES('verifier') ? `${NOTES('verifier')}\n` : ''}${A.own_pr ? '- This round is the author\'s own: write the patches per fixes.md in your skill\'s folder.\n' : ''}${PROOF[mode]}${run ? ` ${BUILD} Run named tests, never a module sweep.\n${DISK('every candidate PLAUSIBLE, how read, where head only, with that line as its tried')}` : ''}
${group.map(item).join('\n\n')}
Return one verdict per candidate, carrying its number, and under other_bugs every other real bug you met, with its line.`
}
function judgeBatch(group, k, mode, up, hot) {
  if (DISK_LOW) return Promise.resolve(members(group).map(c => unrun(c, `a judge found the disk under the ${DISK_MB} MB floor, ${DISK_LOW}`)))
  // judge:<group>:<proven|scratch|read>, the group its batch's finder read, all for an analyzer's candidate or another
  // bug a judge reported.
  const home = [...FINDERS, ...WAVE2].find(f => f.job === group[0].finder)
  const label = uniq(`judge:${home ? home.group : 'all'}:${mode}${up ? ':up' : ''}`)
  // A read batch on a hot or critical file runs on the judges' own model; the rest on verifier.read_model.
  const tier = mode === 'read' && !up && !hot && VCFG.read_model ? { model: VCFG.read_model } : {}
  const call = () => agent(judgePrompt(group, k, mode), { label, phase: 'Verify', schema: VERDICTS, ...stageOpts('verifier'), ...tier })
  // A judge call that throws runs once more; a second throw ships its batch unrun,
  // each candidate PLAUSIBLE with its check named.
  const why = e => String((e && e.message) || e).slice(0, 120)
  return call().catch(e => { log(`${label} failed, ${why(e)}; it runs once more`); return call() })
    .catch(e => { log(`${label} failed twice, ${why(e)}; its candidates ship unrun`); return { failed: true } })
    .then(r => r && r.failed ? { verdicts: members(group).map(c => unrun(c, 'its judge failed twice')) } : r)
    .then(r => { for (const b of (r && r.other_bugs) || []) OTHER_BUGS.push({ ...b, by: label }); return r })
    .then(r => (r && r.verdicts || []).map(v => {
      const said = v.tried || v.evidence
      if (diskLow(said) && !DISK_LOW) { DISK_LOW = String(said).trim(); log(`disk: a judge found ${DISK_LOW}, under the ${DISK_MB} MB floor; no later judge is dispatched`) }
      if (v.disclosure === true) DISCLOSED.push({ file: v.file, line: v.line, by: label })
      const c = members(group).find(c => c.index === v.index) || group[0]; return { ...v, evidence: evidenceOf(v), angle: c.angle, index: c.index, finder_summary: c.summary }
    }))
    .then(vs => group.some(c => c.also_at) ? [...vs, ...members(group).filter(m => !vs.some(v => v.index === m.index)).map(m => unrun(m, 'the judge of its root cause returned no verdict for this line'))] : vs)
}
const byBandBundleFile = (x, y) => (RANK[x.band] ?? 3) - (RANK[y.band] ?? 3) || String(x.finder ?? '').localeCompare(String(y.finder ?? ''), undefined, { numeric: true })
  || String(x.file).localeCompare(String(y.file)) || x.index - y.index
// A batch holds one finder's candidates, by file, at most size of them, so the diff its judge reads covers each.
function batches(cs, size) {
  const out = []
  for (const c of cs.slice().sort(byBandBundleFile)) {
    const last = out[out.length - 1]
    if (last && last.length < size && last[0].finder === c.finder) last.push(c)
    else out.push([c])
  }
  return out
}
async function escalate(verdicts, reads) {
  if (!VCFG.read_model) return verdicts
  const byIdx = new Map(members(reads).map(c => [c.index, c]))
  const doubt = [...new Set(verdicts.filter(v => v.state === 'PLAUSIBLE' && !v.unrun).map(v => v.index))].map(i => byIdx.get(i)).filter(Boolean).map(({ also_at, ...c }) => c)
  if (!doubt.length || atFloor() || DISK_LOW) return verdicts
  log(`judge: ${doubt.length} read verdict${doubt.length === 1 ? '' : 's'} PLAUSIBLE on ${VCFG.read_model}, judged again on the judges' own model`)
  const again = (await parallel(batches(doubt, RBATCH).map((g, k) => () => judgeBatch(g, `up-${k}`, 'read', true)))).flat().filter(Boolean)
  const settled = new Map(again.filter(v => !v.unrun).map(v => [v.index, v]))
  return verdicts.map(v => settled.get(v.index) || v)
}
// tag names a later wave's verdict files apart, so they never overwrite the first wave's.
async function judgeAll(cs, tag = '') {
  const runs = cs.filter(needsRun), reads = cs.filter(c => !needsRun(c))
  const VMAX = SKIP('verifier') ? 0 : (VCFG.max_agents === undefined ? Infinity : Math.max(0, VCFG.max_agents))
  const runGroups = [...batches(runs.filter(proven), VB_PROVEN).map(g => [g, 'proven']), ...batches(runs.filter(c => !proven(c)), VB_SCRATCH).map(g => [g, 'scratch'])]
    .sort(([x], [y]) => byBandBundleFile(x[0], y[0]))
  // The read batches split by area, never mixed: a candidate on a file the risk table ranks hot, or one a critical
  // bound sits in, is read on the judges' own model; the rest on verifier.read_model.
  const hotRead = c => hotFile(c.file)
  const readGroups = [...batches(reads.filter(hotRead), RBATCH).map(g => [g, true]), ...batches(reads.filter(c => !hotRead(c)), RBATCH).map(g => [g, false])]
  log(`judges on ${RUNS_ON('verifier')}: ${runs.filter(proven).length} with a finder's artifact by up to ${VB_PROVEN}, ${runs.filter(c => !proven(c)).length} to prove from scratch by up to ${VB_SCRATCH}, ${reads.length} read by up to ${RBATCH}: ${runGroups.length + readGroups.length} judges`)
  // A batch holding a Critical or a Warning is dispatched whatever the preset cap and whatever the budget says.
  const mustRun = g => g.some(c => c.band === 'Critical' || c.band === 'Warning')
  const highP = parallel(runGroups.map(([g, mode], k) => () => (k >= VMAX && !mustRun(g))
    ? Promise.resolve(members(g).map(c => unrun(c, `the preset runs ${VMAX} judge${VMAX === 1 ? '' : 's'} and this candidate sat past it`)))
    : (atFloor() && !mustRun(g)) ? Promise.resolve(members(g).map(c => unrun(c))) : judgeBatch(g, `${tag}${1000 + k}`, mode)))
  const lowP = parallel(readGroups.map(([g, hot], k) => () => atFloor() ? Promise.resolve(members(g).map(c => unrun(c))) : judgeBatch(g, `${tag}${k}`, 'read', false, hot)))
    .then(lists => escalate(lists.flat().filter(Boolean), reads.filter(c => !hotRead(c))))
  const [h, l] = await Promise.all([highP, lowP])
  return [...h, ...l].flat().filter(Boolean)
}
const all = cands.length ? await judgeAll(cands) : []
// The judges' other real bugs are judged in the same round: each one on a line no candidate holds becomes a candidate,
// angle reach, banded Warning so a judge runs it, and one more wave of judges settles them by the usual batches. A bug
// that wave's judges report in turn stays on the result for the master; no third wave runs.
const OTHER = []
for (const b of OTHER_BUGS) {
  if (!b || !b.file || !Number.isInteger(b.line) || seen.has(keyOf(b))) continue
  const c = merge({ file: b.file, line: b.line, angle: 'reach', band: 'Warning', summary: b.summary, failure_scenario: b.summary,
    verify_by: `the check that shows it at the head and the merge base; reported by ${b.by}`, checked: false, fix_kind: 'code', run: false, finder: `other:${b.by}` })
  if (c) OTHER.push(c)
}
if (OTHER.length) {
  log(`other bugs: ${OTHER.length} a judge reported on lines no candidate held go to one more wave of judges: ${OTHER.map(keyOf).join(', ')}`)
  all.push(...await judgeAll(OTHER, 'other-'))
}
const kept = all.filter(v => v.state !== 'REFUTED')
// Promotion: a part where a judge confirmed a Critical or a Warning joins the cross-family pass's parts, whatever the
// planner said of it.
const CONFIRMED_FILES = new Set(all.filter(v => v.state === 'CONFIRMED' && SERIOUS.has(v.band)).map(v => v.file))
const CROSS_GROUPS = CROSS ? [] : PARTS.map(p => {
  const files = new Set(p.bundles.flatMap(b => b.files || []))
  return crossGroup(p, [...new Set([...SPOT_FILES, ...CONFIRMED_FILES])].filter(f => files.has(f) || (PARTS.length === 1 && SPOT_FILES.has(f))))
}).filter(g => g.hot.length && g.angles.length)
const refuted = all.filter(v => v.state === 'REFUTED')
const FIND_N = FINDERS.length + WAVE2.length
log(`verified ${all.length}: ${kept.filter(v => v.state === 'CONFIRMED').length} confirmed, ${kept.filter(v => v.state === 'PLAUSIBLE').length} plausible, ${refuted.length} refuted, ${kept.filter(v => v.state === 'UNVERIFIED').length} unverified`)
const ROUND_N = String(PARENT_ROUND || A.round_dir).split('/').filter(Boolean).pop().split('-')[0]
const TITLE = A.claims_title || `Claims: ${A.target} round ${ROUND_N}, ${String(A.sha).slice(0, 9)}, ${A.model || 'the session model'}, ${A.preset || 'standard'} review`
const SHAPE = `${FIND_N === 1 ? 'one finder' : `${FIND_N} finders`}${WAVE2.length ? `, ${WAVE2.length} of them over units an earlier finder left unfinished` : ''}, ${all.length} candidates, ${all.some(v => v.band === 'Critical' || v.band === 'Warning') ? 'the Criticals and Warnings run by their finders and judged by an agent that was not the finder, the rest judged by read' : 'each judged by read by an agent that was not its finder'}${all.filter(v => v.unrun).length ? `, ${all.filter(v => v.unrun).length} unrun with their checks named for the reviewer` : ''}; ${refuted.length} refuted.${LEFT.length ? ` Units left unfinished: ${LEFT.map(unitText).join(', ')}.` : ''}${BLIND ? ' Blind round: PR threads not read, by instruction.' : ''}`
const quote = t => `"${String(t).replace(/["$`\\]/g, '\\$&')}"`
const ASSEMBLE = `./scripts/round assemble ${A.round_dir} --repo ${A.head_worktree} --sha ${A.sha}${A.base_sha ? ` --base ${A.base_sha}` : ''}${A.risk_json ? ` --risk ${A.risk_json}` : ''}${A.blob_url ? ` --url ${A.blob_url}` : ''} --title ${quote(TITLE)} --shape ${quote(SHAPE)}${A.own_pr ? ' --own-pr yes' : ''} --evidence yes${A.combined === true ? ' --combined yes' : ''}`

// The runner ends after the judges: the master, the session or the orchestrator, runs this
// command, writes the draft per skills/review-comment.md and the overview per review/overview.md, and runs
// ./scripts/round check with --private args.private_names, where setup wrote one, and ./scripts/prose-check.py over
// them, per The draft in skills/review.md.
const RESULT = { target: A.target, sha: A.sha, finders: FIND_N, waves: { first: FINDERS.length, unfinished: WAVE2.length }, skipped, candidates: all.length, kept: kept.length, refuted: refuted.length,
  confirmed: kept.filter(v => v.state === 'CONFIRMED').length, plausible: kept.filter(v => v.state === 'PLAUSIBLE').length, unverified: kept.filter(v => v.state === 'UNVERIFIED').length,
  assemble: ASSEMBLE, shape: SHAPE, ...(PARENT_ROUND ? { parent_round: PARENT_ROUND, critical_pass: A.critical_pass || 1 } : {}),
  // The cross-family pass the master runs after the round, per review/critical-pass.md: the groups it reruns and whether
  // grouped bounds join them; absent where neither exists, so the round gets no pass.
  ...(!CROSS && (CROSS_GROUPS.length || BOUND_JOBS.length) ? { cross_family: { groups: CROSS_GROUPS, bounds: BOUND_JOBS.length > 0 } } : {}),
  ...(THIN.length ? { thin: THIN } : {}),
  ...(LEFT.length ? { unfinished: LEFT.map(u => `${unitText(u)}${u.why ? ` (${u.why})` : ''}`) } : {}), ...(OTHER_BUGS.length ? { other_bugs: OTHER_BUGS } : {}),
  sweep: `./scripts/round-sweep.sh ${A.head_worktree} ${A.scratch}` }
// A disclosure stops the round's draft, per Disclosures and older defects: nothing is drafted for the author, and the
// finding goes to the user alone at the top of the handover with no repro steps; round assemble exits 3 on it too.
if (DISCLOSED.length) {
  log(`disclosure: ${DISCLOSED.map(d => `${d.file}:${d.line} by ${d.by}`).join(', ')}; no draft, and the finding goes to the user first`)
  return { ...RESULT, stopped: 'disclosure', disclosure: DISCLOSED }
}
if (DISK_LOW) {
  log(`round stopped: the disk is under the ${DISK_MB} MB floor, ${DISK_LOW}; free space, then resume this run with args.disk_retry raised by one, since an unchanged prompt replays the stage's cached disk answer`)
  return { ...RESULT, stopped: `disk under ${DISK_MB} MB: ${DISK_LOW}` }
}
log(`round closed: the master runs ${ASSEMBLE}, then writes the draft and the overview; sweep its worktrees with ./scripts/round-sweep.sh ${A.head_worktree} ${A.scratch}`)
return { ...RESULT, stopped: null }

