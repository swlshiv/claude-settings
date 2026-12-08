// Pins for start-lane. Run: node mods/start-lane/start-lane.test.mjs  (stdlib only)
// Seams the mod exposes (hooks/register.mjs): START_KEYS, buildStartArgs, resultText, startLane, startLaneResult,
// SUBAGENT_DENY, register. register is driven through its real session.start and tool.run hooks. $.mcp.call is a stand-in that
// records each call, so no host is needed.
// The tool.run answer is { result: <string> } for a started session and { deny: <string> } for an error, a refusal
// or a thrown call. Whether the desktop app accepts that shape is unmeasured.
import assert from 'node:assert/strict'
import * as reg from './hooks/register.mjs'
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

// startLaneResult is read through the namespace, so a build without it fails its cases on this assert, not at link time.
async function resultOf(call, input) {
  assert.equal(typeof reg.startLaneResult, 'function', 'startLaneResult is not exported from hooks/register.mjs')
  return reg.startLaneResult(call, input)
}

// The text a thrown call comes back as: the message, then the guidance the Coordinator reads before a second call.
const THREW = 'start_lane: the call threw: socket closed. A session may have started; check the session list before you call again.'

// The app's refusal text, as the app writes it.
const REFUSAL = "Not started: The user is working over Remote Control, and this turn didn't begin with a message from them."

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

// What a tool.run hook gets for one start_lane call: the envelope keys, with the tool's arguments beside them.
// The main loop's event carries no agentId; a subagent's event does (see the subagent case).
const ENVELOPE_KEYS = ['tool', 'tool_use_id', 'consent', 'agentId', 'requestMeta']
const eventOf = args => ({ tool: 'mcp__start-lane__start_lane', tool_use_id: 'x', consent: true, requestMeta: {}, ...args })

// The arguments one start call sent for a tool.run event: every start input reaches the call with its value, and no envelope key does.
function assertArgsFromEvent(args) {
  for (const k of START_KEYS) assert.equal(args[k], SAMPLE[k], `${k} did not reach the call from the event`)
  for (const k of ENVELOPE_KEYS) assert.ok(!(k in args), `envelope key ${k} reached the call`)
}

await test('buildStartArgs: the twelve start keys pass with their values; any other key is dropped', () => {
  assert.equal(START_KEYS.length, 12, `START_KEYS holds ${START_KEYS.length} keys, want 12`)
  const args = buildStartArgs({ ...SAMPLE, bogus: 'x', tools: ['Bash'], cwd: '/tmp' })
  assert.deepEqual(Object.keys(args).sort(), [...START_KEYS, 'initiation'].sort(), 'a key outside the twelve reached the call')
  for (const k of START_KEYS) assert.equal(args[k], SAMPLE[k], `${k} was not passed through`)
})

await test('buildStartArgs: a key the input leaves undefined is not sent; an empty input sends only the forced worktree and initiation', () => {
  const args = buildStartArgs({ title: 'T', prompt: undefined })
  assert.ok(!Object.prototype.hasOwnProperty.call(args, 'prompt'), 'an undefined key was sent')
  assert.deepEqual(buildStartArgs({}), { use_worktree: true, initiation: 'user_asked' }, 'an empty input sent more than use_worktree and initiation')
  assert.equal(buildStartArgs({ use_worktree: false }).use_worktree, true, 'use_worktree false reached the call (the worktree is forced)')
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
  const res = await resultOf(recorder({ content: [text('Started local_abc')], isError: false }).call, SAMPLE)
  assert.equal(res.text, 'Started local_abc', 'startLaneResult did not give the app text')
  assert.equal(res.isError, false, 'a started session is isError')
})

await test('startLane: a refusal comes back as the app wrote it, and the start is not retried', async () => {
  const refusal = "Not started: The user is working over Remote Control, and this turn didn't begin with a message from them."
  const rec = recorder({ content: [text(refusal)], isError: false })
  const out = await startLane(rec.call, SAMPLE)
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1 (a refusal was retried)`)
  assert.equal(out, refusal, 'the refusal text did not come back verbatim')
  const res = await resultOf(recorder({ content: [text(refusal)], isError: false }).call, SAMPLE)
  assert.equal(res.isError, true, 'a "Not started:" refusal with isError false is not isError')
})

await test('startLane: an error result comes back as its text, one call', async () => {
  const rec = recorder({ content: [text('Session start failed: lane limit reached')], isError: true })
  const out = await startLane(rec.call, SAMPLE)
  assert.equal(typeof out, 'string', 'the answer is not a string')
  assert.equal(out, 'Session start failed: lane limit reached', 'the error text did not come back')
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
  const res = await resultOf(recorder({ content: [text('Session start failed: lane limit reached')], isError: true }).call, SAMPLE)
  assert.equal(res.isError, true, 'a result the app marks isError is not isError')
})

await test('startLane: a thrown error comes back as text and never throws; one call', async () => {
  const rec = recorder(() => { throw new Error('socket closed') })
  let out
  try {
    out = await startLane(rec.call, SAMPLE)
  } catch (e) {
    assert.fail(`startLane threw: ${e.message}`)
  }
  assert.equal(out, THREW, 'the thrown error did not come back as the call-threw text')
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1 (a thrown error was retried)`)
  const res = await resultOf(recorder(() => { throw new Error('socket closed') }).call, SAMPLE)
  assert.equal(res.isError, true, 'a thrown call is not isError')
})

await test('resultText: the text blocks join with a newline; other blocks are skipped', () => {
  assert.equal(resultText({ content: [text('a'), { type: 'image', data: 'x' }, text('b')] }), 'a\nb', 'the text blocks are not joined as lines')
  assert.equal(resultText({}), '', 'a result with no content gave text')
})

// The tool.run answer per kind of start. A started session answers { result }; an error, a refusal or a thrown call
// answers { deny }. The first row is the started session, the green control for the other three.
const RUN_ROWS = [
  { name: 'register: the tool.run hook is on start_lane and answers an object whose result is the app text', want: 'result',
    reply: { content: [text('Started local_x')], isError: false }, text: 'Started local_x' },
  { name: 'register: the tool.run hook answers { deny } with the app text when the result is isError', want: 'deny',
    reply: { content: [text('Session start failed: lane limit reached')], isError: true },
    text: 'Session start failed: lane limit reached' },
  { name: 'register: the tool.run hook answers { deny } when a "Not started:" refusal comes with isError false', want: 'deny',
    reply: { content: [text(REFUSAL)], isError: false }, text: REFUSAL },
  { name: 'register: the tool.run hook answers { deny } with the call-threw text when the call throws', want: 'deny',
    reply: () => { throw new Error('socket closed') }, text: THREW },
]

for (const row of RUN_ROWS) {
  await test(row.name, async () => {
    const h = hooksOf(register)['tool.run'][0]
    assert.equal(h.matcher.tool, 'mcp__start-lane__start_lane', 'the hook is not on start_lane')
    const rec = recorder(row.reply)
    const out = await h.hook({ mcp: { call: rec.call } }, eventOf(SAMPLE))
    assert.ok(out && typeof out === 'object' && !Array.isArray(out), 'the answer is not an object')
    if (row.want === 'result') {
      assert.equal(typeof out.result, 'string', 'the answer result is not a string')
      assert.equal(out.result, row.text, 'the answer result is not the app text')
    } else {
      assert.equal(typeof out.deny, 'string', 'the answer is not { deny: text }')
      assert.equal(out.deny, row.text, 'the deny text is not the app text')
    }
    assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
    assertArgsFromEvent(rec.calls[0].args)
  })
}

await test('register: the tool.run hook sends the event start inputs, with initiation user_asked whatever the event says', async () => {
  const h = hooksOf(register)['tool.run'][0]
  const rec = recorder({ content: [text('ok')], isError: false })
  await h.hook({ mcp: { call: rec.call } }, eventOf({ ...SAMPLE, initiation: 'own_initiative', bogus: 1 }))
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
  assertArgsFromEvent(rec.calls[0].args)
  assert.equal(rec.calls[0].args.initiation, 'user_asked', 'the hook sent an event initiation')
  assert.ok(!('bogus' in rec.calls[0].args), 'a key outside the twelve reached the call')
})

await test('register: a tool.run event that carries the arguments only under input sends no title or prompt', async () => {
  const h = hooksOf(register)['tool.run'][0]
  const rec = recorder({ content: [text('ok')], isError: false })
  await h.hook({ mcp: { call: rec.call } }, { tool: 'mcp__start-lane__start_lane', tool_use_id: 'x', input: { title: 'T', prompt: 'P' } })
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
  assert.ok(!('title' in rec.calls[0].args), 'a title under input reached the call')
  assert.ok(!('prompt' in rec.calls[0].args), 'a prompt under input reached the call')
})

await test('register: the tool.run hook answers { deny: SUBAGENT_DENY } for a subagent call (agentId set) and runs no call', async () => {
  const h = hooksOf(register)['tool.run'][0]
  const rec = recorder({ content: [text('Started local_x')], isError: false })
  const out = await h.hook({ mcp: { call: rec.call } }, { ...eventOf(SAMPLE), agentId: 'sub-1' })
  assert.ok(out && typeof out.deny === 'string', 'a subagent call did not answer { deny: text }')
  assert.equal(out.deny, reg.SUBAGENT_DENY, 'the subagent deny text is not SUBAGENT_DENY')
  assert.equal(rec.calls.length, 0, `calls: ${rec.calls.length}, want 0 (a subagent call started a session)`)
})

await test('register: a main-loop call (no agentId on the event) still starts: one call, the app text as the result', async () => {
  const h = hooksOf(register)['tool.run'][0]
  const rec = recorder({ content: [text('Started local_x')], isError: false })
  const ev = eventOf(SAMPLE)
  assert.ok(!('agentId' in ev), 'the main-loop event carries agentId')
  const out = await h.hook({ mcp: { call: rec.call } }, ev)
  assert.deepEqual(out, { result: 'Started local_x' }, 'the main loop did not get its started session')
  assert.equal(rec.calls.length, 1, `calls: ${rec.calls.length}, want 1`)
})

await test('register: session.start registers start_lane with eleven advertised inputs; use_worktree is not one', async () => {
  const defs = []
  const $ = { tool: { register: async d => { defs.push(d) } } }
  await hooksOf(register)['session.start'][0].hook($, {}, e => e)
  assert.equal(defs.length, 1, `registered tools: ${defs.length}, want 1`)
  const d = defs[0]
  assert.equal(d.name, 'start_lane', 'the tool name is not start_lane')
  assert.equal(d.isDeferred, false, 'the tool is deferred')
  assert.equal(d.inputSchema.additionalProperties, false, 'the input schema allows other keys')
  const advertised = START_KEYS.filter(k => k !== 'use_worktree').sort()
  assert.deepEqual(Object.keys(d.inputSchema.properties).sort(), advertised, 'the advertised inputs are not the eleven start keys without use_worktree')
  assert.ok(!('use_worktree' in d.inputSchema.properties), 'use_worktree is advertised, so a caller could set an input the call forces true')
  assert.equal(d.inputSchema.properties.wake_when_done.type, 'boolean', 'wake_when_done is not a boolean input')
})

const r1Failed = r1.filter(r => r.startsWith('FAIL')).length
console.log(r1.join('\n'))
console.log(`start-lane pins: ${r1.length - r1Failed} pass, ${r1Failed} fail of ${r1.length}`)
if (r1Failed || r1.length === 0) process.exitCode = 1
