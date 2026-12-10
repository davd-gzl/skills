// run-local.mjs's claude stages: each runs as `claude -p` on the Claude account claude is signed in to, or on
// ANTHROPIC_API_KEY where it is set, which then bills that key instead, at the stage's own effort, with settings, hooks, MCP and slash commands off, Bash and the file tools its only tools, all allowed,
// and every rule the generated opencode config denies passed as --disallowedTools; --variants does not apply there.
// Every `claude -p` stage runs with no GitHub token, gh config, SSH agent or git credential.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

export default function claude({ argv, permission, DIRS, home, login, say, bin }) {
  // --keep-transcripts, for a measurement run without --sandbox: each stage keeps its session, so what a finder opened
  // can be read back from the session the round's models.json names; a review run keeps none. run-local.mjs refuses
  // it beside --sandbox.
  const KEEP = argv.includes('--keep-transcripts')
  // The generated config's denials, one Bash rule each.
  const DENIED = Object.entries(permission.bash).filter(([, r]) => r === 'deny').map(([p]) => `Bash(${p})`)
  // An empty gh config and the copy of claude's config, removed when the run ends.
  const NOCREDS = fs.mkdtempSync(path.join(os.tmpdir(), 'run-local-nocreds-'))
  process.on('exit', () => fs.rmSync(NOCREDS, { recursive: true, force: true }))
  const configCopy = p => {
    if (!fs.existsSync(home(p))) return []
    const copy = path.join(NOCREDS, path.basename(p))
    if (!fs.existsSync(copy)) fs.copyFileSync(home(p), copy)
    return ['--file', `${copy}:${p}`]
  }
  // The launching session's own markers stay out, so each stage starts as a session of its own, and so do the usual
  // routes to a credential git or gh could publish with: the tokens, the gh config and keyring, the global git config
  // and its credential helper, the SSH agent and key files. Outside the sandbox this stops a stage reaching one by
  // accident, never one that goes looking: the files stay readable as the user.
  const ENV = Object.fromEntries(Object.entries(process.env).filter(([k]) => !k.startsWith('CLAUDECODE') &&
    !/ASKPASS|^VSCODE_GIT/.test(k) && !['CLAUDE_CODE_ENTRYPOINT', 'GH_TOKEN', 'GITHUB_TOKEN', 'SSH_AUTH_SOCK', 'MISTRAL_API_KEY', 'XDG_RUNTIME_DIR'].includes(k)))
  Object.assign(ENV, { GH_CONFIG_DIR: NOCREDS, GIT_CONFIG_GLOBAL: '/dev/null', DBUS_SESSION_BUS_ADDRESS: 'disabled:',
    GIT_SSH_COMMAND: 'ssh -F /dev/null -o IdentityFile=none -o IdentitiesOnly=yes -o BatchMode=yes', GIT_TERMINAL_PROMPT: '0' })
  return {
    // Claude takes the stage's effort, never a variant.
    takesEffort: true,
    env: () => ENV,
    // claude's config holds the MCP servers and tool grants every later session obeys, so a stage gets a copy of it.
    shown: () => ['--ro', bin, '--env', 'ANTHROPIC_API_KEY', ...login('.claude/.credentials.json'), ...configCopy('.claude.json')],
    async call({ model, label, body, opts, run }) {
      const errors = []
      say(`start ${label} on ${model}${opts.effort ? ' at ' + opts.effort : ''}`)
      const r = await run(['-p', '--model', model, ...(opts.effort ? ['--effort', opts.effort] : []), '--output-format', 'json',
        ...(KEEP ? [] : ['--no-session-persistence']), '--setting-sources', '', '--strict-mcp-config', '--disable-slash-commands',
        '--tools', 'Bash,Read,Write,Edit,Glob,Grep', '--allowedTools', 'Bash,Read,Write,Edit,Glob,Grep',
        '--add-dir', ...DIRS, '--disallowedTools', ...DENIED], body)
      let e = {}; try { e = JSON.parse(r.out) } catch { errors.push(r.out.trim().slice(-300)) }
      if (e.is_error) errors.push(String(e.result || e.subtype).slice(0, 300))
      return { r, session: e.session_id || '', text: e.result || '', cost: e.total_cost_usd, errors }
    },
  }
}
