import assert from 'node:assert/strict'
import test from 'node:test'
import { resultFromEvents } from '../workflows/cli/codex.mjs'

const events = (...lines) => lines.map(line => JSON.stringify(line)).join('\n')
const message = text => ({ type: 'item.completed', item: { type: 'agent_message', text } })

test('the Codex adapter retains its last completed answer and usage', () => {
  const usage = { input_tokens: 123, cached_input_tokens: 45, output_tokens: 8 }
  const result = resultFromEvents(events(
    { type: 'thread.started', thread_id: 'fixture' },
    message('Working on the fixture'),
    message(' {"candidates":[]} '),
    { type: 'turn.completed', usage },
  ))
  assert.deepEqual(result, { session: 'fixture', text: '{"candidates":[]}', usage, errors: [] })
})

test('the Codex adapter retains turn-reported model and effort when available', () => {
  const result = resultFromEvents(events(
    { type: 'turn.started', model: 'gpt-6.2-sol', reasoning_effort: 'high' },
    message('Done'),
    { type: 'turn.completed', usage: {} },
  ))
  assert.equal(result.servedModel, 'gpt-6.2-sol')
  assert.equal(result.servedEffort, 'high')
})

test('partial, failed and malformed runs never return an answer', () => {
  for (const output of [
    events(message('Partial')),
    events(message('Partial'), { type: 'turn.failed', error: { message: 'failed' } }),
    events(message('Partial'), { type: 'turn.completed' }) + '\n{',
    events(message('  '), { type: 'turn.completed' }),
    events(message(1), { type: 'turn.completed' }),
    events({ type: 'turn.completed' }, message('Late')),
  ]) {
    const result = resultFromEvents(output)
    assert.equal(result.text, '')
    assert.ok(result.errors.length)
  }
})
