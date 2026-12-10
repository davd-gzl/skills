// run-local.mjs's opencode stages, the default --harness: each runs as `opencode run --auto` as the review-stage agent
// of a generated config, so --auto approves only what that config does not deny.
import fs from 'node:fs'
import path from 'node:path'

export default function opencode({ permission, ROUND, login, say, bin }) {
  const CONFIG = path.join(ROUND, 'run-local.opencode.json')
  fs.writeFileSync(CONFIG, JSON.stringify({ $schema: 'https://opencode.ai/config.json',
    agent: { 'review-stage': { description: 'one stage of a review round; publishes nothing', mode: 'primary', permission } } }, null, 1))
  return {
    env: () => ({ ...process.env, OPENCODE_CONFIG: CONFIG }),
    shown: () => ['--ro', bin, '--env', 'OPENCODE_CONFIG', ...login('.local/share/opencode/auth.json')],
    async call({ model, variant, label, body, run }) {
      let session = '', text = ''
      const errors = []
      say(`start ${label} on ${model}${variant ? '#' + variant : ''}`)
      const r = await run(['run', '--standalone', '--format', 'json', '--auto', '--agent', 'review-stage',
        '-m', variant ? `${model}#${variant}` : model, '--title', `review ${label}`, body])
      for (const line of r.out.split('\n')) {
        if (!line.trim()) continue
        let e; try { e = JSON.parse(line) } catch { continue }
        session = session || e.sessionID || ''
        if (e.type === 'text' && e.part && e.part.text) text = e.part.text
        if (e.type === 'error') errors.push(JSON.stringify(e.error || e).slice(0, 300))
      }
      return { r, session, text, errors }
    },
  }
}
