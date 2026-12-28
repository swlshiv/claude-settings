// git-mail: the beat of an idle session is its mail watcher (decision session-messages, "The doorbell: mail wait"). The
// mailbox logic is bin/mail (hooks/mail.py): `peek` finds new mail, and says nothing while a live `mail wait` or the
// session's do-not-wake mark stands; `mark` records what the host took. Every host call sits in a try: a mod error never
// breaks a session. No model call anywhere. The host reads on(...) and $.noun.method(...) from source, so they are spelled
// literally, and helpers that take $ are top-level functions.
const BEAT_MS = 30_000
const FRESH_MS = 20_000 // under one beat, so a lone session checks on each beat
const TIMEOUT_MS = 30_000
const TIP_KEY = 'mailtip' // { tip, at }: the mailbox's tip as last read by any session

let beat = null
let watches = false // a mailbox is set, read once at session start: a beat reads no variable for it
let working = false // a turn runs
let ended = false
let checking = false
let tip = '' // the mail tip this session last dealt with
let tipFor = '' // the id tip belongs to
let turns = 0 // turn starts: a check that began before the latest one keeps no tip
let staleId = '' // after /clear: the id the host may still answer until the new one binds

export function register(on) {
  on('session.start', async ($, e, next) => {
    const result = await next(e)
    try { await startUp($) } catch (err) { note($, 'start failed: ' + (err && err.message)) }
    return result
  })

  on('session.end', async ($, e, next) => {
    tip = ''
    if (e.reason === 'clear' || e.reason === 'resume') staleId = e.sessionId // the process goes on, and so does the beat
    else {
      ended = true
      if (beat) beat.cancel()
      beat = null
    }
    return next(e)
  })

  on('turn.start', async ($, e, next) => {
    if (!e.agentId) {
      working = true
      turns++
      tip = '' // a turn can change the folder or a lease: the next check reads the mailbox whole
    }
    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    if (!e.agentId) working = false
    return next(e)
  })
}

async function startUp($) {
  ended = false
  working = false
  tip = ''
  staleId = ''
  watches = !!(await $.env.get('MAILBOX_REPO'))
  if (beat) beat.cancel()
  beat = watches ? $.clock.every(BEAT_MS, () => { void check($) }) : null
}

// One check. The tip is shared in the store, so an unmoved mailbox costs one check per beat for the whole machine. Ids are
// marked only after the host takes the prompt, so a failed send is tried again.
async function check($) {
  if (checking || working || !watches) return
  checking = true
  const mine = turns
  try {
    const id = await $.session.id()
    if (ended || !id || id === staleId) return
    if (id !== tipFor) { tipFor = id; tip = '' }
    const now = await $.clock.now()
    const shared = await $.store.get(TIP_KEY)
    if (tip && shared && shared.tip === tip && now - shared.at >= 0 && now - shared.at < FRESH_MS) return
    const out = await mail($, ['peek', '--session', id, ...(tip ? ['--tip', tip] : [])])
    if (out === null) return
    const found = JSON.parse(out)
    if (found.tip) await $.store.set(TIP_KEY, { tip: found.tip, at: now })
    if (found.keys.length) {
      if (ended || working) return
      const text = ['git-mail: new git mail for this session. Run its read command, and take it before you act on it.', ...found.lines].join('\n')
      const sent = await $.prompt.submit({ text }) // a plugin's prompt, never the person's words
      if (sent && sent.drop) return note($, 'mail prompt dropped: ' + clean(sent.drop))
      await mail($, ['mark', '--session', id, ...found.keys])
    }
    if (mine === turns) tip = found.tip || ''
  } catch (err) { note($, 'mail check failed: ' + (err && err.message)) } finally { checking = false }
}

// bin/mail's stdout, or null when it did not exit 0 (exit 3: a `mail wait` watches, or the session is not to be woken).
async function mail($, args) {
  const profile = (await $.env.get('USERPROFILE')) || ''
  const win = /^[A-Za-z]:[\\/]/.test(profile) // a drive-letter USERPROFILE means Windows; the mod has no platform call
  const sep = win ? '\\' : '/'
  const home = (win ? profile : (await $.env.get('HOME')) || profile)
  const config = (await $.env.get('CLAUDE_CONFIG_DIR')) || (home ? home + sep + '.claude' : '')
  if (!config) return null
  const cwd = await $.session.cwd()
  for (const py of win ? ['python', 'python3'] : ['python3', 'python']) {
    try {
      const r = await bounded($, $.process.run([py, '-I', '-B', config + sep + 'bin' + sep + 'mail', ...args], { cwd, timeoutMs: TIMEOUT_MS }))
      if (r.exitCode === 0) return String(r.stdout)
      if (r.exitCode === 3) return null
      note($, 'mail unknown: ' + clean(String(r.stderr).trim().split('\n').pop()))
      if (r.exitCode === 2) return null
    } catch (err) { note($, 'mail did not run: ' + clean(err && err.message)) }
  }
  return null
}

// A process run the host never settles would leave the watcher checking for ever: give up 1 s past its own timeout.
function bounded($, p) {
  return new Promise((resolve, reject) => {
    const timer = $.clock.after(TIMEOUT_MS + 1000, () => reject(new Error('timed out')))
    p.then(v => { timer.cancel(); resolve(v) }, err => { timer.cancel(); reject(err) })
  })
}

const clean = v => String(v).replace(/[\p{C}]/gu, ' ').slice(0, 120)

// One line in the debug log (claude --debug) and nothing else.
function note($, text) {
  try { $.ui.log('git-mail: ' + text, { to: 'debug' }) } catch { /* nothing to do */ }
}
