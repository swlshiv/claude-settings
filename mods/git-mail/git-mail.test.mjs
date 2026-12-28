// Pins for the git-mail mod (decision session-messages, "The doorbell: mail wait"): the beat of an idle session is its
// mail watcher. The mailbox itself is bin/mail (hooks/test_mail_wait.py), faked here as process.run.
// Run: node mods/git-mail/git-mail.test.mjs
import assert from 'node:assert/strict'
import { fileURLToPath, pathToFileURL } from 'node:url'

const REGISTER = fileURLToPath(new URL('./hooks/register.mjs', import.meta.url))
const NOW = 1_800_000_000_000
const BEAT_MS = 30_000
const ID = 'aaaaaaaa-1111-2222-3333-444444444444'
const MAIL_KEY = 'pc/box/o-r/' + ID + '/0a1b2c3d4e01'
const LINE = 'mail: new 0a1b2c3d4e01 from x kind inform; read: `mail read`'
const ENV = { MAILBOX_REPO: 'repo', HOME: '/home/u' }
const ANSWER = { tip: 't1', lines: [LINE], keys: [MAIL_KEY] }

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

const settle = () => new Promise(r => setImmediate(r))
const answers = argv => ({ exitCode: 0, stdout: argv.includes('peek') ? JSON.stringify(ANSWER) + '\n' : '', stderr: '' })
let loads = 0

// A fake host with only the calls the mod makes, started once through session.start.
async function mailHost({ env = ENV, python = answers, submitFails = false } = {}) {
  const h = { now: NOW, submitFails, hooks: {}, beats: [], calls: [], submits: [], logs: [], store: new Map() }
  const $ = {
    env: { get: async k => env[k] },
    clock: {
      now: async () => h.now,
      every: (ms, fn) => { const b = { fn, ms, live: true }; h.beats.push(b); return { cancel() { b.live = false } } },
      after: () => ({ cancel() {} }),
    },
    store: { get: async k => h.store.get(k), set: async (k, v) => { h.store.set(k, v) } },
    session: { id: async () => ID, cwd: async () => '/home/u/repo' },
    process: { run: async argv => { h.calls.push(argv); return python(argv) } },
    prompt: { submit: async o => { if (h.submitFails) throw new Error('no session to take the prompt'); h.submits.push({ ...o }); return {} } },
    ui: { log: text => { h.logs.push(String(text)) } },
  }
  const { register } = await import(pathToFileURL(REGISTER).href + '?case=' + ++loads)
  register((event, fn) => { h.hooks[event] = fn })
  h.fire = async (event, e = {}) => h.hooks[event]?.($, e, async () => undefined)
  await h.fire('session.start')
  await settle()
  return h
}
const tickBeat = async h => { for (const b of h.beats.filter(x => x.live)) b.fn(); await settle() }
const mailCalls = (h, verb) => h.calls.filter(a => a.includes(verb))

await test('mail: an idle beat, local or cloud, sends new mail as one plugin prompt, marks it after, and reads nothing again while the tip stands', async () => {
  for (const [name, env] of [['local', ENV], ['cloud', { ...ENV, CLAUDE_CODE_REMOTE: 'true' }]]) {
    const h = await mailHost({ env })
    await tickBeat(h)
    same(h.submits.map(s => [s.text.includes(LINE), s.asUser]), [[true, undefined]], `${name}: one prompt, not as the person`)
    same(mailCalls(h, 'mark').map(a => a.at(-1)), [MAIL_KEY], `${name}: the id is marked after the submit`)
    same(h.store.get('mailtip'), { tip: 't1', at: NOW }, `${name}: the tip is shared`)
    await tickBeat(h)
    same(mailCalls(h, 'peek').length, 1, `${name}: a fresh equal tip starts no process`)
    h.now = NOW + BEAT_MS
    await tickBeat(h)
    same(mailCalls(h, 'peek').length, 2, `${name}: a stale tip is checked again`)
    same(mailCalls(h, 'peek')[1].slice(-2), ['--tip', 't1'], `${name}: the last tip goes with the check`)
  }
})

await test('mail: a refused submit marks nothing and the next beat tries again', async () => {
  const h = await mailHost({ submitFails: true })
  await tickBeat(h)
  same(mailCalls(h, 'mark'), [], 'nothing marked')
  h.submitFails = false
  await tickBeat(h)
  same(h.submits.length, 1, 'sent on the next beat')
})

await test('mail: nothing is checked in a working turn or with no mailbox', async () => {
  const cases = { working: await mailHost(), nobox: await mailHost({ env: { HOME: '/home/u' } }) }
  await cases.working.fire('turn.start', { text: '', turnId: 't1' })
  for (const [name, h] of Object.entries(cases)) {
    await tickBeat(h)
    same([mailCalls(h, 'peek').length, h.submits.length], [0, 0], name)
  }
})

await test('mail: a check that cannot read (exit 2), or is told to stay quiet (exit 3), sends nothing and keeps looking', async () => {
  // Exit 3 is a live `mail wait` or the do-not-wake mark: one start per beat and no log line.
  for (const exitCode of [2, 3]) {
    const h = await mailHost({ python: () => ({ exitCode, stdout: '', stderr: 'mail unknown: x' }) })
    await tickBeat(h)
    await tickBeat(h)
    same([mailCalls(h, 'peek').length, h.submits.length, h.logs.length], [2, 0, exitCode === 2 ? 2 : 0], `exit ${exitCode}: two checks, no prompt, log lines`)
  }
})

await test('mail: a turn may change the session\'s folder or leases, so the check after it asks again with no last tip', async () => {
  const h = await mailHost()
  await tickBeat(h)
  await h.fire('turn.start', { text: '', turnId: 't1' })
  await h.fire('turn.complete', { turnId: 't1' })
  await tickBeat(h)
  same(mailCalls(h, 'peek').map(a => a.includes('--tip')), [false, false], 'no tip goes with the check after a turn')
})

const fails = results.filter(r => r.startsWith('FAIL')).length
console.log(results.join('\n'))
console.log(`git-mail pins: ${results.length - fails} pass, ${fails} fail of ${results.length}`)
if (fails || results.length === 0) process.exitCode = 1
