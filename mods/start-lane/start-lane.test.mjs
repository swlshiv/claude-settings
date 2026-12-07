// Pins for start-lane. Run: node mods/start-lane/start-lane.test.mjs  (stdlib only)
// Seams the mod exposes (hooks/register.mjs): START_KEYS, buildStartArgs, resultText, startLane, register.
// register is driven through its real session.start and tool.run hooks. $.mcp.call is a stand-in that records
// each call, so no host is needed.
// The tool.run answer is { result: <string> }, the shape ToolCallResult declares in the API types
// (plugin-authoring types/claude-code.d.ts). Whether the desktop app accepts that shape is unmeasured.
import assert from 'node:assert/strict'
import { START_KEYS, buildStartArgs, resultText, startLane, register } from './hooks/register.mjs'

const r1 = []
async function test(name, fn) {
  try {
    await fn()
    r1.push(`PASS ${name}`)
  } catch (e) {
    r1.push(`FAIL ${name}: ${String(e && e.message ? e.message : e).split('\n')[0]}`)
  }
}

const text = s => ({ type: 'text', text: s })

// A stand-in for $.mcp.call. Each call is recorded; reply is a value, or a function that returns or throws.
function recorder(reply) {
  const calls = []
  const call = async (server, tool, args) => {
    calls.push({ server, tool, args })
    return typeof reply === 'function' ? reply(calls.length) : reply
  }
  return { call, calls }
}

// The hooks register() attaches, keyed by event. on(event, hook) or on(event, matcher, hook).
function hooksOf(registerFn) {
  const hooks = { 'session.start': [], 'tool.run': [] }
  registerFn((event, matcherOrHook, maybeHook) => {
    const hook = maybeHook === undefined ? matcherOrHook : maybeHook
    const matcher = maybeHook === undefined ? undefined : matcherOrHook
    hooks[event].push({ matcher, hook })
  })
  return hooks
}

// All twelve start inputs, each with a value of its own.
const SAMPLE = {
  title: 'Lane A',
  prompt: 'do it',
  background: 'bg',
  context: 'ctx',
  use_worktree: true,
  branch_name: 'lane/a',
  source_branch: 'main',
  model: 'haiku',
  effort: 'low',
  name: 'a',
  permission_mode: 'default',
  wake_when_done: false,
}

await test('buildStartArgs: the twelve start keys pass with their values; any other key is dropped', () => {
  assert.equal(START_KEYS.length, 12, `START_KEYS holds ${START_KEYS.length} keys, want 12`)
  const args = buildStartArgs({ ...SAMPLE, bogus: 'x', tools: ['Bash'], cwd: '/tmp' })
  assert.deepEqual(Object.keys(args).sort(), [...START_KEYS, 'initiation'].sort(), 'a key outside the twelve reached the call')
  for (const k of START_KEYS) assert.equal(args[k], SAMPLE[k], `${k} was not passed through`)
})

await test('buildStartArgs: a key the input leaves undefined is not sent, and an empty input sends only initiation', () => {
  const args = buildStartArgs({ title: 'T', prompt: undefined })
  assert.ok(!Object.prototype.hasOwnProperty.call(args, 'prompt'), 'an undefined key was sent')
  assert.deepEqual(buildStartArgs({}), { initiation: 'user_asked' }, 'an empty input sent more than initiation')
})

await test('buildStartArgs: initiation is user_asked whatever the input says', () => {
  assert.equal(buildStartArgs({ ...SAMPLE, initiation: 'own_initiative' }).initiation, 'user_asked', 'an input initiation reached the call')
  assert.equal(buildStartArgs(undefined).initiation, 'user_asked', 'no input left initiation unset')
})

await test('startLane: one call to ccd_session start_session, with initiation user_asked; the app text comes back', async () => {
  const rec = recorder({ content: [text('Started local_abc')], isError: false })
  const out = await startLane(rec.call, { ...SAMPLE, extra: 1 })
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
  assert.equal(rec.calls[0].server, 'ccd_session', 'the call went to another server')
  assert.equal(rec.calls[0].tool, 'start_session', 'the call went to another tool')
  assert.equal(rec.calls[0].args.initiation, 'user_asked', 'the call did not carry initiation user_asked')
  assert.equal(out, 'Started local_abc', 'the app text did not come back')
})

await test('startLane: a refusal comes back as the app wrote it, and the start is not retried', async () => {
  const refusal = "Not started: The user is working over Remote Control, and this turn didn't begin with a message from them."
  const rec = recorder({ content: [text(refusal)], isError: false })
  const out = await startLane(rec.call, SAMPLE)
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1 (a refusal was retried)`)
  assert.equal(out, refusal, 'the refusal text did not come back verbatim')
})

await test('startLane: an error result comes back as its text, one call', async () => {
  const rec = recorder({ content: [text('Session start failed: lane limit reached')], isError: true })
  const out = await startLane(rec.call, SAMPLE)
  assert.equal(typeof out, 'string', 'the answer is not a string')
  assert.equal(out, 'Session start failed: lane limit reached', 'the error text did not come back')
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
})

await test('startLane: a thrown error comes back as text and never throws; one call', async () => {
  const rec = recorder(() => { throw new Error('socket closed') })
  let out
  try {
    out = await startLane(rec.call, SAMPLE)
  } catch (e) {
    assert.fail(`startLane threw: ${e.message}`)
  }
  assert.equal(out, 'start_lane: the start failed: socket closed', 'the thrown error did not come back as text')
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1 (a thrown error was retried)`)
})

await test('resultText: the text blocks join with a newline; other blocks are skipped', () => {
  assert.equal(resultText({ content: [text('a'), { type: 'image', data: 'x' }, text('b')] }), 'a\nb', 'the text blocks are not joined as lines')
  assert.equal(resultText({}), '', 'a result with no content gave text')
})

await test('register: the tool.run hook is on start_lane and answers an object whose result is the app text', async () => {
  const h = hooksOf(register)['tool.run'][0]
  assert.equal(h.matcher.tool, 'mcp__start-lane__start_lane', 'the hook is not on start_lane')
  const rec = recorder({ content: [text('Started local_x')], isError: false })
  const out = await h.hook({ mcp: { call: rec.call } }, { input: { ...SAMPLE } })
  assert.ok(out && typeof out === 'object' && !Array.isArray(out), 'the answer is not an object')
  assert.equal(typeof out.result, 'string', 'the answer result is not a string')
  assert.equal(out.result, 'Started local_x', 'the answer result is not the app text')
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
})

await test('register: the tool.run hook starts with initiation user_asked, whatever the input says', async () => {
  const h = hooksOf(register)['tool.run'][0]
  const rec = recorder({ content: [text('ok')], isError: false })
  await h.hook({ mcp: { call: rec.call } }, { input: { title: 'T', initiation: 'own_initiative', bogus: 1 } })
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
  assert.equal(rec.calls[0].args.initiation, 'user_asked', 'the hook sent an input initiation')
  assert.ok(!('bogus' in rec.calls[0].args), 'a key outside the twelve reached the call')
})

await test('register: session.start registers start_lane with the twelve start inputs and no initiation', async () => {
  const defs = []
  const $ = { tool: { register: async d => { defs.push(d) } } }
  await hooksOf(register)['session.start'][0].hook($, {}, e => e)
  assert.equal(defs.length, 1, `registered tools: ${defs.length}, want 1`)
  const d = defs[0]
  assert.equal(d.name, 'start_lane', 'the tool name is not start_lane')
  assert.equal(d.isDeferred, false, 'the tool is deferred')
  assert.equal(d.inputSchema.additionalProperties, false, 'the input schema allows other keys')
  assert.deepEqual(Object.keys(d.inputSchema.properties).sort(), [...START_KEYS].sort(), 'the input properties are not the twelve start keys')
  assert.equal(d.inputSchema.properties.use_worktree.type, 'boolean', 'use_worktree is not a boolean input')
})

const r1Failed = r1.filter(r => r.startsWith('FAIL')).length
console.log(r1.join('\n'))
console.log(`start-lane pins: ${r1.length - r1Failed} pass, ${r1Failed} fail of ${r1.length}`)
if (r1Failed || r1.length === 0) process.exitCode = 1
