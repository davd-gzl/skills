import { createHash } from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'
import view from './view.mjs'

const modelKey = /^[A-Z][A-Z0-9_]*_API_KEY$/
const publishingKey = /^(?:GIT|GH_|SSH_|KEYRING_|CI_|DOCKER_|NPM_|AWS_|GCP_|AZURE_|SLACK_|DISCORD_|GLAB_|BITBUCKET_|PYPI_|TWINE_)/

export default function createAdapter({ spec, A, ROOT, DIRS, OUT, under, inOut, say, who, phase, reviewTrees = [] }) {
  const { argv, env: keys = [] } = spec || {}
  if (!Array.isArray(argv) || !argv.length || argv.some(arg => typeof arg !== 'string' || arg.includes('\0')) || !path.isAbsolute(argv[0])) {
    throw new Error(`${who} adapter needs an absolute executable in argv[0]`)
  }
  if (!Array.isArray(keys) || keys.some(key => typeof key !== 'string' || !modelKey.test(key) || publishingKey.test(key))) {
    throw new Error(`${who} adapter env takes only model API key variable names`)
  }
  const bin = fs.realpathSync(argv[0])
  if (!fs.statSync(bin).isFile()) throw new Error(`${who} adapter must be a regular executable`)
  fs.accessSync(bin, fs.constants.X_OK)
  if (A.private_names) {
    const list = path.resolve(ROOT, A.private_names)
    if (fs.existsSync(list) && fs.realpathSync(list) === bin) throw new Error(`${who} adapter cannot open the private-names list`)
  }
  const localPaths = value => {
    const absolute = path.resolve(ROOT, value)
    return fs.existsSync(absolute) ? [absolute, fs.realpathSync(absolute)] : [absolute]
  }
  const reviewDirs = [A.head_worktree, A.base_worktree, A.head_nocomments, A.scratch, A.round_dir, ...reviewTrees, ...OUT]
    .filter(Boolean).flatMap(localPaths)
  const insideReview = value => localPaths(value).some(file => reviewDirs.some(dir => under(dir, file)))
  if (insideReview(argv[0])) throw new Error(`${who} adapter executable must be outside review worktrees and output directories`)
  for (const arg of argv.slice(1)) {
    const assigned = /^--?[^=]+=([^]*)$/.exec(arg)
    if (arg && (insideReview(arg) || (assigned?.[1] && insideReview(assigned[1])))) {
      throw new Error(`${who} adapter arguments must use dependencies outside review worktrees and output directories`)
    }
  }

  const mounts = view({ A, ROOT, DIRS, OUT, under, inOut, who })
  const cacheIdentity = createHash('sha256').update(JSON.stringify([1, argv, keys, bin])).update(fs.readFileSync(bin)).digest('hex')
  const secrets = [...new Set(keys.map(key => process.env[key]).filter(Boolean)
    .flatMap(secret => [secret, JSON.stringify(secret).slice(1, -1)]))]
  const redact = value => secrets.reduce((out, secret) => out.split(secret).join('[redacted]'), String(value || ''))
  return {
    bin, takesEffort: true, cacheIdentity,
    env: () => process.env,
    box: () => [...mounts, '--ro', bin, ...keys.flatMap(key => ['--env', key])],
    async call({ model, label, body, opts, run }) {
      const effort = opts.effort
      say(`start ${label} on ${model}${effort ? ' at ' + effort : ''}`)
      const reply = await run(argv.slice(1), JSON.stringify({ model, effort, label, phase: phase || opts.phase, prompt: body }) + '\n')
      const r = { code: reply.code, err: redact(reply.err) }
      let response
      try { response = JSON.parse(reply.out, (_, value) => typeof value === 'string' ? redact(value) : value) } catch {
        return { r, text: '', errors: ['adapter did not return a JSON object'] }
      }
      if (!response || typeof response !== 'object' || Array.isArray(response) || typeof response.text !== 'string' || !response.text.trim()) {
        return { r, text: '', errors: ['adapter response needs nonempty text'] }
      }
      return {
        r, text: response.text.trim(), errors: [],
        servedModel: typeof response.model === 'string' ? response.model.trim() : undefined,
        servedEffort: typeof response.effort === 'string' ? response.effort.trim() : undefined,
        usage: response.usage && typeof response.usage === 'object' && !Array.isArray(response.usage) ? response.usage : undefined,
        cost: Number.isFinite(response.cost) && response.cost >= 0 ? response.cost : undefined,
      }
    },
  }
}
