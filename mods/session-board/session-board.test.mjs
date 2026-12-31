// session-board pins. Run: node mods/session-board/session-board.test.mjs  (stdlib only; exit 1 on any FAIL)
// Pure helpers are tested against hooks/lib.mjs. Handlers are driven through hooks/register.mjs with a
// fake host (store, clock, git, claude agents, python, ui, prompt). The clock is fixed at NOW, except in a host
// started with `fake: true`: advance(h, ms) moves it and fires every() beats and after() timers in due order.
// register.mjs keeps state at module level, so each host case loads a fresh copy of it.
import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { cpSync, mkdirSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import * as lib from './hooks/lib.mjs'

const REGISTER = fileURLToPath(new URL('./hooks/register.mjs', import.meta.url))
const NOW = 1_800_000_000_000
const ID = 'aaaaaaaa-1111-2222-3333-444444444444'
const OTHER = 'bbbbbbbb-1111-2222-3333-444444444444'
const NOMOD = 'cccccccc-1111-2222-3333-444444444444'
const PANE = 'session-board'
const HANDOFF = '/home/u/.claude/handoffs/' + ID + '.md'
const PROMPT = '/home/u/.claude/hooks/prompt.md'
const sid = n => 'ses' + String(n).padStart(5, '0')
const utf8 = o => new TextEncoder().encode(JSON.stringify(o)).length // the host has no Buffer
const THROWS = Symbol('store read throws')
const kids = t => (t == null ? [] : Array.isArray(t) ? t.flatMap(kids) : t.props ? [t, ...kids(t.props.children)] : [])
const paneTexts = tree => kids(tree).filter(n => n.name === 'Text').map(n => n.props.children)
const raw = (over = {}) => ({ v: 1, repo: 'repo', branch: 'main', state: 'waiting', ask: false, dirty: 0, unpushed: 0, agents: 0, spawns: {}, ctx: 10, at: NOW, ...over })
const fresh = (n, over) => [sid(n), lib.readEntry(raw(over))]
const rowsFor = (agentRows, entries) => lib.mergeRows(agentRows, new Map(entries), NOW)
const ready = over => lib.isUpdateReady(lib.readEntry(raw(over)))
const same = (got, want, why) => assert.deepEqual(got, want, `${why}: got ${JSON.stringify(got)}, want ${JSON.stringify(want)}`)

const results = []
async function test(name, fn) {
  try {
    await fn()
    results.push(`PASS ${name}`)
  } catch (e) {
    results.push(`FAIL ${name}: ${String(e && e.message ? e.message : e).split('\n')[0]}`)
  }
}

// ---- entries (lib.mjs)

await test('entry: fields and values come from the session', () => {
  const e = lib.buildEntry({ repo: 'repo', branch: 'main', working: true, ask: false, dirty: 2, unpushed: 1, agents: 1, spawns: { Explore: 2 }, ctx: 42, now: NOW })
  same(Object.keys(e).sort(), ['agents', 'ask', 'at', 'branch', 'ctx', 'dirty', 'repo', 'spawns', 'state', 'unpushed', 'v'], 'field set')
  same([e.repo, e.branch, e.state, e.dirty, e.unpushed, e.agents, e.spawns, e.ctx, e.at, e.v], ['repo', 'main', 'working', 2, 1, 1, { Explore: 2 }, 42, NOW, 1], 'values')
})

await test('entry: state is waiting unless a turn runs with no permission ask', () => {
  same(lib.buildEntry({ working: false, now: NOW }).state, 'waiting', 'idle session')
  same(lib.buildEntry({ working: true, ask: true, now: NOW }).state, 'waiting', 'permission ask')
  same(lib.buildEntry({ working: true, now: NOW }).state, 'working', 'running turn')
})

await test('entry: an unknown unpushed or dirty count stays null, never zero', () => {
  const e = lib.buildEntry({ now: NOW })
  same([e.unpushed, e.dirty], [null, null], 'unknown counts')
})

await test('entry: under 1 KB (UTF-8) with 5000-char emoji names and 30 spawn types', () => {
  const spawns = Object.fromEntries(Array.from({ length: 30 }, (_, i) => ['🚀'.repeat(20) + i, 9999]))
  const e = lib.buildEntry({ repo: '🚀'.repeat(5000), branch: 'é'.repeat(5000), working: true, dirty: 9999, unpushed: 9999, agents: 99, spawns, ctx: 100, now: NOW })
  assert.ok(utf8(e) <= 1024, `entry is ${utf8(e)} bytes`)
})

await test('entry: under 1 KB (UTF-8) with 5000-char ASCII names and 30 spawn types', () => {
  const spawns = Object.fromEntries(Array.from({ length: 30 }, (_, i) => ['agent-' + 'x'.repeat(300) + i, 9999]))
  const e = lib.buildEntry({ repo: 'r'.repeat(5000), branch: 'b'.repeat(5000), working: false, spawns, now: NOW })
  assert.ok(utf8(e) <= 1024, `entry is ${utf8(e)} bytes`)
})

await test('entry: readEntry gives back repo, branch, state and unpushed', () => {
  const e = lib.readEntry(JSON.parse(JSON.stringify(lib.buildEntry({ repo: 'repo', branch: 'feat/x', working: false, unpushed: 2, dirty: 0, agents: 0, now: NOW }))))
  same([e.repo, e.branch, e.state, e.unpushed], ['repo', 'feat/x', 'waiting', 2], 'round trip')
})

await test('store read: a non-object, null, wrong version or missing updatedAt gives no entry', () => {
  for (const bad of ['junk', 42, null, [], { v: 2, at: NOW }, { v: 1 }, { v: 1, at: '2026-01-01' }, undefined]) {
    same(lib.readEntry(bad), null, `readEntry(${JSON.stringify(bad)})`)
  }
})

// ---- staleness

await test('stale: an entry exactly 2 minutes old shows; 1 ms more is hidden', () => {
  assert.equal(lib.isFresh({ at: NOW - 120_000 }, NOW), true, 'exactly 2 min old should show')
  assert.equal(lib.isFresh({ at: NOW - 120_001 }, NOW), false, '2 min 0.001 s old should be hidden')
})

await test('stale: a missing updatedAt is never fresh and never a row', () => {
  const e = lib.readEntry(raw({ at: undefined }))
  same(e, null, 'readEntry without at')
  same(rowsFor([], [[ID, e]]), [], 'rows')
})

// A stamp more than 30 s ahead of now is not fresh.
await test('clock skew: an entry stamped up to 30 s ahead shows; more than 30 s ahead is not fresh', () => {
  assert.equal(lib.isFresh({ at: NOW + 30_000 }, NOW), true, 'exactly 30 s ahead should show')
  assert.equal(lib.isFresh({ at: NOW + 30_001 }, NOW), false, 'just over 30 s ahead should not be fresh')
  same(rowsFor([], [fresh(1, { at: NOW + 3_600_000 })]), [], 'an hour ahead gives no row')
})

// ---- band text

await test('band: counts follow the shape: working, waiting, update-ready n of m; all waiting; unknown and no-detail', () => {
  // Rows, one band text each: a mixed shape; all waiting with some ready; an unknown state with no detail.
  const es = []
  for (let i = 1; i <= 5; i++) es.push(fresh(i, { state: 'working' }))
  for (let i = 6; i <= 9; i++) es.push(fresh(i, { state: 'waiting' }))
  es.push(fresh(10, { state: 'waiting', dirty: 3 }), fresh(11, { state: 'waiting', unpushed: 1 }))
  const unknown = lib.parseAgentsJson(JSON.stringify([{ sessionId: sid(1), cwd: '/x/a', status: 'weird' }]))
  const rows = [
    [rowsFor([], es), '5 working, 6 waiting, update-ready 4 of 11'],
    [rowsFor([], [fresh(1, {}), fresh(2, {}), fresh(3, { dirty: 1 })]), '0 working, 3 waiting, update-ready 2 of 3'],
    [rowsFor(unknown, []), '0 working, 0 waiting, update-ready 0 of 1, 1 unknown, 1 no detail'],
  ]
  for (const [input, want] of rows) same(lib.bandText(input), want, 'band')
})

await test('band: zero sessions says so', () => {
  same(lib.bandText([]), 'No sessions found', 'band')
})

await test('band: one working session reads as a digit (the band has no plural form)', () => {
  same(lib.bandText(rowsFor([], [fresh(1, { state: 'working' })])), '1 working, 0 waiting, update-ready 0 of 1', 'band')
})

// ---- merging claude agents rows with store entries

await test('merge: an agent row with no store entry shows as no detail', () => {
  const [row] = rowsFor(lib.parseAgentsJson(JSON.stringify([{ sessionId: sid(1), cwd: '/x/app', status: 'idle' }])), [])
  same([row.detail, row.ready, row.state], [false, null, 'waiting'], 'row')
  const text = lib.rowText(row, 80)
  assert.ok(text.includes('no detail'), `row reads ${JSON.stringify(text)}`)
})

await test('merge: a store entry with no agent row still shows', () => {
  const rows = rowsFor([], [fresh(1, { repo: 'solo', state: 'working' })])
  same(rows.map(r => [r.id, r.repo, r.state, r.detail]), [[sid(1), 'solo', 'working', true]], 'row')
})

await test('merge: the store entry wins over the agent row with the same session id', () => {
  const agents = lib.parseAgentsJson(JSON.stringify([{ sessionId: sid(1), cwd: '/x/from-agents', status: 'busy' }]))
  const [row] = rowsFor(agents, [fresh(1, { repo: 'from-store', state: 'waiting' })])
  same([row.repo, row.state, row.detail], ['from-store', 'waiting', true], 'merged row')
})

await test('merge: duplicate session ids give one row', () => {
  const agents = lib.parseAgentsJson(JSON.stringify([{ sessionId: sid(1), cwd: '/a', status: 'busy' }, { sessionId: sid(1), cwd: '/a', status: 'idle' }]))
  same(rowsFor(agents, []).length, 1, 'rows, agents only')
  same(rowsFor(agents, [fresh(1, {})]).length, 1, 'rows, with an entry')
})

await test('merge: rows sort working, waiting, unknown', () => {
  const agents = lib.parseAgentsJson(JSON.stringify([{ sessionId: sid(3), status: 'weird' }]))
  const rows = rowsFor(agents, [fresh(1, { state: 'waiting', repo: 'b' }), fresh(2, { state: 'working', repo: 'z' })])
  same(rows.map(r => r.state), ['working', 'waiting', 'unknown'], 'order')
})

await test('rows: a context of 100% is shown whole', () => {
  const [row] = rowsFor([], [fresh(1, { ctx: 100 })])
  const text = lib.rowText(row, 80)
  assert.ok(text.includes('100%'), `ctx cell reads ${JSON.stringify(text)}`)
})

await test('agents json: malformed rows are dropped, valid rows kept', () => {
  const text = JSON.stringify([null, 5, 'x', {}, { sessionId: 3 }, { sessionId: 'short' }, { sessionId: 'has space here' }, { sessionId: sid(2), cwd: '/x/ok', status: 'idle' }])
  same(lib.parseAgentsJson(text).map(r => r.id), [sid(2)], 'ids')
})

await test('agents json: non-array, empty or invalid text gives no rows', () => {
  for (const t of ['', 'not json', '{"sessionId":"ses00001"}', 'null']) same(lib.parseAgentsJson(t), [], `parseAgentsJson(${JSON.stringify(t)})`)
})

await test('agents json: busy is working, idle is waiting, anything else is unknown', () => {
  const text = JSON.stringify([{ sessionId: sid(1), status: 'busy' }, { sessionId: sid(2), status: 'idle' }, { sessionId: sid(3), status: 'running' }, { sessionId: sid(4) }])
  same(lib.parseAgentsJson(text).map(r => r.state), ['working', 'waiting', 'unknown', 'unknown'], 'states')
})

await test('agents json: a row keeps its name, so a SendMessage to a name can find its busy state', () => {
  const [row] = lib.parseAgentsJson(JSON.stringify([{ sessionId: sid(1), cwd: '/x/app', status: 'busy', name: 'worker-a' }]))
  same(row.name, 'worker-a', 'name from claude agents --json')
})

// ---- receiverState: the state of the one row named like a SendMessage `to`

const namedRows = json => lib.parseAgentsJson(json)

await test('receiver: busy, idle and waiting by name', () => {
  const rows = namedRows(JSON.stringify([
    { sessionId: sid(1), cwd: '/x/a', name: 'a', status: 'busy' },
    { sessionId: sid(2), cwd: '/x/b', name: 'b', status: 'idle' },
    { sessionId: sid(3), cwd: '/x/c', name: 'c', status: 'waiting' },
  ]))
  same([lib.receiverState(rows, 'a'), lib.receiverState(rows, 'b'), lib.receiverState(rows, 'c')], ['busy', 'idle', 'waiting'], 'states')
})

await test('receiver: no row with the name is unseen', () => {
  const rows = namedRows(JSON.stringify([{ sessionId: sid(1), cwd: '/x/a', name: 'a', status: 'busy' }]))
  same(lib.receiverState(rows, 'zzz'), 'unseen', 'no match')
  same(lib.receiverState(rows, ''), 'unseen', 'empty name')
  same(lib.receiverState(null, 'a'), 'unseen', 'no rows')
})

await test('receiver: two rows with the same name are unseen, busy or not', () => {
  const rows = namedRows(JSON.stringify([
    { sessionId: sid(1), cwd: '/x/a', name: 'a', status: 'busy' },
    { sessionId: sid(2), cwd: '/x/b', name: 'a', status: 'idle' },
  ]))
  same(lib.receiverState(rows, 'a'), 'unseen', 'duplicate name')
})

await test('receiver: an unknown status is unseen, not busy', () => {
  const rows = namedRows(JSON.stringify([{ sessionId: sid(1), cwd: '/x/a', name: 'u', status: 'running' }]))
  same(lib.receiverState(rows, 'u'), 'unseen', 'unknown status')
})

// Name shapes, one table, one assertion. Each case: the rows (name, status), the to values asked, and the states.
// Shapes: angle brackets; a 45-char name; two spaces; a [ref] suffix on a bare name (ListAgents prints `name [ref]`
// for a clash); a real name that ends in brackets (the ref strip must not drop it); two 49-char names sharing their
// first 39 chars, each to reads its own row (agentRows cuts a name to 40 chars, so a full to matches the whole name);
// a 49-char to with no row, sharing 39 chars with a busy row, is unseen.
const SHARED39 = 'worker-' + 'x'.repeat(32) // 39 chars, the part a 40-char cut keeps
const shapeCases = [
  ['angle brackets', [['lane <a>', 'busy']], ['lane <a>'], ['busy']],
  ['45 characters', [['worker-' + 'x'.repeat(38), 'busy']], ['worker-' + 'x'.repeat(38)], ['busy']],
  ['two spaces', [['a  b', 'busy']], ['a  b'], ['busy']],
  ['[ref] suffix reads the bare name', [['worker-a', 'busy']], ['worker-a [a1b2]'], ['busy']],
  ['name ending in brackets', [['lane-2 [a]', 'busy']], ['lane-2 [a]'], ['busy']],
  ['two 49-char names sharing 39 chars', [[SHARED39 + 'alpha-0001', 'busy'], [SHARED39 + 'beta-00002', 'idle']],
    [SHARED39 + 'alpha-0001', SHARED39 + 'beta-00002'], ['busy', 'idle']],
  ['49-char to with no row, sharing 39 chars with a busy row', [[SHARED39 + 'alpha-0001', 'busy']],
    [SHARED39 + 'gamma-0003'], ['unseen']],
]

await test('receiver: a name of any shape is found by its full to, and a to with no row is unseen', () => {
  for (const [shape, specs, tos, want] of shapeCases) {
    const rows = namedRows(JSON.stringify(specs.map(([name, status], i) => ({ sessionId: sid(i + 1), cwd: `/x/${i}`, name, status }))))
    same(tos.map(to => lib.receiverState(rows, to)), want, shape)
  }
})

// ---- update-ready

await test('update-ready: waiting, no agents, nothing unpushed, clean tree is ready', () => {
  same(ready({}), true, 'all four terms hold')
  same(lib.isUpdateReady(undefined), false, 'no entry')
})

await test('update-ready: any one failing term means not ready', () => {
  // The README omits the permission-ask term. The code has it, so the test pins the code.
  const cases = { 'a running agent': { agents: 1 }, 'a working state': { state: 'working' }, 'an unpushed commit': { unpushed: 1 }, 'a dirty tree': { dirty: 1 }, 'a pending permission ask': { ask: true } }
  for (const [why, over] of Object.entries(cases)) same(ready(over), false, why)
})

await test('update-ready: unknown unpushed or dirty is never ready', () => {
  same(ready({ unpushed: undefined }), false, 'unknown unpushed')
  same(ready({ dirty: undefined }), false, 'unknown dirty')
})

await test('update-ready: an entry with no usable state is not ready', () => {
  same(ready({ state: undefined }), false, 'missing state')
})

await test('status: no upstream gives unpushed unknown, not zero', () => {
  same(lib.parseStatus('# branch.head main\n').unpushed, null, 'unpushed with no upstream')
  same(lib.parseStatus('# branch.head main\n# branch.ab +2 -0\n').unpushed, 2, 'ahead 2')
})

await test('status: detached HEAD and the dirty count', () => {
  const s = lib.parseStatus('# branch.head (detached)\n1 .M N... 100644 100644 100644 a b f.ts\n? new.txt\n')
  same([s.branch, s.dirty], ['detached', 2], 'status')
})

// ---- sanitising and size caps

await test('sanitise: markup characters become underscores', () => {
  same(lib.clean('<b>&"`x'), '_b____x', 'clean')
})

await test('sanitise: control characters become spaces and ESC never survives', () => {
  const s = lib.clean('a\x1b[2Jb')
  same(s, 'a [2Jb', 'clean')
  assert.ok(!s.includes('\x1b'), 'ESC reached the output')
})

await test('sanitise: a bidi override (U+202E) becomes a space', () => {
  same(lib.clean('evil\u202Egnp.exe'), 'evil gnp.exe', 'clean')
})

await test('sanitise: a newline in a name becomes a space', () => {
  same(lib.clean('feat\nx'), 'feat x', 'clean')
})

await test('sanitise: a 5000-character name is cut to 40 characters with an ellipsis', () => {
  const s = lib.clean('x'.repeat(5000), 40)
  same([Array.from(s).length, s.endsWith('…')], [40, true], 'cut name')
})

await test('sanitise: an emoji name stays whole, and a cut never splits a surrogate pair', () => {
  same(lib.clean('🚀 repo'), '🚀 repo', 'emoji name')
  const s = lib.clean('🚀'.repeat(50), 40)
  const lone = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/.test(s)
  same([Array.from(s).length, lone], [40, false], 'cut emoji name')
})

await test('sanitise: comment openers and a lone quote are plain text', () => {
  same(lib.clean("it's // /* # ok"), "it's // /* # ok", 'text')
})

await test('sanitise: a long run of combining marks goes, a single mark stays', () => {
  same(lib.clean('e' + '\u0301'.repeat(5)), 'e', 'five marks')
  same(lib.clean('e\u0301'), 'e\u0301', 'one mark')
})

await test('bytes: byteLen matches the UTF-8 size of the JSON text, multi-byte included', () => {
  const samples = [{ a: 'é' }, { a: '🚀' }, { a: 'x\ny\t' }, { a: '\u0001' }, { a: '\ud800' }, { a: 'é'.repeat(100), b: ['🚀', 1, null] }]
  for (const o of samples) same(lib.byteLen(o), utf8(o), `bytes of ${JSON.stringify(o)}`)
  same([lib.byteLen('é'), lib.byteLen('🚀')], [4, 6], 'quoted é and 🚀')
})

// ---- detail record and the tracker

await test('detail: keeps the last five tool targets', () => {
  const recent = Array.from({ length: 8 }, (_, i) => ({ t: 'Tool' + i, f: 'f' + i + '.ts' }))
  same(lib.buildDetail({ now: NOW, recent }).recent.map(r => r.t), ['Tool3', 'Tool4', 'Tool5', 'Tool6', 'Tool7'], 'last five')
})

await test('detail: worst case stays under about 3 KB (UTF-8)', () => {
  const d = lib.buildDetail({
    now: NOW,
    files: 99999,
    recent: Array.from({ length: 8 }, () => ({ t: '🚀'.repeat(30), f: '🚀'.repeat(50) })),
    agents: Array.from({ length: 8 }, () => ({ type: '🚀'.repeat(30), status: 'running' })),
    spawns: Object.fromEntries(Array.from({ length: 20 }, (_, i) => ['🚀'.repeat(20) + i, 9999])),
    perm: { ask: 99999, deny: 99999, wait: 99 },
    receipt: { sec: 999999, tools: 99999, edits: 99999, asks: 99999, aborted: true },
  })
  assert.ok(utf8(d) <= 3072, `detail is ${utf8(d)} bytes`)
})

await test('tracker: detail keeps file names only, for the last five edits', () => {
  const t = lib.makeTracker()
  for (let i = 1; i <= 8; i++) t.toolCheck({ tool: 'Edit', input: { file_path: `C:\\work\\secret\\f${i}.ts` }, id: 'tu' + i, verdict: 'allow' })
  const d = t.detail(NOW)
  same(d.recent.map(r => r.f), ['f4.ts', 'f5.ts', 'f6.ts', 'f7.ts', 'f8.ts'], 'recent file names')
  same(d.files, 8, 'files touched')
  const text = JSON.stringify(d)
  assert.ok(!text.includes('secret') && !text.includes('work'), `a directory name reached the detail: ${text.slice(0, 200)}`)
})

await test('tracker: a Bash command is never stored, only the tool name', () => {
  const t = lib.makeTracker()
  t.toolCheck({ tool: 'Bash', input: { command: 'curl -H "X-Key: TOKEN-XYZ" host' }, id: 'b1', verdict: 'allow' })
  const d = t.detail(NOW)
  same(d.recent, [{ t: 'Bash', f: '' }], 'recent')
  assert.ok(!JSON.stringify(d).includes('TOKEN-XYZ'), 'command text reached the detail')
})

await test('tracker: spawns count Agent and Task allow checks by type; a deny is not a spawn', () => {
  const t = lib.makeTracker()
  t.toolCheck({ tool: 'Agent', input: { subagent_type: 'Explore' }, id: 'a1', verdict: 'allow' })
  t.toolCheck({ tool: 'Agent', input: { subagent_type: 'Explore' }, id: 'a2', verdict: 'deny' })
  t.toolCheck({ tool: 'Task', input: {}, id: 'a3', verdict: 'allow' })
  same(t.entry(NOW).spawns, { Explore: 1, 'general-purpose': 1 }, 'spawn counts')
})

await test('tracker: a spawn of a type named like an Object.prototype key is counted', () => {
  const t = lib.makeTracker()
  t.toolCheck({ tool: 'Agent', input: { subagent_type: 'constructor' }, id: 'c1', verdict: 'allow' })
  same(t.entry(NOW).spawns, { constructor: 1 }, 'spawn counts')
})

await test('tracker: a tool check with no id is skipped', () => {
  const t = lib.makeTracker()
  t.toolCheck({ tool: 'Edit', input: { file_path: '/a/b.ts' }, verdict: 'allow' })
  same([t.detail(NOW).recent, t.detail(NOW).files], [[], 0], 'nothing counted')
})

await test('tracker: a pending permission ask shows until the call starts', () => {
  const t = lib.makeTracker()
  t.turnStart()
  t.toolCheck({ tool: 'Edit', input: { file_path: '/a/b.ts' }, id: 'p1', verdict: 'ask' })
  same([t.entry(NOW).ask, t.entry(NOW).state], [true, 'waiting'], 'while asking')
  t.toolCall('p1')
  same([t.entry(NOW).ask, t.entry(NOW).state], [false, 'working'], 'after the call starts')
})

await test('tracker: the receipt counts the last turn and flags an early stop', () => {
  const t = lib.makeTracker()
  t.turnStart()
  t.toolCheck({ tool: 'Edit', input: { file_path: '/a/x.ts' }, id: 'r1', verdict: 'allow' })
  t.toolCheck({ tool: 'Bash', input: { command: 'ls' }, id: 'r2', verdict: 'allow' })
  t.toolCheck({ tool: 'Edit', input: { file_path: '/a/y.ts' }, id: 'r3', verdict: 'allow' })
  t.turnComplete({ durationMs: 4200, isAborted: true })
  same(t.detail(NOW).receipt, { sec: 4, tools: 3, edits: 2, asks: 0, aborted: true }, 'receipt')
})

await test('safe-stop text: a plan with a missing item says nothing was sent', () => {
  const p = lib.safeStopPlan(null, ['python with x'])
  assert.ok(p.endsWith('Missing: python with x. Nothing was sent.'), `plan ends: ${JSON.stringify(p.slice(-80))}`)
  assert.ok(!p.includes('Prompt:'), 'a plan with no prompt still shows one')
})

// ---- host-driven cases: register.mjs with a fake host

let loads = 0
function host(opts) {
  const h = {
    now: NOW, sid: ID, cwd: '/home/u/secret/repo/sub', repoRoot: '/home/u/secret/repo',
    git: '# branch.head main\n# branch.ab +0 -0\n', gitFail: null, agents: [], agentsExit: 0, liveAgents: [],
    agentListThrow: false, usageThrow: false, hang: false, submitFails: false,
    python: null, context: { window: 1000, percent: 42 }, rateLimits: [], env: {}, placed: true,
    hooks: [], options: {}, deletes: [], beats: [], registered: [], opened: [], logs: [], submitted: [], submits: [], redraws: 0, pythonCalls: [], pythonOpts: [], agentCalls: [], writes: [], gitCalls: [], gitHang: false,
    gitManual: false, gitPending: [], hangStore: false, hangId: false, holdStore: false, setFails: false, held: [], gitDelayMs: 0, timers: [], fake: false,
    files: new Map(), fileWrites: [], hookEnv: {}, hookEnvThrows: false, hookEnvHangs: false, // the mode file (a $.fs write) and the hook env
    ...opts,
  }
  h.store = opts.store ?? new Map(opts.seed ?? []) // a store passed in is shared with another host: two sessions on one machine
  const clone = v => (v === undefined ? undefined : JSON.parse(JSON.stringify(v)))
  const ctor = name => props => ({ name, props })
  const never = () => new Promise(() => {})
  h.$ = {
    store: {
      get: async k => { const v = h.store.get(k); if (v === THROWS) throw new Error('store read failed'); return clone(v) },
      set: async (k, v) => {
        h.writes.push(k)
        if (h.setFails) throw new Error('store write failed') // a write the host refuses: the store keeps what it had
        if (h.hangStore) return never()
        if (h.holdStore) await new Promise(go => h.held.push({ go })) // held until the test releases it, then lands
        h.store.set(k, clone(v))
      },
      delete: async k => { h.deletes.push(k); h.store.delete(k) },
      keys: async () => [...h.store.keys()],
    },
    clock: {
      now: async () => h.now,
      every: (ms, fn) => { const b = { fn, ms, next: h.now + ms, live: true }; h.beats.push(b); return { cancel() { b.live = false } } },
      after: (ms, fn) => {
        if (!h.fake) { const t = setTimeout(fn, ms); return { cancel() { clearTimeout(t) } } }
        const t = { fn, at: h.now + ms, live: true }
        h.timers.push(t)
        return { cancel() { t.live = false } }
      },
    },
    fs: {
      exists: async p => h.files.has(p),
      read: async p => { if (!h.files.has(p)) throw Object.assign(new Error('ENOENT: ' + p), { code: 'ENOENT' }); return h.files.get(p) },
      write: async (p, data) => { h.fileWrites.push(p); h.files.set(p, String(data)) },
      remove: async p => { if (!h.files.delete(p)) throw Object.assign(new Error('ENOENT: ' + p), { code: 'ENOENT' }) },
    },
    session: {
      id: async () => { if (h.hangId) return never(); return h.sid }, cwd: async () => h.cwd, repo: async () => ({ root: h.repoRoot }),
      usage: async () => { if (h.hang) return never(); if (h.usageThrow) throw new Error('usage read failed'); return { context: h.context, rateLimits: h.rateLimits } },
    },
    agent: { list: async () => { if (h.hang) return never(); if (h.agentListThrow) throw new Error('agent list failed'); return h.liveAgents } },
    process: {
      hookEnv: async () => { if (h.hookEnvHangs) return never(); if (h.hookEnvThrows) throw new Error('hook env unread'); return clone(h.hookEnv) },
      run: async (argv, opts) => {
        if (h.hang) return never()
        if (argv[0] === 'git') {
          h.gitCalls.push(argv)
          if (h.gitHang) return never() // a stuck reader: the read starts and never answers
          if (h.gitManual) return new Promise(resolve => h.gitPending.push({ resolve })) // held until the test lands it
          if (h.gitFail === 'throw') throw new Error('git timed out')
          if (h.gitFail === 'exit') return { exitCode: 128, stdout: '', stderr: 'fatal: not a git repository' }
          h.now += h.gitDelayMs // a slow read moves the clock while it runs
          return { exitCode: 0, stdout: h.git, stderr: '' }
        }
        if (argv[0] === 'claude') { h.agentCalls.push(argv); return { exitCode: h.agentsExit, stdout: typeof h.agents === 'string' ? h.agents : JSON.stringify(h.agents), stderr: '' } }
        h.pythonCalls.push(argv)
        h.pythonOpts.push(opts ?? {})
        if (!h.python) throw Object.assign(new Error(`spawn ${argv[0]} ENOENT`), { code: 'ENOENT' })
        return h.python(argv)
      },
    },
    command: { register: async s => { h.registered.push(s.name) } },
    ui: {
      open: async o => { h.opened.push(o); return { isPlaced: h.placed } },
      invalidate: () => { h.redraws++ },
      resolve: () => ({ Box: ctor('Box'), Text: ctor('Text'), Button: ctor('Button') }),
      log: (text, o) => { h.logs.push({ text: String(text), opts: o }) },
    },
    env: { get: async k => h.env[k] },
    prompt: { submit: async o => { if (h.submitFails) throw new Error('no session to take the prompt'); h.submitted.push(o.text); h.submits.push({ ...o }); return {} } },
  }
  return h
}

async function start(opts = {}) {
  const h = host(opts)
  const register = (await import(pathToFileURL(REGISTER).href + '?case=' + ++loads)).register
  register((event, a, b) => {
    // The real host refuses the whole module when one event takes two hooks with no matcher; a fake that allowed it hid that.
    if (b === undefined && h.hooks.some(x => x.event === event && Object.keys(x.matcher).length === 0)) {
      throw new Error(`hooks module did not load: on("${event}") is registered twice without a matcher`)
    }
    const hook = b === undefined ? { event, matcher: {}, fn: a } : { event, matcher: a, fn: b }
    h.hooks.push(hook)
    return { catch(fn) { hook.onFail = fn; return this } } // what the host asks when the hook throws or its worker dies
  }, h.options) // the mod's userConfig values, as the host passes them
  return h
}

// next() returns { decision } for tool.check, as the rest of the host chain does.
async function fire(h, event, e = {}, decision) {
  const hook = h.hooks.find(x => x.event === event && Object.entries(x.matcher).every(([k, v]) => e[k] === v))
  if (!hook) throw new Error(`no handler for ${event}`)
  return hook.fn(h.$, e, async () => (decision === undefined ? undefined : { decision }))
}
// Every hook for event that fits e, run in registration order, as the host chains them. The last next is the rest of
// the host. With no hook it is that last step alone, so a case without its hook fails on its assert, not on a crash.
async function chain(h, event, e, last) {
  const hooks = h.hooks.filter(x => x.event === event && Object.entries(x.matcher).every(([k, v]) => e[k] === v))
  const step = i => e2 => (i < hooks.length ? hooks[i].fn(h.$, e2, step(i + 1)) : last(e2))
  return step(0)(e)
}
const pane = h => fire(h, 'ui.render', { surface: 'terminal', component: 'Pane', requestId: PANE, bodyColumns: 80 })
const boardText = async h => (await fire(h, 'command.run', { command: 'board', args: 'text' })).text
const lines = async h => (await boardText(h)).split('\n')
const pyOk = (handoff = HANDOFF, prompt = PROMPT) => argv => ({ exitCode: 0, stdout: JSON.stringify({ handoff, prompt }) + '\n', stderr: '' })
const safe = (h, args) => fire(h, 'command.run', { command: 'safe-stop', args })
const NEW_ID = 'dddddddd-1111-2222-3333-444444444444'
// One macrotask turn. The stubbed host does its work in promises, and the real timers of a non-fake host are 100 ms or more.
const settle = () => new Promise(r => setImmediate(r))
const tickBeat = async h => { for (const b of h.beats.filter(x => x.live)) b.fn(); await settle() } // one heartbeat, then let its async work finish
// Fake clock, for a host started with `fake: true`: each due beat or timer fires at its own time, in order, and its async work settles first.
async function advance(h, ms) {
  const end = h.now + ms
  for (;;) {
    const next = Math.min(...h.beats.filter(b => b.live).map(b => b.next), ...h.timers.filter(t => t.live).map(t => t.at))
    if (!(next <= end)) break
    h.now = Math.max(h.now, next)
    for (const b of h.beats) if (b.live && b.next <= h.now) { b.next += b.ms; b.fn() }
    for (const t of h.timers) if (t.live && t.at <= h.now) { t.live = false; t.fn() }
    await settle()
  }
  h.now = end
}
// A pane close, as the host raises it (ui.close, origin person). No hook for it means the close is ignored.
const closePane = async h => {
  const hook = h.hooks.find(x => x.event === 'ui.close')
  if (hook) await hook.fn(h.$, { id: PANE, origin: { kind: 'person' } }, async e => e)
}
// Resolves 'done' if p settles within ms, else 'late'.
async function within(ms, p) {
  let timer
  const late = new Promise(r => { timer = setTimeout(() => r('late'), ms) })
  const won = await Promise.race([p.then(() => 'done', e => 'error: ' + e.message), late])
  clearTimeout(timer)
  return won
}
// The detail record after one tool check, for the target rules.
const runTarget = (tool, input) => {
  const t = lib.makeTracker()
  t.toolCheck({ tool, input, id: 'x1', verdict: 'allow' })
  const d = t.detail(NOW)
  return { rec: d.recent[0], text: JSON.stringify(d) }
}

await test('register: session start writes the repo folder and branch, and no path', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  const e = h.store.get('sess:' + ID)
  same([e && e.repo, e && e.branch], ['repo', 'main'], 'repo and branch')
  const all = JSON.stringify([...h.store.entries()])
  assert.ok(!all.includes('secret') && !all.includes('/home'), `a path reached the store: ${all.slice(0, 160)}`)
})

await test('register: prompt text, a Bash command and an Agent prompt never reach the store', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'turn.start', { text: 'PROMPT-SECRET-1', turnId: 't1' })
  await fire(h, 'tool.check', { tool: 'Bash', input: { command: 'curl BASH-SECRET-2' }, tool_use_id: 'b1' }, 'allow')
  await fire(h, 'tool.check', { tool: 'Agent', input: { subagent_type: 'Explore', prompt: 'AGENT-SECRET-3' }, tool_use_id: 'a1' }, 'allow')
  await fire(h, 'turn.complete', { durationMs: 1000, isAborted: false, turnId: 't1' })
  const all = JSON.stringify([...h.store.values()])
  for (const s of ['PROMPT-SECRET-1', 'BASH-SECRET-2', 'AGENT-SECRET-3']) assert.ok(!all.includes(s), `${s} reached the store`)
})

await test('register: Agent spawns are counted per type from tool checks; a denied spawn is not', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'turn.start', { text: '', turnId: 't1' })
  await fire(h, 'tool.check', { tool: 'Agent', input: { subagent_type: 'Explore' }, tool_use_id: 'a1' }, 'allow')
  await fire(h, 'tool.check', { tool: 'Agent', input: { subagent_type: 'Explore' }, tool_use_id: 'a2' }, 'deny')
  await fire(h, 'turn.complete', { durationMs: 1000, isAborted: false, turnId: 't1' })
  same(h.store.get('sess:' + ID).spawns, { Explore: 1 }, 'spawns in the entry')
})

await test('board: a tool check that asks shows permission until the call starts', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'turn.start', { text: '', turnId: 't1' })
  await fire(h, 'tool.check', { tool: 'Edit', input: { file_path: '/r/a.ts' }, tool_use_id: 'e1' }, 'ask')
  const asking = await lines(h)
  assert.ok(asking[2].includes('permission'), `row while asking: ${asking[2]}`)
  await fire(h, 'tool.call', { tool: 'Edit', tool_use_id: 'e1' })
  const after = await lines(h)
  assert.ok(after[2].includes('working') && !after[2].includes('permission'), `row after the call: ${after[2]}`)
})

await test('board: band and rows from the store, the agent list and a session with no mod', async () => {
  const h = await start({
    agents: [{ sessionId: ID, cwd: '/x/repo', status: 'busy' }, { sessionId: OTHER, cwd: '/x/other', status: 'idle' }, { sessionId: NOMOD, cwd: '/x/nomod', status: 'idle' }],
    seed: [['sess:' + OTHER, raw({ repo: 'other', state: 'working' })]],
  })
  await fire(h, 'session.start', {})
  const l = await lines(h)
  same(l[0], '1 working, 2 waiting, update-ready 1 of 3, 1 no detail', 'band')
  same(l.slice(2).map(x => x.trim().split(/\s+/)[0]), ['other', 'nomod', 'repo'], 'row order')
})

await test('board: an entry 2 minutes old shows; one older than that is hidden', async () => {
  const h = await start({ seed: [['sess:' + sid(1), raw({ repo: 'edge-one', at: NOW - 120_000 })], ['sess:' + sid(2), raw({ repo: 'stale-one', at: NOW - 120_001 })]] })
  const text = await boardText(h)
  assert.ok(text.includes('edge-one') && !text.includes('stale-one'), `board: ${JSON.stringify(text)}`)
})

await test('board: 200 entries plus corrupt ones (junk, null, huge, a read that throws) still render', async () => {
  const huge = { v: 1, at: NOW, repo: 'R'.repeat(2_000_000), branch: 'b', state: 'working', spawns: Object.fromEntries(Array.from({ length: 10_000 }, (_, i) => ['k' + i, 1])) }
  const seed = [['sess:corrupt1', 'junk'], ['sess:corrupt2', null], ['sess:hugeone1', huge], ['sess:corruptx', THROWS]]
  for (let i = 1; i <= 200; i++) seed.push(['sess:' + sid(i), raw({ repo: 'r' + i })])
  const h = await start({ seed })
  const text = await boardText(h)
  assert.match(text, /^\d+ working, \d+ waiting, update-ready \d+ of \d+/, `band: ${text.split('\n')[0]}`)
  assert.ok(!text.includes('R'.repeat(18)), 'the huge repo name was not cut')
  assert.ok(paneTexts(await pane(h)).length > 0, 'pane rendered nothing')
})

await test('pane: shows 40 rows and says how many more it does not show', async () => {
  const seed = Array.from({ length: 45 }, (_, i) => ['sess:' + sid(i + 1), raw({ repo: 'r' + (i + 1) })])
  const h = await start({ seed })
  await boardText(h)
  const tree = await pane(h)
  same(kids(tree).filter(n => n.name === 'Button' && String(n.props.key).startsWith('row-')).length, 40, 'row buttons')
  assert.ok(paneTexts(tree).includes('+5 more not shown'), `pane texts: ${paneTexts(tree).join(' | ')}`)
})

await test('pane: 200 fresh entries give the true count of rows not shown', async () => {
  const seed = Array.from({ length: 200 }, (_, i) => ['sess:' + sid(i + 1), raw({ repo: 'r' + (i + 1) })])
  const h = await start({ seed })
  await boardText(h)
  const texts = paneTexts(await pane(h))
  assert.ok(texts.includes('+160 more not shown'), `pane says ${JSON.stringify(texts.filter(t => t.includes('more')))}, want +160`)
})

await test('board: a branch with markup, a control character and a bidi override shows as plain text', async () => {
  const h = await start({ git: '# branch.head <b>x</b>&"`\u202Egnp\x1b[2J\n# branch.ab +0 -0\n' })
  await fire(h, 'session.start', {})
  const text = await boardText(h)
  for (const bad of ['<', '>', '&', '"', '`', '\u202E', '\x1b']) assert.ok(!text.includes(bad), `board holds ${JSON.stringify(bad)}`)
})

await test('board: no upstream means unpushed is unknown, so the session is not update-ready', async () => {
  const h = await start({ git: '# branch.head main\n' })
  await fire(h, 'session.start', {})
  same((await lines(h))[0], '0 working, 1 waiting, update-ready 0 of 1', 'band')
})

await test('board: the one-session view lists file names and counts, not paths', async () => {
  const h = await start({
    seed: [
      ['sess:' + OTHER, raw({ repo: 'other', state: 'working' })],
      ['detail:' + OTHER, { v: 1, at: NOW, recent: [{ t: 'Edit', f: 'a.ts' }], files: 3, agents: [], spawns: {}, perm: { ask: 1, deny: 0, wait: 0 }, receipt: null }],
    ],
  })
  await fire(h, 'command.run', { command: 'board', args: '' })
  const button = kids(await pane(h)).find(n => n.name === 'Button' && n.props.key === 'row-' + OTHER)
  assert.ok(button, 'no row button for the other session')
  await button.props.onPress()
  await new Promise(r => setImmediate(r))
  const texts = paneTexts(await pane(h))
  assert.ok(texts.some(t => t.includes('Files touched 3')), `view: ${texts.join(' | ')}`)
  assert.ok(texts.some(t => t.startsWith('Recent: Edit a.ts')), `no recent line: ${texts.join(' | ')}`)
})

await test('register: session end removes both records of this session', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'session.end', { sessionId: ID, reason: 'other' })
  same([h.store.has('sess:' + ID), h.store.has('detail:' + ID)], [false, false], 'records left after session end')
})

await test('register: session start deletes records a day old and keeps younger ones', async () => {
  const h = await start({
    seed: [
      ['sess:' + OTHER, raw({ at: NOW - 86_400_001 })],
      ['detail:' + OTHER, { v: 1, at: NOW - 86_400_001 }],
      ['sess:' + sid(3), raw({ at: NOW - 86_000_000 })],
      ['intercom:old', { v: 1, from: ID, fromName: 'repo-a', at: NOW - 86_400_001, due: NOW - 86_400_001, action: 'message', text: 'old', recipients: [OTHER] }],
      ['ack:old:' + OTHER, { state: 'queued', at: NOW - 86_400_001 }],
      ['intercom:young', { v: 1, from: ID, fromName: 'repo-a', at: NOW - 86_000_000, due: NOW - 86_000_000, action: 'message', text: 'young', recipients: [OTHER] }],
    ],
  })
  await fire(h, 'session.start', {})
  same([h.store.has('sess:' + OTHER), h.store.has('detail:' + OTHER), h.store.has('sess:' + sid(3))], [false, false, true], 'store keys')
  same([h.store.has('intercom:old'), h.store.has('ack:old:' + OTHER), h.store.has('intercom:young')], [false, false, true], 'intercom keys')
})

await test('board: a failed claude agents call keeps the store rows and says so', async () => {
  const h = await start({ agentsExit: 1, seed: [['sess:' + OTHER, raw({ repo: 'other', state: 'working' })]] })
  const text = await boardText(h)
  assert.ok(text.includes('claude agents failed: shown from the store only'), `no note in: ${text}`)
  assert.ok(text.includes('other'), `store row missing in: ${text}`)
})

await test('command: /board text prints without a pane; /board opens one', async () => {
  const h = await start({ seed: [['sess:' + OTHER, raw({ repo: 'other', state: 'working' })]] })
  const t = await fire(h, 'command.run', { command: 'board', args: 'text' })
  same([h.opened.length, t.text.split('\n')[0]], [0, '1 working, 0 waiting, update-ready 0 of 1'], 'text path')
  const p = await fire(h, 'command.run', { command: 'board', args: '' })
  same([h.opened, p.text], [[{ id: PANE, title: 'Session board' }], 'Session board opened.'], 'pane path')
})

await test('register: session start registers /board, /brake, /safe-stop and /intercom', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  same(h.registered, ['board', 'brake', 'safe-stop', 'intercom'], 'commands')
})

await test('safe-stop plan: prints the plan, names the handoff file, sends nothing', async () => {
  const h = await start({ python: pyOk(), env: { HOME: '/home/u' } })
  const out = await safe(h, 'plan')
  assert.ok(out.text.includes('Prompt: Safe stop.') && out.text.includes(HANDOFF), `plan: ${out.text}`)
  assert.ok(out.text.endsWith('Plan only: nothing was sent.'), `plan footer: ${out.text.slice(-60)}`)
  same(h.submitted.length, 0, 'prompts sent')
  same(h.pythonCalls[0][h.pythonCalls[0].length - 1], 'plan', 'python mode argument')
})

await test('safe-stop: sends one prompt that names the handoff file', async () => {
  const h = await start({ python: pyOk(), env: { HOME: '/home/u' } })
  const out = await safe(h, '')
  same(h.submitted.length, 1, 'prompts sent')
  assert.ok(h.submitted[0].startsWith('Safe stop.') && h.submitted[0].includes(HANDOFF), `sent: ${h.submitted[0]}`)
  assert.ok(out.text.startsWith('Safe stop sent.') && out.text.includes(HANDOFF), `reply: ${out.text}`)
  same(h.pythonCalls[0][h.pythonCalls[0].length - 1], 'run', 'python mode argument')
  // The prompt: write the handoff at its path, replacing any old one (a session may have none), and reply in one blockquote
  // with bold Done, Deviations, Input Needed and Next, holding the branch, the uncommitted files, the unpushed commits and the running agents.
  const sent = h.submitted[0]
  assert.match(sent, /replac/i, `the prompt does not say an old handoff is replaced: ${sent}`)
  assert.doesNotMatch(sent, /rewrite/i, `the prompt says rewrite: ${sent}`)
  assert.doesNotMatch(sent, /one line/i, `the prompt asks for one line: ${sent}`)
  assert.match(sent, /blockquote/i, `the reply is not asked as a blockquote: ${sent}`)
  assert.match(sent, /bold[^.]*\bDone\b[^.]*\bDeviations\b[^.]*\bInput Needed\b[^.]*\bNext\b/i, `the reply does not name bold Done, Deviations, Input Needed, Next: ${sent}`)
  for (const item of [/branch/i, /uncommitted/i, /unpushed/i, /running agents/i]) assert.match(sent, item, `the reply does not ask for ${item}: ${sent}`)
})

await test('safe-stop: with no python, prints what is missing and sends nothing', async () => {
  const h = await start({ env: { HOME: '/home/u' } })
  const out = await safe(h, '')
  assert.ok(out.text.includes('Missing: python with /home/u/.claude/hooks/precompact_handoff.py'), `missing line: ${out.text}`)
  assert.ok(out.text.includes('python3:') && out.text.includes('python:'), `interpreters not named: ${out.text}`)
  assert.ok(out.text.endsWith('Nothing was sent.'), `footer: ${out.text.slice(-60)}`)
  same([h.submitted.length, h.pythonCalls.map(a => a[0])], [0, ['python3', 'python']], 'prompts sent, interpreters tried')
})

await test('safe-stop: no usable session id sends nothing and runs no python', async () => {
  const h = await start({ sid: 'bad', python: pyOk(), env: { HOME: '/home/u' } })
  const out = await safe(h, '')
  assert.ok(out.text.includes('Missing: this session id') && out.text.endsWith('Nothing was sent.'), `text: ${out.text}`)
  same([h.submitted.length, h.pythonCalls.length], [0, 0], 'prompts sent, python calls')
})

await test('safe-stop: a handoff path with "&" is named as the real path', async () => {
  const amp = '/home/Tom & Jerry/.claude/handoffs/' + ID + '.md'
  const h = await start({ python: pyOk(amp), env: { HOME: '/home/u' } })
  const out = await safe(h, 'plan')
  assert.ok(out.text.includes(amp), `plan does not name the real handoff path: ${out.text}`)
})

await test('safe-stop: a handoff path over 300 characters is named whole', async () => {
  const long = '/home/u/' + 'deep-folder-name/'.repeat(20) + ID + '.md'
  const h = await start({ python: pyOk(long), env: { HOME: '/home/u' } })
  const out = await safe(h, 'plan')
  assert.ok(out.text.includes(long), `plan cuts the handoff path: ${out.text.slice(0, 120)}`)
})

// ---- permission order, git readiness, hook speed, targets, safe-stop, agents, polling, writes

await test('permission: an approved ask clears when the tool call resolves, not before', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'turn.start', { text: '', turnId: 't1' })
  const input = { file_path: '/r/a.ts' }
  const callHook = h.hooks.find(x => x.event === 'tool.call')
  let during = ''
  // Real host order: the tool.call hooks wrap the permission check, which runs inside next().
  await callHook.fn(h.$, { tool: 'Edit', input, tool_use_id: 'e1' }, async () => {
    await fire(h, 'tool.check', { tool: 'Edit', input, tool_use_id: 'e1' }, 'ask')
    during = (await lines(h))[2]
  })
  assert.ok(during.includes('permission'), `while asking, row reads: ${during}`)
  const after = (await lines(h))[2]
  assert.ok(!after.includes('permission') && after.includes('working'), `after the approved call, row reads: ${after}`)
})

await test('git: a failed readiness read makes the reading unknown, so no update-ready mark', async () => {
  for (const mode of ['throw', 'exit']) {
    const h = await start()
    await fire(h, 'session.start', {})
    h.gitFail = mode
    await fire(h, 'turn.complete', { durationMs: 500, isAborted: false, turnId: 't1' })
    same((await lines(h))[0], '0 working, 1 waiting, update-ready 0 of 1', `band after git ${mode}`)
  }
})

// The boundary is pinned on readiness(); the host case uses a stuck reader.
// An idle session reads git again only after about 5 minutes, so a reading must count for the back-off plus one beat.
await test('git: a reading at the max age still counts; 1 ms older is unknown; the max covers a 5 minute back-off and one beat (pure)', () => {
  const e = lib.readEntry(raw({ rt: NOW }))
  const max = lib.READ_MAX_AGE_MS
  same([lib.readiness(e, NOW + max - 1_000), lib.readiness(e, NOW + max)], [true, true], 'reading 1 s under the max and at the max')
  same(lib.readiness(e, NOW + max + 1), 'unknown', 'reading 1 ms over the max')
  assert.ok(max >= 330_000, `max reading age is ${max} ms: an idle session that reads git every 5 minutes would read unknown, never update-ready`)
})

await test('git: a stuck reader leaves the reading to age out; 1 s past the max age it is unknown, so no update-ready', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.gitHang = true
  h.now = NOW + lib.READ_MAX_AGE_MS + 1_000
  await tickBeat(h) // a beat that finds the back-off over starts the stuck read, and waits on it
  await tickBeat(h) // the next beat skips the read in flight and writes the entry
  same((await lines(h))[0], '0 working, 1 waiting, update-ready 0 of 1', 'reading past the max age, reader stuck')
})

await test('hooks: session start returns within 200 ms when git, agents and usage never answer', async () => {
  const h = await start({ hang: true })
  same(await within(200, fire(h, 'session.start', {})), 'done', 'session.start return')
})

await test('hooks: turn complete returns within 200 ms when git, agents and usage never answer', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.hang = true
  same(await within(200, fire(h, 'turn.complete', { durationMs: 500, isAborted: false, turnId: 't1' })), 'done', 'turn.complete return')
})

await test('debug: failed git, agent and usage reads each write a debug note', async () => {
  const h = await start({ gitFail: 'throw', agentListThrow: true, usageThrow: true })
  await fire(h, 'session.start', {})
  await settle()
  const notes = h.logs.filter(l => l.opts && l.opts.to === 'debug' && l.text.startsWith('session-board'))
  assert.ok(notes.length >= 3, `debug notes: ${notes.length}, want at least 3`)
  for (const [src, re] of [['git', /git/i], ['agents', /agent/i], ['usage', /usage|context/i]]) {
    assert.ok(notes.some(n => re.test(n.text)), `no debug note names ${src}`)
  }
})

await test('targets: file tools store the file name only', () => {
  const cases = [['Read', { file_path: '/home/u/work/app.ts' }], ['Edit', { file_path: '/home/u/work/app.ts' }], ['Write', { file_path: '/home/u/work/app.ts' }], ['MultiEdit', { file_path: '/home/u/work/app.ts' }], ['NotebookEdit', { notebook_path: '/home/u/work/app.ts' }]]
  for (const [tool, input] of cases) {
    const { rec, text } = runTarget(tool, input)
    same(rec.f, 'app.ts', `${tool} target`)
    assert.ok(!text.includes('/home/u'), `${tool} stored a folder: ${text.slice(0, 120)}`)
  }
})

await test('targets: an MCP tool stores no target, even when its input has a path', () => {
  const { rec, text } = runTarget('mcp__compass__hr_read', { path: 'Compass/HR/Terminations-2026' })
  same(rec.f, '', 'target name')
  assert.ok(!text.includes('Terminations'), `MCP path reached the detail: ${text.slice(0, 160)}`)
})

await test('targets: a folder path stores no name (Grep)', () => {
  const { rec, text } = runTarget('Grep', { path: '/Users/jdoe', pattern: 'TODO' })
  same(rec.f, '', 'target name')
  assert.ok(!text.includes('jdoe'), `folder path reached the detail: ${text.slice(0, 160)}`)
})

await test('targets: a tool outside the file-tool allow-list stores no target', () => {
  const { rec, text } = runTarget('Lsp', { file_path: '/repo/private/plan.md' })
  same(rec.f, '', 'target name')
  assert.ok(!text.includes('plan.md'), `name reached the detail: ${text.slice(0, 160)}`)
})

// Names follow plain-diff's isSecretPath, with the exceptions below.
await test('targets: names that look secret are stored as (secret file)', () => {
  const names = ['.env', '.env.production', 'server.pem', 'api.key', 'id_rsa', 'id_ed25519', 'credentials.json', '.npmrc', '.netrc', 'secrets.yaml', 'cert.p12', 'cert.pfx', '.git-credentials', 'prod.tfvars', 'terraform.tfstate', 'Prod.TFSTATE', 'terraform.tfstate.backup', 'x.tfstate.1700000000.backup', 'kubeconfig', 'wp-config.php', 'AuthKey_ABC123DEFG.p8', 'signing.p8']
  for (const n of names) same(runTarget('Read', { file_path: '/repo/' + n }).rec.f, '(secret file)', `name ${n}`)
})

await test('targets: plain-diff exceptions keep their names (.env.example, .env.sample, .env.template, credentials.ts)', () => {
  for (const n of ['.env.example', '.env.sample', '.env.template', 'credentials.ts', 'config', 'wp-config-sample.php', 'terraform.md']) same(runTarget('Read', { file_path: '/repo/' + n }).rec.f, n, `name ${n}`)
})

await test('safe-stop: a run from a plugin or another non-user origin does nothing', async () => {
  for (const kind of ['plugin', 'peer', 'coordinator', 'scheduled-trigger', 'auto-continuation']) {
    const h = await start({ python: pyOk(), env: { HOME: '/home/u' } })
    await fire(h, 'command.run', { command: 'safe-stop', args: '', origin: { kind, name: 'other-plugin' } })
    same([h.submitted.length, h.pythonCalls.length], [0, 0], `origin ${kind}: prompts sent, python calls`)
  }
})

await test('safe-stop: the person\'s own run (composer origin) still sends', async () => {
  const h = await start({ python: pyOk(), env: { HOME: '/home/u' } })
  await fire(h, 'command.run', { command: 'safe-stop', args: '', origin: { kind: 'composer' } })
  same(h.submitted.length, 1, 'composer origin: prompts sent')
})

await test('safe-stop: a rejected prompt submit says could not send, not sent', async () => {
  const h = await start({ python: pyOk(), env: { HOME: '/home/u' }, submitFails: true })
  const out = await safe(h, '')
  assert.ok(out.text.includes('could not send') && !out.text.includes('Safe stop sent'), `reply: ${out.text}`)
})

await test('safe-stop: the reply says the prompt is queued until the session is idle', async () => {
  const h = await start({ python: pyOk(), env: { HOME: '/home/u' } })
  const out = await safe(h, '')
  assert.ok(/queued|idle/i.test(out.text), `reply: ${out.text}`)
})

// Real row shape: pid, sessionId, cwd, status; a waiting row also has waitingFor.
await test('agents json: status waiting is waiting with a permission ask, not unknown', () => {
  const rows = []
  for (let i = 1; i <= 4; i++) rows.push({ pid: i, sessionId: sid(i), cwd: '/x/a', status: 'busy' })
  for (let i = 5; i <= 10; i++) rows.push({ pid: i, sessionId: sid(i), cwd: '/x/a', status: 'idle' })
  rows.push({ pid: 11, sessionId: sid(11), cwd: '/x/a', status: 'waiting', waitingFor: 'Bash permission' })
  const parsed = lib.parseAgentsJson(JSON.stringify(rows))
  const count = s => parsed.filter(r => r.state === s).length
  same([count('working'), count('waiting'), count('unknown')], [4, 7, 0], 'states of the 11 rows')
  same(parsed.filter(r => r.ask).map(r => r.id), [sid(11)], 'the one ask row')
  const [asked] = rowsFor(parsed, []).filter(r => r.ask)
  same([asked && asked.state, asked && lib.rowText(asked, 80).includes('permission')], ['waiting', true], 'merged row')
})

await test('polling: heartbeats stop calling claude agents once the pane closes', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'command.run', { command: 'board', args: '' })
  await closePane(h)
  h.agentCalls.length = 0
  for (let i = 0; i < 5; i++) { h.now += 30_000; await tickBeat(h) }
  same(h.agentCalls.length, 0, 'claude agents calls after the pane closed')
})

// Backstop when no close arrives: N = 10 refreshes with no /board call.
await test('polling: with no close and no /board call, board refreshes stop after 10 beats', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'command.run', { command: 'board', args: '' })
  h.agentCalls.length = 0
  for (let i = 0; i < 30; i++) { h.now += 30_000; await tickBeat(h) }
  assert.ok(h.agentCalls.length >= 1 && h.agentCalls.length <= 10, `claude agents calls over 30 beats: ${h.agentCalls.length}, want 1 to 10`)
})

await test('clear: a flush before the new session id binds does not recreate the old entry', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'session.end', { sessionId: ID, reason: 'clear' })
  h.now += 30_000
  await tickBeat(h) // the host still answers the old id
  same(h.store.has('sess:' + ID), false, 'old entry written again before the new id bound')
  h.sid = NEW_ID
  h.now += 30_000
  await tickBeat(h)
  same(h.store.has('sess:' + NEW_ID), true, 'new entry once the new id binds')
})

await test('heartbeat: with only the stamp changed, detail is not rewritten; sess at most once a beat', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.writes.length = 0
  for (let i = 0; i < 4; i++) { h.now += 30_000; await tickBeat(h) }
  same(h.writes.filter(k => !k.startsWith('sess:')), [], 'writes outside sess: over 4 beats')
  assert.ok(h.writes.length <= 4, `store writes over 4 beats: ${h.writes.length}, want at most 4`)
})

// The cadence constants. The session-board Cost line names them (decision session-board-mod-limits, "The heartbeat").
await test('heartbeat: HEARTBEAT_MS is 30 s, GIT_IDLE_MS 5 min, MAX_POLLS 10, and the live beat runs at HEARTBEAT_MS', async () => {
  same(lib.HEARTBEAT_MS, 30_000, 'HEARTBEAT_MS')
  same(lib.GIT_IDLE_MS, 300_000, 'GIT_IDLE_MS')
  same(lib.MAX_POLLS, 10, 'MAX_POLLS')
  const h = await start()
  await fire(h, 'session.start', {})
  same(h.beats.filter(b => b.live).map(b => b.ms), [lib.HEARTBEAT_MS], 'live beat periods')
})

await test('read cap: all 200 entries appear in the board', async () => {
  const seed = Array.from({ length: 200 }, (_, i) => ['sess:' + sid(i + 1), raw({ repo: 'r' + (i + 1) })])
  const h = await start({ seed })
  same((await lines(h)).length, 202, 'board lines: band, header, 200 rows')
})

await test('read cap: above 200, the pane gives the true count not shown and never drops the newest live rows', async () => {
  const seed = []
  for (let i = 1; i <= 245; i++) seed.push(['sess:' + sid(i), raw({ repo: 'old-' + i, at: NOW - 60_000 - i })])
  for (let i = 1; i <= 5; i++) seed.push(['sess:' + sid(900 + i), raw({ repo: 'live-' + i, at: NOW })])
  const h = await start({ seed })
  const text = await boardText(h)
  for (let i = 1; i <= 5; i++) assert.ok(text.includes('live-' + i), `live-${i} is missing from the board`)
  const texts = paneTexts(await pane(h))
  assert.ok(texts.includes('+210 more not shown'), `pane says ${JSON.stringify(texts.filter(t => t.includes('more')))}, want +210`)
})

// ---- heartbeat git reads while idle

await test('heartbeat: an idle session with a working git reader stays update-ready on every beat of 10 minutes, with a few git reads', async () => {
  const h = await start({ fake: true })
  await fire(h, 'session.start', {})
  const before = h.gitCalls.length
  for (let i = 1; i <= 20; i++) {
    await advance(h, 30_000)
    same((await lines(h))[0], '0 working, 1 waiting, update-ready 1 of 1', `band after ${i * 30} s idle`)
  }
  const reads = h.gitCalls.length - before
  assert.ok(reads >= 1 && reads <= 3, `git reads over 20 idle beats: ${reads}, want 1 to 3`)
})

// An idle session reads git at a turn end and on attach. Otherwise it waits about 5 minutes between reads, and it
// still writes its entry on every beat. The windows are literal: no read before 4.5 minutes, one by 6 minutes.
await test('idle back-off: an idle session runs no git read for 4.5 minutes, and its entry stays fresh', async () => {
  const h = await start({ fake: true })
  await fire(h, 'session.start', {})
  const before = h.gitCalls.length
  await advance(h, 270_000)
  same(h.gitCalls.length - before, 0, 'git reads over 4.5 idle minutes')
  const e = h.store.get('sess:' + ID)
  assert.ok(e && lib.isFresh(e, h.now), `entry stamped ${e && e.at}, not fresh at ${h.now}`)
})

await test('idle back-off: a turn end runs one git read', async () => {
  const h = await start({ fake: true })
  await fire(h, 'session.start', {})
  await advance(h, 100_000)
  const before = h.gitCalls.length
  await fire(h, 'turn.start', { text: '', turnId: 't1' })
  await fire(h, 'turn.complete', { durationMs: 500, isAborted: false, turnId: 't1' })
  same(h.gitCalls.length - before, 1, 'git reads at one turn end')
})

await test('idle back-off: a client attaching runs one git read', async () => {
  const h = await start({ fake: true })
  await fire(h, 'session.start', {})
  await advance(h, 100_000)
  const before = h.gitCalls.length
  await fire(h, 'session.attach', { surface: 'desktop', clientId: 'desktop:default' })
  await settle()
  same(h.gitCalls.length - before, 1, 'git reads at one attach')
})

await test('idle back-off: a session that stays idle reads git again after the back-off, and not before', async () => {
  const h = await start({ fake: true })
  await fire(h, 'session.start', {})
  const before = h.gitCalls.length
  const readsAfter = async ms => { await advance(h, ms); return h.gitCalls.length - before }
  same(await readsAfter(270_000), 0, 'git reads by 4.5 min')
  same(await readsAfter(90_000), 1, 'git reads by 6 min')
  same(await readsAfter(210_000), 1, 'git reads by 9.5 min')
  same(await readsAfter(150_000), 2, 'git reads by 12 min')
})

await test('heartbeat: a working session starts no git read on the beat', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'turn.start', { text: '', turnId: 't1' })
  const before = h.gitCalls.length
  for (let i = 0; i < 3; i++) { h.now += 30_000; await tickBeat(h) }
  same(h.gitCalls.length - before, 0, 'git reads started over 3 beats while working')
})

await test('heartbeat: one git read at a time; with a stuck reader, 3 beats start one read', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.gitHang = true
  h.now += 300_000 // past the idle back-off: the next beat reads
  const before = h.gitCalls.length
  for (let i = 0; i < 3; i++) { h.now += 30_000; await tickBeat(h) }
  same(h.gitCalls.length - before, 1, 'git reads started over 3 beats with one in flight')
})

await test('heartbeat: a failing git read makes the reading unknown, so no update-ready', async () => {
  for (const mode of ['throw', 'exit']) {
    const h = await start()
    await fire(h, 'session.start', {})
    h.gitFail = mode
    h.now += 330_000 // past the idle back-off: this beat reads
    await tickBeat(h)
    same((await lines(h))[0], '0 working, 1 waiting, update-ready 0 of 1', `band after a ${mode} on the beat`)
  }
})

// ---- safe-stop, hook speed, resume, late git reads, sweep

const CLEAN_REPLY = { exitCode: 0, stdout: '# branch.head main\n# branch.ab +0 -0\n', stderr: '' }
const DIRTY_REPLY = { exitCode: 0, stdout: '# branch.head main\n# branch.ab +0 -0\n1 .M N... 100644 100644 100644 a b a.ts\n', stderr: '' }

await test('safe-stop: python runs isolated (-I) with its cwd at the config folder, plan and run', async () => {
  for (const args of ['plan', '']) {
    const h = await start({ python: pyOk(), env: { HOME: '/home/u' } })
    await safe(h, args)
    const argv = h.pythonCalls[0] ?? []
    assert.ok(argv.includes('-I'), `argv has no -I (args ${JSON.stringify(args)}): ${argv.join(' ')}`)
    same((h.pythonOpts[0] ?? {}).cwd, '/home/u/.claude', `init cwd (args ${JSON.stringify(args)})`)
  }
})

await test('turn start and a permission ask return within 200 ms when a store write or the session id never answers', async () => {
  for (const flag of ['hangStore', 'hangId']) {
    const h = await start()
    await fire(h, 'session.start', {})
    h[flag] = true
    same(await within(200, fire(h, 'turn.start', { text: '', turnId: 't1' })), 'done', `turn.start with ${flag}`)
  }
  for (const flag of ['hangStore', 'hangId']) {
    const h = await start()
    await fire(h, 'session.start', {})
    h[flag] = true
    same(await within(200, fire(h, 'tool.check', { tool: 'Edit', input: { file_path: '/r/a.ts' }, tool_use_id: 'e1' }, 'ask')), 'done', `ask with ${flag}`)
  }
})

await test('resume: after a resume end the beat keeps running and writes under the new id; entry fresh at 130 s', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  await fire(h, 'session.end', { sessionId: ID, reason: 'resume' })
  h.sid = NEW_ID
  for (let i = 0; i < 4; i++) { h.now += 30_000; await tickBeat(h) }
  h.now += 10_000 // 130 s after the resume; the last beat was at 120 s
  const e = h.store.get('sess:' + NEW_ID)
  assert.ok(e, 'no entry under the new id')
  assert.ok(lib.isFresh(e, h.now), `entry stamped ${e && e.at}, not fresh at ${h.now}`)
})

await test('git: a read started before the latest turn start is dropped when it lands late', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.gitManual = true
  h.now += 330_000
  await tickBeat(h) // idle beat past the back-off: a clean read starts and is held
  const cleanRead = h.gitPending[0]
  await fire(h, 'turn.start', { text: '', turnId: 't1' })
  await fire(h, 'tool.check', { tool: 'Edit', input: { file_path: '/r/a.ts' }, tool_use_id: 'e1' }, 'allow')
  await fire(h, 'turn.complete', { durationMs: 500, isAborted: false, turnId: 't1' }) // turn-end read starts and is held
  h.gitPending[1].resolve(DIRTY_REPLY) // the dirty read lands first
  await settle()
  cleanRead.resolve(CLEAN_REPLY) // the old clean read lands last
  await settle()
  same(h.store.get('sess:' + ID).dirty, 1, 'final entry dirty count')
  same((await lines(h))[0], '0 working, 1 waiting, update-ready 0 of 1', 'band after the late landing')
})

await test('session end: a read in flight when the session ends writes neither record', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.gitManual = true
  h.now += 330_000
  await tickBeat(h) // beat read held
  await fire(h, 'turn.complete', { durationMs: 500, isAborted: false, turnId: 't1' }) // turn-end read held
  await fire(h, 'session.end', { sessionId: ID, reason: 'other' })
  h.gitPending[0].resolve(CLEAN_REPLY)
  h.gitPending[1].resolve(DIRTY_REPLY)
  await settle()
  same([h.store.has('sess:' + ID), h.store.has('detail:' + ID)], [false, false], 'records after the late landings')
})

await test('sweep: an entry and detail past a day stay while claude agents lists that session', async () => {
  const h = await start({
    agents: [{ sessionId: OTHER, cwd: '/x/other', status: 'busy' }],
    seed: [
      ['sess:' + OTHER, raw({ repo: 'other', at: NOW - 86_400_001 })],
      ['detail:' + OTHER, { v: 1, at: NOW - 86_400_001, recent: [], files: 0, agents: [], spawns: {}, perm: { ask: 0, deny: 0, wait: 0 }, receipt: null }],
    ],
  })
  await boardText(h)
  same([h.store.has('sess:' + OTHER), h.store.has('detail:' + OTHER)], [true, true], 'live session records after the sweep')
})

await test('sweep: when the sweep removes this session\'s detail, the next beat writes it again', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.now += 2 * 86_400_000 // the own entry is now a day past its last beat
  await boardText(h) // the sweep removes the own entry and detail
  same(h.store.has('detail:' + ID), false, 'sweep removed the detail')
  h.now += 30_000
  await tickBeat(h)
  same(h.store.has('detail:' + ID), true, 'detail written again on the next beat')
})

await test('safe-stop: a prompt path past the 4000-character cap is not reported as sent without saying it was cut', async () => {
  const longPrompt = '/home/u/' + 'p'.repeat(4500) + '.md'
  const h = await start({ python: pyOk(HANDOFF, longPrompt), env: { HOME: '/home/u' } })
  const out = await safe(h, '')
  if (out.text.startsWith('Safe stop sent')) {
    assert.ok(/cut|truncat|shortened/i.test(out.text), `sent without saying the prompt was cut: ${out.text.slice(0, 120)}`)
  }
})

await test('permission ask with no tool id writes nothing to the store', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.writes.length = 0
  await fire(h, 'tool.check', { tool: 'Edit', input: { file_path: '/r/a.ts' } }, 'ask')
  same(h.writes, [], 'store writes for an ask with no id')
})

// ---- sweep, clear, git back-off, config folder

// A pure helper the module must export.
const need = name => {
  if (!(name in lib)) throw new Error(`missing export ${name}`)
  return lib[name]
}
const DAY_OLD_SEED = () => [
  ['sess:' + OTHER, raw({ repo: 'other', at: NOW - 86_400_001 })],
  ['detail:' + OTHER, { v: 1, at: NOW - 86_400_001, recent: [], files: 0, agents: [], spawns: {}, perm: { ask: 0, deny: 0, wait: 0 }, receipt: null }],
]

await test('sweep: unusable claude agents output with exit 0 removes nothing', async () => {
  for (const out of ['Update available\n[]', '', '{"sessions":[]}', '"[]"', '5']) {
    const h = await start({ agents: out, seed: DAY_OLD_SEED() })
    await boardText(h)
    same([h.store.has('sess:' + OTHER), h.store.has('detail:' + OTHER)], [true, true], `records after output ${JSON.stringify(out)}`)
  }
})

await test('sweep: a valid empty array is a real list with no live session, so day-old records go', async () => {
  const h = await start({ agents: [], seed: DAY_OLD_SEED() })
  await boardText(h)
  same([h.store.has('sess:' + OTHER), h.store.has('detail:' + OTHER)], [false, false], 'records after []')
})

await test('clear: a flush that holds the old id and lands after the clear does not recreate the old entry', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.holdStore = true
  const turn = fire(h, 'turn.start', { text: '', turnId: 't1' }) // its flush holds at the store write
  await settle()
  same(h.held.length, 1, 'flushes held at a write')
  await fire(h, 'session.end', { sessionId: ID, reason: 'clear' })
  for (const g of h.held) g.go() // the held write lands after the clear
  await turn
  await settle()
  same(h.store.has('sess:' + ID), false, 'old entry after the held flush landed')
})

await test('git back-off: a turn-end read restarts the idle window; the next idle read comes 5 to 6 minutes after the turn end', async () => {
  const h = await start({ fake: true })
  await fire(h, 'session.start', {})
  await advance(h, 240_000)
  const before = h.gitCalls.length
  await fire(h, 'turn.start', { text: '', turnId: 't1' })
  await fire(h, 'turn.complete', { durationMs: 500, isAborted: false, turnId: 't1' })
  same(h.gitCalls.length - before, 1, 'git reads at the turn end')
  await advance(h, 270_000)
  same(h.gitCalls.length - before, 1, 'git reads 4.5 min after the turn end')
  await advance(h, 90_000)
  same(h.gitCalls.length - before, 2, 'git reads 6 min after the turn end')
})

// Config folder for safe-stop: CLAUDE_CONFIG_DIR, else USERPROFILE, else HOME on Windows.
await test('config folder: on win32, USERPROFILE is used before the MSYS-style HOME', () => {
  const configDir = need('configDir')
  const got = configDir({ HOME: '/c/Users/x', USERPROFILE: 'C:\\Users\\x' }, 'win32')
  assert.match(String(got), /^C:[\\/]Users[\\/]x[\\/]\.claude$/, `configDir on win32 is ${JSON.stringify(got)}`)
})

await test('config folder: CLAUDE_CONFIG_DIR wins; a posix HOME gives HOME/.claude', () => {
  const configDir = need('configDir')
  same(configDir({ CLAUDE_CONFIG_DIR: 'D:\\cfg', HOME: '/c/Users/x', USERPROFILE: 'C:\\Users\\x' }, 'win32'), 'D:\\cfg', 'CLAUDE_CONFIG_DIR')
  same(configDir({ HOME: '/home/u' }, 'linux'), '/home/u/.claude', 'posix HOME')
})

// ---- the question-box check: AskUserQuestion is refused while this session's own work runs

// The AskUserQuestion check alone, matched on its tool (the observer's tool.check matches every tool).
async function askBox(h, e = {}, decision = 'allow') {
  const hook = h.hooks.find(x => x.event === 'tool.check' && x.matcher.tool === 'AskUserQuestion')
  if (!hook) throw new Error('no AskUserQuestion check')
  return hook.fn(h.$, { tool: 'AskUserQuestion', input: { questions: [] }, tool_use_id: 'q1', ...e }, async () => ({ decision }))
}
async function bashBackground(h, useId, taskId) {
  const hook = h.hooks.find(x => x.event === 'tool.call')
  await hook.fn(h.$, { tool: 'Bash', input: { command: 'make test', run_in_background: true }, tool_use_id: useId }, async () => ({ result: { stdout: '', stderr: '', interrupted: false, backgroundTaskId: taskId } }))
}
const notice = (taskId, status = 'completed') => `<task-notification>\n<task-id>${taskId}</task-id>\n<status>${status}</status>\n<summary>done</summary>\n</task-notification>`
async function receive(h, text, kind = 'task-notification') {
  const hook = h.hooks.find(x => x.event === 'session.receive')
  if (!hook) throw new Error('no session.receive hook')
  return hook.fn(h.$, { origin: { kind }, text }, async e => e)
}
const PYOK = () => ({ exitCode: 0, stdout: '', stderr: '' })
const guardLines = h => h.pythonCalls.filter(a => a.includes(lib.QUESTION_RULE)) // the question box's own guard.log starts

await test('question box: a live agent refuses it, and the refusal says what to do instead', async () => {
  const h = await start({ liveAgents: [{ id: 'ag1', type: 'Explore', status: 'running', description: 'x' }], python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  const r = await askBox(h)
  same(r && r.decision, 'deny', 'verdict')
  assert.match(r.reason, /1 agent/, 'the reason counts the agents')
  assert.match(r.reason, /reply/i, 'the reason says to ask in the reply')
  assert.match(r.reason, /waiting page/i, 'the reason names the waiting page')
  // Every question goes to the page writer in the same turn it is asked, with no clock.
  assert.match(r.reason, /same turn/i, 'the reason sends the question to the page writer in the same turn')
  assert.match(r.reason, /page'?s? writer/i, 'the reason names the page writer')
  assert.doesNotMatch(r.reason, /5[ -]min|five minutes/i, 'the reason has no 5-minute wait')
  assert.doesNotMatch(r.reason, /and on the waiting page instead/, 'the reason does not send the question to the page at once')
  assert.match(r.reason, /keep working/i, 'the reason says to keep working')
  await settle()
  same(guardLines(h).length, 1, 'one guard.log line per refusal')
  assert.ok(guardLines(h)[0].includes('deny'), 'the guard.log line is a deny')
})

await test('question box: a live background command refuses it, until its notice arrives', async () => {
  const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  await bashBackground(h, 'b1', 'task1')
  const r = await askBox(h)
  same(r && r.decision, 'deny', 'verdict while it runs')
  assert.match(r.reason, /1 background task/, 'the reason counts the tasks')
  same((await receive(h, notice('task1'))).text, notice('task1'), 'the notice passes on unchanged')
  same((await askBox(h)).decision, 'allow', 'verdict after its notice')
})

// The built-in sec-default mod passes every classic.* event on, so a user mod's classic.* hook never runs.
await test('register: adds no classic.* hook', async () => {
  const h = await start()
  same(h.hooks.filter(x => x.event.startsWith('classic.')).map(x => x.event), [], 'classic hooks')
})

await test('question box: a TaskStop that answers without error clears its background task', async () => {
  const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  await bashBackground(h, 'b1', 'task1')
  same((await askBox(h)).decision, 'deny', 'verdict before the stop')
  await callTool(h, 'TaskStop', { result: { message: 'stopped', task_id: 'task1', task_type: 'local_bash' } }, { task_id: 'task1' })
  same((await askBox(h)).decision, 'allow', 'verdict after the stop')
})

await test('question box: a TaskStop by its deprecated shell_id input clears its background task', async () => {
  const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  await bashBackground(h, 'b1', 'task1')
  same((await askBox(h)).decision, 'deny', 'verdict before the stop')
  await callTool(h, 'TaskStop', { result: { message: 'stopped', task_id: 'task1', task_type: 'local_bash' } }, { shell_id: 'task1' })
  same((await askBox(h)).decision, 'allow', 'verdict after the stop')
})

await test('question box: a TaskStop that throws, errors or is refused leaves its background task tracked', async () => {
  const failed = [
    new Error('host failed'),
    { result: { message: 'not running', task_id: 'task1' }, isError: true },
    { deny: 'refused' },
  ]
  for (const answer of failed) {
    const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
    await fire(h, 'session.start', {})
    await bashBackground(h, 'b1', 'task1')
    await callTool(h, 'TaskStop', answer, { task_id: 'task1' })
    const r = await askBox(h)
    same(r.decision, 'deny', `verdict after a failed stop (${answer instanceof Error ? 'throw' : JSON.stringify(answer)})`)
    assert.match(r.reason, /1 background task\b/, 'the task still counts')
    await callTool(h, 'TaskStop', { result: { message: 'stopped', task_id: 'task1', task_type: 'local_bash' } }, { task_id: 'task1' })
    same((await askBox(h)).decision, 'allow', 'verdict after a stop that succeeds')
  }
})

await test('question box: a TaskStop naming an unknown id leaves the other tracked tasks tracked', async () => {
  const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  await bashBackground(h, 'b1', 'task1')
  await bashBackground(h, 'b2', 'task2')
  await callTool(h, 'TaskStop', { result: { message: 'stopped', task_id: 'nope', task_type: 'local_bash' } }, { task_id: 'nope' })
  const r = await askBox(h)
  same(r.decision, 'deny', 'verdict after a stop of an unknown id')
  assert.match(r.reason, /2 background tasks/, 'both tracked tasks still count')
  await callTool(h, 'TaskStop', { result: { message: 'stopped', task_id: 'task1', task_type: 'local_bash' } }, { task_id: 'task1' })
  const left = await askBox(h)
  assert.match(left.reason, /1 background task\b/, 'only the stopped task left the count')
})

await test('question box: a TaskStop of a task that already ended ("No task found") clears it, thrown or as an error result', async () => {
  const gone = [
    new Error('No task found with ID: task1'),
    { result: 'No task found with ID: task1', isError: true },
    { result: { message: 'No task found with ID: task1' }, is_error: true },
  ]
  for (const answer of gone) {
    const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
    await fire(h, 'session.start', {})
    await bashBackground(h, 'b1', 'task1')
    await bashBackground(h, 'b2', 'task2')
    await callTool(h, 'TaskStop', answer, { task_id: 'task1' })
    const r = await askBox(h)
    assert.match(r.reason, /1 background task\b/, `only task1 left the count (${answer instanceof Error ? 'throw' : JSON.stringify(answer)})`)
  }
})

await test('question box: a TaskStop that fails any other way, or names another id, keeps the task', async () => {
  const other = [
    new Error('No task found with ID: task2'),
    { result: 'No task found with ID: task2', isError: true },
    { result: { message: 'permission refused' }, is_error: true },
  ]
  for (const answer of other) {
    const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
    await fire(h, 'session.start', {})
    await bashBackground(h, 'b1', 'task1')
    await callTool(h, 'TaskStop', answer, { task_id: 'task1' })
    same((await askBox(h)).decision, 'deny', `task1 stays tracked (${answer instanceof Error ? 'throw' : JSON.stringify(answer)})`)
  }
})

await test('question box: a TaskStop result with is_error true is no stop', async () => {
  const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  await bashBackground(h, 'b1', 'task1')
  await callTool(h, 'TaskStop', { result: { message: 'stopped', task_id: 'task1', task_type: 'local_bash' }, is_error: true }, { task_id: 'task1' })
  same((await askBox(h)).decision, 'deny', 'verdict after an is_error stop')
})

await test('question box: a TaskStop with no task_id takes the id from the message "Successfully stopped task: <id>"', async () => {
  const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  await bashBackground(h, 'b1', 'task1')
  await callTool(h, 'TaskStop', { result: { message: 'Successfully stopped task: task1 (sleep 99)' } }, {})
  same((await askBox(h)).decision, 'allow', 'verdict after the stop')
})

await test('session start: a result with is_error true is no start', async () => {
  const h = await start({ liveAgents: [], python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  await callTool(h, 'mcp__ccd_session__start_session', { result: { content: [{ type: 'text', text: 'session_x started' }] }, is_error: true })
  same((await askBox(h)).decision, 'allow', 'verdict')
})

await test('question box: a background workflow refuses it from its start, until its notice arrives', async () => {
  const h = await start({ python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  const hook = h.hooks.find(x => x.event === 'tool.call')
  await hook.fn(h.$, { tool: 'Workflow', input: {}, tool_use_id: 'w1' }, async () => ({ result: { status: 'async_launched', taskId: 'wf1' } }))
  same((await askBox(h)).decision, 'deny', 'verdict after its start')
  await receive(h, notice('wf1'))
  same((await askBox(h)).decision, 'allow', 'verdict after its notice')
})

await test('question box: nothing running lets it through', async () => {
  const h = await start({ liveAgents: [{ id: 'ag1', type: 'Explore', status: 'completed', description: 'x' }, { id: 'ag2', type: 'x', status: 'idle', description: 'x' }] })
  await fire(h, 'session.start', {})
  same((await askBox(h)).decision, 'allow', 'ended and idle agents do not count')
  same(h.pythonCalls.length, 0, 'an allowed box starts no process')
})

await test('question box: the asking agent does not count itself', async () => {
  const h = await start({ liveAgents: [{ id: 'ag1', type: 'x', status: 'running', description: 'x' }] })
  await fire(h, 'session.start', {})
  same((await askBox(h, { agentId: 'ag1' })).decision, 'allow', 'its own loop')
})

await test('question box: an unreadable agent list fails open and says unknown', async () => {
  const h = await start({ agentListThrow: true, python: PYOK, env: { HOME: '/home/u' } })
  await fire(h, 'session.start', {})
  same((await askBox(h)).decision, 'allow', 'verdict')
  await settle()
  assert.ok(h.logs.some(l => /unknown/.test(l.text)), 'the debug log says unknown')
  same(guardLines(h).length, 1, 'one guard.log line')
  assert.ok(guardLines(h)[0].includes('noted') && guardLines(h)[0].some(x => /unknown/.test(String(x))), 'it is a noted unknown line')
})

await test('question box: a hung agent list fails open within its read budget', async () => {
  const h = await start({ fake: false })
  await fire(h, 'session.start', {})
  h.$.agent.list = () => new Promise(() => {})
  same(await within(lib.READ_BUDGET_MS + 1500, askBox(h)), 'done', 'the check returns')
})

await test('question box: an earlier deny stands and costs no read', async () => {
  const h = await start({ liveAgents: [] })
  await fire(h, 'session.start', {})
  let reads = 0
  h.$.agent.list = async () => { reads++; return [] }
  same((await askBox(h, {}, 'deny')).decision, 'deny', 'verdict')
  same(reads, 0, 'no agent read')
})

// One tool call through the tool.call hook; `answer` is what the rest of the chain returns, or throws.
async function callTool(h, tool, answer, input = {}) {
  try { await chain(h, 'tool.call', { ...input, tool, tool_use_id: 'u-' + tool }, async () => { if (answer instanceof Error) throw answer; return answer }) } catch { /* the call failed */ }
}
const STARTED = { result: { content: [{ type: 'text', text: 'session_x started' }] } }

const LANE_START_TOOL = 'mcp__start-lane__start_lane' // the start-lane mod's start (mods/start-lane registers this name)
const APP_START_TOOL = 'mcp__ccd_session__start_session' // the app's start, which start_lane calls
for (const tool of ['mcp__ccd_session__start_session', LANE_START_TOOL, 'mcp__claude-code-remote__create_session']) {
  await test(`question box: a session that started a session is refused, with nothing running (${tool})`, async () => {
    const h = await start({ liveAgents: [], python: PYOK, env: { HOME: '/home/u' } })
    await fire(h, 'session.start', {})
    await callTool(h, tool, STARTED)
    const r = await askBox(h)
    same(r && r.decision, 'deny', 'verdict')
    assert.match(r.reason, /started 1 session\b/, 'the reason counts the started sessions')
    assert.match(r.reason, /waiting page/i, 'the reason names the waiting page')
    // Every question goes to the page writer in the same turn it is asked, with no clock.
    assert.match(r.reason, /same turn/i, 'the reason sends the question to the page writer in the same turn')
    assert.match(r.reason, /page'?s? writer/i, 'the reason names the page writer')
    assert.doesNotMatch(r.reason, /5[ -]min|five minutes/i, 'the reason has no 5-minute wait')
    assert.doesNotMatch(r.reason, /and on the waiting page instead/, 'the reason does not send the question to the page at once')
    assert.match(r.reason, /keep working/i, 'the reason says to keep working')
    await callTool(h, tool, STARTED)
    assert.match((await askBox(h)).reason, /started 2 sessions/, 'a second start counts')
    await settle()
    assert.ok(guardLines(h).length >= 1 && guardLines(h)[0].some(x => /started=1/.test(String(x))), 'the guard.log line counts the starts')
  })
}

// The name's one home is hooks/shared_names.py, which the guard's SESSION_TOOL reads (ruling own-translator-every-family).
await test("question box: the desktop start tool is the name shared_names.py holds", async () => {
  const { readFileSync } = await import('node:fs')
  const shared = readFileSync(fileURLToPath(new URL('../../hooks/shared_names.py', import.meta.url)), 'utf8')
  const m = /^DESKTOP_START_TOOL = "([^"]+)"$/m.exec(shared)
  assert.ok(m && lib.startsSession(m[1]), `shared_names.py DESKTOP_START_TOOL ${m && m[1]} is not a start`)
})

// The start-lane name is one string in two files: hooks/shared_names.py (START_LANE_TOOL, which the Python checks read) and
// mods/start-lane/hooks/register.mjs (the name the mod registers, and its tool.run hook matches).
await test('question box: the start-lane tool is the name shared_names.py holds, and the start-lane mod registers the same name', async () => {
  const { readFileSync } = await import('node:fs')
  const shared = readFileSync(fileURLToPath(new URL('../../hooks/shared_names.py', import.meta.url)), 'utf8')
  const mod = readFileSync(fileURLToPath(new URL('../start-lane/hooks/register.mjs', import.meta.url)), 'utf8')
  const py = /^START_LANE_TOOL = "([^"]+)"$/m.exec(shared)
  const reg = /tool: "(mcp__start-lane__[^"]+)"/.exec(mod)
  assert.ok(py, 'shared_names.py has no START_LANE_TOOL line')
  assert.ok(reg, 'register.mjs has no tool.run tool name')
  assert.equal(reg[1], py[1], 'the mod registers a different name than START_LANE_TOOL')
  assert.ok(lib.startsSession(py[1]), `START_LANE_TOOL ${py[1]} is not in SESSION_START_TOOLS`)
})

await test('question box: a failed or refused session start leaves it open', async () => {
  const h = await start({ liveAgents: [] })
  await fire(h, 'session.start', {})
  await callTool(h, 'mcp__ccd_session__start_session', { result: 'no such repo', isError: true, text: 'no such repo' })
  await callTool(h, 'mcp__claude-code-remote__create_session', { deny: 'refused' })
  await callTool(h, 'mcp__claude-code-remote__create_session', new Error('host failed'))
  same((await askBox(h)).decision, 'allow', 'verdict')
})

await test('question box: a tool that only looks like a session start leaves it open', async () => {
  const h = await start({ liveAgents: [] })
  await fire(h, 'session.start', {})
  for (const tool of ['mcp__claude-code-remote__create_session_tags', 'mcp__claude-code-remote__send_message', 'mcp__claude-code-remote__set_session_tags', 'mcp__other__start_session', 'mcp__other__create_session', 'mcp__ccd_session__start_sessions', 'Agent', 'start_session']) {
    await callTool(h, tool, STARTED)
  }
  same((await askBox(h)).decision, 'allow', 'verdict')
})

await test('question box: the start count survives a mod reload and an app restart under the same id', async () => {
  for (const reason of [null, 'prompt_input_exit', 'other']) {
    const h = await start({ liveAgents: [] })
    await fire(h, 'session.start', {})
    await callTool(h, 'mcp__ccd_session__start_session', STARTED)
    await settle()
    if (reason) await fire(h, 'session.end', { sessionId: ID, reason })
    same(h.store.get('started:' + ID) && h.store.get('started:' + ID).n, 1, `the start record after ${reason || 'a reload'}`)
    const h2 = await start({ liveAgents: [], seed: [...h.store] }) // fresh module, same store, same id
    await fire(h2, 'session.start', {})
    await settle()
    same((await askBox(h2)).decision, 'deny', `verdict after ${reason || 'a reload'}`)
  }
})

await test('question box: the sweep clears a dead session\'s start record and keeps a live or own one', async () => {
  const old = { n: 2, at: NOW - 86_400_001 }
  const h = await start({
    agents: [{ sessionId: sid(4), status: 'idle', cwd: '/r' }],
    seed: [['started:' + OTHER, old], ['started:' + sid(3), { n: 1, at: NOW - 86_000_000 }], ['started:' + sid(4), old], ['started:' + ID, old]],
  })
  await fire(h, 'session.start', {})
  await settle()
  same(['started:' + OTHER, 'started:' + sid(3), 'started:' + sid(4), 'started:' + ID].map(k => h.store.has(k)), [false, true, true, true], 'dead old gone; young, live and own kept')
})

await test('question box: a session start under a new id drops the count; under the same id it keeps it', async () => {
  const h = await start({ liveAgents: [] })
  await fire(h, 'session.start', {})
  await callTool(h, 'mcp__ccd_session__start_session', STARTED)
  await settle()
  await fire(h, 'session.start', {}) // the same module, the same id
  await settle()
  same((await askBox(h)).decision, 'deny', 'same id keeps the count')
  await fire(h, 'session.end', { sessionId: ID, reason: 'other' })
  h.sid = NEW_ID
  await fire(h, 'session.start', {}) // the same module serves another session
  await settle()
  same((await askBox(h)).decision, 'allow', 'a new id starts at its own count')
  await tickBeat(h)
  same(h.store.has('started:' + NEW_ID), false, "no count written under the new id")
})

await test('question box: a day-old start record beside a fresh board entry keeps all three records', async () => {
  const h = await start({
    agents: [],
    seed: [['sess:' + OTHER, raw()], ['detail:' + OTHER, { v: 1, at: NOW }], ['started:' + OTHER, { n: 1, at: NOW - 86_400_001 }]],
  })
  await fire(h, 'session.start', {})
  await settle()
  same(['sess:', 'detail:', 'started:'].map(k => h.store.has(k + OTHER)), [true, true, true], 'records kept')
})

await test("question box: an in-process resume drops the old count and loads the resumed session's own", async () => {
  const h = await start({ liveAgents: [], seed: [['started:' + NEW_ID, { n: 3, at: NOW }]] })
  await fire(h, 'session.start', {})
  await callTool(h, 'mcp__ccd_session__start_session', STARTED)
  await fire(h, 'session.end', { sessionId: ID, reason: 'resume' })
  h.sid = NEW_ID
  const r = await askBox(h)
  same(r.decision, 'deny', "the resumed session's own count")
  assert.match(r.reason, /started 3 sessions/, 'its count, not the old one added')
  const h2 = await start({ liveAgents: [] })
  await fire(h2, 'session.start', {})
  await callTool(h2, 'mcp__ccd_session__start_session', STARTED)
  await fire(h2, 'session.end', { sessionId: ID, reason: 'resume' })
  h2.sid = NEW_ID
  same((await askBox(h2)).decision, 'allow', 'a resumed session that started none')
  await tickBeat(h2)
  same(h2.store.has('started:' + NEW_ID), false, 'no count written under the resumed id')
})

await test('question box: a /clear keeps the count, and writes it under the new id', async () => {
  const h = await start({ liveAgents: [] })
  await fire(h, 'session.start', {})
  await callTool(h, 'mcp__ccd_session__start_session', STARTED)
  await fire(h, 'session.end', { sessionId: ID, reason: 'clear' })
  h.sid = NEW_ID
  same((await askBox(h)).decision, 'deny', 'verdict after /clear')
  await tickBeat(h)
  same(h.store.get('started:' + NEW_ID) && h.store.get('started:' + NEW_ID).n, 1, 'the count under the new id')
})

await test("question box: GUARD_PY writes one guard.log line through the real guard_core writer", async () => {
  const { spawnSync } = await import('node:child_process')
  const { mkdtempSync, readFileSync, rmSync } = await import('node:fs')
  const { tmpdir } = await import('node:os')
  const { join } = await import('node:path')
  const hooks = fileURLToPath(new URL('../../hooks', import.meta.url))
  const cfg = mkdtempSync(join(tmpdir(), 'sb-guardlog-'))
  try {
    const r = spawnSync(process.platform === 'win32' ? 'python' : 'python3', ['-I', '-B', '-c', lib.GUARD_PY, hooks, ID, 'deny', lib.QUESTION_RULE, 'agents=1 tasks=0'], { cwd: cfg, env: { ...process.env, CLAUDE_CONFIG_DIR: cfg }, encoding: 'utf8' })
    same(r.status, 0, 'python exit: ' + r.stderr)
    const fields = readFileSync(join(cfg, 'guard.log'), 'utf8').trim().split('\t')
    same(fields.slice(1), ['AskUserQuestion', 'deny', 'question-box-while-work', 'agents=1 tasks=0', ID], 'guard.log fields after the time')
  } finally { rmSync(cfg, { recursive: true, force: true }) }
})

// ---- the usage brake (rule usage-brake): the higher all-models five_hour or seven_day reading sets one level, and each refusal names the rule.
// session.measure carries the windows. The rows, each adding to the one below: 88 refuses Workflow; 90 adds session
// starts; 92 adds new-work Agent and Task spawns, and sends one /safe-stop prompt per crossing; 95 refuses every call
// except one git push, status, add or commit line in the main session, and the handoff write. The thresholds are
// literal numbers here, so a change to the table shows up as a test change. Every reading here is a fixture: no case
// reads the machine's usage.

const BRAKE = 'usage-brake'
const win = (kind, percentUsed) => ({ kind, percentUsed, resetsAt: null })
// The override read: 'override' (the LIFTED value in hooks/override.py) only for a call that names this rule, else no lift.
const brakePy = lift => argv => ({ exitCode: 0, stdout: lift && argv.join(' ').includes(BRAKE) ? 'override\n' : 'None\n', stderr: '' })
let callN = 0

// A rate-limit reading, as the host raises session.measure. The usage mock answers the same windows.
async function measure(h, rateLimits) {
  h.rateLimits = rateLimits
  await chain(h, 'session.measure', { rateLimits }, async e => e)
  await settle()
}

// One tool call as the host runs it: the check, then the call. A brake may stop the call at either step.
// refused: the check denied it, or the call never reached the tool. why: what the refusal carries.
async function attempt(h, tool, input = {}, agentId) {
  // The real host puts a tool's arguments beside `tool` on tool.call (`e.command`, `e.file_path`); tool.check carries `input`.
  const e = { ...input, tool, tool_use_id: 'u' + ++callN, ...(agentId ? { agentId } : {}) }
  const verdict = await chain(h, 'tool.check', { tool, input, tool_use_id: e.tool_use_id, ...(agentId ? { agentId } : {}) }, async () => ({ decision: 'allow' }))
  if (verdict && verdict.decision === 'deny') return { refused: true, why: JSON.stringify(verdict) }
  let reached = false
  const ran = async () => { reached = true; return { result: { stdout: '', stderr: '', interrupted: false } } }
  // h.innerStart: the start-lane mod runs inside start_lane's next() and calls the app's start_session through
  // $.mcp.call, which the host raises as a second tool.call. The start happens only if that inner call reaches its tool.
  const toolRuns = h.innerStart && tool === LANE_START_TOOL
    ? () => chain(h, 'tool.call', { ...input, tool: APP_START_TOOL, tool_use_id: e.tool_use_id + '-inner' }, ran)
    : ran
  try {
    const out = await chain(h, 'tool.call', e, toolRuns)
    return { refused: !reached, why: JSON.stringify(out ?? null) }
  } catch (err) {
    return { refused: !reached, why: String((err && err.message) || err) }
  }
}
const expectRefused = (r, why) => {
  assert.ok(r.refused, `${why}: expected a refusal, the call ran`)
  assert.match(r.why, /usage-brake/, `${why}: the refusal does not name rule usage-brake`)
}
const expectRuns = (r, why) => assert.ok(!r.refused, `${why}: expected the call to run, it was refused: ${r.why.slice(0, 120)}`)

async function brakeHost(opts = {}) {
  const h = await start({ python: brakePy(false), ...opts })
  await fire(h, 'session.start', {})
  return h
}

await test('usage brake reader: the higher of seven_day and five_hour sets the level; an empty list, spend_limit or a per-model window sets none', async () => {
  const h = await brakeHost()
  expectRuns(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow before any reading')
  await measure(h, [])
  expectRuns(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow after an empty rateLimits')
  await measure(h, [win('spend_limit', 150), win('seven_day_opus', 99)])
  expectRuns(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow after spend_limit and a per-model window alone')
  await measure(h, [win('five_hour', 10), win('seven_day', 81)])
  expectRuns(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow with both under 82%')
  await measure(h, [win('five_hour', 82)])
  expectRefused(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow with five_hour at 82% alone')
  await measure(h, [win('five_hour', 99), win('seven_day', 40)])
  expectRefused(await attempt(h, 'Read', { file_path: '/x' }), 'Read with five_hour at 99% over seven_day at 40%')
  await measure(h, [win('five_hour', 10), win('seven_day', 82)])
  expectRefused(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow with seven_day at 82% over five_hour at 10%')
  await measure(h, [win('five_hour', 10), win('seven_day', 10)])
  expectRuns(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow after both fall back')
})

await test('usage brake read-out names each window it reads, and the level follows the higher one', async () => {
  const h = await brakeHost()
  await measure(h, [{ kind: 'five_hour', percentUsed: 91, resetsAt: '2027-02-13T22:30:00Z' }, { kind: 'seven_day', percentUsed: 8, resetsAt: '2027-02-20T15:00:00Z' }])
  const t = (await fire(h, 'command.run', { command: 'brake', args: '' })).text
  assert.match(t, /91% of the five-hour limit\nResets Feb 1[34]/, 'the five-hour line')
  assert.match(t, /8% of the seven-day limit\nResets Feb 2[01]/, 'the seven-day line')
  assert.match(t, /88%[^\n]*wind/i, 'level in force follows the higher window')
})

await test('usage brake reset: a window whose reset time has passed no longer sets the level; a refusal names the window', async () => {
  const h = await brakeHost()
  const at = ms => new Date(h.now + ms).toISOString()
  await measure(h, [{ kind: 'five_hour', percentUsed: 96, resetsAt: at(60000) }, { kind: 'seven_day', percentUsed: 89, resetsAt: at(86400000) }])
  const hard = await attempt(h, 'Read', { file_path: '/x' })
  expectRefused(hard, 'Read at 96% before the reset')
  assert.match(hard.why, /five-hour/, 'the refusal names the window')
  h.now += 120000
  expectRuns(await attempt(h, 'Read', { file_path: '/x' }), 'Read after the five-hour reset, with no new reading')
  expectRefused(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow still refused by seven_day at 89%')
  const t = (await fire(h, 'command.run', { command: 'brake', args: '' })).text
  assert.match(t, /five-hour limit\nResets[^\n]*\nThat window has reset/, 'the read-out says the window has reset')
  assert.match(t, /88%[^\n]*wind/i, 'level in force follows the live window')
})

await test('usage brake rows 82 and 85: Workflow is refused from 82%, session starts from 85%; at 81% and 84% they run', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 81)])
  expectRuns(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow at 81%')
  await measure(h, [win('seven_day', 82)])
  expectRefused(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow at 82%')
  for (const tool of lib.SESSION_START_TOOLS) expectRuns(await attempt(h, tool, {}), `${tool} at 82%`)
  await measure(h, [win('seven_day', 84)])
  for (const tool of lib.SESSION_START_TOOLS) expectRuns(await attempt(h, tool, {}), `${tool} at 84%`)
  await measure(h, [win('seven_day', 85)])
  expectRefused(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow at 85%')
  for (const tool of lib.SESSION_START_TOOLS) expectRefused(await attempt(h, tool, {}), `${tool} at 85%`)
})

await test('usage brake rows 85 and 88: every Agent or Task spawn runs at 85% and 87%; at 88% a new-work spawn is refused, but a reviewer, refuter, Explore or a Round 2, Round 3 or Fix check brief runs; at 92% every spawn is refused', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 85)])
  expectRuns(await attempt(h, 'Agent', { subagent_type: 'general-purpose', prompt: 'build it' }), 'Agent general-purpose at 85%')
  expectRuns(await attempt(h, 'Task', { subagent_type: 'builder', prompt: 'Round 1 of 3\nbuild' }), 'Task builder, brief opens Round 1 of 3, at 85%')
  await measure(h, [win('seven_day', 87)])
  expectRuns(await attempt(h, 'Agent', { subagent_type: 'general-purpose', prompt: 'build it' }), 'Agent general-purpose at 87%')
  await measure(h, [win('seven_day', 88)])
  expectRefused(await attempt(h, 'Agent', { subagent_type: 'general-purpose', prompt: 'build it' }), 'Agent general-purpose at 88%')
  expectRefused(await attempt(h, 'Task', { subagent_type: 'builder', prompt: 'Round 1 of 3\nbuild' }), 'Task builder, brief opens Round 1 of 3, at 88%')
  expectRefused(await attempt(h, 'Agent', { subagent_type: 'builder', prompt: 'Intro\nRound 2 of 3' }), 'Agent builder, Round 2 of 3 on line two, at 88%')
  for (const type of ['reviewer', 'refuter', 'Explore']) expectRuns(await attempt(h, 'Agent', { subagent_type: type, prompt: 'look' }), `Agent ${type} at 88%`)
  expectRuns(await attempt(h, 'Task', { subagent_type: 'reviewer', prompt: 'review' }), 'Task reviewer at 88%')
  for (const first of ['Round 2 of 3', 'Round 3 of 3', 'Fix check']) {
    expectRuns(await attempt(h, 'Agent', { subagent_type: 'builder', prompt: `${first}\nfix` }), `Agent builder, brief opens ${first}, at 88%`)
  }
  await measure(h, [win('seven_day', 92)])
  for (const type of ['reviewer', 'refuter', 'Explore']) expectRefused(await attempt(h, 'Agent', { subagent_type: type, prompt: 'look' }), `Agent ${type} at 92%`)
  expectRefused(await attempt(h, 'Task', { subagent_type: 'reviewer', prompt: 'review' }), 'Task reviewer at 92%')
  expectRefused(await attempt(h, 'Agent', { subagent_type: 'builder', prompt: 'Intro\nRound 2 of 3' }), 'Agent builder, Round 2 of 3 at 92%')
})

await test('usage brake at 88%: one /safe-stop prompt per crossing, the safe-stop text, one store write; a reading under 88% starts a new crossing, a reload inside one sends none, a jump from 80% to 96% sends one', async () => {
  const h = await brakeHost({ python: pyOk() })
  await measure(h, [win('seven_day', 87)])
  same(h.submitted.length, 0, 'wind-down prompts at 87%')
  const markWrites = () => h.writes.filter(k => k === 'brake:' + ID).length // the wind-down marker only: other records written at the same reading do not count
  const writes = markWrites()
  await measure(h, [win('seven_day', 88)])
  same(h.submitted.length, 1, 'wind-down prompts after the 88% reading')
  same(h.submitted[0], lib.safeStopMessage(PROMPT, HANDOFF), 'wind-down text is the safe-stop text')
  same(markWrites() - writes, 1, 'marker writes for the 88% crossing')
  await measure(h, [win('seven_day', 92)])
  same(h.submitted.length, 1, 'wind-down prompts after a 92% reading in the same crossing')
  // The marker brake:<id> clears at the first reading under 88%, so the next reading at 88% is a new crossing.
  await measure(h, [win('seven_day', 87)])
  await measure(h, [win('seven_day', 88)])
  same(h.submitted.length, 2, 'wind-down prompts after a new 88% crossing')
  // A reload inside a crossing reads the marker back, so it sends nothing.
  const reloaded = await brakeHost({ python: pyOk(), seed: [...h.store] })
  await measure(reloaded, [win('seven_day', 92)])
  same(reloaded.submitted.length, 0, 'wind-down prompts after a reload inside the crossing already sent')
  const jump = await brakeHost({ python: pyOk() })
  await measure(jump, [win('seven_day', 80)])
  await measure(jump, [win('seven_day', 96)])
  same(jump.submitted.length, 1, 'wind-down prompts after a jump from 80% to 96%')
})

await test('usage brake at 88%: a window at or over the line whose reset time has passed sends no /safe-stop prompt and marks nothing; the same window still running sends one', async () => {
  const at = ms => new Date(NOW + ms).toISOString()
  const control = await brakeHost({ python: pyOk() })
  await measure(control, [{ kind: 'five_hour', percentUsed: 96, resetsAt: at(3_600_000) }, { kind: 'seven_day', percentUsed: 10, resetsAt: at(3_600_000) }])
  same(control.submitted.length, 1, 'control: a five-hour window at 96% still running sends the wind-down prompt')
  const h = await brakeHost({ python: pyOk() })
  await measure(h, [{ kind: 'five_hour', percentUsed: 96, resetsAt: at(-60_000) }, { kind: 'seven_day', percentUsed: 10, resetsAt: at(3_600_000) }])
  same(h.submitted.length, 0, 'wind-down prompts for a five-hour window whose reset has passed')
  assert.equal(h.store.has('brake:' + ID), false, 'a wind-down marker was written for a window whose reset has passed')
})

// The git lines the brake lets through at 92%: one command, in the main session. The four verbs share one shape rule.
const GIT_AT_92 = { push: 'git push origin HEAD:usage-brake-mod', status: 'git status', add: 'git add mods/session-board/hooks/lib.mjs', commit: 'git commit -m "fix"' }
// Refused: a line the shell runs as more than one command. That is a chain character outside quotes (&&, ;, |, a backtick,
// $(), a newline, a pipe after a fd duplicate), a file redirect (> or <, other than a fd duplicate), and a $( or a
// backtick inside double quotes. A newline after a comment still ends the line.
const CHAINED_AT_92 = b => [
  `${b} && echo done`,
  `${b}; echo done`,
  `${b} | tee log`,
  `${b} $(echo x)`,
  `${b} \`echo x\``,
  `${b}\necho done`,
  `${b} "$(echo x)"`,
  `${b} # note\necho done`,
  `${b}#x; echo done`,
  `${b} "don't"; echo done`,
  `${b} 2>&1 | tee log`,
  `${b} > out.txt`,
  `${b} < list`,
]
// Allowed: one command. A fd duplicate (2>&1, >&2); chain characters inside quotes the shell does not expand, and a line
// break inside double quotes; a comment with no line break after it; a lone quote inside a quoted word; a # inside a
// word, such as foo#bar, which is no comment.
const INERT_AT_92 = b => [
  `${b} 2>&1`,
  `${b} >&2`,
  `${b} "note; a && b | c"`,
  `${b} 'a; $(b) \`c\`'`,
  `${b} "don't"`,
  `${b} "fix #12; a"`,
  `${b} "a\nb"`,
  `${b} # then; rm -rf x`,
  `${b} # a && b | c $(d)`,
  `${b} foo#bar`,
]

await test('usage brake at 92%: every main and agent call is refused, except one git push, status, add or commit line and the handoff read and write, in the main session; at 91% they run', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 91)])
  expectRuns(await attempt(h, 'Bash', { command: 'make test' }), 'Bash at 91%')
  expectRuns(await attempt(h, 'Agent', { subagent_type: 'Explore', prompt: 'look' }, 'agent-1'), 'agent spawn at 91%')
  await measure(h, [win('seven_day', 92)])
  expectRefused(await attempt(h, 'Bash', { command: 'make test' }), 'main Bash at 92%')
  expectRefused(await attempt(h, 'Read', { file_path: '/r/a.ts' }), 'main Read at 92%')
  expectRefused(await attempt(h, 'Bash', { command: 'make test' }, 'agent-1'), 'agent Bash at 92%')
  expectRefused(await attempt(h, 'Agent', { subagent_type: 'Explore', prompt: 'look' }, 'agent-1'), 'agent spawn at 92%')
  expectRefused(await attempt(h, 'Agent', { subagent_type: 'reviewer', prompt: 'look' }), 'main reviewer spawn at 92%')
  expectRuns(await attempt(h, 'Bash', { command: GIT_AT_92.push }), 'git push at 92%')
  expectRefused(await attempt(h, 'Bash', { command: GIT_AT_92.push }, 'agent-1'), 'agent git push at 92%')
  expectRuns(await attempt(h, 'Write', { file_path: HANDOFF, content: '# handoff' }), 'handoff write at 92%')
  expectRuns(await attempt(h, 'Read', { file_path: HANDOFF }), 'handoff read at 92%')
  for (const verb of ['status', 'add', 'commit']) {
    expectRuns(await attempt(h, 'Bash', { command: GIT_AT_92[verb] }), `main git ${verb} at 92%`)
    expectRefused(await attempt(h, 'Bash', { command: GIT_AT_92[verb] }, 'agent-1'), `agent git ${verb} at 92%`)
  }
  expectRefused(await attempt(h, 'Bash', { command: 'git diff' }), 'main git diff at 92%')
  expectRefused(await attempt(h, 'Bash', { command: 'git log -1' }), 'main git log at 92%')
})

await test('usage brake at 92%: a git push, status, add or commit line that runs a second command is refused; a fd duplicate, a quoted or commented chain character runs', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 92)])
  expectRefused(await attempt(h, 'Bash', { command: 'make test' }), 'scope: main Bash at 92%')
  for (const [verb, base] of Object.entries(GIT_AT_92)) {
    for (const cmd of CHAINED_AT_92(base)) expectRefused(await attempt(h, 'Bash', { command: cmd }), `main git ${verb} at 92%, chained: ${JSON.stringify(cmd)}`)
    for (const cmd of INERT_AT_92(base)) expectRuns(await attempt(h, 'Bash', { command: cmd }), `main git ${verb} at 92%, no second command: ${JSON.stringify(cmd)}`)
  }
  expectRuns(await attempt(h, 'Bash', { command: 'git commit -m "fix; a && b | c"' }), 'main git commit at 92%, chain characters in a quoted message')
  expectRuns(await attempt(h, 'Bash', { command: 'git commit -m "fix #12; a"' }), 'main git commit at 92%, a # in a quoted message')
  expectRuns(await attempt(h, 'Bash', { command: 'git commit -m "a\nb"' }), 'main git commit at 92%, a line break in a quoted message')
})

await test('usage brake at 96%: every call is refused, the git lines and the handoff read and write too; at 92% they run; the typed override lifts the refusal', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 92)])
  expectRuns(await attempt(h, 'Bash', { command: GIT_AT_92.push }), 'git push at 92%')
  expectRuns(await attempt(h, 'Write', { file_path: HANDOFF, content: '# handoff' }), 'handoff write at 92%')
  expectRuns(await attempt(h, 'Read', { file_path: HANDOFF }), 'handoff read at 92%')
  await measure(h, [win('seven_day', 96)])
  expectRefused(await attempt(h, 'Bash', { command: GIT_AT_92.push }), 'git push at 96%')
  expectRefused(await attempt(h, 'Write', { file_path: HANDOFF, content: '# handoff' }), 'handoff write at 96%')
  expectRefused(await attempt(h, 'Read', { file_path: HANDOFF }), 'handoff read at 96%')
  expectRefused(await attempt(h, 'Bash', { command: 'make test' }), 'main Bash at 96%')
  h.python = brakePy(true)
  expectRuns(await attempt(h, 'Bash', { command: GIT_AT_92.push }), 'git push at 96% under an owner override for usage-brake')
})

await test('usage brake override: an override for usage-brake lifts a refusal; no python starts while nothing is refused, at most one per refusal', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 81)])
  const idle = h.pythonCalls.length
  for (let i = 0; i < 20; i++) expectRuns(await attempt(h, 'Bash', { command: 'ls' }), 'Bash at 81%')
  same(h.pythonCalls.length - idle, 0, 'python starts at 81%, nothing refused')
  await measure(h, [win('seven_day', 84)])
  const quiet = h.pythonCalls.length
  expectRuns(await attempt(h, 'Bash', { command: 'ls' }), 'Bash at 84%')
  expectRuns(await attempt(h, 'Read', { file_path: '/r/a.ts' }), 'Read at 84%')
  expectRuns(await attempt(h, 'Agent', { subagent_type: 'general-purpose', prompt: 'build it' }), 'Agent general-purpose at 84%')
  same(h.pythonCalls.length - quiet, 0, 'python starts at 84%, nothing refused')
  expectRuns(await attempt(h, lib.SESSION_START_TOOLS[0], {}), 'session start at 84%')
  same(h.pythonCalls.length - quiet, 1, 'python starts for a session start at 84%: the load check alone')
  await measure(h, [win('seven_day', 82)])
  const before = h.pythonCalls.length
  for (let i = 0; i < 3; i++) expectRefused(await attempt(h, 'Workflow', { script: 'x' }), `Workflow at 82%, refusal ${i + 1}, no override`)
  const starts = h.pythonCalls.length - before
  assert.ok(starts <= 3, `python starts for 3 refusals: ${starts}, want at most 3`)
  h.python = brakePy(true)
  expectRuns(await attempt(h, 'Workflow', { script: 'x' }), 'Workflow at 82% under an owner override for usage-brake')
  // A one-act override: the first usage-brake ask is lifted, each later one is not. It covers one start_lane call, the
  // inner start_session included, on a host that raises one and on a host that raises none.
  for (const innerStart of [true, false]) {
    const host = innerStart ? 'with an inner start_session call' : 'with no inner call'
    const one = await brakeHost({ innerStart })
    await measure(one, [win('seven_day', 85)])
    let spent = false
    one.python = argv => {
      const lift = !spent && argv.join(' ').includes(BRAKE)
      if (lift) spent = true
      return brakePy(lift)(argv)
    }
    expectRuns(await attempt(one, LANE_START_TOOL), `start_lane at 85% under a one-act override, ${host}`)
    expectRefused(await attempt(one, APP_START_TOOL), `a direct start_session after that start_lane, ${host}`)
  }
})

// Each reading refuses every probe the reading below refuses, and at least one more. A row that refuses nothing new, or
// one that lets through a call the row below refuses, fails here.
const LADDER_PROBES = [
  ['Workflow', 'Workflow', { script: 'x' }],
  ['session start', lib.SESSION_START_TOOLS[0], {}],
  ['general-purpose Agent', 'Agent', { subagent_type: 'general-purpose', prompt: 'build it' }],
  ['reviewer Agent', 'Agent', { subagent_type: 'reviewer', prompt: 'look' }],
  ['main Bash', 'Bash', { command: 'make test' }],
  ['main git push', 'Bash', { command: GIT_AT_92.push }],
]
const LEVELS_KEY = 'brake-levels' // the store key /brake writes: { levels: [a, b, c, d, e], at }
// Each ladder (the five lines and the rung under the lowest) refuses every probe the rung below refuses, and one more.
for (const [name, lines, seed] of [['default', [82, 85, 88, 92, 96], []], ['saved', [60, 70, 80, 90, 95], [[LEVELS_KEY, { levels: [60, 70, 80, 90, 95], at: 1 }]]]]) {
  await test(`usage brake ladder (${name} lines ${lines.join('/')}): at each rung, every probe the rung below refuses is refused, and at least one more`, async () => {
    const refusedAt = async level => {
      const h = await brakeHost({ seed })
      await measure(h, [win('seven_day', level)])
      const names = []
      for (const [probe, tool, input] of LADDER_PROBES) if ((await attempt(h, tool, input)).refused) names.push(probe)
      return names
    }
    const rungs = [lines[0] - 1, ...lines]
    const sets = []
    for (const level of rungs) sets.push(await refusedAt(level))
    same(sets[0], [], `probes refused at ${rungs[0]}%`)
    for (let i = 1; i < rungs.length; i++) {
      for (const probe of sets[i - 1]) assert.ok(sets[i].includes(probe), `${rungs[i]}% no longer refuses ${probe}, which ${rungs[i - 1]}% refuses`)
      assert.ok(sets[i].length > sets[i - 1].length, `${rungs[i]}% refuses no probe that ${rungs[i - 1]}% does not: ${JSON.stringify(sets[i])}`)
    }
  })
}

// ---- the brake's read-out and /brake: the four lines are saved in the store and read at each reading.
const brakeCmd = (h, args, origin) => fire(h, 'command.run', { command: 'brake', args, ...(origin ? { origin } : {}) })
const WORKFLOW = { script: 'x' }
const SHARED_LINES = [60, 70, 80, 90, 95] // the userConfig brake_lines value, one for every machine
const sharedOpts = (text = SHARED_LINES.join(' ')) => ({ options: { brake_lines: text } })

await test('usage brake shared lines: plugin.json declares the userConfig option brake_lines as a string', async () => {
  const manifest = JSON.parse(readFileSync(new URL('../.claude-plugin/plugin.json', pathToFileURL(REGISTER)), 'utf8'))
  same(manifest.userConfig?.brake_lines?.type ?? null, 'string', 'userConfig.brake_lines.type in plugin.json')
})

// ---- the read-out's layout. Each check returns the problems it finds, so a failing case names one cause. The control case
// runs every check over the layout's own sample text, so a check that rejects the layout fails there, not in a case.
const roAt = ms => new Date(NOW + ms).toISOString()
const roRowHead = row => new RegExp(`^${row.at}% ${row.word}(?!\\w)`, 'm') // a row's first line: its number, %, and its word
const roResetLine = /^Resets [A-Z][a-z]{2} \d{1,2}, \d{2}:\d{2} \S+$/
const roRowsMissing = (text, lines) => lib.brakeRows(lines).filter(r => !roRowHead(r).test(text)).map(r => `${r.at}% ${r.word}`)
const roLs = (windows, lines = lib.BRAKE_DEFAULT_LINES, custom = false) => lib.brakeReadout(windows, NOW, lines, custom).split('\n')
const roLevelOf = windows => { // the highest percent of the windows still running, as the brake reads them
  const live = windows.filter(w => !(Date.parse(w.resetsAt) <= NOW))
  return live.length ? Math.max(...live.map(w => w.percentUsed)) : null
}
const RO = {
  reading: [{ kind: 'seven_day', percentUsed: 33, resetsAt: roAt(3_600_000) }],
  two: [{ kind: 'five_hour', percentUsed: 40, resetsAt: roAt(3_600_000) }, { kind: 'seven_day', percentUsed: 33, resetsAt: roAt(2 * 86_400_000) }],
  none: [],
  reset: [{ kind: 'five_hour', percentUsed: 90, resetsAt: roAt(-1_000) }, { kind: 'seven_day', percentUsed: 33, resetsAt: roAt(3_600_000) }],
}
const roLevel = at => [{ kind: 'seven_day', percentUsed: at, resetsAt: roAt(3_600_000) }]
const RO_SAVED = [60, 70, 80, 90, 95]
// [name, windows, lines, custom] for every state the read-out has: a reading, two windows, no reading, a reset window, a saved set,
// a level in force at each of the five default lines, at each of the saved lines, and in a window pair above the lowest line.
const roStates = () => [
  ['a reading', RO.reading, lib.BRAKE_DEFAULT_LINES, false],
  ['two windows', RO.two, lib.BRAKE_DEFAULT_LINES, false],
  ['no reading', RO.none, lib.BRAKE_DEFAULT_LINES, false],
  ['a reset window', RO.reset, lib.BRAKE_DEFAULT_LINES, false],
  ['a saved set', RO.reading, RO_SAVED, true],
  ...lib.BRAKE_DEFAULT_LINES.map(at => [`in force at ${at}%`, roLevel(at), lib.BRAKE_DEFAULT_LINES, false]),
  ...RO_SAVED.map(at => [`a saved set in force at ${at}%`, roLevel(at), RO_SAVED, true]),
  ['two windows in force at 96%', [{ kind: 'five_hour', percentUsed: 96, resetsAt: roAt(3_600_000) }, { kind: 'seven_day', percentUsed: 33, resetsAt: roAt(2 * 86_400_000) }], lib.BRAKE_DEFAULT_LINES, false],
  ['two windows in force at 85%', [{ kind: 'five_hour', percentUsed: 40, resetsAt: roAt(3_600_000) }, { kind: 'seven_day', percentUsed: 85, resetsAt: roAt(3_600_000) }], lib.BRAKE_DEFAULT_LINES, false],
]
const roLong = ls => ls.filter(l => l.length > 60).map(l => `${l.length} characters: ${l}`)
const roGroups = ls => {
  const bad = []
  ls.forEach((l, i) => { if (l === '' && ls[i + 1] === '') bad.push(`two blank lines together after line ${i + 1}`) })
  if (ls[0] === '' || ls[ls.length - 1] === '') bad.push('a blank line at the start or end')
  for (const head of ['Lines (', 'Change the lines (']) {
    const i = ls.findIndex(l => l.startsWith(head))
    if (i < 0) bad.push(`no line starts with ${head}`)
    else if (ls[i - 1] !== '') bad.push(`no blank line before ${head}`)
  }
  return bad
}
const roCommands = ls => {
  const bad = ls.filter(l => l.includes('/brake usage') && !/^\/brake usage (?:\d+ \d+ \d+ \d+ \d+|<word> <n>)$/.test(l)).map(l => `a /brake usage command shares its line with other words: ${l}`)
  if (!ls.includes('/brake usage <word> <n>')) bad.push('no line is /brake usage <word> <n>')
  if (!ls.some(l => /^\/brake usage \d+ \d+ \d+ \d+ \d+$/.test(l))) bad.push('no line is /brake usage with five numbers')
  return bad
}
// The effect lines under each row head: { row, head (the line index, -1 when none), effects }.
const roBlocks = (ls, rows) => rows.map(row => {
  const head = ls.findIndex(l => roRowHead(row).test(l))
  const effects = []
  if (head >= 0) for (let j = head + 1; j < ls.length && ls[j] !== '' && !rows.some(r => roRowHead(r).test(ls[j])); j++) effects.push(ls[j])
  return { row, head, effects }
})
const roRows = (ls, rows) => {
  const bad = []
  for (const b of roBlocks(ls, rows)) {
    const name = `${b.row.at}% ${b.row.word}`
    if (b.head < 0) bad.push(`no line starts with ${name}`)
    else if (!b.effects.length) bad.push(`${name} has no effect line`)
    for (const e of b.effects) if (!/^ {4}\S/.test(e)) bad.push(`an effect line under ${name} is not indented four spaces: ${e}`)
  }
  return bad
}
const roPercent = (ls, rows) => {
  const bad = []
  for (const l of ls) {
    if (l.includes('/brake usage')) continue
    for (const r of rows) if (new RegExp(`(?<![\\d.])${r.at}(?![\\d.%])`).test(l)) bad.push(`${r.at} is written with no %: ${l}`)
  }
  return bad
}
const roInForce = (ls, rows, level, reading) => {
  const bad = []
  const hits = ls.filter(l => /in force/i.test(l))
  if (hits.length !== (reading ? 1 : 0)) bad.push(`"In force" is on ${hits.length} line(s), want ${reading ? 1 : 0}: ${hits.join(' | ')}`)
  if (hits.length !== 1) return bad
  const row = level === null ? null : (rows.filter(r => level >= r.at).pop() ?? null)
  const line = hits[0]
  if (!line.startsWith('In force: ')) bad.push(`the In force line does not start "In force: ": ${line}`)
  if (row === null) {
    if (!/^In force: nothing\b/.test(line) || !line.includes(`${rows[0].at}%`)) bad.push(`no level is in force, but the line is not nothing under the ${rows[0].at}% line: ${line}`)
  } else if (!line.includes(`${row.at}%`)) bad.push(`the level in force is the ${row.at}% line, but the line is: ${line}`)
  return bad
}
const roVerbs = (ls, rows) => {
  const bad = ls.filter(l => /\b(is|are) (refused|sent)\b/.test(l)).map(l => `a passive effect: ${l}`)
  for (const b of roBlocks(ls, rows)) b.effects.forEach((e, j) => {
    const starts = j === 0 || b.effects[j - 1].endsWith('.') // a continuation line follows a line that does not end its sentence
    if (starts && !/^ {4}(Refuses|Sends|In the main session it allows) /.test(e)) bad.push(`an effect does not start with Refuses, Sends or allows: ${e}`)
  })
  return bad
}
const roHeader = (ls, custom) => {
  const want = custom ? 'Lines (saved with /brake):' : 'Lines (default):'
  const bad = ls.includes(want) ? [] : [`no header line ${want}`]
  for (const l of ls) if (/^Lines\b/.test(l) && /\d/.test(l)) bad.push(`the Lines header repeats numbers: ${l}`)
  return bad
}
const roReading = ls => ['Usage brake: 33% of the seven-day limit', null, 'In force: nothing (under the 82% line)', 'Next: 82% workflows'].flatMap((w, i) => {
  if (w === null) return roResetLine.test(ls[i] ?? '') ? [] : [`line ${i + 1} is not a Resets line: ${JSON.stringify(ls[i])}`]
  return ls[i] === w ? [] : [`line ${i + 1} is ${JSON.stringify(ls[i])}, want ${JSON.stringify(w)}`]
})
const roNoReading = ls => (ls[0] === 'Usage brake: no reading yet.' && ls[1] === 'With no reading, the brake refuses no call.' && ls[2] === '' ? [] : [`the first lines are ${JSON.stringify(ls.slice(0, 3))}`])
const roWindows = ls => {
  const uses = ls.flatMap((l, i) => (l.startsWith('Usage brake:') ? [i] : []))
  if (uses.length !== 2) return [`want two Usage lines, got ${uses.length}`]
  const bad = uses.filter(i => !roResetLine.test(ls[i + 1] ?? '')).map(i => `the Usage line at line ${i + 1} is not followed by its Resets line`)
  if (ls.findIndex(l => l.startsWith('In force:')) <= uses[1] + 1) bad.push('the In force line does not come after both window blocks')
  return bad
}
const roReset = ls => (ls.includes('That window has reset, so it sets no level.') ? [] : ['the reset sentence is not on a line of its own'])
// The change block, the last lines of the reading. Its last line is the one sentence that says when a new line applies.
const RO_CHANGE = [
  'Change the lines (five ascending numbers):', '/brake usage 82 85 88 92 96', '/brake usage <word> <n>',
  '<word> is one of the names above.', 'New lines reach every session at its next reading.',
]
const RO_NEXT = RO_CHANGE[4]
// The In force and Next lines name a level by its row word, the same word the row's head line uses.
const roNames = (ls, rows, windows) => {
  if (!windows.length) return [] // with no reading there is no In force or Next line
  const level = roLevelOf(windows)
  const row = level === null ? null : (rows.filter(r => level >= r.at).pop() ?? null)
  const next = rows.find(r => level === null || level < r.at)
  const want = [
    row ? `In force: ${row.at}% ${row.word}${row === rows[0] ? '' : ' and every line under it'}` : `In force: nothing (under the ${rows[0].at}% line)`,
    next ? `Next: ${next.at}% ${next.word}` : 'Next: none, this is the last line.',
  ]
  const got = [ls.find(l => l.startsWith('In force:')), ls.find(l => l.startsWith('Next'))]
  return want.flatMap((w, i) => (ls.includes(w) ? [] : [`want the line ${JSON.stringify(w)}, got ${JSON.stringify(got[i] ?? null)}`]))
}
// The 92 row's first effect line holds its exception; the 96 row has none.
const roExceptions = ls => {
  const effects = at => roBlocks(ls, lib.brakeRows(lib.BRAKE_DEFAULT_LINES)).find(b => b.row.at === at).effects
  const bad = []
  if (effects(92)[0] !== '    Refuses every call, with one exception.') bad.push(`the 92 row's first effect is ${JSON.stringify(effects(92)[0])}`)
  if (JSON.stringify(effects(96)) !== JSON.stringify(['    Refuses every call.'])) bad.push(`the 96 row's effects are ${JSON.stringify(effects(96))}`)
  return bad
}
// The change block is exactly RO_CHANGE and ends the reading.
const roChange = ls => {
  const i = ls.findIndex(l => l.startsWith('Change the lines'))
  if (i < 0) return ['no line starts with Change the lines']
  return JSON.stringify(ls.slice(i)) === JSON.stringify(RO_CHANGE) ? [] : [`the change block is ${JSON.stringify(ls.slice(i))}`]
}
// No line of the read-out is an A save sentence.
const roASave = ls => ls.filter(l => /\bA save\b/.test(l)).map(l => `a line says A save: ${l}`)
// Two window blocks: one blank line between them, and the first block ends with its Resets line.
const roWindowGap = ls => {
  const uses = ls.flatMap((l, i) => (l.startsWith('Usage brake:') ? [i] : []))
  if (uses.length !== 2) return [`want two Usage lines, got ${uses.length}`]
  const i = uses[1]
  if (ls[i - 1] !== '') return [`no blank line before the second window: ${JSON.stringify(ls[i - 1])}`]
  return roResetLine.test(ls[i - 2] ?? '') ? [] : [`the first window block does not end with its Resets line: ${JSON.stringify(ls[i - 2])}`]
}
// The /brake usage reply, the reading as a reader gets it through the command, in each state roStates lists.
const roRouteLong = async () => {
  const bad = []
  for (const [name, windows, lines, custom] of roStates()) {
    const h = await brakeHost()
    if (custom) await brakeCmd(h, `usage ${lines.join(' ')}`)
    if (windows.length) await measure(h, windows)
    bad.push(...roLong((await brakeCmd(h, 'usage')).text.split('\n')).map(p => `${name}: ${p}`))
  }
  return bad
}
const RO_TAIL = [
  'Lines (default):', '82% workflows', '    Refuses Workflow.', '85% sessions', '    Refuses session starts too.',
  '88% winddown', '    Refuses new-work Agent and Task spawns too.', '    Sends one /safe-stop prompt.',
  '92% save', '    Refuses every call, with one exception.', '    In the main session it allows git push, status, add,', '    commit, and your handoff read and write.',
  '96% hardstop', '    Refuses every call.', '', ...RO_CHANGE,
]
const RO_SAMPLE_READING = ['Usage brake: 33% of the seven-day limit', 'Resets Dec 23, 13:00 CST', 'In force: nothing (under the 82% line)', 'Next: 82% workflows', '', ...RO_TAIL]
const RO_SAMPLE_NONE = ['Usage brake: no reading yet.', 'With no reading, the brake refuses no call.', '', ...RO_TAIL]

await test('usage brake read-out: /brake and /board text show the last reading, its reset, the level in force, the next line and the lines in force; no reading says so', async () => {
  const h = await brakeHost()
  assert.match((await brakeCmd(h, '')).text, /no reading/i, 'read-out before any reading')
  const bare = (await brakeCmd(h, '')).text
  for (const row of lib.brakeRows(lib.BRAKE_DEFAULT_LINES)) assert.match(bare, roRowHead(row), `bare /brake: the row does not start with ${row.at}% ${row.word}`)
  assert.match(bare, /load[^\n]*normal/i, 'bare /brake: the load brake reads normal with no mode file')
  await measure(h, [{ kind: 'seven_day', percentUsed: 91.2, resetsAt: '2027-02-12T19:00:00Z' }])
  const t = (await brakeCmd(h, '')).text
  assert.match(t, /91\.2%/, 'percent'); assert.match(t, /Feb 1[23]/, 'reset day'); assert.match(t, /88%[^\n]*wind/i, 'level in force')
  assert.match(t, /92%[^\n]*save/i, 'next line'); assert.match(t, /82 85 88 92 96/, 'lines in force'); assert.match(t, /default/, 'marks the default')
  assert.match(await boardText(h), /91\.2%/, '/board text carries the read-out')
  await measure(h, [{ kind: 'seven_day', percentUsed: 50, resetsAt: 'not a date' }])
  assert.match((await brakeCmd(h, '')).text, /50%/, 'a bad reset time does not hide the percent')
  expectRuns(await attempt(h, 'Workflow', WORKFLOW), 'the read-out changes no refusal: Workflow at 50%')
  const usage = (await brakeCmd(h, 'usage')).text
  assert.match(usage, /82[^\n]*workflows/, 'scope: /brake usage lists the usage lines')
  assert.doesNotMatch(usage, /nothing saved/i, '/brake usage with no numbers is a read-out, not a refused save')
  assert.equal(h.store.has(LEVELS_KEY), false, '/brake usage with no numbers wrote the store')
  const s = await brakeHost(sharedOpts())
  const shared = (await brakeCmd(s, 'usage')).text
  assert.match(shared, /^Lines \(.*shared.*\):$/m, 'with only the shared option, /brake does not say the lines are the shared ones')
  same(roRowsMissing(shared, SHARED_LINES), [], 'with only the shared option, the rows are not the shared lines')
  for (const local of [[81, 84, 88, 92, 96], lib.BRAKE_DEFAULT_LINES, SHARED_LINES]) {
    const own = (await brakeCmd(s, `usage ${local.join(' ')}`)).text
    assert.match(own, /^Lines \(saved with \/brake\):$/m, `with ${local.join(' ')} saved here over the shared option, /brake does not say the lines are the saved ones`)
    same(roRowsMissing(own, local), [], `with ${local.join(' ')} saved here over the shared option, the rows are not the saved lines`)
  }
})

await test('read-out layout control: the layout sample in the brief passes every layout check', () => {
  const r = RO_SAMPLE_READING
  const n = RO_SAMPLE_NONE
  const rows = lib.brakeRows(lib.BRAKE_DEFAULT_LINES)
  same([
    ...roLong(r), ...roGroups(r), ...roCommands(r), ...roRows(r, rows), ...roPercent(r, rows), ...roInForce(r, rows, null, true), ...roVerbs(r, rows), ...roHeader(r, false), ...roReading(r),
    ...roLong(n), ...roGroups(n), ...roCommands(n), ...roRows(n, rows), ...roPercent(n, rows), ...roInForce(n, rows, null, false), ...roVerbs(n, rows), ...roHeader(n, false), ...roNoReading(n),
  ], [], 'a layout check rejects the layout sample in the brief')
})

await test('read-out: no line of the read-out is longer than 60 characters, in any state', async () => {
  const long = [
    ...roStates().flatMap(([name, windows, lines, custom]) => roLong(roLs(windows, lines, custom)).map(p => `${name}: ${p}`)),
    ...(await roRouteLong()), // the same lines as the /brake usage command returns them
  ]
  same(long, [], 'read-out lines over 60 characters, in the layout or in the /brake usage reply')
})

await test('read-out: the groups are separated by one blank line, with none doubled and none at either end', () => {
  same([...roGroups(roLs(RO.reading)), ...roGroups(roLs(RO.none))], [], 'blank lines between the groups')
})

await test('read-out: each /brake usage command is on a line of its own, with no other words', () => {
  same([...roCommands(roLs(RO.reading)), ...roCommands(roLs(RO.reading, RO_SAVED, true))], [], '/brake usage command lines')
})

await test('read-out: each level row starts with its number, %, and its word, and its effect lines are indented four spaces, for the default and the saved set', () => {
  same([...roRows(roLs(RO.reading), lib.brakeRows(lib.BRAKE_DEFAULT_LINES)), ...roRows(roLs(RO.reading, RO_SAVED, true), lib.brakeRows(RO_SAVED))], [], 'level rows and effect indents')
})

await test('read-out: a threshold is written N%, never a bare N, on each line that names it: the 82 row, the In force line and the Next line included', () => {
  same([...roPercent(roLs(RO.reading), lib.brakeRows(lib.BRAKE_DEFAULT_LINES)), ...roPercent(roLs(RO.reading, RO_SAVED, true), lib.brakeRows(RO_SAVED))], [], 'thresholds written with no %')
})

await test('read-out: In force is on one line only, and that line names the level in force, or nothing under the lowest line', () => {
  same(roStates().flatMap(([name, windows, lines, custom]) => roInForce(roLs(windows, lines, custom), lib.brakeRows(lines), roLevelOf(windows), windows.length > 0).map(p => `${name}: ${p}`)), [], 'In force')
})

await test('read-out: each effect says Refuses, Sends or allows, and no line says is refused, are refused or is sent', () => {
  same(roStates().flatMap(([name, windows, lines, custom]) => roVerbs(roLs(windows, lines, custom), lib.brakeRows(lines)).map(p => `${name}: ${p}`)), [], 'effect verbs')
})

await test('read-out: a reading is the layout block, the usage line, its Resets line, In force, then Next at the lowest line', () => {
  same(roReading(roLs(RO.reading)), [], 'the reading block')
})

await test('read-out: with no reading, the first two lines say so and a blank line follows', () => {
  same(roNoReading(roLs(RO.none)), [], 'the no-reading lines')
})

await test('read-out: two windows give two blocks, each a Usage line then its Resets line, before the one In force line', () => {
  same(roWindows(roLs(RO.two)), [], 'the two window blocks')
})

await test('read-out: a window whose reset has passed keeps its sentence on a line of its own', () => {
  same(roReset(roLs(RO.reset)), [], 'the reset sentence')
})

await test('read-out: the Lines header names the lines as default or saved with /brake, and repeats none of the five numbers', () => {
  same([...roHeader(roLs(RO.reading), false), ...roHeader(roLs(RO.reading, RO_SAVED, true), true)], [], 'the Lines header')
})

await test('read-out: In force and Next name a level by its row word, never by an old name such as no Workflow or wind-down', () => {
  const at = (custom, level) => roStates().some(([, w, , c]) => c === custom && roLevelOf(w) === level)
  assert.ok(at(false, lib.BRAKE_DEFAULT_LINES[0]) && at(false, lib.BRAKE_DEFAULT_LINES[4]) && at(true, RO_SAVED[0]) && at(true, RO_SAVED[4]),
    'scope: roStates lacks the lowest or a higher line, for the default set or the saved set')
  same(roStates().flatMap(([name, windows, lines, custom]) => roNames(roLs(windows, lines, custom), lib.brakeRows(lines), windows).map(p => `${name}: ${p}`)), [], 'the In force and Next lines')
})

await test('read-out: the change block is exactly its five lines, in every state', () => {
  same(roStates().flatMap(([name, windows, lines, custom]) => roChange(roLs(windows, lines, custom)).map(p => `${name}: ${p}`)), [], 'the change block')
})

await test('read-out: no line says A save, in any state', () => {
  same(roStates().flatMap(([name, windows, lines, custom]) => roASave(roLs(windows, lines, custom)).map(p => `${name}: ${p}`)), [], 'the A save lines')
})

await test('read-out: the 92 row holds its exception in its first effect line, and the 96 row has none', () => {
  same(roExceptions(roLs(RO.reading)), [], 'the save and hardstop effects')
})

await test('read-out: two windows are separated by one blank line, after the first block ends with its Resets line', () => {
  same(roWindowGap(roLs(RO.two)), [], 'the gap between the two window blocks')
})

await test('read-out: /brake is the reading, a blank line, then the load line /brake load gives', async () => {
  const h = await brakeHost()
  await measure(h, [{ kind: 'seven_day', percentUsed: 33, resetsAt: roAt(3_600_000) }])
  const reading = (await brakeCmd(h, 'usage')).text
  const load = (await brakeCmd(h, 'load')).text
  assert.equal((await brakeCmd(h, '')).text, reading + '\n\n' + load, 'bare /brake is not the reading, a blank line, then the load line')
})

await test('read-out: /brake usage, /board text, the saved reply and the nothing-saved reply each show the same reading', async () => {
  const h = await brakeHost()
  await measure(h, [{ kind: 'seven_day', percentUsed: 33, resetsAt: roAt(3_600_000) }])
  const reading = (await brakeCmd(h, 'usage')).text
  assert.ok((await boardText(h)).endsWith('\n' + reading), '/board text does not end with the reading')
  assert.ok((await brakeCmd(h, '')).text.startsWith(reading), 'bare /brake does not start with the reading')
  const saved = (await brakeCmd(h, 'usage 81 84 88 92 96')).text
  assert.ok(saved.endsWith('\n' + (await brakeCmd(h, 'usage')).text), 'the saved reply does not end with the reading')
  const refused = (await brakeCmd(h, 'usage 90 85 88 92 96')).text
  assert.ok(refused.startsWith('brake: nothing saved.') && refused.endsWith('\n' + (await brakeCmd(h, 'usage')).text), 'the nothing-saved reply does not end with the reading')
})

await test('read-out: /board text puts one blank line between the board rows and the reading', async () => {
  const h = await brakeHost()
  await measure(h, RO.reading)
  const reading = (await brakeCmd(h, 'usage')).text
  assert.ok((await boardText(h)).includes('\n\n' + reading), '/board text has no blank line before the reading')
})

await test('read-out: the saved reply says the change block sentence once, and no sentence of its own about the next reading', async () => {
  const h = await brakeHost()
  await measure(h, RO.reading)
  const saved = (await brakeCmd(h, 'usage 81 84 88 92 96')).text
  const count = saved.split(RO_NEXT).length - 1
  assert.equal(count, 1, `the saved reply says the next-reading sentence ${count} time(s), want 1`)
  assert.doesNotMatch(saved, /Every session picks them up/, 'the saved reply carries its own sentence about the next reading')
})

await test('usage brake /brake: only the person saves the five lines; they apply at once here and at the next reading in another session', async () => {
  const h = await brakeHost()
  const other = await brakeHost({ seed: [] })
  await measure(h, [win('seven_day', 80)]); await measure(other, [win('seven_day', 80)])
  expectRuns(await attempt(h, 'Workflow', WORKFLOW), 'Workflow at 80% on the default lines')
  assert.match((await brakeCmd(h, '80 84 88 92 96', { kind: 'plugin' })).text, /only the person/i)
  assert.equal(h.store.has(LEVELS_KEY), false, 'a plugin-origin /brake wrote the store')
  same(roRowsMissing((await brakeCmd(h, '80 84 88 92 96')).text, [80, 84, 88, 92, 96]), [], 'the saved reply does not show its five lines as rows')
  same(h.store.get(LEVELS_KEY).levels, [80, 84, 88, 92, 96], 'saved lines')
  expectRefused(await attempt(h, 'Workflow', WORKFLOW), 'Workflow at 80% right after /brake in this session')
  other.store.set(LEVELS_KEY, h.store.get(LEVELS_KEY)) // one store file on the machine
  expectRuns(await attempt(other, 'Workflow', WORKFLOW), 'the other session before its next reading')
  await measure(other, [win('seven_day', 80)])
  expectRefused(await attempt(other, 'Workflow', WORKFLOW), 'the other session at its next reading')
  assert.match((await brakeCmd(h, 'usage 81 84 88 92 96', { kind: 'plugin' })).text, /only the person/i, 'the usage spelling: a plugin-origin save is refused')
  same(h.store.get(LEVELS_KEY)?.levels, [80, 84, 88, 92, 96], 'the usage spelling: a plugin-origin save left the saved lines')
  same(roRowsMissing((await brakeCmd(h, 'usage 81 84 88 92 96')).text, [81, 84, 88, 92, 96]), [], 'the usage spelling: the reply does not show its five lines as rows')
  same(h.store.get(LEVELS_KEY)?.levels, [81, 84, 88, 92, 96], 'the usage spelling: saved lines')
})

await test('usage brake /brake: input that is not four ascending numbers saves nothing and says the lines in force', async () => {
  const h = await brakeHost()
  for (const bad of ['90 85 88 92 96', '82 82 88 92 96', '82 85 88 92', '82 85 88 92 96 99', 'a b c d e', '82 85 88 92 101', '0 85 88 92 96', '-1 85 88 92 96', '']) {
    const r = await brakeCmd(h, bad === '' ? 'x' : bad)
    assert.match(r.text, /82 85 88 92 96/, `reply for "${bad}" names the lines in force`)
    assert.equal(h.store.has(LEVELS_KEY), false, `"${bad}" wrote the store`)
  }
  // The one-line form, usage <word> <n>: the control saves first, so each refusal below is one the form makes, not a refused command.
  const one = await brakeHost()
  await brakeCmd(one, 'usage sessions 84')
  same(one.store.get(LEVELS_KEY)?.levels, [82, 84, 88, 92, 96], 'scope: usage sessions 84 saves, the control for the refusals below')
  for (const bad of ['usage sessions 88', 'usage hardstop 87', 'usage winddown 95', 'usage workflows 91', 'usage hardstop 92']) {
    const before = JSON.stringify(one.store.get(LEVELS_KEY))
    const r = await brakeCmd(one, bad)
    assert.equal(JSON.stringify(one.store.get(LEVELS_KEY)), before, `"${bad}" changed the saved lines`)
    assert.match(r.text, /ascend|order/i, `"${bad}": the reply does not say the lines must ascend`)
  }
  for (const bad of ['usage turbo 90', 'usage sesions 90', 'usage please set sessions to 90', 'usage 90', 'usage block 98']) {
    const before = JSON.stringify(one.store.get(LEVELS_KEY))
    const r = await brakeCmd(one, bad)
    assert.equal(JSON.stringify(one.store.get(LEVELS_KEY)), before, `"${bad}" changed the saved lines`)
    assert.match(r.text, /workflows/, `"${bad}": the reply does not name the words the form takes`)
  }
  for (const bad of ['usage sessions 90 please', 'usage sessions 90 92', 'usage hardstop 101', 'usage workflows 0']) {
    const before = JSON.stringify(one.store.get(LEVELS_KEY))
    await brakeCmd(one, bad)
    assert.equal(JSON.stringify(one.store.get(LEVELS_KEY)), before, `"${bad}" changed the saved lines`)
  }
})

await test('usage brake saved lines: a saved line beats the shared option; a bad, missing, out-of-order or unreadable store value falls back to the shared option, else to 82/85/88/92/96, never to no brake', async () => {
  const bads = [null, 'junk', 5, {}, { levels: 'x' }, { levels: [90, 85, 88, 92, 96] }, { levels: [82, 85, 88] }, { levels: [82, 85, 88, 92, 'a'] }, { levels: [82, 85, 88, 92, 200] }, THROWS]
  for (const bad of bads) {
    const h = await brakeHost({ seed: [[LEVELS_KEY, bad]] })
    await measure(h, [win('seven_day', 81)])
    expectRuns(await attempt(h, 'Workflow', WORKFLOW), `Workflow at 81% with store value ${JSON.stringify(bad)}`)
    await measure(h, [win('seven_day', 82)])
    expectRefused(await attempt(h, 'Workflow', WORKFLOW), `Workflow at 82% with store value ${JSON.stringify(bad)}`)
    await measure(h, [win('seven_day', 92)])
    expectRefused(await attempt(h, 'Bash', { command: 'make test' }), `Bash at 92% with store value ${JSON.stringify(bad)}`)
    const s = await brakeHost({ seed: [[LEVELS_KEY, bad]], ...sharedOpts() })
    await measure(s, [win('seven_day', 59)])
    expectRuns(await attempt(s, 'Workflow', WORKFLOW), `Workflow at 59% on the shared line 60, store value ${JSON.stringify(bad)}`)
    await measure(s, [win('seven_day', 60)])
    expectRefused(await attempt(s, 'Workflow', WORKFLOW), `Workflow at 60% on the shared line 60, store value ${JSON.stringify(bad)}`)
  }
  const local = await brakeHost({ seed: [[LEVELS_KEY, { levels: [75, 85, 88, 92, 96], at: 1 }]], ...sharedOpts() })
  await measure(local, [win('seven_day', 74)])
  expectRuns(await attempt(local, 'Workflow', WORKFLOW), 'Workflow at 74% with a saved line 75 over the shared line 60')
  await measure(local, [win('seven_day', 75)])
  expectRefused(await attempt(local, 'Workflow', WORKFLOW), 'Workflow at 75% with a saved line 75')
  for (const bad of ['', 'junk', '60 70 80 90', '90 70 80 92 95', '0 70 80 90 95', '60 70 80 90 101']) {
    const h = await brakeHost(sharedOpts(bad))
    await measure(h, [win('seven_day', 81)])
    expectRuns(await attempt(h, 'Workflow', WORKFLOW), `Workflow at 81% with the shared option ${JSON.stringify(bad)}`)
    await measure(h, [win('seven_day', 82)])
    expectRefused(await attempt(h, 'Workflow', WORKFLOW), `Workflow at 82% with the shared option ${JSON.stringify(bad)}`)
  }
})

await test('usage brake saved lines: read at each reading, so an edit between readings is picked up, and an edit back to bad falls back at once', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 81)])
  expectRuns(await attempt(h, 'Workflow', WORKFLOW), 'Workflow at 81%, default')
  h.store.set(LEVELS_KEY, { levels: [80, 83, 88, 92, 96], at: 1 })
  expectRuns(await attempt(h, 'Workflow', WORKFLOW), 'no read between readings')
  await measure(h, [win('seven_day', 81)])
  expectRefused(await attempt(h, 'Workflow', WORKFLOW), 'Workflow at 81% on 80/83/88/92/96')
  h.store.set(LEVELS_KEY, 'broken')
  await measure(h, [win('seven_day', 81)])
  expectRuns(await attempt(h, 'Workflow', WORKFLOW), 'Workflow at 81% after the value broke: default 82')
})

await test('usage brake saved lines: a reload inside a crossing, then the wind-down line raised above the reading, sends no second /safe-stop prompt', async () => {
  const h = await brakeHost({ python: pyOk() })
  await measure(h, [win('seven_day', 93)])
  same(h.submitted.length, 1, 'prompts at 93%')
  const reloaded = await brakeHost({ python: pyOk(), seed: [...h.store, [LEVELS_KEY, { levels: [82, 85, 94, 96, 98], at: 1 }]] })
  await measure(reloaded, [win('seven_day', 93)])
  await measure(reloaded, [win('seven_day', 95)])
  same(reloaded.submitted.length, 0, 'prompts after the reload and the raised line')
})

await test('usage brake saved lines: moving the wind-down line mid-crossing sends no second /safe-stop prompt', async () => {
  const h = await brakeHost({ python: pyOk() })
  await measure(h, [win('seven_day', 93)])
  same(h.submitted.length, 1, 'prompts at 93% on the default lines')
  for (const lines of [[82, 85, 94, 96, 98], [82, 85, 91, 95, 99], [82, 85, 88, 92, 96], [82, 85, 94, 96, 98]]) {
    h.store.set(LEVELS_KEY, { levels: lines, at: 1 })
    await measure(h, [win('seven_day', 93)])
    same(h.submitted.length, 1, `prompts at 93% after the lines became ${lines.join('/')}`)
  }
  h.store.set(LEVELS_KEY, { levels: [82, 85, 88, 92, 96], at: 1 })
  await measure(h, [win('seven_day', 87)]) // the crossing ends under the line it began at
  await measure(h, [win('seven_day', 93)])
  same(h.submitted.length, 2, 'a new crossing sends once more')
})

// ---- stopping and resuming: the stop mark, the board's Resume buttons, the resume request read on the heartbeat, and the
// usage reading a session takes from a peer. Sessions on one machine share one store: a peer host is started on the same Map.
const iso = ms => new Date(NOW + ms).toISOString()
const seven = (percentUsed, resetsAt = iso(3_600_000)) => ({ kind: 'seven_day', percentUsed, resetsAt })
const THIRD = 'eeeeeeee-1111-2222-3333-444444444444'
const handoffOf = id => '/home/u/.claude/handoffs/' + id + '.md'
const keysNow = h => new Set(h.store.keys())
const added = (h, before) => [...h.store.keys()].filter(k => !before.has(k)) // the keys written since `before` was taken
const buttons = tree => kids(tree).filter(n => n.name === 'Button')
const resumeButton = (tree, id) => buttons(tree).find(n => n.props.label === 'Resume' && String(n.props.key).includes(id))
const resumeAll = tree => buttons(tree).find(n => n.props.label === 'Resume all stopped')
const rowButton = (tree, id) => buttons(tree).find(n => n.props.key === 'row-' + id) // the session's own row, so a missing Resume means something
const openBoard = h => fire(h, 'command.run', { command: 'board', args: '' })

await test('safe-stop: a sent safe stop marks the session stopped, and a plan marks nothing', async () => {
  const h = await start({ python: pyOk(), env: { HOME: '/home/u' } })
  const planned = keysNow(h)
  await safe(h, 'plan')
  same(added(h, planned), [], 'keys written by a plan')
  const sent = keysNow(h)
  await safe(h, '')
  assert.ok(added(h, sent).length > 0, 'a sent safe stop wrote no stop mark')
})

await test('stopped mark: a usage drop and a reload keep it, so the board still shows Resume on that row', async () => {
  const store = new Map()
  const h = await brakeHost({ python: pyOk(), store })
  await measure(h, [seven(93)]) // the wind-down sends the stop
  await measure(h, [seven(10)]) // the usage drops
  const r = await brakeHost({ python: pyOk(), store }) // a reload: a fresh copy of the module on the same store
  await openBoard(r)
  assert.ok(resumeButton(await pane(r), ID), 'no Resume button on the stopped row after a usage drop and a reload')
})

await test('stopped mark: session end clears it, and so does an end for a resume', async () => {
  for (const reason of ['other', 'resume']) {
    const h = await start({ python: pyOk(), env: { HOME: '/home/u' } })
    await fire(h, 'session.start', {})
    const before = keysNow(h)
    await safe(h, '')
    const mark = added(h, before)
    assert.ok(mark.length > 0, `${reason}: no stop mark before the end`)
    await fire(h, 'session.end', { sessionId: ID, reason })
    same(mark.filter(k => h.store.has(k)), [], `${reason}: stop mark left after the end`)
  }
})

// The stop mark clears by the origin of a prompt, through prompt.submit. Only a prompt a person typed clears it: composer and
// bridge. The host stamps sdk on child-session notes, CI events and auto-resumes, which no person typed, so sdk keeps the mark.
// The host starts each turn with its text: a prompt the mod sent opens with the plugin's line, and a background notice is a tag.
// A turn start alone clears nothing.
const NOTICE = '<task-notification><task-id>bg1</task-id><status>completed</status></task-notification>'
const PERSON_KINDS = new Set(['composer', 'bridge'])
const hostTurnText = (kind, text) => (kind === 'plugin' ? 'The session-board plugin sent a message: ' + text : text)
// The fake prompt.submit: the event goes to the hooks unchanged; the last step starts the turn with the host's text and returns the prompt as it entered.
const submit = (h, text, kind) => chain(h, 'prompt.submit', { text, wait: false, origin: { kind } }, async e => {
  await fire(h, 'turn.start', { text: hostTurnText(e.origin.kind, e.text), turnId: 't1' })
  return { text: e.text, origin: e.origin }
})
// A stopped session on its own store, and a board host on that store that reads whether a row still shows Resume.
async function stoppedRow() {
  const store = new Map()
  const s = await brakeHost({ python: pyOk(handoffOf(ID)), store, env: { HOME: '/home/u' } })
  await safe(s, '')
  const probe = await brakeHost({ sid: THIRD, store })
  const resumeShown = async id => {
    await openBoard(probe)
    const tree = await pane(probe)
    assert.ok(rowButton(tree, id), `no row for ${id.slice(0, 8)}, so the Resume check proves nothing`)
    return Boolean(resumeButton(tree, id))
  }
  return { s, resumeShown }
}

// The do-not-wake mark (decision session-messages, "The doorbell: mail wait"): the file `mail peek` reads (hooks/mail.py
// hold_path).
const HOLD = '/home/u/.claude/state/do-not-wake/' + ID
async function holdHost({ env = { HOME: '/home/u', MAILBOX_REPO: 'repo' }, ...opts } = {}) {
  const h = await brakeHost({ env, ...opts })
  h.python = pyOk()
  await settle()
  return h
}
const holdWrites = h => h.fileWrites.filter(p => p === HOLD).length

await test('do-not-wake mark: a safe stop writes it, a beat does not write it again, and the person\'s prompt removes it', async () => {
  const h = await holdHost()
  same(h.files.has(HOLD), false, 'no mark before the stop')
  await safe(h, '')
  same(h.files.has(HOLD), true, 'the mark stands after the stop')
  await tickBeat(h)
  same(holdWrites(h), 1, 'writes of an unchanged mark')
  await submit(h, 'check the build log', 'composer')
  await settle()
  same(h.files.has(HOLD), false, 'the mark is gone once the stop ends')
})

await test('do-not-wake mark: written while the level is at or over the wind-down line, and removed when it is under', async () => {
  const h = await holdHost()
  h.store.set('usage:' + OTHER, { at: NOW, windows: [seven(95)] }) // a peer's reading: the limit is the account's
  await tickBeat(h)
  same(h.files.has(HOLD), true, 'the mark stands over the line')
  h.store.set('usage:' + OTHER, { at: NOW, windows: [seven(10)] })
  await tickBeat(h)
  same(h.files.has(HOLD), false, 'the mark is gone under the line')
})

await test('do-not-wake mark: session end removes it, and so does an end for a resume', async () => {
  for (const reason of ['other', 'resume']) {
    const h = await holdHost()
    await safe(h, '')
    same(h.files.has(HOLD), true, `${reason}: the mark before the end`)
    await fire(h, 'session.end', { sessionId: ID, reason })
    same(h.files.has(HOLD), false, `${reason}: the mark left after the end`)
  }
})

await test('do-not-wake mark: with no mailbox it has no reader, and a safe stop writes none', async () => {
  const h = await holdHost({ env: { HOME: '/home/u' } })
  await safe(h, '')
  await tickBeat(h)
  same(holdWrites(h), 0, 'mark writes with no mailbox')
})

await test('stopped mark: a prompt the person types (composer, bridge) clears it; an sdk prompt (child-session note, CI event, auto-resume), a plugin, notice, peer, schedule or continuation prompt keeps it; a turn start alone clears nothing; Resume all stopped sends the cleared session nothing', async () => {
  // One prompt per origin, each to its own stopped session. The first row, the person's own, is the green control.
  const rows = [
    ['composer prompt', 'composer', 'check the build log'],
    ['bridge prompt', 'bridge', 'check the build log'],
    ['sdk prompt (child-session note, CI event, auto-resume)', 'sdk', 'check the build log'],
    ['safe-stop prompt of the mod', 'plugin', lib.safeStopMessage(PROMPT, handoffOf(ID))],
    ['resume prompt of the mod', 'plugin', lib.resumeMessage(handoffOf(ID))],
    ['background notice', 'task-notification', NOTICE],
    ['peer message', 'peer', 'a message from another session'],
    ['scheduled prompt', 'scheduled-trigger', 'the scheduled check'],
    ['auto-continuation', 'auto-continuation', 'continue'],
  ]
  for (const [label, kind, text] of rows) {
    const { s, resumeShown } = await stoppedRow()
    assert.ok(await resumeShown(ID), `${label}: no Resume on the stopped row before the prompt`)
    await submit(s, text, kind)
    const shown = await resumeShown(ID)
    assert.equal(shown, !PERSON_KINDS.has(kind), PERSON_KINDS.has(kind) ? `${label}: the person's prompt did not clear the stop mark` : `${label}: the prompt cleared the stop mark`)
  }
  // A turn start alone, with no prompt before it, clears nothing.
  const turn = await stoppedRow()
  assert.ok(await turn.resumeShown(ID), 'a turn start alone: no Resume on the stopped row before the turn start')
  await fire(turn.s, 'turn.start', { text: 'check the build log', turnId: 't1' })
  assert.ok(await turn.resumeShown(ID), 'a turn start alone cleared the stop mark')
  // The person's prompt clears a's mark and b keeps its own; Resume all stopped sends a nothing and sends b its prompt.
  const store = new Map()
  const a = await brakeHost({ python: pyOk(handoffOf(ID)), store, env: { HOME: '/home/u' } })
  await safe(a, '')
  const b = await brakeHost({ sid: OTHER, python: pyOk(handoffOf(OTHER)), store, env: { HOME: '/home/u' } })
  await safe(b, '')
  await submit(a, 'check the build log', 'composer')
  const c = await brakeHost({ sid: THIRD, store })
  await openBoard(c)
  const tree = await pane(c)
  assert.ok(rowButton(tree, ID), 'no row for the session the person typed in, so the Resume check below proves nothing')
  assert.ok(!resumeButton(tree, ID), 'Resume still shows on the row the person typed in')
  assert.ok(resumeButton(tree, OTHER), 'no Resume on the row still stopped')
  const sent = [a.submitted.length, b.submitted.length]
  await resumeAll(tree).props.onPress()
  await settle()
  await tickBeat(a)
  await tickBeat(b)
  same(a.submitted.length, sent[0], 'Resume all stopped sent the session the person typed in a prompt')
  same(b.submitted.length, sent[1] + 1, 'Resume all stopped: the still-stopped session got no prompt')
})

await test('usage brake: a session whose own reading is older uses a peer\'s newer reading of its account; another account, an older peer reading and no reading of its own change nothing', async () => {
  // (a) Same account: the peer's 96% is newer than this session's 40%, so this session's call is refused.
  let store = new Map()
  const own = await brakeHost({ store })
  await measure(own, [seven(40)])
  const peer = await brakeHost({ sid: OTHER, store })
  peer.now = NOW + 1000
  await measure(peer, [seven(96)])
  await fire(own, 'turn.start', {}) // the turn starts: the peer's reading is loaded here, not on the call
  expectRefused(await attempt(own, 'Workflow', { script: 'x' }), 'a 40% session while a newer peer reading of its account is 96%')
  // (b) Another account: the peer's reading is not used.
  store = new Map()
  const own2 = await brakeHost({ store })
  await measure(own2, [seven(40)])
  const other = await brakeHost({ sid: OTHER, store })
  other.now = NOW + 1000
  await measure(other, [seven(96, iso(7_200_000))])
  await fire(own2, 'turn.start', {})
  expectRuns(await attempt(own2, 'Workflow', { script: 'x' }), 'a 40% session while a peer on another account reads 96%')
  // (c) An older peer reading never lowers this session's newer 96%.
  store = new Map()
  const older = await brakeHost({ sid: OTHER, store })
  await measure(older, [seven(10)])
  const own3 = await brakeHost({ store })
  own3.now = NOW + 1000
  await measure(own3, [seven(96)])
  await fire(own3, 'turn.start', {})
  expectRefused(await attempt(own3, 'Workflow', { script: 'x' }), 'a 96% session while an older peer reading of its account is 10%')
  // (d) A session with no reading of its own uses none.
  store = new Map()
  const reader = await brakeHost({ sid: OTHER, store })
  reader.now = NOW + 1000
  await measure(reader, [seven(96)])
  const none = await brakeHost({ store })
  await fire(none, 'turn.start', {})
  expectRuns(await attempt(none, 'Workflow', { script: 'x' }), 'a session with no reading of its own while a peer reads 96%')
})

await test('usage brake: a peer reading sets no level once its seven-day window has reset', async () => {
  const store = new Map()
  const own = await brakeHost({ store })
  await measure(own, [seven(40)])
  const peer = await brakeHost({ sid: OTHER, store })
  peer.now = NOW + 1000
  await measure(peer, [seven(96)])
  await fire(own, 'turn.start', {})
  expectRefused(await attempt(own, 'Workflow', { script: 'x' }), 'a 40% session while a peer reads 96% in a window that runs')
  own.now = NOW + 4_000_000 // past the reset at NOW + 3600000, with no new reading from either session
  await fire(own, 'turn.start', {}) // the turn starts after the reset: the peer's window has reset, so it sets no level
  expectRuns(await attempt(own, 'Workflow', { script: 'x' }), 'a 40% session after the peer window reset')
})

await test('board: a stopped row has a Resume button, the pane has Resume all stopped, and a row not stopped has no Resume button', async () => {
  const store = new Map()
  const stopped = await brakeHost({ python: pyOk(), store, env: { HOME: '/home/u' } })
  await safe(stopped, '')
  const other = await brakeHost({ sid: OTHER, store })
  await openBoard(other)
  const tree = await pane(other)
  assert.ok(resumeButton(tree, ID), 'no Resume button on the stopped row')
  assert.ok(resumeAll(tree), 'the pane has no Resume all stopped button')
  assert.ok(!resumeButton(tree, OTHER), 'a row that is not stopped has a Resume button')
})

// The pane's texts, its button labels included, that say a session was not told to stop.
async function notToldCount(h) {
  await openBoard(h)
  const tree = await pane(h)
  return [...paneTexts(tree), ...buttons(tree).map(b => b.props.label)].filter(t => /not told/i.test(String(t))).length
}

await test('board: a session not marked stopped says it was not told while the newest reading of its account is at or over 88%', async () => {
  // A peer on the same account reads `peerPct`; the peer's own row is stopped at 88% and up, so only this session can say "not told".
  const told = async (peerPct, peerResets) => {
    const store = new Map()
    const c = await brakeHost({ store, python: pyOk() })
    await measure(c, [seven(40)])
    const p = await brakeHost({ sid: OTHER, store, python: pyOk() })
    p.now = NOW + 1000
    await measure(p, [seven(peerPct, peerResets)])
    return notToldCount(c)
  }
  same(await told(88), 1, 'rows that say not told, with the peer on the same account at 88%')
  same(await told(87), 0, 'rows that say not told, with the peer on the same account at 87%')
  same(await told(88, iso(7_200_000)), 0, 'rows that say not told, with the peer on another account at 88%')
})

await test('resume: a press saves a request; the stopped session reads it on its next beat, deletes it, and submits one resume prompt to itself', async () => {
  const store = new Map()
  const s = await brakeHost({ python: pyOk(), store, env: { HOME: '/home/u' } })
  const beforeStop = keysNow(s)
  await safe(s, '')
  const mark = added(s, beforeStop)
  assert.ok(mark.length > 0, 'no stop mark to resume from')
  const sent = s.submitted.length
  await tickBeat(s)
  same(s.submitted.length, sent, 'prompts from a beat alone, with no press')
  const c = await brakeHost({ sid: OTHER, store })
  await openBoard(c)
  const button = resumeButton(await pane(c), ID)
  assert.ok(button, 'no Resume button on the stopped row')
  const beforePress = keysNow(c)
  await button.props.onPress()
  await settle()
  const request = added(c, beforePress)
  assert.ok(request.length > 0, 'the press saved no request')
  await tickBeat(c)
  same(c.submitted.length, 0, 'prompts to the session that pressed')
  await tickBeat(s)
  same(s.submitted.length, sent + 1, 'prompts to the stopped session on its beat')
  const text = s.submitted[sent]
  assert.match(text, /resume/i, `the prompt does not say resume: ${text}`)
  assert.ok(text.includes(HANDOFF), `the prompt does not name its own handoff: ${text}`)
  assert.match(text, /next steps/i, `the prompt does not say go on from its next steps: ${text}`)
  assert.ok(!text.includes(OTHER), `the prompt names another session: ${text}`)
  same(mark.concat(request).filter(k => s.store.has(k)), [], 'the stop mark or the request is still there after the resume')
  await tickBeat(s)
  same(s.submitted.length, sent + 1, 'prompts on a second beat')
  same(s.beats.filter(b => b.live).map(b => b.ms), [lib.HEARTBEAT_MS], 'live beats after the resume')
})

await test('resume: a request waits while the live level is at or over 88%, and goes on the first beat under it', async () => {
  const store = new Map()
  const s = await brakeHost({ python: pyOk(), store, env: { HOME: '/home/u' } })
  await measure(s, [seven(88)]) // the wind-down sends the stop prompt once
  const stops = s.submitted.length
  const c = await brakeHost({ sid: OTHER, store })
  await openBoard(c)
  const button = resumeButton(await pane(c), ID)
  assert.ok(button, 'no Resume button on the stopped row')
  const beforePress = keysNow(s)
  await button.props.onPress()
  await settle()
  const request = added(s, beforePress)
  assert.ok(request.length > 0, 'the press saved no request')
  await tickBeat(s)
  await tickBeat(s)
  same(s.submitted.length, stops, 'resume prompts at 88%')
  assert.ok(request.every(k => s.store.has(k)), 'the request was kept at 88%')
  await measure(s, [seven(87)])
  await tickBeat(s)
  same(s.submitted.length, stops + 1, 'resume prompts on the first beat under 88%')
  assert.match(s.submitted[stops], /resume/i, `the prompt does not say resume: ${s.submitted[stops]}`)
  same(request.filter(k => s.store.has(k)), [], 'the request left after it was read')
})

await test('resume all stopped: each stopped session gets its own resume prompt on its beat; a session that is not stopped gets none', async () => {
  const store = new Map()
  const a = await brakeHost({ python: pyOk(handoffOf(ID)), store, env: { HOME: '/home/u' } })
  await safe(a, '')
  const b = await brakeHost({ sid: OTHER, python: pyOk(handoffOf(OTHER)), store, env: { HOME: '/home/u' } })
  await safe(b, '')
  const n = await brakeHost({ sid: THIRD, python: pyOk(handoffOf(THIRD)), store })
  const sent = [a.submitted.length, b.submitted.length, n.submitted.length]
  await openBoard(n)
  const all = resumeAll(await pane(n))
  assert.ok(all, 'the pane has no Resume all stopped button')
  await all.props.onPress()
  await settle()
  await tickBeat(a)
  await tickBeat(b)
  await tickBeat(n)
  same(a.submitted.length, sent[0] + 1, 'resume prompts to the first stopped session')
  same(b.submitted.length, sent[1] + 1, 'resume prompts to the second stopped session')
  same(n.submitted.length, sent[2], 'resume prompts to a session that is not stopped')
  assert.ok(a.submitted[sent[0]].includes(handoffOf(ID)) && !a.submitted[sent[0]].includes(OTHER), `first prompt names the wrong session: ${a.submitted[sent[0]]}`)
  assert.ok(b.submitted[sent[1]].includes(handoffOf(OTHER)) && !b.submitted[sent[1]].includes(ID), `second prompt names the wrong session: ${b.submitted[sent[1]]}`)
})

// ---- /brake usage <word> <n> and /brake load. The mode file is the mod's own $.fs write to <config dir>/state/brake-mode.json,
// the file the reader (guard_load_brake.brake_mode) reads. Only the owner's attended write sets it.
const LOAD_CFG = '/home/u/.claude'
const LOAD_FILE = LOAD_CFG + '/state/brake-mode.json'
const loadHost = (opts = {}) => brakeHost({ env: { CLAUDE_CONFIG_DIR: LOAD_CFG }, hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '1' }, ...opts })
const runs = h => h.pythonCalls.length + h.gitCalls.length + h.agentCalls.length
const modeFile = h => JSON.parse(h.files.get(LOAD_FILE))

await test('usage brake /brake usage <word> <n>: each word sets its one line, the forgiving words and 89% too; the other four lines stay', async () => {
  for (const [args, want] of [
    ['usage workflows 84', [84, 85, 88, 92, 96]],
    ['usage sessions 86', [82, 86, 88, 92, 96]],
    ['usage wind down 89%', [82, 85, 89, 92, 96]],
    ['usage winddown 89', [82, 85, 89, 92, 96]],
    ['usage save 94', [82, 85, 88, 94, 96]],
    ['usage hard stop 94', [82, 85, 88, 92, 94]],
    ['usage hardstop 98', [82, 85, 88, 92, 98]],
  ]) {
    const h = await brakeHost()
    const r = await brakeCmd(h, args)
    same(h.store.get(LEVELS_KEY)?.levels, want, `${args}: saved lines`)
    same(roRowsMissing(r.text, want), [], `${args}: the reply does not show the lines in force as rows`)
  }
  const saved = await brakeHost({ seed: [[LEVELS_KEY, { levels: [60, 70, 80, 90, 95], at: 1 }]] })
  await brakeCmd(saved, 'usage save 91')
  same(saved.store.get(LEVELS_KEY)?.levels, [60, 70, 80, 91, 95], 'the one-line edit starts from the saved lines: save 91 on 60/70/80/90/95')
  const shared = await brakeHost(sharedOpts())
  await brakeCmd(shared, 'usage save 91')
  same(shared.store.get(LEVELS_KEY)?.levels, [60, 70, 80, 91, 95], 'with nothing saved here, the one-line edit starts from the shared lines: save 91 on 60/70/80/90/95')
  const plugin = await brakeHost()
  await brakeCmd(plugin, 'usage sessions 84', { kind: 'plugin' })
  assert.equal(plugin.store.has(LEVELS_KEY), false, 'a plugin-origin one-line save wrote the store')
})

await test('usage brake /brake load write: the owner\'s attended write sets <config dir>/state/brake-mode.json to exactly {mode, until, id, at}; 8h and 30m set until, no length leaves it null; no process starts', async () => {
  const h = await loadHost()
  const before = runs(h)
  await brakeCmd(h, 'load turbo 8h')
  assert.ok(h.files.has(LOAD_FILE), `scope: load turbo 8h wrote no file at ${LOAD_FILE}`)
  const j = modeFile(h)
  same(Object.keys(j).sort(), ['at', 'id', 'mode', 'until'], 'the mode file keys')
  assert.equal(j.mode, 'turbo', 'the mode')
  assert.match(j.until, /(Z|\+00:00)$/, 'until is an ISO UTC instant')
  assert.equal(Date.parse(j.until), NOW + 8 * 3600_000, 'until is 8 hours after now')
  assert.equal(j.id, ID, 'id is the session')
  assert.equal(Date.parse(j.at), NOW, 'at is now')
  assert.equal(runs(h), before, 'the load write started a process')
  await brakeCmd(h, 'load light 30m')
  assert.equal(modeFile(h).mode, 'light', 'load light 30m: the mode')
  assert.equal(Date.parse(modeFile(h).until), NOW + 30 * 60_000, 'load light 30m: until is 30 minutes after now')
  await brakeCmd(h, 'load light')
  assert.equal(modeFile(h).until, null, 'load light with no length: until is null')
  await brakeCmd(h, 'load normal')
  assert.equal(modeFile(h).mode, 'normal', 'load normal leaves a file that reads normal')
  assert.equal(modeFile(h).until, null, 'load normal: until is null')
})

await test('usage brake /brake load: reads the mode file; no file, or a turbo file whose until has passed, reads normal; a live turbo file names turbo and its end', async () => {
  const none = await loadHost()
  assert.match((await brakeCmd(none, 'load')).text, /normal/i, 'scope: /brake load with no mode file names normal')
  const live = await loadHost({ files: new Map([[LOAD_FILE, JSON.stringify({ mode: 'turbo', until: new Date(NOW + 3600_000).toISOString(), id: ID, at: new Date(NOW).toISOString() })]]) })
  const lt = (await brakeCmd(live, 'load')).text
  assert.match(lt, /turbo/i, 'a live turbo file: /brake load names turbo')
  assert.match(lt, /until/i, 'a live turbo file: /brake load names when the mode ends')
  const ended = await loadHost({ files: new Map([[LOAD_FILE, JSON.stringify({ mode: 'turbo', until: new Date(NOW - 1000).toISOString(), id: ID, at: new Date(NOW - 3600_000).toISOString() })]]) })
  const et = (await brakeCmd(ended, 'load')).text
  assert.match(et, /normal/i, 'a turbo file whose until has passed: /brake load names normal')
  assert.doesNotMatch(et, /turbo/i, 'a turbo file whose until has passed: /brake load still names turbo')
})

await test('usage brake /brake load write: refused unless the owner typed it in an attended session; the attended flag is the hook env, not env.get; an unread or missing flag says to type brake turbo', async () => {
  for (const [label, opts, origin, saysTurbo] of [
    ['the hook env says not attended while env.get says attended', { hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '0' }, env: { CLAUDE_CONFIG_DIR: LOAD_CFG, CLAUDE_CODE_SESSION_ATTENDED: '1' } }, undefined, false],
    ['the hook env cannot be read', { hookEnvThrows: true }, undefined, true],
    ['the hook env has no attended flag', { hookEnv: {} }, undefined, true],
    ['a plugin wrote the command', {}, { kind: 'plugin' }, false],
  ]) {
    const control = await loadHost()
    await brakeCmd(control, 'load turbo 8h')
    assert.ok(control.files.has(LOAD_FILE), `scope: the control, with nothing broken, writes the file (before: ${label})`)
    const h = await loadHost(opts)
    const r = await brakeCmd(h, 'load turbo 8h', origin)
    assert.equal(h.files.has(LOAD_FILE), false, `${label}: the mode file was written`)
    if (saysTurbo) assert.match(r.text, /brake turbo/, `${label}: the reply does not say to type brake turbo`)
  }
})

await test('usage brake /brake load write: a mode other than light, turbo or normal, a length other than <n>h or <n>m, or an extra word saves nothing', async () => {
  const control = await loadHost()
  await brakeCmd(control, 'load turbo 8h')
  assert.ok(control.files.has(LOAD_FILE), 'scope: load turbo 8h writes the file, the control for the refusals below')
  for (const bad of ['load loud 8h', 'load turbo 2d', 'load turbo for a while', 'load turbo 8h please', 'load turbo h']) {
    const h = await loadHost()
    await brakeCmd(h, bad)
    assert.equal(h.files.has(LOAD_FILE), false, `"${bad}" wrote the mode file`)
  }
})

await test('usage brake: /brake light, turbo or normal without the word load writes nothing and names the form /brake load', async () => {
  const control = await loadHost()
  await brakeCmd(control, 'load turbo 8h')
  assert.ok(control.files.has(LOAD_FILE), 'scope: load turbo 8h writes the file, the control for the refusals below')
  for (const mode of ['light', 'turbo', 'normal']) {
    const h = await loadHost()
    const r = await brakeCmd(h, mode)
    assert.equal(h.files.has(LOAD_FILE), false, `/brake ${mode}: wrote the mode file`)
    assert.match(r.text, /brake load/, `/brake ${mode}: the reply does not give the form /brake load ${mode}`)
  }
})

await test('usage brake /brake load write: a cloud session writes no mode file and says it is cloud', async () => {
  const control = await loadHost()
  await brakeCmd(control, 'load turbo 8h')
  assert.ok(control.files.has(LOAD_FILE), 'scope: load turbo 8h writes the file outside a cloud session, the control')
  const h = await loadHost({ env: { CLAUDE_CONFIG_DIR: LOAD_CFG, CLAUDE_CODE_REMOTE: 'true' }, hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '1', CLAUDE_CODE_REMOTE: 'true' } })
  const r = await brakeCmd(h, 'load turbo 8h')
  assert.equal(h.files.has(LOAD_FILE), false, 'a cloud session wrote the mode file')
  assert.match(r.text, /cloud/i, 'the cloud refusal does not say cloud')
})

// ---- the /brake pane (direction A, bar on top): the presses, and the bar. The pane is drawn for requestId BRAKE_PANE. Each Button is
// found by its key: line-<word> (a tick, opens that line's editor), minus-<word> and plus-<word> (the editor's steppers),
// save-lines, reset-lines, and mode-light, mode-normal, mode-turbo. A press is the Button's onPress, as the Resume cases make it.
// A bar is one row of six zone Boxes, each a whole-percent width (the gaps between zones are the ticks). A zone's empty track is
// backgroundColor subtle on the terminal and promptBorder on the other surfaces, and its fill child takes the colour of the reading. The pane draws no ▲ marker.
const BRAKE_PANE = 'session-board-brake'
const MODE_KEYS = ['mode-light', 'mode-normal', 'mode-turbo']
const widthOf = w => (typeof w === 'number' ? w : typeof w === 'string' && /^\d+(?:\.\d+)?%$/.test(w) ? Number(w.slice(0, -1)) : null)
const childrenOf = n => [n.props.children].flat(Infinity).filter(c => c && typeof c === 'object' && c.props)
// The brake pane's tree. chain, not fire: with no handler for the pane the reply is null, and each step asserts the element it needs.
const brakeTree = (h, bodyColumns = 80, surface = 'terminal') => chain(h, 'ui.render', { surface, component: 'Pane', requestId: BRAKE_PANE, bodyColumns }, async () => null)
const brakeTexts = async (h, why) => { const t = await brakeTree(h); assert.ok(t, `${why}: the brake pane is not drawn`); return paneTexts(t).map(String).join('\n') }
// One press, as the host makes it: the Button by key, pressed, then its work settled. why names the step in a failure.
// optional: a Button the pane does not draw is no press, and the call returns false.
async function pressKey(h, key, why, optional = false) {
  const tree = await brakeTree(h)
  assert.ok(tree, `${why}: the brake pane is not drawn (no ui.render handler for ${BRAKE_PANE})`)
  const b = buttons(tree).find(n => n.props.key === key)
  if (optional && !b) return false
  assert.ok(b, `${why}: the brake pane has no button ${key}`)
  await b.props.onPress()
  await settle()
  return true
}
// The zone rows, one per bar: a Box whose six children are Boxes with a whole-percent width.
const zoneRowsOf = tree => kids(tree).filter(n => n.name === 'Box' && childrenOf(n).length === 6 && childrenOf(n).every(c => c.name === 'Box' && widthOf(c.props.width) !== null))
const zoneRowOf = tree => zoneRowsOf(tree)[0]
// Each Text in the tree that holds the marker glyph. The pane draws none.
const trianglesOf = tree => kids(tree).filter(n => n.name === 'Text' && String(n.props.children).includes('▲'))
// The colour of each fill child in a zone row: a zone with no fill has no entry.
const fillsOf = row => childrenOf(row).flatMap(z => childrenOf(z).map(f => f.props.backgroundColor))
// The zone widths for a set of lines: each zone runs from one line to the next, and the last one to 100.
const zonesFor = lines => { const e = [0, ...lines, 100]; return e.slice(1).map((v, i) => v - e[i]) }
const attendedBrake = (opts = {}) => brakeHost({ env: { CLAUDE_CONFIG_DIR: LOAD_CFG }, hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '1' }, ...opts })

await test('brake pane mode: an attended session draws the three mode Buttons; a cloud session draws none and says it is cloud', async () => {
  const control = await attendedBrake()
  const ct = await brakeTree(control)
  assert.ok(ct, 'scope: the brake pane is not drawn in an attended session')
  same(MODE_KEYS.filter(k => !buttons(ct).some(b => b.props.key === k)), [], 'scope: mode Buttons missing in an attended session')
  const h = await brakeHost({ env: { CLAUDE_CONFIG_DIR: LOAD_CFG, CLAUDE_CODE_REMOTE: 'true' }, hookEnv: { CLAUDE_CODE_REMOTE: 'true', CLAUDE_CODE_SESSION_ATTENDED: '1' } })
  const tree = await brakeTree(h)
  assert.ok(tree, 'cloud: the brake pane is not drawn')
  same(MODE_KEYS.filter(k => buttons(tree).some(b => b.props.key === k)), [], 'a cloud session draws mode Buttons')
  assert.match(paneTexts(tree).map(String).join('\n'), /^A cloud session always reads normal\./m, 'a cloud session does not say A cloud session always reads normal.')
})

await test('brake pane mode: a press in a session that is not attended writes no mode file and says why beside the switch', async () => {
  const control = await attendedBrake()
  await pressKey(control, 'mode-turbo', 'scope: the attended turbo press')
  assert.ok(control.fileWrites.includes(LOAD_FILE), 'scope: the attended turbo press wrote no mode file, so it is no control')
  const h = await brakeHost({ env: { CLAUDE_CONFIG_DIR: LOAD_CFG }, hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '0' } })
  await pressKey(h, 'mode-turbo', 'the turbo press in a session that is not attended')
  same(h.fileWrites.filter(p => p === LOAD_FILE), [], 'a press in a session that is not attended wrote the mode file')
  const texts = await brakeTexts(h, 'the refused press')
  assert.match(texts, /not attended/i, 'the refusal does not say the session is not attended')
  assert.match(texts, /brake turbo/, 'the refusal does not give the typed line brake turbo')
})

await test('brake pane mode: a press in an attended session writes the mode file once, with turbo and no end time', async () => {
  const h = await attendedBrake()
  await pressKey(h, 'mode-turbo', 'the turbo press in an attended session')
  same(h.fileWrites.filter(p => p === LOAD_FILE).length, 1, 'the mode file writes')
  same([modeFile(h).mode, modeFile(h).until], ['turbo', null], 'the mode and its end')
})

await test('brake pane lines: a stepper press changes the draft and saves nothing; Save lines writes the lines key once, with the value /brake usage saves', async () => {
  const h = await brakeHost()
  const before = h.writes.length
  await pressKey(h, 'line-workflows', 'open the workflows line')
  await pressKey(h, 'plus-workflows', 'plus on the workflows line')
  same(h.writes.slice(before), [], 'a stepper press wrote the store')
  await pressKey(h, 'save-lines', 'Save lines')
  same(h.writes.slice(before), [LEVELS_KEY], 'Save lines wrote other than the one lines key')
  const typed = await brakeHost()
  await brakeCmd(typed, 'usage 83 85 88 92 96')
  same(h.store.get(LEVELS_KEY), typed.store.get(LEVELS_KEY), 'the press saved other than /brake usage saves')
})

await test('brake pane lines: a stepper press that breaks the order is refused, saves nothing, and the pane says why', async () => {
  // The wind-down line (88) moved down to the sessions line (85) is refused; moved up to the save line (92) it is refused too.
  for (const [dir, key, presses, reason] of [['down', 'minus-winddown', 3, /above 85/], ['up', 'plus-winddown', 4, /below 92/]]) {
    const h = await brakeHost()
    await pressKey(h, 'line-winddown', `${dir}: open the wind-down line`)
    for (let i = 1; i < presses; i++) await pressKey(h, key, `${dir}: a move that keeps the order`)
    const before = h.writes.length
    await pressKey(h, key, `${dir}: the move that breaks the order`)
    same(h.writes.slice(before), [], `${dir}: a press that breaks the order wrote the store`)
    const texts = await brakeTexts(h, `${dir}: the refused move`)
    assert.match(texts, /not moved/i, `${dir}: the pane does not say the line was not moved`)
    assert.match(texts, reason, `${dir}: the reason does not name the line the wind-down cannot pass`)
  }
})

await test('brake pane lines: with the lines key unreadable, the typed refusal stands, and a press on a line or Save lines writes nothing and the pane says nothing saved', async () => {
  for (const [name, reading] of [['no reading', false], ['a reading', true]]) {
    const h = await brakeHost({ seed: [[LEVELS_KEY, THROWS]] })
    if (reading) await measure(h, [win('seven_day', 40)]) // with a reading, a press takes the lines in force, read at the reading
    const before = h.writes.length
    const typed = (await brakeCmd(h, 'usage workflows 83')).text
    assert.ok(typed.startsWith('brake: failed, nothing saved'), `${name}: the typed refusal changed: ${JSON.stringify(typed.slice(0, 80))}`)
    await pressKey(h, 'line-workflows', `${name}: open the workflows line`)
    await pressKey(h, 'plus-workflows', `${name}: plus on the workflows line`, true)
    await pressKey(h, 'save-lines', `${name}: Save lines`, true)
    same(h.writes.slice(before), [], `${name}: the typed refusal or a press wrote the store`)
    assert.match(await brakeTexts(h, `${name}: the pane after the presses`), /^Nothing saved\. The saved lines could not be read/m, `${name}: the pane does not say Nothing saved. The saved lines could not be read`)
  }
})

await test('brake pane lines: a lines key that breaks after the draft opens makes Save refuse, and writes nothing', async () => {
  const control = await brakeHost()
  await pressKey(control, 'line-workflows', 'control: open the workflows line')
  await pressKey(control, 'plus-workflows', 'control: plus on the workflows line')
  await pressKey(control, 'save-lines', 'control: Save lines')
  same(control.writes.filter(k => k === LEVELS_KEY).length, 1, 'control: Save did not write the lines key once')
  const h = await brakeHost()
  await pressKey(h, 'line-workflows', 'open the workflows line')
  await pressKey(h, 'plus-workflows', 'plus on the workflows line')
  h.store.set(LEVELS_KEY, THROWS) // the key breaks after the draft opened
  const before = h.writes.length
  await pressKey(h, 'save-lines', 'Save lines')
  same(h.writes.slice(before), [], 'Save wrote the store with the lines key unreadable')
  assert.match(await brakeTexts(h, 'the pane after Save'), /nothing saved/i, 'the pane does not say nothing saved')
})

await test('brake pane reset: with the lines key unreadable, Reset to defaults refuses, writes nothing, and the pane says nothing saved', async () => {
  const seed = [[LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 }]]
  const control = await brakeHost({ seed })
  await measure(control, [win('seven_day', 40)]) // a reading loads the saved lines, so Reset to defaults is drawn
  await pressKey(control, 'reset-lines', 'control: Reset to defaults')
  same(control.deletes.filter(k => k === LEVELS_KEY).length, 1, 'control: Reset to defaults did not delete the lines key once')
  const h = await brakeHost({ seed })
  await measure(h, [win('seven_day', 40)])
  h.store.set(LEVELS_KEY, THROWS)
  const before = h.writes.length
  await pressKey(h, 'reset-lines', 'Reset to defaults with the lines key unreadable')
  same(h.writes.slice(before), [], 'Reset to defaults wrote the store with the lines key unreadable')
  same(h.deletes.filter(k => k === LEVELS_KEY), [], 'Reset to defaults deleted the lines key while it was unreadable')
  assert.match(await brakeTexts(h, 'the pane after Reset'), /nothing saved/i, 'the pane does not say nothing saved')
})

await test('brake pane lines: a Save press repeated from the tree drawn before the save writes nothing more, throws nothing, and the pane stays drawn', async () => {
  const h = await brakeHost()
  await pressKey(h, 'line-workflows', 'open the workflows line')
  await pressKey(h, 'plus-workflows', 'plus on the workflows line')
  const stale = buttons(await brakeTree(h)).find(n => n.props.key === 'save-lines')
  assert.ok(stale, 'scope: the open editor has no Save lines button')
  await pressKey(h, 'save-lines', 'Save lines')
  same(h.writes.filter(k => k === LEVELS_KEY).length, 1, 'scope: the first Save did not write the lines key once')
  const before = h.writes.length
  let threw = null
  try { await stale.props.onPress(); await settle() } catch (e) { threw = e }
  assert.equal(threw, null, `a repeated Save press threw: ${threw && threw.message}`)
  same(h.writes.slice(before), [], 'a repeated Save press wrote the store')
  assert.ok(await brakeTree(h), 'a repeated Save press left the pane undrawn')
})

await test('brake pane reset: Reset deletes the saved lines key and writes nothing, so the shared lines, else the defaults, apply again', async () => {
  const plain = await brakeHost()
  const pt = await brakeTree(plain)
  assert.ok(pt, 'scope: the brake pane is not drawn with the default lines')
  assert.ok(!buttons(pt).some(b => b.props.key === 'reset-lines'), 'the default lines draw Reset to defaults outside the editor')
  for (const [name, opts, after] of [['no shared option', {}, lib.BRAKE_DEFAULT_LINES], ['a shared option', sharedOpts(), SHARED_LINES]]) {
    const h = await brakeHost({ seed: [[LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 }]], ...opts })
    await measure(h, [win('seven_day', 40)]) // a reading reads the saved lines
    const before = h.writes.length
    await pressKey(h, 'reset-lines', `${name}: Reset with saved lines`)
    same([h.deletes.filter(k => k === LEVELS_KEY).length, h.store.has(LEVELS_KEY)], [1, false], `${name}: Reset did not delete the saved lines key: [deletes, still saved]`)
    same(h.writes.slice(before), [], `${name}: Reset wrote the store`)
    same(roRowsMissing((await brakeCmd(h, 'usage')).text, after), [], `${name}: after Reset the lines in force are wrong`)
  }
})

await test('brake pane reset: a Reset press repeated from the tree drawn before the reset writes nothing more, throws nothing, and the pane stays drawn', async () => {
  const h = await brakeHost({ seed: [[LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 }]] })
  await measure(h, [win('seven_day', 40)]) // a reading loads the saved lines, so Reset to defaults is drawn
  const stale = buttons(await brakeTree(h)).find(n => n.props.key === 'reset-lines')
  assert.ok(stale, 'scope: the saved lines draw no Reset to defaults button')
  await pressKey(h, 'reset-lines', 'Reset to defaults')
  same(h.store.has(LEVELS_KEY), false, 'scope: the first Reset did not delete the saved lines')
  const before = h.writes.length
  const deleted = h.deletes.length
  let threw = null
  try { await stale.props.onPress(); await settle() } catch (e) { threw = e }
  assert.equal(threw, null, `a repeated Reset press threw: ${threw && threw.message}`)
  same(h.writes.slice(before), [], 'a repeated Reset press wrote the store')
  same(h.deletes.slice(deleted), [], 'a repeated Reset press deleted from the store')
  assert.ok(await brakeTree(h), 'a repeated Reset press left the pane undrawn')
})

await test('brake pane reset: with a shared option, saved lines are headed saved and draw Reset even when equal to the shared ones, and Reset deletes them', async () => {
  const resetDrawn = async (saved, why) => {
    const h = await brakeHost({ seed: saved ? [[LEVELS_KEY, { levels: saved, at: 1 }]] : [], ...sharedOpts() })
    await measure(h, [win('seven_day', 40)]) // a reading reads the lines in force
    const tree = await brakeTree(h)
    assert.ok(tree, `${why}: the brake pane is not drawn`)
    return { h, drawn: buttons(tree).some(n => n.props.key === 'reset-lines'), text: paneTexts(tree).map(String).join('\n') }
  }
  const equal = await resetDrawn(SHARED_LINES, 'saved equal to shared')
  same(equal.drawn, true, 'saved lines equal to the shared ones draw no Reset')
  assert.match(equal.text, /^Lines \(saved with \/brake\)$/m, 'saved lines equal to the shared ones are not headed saved with /brake')
  await pressKey(equal.h, 'reset-lines', 'Reset with saved lines equal to the shared ones')
  same(equal.h.store.has(LEVELS_KEY), false, 'Reset left the saved lines that equal the shared ones')
  same((await resetDrawn(lib.BRAKE_DEFAULT_LINES, 'saved equal to the defaults')).drawn, true, 'Reset is drawn for saved lines equal to the code defaults, not the shared ones')
  const none = await resetDrawn(null, 'nothing saved')
  same(none.drawn, false, 'with nothing saved here, Reset is drawn')
  assert.match(none.text, /^Lines \(.*shared.*\)$/m, 'with nothing saved here, the pane heading does not say the lines are the shared ones')
})

await test('brake pane bar: one row of six zones per window at the lines in force, and no marker, at each reading', async () => {
  const reset = { kind: 'seven_day', percentUsed: 77, resetsAt: new Date(NOW - 60000).toISOString() }
  const rows = [
    ['default lines at 0%', null, [win('seven_day', 0)]],
    ['default lines at 33%', null, [win('seven_day', 33)]],
    ['default lines at 85%', null, [win('seven_day', 85)]],
    ['default lines at 92%', null, [win('seven_day', 92)]],
    ['default lines at 96%', null, [win('seven_day', 96)]],
    ['default lines at 100%', null, [win('seven_day', 100)]],
    ['saved lines 60 70 80 90 95 at 75%', [60, 70, 80, 90, 95], [win('seven_day', 75)]],
    ['five-hour 89 and seven-day 40', null, [win('five_hour', 89), win('seven_day', 40)]],
    ['seven-day reset beside a five-hour at 40%', null, [reset, win('five_hour', 40)]],
  ]
  const bad = []
  for (const [name, saved, wins] of rows) {
    const h = await brakeHost(saved ? { seed: [[LEVELS_KEY, { levels: saved, at: 1 }]] } : {})
    await measure(h, wins)
    const tree = await brakeTree(h)
    if (!tree) { bad.push(`${name}: the brake pane is not drawn`); continue }
    const bars = zoneRowsOf(tree)
    if (bars.length !== wins.length) { bad.push(`${name}: ${bars.length} zone rows, want ${wins.length}`); continue }
    const want = zonesFor(saved ?? [82, 85, 88, 92, 96])
    for (const row of bars) {
      const got = childrenOf(row).map(c => widthOf(c.props.width))
      if (JSON.stringify(got) !== JSON.stringify(want)) bad.push(`${name}: zone widths ${JSON.stringify(got)}, want ${JSON.stringify(want)}`)
    }
    if (trianglesOf(tree).length) bad.push(`${name}: the pane draws a marker`)
  }
  assert.equal(bad.length, 0, `the bar differs from the lines, or a marker is drawn, at: ${bad.join('; ')}`)
})

await test('brake pane bar: the empty track of each zone is subtle on the terminal and promptBorder on desktop, vscode and mobile, at no reading and at each reading; no marker is drawn; no reading says No reading yet', async () => {
  // The control: the fill takes its reading's colour, warning at 85%, where two zones fill.
  const control = await brakeHost()
  await measure(control, [win('seven_day', 85)])
  const controlTree = await brakeTree(control)
  assert.ok(controlTree && zoneRowOf(controlTree), 'scope: no zone row at 85%')
  same(fillsOf(zoneRowOf(controlTree)), ['warning', 'warning'], 'control: the filled zones at 85%')
  const reset = { kind: 'seven_day', percentUsed: 77, resetsAt: new Date(NOW - 60000).toISOString() }
  const rows = [
    ['no reading', null, 'terminal', 'subtle'],
    ['seven-day at 0%', [win('seven_day', 0)], 'terminal', 'subtle'],
    ['seven-day at 85%', [win('seven_day', 85)], 'terminal', 'subtle'],
    ['seven-day at 85% on desktop', [win('seven_day', 85)], 'desktop', 'promptBorder'],
    ['seven-day at 85% on vscode', [win('seven_day', 85)], 'vscode', 'promptBorder'],
    ['seven-day at 85% on mobile', [win('seven_day', 85)], 'mobile', 'promptBorder'],
    ['seven-day at 100%', [win('seven_day', 100)], 'terminal', 'subtle'],
    ['five-hour 89 and seven-day 40', [win('five_hour', 89), win('seven_day', 40)], 'terminal', 'subtle'],
    ['seven-day reset beside a five-hour at 40%', [reset, win('five_hour', 40)], 'terminal', 'subtle'],
  ]
  const bad = []
  for (const [name, wins, surface, want] of rows) {
    const h = await brakeHost()
    if (wins) await measure(h, wins)
    const tree = await brakeTree(h, 80, surface)
    if (!tree) { bad.push(`${name}: the brake pane is not drawn`); continue }
    const bars = zoneRowsOf(tree)
    const count = wins ? wins.length : 1
    if (bars.length !== count) { bad.push(`${name}: ${bars.length} zone rows, want ${count}`); continue }
    for (const row of bars) {
      const tracks = childrenOf(row).map(c => c.props.backgroundColor)
      if (JSON.stringify(tracks) !== JSON.stringify(Array(6).fill(want))) bad.push(`${name}: zone tracks ${JSON.stringify(tracks)}, want ${want}`)
    }
    if (trianglesOf(tree).length) bad.push(`${name}: the pane draws a marker`)
    if (!wins && !paneTexts(tree).some(t => /no reading yet/i.test(String(t)))) bad.push('no reading: the pane does not say No reading yet')
  }
  assert.equal(bad.length, 0, `the empty track is not the key its surface sets, or a marker is drawn, at: ${bad.join('; ')}`)
})

// The brake pane's layout and copy: the order of its blocks, the dimming of its status lines, the load section's note, the window
// headings, the tick labels and the editor's copy. Each case reads the tree the pane draws.
const paneNodes = tree => kids(tree).filter(n => n.name === 'Text')
const paneTextOf = (tree, want) => paneNodes(tree).find(n => String(n.props.children) === want)
const paneTextStarting = (tree, prefix) => paneNodes(tree).find(n => String(n.props.children).startsWith(prefix))
const paneTextsStarting = (tree, prefix) => paneNodes(tree).map(n => String(n.props.children)).filter(t => t.startsWith(prefix))
const setsCount = tree => paneNodes(tree).filter(n => String(n.props.children).includes('(this one sets the level)')).length
const editorOf = tree => kids(tree).find(n => n.name === 'Box' && n.props.borderStyle === 'round')
const tickLabel = (tree, key) => { const b = buttons(tree).find(n => n.props.key === key); return b && b.props.label }

await test('brake pane order: the usage bar, then the line ticks, then the status lines, then the load brake', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 89)]) // a reading that crosses a line draws the status lines
  const tree = await brakeTree(h)
  assert.ok(tree, 'scope: the brake pane is not drawn')
  const bar = zoneRowOf(tree)
  const head = lib.brakeSummary(89, lib.BRAKE_DEFAULT_LINES)[0]
  assert.ok(bar && paneTextOf(tree, head), `scope: no usage bar, or no "${head}" line`)
  const seq = kids(tree).flatMap(n => (n === bar ? ['bar']
    : n.name === 'Button' && String(n.props.key).startsWith('line-') ? ['ticks']
      : n.name === 'Text' && n.props.children === head ? ['status']
        : n.name === 'Button' && MODE_KEYS.includes(n.props.key) ? ['load'] : []))
  same(seq.filter((k, i) => k !== seq[i - 1]), ['bar', 'ticks', 'status', 'load'], 'the blocks in document order')
})

await test('brake pane status: the top crossed line, its effects and the Next line are not dimmed, and a secondary line is', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 89)])
  const tree = await brakeTree(h)
  assert.ok(tree, 'scope: the brake pane is not drawn')
  const crossed = lib.brakeRows(lib.BRAKE_DEFAULT_LINES).filter(r => r.at <= 89)
  const top = crossed[crossed.length - 1]
  const second = crossed[crossed.length - 2]
  const secondNode = paneTextStarting(tree, `${second.at}% ${second.word}: `)
  assert.ok(secondNode, 'scope: no secondary status line')
  assert.equal(!!secondNode.props.dimColor, true, 'control: the secondary status line is not dimmed')
  const topNodes = [paneTextOf(tree, `${top.at}% ${top.word}`), ...top.effects.map(e => paneTextOf(tree, e)), paneTextStarting(tree, 'Next: ')]
  assert.ok(topNodes.every(Boolean), 'scope: the top crossed line, one of its effects or the Next line is not drawn')
  same(topNodes.filter(n => n.props.dimColor).map(n => n.props.children), [], 'the top crossed line, its effects and the Next line are dimmed')
})

await test('brake pane load: No load reading yet. is drawn under the mode switch', async () => {
  const h = await attendedBrake()
  const tree = await brakeTree(h)
  assert.ok(tree, 'scope: the brake pane is not drawn')
  const switchAt = kids(tree).reduce((at, n, i) => (n.name === 'Button' && MODE_KEYS.includes(n.props.key) ? i : at), -1)
  assert.ok(switchAt >= 0, 'scope: no mode switch')
  const noteAt = kids(tree).findIndex(n => n.name === 'Text' && n.props.children === 'No load reading yet.')
  assert.ok(noteAt >= 0, 'the load section has no No load reading yet. line')
  assert.ok(noteAt > switchAt, 'No load reading yet. is not under the mode switch')
})

await test('brake pane mode: Mode in force is drawn only when the mode has an end time', async () => {
  const timed = await attendedBrake()
  await brakeCmd(timed, 'load turbo 8h')
  assert.match(await brakeTexts(timed, 'control: the timed turbo mode'), /^Mode in force: turbo, until /m, 'control: a timed mode does not say Mode in force')
  const h = await attendedBrake()
  await pressKey(h, 'mode-turbo', 'the turbo press with no end time')
  assert.doesNotMatch(await brakeTexts(h, 'the pane after the turbo press'), /Mode in force/, 'a mode with no end time repeats the pressed switch in Mode in force')
})

await test('brake pane window heading: each window reads Five-hour window or Seven-day window, with its percent used', async () => {
  const h = await brakeHost()
  await measure(h, [win('five_hour', 89), win('seven_day', 40)])
  const tree = await brakeTree(h)
  assert.ok(tree, 'scope: the brake pane is not drawn')
  const five = paneNodes(tree).find(n => /^Five-hour window/.test(String(n.props.children)))
  const seven = paneNodes(tree).find(n => /^Seven-day window/.test(String(n.props.children)))
  assert.ok(five && seven, 'the window headings do not read Five-hour window and Seven-day window')
  assert.match(String(five.props.children), /^Five-hour window: 89% used/, 'the Five-hour window heading does not read 89% used')
  same(String(seven.props.children), 'Seven-day window: 40% used', 'the Seven-day window heading')
  const lone = await brakeHost()
  await measure(lone, [win('seven_day', 31)])
  same(paneTextsStarting(await brakeTree(lone), 'Seven-day window'), ['Seven-day window: 31% used'], 'a lone window heading')
})

await test('brake pane window heading: a window that has reset shows no percent', async () => {
  const h = await brakeHost()
  await measure(h, [{ kind: 'seven_day', percentUsed: 77, resetsAt: new Date(NOW - 60000).toISOString() }, win('five_hour', 40)])
  const tree = await brakeTree(h)
  assert.ok(tree, 'scope: the brake pane is not drawn')
  assert.ok(paneTextOf(tree, 'That window has reset, so it sets no level.'), 'scope: the reset window does not say it has reset')
  const heading = paneNodes(tree).find(n => /^seven-day window/i.test(String(n.props.children)))
  assert.ok(heading, 'scope: no heading for the seven-day window')
  assert.doesNotMatch(String(heading.props.children), /%/, 'the reset window heading shows its stale percent')
})

await test('brake pane window heading: a tie says (this one sets the level) once, as a single top window does', async () => {
  const control = await brakeHost()
  await measure(control, [win('five_hour', 89), win('seven_day', 40)])
  same(setsCount(await brakeTree(control)), 1, 'control: one window sets the level and says so once')
  const h = await brakeHost()
  await measure(h, [win('five_hour', 89), win('seven_day', 89)])
  same(setsCount(await brakeTree(h)), 1, 'a tie says (this one sets the level) on each window')
})

await test('brake pane ticks: each tick is its number and a percent sign, and the open editor titles its line with the word', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 84)])
  await pressKey(h, 'line-workflows', 'open the workflows line')
  const tree = await brakeTree(h)
  assert.ok(tree, 'scope: the brake pane is not drawn')
  const editor = editorOf(tree)
  assert.ok(editor && kids(editor).some(n => n.name === 'Text' && n.props.children === 'workflows'), 'scope: the open editor does not title its line workflows')
  // All five default ticks. At 84% only the 82 line is crossed, so only its tick is filled.
  const keys = ['line-workflows', 'line-sessions', 'line-winddown', 'line-save', 'line-hardstop']
  same(keys.map(k => tickLabel(tree, k)), ['● 82%', '○ 85%', '○ 88%', '○ 92%', '○ 96%'], 'the tick labels at 84%')
})

await test('brake pane editor: Not saved yet. is absent when a line opens, and shows after a change', async () => {
  const control = await brakeHost()
  await pressKey(control, 'line-workflows', 'control: open the workflows line')
  await pressKey(control, 'plus-workflows', 'control: plus on the workflows line')
  assert.ok(paneTextStarting(await brakeTree(control), 'Not saved yet.'), 'control: a change does not show Not saved yet.')
  const h = await brakeHost()
  await pressKey(h, 'line-workflows', 'open the workflows line')
  same(paneTextsStarting(await brakeTree(h), 'Not saved yet.'), [], 'Not saved yet. is drawn the moment a line opens')
})

await test('brake pane editor: the copy says every session on this machine', async () => {
  const h = await brakeHost()
  await pressKey(h, 'line-workflows', 'open the workflows line')
  await pressKey(h, 'plus-workflows', 'plus on the workflows line')
  same(paneTextsStarting(await brakeTree(h), 'Not saved yet.'), ['Not saved yet. Saved lines reach every session on this machine at its next reading.'], 'the editor copy after a change')
})

await test('brake pane editor: Reset to defaults sits under the editor box, not inside it', async () => {
  const h = await brakeHost({ seed: [[LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 }]] })
  await measure(h, [win('seven_day', 40)]) // a reading loads the saved lines, so Reset to defaults is drawn
  await pressKey(h, 'line-workflows', 'open the workflows line')
  const tree = await brakeTree(h)
  assert.ok(tree, 'scope: the brake pane is not drawn')
  const editor = editorOf(tree)
  const reset = buttons(tree).find(n => n.props.key === 'reset-lines')
  assert.ok(editor && reset, 'scope: the open editor or the Reset to defaults button is not drawn')
  assert.ok(!kids(editor).includes(reset), 'Reset to defaults is inside the editor box')
  assert.ok(kids(tree).indexOf(reset) > kids(tree).indexOf(editor), 'Reset to defaults is not drawn under the editor box')
})

await test('brake pane status: at the last row the Next line says only the typed override lifts it', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 96)])
  const tree = await brakeTree(h)
  assert.ok(tree, 'scope: the brake pane is not drawn')
  same(paneTextsStarting(tree, 'Next: '), ['Next: none. This is the last line, and only your typed override lifts it.'], 'the Next line at the last row')
})

// The brake pane's refusals: a refusal draws the open editor's border in error colour and its note undimmed, and the next success
// clears the border and dims the Saved. note again. A refusal with the editor closed draws its note undimmed.
const editorBorder = tree => { const e = editorOf(tree); return e ? e.props.borderColor : null }
const savedNotes = tree => paneTextsStarting(tree, 'Saved.')

await test('brake pane refusal border: a step that breaks the order draws the error border on the open editor, and a step that keeps the order clears it', async () => {
  const h = await brakeHost()
  await pressKey(h, 'line-winddown', 'open the wind-down line')
  await pressKey(h, 'minus-winddown', 'minus 1, which keeps the order')
  await pressKey(h, 'minus-winddown', 'minus 2, which keeps the order')
  same(editorBorder(await brakeTree(h)), 'suggestion', 'control: the border before a refused move')
  await pressKey(h, 'minus-winddown', 'the move that breaks the order')
  same(editorBorder(await brakeTree(h)), 'error', 'the border after the refused move')
  await pressKey(h, 'plus-winddown', 'a move that keeps the order')
  same(editorBorder(await brakeTree(h)), 'suggestion', 'the border after a move that keeps the order')
})

await test('brake pane refusal border: Save on an unreadable key draws the error border on the open editor; a step that works clears it, and a Save that lands dims its note', async () => {
  const h = await brakeHost()
  await pressKey(h, 'line-workflows', 'open the workflows line')
  await pressKey(h, 'plus-workflows', 'plus on the workflows line')
  h.store.set(LEVELS_KEY, THROWS)
  await pressKey(h, 'save-lines', 'Save lines with the key unreadable')
  same(editorBorder(await brakeTree(h)), 'error', 'the border after Save on an unreadable key')
  h.store.delete(LEVELS_KEY)
  await pressKey(h, 'plus-workflows', 'plus once the key reads again')
  same(editorBorder(await brakeTree(h)), 'suggestion', 'the border after a step that works')
  await pressKey(h, 'save-lines', 'Save lines once the key reads again')
  const tree = await brakeTree(h)
  same(editorBorder(tree), null, 'the editor is still drawn after Save lands')
  const saved = paneTextStarting(tree, 'Saved.')
  assert.ok(saved, 'scope: the Save that landed shows no Saved. note')
  same(!!saved.props.dimColor, true, 'the Saved. note after a Save that landed is not dimmed')
})

await test('brake pane refusal note: a line that will not open on an unreadable key draws its refusal undimmed with no editor, and a line that opens once the key reads clears it', async () => {
  const h = await brakeHost({ seed: [[LEVELS_KEY, THROWS]] })
  await pressKey(h, 'line-workflows', 'open the workflows line on an unreadable key')
  const tree = await brakeTree(h)
  const shown = paneTextStarting(tree, 'Nothing saved. The saved lines could not be read')
  assert.ok(shown, 'scope: the refusal does not show')
  assert.equal(editorOf(tree), undefined, 'a line opened on an unreadable key')
  same(!!shown.props.dimColor, false, 'the refusal note with the editor closed is dimmed')
  h.store.delete(LEVELS_KEY)
  await pressKey(h, 'line-workflows', 'open the workflows line once the key reads')
  const opened = await brakeTree(h)
  assert.ok(editorOf(opened), 'scope: the line does not open once the key reads')
  same(paneTextsStarting(opened, 'Nothing saved.'), [], 'the refusal note stays after a line opens')
})

await test('brake pane refusal note: Reset to defaults on an unreadable key draws its refusal undimmed with the editor closed', async () => {
  const closed = await brakeHost({ seed: [[LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 }]] })
  await measure(closed, [win('seven_day', 40)]) // a reading loads the saved lines, so Reset to defaults is drawn
  closed.store.set(LEVELS_KEY, THROWS)
  await pressKey(closed, 'reset-lines', 'Reset to defaults with the key unreadable, editor closed')
  const note = paneTextStarting(await brakeTree(closed), 'Nothing saved. The saved lines could not be read')
  assert.ok(note, 'scope: the closed Reset refusal does not show')
  same(!!note.props.dimColor, false, 'the closed Reset refusal is dimmed')
})

await test('brake pane refusal border: Reset to defaults on an unreadable key draws the error border with the editor open, and a step that works clears it', async () => {
  const h = await brakeHost({ seed: [[LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 }]] })
  await measure(h, [win('seven_day', 40)]) // a reading loads the saved lines, so Reset to defaults is drawn
  await pressKey(h, 'line-workflows', 'open the workflows line')
  h.store.set(LEVELS_KEY, THROWS)
  await pressKey(h, 'reset-lines', 'Reset to defaults with the key unreadable, editor open')
  same(editorBorder(await brakeTree(h)), 'error', 'the border after Reset on an unreadable key with the editor open')
  h.store.set(LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 })
  await pressKey(h, 'plus-workflows', 'a step that works with the editor open')
  same(editorBorder(await brakeTree(h)), 'suggestion', 'the border after a step that works')
  await pressKey(h, 'reset-lines', 'Reset to defaults once the key reads')
  const saved = paneTextStarting(await brakeTree(h), 'Saved.')
  assert.ok(saved, 'scope: Reset to defaults did not show its Saved. note')
  same(!!saved.props.dimColor, true, 'the Saved. note after Reset to defaults is not dimmed')
})

await test('brake pane refusal: a Save whose store write throws draws the error border on the open editor; a Save that lands after it dims its note', async () => {
  const h = await brakeHost()
  await pressKey(h, 'line-workflows', 'open the workflows line')
  await pressKey(h, 'plus-workflows', 'plus on the workflows line')
  h.setFails = true
  await pressKey(h, 'save-lines', 'Save lines whose write throws')
  same(editorBorder(await brakeTree(h)), 'error', 'the border after a Save whose write throws')
  h.setFails = false
  await pressKey(h, 'plus-workflows', 'plus once the write works again')
  same(editorBorder(await brakeTree(h)), 'suggestion', 'the border after a step that works')
  await pressKey(h, 'save-lines', 'Save lines once the write lands')
  const saved = paneTextStarting(await brakeTree(h), 'Saved.')
  assert.ok(saved, 'scope: the Save that landed shows no Saved. note')
  same(!!saved.props.dimColor, true, 'the Saved. note after a Save that landed is not dimmed')
})

await test('brake pane lines: a stale Save press leaves the Saved. note as it was', async () => {
  const h = await brakeHost()
  await pressKey(h, 'line-workflows', 'open the workflows line')
  await pressKey(h, 'plus-workflows', 'plus on the workflows line')
  const staleSave = buttons(await brakeTree(h)).find(n => n.props.key === 'save-lines')
  assert.ok(staleSave, 'scope: the open editor has no Save lines button')
  await pressKey(h, 'save-lines', 'Save lines')
  const saved = savedNotes(await brakeTree(h))
  same(saved.length, 1, 'scope: the Save did not show its Saved. note')
  await staleSave.props.onPress()
  await settle()
  same(savedNotes(await brakeTree(h)), saved, 'a stale Save press changed the Saved. note')
})

await test('brake pane lines: a stale Reset to defaults press leaves the Saved. note as it was', async () => {
  const r = await brakeHost({ seed: [[LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 }]] })
  await measure(r, [win('seven_day', 40)]) // a reading loads the saved lines, so Reset to defaults is drawn
  const staleReset = buttons(await brakeTree(r)).find(n => n.props.key === 'reset-lines')
  assert.ok(staleReset, 'scope: the saved lines draw no Reset to defaults button')
  await pressKey(r, 'reset-lines', 'Reset to defaults')
  const reset = savedNotes(await brakeTree(r))
  same(reset.length, 1, 'scope: Reset to defaults did not show its Saved. note')
  await staleReset.props.onPress()
  await settle()
  same(savedNotes(await brakeTree(r)), reset, 'a stale Reset press changed the Saved. note')
})

await test('brake pane lines: a stale minus, plus or Cancel press with no draft open keeps the last note', async () => {
  const changed = [] // every press is run, so one failure names each press that changed the note
  for (const key of ['minus-workflows', 'plus-workflows', 'cancel-lines']) {
    const h = await brakeHost()
    await pressKey(h, 'line-workflows', 'open the workflows line')
    await pressKey(h, 'plus-workflows', 'plus on the workflows line')
    const stale = buttons(await brakeTree(h)).find(n => n.props.key === key)
    assert.ok(stale, `scope: the open editor has no ${key} button`)
    await pressKey(h, 'save-lines', 'Save lines')
    const saved = savedNotes(await brakeTree(h))
    same(saved.length, 1, `scope: the Save did not show its Saved. note (before ${key})`)
    await stale.props.onPress()
    await settle()
    if (JSON.stringify(savedNotes(await brakeTree(h))) !== JSON.stringify(saved)) changed.push(key)
  }
  same(changed, [], 'stale presses that changed the Saved. note')
})

await test('brake pane lines: the Save note says the lines reach every session on this machine, as the editor copy does', async () => {
  const h = await brakeHost()
  await pressKey(h, 'line-workflows', 'open the workflows line')
  await pressKey(h, 'plus-workflows', 'plus on the workflows line')
  await pressKey(h, 'save-lines', 'Save lines')
  const saved = paneTextStarting(await brakeTree(h), 'Saved.')
  assert.ok(saved, 'scope: the Save did not show its Saved. note')
  assert.match(String(saved.props.children), /every session on this machine at its next reading/, 'the Save note does not say the lines reach every session on this machine')
})

await test('brake pane refusal outside the editor: an unreadable key when a line opens, and a failed Reset to defaults, draw the note in the error colour', async () => {
  const open = await brakeHost({ seed: [[LEVELS_KEY, THROWS]] })
  await pressKey(open, 'line-workflows', 'open the workflows line on an unreadable key')
  const opened = paneTextStarting(await brakeTree(open), 'Nothing saved.')
  assert.ok(opened, 'scope: the refusal does not show')
  same(opened.props.color, 'error', 'the refusal when a line opens is not in the error colour')

  const reset = await brakeHost({ seed: [[LEVELS_KEY, { levels: [81, 84, 88, 92, 96], at: 1 }]] })
  await measure(reset, [win('seven_day', 40)]) // a reading loads the saved lines, so Reset to defaults is drawn
  reset.store.set(LEVELS_KEY, THROWS)
  await pressKey(reset, 'reset-lines', 'Reset to defaults with the key unreadable, editor closed')
  const failed = paneTextStarting(await brakeTree(reset), 'Nothing saved.')
  assert.ok(failed, 'scope: the Reset refusal does not show')
  same(failed.props.color, 'error', 'the failed Reset to defaults is not in the error colour')
})

await test('brake pane status: the line A line keeps every line under it in force. is not dimmed', async () => {
  const h = await brakeHost()
  await measure(h, [win('seven_day', 89)]) // two lines crossed: the line under the top one is kept in force by it
  const keep = paneTextOf(await brakeTree(h), 'A line keeps every line under it in force.')
  assert.ok(keep, 'scope: no A line keeps line at 89%')
  same(!!keep.props.dimColor, false, 'the A line keeps line is dimmed')
})

// ---- /intercom: one typed message to every local session, now or at a time (route A: the shared store, local sessions only).
// The names here are the builder's contract. The tests read these keys, record shapes and texts, and no other name.
//   hooks/lib.mjs parseIntercom(args, now, offsetMin) -> { ok: true, due, action, text } | { ok: false, why }.
//     offsetMin is the local clock's offset from UTC in minutes (the host passes -new Date(now).getTimezoneOffset()).
//     `at 7am`, `at 7:30pm` or `at 19:30` is the next such local time: tomorrow when today's has passed.
//     `in 30m` or `in 2h` is now plus that length. No time is due now. Only the leading words are read.
//     `wind down` straight after the time sets action 'wind down'; otherwise action 'message'.
//   hooks/lib.mjs intercomPreview(draft, names, offsetMin): the rows /intercom <text> prints. Rows of 60 characters or fewer.
//   The prompt a session gets is the typed text alone, submitted as { text, asUser: true }: no sender line and no time line,
//     late or not. A wind-down message adds the /safe-stop text in the same prompt.
//     The message is the typed text alone, with no tag or wrapper (decision intercom).
//   hooks/lib.mjs intercomState(msg, ack, now): 'queued', 'refused', 'waiting' (not yet due) or 'not reached' (due, no final ack).
//   Store keys, in hooks/register.mjs:
//     intercom-draft:<senderId>  { v, at, due, action, text }        /intercom <text> writes it; confirm or cancel deletes it.
//     intercom:<msgId>           { v, from, fromName, at, due, action, text, recipients: [ids] }   confirm writes it.
//     ack:<msgId>:<id>           { state: 'sending' | 'queued' | 'refused', at }   'sending' is written before the submit.
//   Recipients: the fresh sess: entries at confirm, minus the sender. A listed session takes the message under its current id,
//     so a /clear keeps it. A session not listed also gets it when its mod loaded at or before the due time; one that loaded
//     after the due time gets nothing. The sender never gets its own message. A cleared id's ack blocks the load-time fallback.
//   The beat (tick, after resume): one store.keys, one get per intercom key. For each due message a session is listed for,
//     with no ack yet: write ack sending, submit once, then write ack queued or refused. A wind-down message puts the
//     lib safeStopMessage text in that same one prompt. A session at or over the wind-down line, or with a stop mark, waits.
//   Sweep: an intercom:<msgId> goes at session start and at each board read only when a day has passed since its later of sent
//     and due time, and every listed session has acked it or has no session entry left. Its acks go with it. A day alone drops nothing.
//   Cannot promise: a closed app, a sleeping computer, a cloud session or another machine gets the message at its next beat
//     on this machine, not at the due time.

const ALT = 'ffffffff-1111-2222-3333-444444444444'
const icHost = (opts = {}) => brakeHost({ python: pyOk(), env: { HOME: '/home/u' }, hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '1' }, repoRoot: '/home/u/repo-a', ...opts })
// chain, not fire: with no intercom handler the reply is '' and the assert on the text fails, rather than the call throwing.
const icCmd = (h, args, origin) => chain(h, 'command.run', { command: 'intercom', args, ...(origin ? { origin } : {}) }, async () => ({ text: '' }))
const icDraft = (h, id = ID) => h.store.get('intercom-draft:' + id)
const icMsgIds = store => [...store.keys()].filter(k => k.startsWith('intercom:') || k.startsWith('intercomf:'))
const msgOf = store => { const ks = icMsgIds(store); return ks.length === 1 ? store.get(ks[0]) : undefined }
// A filtered message and its acks live under intercomf: and ackf:, keys a 0.1.25 sweep never scans.
const icfKeys = store => [...store.keys()].filter(k => k.startsWith('intercomf:'))
const ackfKeys = store => [...store.keys()].filter(k => k.startsWith('ackf:'))
const ackOf = (store, id) => { const k = [...store.keys()].find(x => /^ackf?:/.test(x) && x.endsWith(':' + id)); return k ? store.get(k) : undefined }
const ackStates = store => [...store.keys()].filter(k => /^ackf?:/.test(k)).map(k => store.get(k).state)
const icSent = h => h.submitted.filter(t => !t.startsWith(lib.safeStopMessage(PROMPT, HANDOFF).slice(0, 20))) // all but the mod's own safe stop
const KINDS = ['plugin', 'peer', 'coordinator', 'scheduled-trigger', 'auto-continuation']
// A confirmed message in the contract's shape. The delivery tests start here, so each one fails on delivery, not on confirm.
const msgRow = (over = {}) => ({ v: 1, from: ID, fromName: 'repo-a', at: NOW, due: NOW, action: 'message', text: 'wifi cuts off soon', recipients: [OTHER], ...over })
// The recipient (OTHER, in repo-b) and the sender share one store.
async function icSeed(row = {}, rcpt = {}) {
  const store = new Map([[(row.v === 2 ? 'intercomf:' : 'intercom:') + 'm1', msgRow(row)]])
  const r = await icHost({ sid: OTHER, repoRoot: '/home/u/repo-b', store, ...rcpt })
  const s = await icHost({ store })
  return { s, r, store }
}
// Counts the store reads and writes a host makes from now on. A wrap, so the fixture keeps one home.
function countStore(h) {
  const n = { keys: 0, gets: new Map(), sets: new Map() }
  const { keys, get, set } = h.$.store
  h.$.store.keys = async () => { n.keys++; return keys() }
  h.$.store.get = async k => { n.gets.set(k, (n.gets.get(k) ?? 0) + 1); return get(k) }
  h.$.store.set = async (k, v) => { n.sets.set(k, (n.sets.get(k) ?? 0) + 1); return set(k, v) }
  const env = h.$.env.get, hookEnv = h.$.process.hookEnv
  n.env = 0
  n.hookEnv = 0
  h.$.env.get = async k => { n.env++; return env(k) }
  h.$.process.hookEnv = async () => { n.hookEnv++; return hookEnv() }
  return n
}
const rowsOver = text => text.split('\n').filter(l => Array.from(l).length > 60)
// Clock text reads the process time zone. A test that asserts clock text pins it here and puts it back after.
async function withTz(tz, fn) {
  const was = process.env.TZ
  process.env.TZ = tz
  try { return await fn() } finally { if (was === undefined) delete process.env.TZ; else process.env.TZ = was }
}
const checkRow = () => `Each open session checks every ${lib.HEARTBEAT_MS / 1000} s.`

// ---- /intercom groups and filters (the follow-up). The names here are the builder's contract, as the contract above is.
//   Store field `act` on sess:<id>: a number, the time of the session's last turn start or turn end. The tracker writes it at
//     those two events only; a beat that rewrites the entry keeps it. buildEntry keeps it as a number capped to 0..8.64e15 (num),
//     and leaves it out when none is given. readEntry gives it back as a number, or null when the entry has none (an older mod).
//   Store field `filter` on intercom-draft:<id> and on intercom:<msgId>: the typed filter token, or '' when the text has no `to`.
//   parseIntercom(args, now, offsetMin) also returns `filter` (the token, or ''). A refusal stays { ok: false, why }.
//   Refusals: an unknown word names the word and lists the filter words (working, waiting, repo:<name>, active:<N>m,
//     active:<N>h, skip:<4 hex digits>). A filter that matches no session says No session matches. Both start with Nothing was saved.
//   No new export. Output anchors the cases below read, which the builder prints:
//     a header row `<repo> (<count>)`, one per repo, repos in name order;
//     a session row holds the 4-character short id, the branch, the state word, and `active 5m ago` or `active unknown`;
//       within a repo the rows run most recent activity first;
//     `Repo: `, `State: `, `Active within: ` and `Skip: ` rows on a filtered preview, one per kind;
//     `<N> open sessions do not match.` (or `1 open session does not match.`), N the sessions the filter drops;
//     `1 of them has no activity time.` when an active: filter meets rows with no act (those rows are never matched).
//   In the list, a session row also ends `: <message state>` (queued, refused, may be queued, waiting, not reached).
//   The re-pointed cases (extended) find a session's row by its short id, not by its repo name.
// The four sessions the filter and activity cases read. A short id is the first four characters of the session id.
const FSESS = () => new Map([
  ['sess:' + OTHER, raw({ repo: 'repo-b', branch: 'main', state: 'working', act: NOW - 600_000 })], // bbbb: repo-b, working, 10 min
  ['sess:' + ALT, raw({ repo: 'repo-b', branch: 'feat/x', state: 'waiting', act: NOW - 300_000 })], // ffff: repo-b, waiting, 5 min
  ['sess:' + THIRD, raw({ repo: 'repo-c', branch: 'main', state: 'waiting', act: NOW - 300_000 })], // eeee: repo-c, waiting, 5 min
  ['sess:' + NOMOD, raw({ repo: 'repo-d', branch: 'main', state: 'working' })], // cccc: repo-d, working, no activity time
])
const s4 = id => id.slice(0, 4)
const SHORT_IDS = [OTHER, ALT, THIRD, NOMOD]
const headersOf = text => text.split('\n').map(l => /^\s*(\S+) \((\d+)\)\s*$/.exec(l)).filter(Boolean).map(m => [m[1], Number(m[2])])
const sessionLines = text => text.split('\n').filter(l => !/^(Filter|Repo: |State: |Active within: |Skip: )/.test(l))
const matchedIds = text => SHORT_IDS.filter(id => sessionLines(text).some(l => l.includes(s4(id)))).map(s4).sort()
const rowOf = (text, id) => sessionLines(text).find(l => l.includes(s4(id))) ?? ''
const filterPreview = async (filter, store = FSESS()) => (await icCmd(await icHost({ store }), `to ${filter} wifi cuts off soon`)).text
const LONG_REPO = 'repository-' + 'x'.repeat(29) // 40 characters, the most an entry keeps
const LONG_BRANCH = 'feature/' + 'branch-'.repeat(8).slice(0, 52) // 60 characters, the most an entry keeps

await test('intercom parse: each filter form is the token after to, and the text starts at the next word', () => {
  for (const [args, filter, text] of [
    ['to repo:a wifi cuts off', 'repo:a', 'wifi cuts off'],
    ['to repo:a,repo:b wifi cuts off', 'repo:a,repo:b', 'wifi cuts off'],
    ['to waiting wifi cuts off', 'waiting', 'wifi cuts off'],
    ['to working wifi cuts off', 'working', 'wifi cuts off'],
    ['to active:30m wifi cuts off', 'active:30m', 'wifi cuts off'],
    ['to active:2h wifi cuts off', 'active:2h', 'wifi cuts off'],
    ['to skip:a3f1 wifi cuts off', 'skip:a3f1', 'wifi cuts off'],
    ['to repo:a,waiting,active:30m,skip:a3f1 wifi cuts off', 'repo:a,waiting,active:30m,skip:a3f1', 'wifi cuts off'],
    ['wifi cuts off', '', 'wifi cuts off'],
  ]) {
    const r = lib.parseIntercom(args, NOW, 0)
    assert.ok(r && r.ok, `${args}: not parsed: ${JSON.stringify(r)}`)
    same([r.filter, r.text, r.due], [filter, text, NOW], `${args}: filter, text, due`)
  }
})

await test('intercom parse: a time, to and wind down come in that order, and the text follows them', () => {
  for (const [args, offsetMin, ahead, filter, action] of [
    ['at 7am to repo:a wind down wifi cuts off', -360, 5 * 3_600_000, 'repo:a', 'wind down'],
    ['in 30m to waiting wind down wifi cuts off', 0, 1_800_000, 'waiting', 'wind down'],
    ['in 30m to waiting wifi cuts off', 0, 1_800_000, 'waiting', 'message'],
  ]) {
    const r = lib.parseIntercom(args, NOW, offsetMin)
    assert.ok(r && r.ok, `${args}: not parsed: ${JSON.stringify(r)}`)
    same([r.due - NOW, r.filter, r.action, r.text], [ahead, filter, action, 'wifi cuts off'], `${args}: due, filter, action, text`)
  }
})

await test('intercom parse: an unknown filter word is refused, and the refusal names the word and lists the filter words', () => {
  const r = lib.parseIntercom('to bogus wifi cuts off', NOW, 0)
  assert.ok(r && r.ok === false, `an unknown filter word was not refused: ${JSON.stringify(r)}`)
  const why = (r.why ?? []).join('\n')
  assert.ok(why.includes('bogus'), `the refusal does not name bogus: ${why}`)
  for (const word of ['working', 'waiting', 'repo:', 'active:', 'skip:']) assert.ok(why.includes(word), `the refusal does not list ${word}: ${why}`)
  assert.ok(r.why.includes('skip:<4 hex digits>'), `the refusal does not name the skip form: ${why}`)
  const to = r.why.indexOf('A message cannot start with the word to.')
  assert.ok(to > 0 && r.why[to - 1] === '', `no blank row above A message cannot start with the word to.: ${why}`)
})

await test('intercom parse: to with no token is refused', () => {
  for (const args of ['to', 'in 30m to']) {
    const r = lib.parseIntercom(args, NOW, 0)
    assert.ok(r && r.ok === false, `${JSON.stringify(args)}: a to with no token was not refused: ${JSON.stringify(r)}`)
  }
  assert.ok(lib.parseIntercom('to', NOW, 0).why.includes('Add a filter after to.'), 'the to-alone refusal lacks Add a filter after to.')
})

await test('intercom parse: a filter-looking word after the token is text, and to in the middle of the text is text with no filter', () => {
  const after = lib.parseIntercom('to repo:a waiting for wifi', NOW, 0)
  assert.ok(after && after.ok, `not parsed: ${JSON.stringify(after)}`)
  same([after.filter, after.text], ['repo:a', 'waiting for wifi'], 'the token, then the text that starts with waiting')
  const mid = lib.parseIntercom('wifi cuts off to waiting', NOW, 0)
  assert.ok(mid && mid.ok, `not parsed: ${JSON.stringify(mid)}`)
  same([mid.filter, mid.text], ['', 'wifi cuts off to waiting'], 'to in the middle of the text')
})

await test('intercom activity: a turn start and a turn end each write the session\'s act time, and a beat between them keeps it', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.now = NOW + 60_000
  await fire(h, 'turn.start', { text: '', turnId: 't1' })
  await settle()
  same(h.store.get('sess:' + ID)?.act, NOW + 60_000, 'act after the turn start')
  h.now = NOW + 120_000
  await fire(h, 'turn.complete', { durationMs: 1000, isAborted: false, turnId: 't1' })
  same(h.store.get('sess:' + ID)?.act, NOW + 120_000, 'act after the turn end')
  h.now = NOW + 180_000
  await tickBeat(h)
  same(h.store.get('sess:' + ID)?.act, NOW + 120_000, 'act after a beat')
})

await test('intercom activity: buildEntry keeps act as a number, caps it at 8.64e15, and leaves it out when none is given', () => {
  same(lib.buildEntry({ working: false, act: NOW - 600_000, now: NOW }).act, NOW - 600_000, 'act kept')
  same(lib.buildEntry({ working: false, act: 9e15, now: NOW }).act, 8.64e15, 'act capped')
  assert.ok(!('act' in lib.buildEntry({ working: false, now: NOW })), 'an entry with no act time has an act key')
})

await test('intercom activity: readEntry gives act back as a number, and null when the entry has none or a bad one', () => {
  same(lib.readEntry(raw({ act: NOW - 600_000 })).act, NOW - 600_000, 'act of an entry with one')
  same(lib.readEntry(raw()).act, null, 'act of an older entry with none')
  same(lib.readEntry(raw({ act: 'soon' })).act, null, 'act of an entry with a bad one')
})

await test('intercom draft: the draft keeps the typed filter, and a draft with no to keeps an empty one', async () => {
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'to repo:repo-b,waiting wifi cuts off soon')
  same(icDraft(h)?.filter, 'repo:repo-b,waiting', 'filter on the draft')
  same(icDraft(h)?.text, 'wifi cuts off soon', 'text on the draft')
  const plain = await icHost({ store: FSESS() })
  await icCmd(plain, 'wifi cuts off soon')
  same(icDraft(plain)?.filter, '', 'filter on a draft with no to')
})

await test('intercom refusals: a filter that matches no session says No session matches, and writes no draft', async () => {
  const h = await icHost({ store: FSESS() })
  const r = await icCmd(h, 'to repo:nope wifi cuts off soon')
  assert.match(r.text, /No session matches/, `no No session matches row: ${JSON.stringify(r.text)}`)
  assert.ok(r.text.split('\n').includes('Repo: nope'), `no Repo row on the zero match: ${JSON.stringify(r.text)}`)
  same(icDraft(h), undefined, 'a draft for a filter that matches no session')
  const act = await icCmd(await icHost({ store: FSESS() }), 'to active:1m wifi cuts off soon')
  assert.ok(act.text.split('\n').includes('1 of them has no activity time.'), `no no-activity count on the zero match: ${JSON.stringify(act.text)}`)
})

await test('intercom preview: the sessions group under a header row per repo with its count, repos in name order', async () => {
  const text = (await icCmd(await icHost({ store: FSESS() }), 'wifi cuts off soon')).text
  same(headersOf(text), [['repo-b', 2], ['repo-c', 1], ['repo-d', 1]], 'header rows')
})

await test('intercom preview: each session row holds its short id, branch, state and activity, and a session with no activity time reads active unknown', async () => {
  const text = (await icCmd(await icHost({ store: FSESS() }), 'wifi cuts off soon')).text
  for (const [id, row] of [[OTHER, 'bbbb working active 10m ago main'], [ALT, 'ffff waiting active 5m ago feat/x'], [THIRD, 'eeee waiting active 5m ago main'], [NOMOD, 'cccc working active unknown main']]) {
    same(rowOf(text, id).trim(), row, `the ${s4(id)} row`)
  }
  same(rowOf(text, OTHER).indexOf('working'), rowOf(text, ALT).indexOf('waiting'), 'the state column does not line up')
})

await test('intercom preview: within a repo the rows run most recent activity first', async () => {
  const lines = sessionLines((await icCmd(await icHost({ store: FSESS() }), 'wifi cuts off soon')).text)
  const at = id => lines.findIndex(l => l.includes(s4(id)))
  assert.ok(at(ALT) >= 0 && at(OTHER) >= 0, `a repo-b row is missing: ${JSON.stringify(lines)}`)
  assert.ok(at(ALT) < at(OTHER), `ffff (5 min) is not above bbbb (10 min): ${JSON.stringify(lines)}`)
})

await test('intercom preview: a long repo name or branch keeps each row at 60 characters or fewer, with its state and activity', async () => {
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: LONG_REPO, branch: LONG_BRANCH, state: 'working', act: NOW - 600_000 })],
    ['sess:' + ALT, raw({ repo: 'repo-b', branch: LONG_BRANCH, state: 'waiting', act: NOW - 300_000 })],
  ])
  const text = (await icCmd(await icHost({ store }), 'wifi cuts off soon')).text
  same(rowsOver(text), [], 'rows over 60 characters')
  assert.match(rowOf(text, OTHER), /working/, `no state on the long-name row: ${JSON.stringify(rowOf(text, OTHER))}`)
  assert.match(rowOf(text, OTHER), /active 10m ago/, `no activity on the long-name row: ${JSON.stringify(rowOf(text, OTHER))}`)
  assert.match(rowOf(text, ALT), /active 5m ago/, `no activity on the long-branch row: ${JSON.stringify(rowOf(text, ALT))}`)
  assert.ok(rowOf(text, ALT).endsWith('…'), `the long branch is not cut with … at the end of its row: ${JSON.stringify(rowOf(text, ALT))}`)
})

await test('intercom preview: a filtered preview names the filter in words', async () => {
  const lines = (await filterPreview('repo:repo-b,waiting')).split('\n')
  for (const row of ['Repo: repo-b', 'State: waiting']) assert.ok(lines.includes(row), `no row ${JSON.stringify(row)}: ${JSON.stringify(lines)}`)
})

await test('intercom preview: a filtered preview counts the sessions the filter does not match', async () => {
  const lines = (await filterPreview('repo:repo-b')).split('\n')
  assert.ok(lines.includes('2 open sessions do not match.'), `sessions not matched by repo:repo-b (eeee and cccc): ${JSON.stringify(lines)}`)
})

await test('intercom preview: each filter keeps the sessions it names, and kinds together keep only those that match both', async () => {
  for (const [filter, ids] of [
    ['repo:repo-b', [OTHER, ALT]],
    ['repo:repo-b,repo:repo-c', [OTHER, ALT, THIRD]],
    ['waiting', [ALT, THIRD]],
    ['working', [OTHER, NOMOD]],
    ['active:7m', [ALT, THIRD]],
    ['active:1h', [OTHER, ALT, THIRD]],
    ['skip:bbbb', [ALT, THIRD, NOMOD]],
    ['repo:repo-b,waiting', [ALT]],
    ['repo:repo-b,skip:ffff', [OTHER]],
  ]) {
    same(matchedIds(await filterPreview(filter)), ids.map(s4).sort(), `the sessions kept by ${filter}`)
  }
})

await test('intercom preview: an activity filter counts the sessions with no activity time, and a filter with no activity word counts none', async () => {
  const text = await filterPreview('active:1h')
  assert.ok(text.split('\n').includes('1 of them has no activity time.'), `no row counting 1 session with no activity time: ${JSON.stringify(text)}`)
  assert.doesNotMatch(await filterPreview('waiting'), /no activity time/, 'control: a filter with no activity word counts rows with no activity time')
})

await test('intercom confirm: the frozen recipients are the sessions the filter matched', async () => {
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'to repo:repo-b wifi cuts off soon')
  await icCmd(h, 'confirm')
  const m = msgOf(h.store)
  assert.ok(m, `no message written by confirm: ${JSON.stringify(icMsgIds(h.store))}`)
  same([...m.recipients].sort(), [ALT, OTHER].sort(), 'frozen recipients')
})

await test('intercom confirm: the message record keeps the typed filter, and an empty one with no to', async () => {
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'to repo:repo-b wifi cuts off soon')
  await icCmd(h, 'confirm')
  same(msgOf(h.store)?.filter, 'repo:repo-b', 'filter on the message')
  const plain = await icHost({ store: FSESS() })
  await icCmd(plain, 'wifi cuts off soon')
  await icCmd(plain, 'confirm')
  same(msgOf(plain.store)?.filter, '', 'filter on a message with no to')
})

await test('intercom eligibility: a filtered message does not reach a session loaded before its due time that the filter did not list; an unfiltered one does', async () => {
  for (const [filter, want] of [['', 1], ['repo:repo-b', 0]]) {
    const store = new Map([['intercom:m1', msgRow({ filter })]])
    const early = await icHost({ sid: THIRD, repoRoot: '/home/u/repo-c', store, now: NOW - 300_000 })
    early.now = NOW
    await tickBeat(early)
    same(icSent(early).length, want, `filter "${filter}": prompts to a session loaded before the due time and not listed`)
  }
})

await test('intercom list: a message\'s sessions group under a header row per repo with its count', async () => {
  const store = FSESS()
  store.set('intercom:m1', msgRow({ recipients: [OTHER, ALT, THIRD, NOMOD], at: NOW - 60_000, due: NOW - 60_000 }))
  const text = (await icCmd(await icHost({ store }), '')).text
  same(headersOf(text), [['repo-b', 2], ['repo-c', 1], ['repo-d', 1]], 'header rows of the list')
})

await test('intercom parse: at 7am and at 19:30 are the next such local time, and at 7am after that time rolls to tomorrow', () => {
  const parse = lib.parseIntercom ?? (() => null)
  // NOW is 08:00 UTC: 02:00 at UTC-6, so 07:00 is 5 h on; at UTC+0, 07:00 has passed, so it is tomorrow.
  for (const [args, offsetMin, ahead, form] of [
    ['at 7am wifi cuts off', -360, 5 * 3_600_000, 'at 7am at UTC-6'],
    ['at 19:30 wifi cuts off', -360, 17.5 * 3_600_000, 'at 19:30 at UTC-6'],
    ['at 7am wifi cuts off', 0, 23 * 3_600_000, 'at 7am at UTC+0, after 07:00'],
  ]) {
    const r = parse(args, NOW, offsetMin)
    assert.ok(r && r.ok, `${form}: not parsed: ${JSON.stringify(r)}`)
    same(r.due, NOW + ahead, `${form}: due`)
  }
})

await test('intercom parse: in 30m is due 30 minutes from now', async () => {
  const h = await icHost()
  await icCmd(h, 'in 30m wifi cuts off')
  same(icDraft(h)?.due, NOW + 1_800_000, 'due of in 30m')
})

await test('intercom parse: text with no time is due now, and the whole text is kept', async () => {
  const h = await icHost()
  await icCmd(h, 'wifi cuts off')
  same(icDraft(h)?.due, NOW, 'due with no time')
  same(icDraft(h)?.text, 'wifi cuts off', 'text with no time')
})

await test('intercom parse: wind down straight after the time is the action word, and the rest is the message', async () => {
  const h = await icHost()
  await icCmd(h, 'in 30m wind down wifi cuts off')
  const d = icDraft(h)
  assert.ok(d, 'no draft written for in 30m wind down')
  same([d.action, d.text, d.due], ['wind down', 'wifi cuts off', NOW + 1_800_000], 'action, text, due')
})

await test('intercom parse: wind down later in the text is text, and the action stays message', async () => {
  const h = await icHost()
  await icCmd(h, 'in 30m wifi cuts off, then wind down')
  const d = icDraft(h)
  assert.ok(d, 'no draft written for wind down later in the text')
  same([d.action, d.text], ['message', 'wifi cuts off, then wind down'], 'action and text')
})

await test('intercom parse: a time word mid-sentence is text, not a due time', async () => {
  const control = await icHost()
  await icCmd(control, 'in 30m wifi cuts off')
  assert.ok(icDraft(control), 'control: the in 30m draft was not written')
  const h = await icHost()
  await icCmd(h, 'wifi cuts at 7 and in 30m')
  const d = icDraft(h)
  assert.ok(d, 'no draft for text with at 7 and in 30m mid-sentence')
  same([d.due, d.text], [NOW, 'wifi cuts at 7 and in 30m'], 'due and text')
})

await test('intercom parse: a bad time gets Time not understood and the forms to use, one per row, and writes no intercom or ack key', async () => {
  const control = await icHost()
  await icCmd(control, 'in 30m wifi cuts off')
  assert.ok(icDraft(control), 'control: a good time did not write a draft')
  const h = await icHost()
  const before = keysNow(h)
  const r = await icCmd(h, 'at 25:00 wifi cuts off')
  const rows = r.text.split('\n')
  const at = rows.indexOf('Time not understood.')
  assert.ok(at >= 0, `no Time not understood. row for a bad time: ${JSON.stringify(r.text)}`)
  same(rows.slice(at, at + 6), ['Time not understood.', '', 'Use one of:', '/intercom at 7am <text>', '/intercom at 19:30 <text>', '/intercom in 30m <text>'], 'the bad-time block')
  same(added(h, before).filter(k => k.startsWith('intercom') || /^ackf?:/.test(k)), [], 'keys written for a bad time')
})

await test('intercom draft: /intercom <text> writes only the draft, and sends nothing', async () => {
  const h = await icHost()
  const before = keysNow(h)
  await icCmd(h, 'wifi cuts off soon')
  assert.ok(icDraft(h), 'no draft written')
  same(added(h, before), ['intercom-draft:' + ID], 'keys written by a draft')
  same(icSent(h), [], 'prompts sent by a draft')
})

await test('intercom preview: the recipients are the live sessions, not the sender and not a stale one', async () => {
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })],
    ['sess:' + THIRD, raw({ repo: 'repo-c', at: NOW })],
    ['sess:' + NOMOD, raw({ repo: 'repo-old', at: NOW - 180_000 })],
  ])
  const h = await icHost({ store })
  const r = await icCmd(h, 'wifi cuts off soon')
  assert.match(r.text, /repo-b/, `a live session is not named in the preview: ${JSON.stringify(r.text)}`)
  assert.match(r.text, /repo-c/, 'a live session is not named in the preview')
  assert.doesNotMatch(r.text, /repo-old/, 'a stale session is named in the preview')
})

await test('intercom preview: says the list is the sessions open now; a due time ahead adds the open-at-due-time row, a message due now does not', async () => {
  const h = await icHost({ store: new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })]]) })
  const now = await icCmd(h, 'wifi cuts off soon')
  assert.match(now.text, /open now/i, `the preview does not say the list is the sessions open now: ${JSON.stringify(now.text)}`)
  assert.doesNotMatch(now.text, /open at the due time/i, `a message due now says sessions open at the due time also get it: ${JSON.stringify(now.text)}`)
  const later = await icCmd(h, 'in 30m wifi cuts off soon')
  const rows = later.text.split('\n')
  const at = rows.indexOf('Sessions open at the due time will get it too.')
  assert.ok(at > 0 && rows[at - 1] === '', `no blank line, then Sessions open at the due time will get it too.: ${JSON.stringify(later.text)}`)
  const alone = (await icCmd(await icHost(), 'in 30m wifi cuts off soon')).text.split('\n')
  const none = alone.indexOf('Sessions open at the due time will get it.')
  assert.ok(none > 0 && alone[none - 1] === '', `no session listed, but no blank line, then Sessions open at the due time will get it.: ${JSON.stringify(alone)}`)
})

// The message is the typed text alone, with no tag or wrapper (decision intercom).
await test('intercom preview: shows the prompt as the bare text and Due now. for a message due now, and has /intercom confirm on its own line', async () => {
  const h = await icHost()
  const r = await icCmd(h, 'wifi cuts off soon')
  assert.doesNotMatch(r.text, /Message from/, `the preview still wraps the text in a sender line: ${JSON.stringify(r.text)}`)
  assert.ok(r.text.split('\n').some(l => l.trim() === 'wifi cuts off soon'), `the text is not on a row of its own: ${JSON.stringify(r.text)}`)
  assert.ok(r.text.split('\n').includes('Due now.'), `no Due now. row for a message due now: ${JSON.stringify(r.text)}`)
  assert.ok(r.text.split('\n').includes('/intercom confirm'), 'no line that is /intercom confirm alone')
})

await test('intercom origin: a plugin, peer, coordinator, schedule or continuation draft writes nothing; the person\'s draft does', async () => {
  const control = await icHost()
  await icCmd(control, 'wifi cuts off soon')
  assert.ok(icDraft(control), 'control: the person\'s draft was not written')
  // A filtered draft from another origin writes nothing either. The store holds a session the filter matches, so a gate
  // that let the draft through would write it. Checked first: it is the claim this pin adds.
  const filtered = await icHost({ store: FSESS() })
  await icCmd(filtered, 'to repo:repo-b wifi cuts off soon')
  assert.ok(icDraft(filtered), 'control: the person\'s filtered draft was not written')
  for (const kind of KINDS) {
    const h = await icHost({ store: FSESS() })
    await icCmd(h, 'to repo:repo-b wifi cuts off soon', { kind, name: 'other-plugin' })
    same(icDraft(h), undefined, `origin ${kind}: a filtered draft written`)
  }
  for (const kind of KINDS) {
    const h = await icHost()
    const r = await icCmd(h, 'wifi cuts off soon', { kind, name: 'other-plugin' })
    same(icDraft(h), undefined, `origin ${kind}: draft written`)
    assert.ok(r.text.split('\n').includes('Ignored. Only a person typing it can write a message.'), `origin ${kind}: the reply is not the ignored row: ${JSON.stringify(r.text)}`)
  }
})

await test('intercom origin: a plugin, peer, coordinator, schedule or continuation confirm or cancel changes nothing; the person\'s confirm sends the message', async () => {
  const h = await icHost()
  await icCmd(h, 'wifi cuts off soon')
  assert.ok(icDraft(h), 'control: the person\'s draft was not written')
  for (const kind of KINDS) {
    await icCmd(h, 'confirm', { kind, name: 'other-plugin' })
    await icCmd(h, 'cancel', { kind, name: 'other-plugin' })
    assert.ok(icDraft(h), `origin ${kind}: a confirm or cancel deleted the draft`)
    same(icMsgIds(h.store), [], `origin ${kind}: a message was written`)
  }
  await icCmd(h, 'confirm')
  same(icMsgIds(h.store).length, 1, 'messages after the person\'s own confirm')
})

await test('intercom attended: a confirm in a session that is not attended writes no message and keeps the draft', async () => {
  const control = await icHost()
  await icCmd(control, 'wifi cuts off soon')
  await icCmd(control, 'confirm')
  same(icMsgIds(control.store).length, 1, 'control: the attended confirm wrote messages')
  const h = await icHost({ hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '0' } })
  await icCmd(h, 'wifi cuts off soon')
  const r = await icCmd(h, 'confirm')
  same(icMsgIds(h.store), [], 'a confirm in a session that is not attended wrote a message')
  assert.ok(icDraft(h), 'the refused confirm deleted the draft')
  assert.ok(r.text.split('\n').includes('Nobody is at this session.'), `the refusal for a session nobody is at: ${JSON.stringify(r.text)}`)
  assert.doesNotMatch(r.text, /attended/i, 'the refusal still uses the word attended')
})

await test('intercom confirm: with no draft, it says so and writes nothing', async () => {
  const h = await icHost()
  const r = await icCmd(h, 'confirm')
  assert.match(r.text, /no draft/i, `the reply: ${JSON.stringify(r.text)}`)
  same(icMsgIds(h.store), [], 'messages written with no draft')
})

await test('intercom confirm: writes intercom:<msgId> with the frozen recipients, due time, text, action and sender, and deletes the draft', async () => {
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })],
    ['sess:' + THIRD, raw({ repo: 'repo-c', at: NOW })],
    ['sess:' + NOMOD, raw({ repo: 'repo-old', at: NOW - 180_000 })],
  ])
  const h = await icHost({ store })
  await icCmd(h, 'in 30m wind down wifi cuts off')
  assert.ok(icDraft(h), 'no draft to confirm')
  await icCmd(h, 'confirm')
  const ks = icMsgIds(h.store)
  assert.equal(ks.length, 1, `intercom keys after confirm: ${ks.length}`)
  const m = h.store.get(ks[0])
  same([m.from, m.fromName], [ID, 'repo-a'], 'sender')
  same([...m.recipients].sort(), [OTHER, THIRD].sort(), 'frozen recipients: not the sender, not the stale one')
  same([m.due, m.action, m.text], [NOW + 1_800_000, 'wind down', 'wifi cuts off'], 'due, action, text')
  same(icDraft(h), undefined, 'the draft after confirm')
})

await test('intercom confirm: a write that throws replies failed, nothing saved, leaves no message, and the draft is gone', async () => {
  const h = await icHost({ store: new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })]]) })
  await icCmd(h, 'wifi cuts off soon')
  const set = h.$.store.set
  h.$.store.set = async (k, v) => { if (k.startsWith('intercom:')) throw new Error('disk full'); return set(k, v) }
  const r = await icCmd(h, 'confirm')
  same(r.text.split('\n').slice(0, 2), ['The write failed. Nothing was saved.', 'Error: disk full'], `the first two rows: ${JSON.stringify(r.text)}`)
  same(icMsgIds(h.store), [], 'messages stored by a write that threw')
  same(icDraft(h), undefined, 'the draft after the write threw')
})

await test('intercom confirm: a throw after the message is written never replies nothing was written', async () => {
  const h = await icHost({ store: new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })]]) })
  await icCmd(h, 'wifi cuts off soon')
  const set = h.$.store.set
  h.$.store.set = async (k, v) => { const out = await set(k, v); if (k.startsWith('intercom:')) throw new Error('reply lost'); return out }
  const r = await icCmd(h, 'confirm')
  same(icMsgIds(h.store).length, 1, 'the message write landed before the throw')
  assert.doesNotMatch(r.text, /nothing (written|saved)/i, `a stored message with a nothing-written reply: ${JSON.stringify(r.text)}`)
  assert.match(r.text, /the message was saved\./, `the reply does not say the message was saved: ${JSON.stringify(r.text)}`)
  assert.doesNotMatch(r.text, /is there/, `the reply still says the message is there: ${JSON.stringify(r.text)}`)
})

await test('intercom confirm: the reply says the message is saved, not queued', async () => {
  const h = await icHost({ store: new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })]]) })
  await icCmd(h, 'wifi cuts off soon')
  const r = await icCmd(h, 'confirm')
  assert.match(r.text, /saved/i, `the reply: ${JSON.stringify(r.text)}`)
  assert.doesNotMatch(r.text, /queued/i, 'the reply says queued')
})

await test('intercom confirm: a write that lands and throws, with a read-back that also throws, says Could not tell if it was saved., the draft is gone, and to write it again only when it is not listed', async () => {
  const h = await icHost({ store: new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })]]) })
  await icCmd(h, 'wifi cuts off soon')
  const set = h.$.store.set
  const get = h.$.store.get
  h.$.store.set = async (k, v) => { const out = await set(k, v); if (k.startsWith('intercom:')) throw new Error('reply lost'); return out }
  h.$.store.get = async k => { if (k.startsWith('intercom:')) throw new Error('read failed'); return get(k) }
  const r = await icCmd(h, 'confirm')
  same(icMsgIds(h.store).length, 1, 'the message write landed before the throw')
  same(r.text.split('\n').slice(0, 3), ['Could not tell if it was saved.', 'The draft is gone.', 'If it is not listed, write it again.'], `the first three rows: ${JSON.stringify(r.text)}`)
  assert.doesNotMatch(r.text, /(?<!If it is not listed, )write it again|nothing was saved|nothing saved|retype|type it again/i, `the reply says nothing was saved, or tells the owner to write it again before the list is checked: ${JSON.stringify(r.text)}`)
})

await test('intercom confirm: with no other session open and a due time ahead, the reply says sessions open at the due time also get it', async () => {
  const h = await icHost()
  await icCmd(h, 'in 30m wifi cuts off soon')
  const r = await icCmd(h, 'confirm')
  assert.match(r.text, /Sessions open at the due time also get it\./, `the reply: ${JSON.stringify(r.text)}`)
  same(r.text.split('\n').slice(0, 3), ['Intercom saved.', '', 'No other session is open now.'], 'the first three rows with no session open')
  assert.doesNotMatch(r.text, /Nobody will get it/, `the reply says nobody will get it: ${JSON.stringify(r.text)}`)
})

await test('intercom confirm: with no other session open and a message due now, the reply says Nobody will get it, with no old check row', async () => {
  const h = await icHost()
  await icCmd(h, 'wifi cuts off soon')
  const r = await icCmd(h, 'confirm')
  assert.ok(r.text.split('\n').includes('Nobody will get it.'), `the reply: ${JSON.stringify(r.text)}`)
  same(r.text.split('\n').slice(0, 3), ['Intercom saved.', '', 'No other session is open now.'], 'the first three rows with no session open')
  assert.doesNotMatch(r.text, /Each session reads it at its next beat\./, `the reply has the old check row: ${JSON.stringify(r.text)}`)
})

await test('intercom confirm: with open sessions, the reply says each open session checks every HEARTBEAT_MS in seconds, and no beat or next turn', async () => {
  const h = await icHost({ store: new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })]]) })
  await icCmd(h, 'wifi cuts off soon')
  const r = await icCmd(h, 'confirm')
  same(r.text.split('\n'), ['Intercom saved.', '', '1 session is open now.', 'Due now.', '', checkRow(), 'It reaches local sessions only.', '', 'To see each session, type:', '/intercom'], 'the saved reply, in blank-line groups')
  assert.doesNotMatch(r.text, /next beat|next turn/i, `the reply still says beat or next turn: ${JSON.stringify(r.text)}`)
})

await test('intercom confirm: a due time on another day names the day after it, as Due 07:00 tomorrow.', async () => {
  const h = await icHost()
  await withTz('UTC', async () => {
    await icCmd(h, 'at 7am wifi cuts off soon')
    const r = await icCmd(h, 'confirm')
    assert.ok(r.text.split('\n').includes('Due 07:00 tomorrow.'), `the reply: ${JSON.stringify(r.text)}`)
  })
})

await test('intercom cancel: deletes the draft and writes no message', async () => {
  const h = await icHost()
  await icCmd(h, 'wifi cuts off soon')
  assert.ok(icDraft(h), 'no draft to cancel')
  await icCmd(h, 'cancel')
  same(icDraft(h), undefined, 'the draft after cancel')
  same(icMsgIds(h.store), [], 'messages written by cancel')
})

await test('intercom confirm: a draft alone sends nothing, not even at its due time', async () => {
  const h = await icHost()
  await icCmd(h, 'wifi cuts off soon')
  assert.ok(icDraft(h), 'no draft written')
  await tickBeat(h)
  await tickBeat(h)
  same(icSent(h), [], 'prompts sent from a draft that was never confirmed')
})

// The message is the typed text alone, with no tag or wrapper (decision intercom).
await test('intercom delivery: a recipient due now gets one prompt, the typed text alone as the person\'s own words, and its ack is queued', async () => {
  const { s, r, store } = await icSeed()
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts to the recipient')
  same(r.submits, [{ text: 'wifi cuts off soon', asUser: true }], 'the submit')
  same(ackOf(store, OTHER)?.state, 'queued', 'ack state after the submit')
  same(icSent(s), [], 'prompts to the sender')
})

await test('intercom delivery: the recipient writes its sending ack before the submit, so the submit sees it', async () => {
  const { r, store } = await icSeed()
  const seen = []
  const base = r.$.prompt.submit
  r.$.prompt.submit = async o => { seen.push(ackStates(store)); return base(o) }
  await tickBeat(r)
  same(seen, [['sending']], 'the ack states each submit saw')
})

await test('intercom delivery: a submit the host drops writes the ack refused', async () => {
  const { r, store } = await icSeed()
  let tries = 0
  r.$.prompt.submit = async () => { tries++; return { drop: 'session busy' } }
  await tickBeat(r)
  same(tries, 1, 'submits tried')
  same(ackOf(store, OTHER)?.state, 'refused', 'ack state after a dropped submit')
  // The host drops a prompt sent as the person that opens with "/". A stored one is tried once, never a second way.
  for (const action of ['message', 'wind down']) {
    const slash = await icSeed({ text: '/brake', action })
    const tried = []
    slash.r.$.prompt.submit = async o => { tried.push({ ...o }); return o.asUser && o.text.startsWith('/') ? { drop: 'a prompt cannot start with /' } : {} }
    await tickBeat(slash.r)
    await tickBeat(slash.r)
    same(tried.length, 1, `${action}: submits of a stored message that opens with a slash`)
    same(ackOf(slash.store, OTHER)?.state, 'refused', `${action}: ack state of a stored message that opens with a slash`)
  }
})

await test('intercom delivery: an ack write that fails does not send the message again on the next beats', async () => {
  const { r, store } = await icSeed()
  const set = r.$.store.set
  r.$.store.set = async (k, v) => { if (k.startsWith('ack:') && v && v.state === 'queued') throw new Error('write failed'); return set(k, v) }
  await tickBeat(r)
  same(icSent(r).length, 1, 'submits after the first beat')
  await tickBeat(r)
  await tickBeat(r)
  same(icSent(r).length, 1, 'submits after two more beats')
})

await test('intercom delivery: a message not yet due sends nothing; at its due time it sends once', async () => {
  const { r, store } = await icSeed({ due: NOW + 1_800_000 })
  await tickBeat(r)
  same(icSent(r), [], 'prompts before the due time')
  r.now = NOW + 1_800_000
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts at the due time')
})

await test('intercom delivery: the listed recipient gets one prompt; a session opened before the due time gets one; the sender and a session opened after it get none', async () => {
  const { s, r, store } = await icSeed()
  const early = await icHost({ sid: THIRD, repoRoot: '/home/u/repo-c', store, now: NOW - 300_000 }) // opened at 06:55 for a 07:00 message
  const late = await icHost({ sid: ALT, repoRoot: '/home/u/repo-e', store, now: NOW + 600_000 }) // opened at 07:10
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts to the listed recipient')
  early.now = NOW
  await tickBeat(early)
  same(icSent(early).length, 1, 'prompts to a session opened before the due time')
  await tickBeat(s)
  await tickBeat(late)
  same([icSent(s).length, icSent(late).length], [0, 0], 'prompts to the sender, and to a session opened after the due time')
})

// The message is the typed text alone, with no tag or wrapper (decision intercom).
await test('intercom delivery: a send past its due time, the same day or another, is the typed text alone, with no late or due words', async () => {
  for (const [name, past] of [['within one beat', 10_000], ['two minutes late', 120_000], ['a day late', 86_400_000]]) {
    const { r } = await icSeed()
    r.now = NOW + past
    await tickBeat(r)
    same(r.submits, [{ text: 'wifi cuts off soon', asUser: true }], `${name}: the submit`)
  }
})

// The message is the typed text alone, with no tag or wrapper (decision intercom).
await test('intercom wind down: the recipient gets one prompt, the bare message then the safe-stop text, as the person\'s own words, and no second prompt', async () => {
  const { r, store } = await icSeed({ action: 'wind down', text: 'wifi cuts off' })
  await tickBeat(r)
  same(r.submitted.length, 1, 'prompts for a wind-down message')
  const text = r.submitted[0]
  assert.ok(text.startsWith('wifi cuts off\n'), `the prompt does not open with the bare message: ${text}`)
  same(r.submits[0].asUser, true, 'asUser on the wind-down prompt')
  assert.ok(text.includes(lib.safeStopMessage(PROMPT, HANDOFF)), `the prompt lacks the safe-stop text: ${text}`)
  await tickBeat(r)
  same(r.submitted.length, 1, 'prompts on a second beat')
  const typed = await icHost()
  await safe(typed, '')
  same(typed.submits.map(x => x.asUser), [undefined], 'control: asUser on a typed /safe-stop')
})

await test('intercom wind down: a session at or over the wind-down line waits on the usage alone; once the usage drops it gets the message', async () => {
  const { r, store } = await icSeed({ action: 'wind down', text: 'wifi cuts off' })
  await measure(r, [seven(90)]) // the brake sends its own safe stop here, and marks the session stopped
  await submit(r, 'carry on', 'composer') // the person's own prompt clears the stop mark; the usage still holds the line
  same(r.store.has('stopped:' + OTHER), false, 'control: the stop mark after the person\'s prompt')
  await tickBeat(r)
  same(icSent(r), [], 'message prompts at 90% with no stop mark')
  await measure(r, [seven(10)])
  await tickBeat(r)
  same(icSent(r).length, 1, 'message prompts after the usage drops')
})

await test('intercom delivery: the wind-down line is read from the saved brake lines before a message is sent, as resume reads them', async () => {
  const { r } = await icSeed()
  await measure(r, [seven(90)]) // the brake holds the default wind-down line, 88, and marks the session stopped
  await submit(r, 'carry on', 'composer') // the person's prompt clears the stop mark; the usage still holds the default line
  same(r.store.has('stopped:' + OTHER), false, 'control: the stop mark after the person\'s prompt')
  r.store.set(LEVELS_KEY, { levels: [82, 85, 95, 96, 98], at: NOW }) // the saved wind-down line is now 95, above 90%
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts at 90% with the saved wind-down line at 95')
})

await test('intercom stop: a session with a stop mark waits, then gets the message once the person\'s prompt clears the mark', async () => {
  const { r, store } = await icSeed()
  await safe(r, '') // the session stops itself and keeps a stop mark
  same(r.store.has('stopped:' + OTHER), true, 'the stop mark')
  await tickBeat(r)
  same(icSent(r), [], 'message prompts while stopped')
  await submit(r, 'carry on', 'composer')
  await tickBeat(r)
  same(icSent(r).length, 1, 'message prompts after the stop mark clears')
})

await test('intercom recipients: a listed session that did /clear gets the message under its new id', async () => {
  const { r, store } = await icSeed()
  await fire(r, 'session.end', { sessionId: OTHER, reason: 'clear' })
  r.sid = NEW_ID
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts to the cleared session under its new id')
})

await test('intercom recipients: a session opened before the due time that /clears gets the message under its new id', async () => {
  const { store } = await icSeed()
  const early = await icHost({ sid: THIRD, repoRoot: '/home/u/repo-c', store, now: NOW - 300_000 }) // not listed at confirm
  await fire(early, 'session.end', { sessionId: THIRD, reason: 'clear' })
  early.sid = NEW_ID
  early.now = NOW
  await tickBeat(early)
  same(icSent(early).length, 1, 'prompts to the cleared session under its new id')
})

await test('intercom recipients: a session loaded before the due time gets one prompt, and no more after it clears', async () => {
  const { store } = await icSeed()
  const early = await icHost({ sid: THIRD, repoRoot: '/home/u/repo-c', store, now: NOW - 300_000 }) // not listed at confirm
  early.now = NOW
  await tickBeat(early)
  same(icSent(early).length, 1, 'prompts before the clear')
  await fire(early, 'session.end', { sessionId: THIRD, reason: 'clear' })
  early.sid = NEW_ID
  await tickBeat(early)
  same(icSent(early).length, 1, 'prompts in all, after the clear under the new id')
})

await test('intercom delivery: the sender, loaded before the due time, gets none of its own message, before or after a clear or a resume', async () => {
  const store = new Map([['intercom:m1', msgRow()]]) // from: ID
  const sender = await icHost({ store, now: NOW - 300_000 })
  sender.now = NOW
  await tickBeat(sender)
  same(icSent(sender), [], 'prompts to the sender of its own message')
  await fire(sender, 'session.end', { sessionId: ID, reason: 'clear' })
  sender.sid = NEW_ID
  await tickBeat(sender)
  same(icSent(sender), [], 'prompts to the sender under its new id')
  const resumed = await icHost({ store, now: NOW - 300_000 }) // a resumed sender, loaded before the due time
  resumed.now = NOW
  await tickBeat(resumed)
  same(icSent(resumed), [], 'prompts to the sender before its resume')
  await fire(resumed, 'session.end', { sessionId: ID, reason: 'resume' })
  resumed.sid = NEW_ID
  await tickBeat(resumed)
  same(icSent(resumed), [], 'prompts to the sender under its new id after a resume')
})

await test('intercom recipients: a listed session that has ended gets none, and a listed session still running gets its one', async () => {
  const store = new Map()
  store.set('intercom:m1', msgRow({ recipients: [OTHER, THIRD] }))
  const gone = await icHost({ sid: OTHER, repoRoot: '/home/u/repo-b', store })
  const live = await icHost({ sid: THIRD, repoRoot: '/home/u/repo-c', store })
  await fire(gone, 'session.end', { sessionId: OTHER, reason: 'other' })
  await tickBeat(live)
  await tickBeat(gone)
  same(icSent(live).length, 1, 'prompts to the running session')
  same(icSent(gone), [], 'prompts to the ended session')
})

await test('intercom list: each session\'s state is queued, refused, waiting or not reached; the first block says local only; no delivered or sent to all', async () => {
  const DUE = NOW - 60_000
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })],
    ['sess:' + THIRD, raw({ repo: 'repo-c', at: NOW })],
    ['sess:' + NOMOD, raw({ repo: 'repo-d', at: NOW })],
    ['sess:' + ALT, raw({ repo: 'repo-e', at: NOW })],
    ['intercom:m1', { v: 1, from: ID, fromName: 'repo-a', at: DUE, due: DUE, action: 'message', text: 'wifi cuts off soon', recipients: [OTHER, THIRD, NOMOD] }],
    ['ack:m1:' + OTHER, { state: 'queued', at: DUE }],
    ['ack:m1:' + THIRD, { state: 'refused', at: DUE }],
    ['intercom:m2', { v: 1, from: ID, fromName: 'repo-a', at: NOW, due: NOW + 1_800_000, action: 'message', text: 'later', recipients: [ALT] }],
  ])
  const h = await icHost({ store })
  const text = (await icCmd(h, '')).text
  assert.match(text, /queued/, `no states listed: ${JSON.stringify(text)}`)
  const line = id => text.split('\n').find(l => l.includes(s4(id))) ?? ''
  assert.ok(text.split('\n').includes('A closed or sleeping session checks again when it wakes.'), 'the list has no closed-or-sleeping row')
  assert.match(line(OTHER), /bbbb queued\s+active /, 'bbbb message state in its column, then the activity')
  assert.ok(text.split('\n').includes(checkRow()), `the list has no ${checkRow()} row`)
  assert.doesNotMatch(text, /next turn|next beat/i, 'the list still says next turn or next beat')
  assert.doesNotMatch(text, /gets it/, 'the list promises delivery to a closed or sleeping session')
  assert.match(line(THIRD), /eeee refused\s+active /, 'eeee message state in its column, then the activity')
  assert.match(line(NOMOD), /cccc not reached\s+active /, 'cccc message state: due, no ack')
  assert.match(line(ALT), /ffff not due yet\s+active /, 'ffff message state: not yet due')
  assert.match(text.split(/\n\s*\n/)[0], /local sessions only/i, 'the first block does not say local sessions only')
  assert.doesNotMatch(text, /delivered|sent to all/i, 'the list claims delivery')
})

await test('intercom list: an ack stuck at sending after the due time reads may be queued, in a row of 60 characters or fewer', async () => {
  const DUE = NOW - 60_000
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })],
    ['intercom:m1', { v: 1, from: ID, fromName: 'repo-a', at: DUE, due: DUE, action: 'message', text: 'wifi cuts off soon', recipients: [OTHER] }],
    ['ack:m1:' + OTHER, { state: 'sending', at: DUE }],
  ])
  const text = (await icCmd(await icHost({ store }), '')).text
  const line = text.split('\n').find(l => l.includes(s4(OTHER))) ?? ''
  assert.match(line, /may be queued  active /, `the state column leaves no two spaces after may be queued: ${JSON.stringify(line)}`)
  assert.doesNotMatch(line, /: sent,/, `the row says sent: ${JSON.stringify(line)}`)
  assert.doesNotMatch(text, /not reached/, 'a sending ack reads not reached')
  same(rowsOver(text), [], 'rows over 60 characters')
})

await test('intercom list: a session that took the message by loading before the due time gets a row by its name, as a listed session does', async () => {
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })],
    ['sess:' + THIRD, raw({ repo: 'repo-c', at: NOW })],
    ['intercom:m1', msgRow()],
  ])
  const early = await icHost({ sid: THIRD, repoRoot: '/home/u/repo-c', store, now: NOW - 300_000 })
  early.now = NOW
  await tickBeat(early)
  same(icSent(early).length, 1, 'prompts to the load-time session')
  const text = (await icCmd(await icHost({ store }), '')).text
  const row = text.split('\n').find(l => l.includes(s4(THIRD))) ?? ''
  assert.match(row, /eeee queued\s+active /, `no queued row for the load-time session: ${JSON.stringify(text)}`)
})

await test('intercom list: a message due on another day shows the day after its due time', async () => {
  const store = new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], ['intercom:m1', msgRow({ due: NOW + 23 * 3_600_000 })]])
  const text = await withTz('UTC', async () => (await icCmd(await icHost({ store }), '')).text)
  assert.match(text, /^  Due 07:00 tomorrow\.$/m, `no Due row with the day word: ${JSON.stringify(text)}`)
})

await test('intercom list: the text sits on a Says row and the sessions on a Sessions row, indented differently', async () => {
  const store = new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], ['intercom:m1', msgRow({ at: NOW - 60_000, due: NOW - 60_000 })]])
  const text = (await icCmd(await icHost({ store }), '')).text
  const lines = text.split('\n')
  const says = lines.find(l => /^\s*Says: wifi cuts off soon$/.test(l))
  assert.ok(says !== undefined, `no Says: row with the message text: ${JSON.stringify(text)}`)
  assert.ok(lines.some(l => /^\s*Sessions:$/.test(l)), `no Sessions: row: ${JSON.stringify(text)}`)
  const row = lines.find(l => l.includes(s4(OTHER)))
  assert.ok(row !== undefined, `no recipient row: ${JSON.stringify(text)}`)
  const indent = l => l.length - l.trimStart().length
  assert.notEqual(indent(row), indent(says), `the recipient rows and the Says row have one indent: ${JSON.stringify(text)}`)
})

await test('intercom list: a message a session took more than one beat past its due time gets late on its Due row', async () => {
  const DUE = NOW - 600_000
  const listOf = async (ack, state = 'queued', due = DUE) => {
    const store = new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], ['intercom:m1', msgRow({ at: DUE - 60_000, due })], ['ack:m1:' + OTHER, { state, at: ack }]])
    return (await icCmd(await icHost({ store }), '')).text
  }
  const onTime = await listOf(DUE + 10_000)
  assert.ok(onTime.split('\n').includes('From repo-a') && onTime.split('\n').some(l => /^  Due \d\d:\d\d\.$/.test(l)), `control: no plain Due row: ${JSON.stringify(onTime)}`)
  const late = await listOf(DUE + 600_000)
  assert.ok(late.split('\n').some(l => /^  Due \d\d:\d\d, late\.$/.test(l)), `no late mark on the Due row: ${JSON.stringify(late)}`)
  const ahead = await listOf(NOW, 'queued', NOW + 1_800_000)
  assert.match(ahead, /Sessions open at \d\d:\d\d get it\./, 'control: a message not yet due has no Sessions open at row')
  assert.doesNotMatch(late, /Sessions open at/, 'a late message still says which sessions get it')
  const bad = []
  if (/Sessions open at/.test(onTime)) bad.push('a message past due and not late still says which sessions get it')
  for (const state of ['refused', 'sending']) if (/, late\./.test(await listOf(DUE + 600_000, state))) bad.push(`a ${state} ack marks the message late`)
  same(bad, [], 'past-due and late rows of the list')
})

await test('intercom refusals: no refusal starts with the intercom: prefix', async () => {
  const h = await icHost()
  const attendedNot = await icHost({ hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '0' } })
  const noId = await icHost({ sid: 'bad' })
  const replies = [
    (await icCmd(h, 'at 25:00 wifi')).text,
    (await icCmd(h, 'confirm')).text,
    (await icCmd(h, 'cancel')).text,
    (await icCmd(h, 'wifi', { kind: 'plugin' })).text,
    (await icCmd(attendedNot, 'confirm')).text,
    (await icCmd(noId, 'wifi')).text,
  ]
  same(replies.filter(t => /(^|\n)intercom:/.test(t)), [], 'refusals that still start with intercom:')
})

await test('intercom refusals: a refusal that wrote nothing says Nothing was saved, and no reply says Nothing changed, Nothing written or Nothing goes out', async () => {
  const h = await icHost()
  const attendedNot = await icHost({ hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '0' } })
  const refusals = [
    (await icCmd(h, 'at 25:00 wifi')).text, (await icCmd(h, 'confirm')).text, (await icCmd(attendedNot, 'confirm')).text,
    (await icCmd(h, 'to bogus wifi')).text, (await icCmd(h, 'to')).text, (await icCmd(await icHost({ store: FSESS() }), 'to repo:nope wifi')).text,
  ]
  for (const t of refusals) assert.match(t, /Nothing was saved\./, `a refusal with no Nothing was saved.: ${JSON.stringify(t)}`)
  await icCmd(h, 'wifi cuts off soon')
  const all = [...refusals, (await icCmd(h, 'cancel')).text, (await icCmd(h, 'confirm')).text]
  assert.doesNotMatch(all.join('\n'), /Nothing (changed|written|goes out)/, 'a reply still uses an old no-write phrase')
})

await test('intercom refusals: with no usable session id, the reply is two rows, one fact each', async () => {
  const h = await icHost({ sid: 'bad' })
  const r = await icCmd(h, 'wifi cuts off soon')
  same(r.text.split('\n'), ['Nothing was saved.', 'This session has no usable id.'], 'the reply to a session with no usable id')
})

await test('intercom refusals: a time with no words says Add the words to send., and the /intercom <text> row is under it', async () => {
  const h = await icHost()
  const rows = (await icCmd(h, 'at 7am')).text.split('\n')
  const at = rows.indexOf('Add the words to send.')
  assert.ok(at >= 0, `no Add the words to send. row: ${JSON.stringify(rows)}`)
  same(rows[at + 1], '/intercom <text>', 'the row under Add the words to send.')
  // A session rejects a prompt of the person's own words that opens with "/", so such a message is refused at draft time.
  const control = await icHost({ store: FSESS() })
  await icCmd(control, 'look in /tmp/notes')
  same(icDraft(control)?.text, 'look in /tmp/notes', 'control: a slash later in the text is saved')
  for (const args of ['/brake', 'in 30m /brake', 'to repo:repo-b /brake', 'wind down /brake', 'at 7am to repo:repo-b wind down /brake']) {
    const s = await icHost({ store: FSESS() })
    const reply = (await icCmd(s, args)).text
    same(icDraft(s), undefined, `${args}: a draft was saved`)
    same(reply.split('\n')[0], 'Nothing was saved.', `${args}: the first row`)
    assert.match(reply.replace(/\s+/g, ' '), /cannot start with "\/".*reject/i, `${args}: the reply does not say a message cannot start with "/" because sessions reject it`)
  }
})

await test('intercom list: a wind-down message has a Wind down. row under its From row', async () => {
  const store = new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], ['intercom:m1', msgRow({ action: 'wind down', at: NOW - 60_000, due: NOW - 60_000 })]])
  const lines = (await icCmd(await icHost({ store }), '')).text.split('\n')
  const from = lines.indexOf('From repo-a')
  assert.ok(from >= 0, `no From repo-a row: ${JSON.stringify(lines)}`)
  same(lines[from + 1], '  Wind down.', 'the row under the From row')
})

await test('intercom list: a long sender name keeps the From row and the Due row each on one row', async () => {
  const name = 'a-session-name-that-is-far-longer-than-any-row-can-hold-without-a-wrap'
  const store = new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], ['intercom:m1', msgRow({ fromName: name, at: NOW - 60_000, due: NOW - 60_000 })]])
  const text = (await icCmd(await icHost({ store }), '')).text
  same(rowsOver(text), [], 'rows over 60 characters')
  const lines = text.split('\n')
  const from = lines.findIndex(l => l.startsWith('From '))
  assert.ok(from >= 0, `no From row: ${JSON.stringify(text)}`)
  assert.match(lines[from + 1], /^  Due \d\d:\d\d\.$/, `the row under the From row is not one Due row: ${JSON.stringify(lines.slice(from, from + 3))}`)
})

await test('intercom list: a message no session was listed for says No session was open when you wrote it, and a due-later one says Sessions open at its due time get it, on rows of their own', async () => {
  const due = Date.UTC(2027, 0, 16, 2, 30)
  const store = new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], ['intercom:m1', msgRow({ recipients: [], at: NOW - 60_000, due })]])
  const text = await withTz('UTC', async () => (await icCmd(await icHost({ store }), '')).text)
  const lines = text.split('\n')
  assert.ok(lines.some(l => l.trim() === 'No session was open when you wrote it.'), `no No session was open when you wrote it. row: ${JSON.stringify(lines)}`)
  assert.ok(lines.some(l => l.trim() === 'Sessions open at 02:30 get it.'), `no Sessions open at 02:30 get it. row: ${JSON.stringify(lines)}`)
})

await test('intercom output: every row is 60 characters or fewer on each reply, a long text and the refusals included', async () => {
  const long = 'Wifi cuts off at seven and every laptop on the floor loses its link for about thirty minutes while the crew works on the line'
  const h = await icHost()
  const preview = (await icCmd(h, long)).text
  assert.ok(preview.includes('/intercom confirm'), `no preview to measure: ${JSON.stringify(preview)}`)
  const replies = [preview, (await icCmd(h, 'confirm')).text, (await icCmd(h, '')).text]
  await icCmd(h, long)
  replies.push((await icCmd(h, 'cancel')).text, (await icCmd(h, 'at 25:00 wifi cuts off')).text, (await icCmd(h, 'confirm', { kind: 'plugin' })).text)
  const bad = await icHost()
  await icCmd(bad, 'wifi cuts off soon')
  bad.$.store.set = async () => { throw new Error('disk full '.repeat(40)) }
  replies.push((await icCmd(bad, 'confirm')).text)
  const over = replies.flatMap(rowsOver)
  assert.equal(over.length, 0, `rows over 60 characters: ${JSON.stringify(over.slice(0, 2))}`)
})

await test('intercom output: each command sits alone on its own line, and the preview has blank-line groups', async () => {
  const h = await icHost()
  const r = (await icCmd(h, 'wifi cuts off soon')).text
  assert.ok(r.split('\n').includes('/intercom confirm'), `no line that is /intercom confirm alone: ${JSON.stringify(r)}`)
  assert.ok(r.split('\n').filter(l => l.includes('/intercom')).every(l => /^\s*\/intercom( (confirm|cancel))?\s*$/.test(l)), 'a command shares its line with other words')
  assert.ok(r.split(/\n\s*\n/).length >= 2, 'the preview is one block, with no blank-line group')
})

await test('intercom output: no reply says a message is refused or was sent in the passive', async () => {
  const h = await icHost()
  const replies = [(await icCmd(h, 'wifi cuts off soon')).text, (await icCmd(h, 'at 25:00 wifi')).text, (await icCmd(h, 'confirm')).text, (await icCmd(h, '')).text, (await icCmd(h, 'cancel')).text]
  assert.ok(replies[0].includes('/intercom confirm'), 'no preview to read')
  assert.doesNotMatch(replies.join('\n'), /\b(is|was) (refused|sent)\b/i, 'a passive wording')
})

await test('intercom cost: a beat that delivers starts no process, adds no timer, and reads exactly one key list and one get per intercom key', async () => {
  // Unfiltered and filtered: a filter on the message adds no key list and no timer to the beat.
  for (const filter of ['', 'repo:repo-b']) {
    const tag = filter || 'unfiltered'
    const { r } = await icSeed({ filter, v: filter ? 2 : 1 })
    const control = await icHost({ sid: NOMOD, repoRoot: '/home/u/repo-x', store: new Map() }) // a beat with no intercom key
    const cr = countStore(r)
    const before = { r: runs(r), c: runs(control) }
    await tickBeat(r)
    await tickBeat(control)
    same(icSent(r).length, 1, `${tag}: prompts to the due recipient in the beat measured`)
    same(runs(r) - before.r, runs(control) - before.c, `${tag}: processes started by the beat, against a beat with no intercom key`)
    same(r.beats.length, 1, `${tag}: timers registered`)
    same(cr.keys, 1, `${tag}: store key lists in the delivering beat`)
    const gets = [...cr.gets].filter(([k]) => /^intercomf?:/.test(k)).map(([, c]) => c)
    assert.ok(gets.length > 0 && gets.every(c => c <= 1), `${tag}: gets per intercom key: ${gets}`)
    const sets = [...cr.sets].filter(([k]) => /^ackf?:/.test(k)).map(([, c]) => c)
    assert.ok(sets.length > 0 && sets.every(c => c <= 2), `${tag}: writes per ack: ${sets}`)
  }
})

await test('intercom cost: a beat with no intercom message lists the store keys once', async () => {
  const h = await icHost({ store: new Map() })
  const c = countStore(h)
  await tickBeat(h)
  same(c.keys, 1, 'store key lists in a beat with no intercom message')
})

await test('intercom sweep: a day-old message goes at the board read only when every listed session has acked it or has no session left; a live one stays', async () => {
  const OLD = NOW - 86_400_001
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], // live, and listed for intercom:late, which it has not acked
    ['intercom:done', { v: 1, from: ID, fromName: 'repo-a', at: OLD, due: OLD, action: 'message', text: 'done', recipients: [OTHER] }],
    ['ack:done:' + OTHER, { state: 'queued', at: OLD }],
    ['intercom:gone', { v: 1, from: ID, fromName: 'repo-a', at: OLD, due: OLD, action: 'message', text: 'gone', recipients: [THIRD] }],
    ['intercom:late', { v: 1, from: ID, fromName: 'repo-a', at: OLD, due: OLD, action: 'message', text: 'late', recipients: [OTHER] }],
    ['intercom:live', { v: 1, from: ID, fromName: 'repo-a', at: NOW - 60_000, due: NOW - 60_000, action: 'message', text: 'live', recipients: [OTHER] }],
    ['ack:live:' + OTHER, { state: 'queued', at: NOW - 60_000 }],
  ])
  const h = await icHost({ store })
  await boardText(h)
  same([store.has('intercom:done'), store.has('ack:done:' + OTHER)], [false, false], 'control: the message every listed session has acked, and its ack')
  same(store.has('intercom:gone'), false, 'control: the message whose listed session has no entry left')
  same([store.has('intercom:live'), store.has('ack:live:' + OTHER)], [true, true], 'control: the live message and its ack')
  same(store.has('intercom:late'), true, 'the day-old message a live listed session has not acked was deleted at the board read')
  const r = await icHost({ sid: OTHER, repoRoot: '/home/u/repo-b', store })
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts to the listed session at its next beat')
  same(icSent(r)[0], 'late', 'the prompt is not the typed text alone')
})

// ---- /intercom filters: the recipients across a /clear and a resume, the record version, the skip id, the preview and list wording.
//   A filtered confirm stores the message as v 2; an unfiltered one stays v 1; readers take both.
//   A /clear writes the new id's act as the time of the /clear.
//   skip:<id4> must be exactly four characters, and one that two sessions share is refused and names each.
//   A filtered preview due later says `Sessions that open later do not get it.`
//   A closed session's list row is its `<id4>` under a `Closed (n)` header, with no message state after it.
//   The refusals: `Add a filter after to.`, `Write the filter with no spaces.`, `Use active:<N>m or active:<N>h, N above 0.`.
const TWIN = 'bbbb1111-1111-2222-3333-444444444444' // shares OTHER's short id, bbbb
const RESUMED = '10101010-2020-3030-4040-505050505050'

await test('intercom recipients: a filtered message reaches a /clear of a listed session, and not a resume after that /clear before it is due', async () => {
  const due = NOW + 60_000
  const control = await icSeed({ filter: 'repo:repo-b', due })
  await fire(control.r, 'session.end', { sessionId: OTHER, reason: 'clear' })
  control.r.sid = NEW_ID
  control.r.now = due
  await tickBeat(control.r)
  same(icSent(control.r).length, 1, 'the /clear of a listed session gets the filtered message once')
  const h = await icSeed({ filter: 'repo:repo-b', due })
  await fire(h.r, 'session.end', { sessionId: OTHER, reason: 'clear' })
  h.r.sid = NEW_ID
  await fire(h.r, 'session.end', { sessionId: NEW_ID, reason: 'resume' })
  h.r.sid = RESUMED
  h.r.now = due
  await tickBeat(h.r)
  same(icSent(h.r).length, 0, 'the resume after the /clear, before due, gets the filtered message')
})

await test('intercom confirm: a filtered message is stored as version 2, and an unfiltered one stays version 1', async () => {
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'to repo:repo-b wifi cuts off soon')
  await icCmd(h, 'confirm')
  same(icfKeys(h.store).length, 1, 'filtered message keys under intercomf:')
  same(h.store.get(icfKeys(h.store)[0])?.v, 2, 'version of a filtered message')
  same([...h.store.keys()].filter(k => k.startsWith('intercom:')), [], 'intercom: keys for a filtered message')
  const plain = await icHost({ store: FSESS() })
  await icCmd(plain, 'wifi cuts off soon')
  await icCmd(plain, 'confirm')
  same(msgOf(plain.store)?.v, 1, 'version of an unfiltered message')
  same(icfKeys(plain.store), [], 'intercomf: keys for an unfiltered message')
})

await test('intercom delivery: a version 2 message reaches the session it lists, as a version 1 one does', async () => {
  const { r, store } = await icSeed({ v: 2, filter: 'repo:repo-b' })
  r.now = NOW
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts to the listed session for a version 2 message')
  same(store.has('ackf:m1:' + OTHER), true, 'the ack of a version 2 message is stored under ackf:')
  same(store.has('ack:m1:' + OTHER), false, 'the ack of a version 2 message is not stored under ack:')
})

await test('intercom sweep: a 0.1.25 sweep, which reads only intercom: and ack: keys, leaves a filtered message and its ackf: ack alone', async () => {
  // What 0.1.25 scans and deletes: an intercom: value it cannot read (any v but 1), and an ack: whose message is gone.
  const oldSweep = store => {
    for (const k of [...store.keys()]) if (k.startsWith('intercom:') && store.get(k)?.v !== 1) store.delete(k)
    const msgs = new Set([...store.keys()].filter(k => k.startsWith('intercom:')).map(k => k.slice('intercom:'.length)))
    for (const k of [...store.keys()]) if (k.startsWith('ack:') && !msgs.has(k.slice('ack:'.length, k.lastIndexOf(':')))) store.delete(k)
  }
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'to repo:repo-b wifi cuts off soon')
  await icCmd(h, 'confirm')
  const [msgKey] = icfKeys(h.store)
  same(icfKeys(h.store).length, 1, 'the filtered message is stored under intercomf:')
  const r = await icHost({ sid: OTHER, repoRoot: '/home/u/repo-b', store: h.store })
  await tickBeat(r)
  same(icSent(r).length, 1, 'the filtered message reaches the listed session')
  const ackKey = 'ackf:' + msgKey.slice('intercomf:'.length) + ':' + OTHER
  oldSweep(h.store)
  same([h.store.has(msgKey), h.store.has(ackKey)], [true, true], 'after a 0.1.25 sweep: the filtered message and its ack')
})

await test('intercom list and sweep: a filtered message under intercomf: gets its row, a day-old one every listed session acked goes at the board read, and an ack whose message is gone goes too', async () => {
  const OLD = NOW - 86_400_001
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })],
    ['intercomf:m1', { v: 2, from: ID, fromName: 'repo-a', at: NOW, due: NOW, action: 'message', text: 'wifi cuts off soon', filter: 'repo:repo-b', recipients: [OTHER] }],
    ['ackf:m1:' + OTHER, { state: 'queued', at: NOW }],
    ['intercomf:done', { v: 2, from: ID, fromName: 'repo-a', at: OLD, due: OLD, action: 'message', text: 'done', filter: 'repo:repo-b', recipients: [OTHER] }],
    ['ackf:done:' + OTHER, { state: 'queued', at: OLD }],
    ['ack:gone:' + OTHER, { state: 'queued', at: OLD }],
    ['intercomf:late', { v: 2, from: ID, fromName: 'repo-a', at: OLD, due: OLD, action: 'message', text: 'late', filter: 'repo:repo-b', recipients: [OTHER] }],
    ['ackf:orphan:' + OTHER, { state: 'queued', at: OLD }],
  ])
  const h = await icHost({ store })
  assert.match((await icCmd(h, '')).text, /^ +bbbb queued\s/m, 'no row for the filtered message')
  await boardText(h)
  same([store.has('intercomf:done'), store.has('ackf:done:' + OTHER)], [false, false], 'the day-old filtered message every listed session acked, and its ack')
  same(store.has('ack:gone:' + OTHER), false, 'the ack whose message is gone')
  same(store.has('ackf:orphan:' + OTHER), false, 'the filtered ack whose message is gone')
  same(store.has('intercomf:late'), true, 'the day-old filtered message a live listed session has not acked was deleted at the board read')
  same([store.has('intercomf:m1'), store.has('ackf:m1:' + OTHER)], [true, true], 'control: the live filtered message and its ack')
})

await test('intercom activity: a /clear writes the new id\'s act time as the time of the /clear, so active:30m still matches it', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  h.now = NOW + 60_000
  await fire(h, 'session.end', { sessionId: ID, reason: 'clear' })
  h.sid = NEW_ID
  await tickBeat(h)
  same(h.store.get('sess:' + NEW_ID)?.act, NOW + 60_000, 'act of the entry after a /clear')
})

await test('intercom activity: a turn start sets the session working before the clock is read for its act time', async () => {
  const h = await start()
  await fire(h, 'session.start', {})
  const clock = h.$.clock.now
  let release
  const held = new Promise(res => { release = res })
  // Only the read the turn start makes (clockAt in register.mjs) waits; the beat's own reads run at once.
  let sawHold = false
  h.$.clock.now = async () => { if (/\bclockAt\b/.test(new Error().stack)) { sawHold = true; await held } return clock() }
  const turn = fire(h, 'turn.start', { text: '', turnId: 't1' })
  await tickBeat(h)
  same(sawHold, true, 'the clock read of clockAt waited on the hold, so the helper still has its name')
  same(lib.readEntry(h.store.get('sess:' + ID))?.state, 'working', 'the entry written during the clock read')
  release()
  await turn
})

await test('intercom filter: a skip id that two sessions share is refused, names both, and writes no draft', async () => {
  const store = FSESS()
  store.set('sess:' + TWIN, raw({ repo: 'repo-e', branch: 'main', state: 'working', act: NOW - 60_000 }))
  const h = await icHost({ store })
  const text = (await icCmd(h, 'to skip:bbbb wifi cuts off soon')).text
  assert.ok(text.startsWith('Nothing was saved.'), `not refused: ${JSON.stringify(text)}`)
  const lines = text.split('\n')
  const rows = lines.filter(l => /^ +bbbb /.test(l))
  same(rows.map(r => lines[lines.indexOf(r) - 1].trim().split(' ')[0]).sort(), ['repo-b', 'repo-e'], 'the two rows under their repo headers')
  same(icDraft(h), undefined, 'a draft written for a refused skip')
})

await test('intercom preview: a Skip row names each skipped session by its short id', async () => {
  const text = await filterPreview('skip:bbbb,skip:cccc')
  const row = text.split('\n').find(l => l.startsWith('Skip: '))
  assert.ok(row, `no Skip row: ${JSON.stringify(text)}`)
  assert.ok(row.includes('bbbb') && row.includes('cccc'), `the Skip row misses a short id: ${row}`)
  same(row, 'Skip: bbbb (repo-b), cccc (repo-d)', 'the Skip row names each session by the repo of its entry')
})

await test('intercom preview: the match count reads 1 session matches: or 3 sessions match:, and the not-matched line reads 1 open session does not match.', async () => {
  const one = (await filterPreview('repo:repo-c')).split('\n')
  assert.ok(one.includes('1 session matches:'), `one matched: ${JSON.stringify(one)}`)
  const three = (await filterPreview('repo:repo-b,repo:repo-c')).split('\n')
  assert.ok(three.includes('3 sessions match:'), `three matched: ${JSON.stringify(three)}`)
  assert.ok(three.includes('1 open session does not match.'), `one not matched: ${JSON.stringify(three)}`)
  const two = (await filterPreview('repo:repo-b')).split('\n')
  const at = two.indexOf('2 open sessions do not match.')
  assert.ok(at > 0 && two[at - 1] === '', `no blank line above the two not-matched: ${JSON.stringify(two)}`)
})

await test('intercom preview: a filtered message due later says sessions that open later do not get it', async () => {
  const text = (await icCmd(await icHost({ store: FSESS() }), 'in 30m to repo:repo-b wifi cuts off soon')).text
  assert.ok(text.split('\n').includes('Sessions that open later do not get it.'), `no row: ${JSON.stringify(text)}`)
  assert.doesNotMatch(text, /will get it|also get it/, 'a row says a session that opens later gets it')
})

await test('intercom parse: skip: takes exactly four hex characters; a 3-character, a 5-character or a non-hex id is refused and names skip:<4 hex digits>', () => {
  for (const id of ['abc', 'bbbbb', 'zzzz']) {
    const r = lib.parseIntercom(`to skip:${id} wifi cuts off soon`, NOW, 0)
    assert.ok(r && r.ok === false, `skip:${id} was not refused: ${JSON.stringify(r)}`)
    assert.ok(r.why.includes('skip:<4 hex digits>'), `the refusal of skip:${id} does not name the skip form: ${JSON.stringify(r.why)}`)
  }
})

await test('intercom parse: a space after a comma in the filter is refused with Write the filter with no spaces.', () => {
  const r = lib.parseIntercom('to repo:repo-b, waiting wifi cuts off soon', NOW, 0)
  assert.ok(r && r.ok === false && r.why.includes('Write the filter with no spaces.'), `a spaced filter: ${JSON.stringify(r)}`)
})

await test('intercom parse: active:0m is refused with Use active:<N>m or active:<N>h, N above 0.', () => {
  const r = lib.parseIntercom('to active:0m wifi cuts off soon', NOW, 0)
  assert.ok(r && r.ok === false && r.why.includes('Use active:<N>m or active:<N>h, N above 0.'), `active:0m: ${JSON.stringify(r)}`)
})

await test('intercom list: a closed session is its short id under a Closed (n) header, with no message state after it', async () => {
  const store = new Map([['intercom:m1', { v: 1, from: ID, fromName: 'repo-a', at: NOW, due: NOW + 1_800_000, action: 'message', text: 'later', recipients: [OTHER] }]])
  const h = await icHost({ store })
  const text = (await icCmd(h, '')).text
  const lines = text.split('\n')
  const at = lines.indexOf('    Closed (1)')
  assert.ok(at >= 0, `no Closed (1) header: ${JSON.stringify(text)}`)
  same(lines[at + 1], '      ' + s4(OTHER), 'the row under the Closed header')
})

await test('intercom list: a session row reads its id, the message state in a column of 15, the activity, then the full branch last', async () => {
  const A = '1a01aaaa-1111-2222-3333-444444444444'
  const B = '2b02bbbb-1111-2222-3333-444444444444'
  const DUE = NOW - 60_000
  const store = new Map([
    ['sess:' + A, raw({ repo: 'repo-f', branch: 'main', state: 'working', act: NOW - 120_000 })],
    ['sess:' + B, raw({ repo: 'repo-g', branch: 'lane/merge-fix-thing', state: 'waiting', act: NOW - 120_000 })],
    ['intercom:m1', msgRow({ recipients: [A, B], at: DUE, due: DUE })],
    ['ack:m1:' + A, { state: 'queued', at: DUE }],
    ['ack:m1:' + B, { state: 'refused', at: DUE }],
  ])
  const text = (await icCmd(await icHost({ store }), '')).text
  const lines = text.split('\n')
  const aRow = '      1a01 ' + 'queued'.padEnd(15) + 'active 2m ago main'
  const bRow = '      2b02 ' + 'refused'.padEnd(15) + 'active 2m ago lane/merge-fix-thing'
  assert.ok(lines.includes(aRow), `no row ${JSON.stringify(aRow)}: ${JSON.stringify(lines)}`)
  assert.ok(lines.includes(bRow), `no row ${JSON.stringify(bRow)}: ${JSON.stringify(lines)}`)
  same(rowsOver(text), [], 'rows over 60 characters')
})

await test('intercom preview: a skip id that no open session has says No open session has the id, and drops the 0 open sessions row', async () => {
  const lines = (await filterPreview('skip:d0d0')).split('\n')
  assert.ok(lines.includes('No open session has the id d0d0.'), `no No open session has the id d0d0. row: ${JSON.stringify(lines)}`)
  assert.ok(!lines.some(l => l.startsWith('0 open session')), `a 0 open sessions row is still shown: ${JSON.stringify(lines)}`)
})

await test('intercom confirm: a filtered message says 2 sessions match., and due later also says Sessions that open later do not get it.', async () => {
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'in 30m to repo:repo-b wifi cuts off soon')
  const lines = (await icCmd(h, 'confirm')).text.split('\n')
  assert.ok(lines.includes('2 sessions match.'), `no 2 sessions match. row: ${JSON.stringify(lines)}`)
  assert.ok(lines.includes('Sessions that open later do not get it.'), `no Sessions that open later row: ${JSON.stringify(lines)}`)
})

await test('intercom confirm: a draft whose filter matches no session at confirm says The draft stays., then To drop it, type: and /intercom cancel on its own row', async () => {
  const store = FSESS()
  const h = await icHost({ store })
  await icCmd(h, 'to repo:repo-b wifi cuts off soon')
  for (const k of [...store.keys()]) if (k.startsWith('sess:')) store.delete(k)
  const lines = (await icCmd(h, 'confirm')).text.split('\n')
  const at = lines.indexOf('The draft stays.')
  assert.ok(at >= 0, `no The draft stays. row: ${JSON.stringify(lines)}`)
  same(lines.slice(at + 1).filter(l => l !== ''), ['To drop it, type:', '/intercom cancel'], 'the rows after The draft stays.')
})

await test('intercom text: <, quotes, //, and a newline reach the recipient exactly as typed', async () => {
  const text = 'Wifi <down> "at 7" // not a comment\nsecond line'
  const { r, store } = await icSeed({ text })
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts to the recipient')
  assert.ok(icSent(r)[0].includes(text), `the prompt changes the text: ${icSent(r)[0]}`)
})

await test('intercom text: a very long text reaches the recipient whole, or cut with a stated cut the prompt shows', async () => {
  const FULL = 'Power dips for a while. '.repeat(250) + 'END'
  const { r, store } = await icSeed({ text: FULL })
  await tickBeat(r)
  same(icSent(r).length, 1, 'prompts to the recipient')
  const p = icSent(r)[0]
  const whole = p.includes(FULL)
  const cut = /\bcut\b/i.test(p) && p.includes(FULL.slice(0, 100))
  assert.ok(whole || cut, `the text is neither whole nor cut with a stated cut (${p.length} characters in the prompt)`)
})

// ---- the load brake at a session start (rule load-brake): start_session and start_lane are refused on a Full machine.
// Each load check runs the real Python the mod passes, with the hooks folder's read_load() patched, so no case reads the
// machine or assumes what the Python prints. Its guard.log goes to a temp config folder.
const HOOKS_DIR = fileURLToPath(new URL('../../hooks', import.meta.url))
const LOAD_TOOLS = ['mcp__ccd_session__start_session', LANE_START_TOOL]
const reading = (memory, diskFree) => `b.read_load = lambda: {"brake_mode": "normal", "memory_pct": ${memory}, "disk_free_gb": ${diskFree}, "disk_total_gb": 1000.0}`
const FULL = reading('100.0', '1.0') // over the memory point and under the disk floor
const NOT_FULL = reading('1.0', '500.0')
const boom = target => `def boom(*a, **k): raise RuntimeError("patched to fail")\n${target} = boom`
const isLoadCheck = argv => argv.some(x => String(x).includes('load_hit'))
const loadChecks = h => h.pythonCalls.filter(isLoadCheck)
const interpreters = h => loadChecks(h).map(a => a[0])
async function withLoad(fn) {
  const { spawnSync } = await import('node:child_process')
  const { existsSync, mkdtempSync, readFileSync, rmSync } = await import('node:fs')
  const { tmpdir } = await import('node:os')
  const { join } = await import('node:path')
  const cfg = mkdtempSync(join(tmpdir(), 'sb-load-'))
  const env = { ...process.env, CLAUDE_CONFIG_DIR: cfg }
  delete env.CLAUDE_CODE_REMOTE // a cloud session brakes no session start
  // A start's records are read with git: no caller's git setting reaches a fixture repository.
  delete env.GIT_DIR
  delete env.GIT_WORK_TREE
  Object.assign(env, { GIT_CONFIG_GLOBAL: join(cfg, 'gitconfig'), GIT_CONFIG_NOSYSTEM: '1' })
  // python(patch, other): the fake host's process runner. A load check runs for real under `patch`; any other call is `other`'s.
  const said = [] // each load check's stderr
  const python = (patch, other = PYOK) => argv => {
    if (!isLoadCheck(argv)) return other(argv)
    const at = argv.indexOf('-c')
    // The patched modules are imported ahead, then the folder leaves sys.path: the mod's Python must put it back itself,
    // or on a real run its imports fail with no marker. The mod's hooks argument is the fake home's, so it maps to the repo's.
    const prelude = ['import sys, atexit', `HOOKS = ${JSON.stringify(HOOKS_DIR)}`, 'sys.path.append(HOOKS)', 'import guard_core as g, guard_load_brake as b, override', patch,
      'sys.path[:] = [p for p in sys.path if p != HOOKS]', 'atexit.register(lambda: sys.stderr.write("hooks-on-path\\n" if HOOKS in sys.path else "hooks-not-on-path\\n"))'].join('\n')
    const rest = argv.slice(at + 2).map(a => (a === '/home/u/.claude/hooks' ? HOOKS_DIR : a))
    const r = spawnSync(process.platform === 'win32' ? 'python' : 'python3', ['-I', '-B', '-c', prelude + '\n' + argv[at + 1], ...rest], { cwd: cfg, env, encoding: 'utf8' })
    said.push(r.stderr)
    return { exitCode: r.status, stdout: r.stdout, stderr: r.stderr }
  }
  const log = () => (existsSync(join(cfg, 'guard.log')) ? readFileSync(join(cfg, 'guard.log'), 'utf8').trim().split('\n').map(l => l.split('\t')) : [])
  const host = async (patch, opts = {}) => {
    const h = await start({ python: python(patch), env: { HOME: '/home/u' }, ...opts })
    await fire(h, 'session.start', {})
    return h
  }
  try { await fn({ host, python, log, said, cfg, env }) } finally { rmSync(cfg, { recursive: true, force: true }) }
}
const expectLoadRefused = (r, why) => {
  assert.ok(r.refused, `${why}: expected a refusal, the call ran`)
  assert.match(r.why, /load-brake/, `${why}: the refusal does not name rule load-brake`)
}

await test('load brake: a Full machine refuses start_session and start_lane before they run, and checks no other tool', () => withLoad(async ({ host, log }) => {
  const h = await host(FULL)
  for (const tool of LOAD_TOOLS) {
    const before = loadChecks(h).length
    const r = await attempt(h, tool)
    expectLoadRefused(r, tool)
    assert.match(r.why, /machine is full/i, `${tool}: the refusal does not give the reason`)
    assert.match(r.why, /override load-brake/, `${tool}: the refusal does not offer the override`)
    same(loadChecks(h).length - before, 1, `${tool}: load checks`)
    same(h.pythonOpts[h.pythonCalls.findLastIndex(isLoadCheck)].timeoutMs, 10_000, `${tool}: the load check's timeout`)
    assert.ok(log().some(f => f[1] === tool && f[2] === 'deny' && f.includes('load-brake')), `${tool}: no load-brake deny line in guard.log under this tool name`)
  }
  const quiet = h.pythonCalls.length
  for (const tool of ['mcp__claude-code-remote__create_session', 'Bash', 'Agent']) expectRuns(await attempt(h, tool, { command: 'ls' }), `${tool} on a Full machine`)
  same(h.pythonCalls.length - quiet, 0, 'processes started for tools the load check does not cover')
}))

await test('load brake: the load check comes after the usage brake, and a start the usage-brake override lifts is still refused on a Full machine', () => withLoad(async ({ host, python }) => {
  const h = await host(FULL, { python: python(FULL, brakePy(false)) })
  await measure(h, [win('seven_day', 85)])
  expectRefused(await attempt(h, LOAD_TOOLS[0]), 'start_session at 85% usage, not lifted')
  same(loadChecks(h).length, 0, 'load checks for a start the usage brake refuses')
  h.python = python(FULL, brakePy(true))
  expectLoadRefused(await attempt(h, LOAD_TOOLS[0]), 'start_session at 85% usage, lifted, on a Full machine')
}))

await test('load brake: on a machine that is not Full each start runs after one load check', () => withLoad(async ({ host, said }) => {
  const h = await host(NOT_FULL)
  for (const tool of LOAD_TOOLS) expectRuns(await attempt(h, tool), tool)
  same(interpreters(h), ['python3', 'python3'], 'load checks')
  for (const err of said) assert.match(err, /hooks-on-path/, `the load check's Python does not add the hooks folder itself, or failed: ${err.slice(-200)}`)
}))

await test('load brake: the owner\'s load-brake override lifts a Full refusal', () => withLoad(async ({ host, log }) => {
  const lift = `override.take = lambda sid, agent, at, rule=None, **k: override.LIFTED if sid == "${ID}" and rule == "load-brake" else None`
  const h = await host(FULL + '\n' + lift)
  expectRuns(await attempt(h, LOAD_TOOLS[0]), 'start_session under the override')
  same(loadChecks(h).length, 1, 'load checks')
  assert.ok(log().some(f => f[1] === LOAD_TOOLS[0] && f[2] !== 'deny' && f.includes('load-brake')), 'the lifted start has no guard.log line, or one that says deny')
  // A one-act override: a marker file makes the first take the only lift. It covers one start_lane call, the inner
  // start_session included, on a host that raises one and on a host that raises none.
  const once = marker => `def take(sid, agent, at, rule=None, **k):
    if sid != "${ID}" or rule != "load-brake": return None
    try: open("${marker}", "x").close()
    except FileExistsError: return None
    return override.LIFTED
override.take = take`
  for (const innerStart of [true, false]) {
    const where = innerStart ? 'with an inner start_session call' : 'with no inner call'
    const one = await host(FULL + '\n' + once('spent-' + innerStart), { innerStart })
    expectRuns(await attempt(one, LANE_START_TOOL), `start_lane under a one-act override, ${where}`)
    expectLoadRefused(await attempt(one, APP_START_TOOL), `a direct start_session after that start_lane, ${where}`)
  }
}))

await test('load brake: a load read that fails lets the start run, with no second interpreter', () => withLoad(async ({ host }) => {
  const h = await host(boom('b.read_load'))
  expectRuns(await attempt(h, LOAD_TOOLS[0]), 'start_session with an unreadable load')
  same(interpreters(h), ['python3'], 'load checks')
}))

await test('load brake: on a Full machine a failed override or log step still refuses', () => withLoad(async ({ host }) => {
  const faults = [
    ['the override read raises', boom('override.take')],
    ['the log write raises', boom('g.record')],
    // The process dies with nothing flushed after the fact: only a marker already flushed survives.
    ['python dies in the override read', 'import os\noverride.take = lambda *a, **k: os._exit(1)'],
  ]
  for (const [why, fault] of faults) {
    const h = await host(FULL + '\n' + fault)
    expectLoadRefused(await attempt(h, LOAD_TOOLS[0]), why)
    same(interpreters(h), ['python3'], `${why}: load checks`)
  }
}))

await test('load brake: python is tried when python3 does not start or exits nonzero, and no answer lets the start run', () => withLoad(async ({ host, python }) => {
  const real = python(FULL)
  const noStart = () => { throw Object.assign(new Error('spawn python3 ENOENT'), { code: 'ENOENT' }) }
  const nonzero = () => ({ exitCode: 9009, stdout: '', stderr: 'not found' })
  const timedOut = () => { throw new Error('process timed out') }
  for (const [why, python3] of [['python3 does not start', noStart], ['python3 exits nonzero', nonzero]]) {
    const h = await host(FULL, { python: argv => (argv[0] === 'python3' && isLoadCheck(argv) ? python3() : real(argv)) })
    expectLoadRefused(await attempt(h, LOAD_TOOLS[0]), why)
    same(interpreters(h), ['python3', 'python'], `${why}: interpreters`)
  }
  for (const [why, dead] of [['neither interpreter starts', noStart], ['the load check times out', timedOut]]) {
    const h = await host(FULL, { python: argv => (isLoadCheck(argv) ? dead() : PYOK()) })
    expectRuns(await attempt(h, LOAD_TOOLS[0]), why)
    assert.ok(loadChecks(h).length >= 1, `${why}: no load check was tried`)
  }
}))
// ---- the start checks at a desktop session start: start_session and start_lane are refused for a lane start with no
// `Lane brief:` line, a lane start that hands its merge away, and a Step or Ruling line that names nothing. They run in the
// load check's own Python, on a machine that is not Full unless a case says so.
const NO_BRIEF = 'lane-start-no-brief-line'
const MERGE_AWAY = 'lane-start-merge-away'
const DEAD_NAME = 'brief-dead-name'
const AWAY = 'After the coordinator merges the fix PR, rebase your branch.'
const BRIEF_LINE = 'Grant: none\nLane brief: prune-rows. Topic: rows.'
const startWith = (h, tool, prompt, more = {}) => attempt(h, tool, { ...(prompt === undefined ? {} : { prompt }), ...more })
const refusedFor = (r, rules, why) => {
  assert.ok(r.refused, `${why}: expected a refusal, the call ran`)
  for (const rule of rules) assert.ok(r.why.includes(rule), `${why}: the refusal does not name ${rule}: ${r.why.slice(0, 300)}`)
}

await test('start checks: a lane start with no Lane brief line is refused', () => withLoad(async ({ host, log }) => {
  const h = await host(NOT_FULL)
  for (const tool of LOAD_TOOLS) {
    for (const prompt of ['You are the lane for the row sweep.\nPrune the rows.', 'Grant: none\nYou are a lane. Prune the rows.', 'Role: lane\nPrune the rows.']) {
      const r = await startWith(h, tool, prompt)
      refusedFor(r, [NO_BRIEF], `${tool}: ${prompt.split('\n')[0]}`)
      assert.ok(!r.why.includes(MERGE_AWAY), `${tool}: the refusal names a rule that is not broken`)
      assert.ok(!r.why.includes('bin/lane-start'), `${tool}: the refusal points at the cloud helper: ${r.why.slice(0, 300)}`)
      assert.ok(r.why.includes('override ' + NO_BRIEF), `${tool}: the refusal does not offer the override: ${r.why.slice(-200)}`)
    }
    assert.ok(log().some(f => f[1] === tool && f[2] === 'deny' && f.includes(NO_BRIEF)), `${tool}: no deny line in guard.log`)
  }
}))

await test('start checks: a lane start that hands its merge away is refused', () => withLoad(async ({ host }) => {
  const h = await host(NOT_FULL)
  for (const tool of LOAD_TOOLS) {
    for (const [why, prompt] of [
      ['a lane by its brief line', `${BRIEF_LINE}\nPrune the rows.\nAsk the coordinator to merge it.`],
      ['a lane that names itself and has a brief line', `You are the lane for rows.\nLane brief: prune-rows. Topic: rows.\n${AWAY}`],
    ]) {
      const r = await startWith(h, tool, prompt)
      refusedFor(r, [MERGE_AWAY], `${tool}: ${why}`)
      assert.ok(!r.why.includes(NO_BRIEF), `${tool}: ${why}: the refusal names a rule that is not broken`)
    }
  }
}))

await test('start checks: both lane rules are listed at once, and each has its own override', () => withLoad(async ({ host }) => {
  const prompt = `You are the lane for rows.\n${AWAY}`
  const h = await host(NOT_FULL)
  for (const tool of LOAD_TOOLS) {
    const r = await startWith(h, tool, prompt)
    refusedFor(r, [NO_BRIEF, MERGE_AWAY], tool)
    // The mod cuts a refusal at 600 characters: a whole one ends before the cut.
    const deny = JSON.parse(r.why).deny
    assert.ok(deny.length < 600, `${tool}: the refusal reaches the 600-character cut: ${deny.slice(-120)}`)
  }
  const lifts = rules => `override.take = lambda sid, agent, at, rule=None, *a, **k: override.LIFTED if sid == "${ID}" and rule in ${JSON.stringify(rules)} else None`
  const one = await host(NOT_FULL + '\n' + lifts([NO_BRIEF]))
  refusedFor(await startWith(one, APP_START_TOOL, prompt), [MERGE_AWAY], 'the first rule lifted')
  const two = await host(NOT_FULL + '\n' + lifts([NO_BRIEF, MERGE_AWAY]))
  expectRuns(await startWith(two, APP_START_TOOL, prompt), 'both rules lifted')
}))

await test('start checks: one start_lane is judged once, its inner start_session not again', () => withLoad(async ({ host }) => {
  const once = `def take(sid, agent, at, rule=None, *a, **k):
    if rule != "${NO_BRIEF}": return None
    try: open("spent", "x").close()
    except FileExistsError: return None
    return override.LIFTED
override.take = take`
  const prompt = 'You are the lane for rows.\nPrune the rows.'
  const h = await host(NOT_FULL + '\n' + once, { innerStart: true })
  expectRuns(await startWith(h, LANE_START_TOOL, prompt), 'start_lane under a one-act override')
  same(loadChecks(h).length, 1, 'checks for one start_lane')
  refusedFor(await startWith(h, APP_START_TOOL, prompt), [NO_BRIEF], 'a direct start_session after it')
}))

await test('start checks: a start that breaks no rule runs', () => withLoad(async ({ host }) => {
  const h = await host(NOT_FULL)
  const passes = [
    ['a plain request', 'Walk me through the deferred list'],
    ['a batch runner', 'You are the Degen batch runner (merges lane PRs). Run the batch.'],
    ['a helper of a lane', 'You are the cloud helper of lane X. Run its tests.'],
    ['a standing role', `Coordinator brief: run the repo.\n${AWAY}`],
    ['a start that is no lane', `Not a lane: a side session.\nPush to: none\n${AWAY}`],
    ['a merge order on a start that is no lane', AWAY],
    ['a lane named on a later line only', 'Read the handoff.\nYou are the lane for rows.'],
    ['a lane with its brief line', `${BRIEF_LINE}\nPrune the rows and merge your own pull request.`],
    ['a lane that names itself and has a brief line', 'You are the lane for rows.\nLane brief: prune-rows. Topic: rows.\nPrune the rows.'],
    ['no roadmap step', 'Step: none\nPrune the rows.'],
    ['no prompt', undefined],
  ]
  for (const tool of LOAD_TOOLS) {
    for (const [why, prompt] of passes) expectRuns(await startWith(h, tool, prompt), `${tool}: ${why}`)
    expectRuns(await attempt(h, tool, { proposal_id: 'task_1' }), `${tool}: a proposal_id start`)
  }
}))

// Two repositories with a record branch each, both fetched from a bare origin of their own: `here` is the caller's and holds
// the step caller-step, `there` is the start's and holds other-step and the ruling own-real-ruling. The records shared by
// every repo are the start's repository's, through the rules file's pointer, so no case reads a checkout of this machine.
async function recordRepos(cfg, env) {
  const { spawnSync } = await import('node:child_process')
  const { mkdirSync, realpathSync, writeFileSync } = await import('node:fs')
  const { dirname, join } = await import('node:path')
  const root = realpathSync(cfg)
  const git = (where, ...args) => {
    const r = spawnSync('git', ['-C', where, '-c', 'user.name=t', '-c', 'user.email=t@t.test', ...args], { env, encoding: 'utf8' })
    assert.equal(r.status, 0, `fixture setup: git ${args[0]} failed: ${r.stderr}`)
  }
  const put = (where, path, text) => { mkdirSync(dirname(join(where, path)), { recursive: true }); writeFileSync(join(where, path), text) }
  const repo = (name, records) => {
    const at = join(root, name)
    const bare = join(root, name + '.git')
    mkdirSync(at)
    git(root, 'init', '-q', '--bare', bare)
    git(at, 'init', '-q')
    git(at, 'checkout', '-q', '-b', 'main')
    put(at, 'README.md', name + '\n')
    git(at, 'add', '-A')
    git(at, 'commit', '-q', '-m', 'main')
    git(at, 'checkout', '-q', '-b', 'roadmap')
    for (const [path, value] of Object.entries(records)) put(at, path, JSON.stringify(value))
    git(at, 'add', '-A')
    git(at, 'commit', '-q', '-m', 'records')
    git(at, 'checkout', '-q', 'main')
    git(at, 'config', `url.${bare}.insteadOf`, `https://github.com/octo/${name}.git`)
    git(at, 'remote', 'add', 'origin', `https://github.com/octo/${name}.git`)
    git(at, 'push', '-q', 'origin', 'main', 'roadmap')
    git(at, 'fetch', '-q', 'origin')
    put(at, '.claude/layout-extras.json', JSON.stringify({ kinds: {}, roadmap: { github: 'octo/' + name } }))
    return { at, bare }
  }
  const step = { title: 'A step', status: 'ready' }
  const here = repo('here', { 'roadmap/data/steps/caller-step.json': step })
  const there = repo('there', {
    'roadmap/data/steps/other-step.json': step,
    'roadmap/rulings/own-real-ruling.json': { id: 'own-real-ruling', at: '2026-12-01T10:00:00-06:00', ruling: 'keep it', source: 'owner', status: 'open' },
  })
  writeFileSync(join(cfg, 'CLAUDE.md'), `@${there.at}/CLAUDE.md\n`)
  return { here, there, inHere: { cwd: here.at, repoRoot: here.at } }
}

await test('start checks: a dead Step or Ruling line is refused, judged in the folder of the start', () => withLoad(async ({ host, cfg, env }) => {
  const { there, inHere } = await recordRepos(cfg, env)
  const h = await host(NOT_FULL, inHere)
  const at = { cwd: there.at }
  expectRuns(await startWith(h, APP_START_TOOL, 'Step: other-step\nPrune the rows.', at), 'a step of the repository of the start')
  expectRuns(await startWith(h, APP_START_TOOL, 'Ruling: own-real-ruling\nPrune the rows.', at), 'a ruling of the repository of the start')
  for (const [line, dead, closest] of [
    ['Step: othr-step', 'othr-step', 'other-step'],
    ['Step: caller-step', 'caller-step', 'other-step'], // the caller's folder holds it, the start's does not
    ['Ruling: own-real-rulin', 'own-real-rulin', 'own-real-ruling'],
  ]) {
    const r = await startWith(h, APP_START_TOOL, `${line}\nPrune the rows.`, at)
    refusedFor(r, [DEAD_NAME, dead, closest], line)
  }
}))

await test('start checks: a fetch or a read that fails lets the start run', () => withLoad(async ({ host, cfg, env }) => {
  const { rmSync } = await import('node:fs')
  const { there, inHere } = await recordRepos(cfg, env)
  const h = await host(NOT_FULL, inHere)
  expectRuns(await startWith(h, APP_START_TOOL, 'Step: no-such-step', { cwd: cfg }), 'a start folder that is no repository')
  rmSync(there.bare, { recursive: true, force: true })
  expectRuns(await startWith(h, APP_START_TOOL, 'Step: no-such-step', { cwd: there.at }), 'a fetch that fails')
}))

await test('start checks: a check that cannot run never silences another, and leaves a note', () => withLoad(async ({ host, cfg, env }) => {
  const { there, inHere } = await recordRepos(cfg, env)
  const at = { cwd: there.at }
  const lane = 'You are the lane for rows.\nStep: no-such-step'
  const noRecords = 'sys.path.append(HOOKS + "/../lint")\nimport ruled_store\n' + boom('ruled_store.step_slugs')
  const noLoad = await host(boom('b.read_load'), inHere)
  refusedFor(await startWith(noLoad, APP_START_TOOL, lane, at), [NO_BRIEF], 'the load read fails')
  const noNames = await host(NOT_FULL + '\n' + noRecords, inHere)
  refusedFor(await startWith(noNames, APP_START_TOOL, lane, at), [NO_BRIEF], 'the record read fails')
  const full = await host(FULL + '\n' + noRecords, inHere)
  expectLoadRefused(await startWith(full, APP_START_TOOL, 'Step: no-such-step', at), 'the record read fails on a Full machine')
  const before = noNames.logs.length
  expectRuns(await startWith(noNames, APP_START_TOOL, 'Walk me through the list', at), 'a start with no name to check')
  same(noNames.logs.length, before, 'notes for a start with no name to check')
  expectRuns(await startWith(noNames, APP_START_TOOL, 'Step: no-such-step', at), 'a dead name the record read cannot judge')
  assert.ok(noNames.logs.length > before, 'the start whose name was not checked left no note')
}))
// ---- the /intercom pane (docs/design/intercom-pane-notes.md, direction Message first; mockup intercom-pane-a.html). The cases
// read the words, colours and Buttons the pane draws, and name no Button key. The prompt box holds the bare text, not the
// mockup's "Message from" line (decision intercom).
const IC_PANE = 'session-board-intercom'
const icTree = (h, bodyColumns = 80, surface = 'terminal') => chain(h, 'ui.render', { surface, component: 'Pane', requestId: IC_PANE, bodyColumns }, async () => null)
const drawn = async (h, why) => { const t = await icTree(h); assert.ok(t, `${why}: the intercom pane is not drawn`); return t }
const words = n => (typeof n === 'string' || typeof n === 'number' ? String(n) : Array.isArray(n) ? n.map(words).join('') : n && n.props ? words(n.props.label ?? '') + words(n.props.children ?? '') : '')
// Every string the pane shows: each Text, and each Button's label.
const shown = tree => kids(tree).flatMap(n => (n.name === 'Text' ? [words(n.props.children)] : n.name === 'Button' && n.props.label ? [String(n.props.label)] : []))
const icShown = async (h, why) => shown(await drawn(h, why)).join('\n')
const textNode = (tree, want) => kids(tree).find(n => n.name === 'Text' && words(n.props.children) === want)
const buttonWith = (tree, ...parts) => buttons(tree).find(b => parts.every(p => words(b).includes(p)))
const press = async b => { await b.props.onPress(); await settle() }
const has = (text, want, why) => assert.ok(text.includes(want), `${why}: the pane does not show ${JSON.stringify(want)}: ${JSON.stringify(text)}`)
const lacks = (text, want, why) => assert.ok(!text.includes(want), `${why}: the pane shows ${JSON.stringify(want)}: ${JSON.stringify(text)}`)
const opensOf = h => h.opened.filter(o => o.id === IC_PANE).length
const GLYPH = { refused: ['\u00D7', 'error'], 'not reached': ['\u25CB', 'warning'], 'may be queued': ['\u25D0', 'warning'], queued: ['\u25CF', 'suggestion'], 'not due yet': ['\u25CC', 'subtle'] }
// A message late by six minutes, with one session in each state that a due message has, and one closed session.
const MIXED = () => {
  const DUE = NOW - 360_000
  return new Map([
    ...FSESS(),
    ['intercom:m1', msgRow({ at: DUE - 480_000, due: DUE, recipients: [OTHER, ALT, THIRD, NOMOD, '99999999-1111-2222-3333-444444444444'] })],
    ['ack:m1:' + OTHER, { state: 'queued', at: DUE + 120_000 }],
    ['ack:m1:' + ALT, { state: 'sending', at: DUE }],
    ['ack:m1:' + THIRD, { state: 'refused', at: DUE }],
  ])
}
// The top-level block of the pane that shows `want`: a child of the pane's own column.
const blockWith = (tree, want) => childrenOf(tree).find(n => shown(n).includes(want))
const boxesOf = tree => kids(tree).filter(n => n.name === 'Box')
// A fixed-width column that may shrink wraps its text on a narrow dock.
function fixedColumnsHold(tree, why) {
  const fixed = boxesOf(tree).filter(n => n.props.width !== undefined && !n.props.flexGrow)
  assert.ok(fixed.length, `${why}: no fixed-width column`)
  same(fixed.filter(n => n.props.flexShrink !== 0).map(n => [n.props.width, shown(n)]), [], `${why}: fixed-width columns without flexShrink 0`)
}
// gap and padding md: sm and xs draw no row.
function spacedMd(tree, card, why) {
  same(tree.props.gap, 'md', `${why}: the gap of the pane`)
  same(blockWith(tree, card)?.props.gap, 'md', `${why}: the gap of the card`)
  same(boxesOf(tree).filter(n => n.props.borderStyle && n.props.padding !== 'md').map(shown), [], `${why}: bordered boxes without padding md`)
}
const paneOn = async (store, opts = {}) => { const h = await icHost({ store, ...opts }); await icCmd(h, ''); return h }

// ---- /intercom pane controls (docs/design/intercom-pane-controls-notes.md, mockup intercom-pane-controls.html). The cases find a
// Button by the words it shows, and name no Button key.
const btnOf = (tree, label) => buttons(tree).find(b => (label instanceof RegExp ? label.test(words(b)) : words(b) === label))
const btn = async (h, label) => {
  const tree = await drawn(h, String(label))
  const b = btnOf(tree, label)
  assert.ok(b, `no ${label} Button: ${JSON.stringify(buttons(tree).map(words))}`)
  return b
}
const tap = async (h, label) => press(await btn(h, label))
const PICK = /^(Pick|\u2713 Picked)$/
// The Pick Button of one repo: the innermost box that names the repo and holds one Pick Button.
const pickOf = (tree, repo) => {
  const box = boxesOf(tree).filter(n => shown(n).some(t => t.includes(repo + ' (') || t === repo) && buttons(n).filter(b => PICK.test(words(b))).length === 1).pop()
  return box && buttons(box).find(b => PICK.test(words(b)))
}
const tapPick = async (h, repo) => { const b = pickOf(await drawn(h, repo), repo); assert.ok(b, `no Pick Button for ${repo}`); await press(b) }
const openRepo = async (h, repo) => tap(h, new RegExp('^\u25B8 ' + repo + ' \\('))
const YES = /^Yes\b/
// The bordered box that holds Send.
const sendBox = tree => boxesOf(tree).find(n => n.props.borderStyle && btnOf(n, 'Send'))
const termsOf = h => { const f = icDraft(h)?.filter; return f ? lib.parseFilter(f) : { repos: [], states: [], windows: [], skips: [] } }
const paneDraft = async (args = 'wifi cuts off soon', store = FSESS(), opts = {}) => {
  const h = await icHost({ store, ...opts })
  await icCmd(h, args)
  await drawn(h, args)
  return h
}
const msgKeys = h => icMsgIds(h.store)
const dump = h => JSON.stringify([[...h.store].filter(([k]) => /^(intercom|ackf?:)/.test(k)), h.submitted])
const UNATTENDED = 'This session runs unattended, so it cannot send.'

await test('intercom pane open: a bare /intercom and each draft write open the pane beside the same text reply; a refused draft, confirm and cancel open none', async () => {
  const h = await icHost({ store: FSESS() })
  const list = (await icCmd(h, '')).text
  same(opensOf(h), 1, 'panes opened by a bare /intercom')
  has(list, 'Intercom reaches local sessions only.', 'the text reply')
  const draft = (await icCmd(h, 'wifi cuts off soon')).text
  same(opensOf(h), 2, 'panes opened once a draft is written')
  has(draft, '/intercom confirm', 'the draft reply')
  const other = await icHost({ store: FSESS() })
  await icCmd(other, 'at 25:00 wifi')
  await icCmd(other, 'to repo:nope wifi')
  await icCmd(other, 'wifi', { kind: 'plugin' })
  await icCmd(other, 'confirm')
  await icCmd(other, 'cancel')
  same(opensOf(other), 0, 'panes opened by refusals, a confirm and a cancel')
  await icCmd(other, 'wifi')
  const at = opensOf(other)
  await icCmd(other, 'confirm')
  await icCmd(other, 'wifi')
  await icCmd(other, 'cancel')
  same(opensOf(other), at + 1, 'panes opened by a confirm, a draft and a cancel: the draft alone')
})

await test('intercom pane redraw: confirm and cancel redraw an open pane, which then shows the new state', async () => {
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'wifi cuts off soon')
  has(await icShown(h, 'draft'), 'Draft', 'the draft')
  let before = h.redraws
  await icCmd(h, 'confirm')
  assert.ok(h.redraws > before, 'confirm asked for no redraw of the open pane')
  const saved = await icShown(h, 'after confirm')
  has(saved, 'From repo-a', 'after confirm')
  lacks(saved, '/intercom confirm', 'after confirm')
  const c = await icHost({ store: FSESS() })
  await icCmd(c, 'wifi cuts off soon')
  await drawn(c, 'draft')
  before = c.redraws
  await icCmd(c, 'cancel')
  assert.ok(c.redraws > before, 'cancel asked for no redraw of the open pane')
  has(await icShown(c, 'after cancel'), 'No messages yet.', 'after cancel')
})

await test('intercom pane redraw: a clear or a resume redraws the open pane, which then shows no draft', async () => {
  for (const reason of ['clear', 'resume']) {
    const h = await icHost({ store: FSESS() })
    await icCmd(h, 'wifi cuts off soon')
    has(await icShown(h, reason), 'wifi cuts off soon', `${reason}: the draft before`)
    h.fake = true // the rebind timer never fires
    const before = h.redraws
    await fire(h, 'session.end', { sessionId: ID, reason })
    assert.ok(h.redraws > before, `${reason}: no redraw of the open pane`)
    h.sid = NEW_ID
    lacks(await icShown(h, `${reason}: after`), 'wifi cuts off soon', `${reason}: the draft after`)
  }
})

// Redraws one beat asks of an open, drawn pane that holds this message and ack.
async function beatRedraws(msg, ack) {
  const store = new Map([...FSESS(), ['intercom:m1', msg], ...(ack ? [['ack:m1:' + OTHER, ack]] : [])])
  const h = await paneOn(store)
  await drawn(h, 'before the beat')
  const before = h.redraws
  await tickBeat(h)
  return h.redraws - before
}
const PAST = NOW - 600_000

await test('intercom pane beat: a message not yet due redraws the open pane on a beat, and one every session has answered does not', async () => {
  same(await beatRedraws(msgRow({ at: PAST, due: PAST }), { state: 'queued', at: PAST }), 0, 'control: redraws for a queued message')
  assert.ok((await beatRedraws(msgRow({ due: NOW + 1_800_000, recipients: [] }), null)) > 0, 'a message not yet due, with no session listed, got no redraw')
})

await test('intercom pane beat: an ack stuck at sending does not redraw the open pane on each beat', async () => {
  same(await beatRedraws(msgRow({ at: PAST, due: PAST }), { state: 'sending', at: PAST }), 0, 'redraws on a beat for an ack stuck at sending')
})

await test('intercom pane draft: the bare prompt in a box, the due time, the line to type, the state and activity picks, Send, then the repos closed; no Message from line', async () => {
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'wifi cuts off soon')
  const tree = await drawn(h, 'draft')
  const texts = shown(tree)
  const all = texts.join('\n')
  for (const want of ['Draft', 'Nothing goes out until you press Send, then Yes.', 'Each session gets this prompt:', 'Due now.', 'To change the words or the time, type:', 'State', 'Active', '4 of 4 open sessions get it.', 'Every repo gets it. Pick one or more to narrow it.', 'repo-b (2)', 'repo-c (1)', 'repo-d (1)', 'It reaches local sessions only.', checkRow()]) has(all, want, 'draft')
  for (const no of ['Message from', '/intercom confirm', 'bbbb', 'Sessions open at the due time']) lacks(all, no, 'draft')
  spacedMd(tree, 'Nothing goes out until you press Send, then Yes.', 'draft')
  same(textNode(tree, '/intercom <text>')?.props.bold, true, 'bold on the line to type')
  const heads = buttons(tree).filter(b => /repo-[bcd] \(/.test(words(b)))
  same(heads.map(b => b.props.plain), [true, true, true], 'plain on the repo header Buttons')
  const boxed = kids(tree).filter(n => n.name === 'Box' && n.props.borderStyle).map(n => shown(n))
  assert.ok(boxed.some(b => b.includes('wifi cuts off soon')), `no bordered box holds the bare text as one Text: ${JSON.stringify(boxed)}`)
  same(buttons(tree).filter(b => b.props.variant === 'primary').map(words), ['Send'], 'the filled Buttons')
  const order = ['wifi cuts off soon', '/intercom <text>', 'Send\n', 'repo-b (2)'].map(w => all.indexOf(w, w === 'Send\n' ? all.indexOf('open sessions get it.') : 0))
  assert.ok(order.every((v, i) => v >= 0 && (i === 0 || v > order[i - 1])), `the order is not prompt, typed line, Send, repos: ${order}`)
  const boldHead = b => kids(b.props.children).some(n => n.name === 'Text' && n.props.bold === true && /repo-[bcd] \(/.test(words(n.props.children)))
  assert.ok(heads.every(boldHead), 'a repo header Button has no bold Text child')
  await openRepo(h, 'repo-b')
  // A share of the row (20% and 80%) may wrap inside itself. A column sized in cells may not shrink.
  const cells = boxesOf(await drawn(h, 'open group')).filter(n => typeof n.props.width === 'number' && !n.props.flexGrow)
  assert.ok(cells.length, 'no column sized in cells in an open group')
  same(cells.filter(n => n.props.flexShrink !== 0).map(n => [n.props.width, shown(n)]), [], 'cell columns without flexShrink 0')
})

await test('intercom pane draft: a filtered draft shows its picks and counts; a wind-down draft adds the safe-stop line', async () => {
  const h = await icHost({ store: FSESS() })
  const tree = await withTz('UTC', async () => {
    await icCmd(h, 'in 30m to repo:repo-b,repo:repo-d,active:1h wifi cuts off soon')
    return drawn(h, 'filtered draft')
  })
  const all = shown(tree).join('\n')
  for (const want of ['2 of 4 open sessions get it.', '1 left out: no activity time.', 'Sessions that open later do not get it.', '08:30 today', '\u2713 Within 1h', 'That starts a new draft, and the picks start over.']) has(all, want, 'filtered draft')
  same(buttons(tree).filter(b => words(b) === '\u2713 Picked').length, 2, 'picked repos')
  lacks(all, 'repo:repo-b', 'the raw filter token')
  const SAFE = 'Then the /safe-stop text, so each session runs a safe stop.'
  lacks(all, SAFE, 'a plain draft')
  const w = await icHost({ store: FSESS() })
  await icCmd(w, 'wind down wifi cuts off soon')
  has(await icShown(w, 'wind-down draft'), SAFE, 'a wind-down draft')
  const bad = []
  // The line to type keeps the draft's due time and wind down.
  for (const [args, want] of [
    ['to repo:repo-b wifi cuts off soon', '/intercom <text>'],
    ['in 30m to repo:repo-b wifi cuts off soon', '/intercom at 08:30 <text>'],
    ['to repo:repo-b wind down wifi cuts off soon', '/intercom wind down <text>'],
    ['in 30m to repo:repo-b wind down wifi cuts off soon', '/intercom at 08:30 wind down <text>'],
  ]) {
    const store = FSESS()
    const gone = await icHost({ store })
    const tree = await withTz('UTC', async () => {
      await icCmd(gone, args)
      for (const k of [...store.keys()]) if (k.startsWith('sess:')) store.delete(k)
      await icCmd(gone, '')
      return drawn(gone, 'no match')
    })
    const none = shown(tree)
    if (!none.includes('No open session matches.') || !none.includes('Change a pick, or clear them all.')) bad.push(`for ${args}: it does not say nothing matches`)
    if (btnOf(tree, 'Send') || !btnOf(tree, 'Clear picks')) bad.push(`for ${args}: Send is there or Clear picks is not`)
    const lines = none.filter(t => /^\/intercom /.test(t))
    if (lines.length !== 1 || lines[0] !== want) bad.push(`for ${args}: the line to type is ${JSON.stringify(lines)}, want ${want}`)
  }
  same(bad, [], 'the pane when the filter matches nothing')
})

await test('intercom pane no other session: it says so in warning, and a later due time says who gets it', async () => {
  const h = await icHost()
  await icCmd(h, 'in 30m back soon')
  const tree = await drawn(h, 'alone')
  same(textNode(tree, 'No other session is open now.')?.props.color, 'warning', 'the colour of No other session is open now.')
  has(shown(tree).join('\n'), 'Sessions open at the due time will get it.', 'alone, due later')
  assert.ok(buttons(tree).some(b => words(b) === 'Send'), 'an unfiltered later-due draft with no session open has no Send Button')
  const due = icDraft(h).due
  await tap(h, 'Send')
  const bad = []
  const confirm = await drawn(h, 'alone, confirm')
  for (const t of shown(confirm)) if (/\b0\b/.test(t)) bad.push(`the confirm card counts zero: ${t}`)
  await tap(h, YES)
  same([msgOf(h.store)?.recipients, msgOf(h.store)?.due], [[], due], 'the message saved with no session open')
  const saved = await drawn(h, 'alone, saved')
  const said = boxesOf(saved).filter(n => shown(n).some(t => t.startsWith('Intercom saved'))).pop()
  const line = said ? shown(said).join(' ') : ''
  if (!line) bad.push('no saved line')
  if (/\b0 sessions\b/.test(line)) bad.push(`the saved line counts zero: ${line}`)
  if (!/open at (the due time|\d\d:\d\d)/.test(line)) bad.push(`the saved line does not say who gets it: ${line}`)
  const now = await icHost()
  await icCmd(now, 'back soon')
  const text = await icShown(now, 'alone, due now')
  has(text, 'No other session is open now.', 'alone, due now')
  lacks(text, 'will get it', 'alone, due now')
  // With nobody open there is nothing to pick from.
  for (const args of ['in 30m back soon', 'back soon']) {
    const tree = await drawn(await paneDraft(args, new Map()), args)
    for (const row of ['State', 'Active']) if (textNode(tree, row)) bad.push(`${args}: it draws the ${row} row`)
    if (shown(tree).some(t => t.includes('Pick one or more'))) bad.push(`${args}: it says Pick one or more`)
    if (!btnOf(tree, 'Send') && shown(tree).some(t => /press Send/.test(t))) bad.push(`${args}: it says to press Send and draws no Send`)
  }
  same(bad, [], 'a draft with no other session open')
})

await test('intercom pane message: From and Saved, the bare text, the due time, then the sessions by repo with one glyph per state and each state word once', async () => {
  await withTz('UTC', async () => {
    const h = await paneOn(MIXED())
    lacks(await icShown(h, 'mixed'), 'bbbb', 'every group of a message starts closed')
    for (const repo of ['repo-b', 'repo-c', 'repo-d']) await openRepo(h, repo)
    const tree = await drawn(h, 'mixed')
    const texts = shown(tree)
    const all = texts.join('\n')
    for (const want of ['From repo-a', 'Saved 07:46.', '07:54', 'Sessions (5)', 'repo-b (2)', 'repo-c (1)', 'repo-d (1)', 'bbbb', 'ffff', 'eeee', 'cccc', 'It reaches local sessions only.', checkRow()]) has(all, want, 'message')
    assert.ok(texts.includes('wifi cuts off soon'), `the bare text is not a Text of its own: ${JSON.stringify(texts)}`)
    lacks(all, 'Message from', 'message')
    spacedMd(tree, 'From repo-a', 'message')
    fixedColumnsHold(tree, 'message')
    assert.doesNotMatch(all, /\bsent\b|delivered/i, `the pane says sent or delivered: ${JSON.stringify(all)}`)
    for (const state of ['refused', 'not reached', 'may be queued', 'queued']) {
      const [glyph, key] = GLYPH[state]
      assert.ok(kids(tree).some(n => n.name === 'Text' && words(n.props.children) === glyph && n.props.color === key), `${state}: no ${glyph} drawn in ${key}`)
      has(all, `1 ${state}`, 'the state key')
    }
    for (const word of ['refused', 'not reached', 'queued']) same(all.split(word).length - 1, word === 'queued' ? 2 : 1, `times the pane shows ${word} (queued is also inside may be queued)`)
    lacks(all, GLYPH['not due yet'][0], 'a state no session has')
    lacks(all, '/intercom confirm', 'a saved message with no draft')
  })
})

await test('intercom pane message: a closed session is its id under Closed (1); a message not due shows the dotted glyph, its filter as rows, and no late word', async () => {
  const mixed = shown(await drawn(await paneOn(MIXED()), 'mixed'))
  const at = mixed.indexOf('Closed (1)')
  assert.ok(at >= 0 && mixed.slice(at + 1).includes('9999'), `no 9999 under Closed (1): ${JSON.stringify(mixed)}`)
  const store = new Map([...FSESS(), ['intercomf:m1', msgRow({ v: 2, due: NOW + 1_800_000, filter: 'repo:repo-b,waiting', recipients: [ALT] })]])
  const tree = await withTz('UTC', async () => drawn(await paneOn(store), 'not due'))
  const all = shown(tree).join('\n')
  for (const want of ['Repo: repo-b', 'State: waiting', '1 not due yet', 'Sessions that open later do not get it.', '08:30']) has(all, want, 'not due')
  for (const no of ['repo:repo-b', 'Closed']) lacks(all, no, 'not due')
  assert.doesNotMatch(all, /\blate\b/, `a message not due reads late: ${JSON.stringify(all)}`)
  assert.ok(kids(tree).some(n => n.name === 'Text' && words(n.props.children) === GLYPH['not due yet'][0] && n.props.color === 'subtle'), 'no dotted glyph in subtle')
})

await test('intercom pane late: a message a session took more than one beat past due says late in warning and why; an on-time one does not', async () => {
  const tree = await drawn(await paneOn(MIXED()), 'late')
  assert.ok(kids(tree).some(n => n.name === 'Text' && /^late\.?$/.test(words(n.props.children)) && n.props.color === 'warning'), `no late Text in warning: ${JSON.stringify(shown(tree))}`)
  has(shown(tree).join('\n'), 'One session took it more than one beat after.', 'late')
  lacks(shown(tree).join('\n'), 'Sessions open at', 'a late message')
  const both = MIXED()
  both.set('ack:m1:' + NOMOD, { state: 'queued', at: NOW - 240_000 })
  const two = await icShown(await paneOn(both), 'two late')
  lacks(two, 'One session', 'two sessions took it late')
  has(two, 'more than one beat', 'two sessions took it late')
  const ahead = new Map([...FSESS(), ['intercom:m1', msgRow({ due: NOW + 1_800_000, recipients: [OTHER] })]])
  has(await icShown(await paneOn(ahead), 'due later'), 'Sessions open at', 'control: a message due later that is not late')
  const store = new Map([...FSESS(), ['intercom:m1', msgRow({ at: NOW - 60_000, due: NOW - 60_000 })], ['ack:m1:' + OTHER, { state: 'queued', at: NOW - 50_000 }]])
  const onTime = await icShown(await paneOn(store), 'on time')
  has(onTime, 'From repo-a', 'on time')
  assert.doesNotMatch(onTime, /\blate\b|more than one beat/, `an on-time message reads late: ${JSON.stringify(onTime)}`)
  const bad = []
  // Written before its due time, which has passed, and taken on time.
  const past = new Map([...FSESS(), ['intercom:m1', msgRow({ at: NOW - 120_000, due: NOW - 60_000 })], ['ack:m1:' + OTHER, { state: 'queued', at: NOW - 50_000 }]])
  if ((await icShown(await paneOn(past), 'past due')).includes('Sessions open at')) bad.push('a message past due and not late still says which sessions get it')
  // A refused or unfinished submit is not a session that took the message, however late its ack.
  const none = new Map([...FSESS(), ['intercom:m1', msgRow({ at: PAST, due: PAST, recipients: [OTHER, ALT] })], ['ack:m1:' + OTHER, { state: 'refused', at: NOW }], ['ack:m1:' + ALT, { state: 'sending', at: NOW }]])
  if (/\blate\b|more than one beat/.test(await icShown(await paneOn(none), 'none took it'))) bad.push('refused and sending acks alone mark the message late')
  const mixed = MIXED()
  for (const id of [ALT, THIRD]) mixed.set('ack:m1:' + id, { ...mixed.get('ack:m1:' + id), at: NOW })
  if (!(await icShown(await paneOn(mixed), 'one took it')).includes('One session took it more than one beat after.')) bad.push('late refused and sending acks count as sessions that took it')
  same(bad, [], 'past-due and late rows of the pane')
})

await test('intercom pane picker: with two or more items each has a Button led by its worst state, due time and first words; a press shows that item; one item has none', async () => {
  await withTz('UTC', async () => {
    const store = MIXED()
    store.set('intercom:m2', msgRow({ at: NOW - 1000, due: NOW + 1_800_000, text: 'Standup moves to ten', recipients: [OTHER] }))
    const h = await icHost({ store })
    await icCmd(h, 'lunch at noon')
    let tree = await drawn(h, 'three items')
    assert.ok(shown(tree).includes('lunch at noon'), 'the draft is not the item shown first')
    assert.ok(buttonWith(tree, 'Draft'), 'no Draft Button')
    const inButtons = new Set(buttons(tree).flatMap(kids))
    same(kids(tree).filter(n => n.name === 'Text' && !inButtons.has(n) && words(n.props.children) === 'Draft').length, 0, 'Draft headings under a picker that already says Draft')
    const wifi = buttonWith(tree, GLYPH.refused[0], '07:54', 'wifi')
    assert.ok(wifi, `no Button with the refused glyph, 07:54 and wifi: ${JSON.stringify(buttons(tree).map(words))}`)
    assert.ok(buttonWith(tree, GLYPH['not due yet'][0], '08:30', 'Standup'), `no Button for the second message: ${JSON.stringify(buttons(tree).map(words))}`)
    for (const [b, state] of [[wifi, 'refused'], [buttonWith(tree, 'Standup'), 'not due yet']]) {
      const [glyph, key] = GLYPH[state]
      assert.ok(kids(b).some(n => n.name === 'Text' && words(n.props.children).trim() === glyph && n.props.color === key), `${state}: the picker Button has no ${glyph} Text in ${key}`)
    }
    await press(wifi)
    let now = shown(await drawn(h, 'after the press'))
    assert.ok(now.includes('wifi cuts off soon') && !now.includes('lunch at noon') && !now.includes('Standup moves to ten'), `the press did not show the wifi message alone: ${JSON.stringify(now)}`)
    await press(buttonWith(await drawn(h, 'picker'), 'Draft'))
    now = shown(await drawn(h, 'back to the draft'))
    assert.ok(now.includes('lunch at noon') && !now.includes('wifi cuts off soon'), `the Draft press did not show the draft alone: ${JSON.stringify(now)}`)
  })
  const one = await drawn(await paneOn(new Map([...FSESS(), ['intercom:m1', msgRow()]])), 'one item')
  same(buttons(one).filter(b => words(b).includes('wifi') || words(b).includes('Draft')).length, 0, 'picker Buttons with one item')
})

await test('intercom pane repos: each repo starts closed, a header press shows only its rows and a second press hides them; one repo has a Button too', async () => {
  const h = await icHost({ store: FSESS() })
  await icCmd(h, 'wifi cuts off soon')
  const header = async () => { const b = buttonWith(await drawn(h, 'header'), 'repo-b'); assert.ok(b, 'no repo-b header Button'); return b }
  const closed = await icShown(h, 'closed')
  has(closed, 'repo-b (2)', 'a closed group')
  for (const id of ['bbbb', 'ffff', 'eeee', 'cccc']) lacks(closed, id, 'every group starts closed')
  await press(await header())
  const open = await icShown(h, 'open')
  for (const id of ['bbbb', 'ffff']) has(open, id, 'the opened group')
  for (const id of ['eeee', 'cccc']) lacks(open, id, 'the other groups')
  await press(await header())
  lacks(await icShown(h, 'closed again'), 'bbbb', 'closed again')
  const lone = await icHost({ store: new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })]]) })
  await icCmd(lone, 'wifi cuts off soon')
  assert.ok(buttonWith(await drawn(lone, 'one repo'), 'repo-b (1)'), 'one repo has no header Button')
  const one = await icShown(lone, 'one session')
  const ids = Array.from({ length: 35 }, (_, n) => `${(0x1000 + n).toString(16)}0000-1111-2222-3333-444444444444`)
  const big = await paneOn(new Map([...ids.map(k => ['sess:' + k, raw({ repo: 'repo-b', at: NOW })]), ['intercom:m1', msgRow({ recipients: ids })]]))
  const card = await drawn(big, '35 sessions')
  assert.ok(buttonWith(card, '\u25B8 repo-b (35)'), 'control: no closed repo-b header for 35 sessions')
  const marksIn = n => childrenOf(n).filter(k => k.name === 'Text' && words(k.props.children).length === 1).length
  const row = boxesOf(card).filter(n => marksIn(n) >= 35).pop()
  assert.ok(row, 'control: no box holds the 35 marks of the closed header')
  same(row.props.flexWrap, 'wrap', 'flexWrap on the row of marks beside a closed repo header')
  const bad = []
  if (row.props.alignItems !== 'center') bad.push(`alignItems on the row of marks beside a closed repo header is ${row.props.alignItems}`)
  if (one.includes('1 of 1 open sessions get it.')) bad.push('one open session reads 1 of 1 open sessions get it.')
  else if (!/\bsession gets it\b/.test(one)) bad.push('one open session has no singular line that says the session gets it')
  same(bad, [], 'the marks row and the count for one session')
})

await test('intercom pane empty: it says No messages yet., the line to type and the optional words in order, and no session list', async () => {
  const all = await icShown(await paneOn(FSESS()), 'empty')
  has(all, 'No messages yet.', 'empty')
  has(all, '/intercom <text>', 'empty')
  has(all, 'Then pick who gets it here, and send it.', 'empty')
  const at = ['at 7am', 'to <filter>', 'skip:<4 hex digits>', 'wind down'].map(w => all.indexOf(w))
  assert.ok(at.every((v, i) => v >= 0 && (i === 0 || v > at[i - 1])), `the optional words are missing or out of order: ${at} in ${JSON.stringify(all)}`)
  has(all, 'It reaches local sessions only.', 'empty')
  for (const no of ['repo-b', 'bbbb']) lacks(all, no, 'empty')
  const tree = await drawn(await paneOn(FSESS()), 'empty tree')
  same(tree.props.gap, 'md', 'the gap of the pane')
  const block = blockWith(tree, 'No messages yet.')
  same(block?.props.gap, 'md', 'the gap of the empty state')
  same(boxesOf(block).filter(n => n.props.flexDirection === 'column' && ['sm', 'xs'].includes(n.props.gap)).map(shown), [], 'empty-state columns with a gap that draws no row')
  same(textNode(tree, '/intercom <text>')?.props.bold, true, 'bold on /intercom <text>')
  // A value is set off from its label: it sits under an indent, or in a row whose first column holds the label.
  for (const [label, value] of [['When', 'at 7am'], ['Who', 'to <filter>'], ['Then', 'wind down']]) {
    const around = boxesOf(block).filter(n => shown(n).some(t => t.includes(value)))
    const set = around.some(n => ((n.props.paddingLeft || n.props.marginLeft) && !shown(n).includes(label)) || (n.props.flexDirection !== 'column' && shown(n).includes(label)))
    assert.ok(set, `${value}: not indented and not in a column beside ${label}`)
  }
})

await test('intercom pane failed read: it says so in error with the reason, is not the empty list, keeps the text reply, and Read again reads and writes nothing', async () => {
  const store = new Map([...FSESS(), ['intercom:m1', THROWS]])
  const h = await icHost({ store })
  const reply = (await icCmd(h, '')).text
  has(reply, 'The command failed.', 'the text reply')
  same(opensOf(h), 1, 'panes opened on a failed read')
  const tree = await drawn(h, 'failed')
  same(textNode(tree, 'Could not read the messages.')?.props.color, 'error', 'the colour of the failure line')
  const all = shown(tree).join('\n')
  has(all, 'store read failed', 'the reason')
  has(all, 'This is not an empty list.', 'failed')
  lacks(all, 'No messages yet.', 'failed')
  const again = buttonWith(tree, 'Read again')
  assert.ok(again, 'no Read again Button')
  store.set('intercom:m1', msgRow())
  const writes = h.writes.length
  const before = JSON.stringify([...store])
  await press(again)
  const after = await icShown(h, 'after Read again')
  has(after, 'From repo-a', 'after Read again')
  lacks(after, 'Could not read', 'after Read again')
  same([h.writes.length - writes, JSON.stringify([...store]) === before], [0, true], 'store writes by Read again, and the store unchanged')
})

await test('intercom pane cloud: it says this is a cloud session and that a confirm saves nothing, and lists no session', async () => {
  const h = await paneOn(MIXED(), { env: { HOME: '/home/u', CLAUDE_CODE_REMOTE: 'true' } })
  const tree = await drawn(h, 'cloud')
  same(textNode(tree, 'This is a cloud session.')?.props.color, 'warning', 'the colour of the cloud line')
  const all = shown(tree).join('\n')
  has(all, 'A confirm here saves nothing, and it reaches no local session.', 'cloud')
  for (const no of ['From repo-a', 'bbbb', 'Sessions (', 'No messages yet.']) lacks(all, no, 'cloud')
})

await test('intercom pane read only: no press on a message, failed or empty state writes, and no press on a draft in an unattended session does', async () => {
  const away = { hookEnv: { CLAUDE_CODE_SESSION_ATTENDED: '0' } }
  const states = [
    ['unattended draft', FSESS(), 'lunch at noon', away],
    ['one message', MIXED(), '', {}],
    ['failed read', new Map([...FSESS(), ['intercom:m1', THROWS]]), '', {}],
    ['empty', FSESS(), '', {}],
  ]
  let pressed = 0
  for (const [name, store, args, opts] of states) {
    const h = await icHost({ store, ...opts })
    await icCmd(h, args)
    if (name === 'unattended draft') has(await icShown(h, name), 'This session runs unattended, so it cannot send.', name)
    const snap = () => JSON.stringify([[...store].map(([k, v]) => [k, v === THROWS ? 'throws' : v]), h.submitted, h.fileWrites, h.writes])
    const before = snap()
    const seen = new Set()
    // A press can draw new Buttons, so the tree is read again until every Button seen has been pressed.
    for (;;) {
      const b = buttons(await drawn(h, name)).find(x => !seen.has(x.props.key ?? words(x)))
      if (!b) break
      seen.add(b.props.key ?? words(b))
      await press(b)
      pressed++
      same(snap(), before, `${name}: the store, prompts and writes after pressing ${words(b)}`)
    }
  }
  assert.ok(pressed >= 5, `too few Buttons pressed: ${pressed}`)
})

await test('intercom pane picks: Pick, Working, Waiting and Any write the stored filter, version 2 with a filter and version 1 with none', () => withTz('UTC', async () => {
  const h = await paneDraft('in 30m wifi cuts off soon')
  const first = icDraft(h)
  await tapPick(h, 'repo-b')
  same([icDraft(h).v, termsOf(h).repos], [2, ['repo-b']], 'the draft after Pick on repo-b')
  same([icDraft(h).due, icDraft(h).text], [first.due, first.text], 'the due time and words after a pick')
  let all = await icShown(h, 'picked')
  has(all, '2 of 4 open sessions get it.', 'picked')
  has(all, 'Only the picked repos get it.', 'picked')
  has(all, lib.LATER_FILTERED, 'picked')
  lacks(all, 'Sessions open at the due time will get it too.', 'picked')
  await tap(h, 'Working')
  same([termsOf(h).repos, termsOf(h).states], [['repo-b'], ['working']], 'the filter after Working')
  await tap(h, 'Waiting')
  same(termsOf(h).states, ['waiting'], 'one press replaces the last state')
  await btn(h, '\u2713 Waiting')
  await tap(h, 'Any')
  same(termsOf(h).states, [], 'the states after Any')
  await tapPick(h, 'repo-b')
  same([icDraft(h).v, icDraft(h).filter], [1, ''], 'the draft with no pick left')
  all = await icShown(h, 'cleared')
  has(all, 'Sessions open at the due time will get it too.', 'cleared')
  has(all, 'Every repo gets it. Pick one or more to narrow it.', 'cleared')
  same(msgKeys(h), [], 'messages written by picks')
}))

await test('intercom pane skip: Skip drops one session, its row reads skipped, and Keep brings it back', async () => {
  const h = await paneDraft()
  await openRepo(h, 'repo-b')
  await tap(h, 'Skip bbbb')
  same(termsOf(h).skips, ['bbbb'], 'the skips after Skip bbbb')
  const all = await icShown(h, 'skipped')
  has(all, 'skipped', 'the row of a skipped session')
  has(all, '3 of 4 open sessions get it.', 'skipped')
  await tap(h, 'Keep bbbb')
  same([icDraft(h).v, icDraft(h).filter], [1, ''], 'the draft after Keep bbbb')
  await btn(h, 'Skip bbbb')
})

await test('intercom pane skip: a shared id gets no Skip, and a repo name with a comma or a space gets no Pick', async () => {
  const store = new Map([
    ['sess:' + OTHER, raw({ repo: 'repo-b', act: NOW - 60_000 })],
    ['sess:bbbbbbbb-9999-2222-3333-444444444444', raw({ repo: 'repo-b', act: NOW - 60_000 })],
    ['sess:' + ALT, raw({ repo: 'repo-b', act: NOW - 60_000 })],
    ['sess:' + THIRD, raw({ repo: 'my repo', act: NOW - 60_000 })],
    ['sess:' + NOMOD, raw({ repo: 'a,b', act: NOW - 60_000 })],
  ])
  const h = await paneDraft('wifi cuts off soon', store)
  await openRepo(h, 'repo-b')
  const tree = await drawn(h, 'twins')
  assert.ok(btnOf(tree, 'Skip ffff'), 'control: no Skip ffff Button')
  same(buttons(tree).filter(b => words(b) === 'Skip bbbb').length, 0, 'Skip Buttons for a shared id')
  has(shown(tree).join('\n'), 'Two sessions share one id, so neither can be skipped alone.', 'twins')
  assert.ok(pickOf(tree, 'repo-b'), 'control: no Pick Button for repo-b')
  same(buttons(tree).filter(b => PICK.test(words(b))).length, 1, 'Pick Buttons for three repos, two with a name no filter word can hold')
})

await test('intercom pane activity: the stepper moves in whole hours between the times at which a session joins or leaves', async () => {
  const store = new Map([[OTHER, 10], [ALT, 150], [THIRD, 290]].map(([id, m]) => ['sess:' + id, raw({ repo: 'repo-b', act: NOW - m * 60_000 })]))
  const h = await paneDraft('wifi cuts off soon', store)
  const window = () => termsOf(h).windows.map(w => w.n + w.unit)
  await btn(h, '\u2713 Any time')
  await tap(h, 'Within 1h')
  same(window(), ['1h'], 'the first window')
  same(btnOf(await drawn(h, 'lowest'), '-'), undefined, 'a minus at the lowest window')
  await tap(h, '+')
  same(window(), ['3h'], 'one step up')
  await tap(h, '+')
  same(window(), ['5h'], 'two steps up')
  same(btnOf(await drawn(h, 'highest'), '+'), undefined, 'a plus at the highest window')
  await tap(h, '-')
  same(window(), ['3h'], 'one step down')
  await tap(h, 'Any time')
  same(icDraft(h).filter, '', 'the filter after Any time')
  const typed = await paneDraft('to active:30m wifi cuts off soon', store)
  has(await icShown(typed, 'typed minutes'), 'Within 30m', 'a typed minute window')
  await tap(typed, '+')
  same(termsOf(typed).windows.map(w => w.n + w.unit), ['150m'], 'one step up from a typed minute window')
})

await test('intercom pane picks: a typed filter the picks cannot make still shows, and a press removes it', async () => {
  const gone = await paneDraft('in 30m to repo:repo-b wifi cuts off soon')
  for (const id of [OTHER, ALT]) gone.store.delete('sess:' + id)
  await icCmd(gone, '')
  has(await icShown(gone, 'closed repo'), 'repo-b', 'a picked repo with no open session')
  await tapPick(gone, 'repo-b')
  same(icDraft(gone).filter, '', 'the filter once the closed repo is removed')
  const two = await paneDraft('to active:1h,active:30m wifi cuts off soon')
  has(await icShown(two, 'two windows'), 'Within 1h or 30m', 'two typed windows')
  await tap(two, 'Any time')
  same(icDraft(two).filter, '', 'the filter after Any time')
})

await test('intercom pane nothing matches: the pick is stored, Send is absent and Clear picks brings it back', async () => {
  const h = await paneDraft()
  await btn(h, 'Send')
  await tapPick(h, 'repo-d')
  await tap(h, 'Waiting')
  same([termsOf(h).repos, termsOf(h).states], [['repo-d'], ['waiting']], 'the stored picks that match nobody')
  const tree = await drawn(h, 'nobody')
  has(shown(tree).join('\n'), 'No open session matches.', 'nobody')
  same(btnOf(tree, 'Send'), undefined, 'a Send Button with nobody to get it')
  await tap(h, 'Clear picks')
  same([icDraft(h).v, icDraft(h).filter], [1, ''], 'the draft after Clear picks')
  await btn(h, 'Send')
})

await test('intercom pane send: Send writes nothing and shows who gets the draft, with no picks, then Yes and Go back', async () => {
  const h = await paneDraft('wifi cuts off soon')
  await tap(h, 'Working')
  const before = dump(h)
  await tap(h, 'Send')
  same(dump(h), before, 'the store and prompts after one press of Send')
  const tree = await drawn(h, 'confirm')
  const all = shown(tree).join('\n')
  for (const want of ['Send to 2 sessions?', 'wifi cuts off soon', 'Each session gets this prompt:', 'Due now.', 'repo-b (1)', 'repo-d (1)', 'State: working', lib.LATER_FILTERED]) has(all, want, 'confirm')
  same(buttons(tree).filter(b => PICK.test(words(b)) || /^(Send|Drop draft|Clear picks|Working)$|^Skip |^\u2713 /.test(words(b))).map(words), [], 'picks left on the confirm step')
  const labels = buttons(tree).map(words)
  assert.ok(labels.indexOf('Go back') >= 0 && labels.indexOf('Go back') < labels.indexOf('Yes, send to 2'), `Go back does not come before Yes: ${JSON.stringify(labels)}`)
  same([btnOf(tree, YES)?.props.variant, btnOf(tree, 'Go back')?.props.variant], ['primary', undefined], 'the filled Button')
  await tap(h, 'Go back')
  await btn(h, 'Send')
  same(dump(h), before, 'the store and prompts after Go back')
})

await test('intercom pane yes: a draft due now is saved with the time of Yes as its due time, the draft goes, and a second Yes does nothing', async () => {
  const h = await paneDraft()
  await tap(h, 'Send')
  h.now = NOW + 60_000
  const yes = await btn(h, 'Yes, send to 4')
  await press(yes)
  const msg = msgOf(h.store)
  same([msg?.v, msg?.due, msg?.at, msg?.from, msg?.text, msg?.recipients.slice().sort()], [1, NOW + 60_000, NOW + 60_000, ID, 'wifi cuts off soon', [OTHER, NOMOD, THIRD, ALT].sort()], 'the saved message')
  same(icDraft(h), undefined, 'the draft after Yes')
  has(await icShown(h, 'saved'), 'Intercom saved for 4 sessions.', 'saved')
  const after = dump(h)
  h.now += 1000
  await press(yes)
  same(dump(h), after, 'the store and prompts after a second Yes')
  const later = await paneDraft('in 30m wifi cuts off soon')
  const due = icDraft(later).due
  await tap(later, 'Send')
  later.now = NOW + 60_000
  await tap(later, YES)
  same(msgOf(later.store)?.due, due, 'the due time of a draft due later')
  const alone = await icHost()
  await icCmd(alone, 'in 30m back soon')
  const kept = icDraft(alone)
  await tap(alone, 'Send')
  const late = await btn(alone, YES)
  alone.now = NOW + 31 * 60_000
  await press(late)
  same(msgKeys(alone), [], 'messages written by a Yes after the due time, with no other session open')
  same(icDraft(alone), kept, 'the draft after that Yes')
  assert.match(await icShown(alone, 'due passed'), /Nothing was sent\. \S/, 'no reason follows Nothing was sent once the due time passed')
  same(btnOf(await drawn(alone, 'due passed'), YES), undefined, 'a Yes Button once a send is not allowed')
})

await test('intercom pane yes: the draft is deleted before the message is written, and a failed write says so', async () => {
  const h = await paneDraft()
  await tap(h, 'Send')
  const set = h.$.store.set
  let draftAtWrite = 'no write'
  h.$.store.set = async (k, v) => { if (k.startsWith('intercom:')) { draftAtWrite = icDraft(h); throw new Error('disk full') } return set(k, v) }
  await tap(h, YES)
  same(draftAtWrite, undefined, 'the draft when the message is written')
  const all = await icShown(h, 'failed write')
  has(all, 'The write failed.', 'failed write')
  lacks(all, 'Intercom saved', 'failed write')
  const twice = await paneDraft()
  await tap(twice, 'Send')
  const yes = await btn(twice, YES)
  await Promise.all([yes.props.onPress(), yes.props.onPress()])
  await settle()
  same(twice.writes.filter(k => k.startsWith('intercom:')).length, 1, 'message writes by a double press of Yes')
  // A second write press while one runs is dropped.
  const two = await paneDraft()
  const tree = await drawn(two, 'two picks')
  const first = pickOf(tree, 'repo-b'), second = btnOf(tree, 'Working')
  await Promise.all([first.props.onPress(), second.props.onPress()])
  await settle()
  same([termsOf(two).repos, termsOf(two).states], [['repo-b'], []], 'the stored picks after two presses without a wait')
})

await test('intercom pane yes: with a filter it sends to the list Send showed, and a listed session that closed ends the confirm step', async () => {
  const h = await paneDraft()
  await tap(h, 'Working')
  await tap(h, 'Send')
  h.store.set('sess:' + OTHER, raw({ repo: 'repo-b', state: 'waiting' })) // listed, now waiting
  h.store.set('sess:' + ALT, raw({ repo: 'repo-b', state: 'working' })) // not listed, now working
  await tap(h, 'Yes, send to 2')
  same(msgOf(h.store)?.recipients.slice().sort(), [OTHER, NOMOD], 'the recipients are the list Send showed')
  const c = await paneDraft()
  await tap(c, 'Working')
  await tap(c, 'Send')
  c.store.delete('sess:' + OTHER)
  const old = await btn(c, 'Yes, send to 2')
  await press(old)
  same(msgKeys(c), [], 'messages written when a listed session closed')
  await press(old)
  same(msgKeys(c), [], 'messages written by the old Yes after the list changed')
  const tree = await drawn(c, 'closed')
  same(btnOf(tree, YES), undefined, 'a live Yes after the list changed')
  const box = sendBox(tree)
  assert.ok(box, 'no Send Button after the list changed')
  has(shown(box).join('\n'), 'Nothing was sent. A session closed, so the list is new.', 'closed, next to Send')
  await tap(c, 'Send')
  await tap(c, 'Yes, send to 1')
  same(msgOf(c.store)?.recipients, [NOMOD], 'the recipients after Send and Yes again')
})

await test('intercom pane yes: with no filter a session that opened or closed since Send ends the confirm step', async () => {
  for (const [name, change, n] of [
    ['opened', s => s.set('sess:99999999-1111-2222-3333-444444444444', raw({ repo: 'repo-e' })), 5],
    ['closed', s => s.delete('sess:' + OTHER), 3],
  ]) {
    const h = await paneDraft()
    await tap(h, 'Send')
    change(h.store)
    const old = await btn(h, 'Yes, send to 4')
    await press(old)
    same(msgKeys(h), [], `${name}: messages written`)
    await press(old)
    same(msgKeys(h), [], `${name}: messages written by the old Yes after the list changed`)
    assert.ok(icDraft(h), `${name}: the draft is gone`)
    const tree = await drawn(h, name)
    same(btnOf(tree, YES), undefined, `${name}: a live Yes after the list changed`)
    const box = sendBox(tree)
    assert.ok(box, `${name}: no Send Button after the list changed`)
    has(shown(box).join('\n'), `Nothing was sent. A session ${name}, so the list is new.`, `${name}: next to Send`)
    await tap(h, 'Send')
    await tap(h, `Yes, send to ${n}`)
    same(msgOf(h.store)?.recipients.length, n, `${name}: recipients after Send and Yes again`)
  }
})

// The answer to a press sits next to the control: the innermost box that holds both holds no Button of another group.
const PICK_GROUP = /^(\u2713 )?(Any|Working|Waiting|Any time|-|\+|Within .*)$/
const SEND_GROUP = /^(Send|Clear picks|Drop draft)$/
const REPO_B_GROUP = /^([\u25B8\u25BE] repo-b \(|Pick$|\u2713 Picked$|(Skip|Keep) (bbbb|ffff)$)/
function answerAt(tree, what, b, answer, group) {
  if (!b) return `${what}: the control is gone after the press`
  const times = shown(tree).filter(t => answer.test(t)).length
  if (times !== 1) return `${what}: the pane shows ${answer} ${times} times, want once`
  const box = boxesOf(tree).filter(n => buttons(n).includes(b) && shown(n).some(t => answer.test(t))).pop()
  const others = box ? buttons(box).map(words).filter(w => !group.test(w)) : ['no box holds both']
  return others.length ? `${what}: the answer is not next to the control` : ''
}
// Each draft write control: its name, the draft args, how to find it, its group, and whether the repo-b rows must be open.
const WRITES = [
  ['Pick', 'wifi cuts off soon', t => pickOf(t, 'repo-b'), REPO_B_GROUP],
  ['State', 'wifi cuts off soon', t => btnOf(t, 'Working'), PICK_GROUP],
  ['Active', 'wifi cuts off soon', t => btnOf(t, /^Within \d+h$/), PICK_GROUP],
  ['Skip', 'wifi cuts off soon', t => btnOf(t, 'Skip bbbb'), REPO_B_GROUP, true],
  ['Keep', 'to skip:bbbb wifi cuts off soon', t => btnOf(t, 'Keep bbbb'), REPO_B_GROUP, true],
  ['Clear picks', 'to repo:repo-b wifi cuts off soon', t => btnOf(t, 'Clear picks'), SEND_GROUP],
  ['Drop draft', 'wifi cuts off soon', t => btnOf(t, 'Drop draft'), SEND_GROUP],
]
const writeControl = async ([name, args, find, , open]) => {
  const h = await paneDraft(args)
  if (open) await openRepo(h, 'repo-b')
  const b = find(await drawn(h, name))
  assert.ok(b, `scope: no ${name} Button`)
  return { h, b }
}

await test('intercom pane stale press: a Yes or Send from an older tree sends nothing', async () => {
  for (const [name, change] of [
    ['a new typed draft', h => icCmd(h, 'other words')],
    ['a typed cancel', h => icCmd(h, 'cancel')],
    ['a bare /intercom', h => icCmd(h, '')],
    ['Go back', h => tap(h, 'Go back')],
    ['a newer confirm step', async h => { await tap(h, 'Go back'); await tap(h, 'Working'); await tap(h, 'Send') }],
    ['a closed pane', h => fire(h, 'ui.close', { id: IC_PANE, origin: { kind: 'person' } })],
    ['a stored draft changed underneath', h => h.store.set('intercom-draft:' + ID, { ...icDraft(h), v: 2, filter: 'repo:repo-c' })],
  ]) {
    const h = await paneDraft()
    await tap(h, 'Send')
    const yes = await btn(h, YES)
    await change(h)
    await settle()
    const before = dump(h)
    await press(yes)
    same(dump(h), before, `${name}: the store and prompts after the old Yes`)
  }
  const h = await paneDraft()
  const send = await btn(h, 'Send')
  await icCmd(h, 'cancel')
  const before = dump(h)
  await press(send)
  same(dump(h), before, 'the store and prompts after an old Send')
  same(btnOf(await drawn(h, 'old send'), YES), undefined, 'a Yes Button after an old Send')
  const ended = await paneDraft()
  await tap(ended, 'Send')
  await icCmd(ended, '')
  same(btnOf(await drawn(ended, 'ended'), YES), undefined, 'a typed /intercom leaves the confirm step up')
  const picked = await paneDraft('wifi cuts off soon', new Map([...FSESS(), ['intercom:m1', msgRow({ text: 'Standup moves' })]]))
  await tap(picked, 'Send')
  const shownYes = await btn(picked, YES)
  await press(buttonWith(await drawn(picked, 'picker'), 'Standup'))
  await press(buttonWith(await drawn(picked, 'picker'), 'Draft'))
  same(btnOf(await drawn(picked, 'back to the draft'), YES), undefined, 'a live Yes after opening a message in the picker')
  await btn(picked, 'Send')
  const kept = dump(picked)
  await press(shownYes)
  same(dump(picked), kept, 'the store and prompts after the Yes from before the picker')
  // A pick or a drop on a draft that changed since the tree was drawn writes nothing and says so there.
  const bad = []
  const changeDraft = h => h.store.set('intercom-draft:' + ID, { ...icDraft(h), text: 'other words' })
  const late = await paneDraft()
  const oldSend = await btn(late, 'Send')
  changeDraft(late)
  await press(oldSend)
  const answered = await drawn(late, 'old Send on a changed draft')
  same(answerAt(answered, 'Send', btnOf(answered, 'Send'), /Nothing was sent\. The draft changed/, SEND_GROUP), '', 'control: a stale Send answers next to Send')
  for (const row of WRITES) {
    const [name, , find, group] = row
    const { h, b } = await writeControl(row)
    changeDraft(h)
    const before = dump(h)
    await press(b)
    if (dump(h) !== before) bad.push(`${name}: the press wrote over the changed draft`)
    const tree = await drawn(h, `${name}: after`)
    const why = answerAt(tree, name, find(tree), /draft changed/i, group)
    if (why) bad.push(why)
  }
  same(bad, [], 'a write press on a draft that changed')
})

await test('intercom pane unattended: Send is absent, its place gives the reason, and no control that a press would refuse is drawn', async () => {
  const args = 'to repo:repo-b,skip:bbbb wifi cuts off soon'
  // Every Button the draft card draws once the repo is open, its headers aside.
  const controls = async (h, why) => {
    if (btnOf(await drawn(h, why), /^\u25B8 repo-b \(/)) await openRepo(h, 'repo-b')
    return buttons(await drawn(h, why)).map(words).filter(w => !/^[\u25B8\u25BE] /.test(w))
  }
  const full = await controls(await paneDraft(args), 'attended')
  for (const want of ['Any', 'Working', 'Waiting', 'Any time', 'Send', 'Clear picks', 'Drop draft', 'Keep bbbb']) assert.ok(full.some(w => w.replace('\u2713 ', '') === want), `control: an attended draft has no ${want} Button: ${JSON.stringify(full)}`)
  const bad = []
  for (const [name, env, why] of [
    ['unattended', { CLAUDE_CODE_SESSION_ATTENDED: '0' }, UNATTENDED],
    ['unknown', {}, 'Could not tell if anyone is at this session.'],
    ['cloud', { CLAUDE_CODE_SESSION_ATTENDED: '1', CLAUDE_CODE_REMOTE: 'true' }, 'This is a cloud session.'],
  ]) {
    const h = await paneDraft(args, FSESS(), { hookEnv: env })
    const left = await controls(h, name)
    const all = await icShown(h, name)
    if (!all.includes(why)) bad.push(`${name}: it does not say ${why}`)
    if (name === 'unattended' && !all.includes('The draft stays. To send now, write the message in a session you have open.')) bad.push(`${name}: no way on`)
    if (all.includes('/intercom confirm')) bad.push(`${name}: it offers the typed confirm`)
    if (left.length) bad.push(`${name}: it draws ${left.join(', ')}`)
  }
  same(bad, [], 'the draft card in a session that cannot write')
})

await test('intercom pane gates: every write press is refused in a cloud or unattended session, writes nothing and shows why', async () => {
  const PRESSES = [
    ['Pick', async h => pickOf(await drawn(h, 'pick'), 'repo-b')],
    ['Working', h => btn(h, 'Working')],
    ['Skip', async h => { await openRepo(h, 'repo-b'); return btn(h, 'Skip bbbb') }],
    ['Drop draft', h => btn(h, 'Drop draft')],
    ['Send', h => btn(h, 'Send')],
    ['Yes', async h => { await tap(h, 'Send'); return btn(h, YES) }],
  ]
  for (const [env, why] of [
    [{ CLAUDE_CODE_SESSION_ATTENDED: '0' }, /unattended|Nobody is at this session/],
    [{}, /unattended|Could not tell if anyone is at this session/],
    [{ CLAUDE_CODE_SESSION_ATTENDED: '1', CLAUDE_CODE_REMOTE: 'true' }, /cloud session/],
  ]) {
    for (const [name, get] of PRESSES) {
      const h = await paneDraft()
      const b = await get(h)
      assert.ok(b, `${name}: no Button`)
      h.hookEnv = env
      if (env.CLAUDE_CODE_REMOTE) h.env = { ...h.env, CLAUDE_CODE_REMOTE: env.CLAUDE_CODE_REMOTE }
      const before = dump(h)
      await press(b)
      const at = `${name} under ${JSON.stringify(env)}`
      same(dump(h), before, `${at}: the store and prompts`)
      assert.match(await icShown(h, at), why, `${at}: no reason shown`)
      same(btnOf(await drawn(h, at), YES), undefined, `${at}: a Yes Button`)
    }
  }
  // A press whose draft write fails says so next to the control.
  const bad = []
  for (const row of WRITES) {
    const [name, , find, group] = row
    const { h, b } = await writeControl(row)
    const { set, delete: del } = h.$.store
    const fail = real => async (k, v) => { if (k.startsWith('intercom-draft:')) throw new Error('disk full'); return real(k, v) }
    h.$.store.set = fail(set)
    h.$.store.delete = fail(del)
    const before = dump(h)
    await press(b)
    same(dump(h), before, `${name}: the store and prompts after a failed write`)
    const tree = await drawn(h, `${name}: failed`)
    const why = answerAt(tree, name, find(tree), /^Not done: disk full$/, group)
    if (why) bad.push(why)
  }
  same(bad, [], 'where a failed press says Not done')
})

await test('intercom pane drop: one press drops the draft, and Put it back restores it', async () => {
  const h = await paneDraft('in 30m to repo:repo-b wind down wifi cuts off soon')
  const draft = icDraft(h)
  await tap(h, 'Drop draft')
  same(icDraft(h), undefined, 'the draft after one press of Drop draft')
  has(await icShown(h, 'dropped'), 'Draft dropped.', 'dropped')
  await tap(h, 'Put it back')
  same(icDraft(h), draft, 'the draft after Put it back')
  same(msgKeys(h), [], 'messages written')
})

await test('intercom pane beat: an open pane with only a draft redraws on a beat, and its count follows the open sessions', async () => {
  const h = await paneDraft()
  const before = h.redraws
  h.store.set('sess:99999999-1111-2222-3333-444444444444', raw({ repo: 'repo-e' }))
  await tickBeat(h)
  assert.ok(h.redraws > before, 'no redraw on a beat for a pane with only a draft')
  has(await icShown(h, 'after the beat'), '5 of 5 open sessions get it.', 'after the beat')
  // The reads of one beat and the draws it brings. The fake invalidate only counts, so the case draws, twice.
  const n = countStore(h)
  await tickBeat(h)
  await drawn(h, 'first draw of a beat')
  await drawn(h, 'second draw of a beat')
  const got = { keys: n.keys, gets: [...n.gets.values()].reduce((a, b) => a + b, 0), env: n.env, hookEnv: n.hookEnv }
  const most = { keys: 3, gets: 9, env: 2, hookEnv: 1 }
  same(Object.keys(most).filter(k => got[k] > most[k]), [], `reads over one beat, ${JSON.stringify(got)}, above ${JSON.stringify(most)}`)
})

await test('intercom filter length: a stored draft with 30 skips keeps every skip, typed, read, parsed and confirmed', async () => {
  const id = n => `${(0x1000 + n).toString(16)}0000-1111-2222-3333-444444444444`
  const ids = Array.from({ length: 35 }, (_, n) => id(n))
  const store = new Map(ids.map(k => ['sess:' + k, raw({ repo: 'repo-b' })]))
  const filter = 'waiting,' + ids.slice(0, 30).map(k => 'skip:' + k.slice(0, 4)).join(',')
  same(lib.parseFilter(filter).skips?.length, 30, 'skips parseFilter reads')
  const row = { v: 2, at: NOW, due: NOW, action: 'message', text: 'wifi', filter }
  same(lib.readIntercomDraft(row)?.filter, filter, 'the filter of a read draft')
  same(lib.readIntercom({ ...row, from: ID, fromName: 'repo-a', recipients: [] })?.filter, filter, 'the filter of a read message')
  store.set('intercom-draft:' + ID, row)
  const h = await icHost({ store })
  await icCmd(h, 'confirm')
  const msg = msgOf(h.store)
  same(msg?.recipients.slice().sort(), ids.slice(30), 'the recipients: the five sessions not skipped')
  same(msg?.filter, filter, 'the filter the message keeps')
  const typed = await icHost({ store: new Map(ids.map(k => ['sess:' + k, raw({ repo: 'repo-b' })])) })
  await icCmd(typed, `to ${filter} wifi`)
  same(icDraft(typed)?.filter, filter, 'the filter of a typed draft')
  await openRepo(typed, 'repo-b')
  await tap(typed, 'Skip ' + ids[30].slice(0, 4))
  same(termsOf(typed).skips?.length, 31, 'the skips after one more pane press')
})

await test('intercom not taken yet: a due message with no ack reads so for one beat from the later of its saved and due time, then not reached', async () => {
  const bad = []
  for (const [name, at, due] of [['saved when due', NOW, NOW], ['saved before due', NOW - 600_000, NOW], ['saved after due', NOW, NOW - 600_000]]) {
    for (const [after, want, not] of [[20_000, 'not taken yet', 'not reached'], [40_000, 'not reached', 'not taken yet']]) {
      const store = new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], ['intercom:m1', msgRow({ at, due })]])
      const h = await icHost({ store })
      h.now = NOW + after
      const list = (await icCmd(h, '')).text
      const pane = await icShown(h, name)
      for (const [where, text] of [['list', list], ['pane', pane]]) if (!text.includes(want) || text.includes(not)) bad.push(`${name}, ${after / 1000} s, ${where}: want ${want}`)
    }
  }
  same(bad, [], 'the state of a due message with no ack')
  const mark = lib.INTERCOM_STATES.find(m => m.state === 'not taken yet')
  assert.ok(mark, 'INTERCOM_STATES has no not taken yet')
  same(lib.INTERCOM_STATES.filter(m => m.glyph === mark.glyph).length, 1, 'states that share its glyph')
  const tree = await drawn(await paneOn(new Map([['sess:' + OTHER, raw({ repo: 'repo-b', at: NOW })], ['intercom:m1', msgRow()]])), 'fresh')
  assert.ok(kids(tree).some(n => n.name === 'Text' && words(n.props.children) === mark.glyph && n.props.color === mark.color), 'the pane draws no glyph of not taken yet')
})

// ---- an agent's MCP calls (rule agent-mcp-kind)

// The mod asks the guard's Python, so the fake host runs the real interpreter on a copy of this repo's hooks and
// settings.json, held as the session's config folder. No verdict is faked and no tool name is copied into the mod.
await test('agent-mcp-kind: an agent MCP call the matcher does not name is refused unless it is a read or a listed act', async () => {
  const repo = fileURLToPath(new URL('../../', import.meta.url))
  // A run folder under the repo's temp root (decision test-temp-standard), so a crashed run's folder is swept.
  const config = join(tmpdir(), 'claude-settings-test-temp', `${process.pid}-${randomUUID().replaceAll('-', '')}`)
  mkdirSync(config, { recursive: true })
  try {
    cpSync(join(repo, 'hooks'), join(config, 'hooks'), { recursive: true })
    cpSync(join(repo, 'settings.json'), join(config, 'settings.json'))
    const python = argv => {
      const env = { ...process.env, CLAUDE_CONFIG_DIR: config, PYTHONDONTWRITEBYTECODE: '1' }
      const r = spawnSync(argv[0], argv.slice(1), { encoding: 'utf8', cwd: config, env })
      if (r.error) throw r.error
      return { exitCode: r.status, stdout: r.stdout, stderr: r.stderr }
    }
    const h = await start({ python, env: { CLAUDE_CONFIG_DIR: config } })
    const call = (tool, agentId) => chain(h, 'tool.call', { tool, tool_use_id: tool, ...(agentId ? { agentId } : {}) }, async () => ({ result: 'ran' }))
    for (const tool of ['mcp__ccd_session__hand_off_to_session', 'mcp__ccd_session__spawn_task', 'mcp__x__delete_thing']) {
      const out = await call(tool, 'ag1')
      assert.ok(String(out?.deny ?? '').includes('agent-mcp-kind'), `an agent's ${tool} is not refused by agent-mcp-kind: ${JSON.stringify(out)}`)
    }
    same(await call('mcp__x__get_thing', 'ag1'), { result: 'ran' }, "control: an agent's read")
    // The guard matcher names this one, so the guard judges it and the mod does not spend an override on it again.
    same(await call('mcp__github__issue_write', 'ag1'), { result: 'ran' }, 'control: a name the guard matcher judges')
    const before = h.pythonCalls.length
    same(await call('mcp__x__delete_thing'), { result: 'ran' }, "control: the session's own call")
    same(h.pythonCalls.length, before, "python starts for the session's own call")
    // `python` is tried when `python3` fails, so a judgment that runs there still passes a read.
    // The second attempt runs the interpreter this machine has: a Mac has no `python`.
    const second = process.platform === 'win32' ? 'python' : 'python3'
    let tries = 0
    h.python = argv => { if (++tries === 1) throw new Error('python3 failed'); return python([second, ...argv.slice(1)]) }
    same(await call('mcp__x__get_thing', 'ag1'), { result: 'ran' }, "control: an agent's read judged by the second interpreter")
    same(tries, 2, 'interpreters tried')
    // A judgment that cannot run refuses the agent's call, a read too, and says so.
    const broken = { 'throws': () => { throw new Error('python failed') }, 'exits nonzero': () => ({ exitCode: 1, stdout: '', stderr: 'boom' }) }
    for (const [how, run] of Object.entries(broken)) {
      h.python = run
      const notes = () => h.logs.filter(l => l.text.includes('agent MCP call not judged')).length
      const noted = notes()
      const out = await call('mcp__x__get_thing', 'ag1')
      const deny = String(out?.deny ?? '')
      assert.ok(/did not run/i.test(deny) && /again/i.test(deny), `a python run that ${how} does not refuse the agent's call with "did not run" and "again": ${JSON.stringify(out)}`)
      same(notes(), noted + 1, `notes after a python run that ${how}`)
      same(await call('mcp__x__delete_thing'), { result: 'ran' }, `control: the session's own call while python ${how}`)
    }
    // A session id that cannot be read does not stop the judgment: the write is still refused and the read still passes.
    h.python = python
    h.$.session.id = async () => { throw new Error('session id unread') }
    const blind = await call('mcp__x__delete_thing', 'ag1')
    assert.ok(String(blind?.deny ?? '').includes('agent-mcp-kind'), `with no session id, an agent's write is not refused by agent-mcp-kind: ${JSON.stringify(blind)}`)
    same(await call('mcp__x__get_thing', 'ag1'), { result: 'ran' }, "control: an agent's read with no session id")
  } finally {
    rmSync(config, { recursive: true, force: true })
  }
})

await test('agent-mcp-kind: when the tool.call hook itself fails before next, an agent MCP call is refused', async () => {
  const h = await start()
  // The hook the host runs for this call, and the handler its registration left for a failure.
  const e = { tool: 'mcp__x__delete_thing', tool_use_id: 'm1', agentId: 'ag1' }
  const hook = h.hooks.find(x => x.event === 'tool.call' && x.onFail && Object.entries(x.matcher).every(([k, v]) => e[k] === v))
  assert.ok(hook, 'no tool.call hook with a failure handler takes an agent MCP call')
  const failed = async (event, called) => {
    let ran = 0
    const next = Object.assign(async () => { ran++; return { result: 'ran' } }, { called, error: { kind: 'throw', message: 'boom' } })
    return { out: await hook.onFail(h.$, event, next), ran }
  }
  same(await failed({ ...e, agentId: undefined }, false), { out: { result: 'ran' }, ran: 1 }, "control: the session's own MCP call")
  same(await failed({ ...e, tool: 'Bash' }, false), { out: { result: 'ran' }, ran: 1 }, "control: an agent's call of another tool")
  same(await failed(e, true), { out: { result: 'ran' }, ran: 1 }, 'control: a call that had already run keeps its result')
  const { out, ran } = await failed(e, false)
  assert.ok(/did not run/i.test(String(out?.deny ?? '')), `an agent's MCP call passes unjudged when the hook fails: ${JSON.stringify(out)}`)
  same(ran, 0, 'runs of the refused call')
})

// ---- the Agent tool's description (tool.describe)

const SELF = "Do the work yourself when it is a handful of tool calls or a lookup whose target you already know; don't delegate a check you could run inline."
const DOUBT = "When in doubt, don't spawn."
const REVIEW = "Delegate review only when you want a read that isn't anchored on yours \u2014 then give it the code, not your conclusion."
const ONCE = "Once you've delegated something, don't also run it yourself; wait for the result."
const around = paragraph => `Launch a new agent.\n\n${paragraph}\n\n## Writing the prompt\n\nBrief the agent like a colleague.`
// The host answers with the description it was given, so a hook may rewrite either what goes down the chain or what comes back.
const describeTool = async (h, tool, description) =>
  (await chain(h, 'tool.describe', { tool, description }, async e => ({ description: e.description }))).description
// The space a removed sentence leaves at either end of its line is free; every other character, line breaks included, is pinned.
const trimmed = text => text.replace(/[ \t]+/g, ' ').replace(/ ?\n ?/g, '\n')

await test("agent description: the do-it-yourself and when-in-doubt sentences are cut, and nothing else", async () => {
  const h = await start()
  const got = await describeTool(h, 'Agent', around(`${SELF} ${REVIEW} ${ONCE} ${DOUBT}`))
  same(trimmed(got), around(`${REVIEW} ${ONCE}`), 'Agent description after the cut')
})

await test('agent description: a text without those sentences, or another tool with them, passes through unchanged', async () => {
  const h = await start()
  const changed = around(`Do the work yourself when it is quick. ${REVIEW} ${ONCE} When in doubt, ask.`)
  for (const [tool, text] of [['Agent', changed], ['Agent', ''], ['Bash', around(`${SELF} ${REVIEW} ${ONCE} ${DOUBT}`)]]) {
    same(await describeTool(h, tool, text), text, `${tool} description`)
  }
})

const fails =results.filter(r => r.startsWith('FAIL')).length
console.log(results.join('\n'))
console.log(`session-board pins: ${results.length - fails} pass, ${fails} fail of ${results.length}`)
if (fails || results.length === 0) process.exitCode = 1
