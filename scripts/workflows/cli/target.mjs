// The configured stage wins, then Claude model routing, then the launcher's default.
export const DEFAULT_HARNESS = 'opencode'
export const SUPPORTED_HARNESSES = ['opencode', 'claude', 'vibe', 'codex']

export function resolveTarget(opts, defaultModel, fallback = DEFAULT_HARNESS) {
  const model = opts.model || defaultModel
  const harness = opts.harness || (model ? (/^claude-/.test(model) ? 'claude' : fallback) : null)
  return { model, harness }
}
