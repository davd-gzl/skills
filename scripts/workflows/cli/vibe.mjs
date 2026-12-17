// run-local.mjs's vibe stages: each runs as Mistral's `vibe -p --auto-approve`, always under the sandbox, on the
// Mistral key vibe keeps in the keyring, read here and passed in as MISTRAL_API_KEY; --model is a vibe model such as
// mistral-large-4-0 and --variants its thinking levels, low,medium,high there. Each stage's export.json, its cost
// included, and its session journal land in <round dir>/vibe/.
//
// The sandbox shows what view.mjs beside this file shows a stage on another provider's model.
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import view from './view.mjs'

export default function vibe({ A, ROOT, ROUND, DIRS, OUT, under, inOut, home, say, bin }) {
  const source = A.source_only === true
  const VIEW = source ? ['--empty', ROOT, ...OUT.flatMap(dir => ['--rw', dir])]
    : view({ A, ROOT, DIRS, OUT, under, inOut, who: 'vibe' })
  // vibe keeps its key in the keyring, which the sandbox hides.
  if (!process.env.MISTRAL_API_KEY) {
    try {
      process.env.MISTRAL_API_KEY = execFileSync(path.join(path.dirname(bin), 'python3'),
        ['-I', '-c', 'import keyring; print(keyring.get_password("ai.mistral.vibe", "MISTRAL_API_KEY") or "")'], { encoding: 'utf8' }).trim()
    } catch { console.error('run-local: no keyring to read vibe\'s key from; set MISTRAL_API_KEY'); process.exit(2) }
  }
  // A vibe stage keeps its sessions in a home of its own in the scratch, which outlives the sandbox's, so a resume finds them.
  const vibeHome = label => { const d = path.join(path.resolve(A.scratch), `.vibe-home-${label.replace(/[^\w.-]/g, '_')}`); fs.mkdirSync(d, { recursive: true }); return d }
  let runs = 0
  return {
    env: label => ({ ...process.env, VIBE_HOME: vibeHome(label) }),
    // The whole view, the tool's environment and the Python it was built on last, uv's own where uv installed one: a
    // vibe on the system's Python, or one pip or pipx installed, has no uv directory, which the sandbox would refuse.
    box: () => [...VIEW, '--ro', path.dirname(path.dirname(bin)), ...(fs.existsSync(home('.local/share/uv/python')) ? ['--ro', home('.local/share/uv/python')] : []),
      '--env', 'MISTRAL_API_KEY', '--env', 'VIBE_HOME'],
    async call({ model, variant, label, body, run, stopped }) {
      let session = '', text = '', errors = [], cost, usage, r
      say(`start ${label} on ${model}${variant ? ' at ' + variant : ''}`)
      // A 502 from Mistral, or a connection it drops, ends the call vibe is in and not the session it journals, so the
      // stage resumes that session after the wait Mistral's error glossary asks for, 30 s and then doubled, three times,
      // before it counts as died. The model and thinking level are the session's own on a resume.
      for (let tries = 0; ; tries++) {
        const out = path.join(ROUND, 'vibe', `${label}-${++runs}`)
        r = await run(['-p', ...(tries ? ['--resume', session] : ['--model', model, ...(variant ? ['--thinking', variant] : [])]),
          '--auto-approve', '--output', 'json', '--output-dir', out,
          ...(source ? ['--disabled-tools', '*'] : DIRS.flatMap(d => ['--add-dir', d]))],
          tries ? 'Your last call failed on a server error. Carry on from where you stopped and finish the task as first given, ending on the answer it asks for.' : body)
        errors = []
        let entries = []; try { entries = JSON.parse(r.out) } catch { errors.push(r.out.trim().slice(-300)) }
        const last = [...entries].reverse().find(e => e.role === 'assistant')
        text = last ? (last.content || []).map(c => c.text || '').join('') : ''
        let x = {}; try { x = JSON.parse(fs.readFileSync(path.join(out, 'export.json'), 'utf8')) } catch {}
        session = x.session_id || session
        // vibe writes cost_usd 0 for a model its catalog prices at nothing, whatever it spent, so a zero over real tokens
        // is no price: the stage's cost stays unknown and its token usage is recorded instead.
        const tokens = x.usage && typeof x.usage === 'object' ? x.usage : null
        if (tokens) usage = Object.fromEntries(Object.entries(tokens).filter(([, n]) => typeof n === 'number')
          .map(([k, n]) => [k, ((usage || {})[k] || 0) + n]))
        if (typeof x.cost_usd === 'number' && (x.cost_usd > 0 || !(tokens && tokens.total_tokens > 0))) cost = (cost || 0) + x.cost_usd
        if (x.error) errors.push(JSON.stringify(x.error).slice(0, 300))
        if (r.code === 0 && !x.error) break
        if (!/raw_status_code': 5\d\d|Server disconnected/.test(JSON.stringify(x.error || '') + r.err) || !session || tries === 3) break
        say(`${label}: Mistral answered a server error; resuming ${session} in ${30 << tries} s`)
        await new Promise(res => setTimeout(res, 30000 << tries))
        if (stopped()) break
      }
      return { r, session, text, cost, usage, errors }
    },
  }
}
