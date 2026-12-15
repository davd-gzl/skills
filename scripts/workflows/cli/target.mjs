// An explicit stage or adapter wins over model-name routing for built-in harnesses.
export const DEFAULT_HARNESS = 'opencode'
export const SUPPORTED_HARNESSES = ['opencode', 'claude', 'vibe', 'codex']

export function resolveTarget(opts, defaultModel, fallback = DEFAULT_HARNESS) {
  const model = opts.model || defaultModel
  const onClaude = model && SUPPORTED_HARNESSES.includes(fallback) && /^claude-/.test(model)
  const harness = opts.harness || (model ? (onClaude ? 'claude' : fallback) : null)
  return { model, harness }
}
