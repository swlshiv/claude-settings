// session-board: one entry per session in the shared store, a pane that reads them, and /safe-stop.
// Every host call sits in a try: a mod error never breaks a session. No model call anywhere.
// The host reads on(...) and $.noun.method(...) from source, so they are spelled literally,
// and helpers that take $ are top-level functions.
import {
  AGENTS_TIMEOUT_MS, GC_MS, GIT_IDLE_MS, GIT_TIMEOUT_MS, GRACE_MS, HEARTBEAT_MS, MAX_KEYS, MAX_PATH, MAX_POLLS, READ_BUDGET_MS,
  bandText, baseName, clean, cleanPath, detailLines, gitArgs, headerText, isSessionId, isUserOrigin, makeTracker,
  agentRows, configDir, mergeRows, num, parseStatus, readDetail, readEntry, rowText, safeStopMessage, safeStopPlan,
  BRAKE_PY, START_LOAD_PY, AGENT_MCP_NOT_RUN, AGENT_MCP_PY, agentMcpInput, LANE_START_TOOL, LOCAL_START_TOOLS, takeLanePass, BRAKE_RULE, BRAKE_LEVELS, BRAKE_LEVELS_KEY, BRAKE_DEFAULT_LINES, SAFE_STOP_SENT, brakeLines, brakeLowest, brakeReading, brakeLevelAt, brakeReadout, brakeRefusal, brakeRows, brakeSource, brakeWindDown, parseLinesText,
  accountReading, readSaved, resumeMessage, isPersonPrompt,
  INTERCOM_CHECK_ROW, LATER_FILTERED, intercomDue, filterRows, matchCounts, intercomList, INTERCOM_STATES, activeText, byRepo, clockText, intercomClock, intercomLate, intercomState, intercomMatch, intercomNoMatch, intercomPreview, intercomText, isFresh, parseFilter, parseIntercom, readIntercom, readIntercomDraft, skipClash,
  BRAKE_KEEPS_LINE, BRAKE_MODES, brakeSummary, cpuLimits, cpuLines, hasReset, modeInForce, parseLineEdit, parseLines, parseLoad, shortTime,
  GUARD_PY, QUESTION_RULE, answered, liveAgentCount, questionRefusal, startedCount, startsSession, stoppedTaskId, goneTaskId, taskNotice,
  cutAgentSentences,
} from './lib.mjs'

const PANE = 'session-board'
const BRAKE_PANE = 'session-board-brake' // the /brake pane
const INTERCOM_PANE = 'session-board-intercom' // the /intercom pane
const tracker = makeTracker()
let beat = null // the heartbeat timer
let sid = '' // this session's id, read again on every write (a /clear changes it)
let staleId = '' // after /clear: the id the host may still answer until the new one binds
let watching = false // /board ran and its pane is open: the heartbeat also refreshes the board
let polls = 0 // board refreshes on the heartbeat since the last /board
let gitBusy = false // a heartbeat git read is running
let gen = 0 // counts turn starts: a git read that began in an earlier count is dropped when it lands
let ended = false // the session ended: nothing is written after that
const retired = new Set() // ids a /clear or resume left behind: a write that lands late is removed again
let gitNextAt = 0 // an idle beat reads git from this time on; every read moves it GIT_IDLE_MS ahead
let lastDetail = '' // the detail record as last written, without its stamp
let board = null // { rows, band, note, now, hidden }
let view = { id: null, detail: null } // id null: all-sessions view
const bgTasks = new Set() // background command and workflow task ids seen to start and not yet seen to end
const START_CHECK_MS = 10_000 // the run's own stop for a start with no name to check
// A prompt with a Step or Ruling line reads and fetches records. Each git start stops on a hang (decision hang-stop), so
// the run takes the longest the app allows $.process.run (its mod types: 30 s when absent, ten minutes at most).
const APP_PROCESS_MAX_MS = 600_000
const START_PROMPT_MAX = 30_000
const START_PROMPT_MAX_WIN = 20_000
const lanePasses = new Set() // start_lane events that cleared the brakes and still run (takeLanePass)
let started = 0 // sessions this one started; kept in its start record (started:<id>) across a reload or restart
let startedFor = '' // the id whose start record holds the count now; '' makes the next write store it
let startedLoad = true // the bound id's start record is not read yet: true at each session start and after a resume
let startedOwner = '' // the id the count belongs to; '' while none is bound
let usage = null // the higher all-models window at the last session.measure, or null with no reading
let usageWindows = [] // each window read then: { kind, percentUsed, resetsAt }
let own // this session's own last reading, { at, windows }: null when it held no window, undefined before any
let resuming = false // a resume prompt is being sent
let brake = { lines: BRAKE_DEFAULT_LINES.slice(), custom: false, rows: BRAKE_LEVELS } // the lines in force, set at each session.measure
let sharedLines = null // the userConfig option brake_lines as five numbers, or null when it is missing or bad
let windLine = 0 // the wind-down line the marker was set under: a crossing ends under the lower of this and the line now
let windFor = '' // the id whose wind-down marker (store key brake:<id>) is known to be set
let windClear = '' // the id whose wind-down marker is known to be absent
let winding = false // a wind-down is being sent
let delivering = false // an intercom message is being sent
let marking = false // the do-not-wake mark is being synced
let markAgain = false // a change landed during that sync
let markIs = '' // '<id>:<held>' as last synced, '' when unknown
let mailbox = false // MAILBOX_REPO is set, read once at session start: with none the mark has no reader
let intercomOpen = false // the /intercom pane is open: a command and a beat redraw it
let intercomData = null // the pane's one read of the store, as a promise: null reads again at the next render
let intercomPending = false // that read held a message with a state that can still change
let intercomPick = '' // the item the pane shows: 'draft', a message's store key, or '' for the first
const intercomOpenRepos = new Set() // repo groups the pane shows: every group starts closed
let intercomConfirm = null // the second press: { draft, ids, to }, the list Send showed. A new object at each Send
let intercomDropped = null // the draft Drop draft removed, as stored, for Put it back
let intercomSaid = null // the last write press's answer: { rows, color, at }. at: the places beside its control
let intercomBusy = false // a write press is running: a second press is dropped
let brakeOpen = false // the /brake pane is open: a new reading redraws it
let brakeDraft = null // the line editor's draft, { lines, sel }: kept in memory until Save lines, Cancel or the session's end
let brakeNote = { lines: '', mode: '', refused: false } // the last press's answer beside the line editor and beside the mode switch; refused: the lines answer is a refusal
let loadedAt = null // when this process first started the mod: a session open at a message's due time gets it
const cleared = new Set() // ids a /clear left behind: a message listed under one still reaches this session

export function register(on, options) {
  sharedLines = parseLinesText(options?.brake_lines)
  const atLoad = brakeLines(null, sharedLines).lines // in force until the first reading reads the store
  brake = { lines: atLoad, custom: false, rows: brakeRows(atLoad) }
  on('session.start', async ($, e, next) => {
    const result = await next(e)
    try { await startUp($) } catch (err) { note($, 'start failed: ' + (err && err.message)) } // never breaks a session
    return result
  })

  on('session.end', async ($, e, next) => {
    try {
      if (e.reason !== 'clear' && e.reason !== 'resume') ended = true // first: no write lands between the deletes and the flag
      intercomData = null // the draft goes with the session, and so does what the pane was showing
      intercomPick = ''
      intercomForget()
      if (isSessionId(e.sessionId)) {
        await $.store.delete('sess:' + e.sessionId)
        await $.store.delete('detail:' + e.sessionId)
        await $.store.delete('brake:' + e.sessionId)
        await $.store.delete('stopped:' + e.sessionId)
        await $.store.delete('resume:' + e.sessionId)
        await $.store.delete('intercom-draft:' + e.sessionId)
        await soon($, dropHoldMark($, e.sessionId))
      }
      if (e.reason === 'clear' || e.reason === 'resume') redrawIntercom($) // after the deletes, so an open pane drops the draft
      if (e.reason === 'clear' || e.reason === 'resume') {
        // The process goes on under a new id and no session.start fires. The heartbeat keeps
        // running and reads the id again each beat. Until the new id binds the host still
        // answers the old one: write nothing for it.
        staleId = e.sessionId
        if (isSessionId(e.sessionId)) retired.add(e.sessionId)
        if (e.reason === 'clear' && isSessionId(e.sessionId)) cleared.add(e.sessionId)
        // A resume puts another conversation in this process: its own count, read once its id binds.
        // A /clear goes on with the same work: the count carries to the new id.
        // Another conversation is not the one a message was listed for, so the cleared ids no longer lead to it.
        if (e.reason === 'resume') { started = 0; startedLoad = true; cleared.clear() }
        startedFor = ''
        startedOwner = ''
        lastDetail = ''
        tracker.reset()
        // A /clear is activity: without a time the new session reads active unknown until its first turn.
        if (e.reason === 'clear') tracker.touch(await clockAt($))
        await setRepo($)
        $.clock.after(1500, () => { void (async () => { await refreshGit($); await tick($) })() })
      } else {
        if (beat) beat.cancel()
        beat = null
        tracker.reset()
      }
    } catch (err) { note($, 'end failed: ' + (err && err.message)) } // a killed session leaves its entry: the 2-minute rule hides it
    return next(e)
  })

  on('turn.start', async ($, e, next) => {
    const result = await next(e)
    if (!e.agentId) {
      gen++
      tracker.turnStart() // working first: the clock read below can wait, and a beat in between must not write waiting
      tracker.touch(await clockAt($))
      // All run on their own; the hook waits at most GRACE_MS.
      await soon($, Promise.all([loadReadings($), flush($, false)]))
    }
    return result
  })

  // The stop mark clears on the person's own prompt, by its origin: the turn's text cannot tell it from a prompt the mod or a
  // notice sent. The prompt enters first, so the store never holds it back, and a prompt that is dropped keeps the mark. No
  // .catch(next): after next() it would enter the prompt a second time.
  on('prompt.submit', async ($, e, next) => {
    const result = await next(e)
    try {
      if (isPersonPrompt(e.origin) && !(result && result.drop)) await soon($, unmarkStopped($))
    } catch (err) { note($, 'stop mark not cleared: ' + (err && err.message)) }
    return result
  })

  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    try {
      if (!e.agentId) { tracker.turnComplete(e); tracker.touch(await clockAt($)) }
      await soon($, refreshAll($, !e.agentId))
    } catch (err) { note($, 'turn end failed: ' + (err && err.message)) }
    return result
  })

  // A client attached: read git once, so the board is current for the person who just looked.
  on('session.attach', async ($, e, next) => {
    const result = await next(e)
    try { await soon($, refreshAll($, true)) } catch (err) { note($, 'attach failed: ' + (err && err.message)) }
    return result
  })

  // Observes only. The verdict is the rest of the chain's: an "ask" is the waiting signal.
  on('tool.check', async ($, e, next) => {
    const result = await next(e)
    try {
      const verdict = result && typeof result === 'object' ? result.decision : undefined
      tracker.toolCheck({ tool: e.tool, input: e.input, id: e.tool_use_id, verdict })
      if (verdict === 'ask' && e.tool_use_id) await soon($, flush($, false))
    } catch { /* observing never changes the verdict */ }
    return result
  }).catch(($, e, next) => next(e)) // a failure here lets the tool run as the others decided

  // The host runs the permission check inside next(): the ask is answered once next() returns.
  on('tool.call', async ($, e, next) => {
    try {
      // tool.call carries the tool's arguments on `e` itself (`e.command`, `e.file_path`), never `e.input`.
      // The usage brake (rule usage-brake), the rows of BRAKE_LEVELS. Refused here, because only tool.call carries the agent's id: the
      // main loop and each agent are stopped alike. It is part of this hook, not a second registration or a helper: the host
      // refuses a module that registers one event twice without a matcher, or passes $ to an inner function. Under the lowest
      // row it reads nothing and starts nothing. A refusal asks hooks/override.py in one python start, which also writes the
      // guard.log line, and still reaches the cleanup below. A failure here lets the call through.
      // One start_lane is checked once. The start_session it raises spends its pass and meets neither brake: a second check would
      // spend a one-act override and refuse the lifted start.
      if (!takeLanePass(lanePasses, e, next.origin)) {
        try {
          if (typeof usage === 'number' && usage >= brakeLowest(brake.rows)) {
            const id = await ident($)
            const live = brakeLevelAt(usageWindows, await $.clock.now())
            const refusal = brakeRefusal(live.level, e.tool, e, id, e.agentId, brake.rows, live.name)
            if (refusal) {
              const verdict = await brakeLift($, id, e.agentId, e.tool, refusal.matched)
              if (!verdict.lifted) return { deny: refusal.reason + (verdict.offer ? ' ' + verdict.offer : '') }
            }
          }
        } catch { /* a brake that fails refuses nothing */ }
        // The load brake and the prompt checks at a session start, after the usage brake and apart from its usage test
        // (rule load-brake, decision lane-brief-from-step).
        try {
          if (LOCAL_START_TOOLS.includes(e.tool)) {
            const deny = await startRefusal($, await ident($), e)
            if (deny) return { deny }
          }
        } catch { /* a brake that fails refuses nothing */ }
      }
      // Rule agent-mcp-kind, for an agent's MCP call: the guard's matcher cannot name a tool it does not know.
      if (e.agentId && String(e.tool).startsWith('mcp__')) {
        let deny
        try { deny = await agentMcpRefusal($, await ident($), e) } catch (err) {
          note($, 'agent MCP call not judged: ' + clean(err && err.message, 100))
          deny = AGENT_MCP_NOT_RUN
        }
        if (deny) return { deny }
      }
      if (e.tool === LANE_START_TOOL) lanePasses.add(e)
      let result
      try { result = await next(e) } catch (err) {
        if (e.tool === 'TaskStop') bgTasks.delete(goneTaskId(err))
        throw err
      } finally {
        lanePasses.delete(e) // a host that raised no inner call leaves no pass behind
      }
      const out = result && result.result
      const task = e.tool === 'Bash' ? out && out.backgroundTaskId : e.tool === 'Workflow' ? out && out.taskId : undefined
      if (typeof task === 'string') bgTasks.add(task)
      // A stopped task sends no tracked notice. A task that already ended answers "No task found": it is gone too.
      if (e.tool === 'TaskStop') bgTasks.delete(answered(result) ? stoppedTaskId(out, e) : goneTaskId(result))
      if (startsSession(e.tool) && answered(result)) {
        started++
        startedFor = ''
        await soon($, flush($, false)) // the count reaches the start record now, not at the next beat
      }
      return result
    } finally {
      try { if (tracker.toolCall(e.tool_use_id)) await soon($, flush($, false)) } catch { /* ignore */ }
    }
  }).catch(($, e, next) => {
    // A hook that failed before next() may never have judged the call, so an agent's MCP call is refused.
    if (!next.called && e.agentId && String(e.tool).startsWith('mcp__')) return { deny: AGENT_MCP_NOT_RUN }
    return next(e)
  })

  // The rate-limit windows. At the wind-down row: one prompt per crossing. The level is set first and synchronously, so the next
  // call already sees it.
  on('session.measure', async ($, e, next) => {
    try { const r = brakeReading(e.rateLimits); usage = r.level; usageWindows = r.windows } catch { usage = null; usageWindows = [] }
    await soon($, Promise.all([readLines($), saveReading($, usageWindows)]))
    if (brakeOpen) $.ui.invalidate('ui.render')
    const result = await next(e)
    try { await soon($, windDown($)) } catch (err) { note($, 'wind-down failed: ' + (err && err.message)) }
    try { await soon($, syncHoldMark($)) } catch (err) { note($, 'do-not-wake mark failed: ' + (err && err.message)) }
    return result
  }).catch(($, e, next) => next(e))

  // The question-box check: refuse AskUserQuestion while this session's agents or background
  // tasks run, or once it has started another session. Reads the agent list once per box, on
  // demand, and not at all once a session was started; no timer, no new process unless it writes a
  // guard.log line. An unreadable list fails open and says unknown.
  on('tool.check', { tool: 'AskUserQuestion' }, async ($, e, next) => {
    const result = await next(e)
    if (result && result.decision === 'deny') return result
    await soon($, bindStarted($))
    if (started) {
      await soon($, guardLog($, 'deny', `started=${started} tasks=${bgTasks.size}`))
      return { decision: 'deny', reason: questionRefusal(0, bgTasks.size, started) }
    }
    let agents
    try {
      agents = liveAgentCount(await bounded($, $.agent.list()), e.agentId)
    } catch (err) {
      note($, 'question box allowed, running work unknown: ' + (err && err.message))
      await soon($, guardLog($, 'noted', 'unknown: agent list unreadable'))
      return result
    }
    const reason = questionRefusal(agents, bgTasks.size)
    if (!reason) return result
    await soon($, guardLog($, 'deny', `agents=${agents} tasks=${bgTasks.size}`))
    return { decision: 'deny', reason }
  }).catch(($, e, next) => next(e)) // a failure here lets the box through

  on('tool.describe', { tool: 'Agent' }, async ($, e, next) => {
    const result = await next(e)
    try {
      return { ...result, description: cutAgentSentences(result.description) }
    } catch (err) {
      note($, 'Agent description not cut: ' + (err && err.message))
      return result
    }
  })

  // A background task's notice reaches the session when the task ends.
  on('session.receive', async ($, e, next) => {
    try {
      if (e.origin && e.origin.kind === 'task-notification') {
        const t = taskNotice(e.text)
        if (t && t.status !== 'running') bgTasks.delete(t.id)
      }
    } catch { /* observing never changes the delivery */ }
    return next(e)
  }).catch(($, e, next) => next(e))

  on('command.run', { command: 'board' }, async ($, e) => {
    try {
      view = { id: null, detail: null }
      polls = 0
      await loadBoard($)
      if (String(e.args).trim() === 'text') return { text: [boardText(), typeof usage === 'number' ? brakeText(await $.clock.now()) : ''].filter(Boolean).join('\n\n') } // no pane: plain text, also for -p
      watching = true
      const opened = await $.ui.open({ id: PANE, title: 'Session board' })
      $.ui.invalidate('ui.render')
      return { text: opened && opened.isPlaced ? 'Session board opened.' : boardText() }
    } catch (err) {
      return { text: 'board: could not open: ' + clean(err && err.message, 100) }
    }
  })

  // /brake: both brakes. `usage` shows or saves the five lines (bare numbers save them too), kept in the store where every
  // session reads them at its next reading. `load` shows or writes the load brake's mode. A change from an origin on the
  // refusal list (isUserOrigin) is refused, and the load write also needs an attended session (writeMode). Neither check
  // proves that a person typed the command. A refused input changes nothing.
  on('command.run', { command: 'brake' }, async ($, e) => {
    try {
      const args = String(e.args ?? '').trim()
      const [head = ''] = args.split(/\s+/)
      const word = head.toLowerCase()
      const rest = args.slice(head.length).trim()
      if (word === 'load') {
        if (!rest) return { text: await loadText($) }
        const want = parseLoad(rest)
        if (!want) return { text: 'brake: nothing written. Say /brake load light, turbo or normal, then a length such as 8h or 30m if you want one.' }
        if (!isUserOrigin(e.origin)) return { text: `brake: ignored. A command from a plugin, a peer, or a schedule does not switch the load brake. Type brake ${want.said} instead.` }
        return { text: await writeMode($, want) }
      }
      if (parseLoad(word)) return { text: `brake: nothing written. Say /brake load ${parseLoad(rest ? args : word)?.said ?? word}.` }
      const given = word === 'usage' ? rest : args
      if (!given) {
        if (!usageWindows.length) await readLines($) // no reading has read the saved lines yet
        if (!args) await openBrakePane($)
        const usageText = brakeText(await $.clock.now())
        return { text: args ? usageText : usageText + '\n\n' + await loadText($) }
      }
      if (!isUserOrigin(e.origin)) return { text: 'brake: ignored. Only the person sets the lines, not a plugin, a peer, or a schedule.' }
      const edit = word === 'usage' ? parseLineEdit(given) : null
      let lines = parseLinesText(given)
      if (edit) {
        const next = brakeLines(await bounded($, $.store.get(BRAKE_LEVELS_KEY)), sharedLines).lines // a failed read saves nothing
        next[edit.row] = edit.n
        lines = parseLines(next)
      }
      if (!lines) {
        await readLines($)
        const words = BRAKE_LEVELS.map(r => r.word).join(', ')
        const why = edit
          ? ['The lines must stay in ascending order.', `Order: ${words}.`, 'Each line is a number from 1 to 100.']
          : ['Save one line with a word and a number:', '/brake usage <word> <n>', `Words: ${words}.`, 'Or save five ascending numbers from 1 to 100:', `/brake usage ${BRAKE_DEFAULT_LINES.join(' ')}`]
        return { text: ['brake: nothing saved.', ...why, '', brakeText(await $.clock.now())].join('\n') }
      }
      await linesSave($, lines)
      return { text: 'Brake lines saved.\n\n' + brakeText(await $.clock.now()) }
    } catch (err) {
      return { text: 'brake: failed, nothing saved: ' + clean(err && err.message, 100) }
    }
  })

  on('command.run', { command: 'safe-stop' }, async ($, e) => {
    try {
      if (!isUserOrigin(e.origin)) return { text: 'safe-stop: ignored. Only the person starts it, not a plugin, a peer, or a schedule.' }
      return { text: await safeStop($, e.args) }
    } catch (err) {
      return { text: 'safe-stop: failed, nothing sent: ' + clean(err && err.message, 100) }
    }
  })

  // /intercom: one typed message for every other local session. A draft shows who gets it and the words; only /intercom
  // confirm, typed in an attended session, or the pane's Send then Yes in an attended local session, writes the message
  // (intercom:<msgId>, or intercomf:<msgId> when it has a filter). Nothing is sent from here: each session's own beat reads the
  // message and prompts itself (deliverIntercom). The origin check and the attended flag do not prove that a person typed the
  // command, as for /brake, and a press carries no origin.
  on('command.run', { command: 'intercom' }, async ($, e) => {
    intercomConfirm = null // a typed command ends the confirm step
    intercomSaid = null
    try {
      return { text: await intercomCommand($, e) }
    } catch (err) {
      return { text: intercomText(['The command failed.', 'Error: ' + clean(err && err.message, 53)]) }
    } finally {
      // After every command, a failed one too: a failed confirm has already dropped the draft.
      redrawIntercom($)
    }
  })

  // The pane closed: stop refreshing the board on the heartbeat.
  on('ui.close', async ($, e, next) => {
    if (e && e.id === PANE) watching = false
    if (e && e.id === BRAKE_PANE) brakeOpen = false
    if (e && e.id === INTERCOM_PANE) { intercomOpen = false; intercomData = null; intercomPending = false; intercomConfirm = null; intercomSaid = null }
    return next(e)
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'Pane', requestId: PANE }, ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    return paneTree($, e, Box, Text, Button)
  })

  on('ui.render', { component: 'Pane', requestId: BRAKE_PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    return brakePaneTree($, e.surface, Box, Text, Button)
  })

  on('ui.render', { component: 'Pane', requestId: INTERCOM_PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    return intercomPaneTree($, Box, Text, Button)
  })
}

// At the wind-down row (88%) and over, one /safe-stop prompt per crossing, the same text /safe-stop sends. The marker
// brake:<id> in the store keeps the crossing across a reload. It clears at the first reading under the lower of the line
// it was set under and the line now, so the next crossing sends again; a jump from 80% to 96% is one crossing and sends one prompt. Only a reading of this session's own
// sends it: a peer's reading wakes no idle session.
async function windDown($) {
  if (winding) return
  winding = true
  try {
    const id = await ident($)
    if (!isSessionId(id) || id === staleId) return
    const at = brakeWindDown(brake.rows)
    const { level } = brakeLevelAt(usageWindows, await $.clock.now()) // null when every window's reset time has passed
    // A reload inside a crossing leaves windFor empty: read the marker first, so its line decides whether the crossing goes on.
    if (windFor !== id && windClear !== id) {
      const marker = await bounded($, $.store.get('brake:' + id))
      if (marker) { windFor = id; windLine = typeof marker.line === 'number' ? marker.line : at }
    }
    if (level === null || (level < at && !(windFor === id && level >= Math.min(at, windLine || at)))) {
      if (windClear === id) return
      await $.store.delete('brake:' + id)
      windClear = id
      windFor = ''
      windLine = 0
      return
    }
    if (windFor === id) { windClear = ''; return }
    if (!(await safeStop($, '', false)).startsWith(SAFE_STOP_SENT)) return note($, 'wind-down prompt not sent')
    await $.store.set('brake:' + id, { at: await $.clock.now(), line: at })
    windLine = at
    windFor = id
    windClear = ''
  } catch (err) { note($, 'wind-down failed: ' + (err && err.message)) } finally { winding = false }
}

// The lines in force, read from the store at each reading: one bounded store read, no process, no timer. A value that is
// missing, bad or out of order, or a read that fails, gives the shared lines, else the defaults, so the brake never turns off.
// With strict set, a failed read throws instead: a pane press must never act on the lines it fell back to.
async function readLines($, strict = false) {
  let raw = null
  try { raw = await bounded($, $.store.get(BRAKE_LEVELS_KEY)) } catch (err) { if (strict) throw err }
  const { lines, custom } = brakeLines(raw, sharedLines)
  brake = { lines, custom, rows: brakeRows(lines) }
}

// The reading just taken is this session's own, and is saved for its peers.
async function saveReading($, windows) {
  try {
    const at = await $.clock.now()
    own = windows.length ? { at, windows } : null
    const id = await ident($)
    if (own && !ended && isSessionId(id) && id !== staleId) await $.store.set('usage:' + id, own)
  } catch (err) { note($, 'usage reading not saved: ' + (err && err.message)) }
}

// Every saved reading by session id, at most MAX_KEYS. One a day old, or one that holds no reading, is deleted.
async function savedReadings($) {
  const out = new Map()
  const now = await $.clock.now()
  const keys = (await bounded($, $.store.keys())).filter(k => typeof k === 'string' && k.startsWith('usage:')).slice(-MAX_KEYS)
  await Promise.all(keys.map(async k => {
    try {
      const reading = readSaved(await bounded($, $.store.get(k)))
      if (reading && now - reading.at <= GC_MS) out.set(k.slice(6), reading)
      else await $.store.delete(k)
    } catch { /* one bad key hides one reading */ }
  }))
  return out
}

// The reading in force: this session's own, or a newer one that a peer of the same account saved. Read at turn.start and on
// each beat, never on a tool call, since an idle session gets no reading. With no reading of its own a session uses none.
// After a reload it reads its own saved one back first.
async function loadReadings($) {
  try {
    const id = await ident($)
    if (!isSessionId(id) || id === staleId) return
    if (own === undefined) {
      const saved = readSaved(await bounded($, $.store.get('usage:' + id)))
      if (saved && own === undefined) { own = saved; await readLines($) }
    }
    if (!own) return
    const peers = await savedReadings($)
    if (!own) return // a reading with no window landed meanwhile
    usageWindows = accountReading(own, [...peers.values()]).windows
    usage = Math.max(...usageWindows.map(w => w.percentUsed))
  } catch (err) { note($, 'usage readings not read: ' + (err && err.message)) }
}

// A Resume press on any board saves resume:<id>. A session reads only its own, on its beat, and prompts only itself. It
// waits while its live level is at or over the wind-down line. A send that fails drops the request and keeps the stop mark,
// so the board still shows Resume.
async function resume($) {
  if (resuming) return
  resuming = true
  try {
    const id = await ident($)
    if (ended || !isSessionId(id) || id === staleId) return
    if (!(await bounded($, $.store.get('resume:' + id)))) return
    await readLines($)
    const { level } = brakeLevelAt(usageWindows, await $.clock.now())
    if (level !== null && level >= brakeWindDown(brake.rows)) return
    await $.store.delete('resume:' + id)
    const { paths, why } = await handoffPaths($, await configFolder($), id, 'plan')
    if (!paths || Array.from(paths.handoff).length > MAX_PATH) return note($, 'resume not sent, no handoff path: ' + why.join('; '))
    const sent = await $.prompt.submit({ text: resumeMessage(cleanPath(paths.handoff)) })
    if (sent && sent.drop) return note($, 'resume dropped: ' + clean(sent.drop, 80))
    await $.store.delete('stopped:' + id)
  } catch (err) { note($, 'resume failed: ' + (err && err.message)) } finally { resuming = false }
}

async function requestResume($, ids) {
  try {
    const at = await $.clock.now()
    for (const id of ids) await $.store.set('resume:' + id, { at })
  } catch (err) { note($, 'resume request not saved: ' + (err && err.message)) }
}

// The host's clock, or null when it fails: a turn event must not break on it, and the entry then keeps its last activity time.
async function clockAt($) {
  try { return await $.clock.now() } catch { return null }
}

// The host's clock offset from UTC in minutes, at `now`.
const clockOffset = now => -new Date(now).getTimezoneOffset()

// The sessions a message would reach now: fresh entries but this session's own, by repo name.
async function intercomRecipients($, id, now) {
  const { entries } = await readEntries($)
  return [...entries]
    .filter(([k, en]) => k !== id && isFresh(en, now))
    .map(([k, en]) => ({ id: k, repo: en.repo || k.slice(0, 8), branch: en.branch, state: en.state, act: en.act }))
    .sort((a, b) => (a.repo < b.repo ? -1 : a.repo > b.repo ? 1 : a.id < b.id ? -1 : 1))
}

// The recipients of a draft: every one for no filter, else those the filter keeps. `refuse` is set when the filter cannot run:
// it no longer parses, a skip id names two sessions, or it keeps none.
async function intercomTargets($, id, now, filter) {
  const all = await intercomRecipients($, id, now)
  if (!filter) return { to: all, all }
  const f = parseFilter(filter)
  if (!f.ok) return { to: [], all, refuse: ['Nothing was saved.', ...f.why] }
  const clash = skipClash(f, all, now)
  if (clash.length) return { to: [], all, refuse: ['Nothing was saved.', ...clash] }
  const m = intercomMatch(f, all, now)
  const rows = filterRows(f, all)
  return { to: m.kept, all, rows, dropped: m.dropped, noAct: m.noAct, missing: m.missing, refuse: m.kept.length ? null : intercomNoMatch(rows, m.dropped, m.noAct, false, m.missing).split('\n') }
}

// A filtered message lives under intercomf: with its acks under ackf:, keys a mod from before filters never scans: it reads only
// intercom: and ack:, and would delete or send a filtered message to every session.
const icKey = (filtered, msgId) => (filtered ? 'intercomf:' : 'intercom:') + msgId
const isIcKey = k => k.startsWith('intercom:') || k.startsWith('intercomf:')
const icParts = k => (k.startsWith('intercomf:') ? { id: k.slice(10), ack: 'ackf:' } : { id: k.slice(9), ack: 'ack:' })

const ownName = (now, id) => tracker.entry(now).repo || 'session ' + id.slice(0, 8)

// /intercom: no args lists the messages; a person's words write a draft; confirm turns the draft into the message; cancel drops it.
// Reading is open to any origin. Every write needs the person's origin, and the confirm also an attended session.
async function intercomCommand($, e) {
  const args = String(e.args ?? '').trim()
  const id = await ident($)
  const now = await $.clock.now()
  const offset = clockOffset(now)
  if (!args) {
    await openIntercomPane($) // before the read, so a failed read still has a pane to say so
    return await intercomShow($, now, offset)
  }
  if (!isUserOrigin(e.origin)) return intercomText(['Ignored. Only a person typing it can write a message.', 'Nothing was saved.'])
  if (!isSessionId(id)) return intercomText(['Nothing was saved.', 'This session has no usable id.'])
  const draftKey = 'intercom-draft:' + id
  const word = args.toLowerCase()
  if (word === 'cancel') {
    const draft = readIntercomDraft(await bounded($, $.store.get(draftKey)))
    if (!draft) return intercomText(['There is no draft to drop.'])
    await bounded($, $.store.delete(draftKey))
    return intercomText(['Draft dropped.'])
  }
  if (word === 'confirm') {
    const { cloud, attended } = await attendance($)
    if (cloud) return intercomText(['Nothing was saved.', 'This is a cloud session. It reaches no local session.'])
    if (attended !== '1') return intercomText(['Nothing was saved.', attended === '0' ? 'Nobody is at this session.' : 'Could not tell if anyone is at this session.', 'The draft stays.'])
    const draft = readIntercomDraft(await bounded($, $.store.get(draftKey)))
    if (!draft) return intercomText(['Nothing was saved.', 'There is no draft to confirm.', '', 'To write one, type:', '/intercom <text>'])
    const { to, refuse } = await intercomTargets($, id, now, draft.filter)
    if (refuse) return intercomText([...refuse, '', 'The draft stays.', '', 'To drop it, type:', '/intercom cancel'])
    const { failed, warn } = await writeIntercom($, id, draft, to.map(r => r.id), now)
    if (failed) return intercomText(failed)
    return intercomText([
      'Intercom saved.',
      '',
      to.length ? (draft.filter ? `${to.length} session${to.length === 1 ? ' matches' : 's match'}.` : `${to.length} session${to.length === 1 ? ' is' : 's are'} open now.`) : 'No other session is open now.',
      ...(draft.filter ? (draft.due > now ? [LATER_FILTERED] : []) : draft.due > now ? ['Sessions open at the due time also get it.'] : to.length ? [] : ['Nobody will get it.']),
      `Due ${intercomDue(draft.due, now, offset)}.`,
      ...(warn ? [warn] : []),
      '',
      ...(to.length || (draft.due > now && !draft.filter) ? [INTERCOM_CHECK_ROW] : []),
      'It reaches local sessions only.',
      '',
      'To see each session, type:',
      '/intercom',
    ])
  }
  const parsed = parseIntercom(args, now, offset)
  if (!parsed.ok) return intercomText(['Nothing was saved.', ...parsed.why])
  // A filtered draft is version 2, so a reader from before filters ignores it rather than sending it to every session.
  const draft = { v: parsed.filter ? 2 : 1, at: now, due: parsed.due, action: parsed.action, text: parsed.text, filter: parsed.filter }
  const { to, rows, dropped, noAct, missing, refuse } = await intercomTargets($, id, now, parsed.filter)
  if (refuse) return intercomText(refuse)
  await bounded($, $.store.set(draftKey, draft))
  intercomPick = 'draft'
  intercomDropped = null
  await openIntercomPane($)
  return intercomPreview(draft, { to, rows, dropped, noAct, missing }, offset)
}

// Turns the draft into the message. { key, warn }, or { failed: the rows that say so }. The draft goes first, so a send never
// leaves both a draft and a message. A throw may still follow a write that landed: read the key back before saying nothing was saved.
async function writeIntercom($, id, draft, recipients, now) {
  const key = icKey(!!draft.filter, now.toString(36) + '-' + id.slice(0, 8))
  await bounded($, $.store.delete('intercom-draft:' + id))
  try {
    await bounded($, $.store.set(key, { v: draft.filter ? 2 : 1, from: id, fromName: ownName(now, id), at: now, due: draft.due, action: draft.action, text: draft.text, filter: draft.filter, recipients }))
  } catch (err) {
    let saved = null
    let unknown = false
    try { saved = await bounded($, $.store.get(key)) } catch { unknown = true }
    if (unknown) return { failed: ['Could not tell if it was saved.', 'The draft is gone.', 'If it is not listed, write it again.', '', 'To check, type:', '/intercom'] }
    if (!saved) return { failed: ['The write failed. Nothing was saved.', 'Error: ' + clean(err && err.message, 53), 'The draft is gone. Write it again.'] }
    return { key, warn: 'The write reported an error, but the message was saved.' }
  }
  return { key, warn: '' }
}

// Each message with the state of each listed session, newest first, and the entry of each of those sessions still open.
async function readMessages($) {
  const all = new Set((await bounded($, $.store.keys())).filter(k => typeof k === 'string'))
  const items = []
  for (const k of [...all].filter(isIcKey).slice(-MAX_KEYS)) {
    const msg = readIntercom(await bounded($, $.store.get(k)))
    if (!msg) continue
    // A session reached by its load time is on no list, but its ack names it.
    const { id: mid, ack } = icParts(k)
    const prefix = `${ack}${mid}:`
    const extra = [...all].filter(a => a.startsWith(prefix)).map(a => a.slice(prefix.length)).filter(r => !msg.recipients.includes(r))
    msg.recipients = [...msg.recipients, ...extra]
    const acks = new Map()
    for (const r of msg.recipients) if (all.has(prefix + r)) acks.set(r, await bounded($, $.store.get(prefix + r)))
    items.push({ key: k, msg, acks })
  }
  items.sort((a, b) => b.msg.at - a.msg.at)
  const info = new Map()
  for (const r of new Set(items.flatMap(i => i.msg.recipients))) {
    if (!all.has('sess:' + r)) continue
    const en = readEntry(await bounded($, $.store.get('sess:' + r)))
    if (en) info.set(r, { repo: en.repo || r.slice(0, 8), branch: en.branch, state: en.state, act: en.act })
  }
  return { items, info }
}

async function intercomShow($, now, offset) {
  const { items, info } = await readMessages($)
  return intercomList(items, r => info.get(r) ?? null, now, offset)
}

// ---- The /intercom pane (docs/design/intercom-pane-notes.md, Message first, and intercom-pane-controls-notes.md). Its Buttons
// pick who gets the draft and send it with two presses. A press carries no origin, so each write press checks that the session
// is attended and local. A pick, Send and Drop draft also check that the stored draft is the one their tree drew, Yes that it
// is the one Send showed, and Put it back that its copy is still the dropped one; it never writes over a draft.
async function openIntercomPane($) {
  intercomData = null
  try {
    const opened = await $.ui.open({ id: INTERCOM_PANE, title: 'Intercom' })
    intercomOpen = !!(opened && opened.isPlaced)
    $.ui.invalidate('ui.render')
  } catch (err) { intercomOpen = false; note($, 'intercom pane not opened: ' + (err && err.message)) }
}

// Reads the store again at the next render. It never throws: a pane failure must not change a command's reply.
function redrawIntercom($) {
  intercomData = null
  if (!intercomOpen) return
  try { $.ui.invalidate('ui.render') } catch (err) { note($, 'intercom pane not redrawn: ' + (err && err.message)) }
}

// What the pane draws, read once: { cloud } | { fail } | { now, offset, draft, target, items, info }.
async function intercomSnapshot($) {
  intercomPending = false
  try {
    if ((await $.env.get('CLAUDE_CODE_REMOTE')) === 'true') return { cloud: true }
    const now = await $.clock.now()
    const id = await ident($)
    const draft = isSessionId(id) ? readIntercomDraft(await bounded($, $.store.get('intercom-draft:' + id))) : null
    const who = draft ? await attendance($) : null
    if (who?.cloud) return { cloud: true }
    const target = draft ? await intercomTargets($, id, now, draft.filter) : null
    const { items, info } = await readMessages($)
    // An ack still at sending a beat after its claim was left there, so it no longer counts as able to change.
    const open = (msg, ack) => { const s = intercomState(msg, ack, now); return s === 'may be queued' ? now - ack.at <= HEARTBEAT_MS : s !== 'queued' && s !== 'refused' }
    intercomPending = !!draft || items.some(({ msg, acks }) => now < msg.due || msg.recipients.some(r => info.has(r) && open(msg, acks.get(r))))
    return { now, offset: clockOffset(now), attended: who?.attended, draft, target, items, info }
  } catch (err) { return { fail: clean(err && err.message, 100) || 'unknown error' } }
}

// This session's stored draft as { id, key, raw, draft }. draft is null when there is none.
async function storedDraft($) {
  const id = await ident($)
  if (!isSessionId(id)) return { draft: null }
  const key = 'intercom-draft:' + id
  const raw = await bounded($, $.store.get(key))
  return { id, key, raw, draft: readIntercomDraft(raw) }
}

const sameDraft = (a, b) => JSON.stringify(a) === JSON.stringify(b)

// What the pane keeps in memory between presses, dropped with the session.
function intercomForget() {
  intercomOpenRepos.clear()
  intercomConfirm = null
  intercomDropped = null
  intercomSaid = null
}

// Every write press: one at a time, and only in an attended local session. A refused press writes nothing, ends the confirm
// step, and the redrawn pane says why. at: the places beside the control where the pane draws the answer to a failed press.
async function intercomPress($, work, at = []) {
  if (intercomBusy) return
  intercomBusy = true
  try {
    const { cloud, attended } = await attendance($)
    if (cloud || attended !== '1') {
      intercomConfirm = null
      // With a draft the redrawn card gives the reason. After a drop there is no card to give it.
      if (intercomDropped) intercomSaid = { rows: ['Nothing was written. This press needs an attended local session.'], color: 'warning' }
    } else await work()
  } catch (err) { intercomSaid = { rows: ['Not done: ' + clean(err && err.message, 100)], color: 'error', at } } finally { intercomBusy = false }
  redrawIntercom($)
}

const filterToken = f => [...f.repos.map(r => 'repo:' + r), ...f.states, ...f.windows.map(w => `active:${w.n}${w.unit}`), ...f.skips.map(k => 'skip:' + k)].join(',')

// The answer to a pick or a drop whose drawn draft is no longer the stored one.
const stale = (lead, draft, at) => ({ rows: [lead + (draft ? ' The draft changed, so check it again.' : ' The draft is gone.')], color: 'warning', at })

// A pick writes the drawn draft back with a new filter. A tree whose draft is no longer the stored one writes nothing.
const pickPress = ($, drawn, terms, at) => intercomPress($, async () => {
  const { key, raw, draft } = await storedDraft($)
  if (!draft || !sameDraft(draft, drawn)) { intercomSaid = stale('Nothing was saved.', draft, at); return }
  const filter = filterToken(terms)
  await bounded($, $.store.set(key, { ...raw, v: filter ? 2 : 1, filter }))
  intercomSaid = null
}, at)

// A message can go to these: someone open, or, unfiltered and due later, whoever is open at the due time.
const canSend = (draft, target, now) => !target.refuse && (target.to.length > 0 || (!draft.filter && draft.due > now))

// The answer to a Send or Yes that wrote nothing.
const notSent = why => ({ rows: ['Nothing was sent. ' + why], color: 'warning', at: ['send'] })

const sendPress = ($, drawn) => intercomPress($, async () => {
  const { id, draft } = await storedDraft($)
  if (!draft) return
  if (!sameDraft(draft, drawn)) { intercomSaid = notSent('The draft changed, so check it again.'); return }
  const now = await $.clock.now()
  const target = await intercomTargets($, id, now, draft.filter)
  if (!canSend(draft, target, now)) { intercomSaid = notSent('No session can get it now.'); return }
  intercomSaid = null
  intercomConfirm = { draft, ids: target.to.map(s => s.id), to: target.to }
}, ['send'])

// Sends to the list Send showed. It sends nothing and ends the confirm step when the draft changed, a listed session closed,
// with no filter one opened, or nobody is left to get it. The list is not matched against the filter again.
const yesPress = ($, shown) => intercomPress($, async () => {
  if (intercomConfirm !== shown) return
  intercomConfirm = null
  const { id, draft } = await storedDraft($)
  if (!draft) return
  const now = await $.clock.now()
  const target = await intercomTargets($, id, now, draft.filter)
  const open = new Set(target.all.map(s => s.id))
  const why = !sameDraft(draft, shown.draft) ? 'The draft changed, so check it again.'
    : shown.ids.some(r => !open.has(r)) ? 'A session closed, so the list is new.'
      : !draft.filter && target.all.some(s => !shown.ids.includes(s.id)) ? 'A session opened, so the list is new.'
        : !shown.ids.length && (draft.filter || draft.due <= now) ? 'The due time passed, and no other session is open.' : ''
  if (why) { intercomSaid = notSent(why); return }
  // A draft due now was dated when it was typed: it is due at this press, or each such send would be late.
  const { key, warn, failed } = await writeIntercom($, id, { ...draft, due: draft.due > now ? draft.due : now }, shown.ids, now)
  if (failed) { intercomSaid = { rows: failed.filter(Boolean), color: 'error' }; return }
  const n = shown.ids.length
  const who = n ? `${n} session${n === 1 ? '' : 's'}` : 'the sessions open at the due time'
  intercomSaid = { rows: [`Intercom saved for ${who}.`, ...(warn ? [warn] : [])] }
  intercomPick = key
  intercomOpenRepos.clear()
}, ['send'])

const dropPress = ($, drawn) => intercomPress($, async () => {
  const { key, raw, draft } = await storedDraft($)
  if (!draft && intercomDropped) return // a second press: the pane already says the draft is dropped
  if (!draft || !sameDraft(draft, drawn)) { intercomSaid = stale('Nothing was dropped.', draft, ['send']); return }
  await bounded($, $.store.delete(key))
  intercomDropped = raw
  intercomSaid = null
}, ['send'])

// Never over a newer draft.
const putBackPress = ($, dropped) => intercomPress($, async () => {
  if (intercomDropped !== dropped) return
  const { key, draft } = await storedDraft($)
  if (!key) return
  if (!draft) await bounded($, $.store.set(key, dropped))
  intercomDropped = null
  intercomSaid = null
  intercomPick = 'draft'
})

async function intercomPaneTree($, Box, Text, Button) {
  if (!intercomData) intercomData = intercomSnapshot($)
  const snap = await intercomData
  const box = (p, ...kids) => Box({ ...p, children: kids.flat().filter(Boolean) })
  const column = (p, ...kids) => box({ flexDirection: 'column', ...p }, ...kids)
  const text = (s, o) => Text({ ...o, children: s })
  const dim = s => text(s, { dimColor: true })
  const bold = s => text(s, { bold: true })
  const redraw = () => $.ui.invalidate('ui.render')
  const foot = column({}, dim('It reaches local sessions only.'), snap.cloud || snap.fail ? null : dim(INTERCOM_CHECK_ROW))
  const page = (...kids) => column({ gap: 'md' }, ...kids, foot)

  if (snap.cloud) {
    return page(column({}, text('This is a cloud session.', { bold: true, color: 'warning' }), text('A confirm here saves nothing, and it reaches no local session.'), dim('Type /intercom in a session on your computer.')))
  }
  if (snap.fail) {
    return page(column({ gap: 'md' }, text('Could not read the messages.', { bold: true, color: 'error' }), dim(snap.fail), dim('This is not an empty list.'),
      box({}, Button({ key: 'read-again', label: 'Read again', onPress: () => { intercomData = null; redraw() } }))))
  }

  const { now, offset, attended, draft, target, items, info } = snap
  // A press's answer draws once: at the first of its places that the card builds, else on top of the pane.
  let placed = false
  const answer = () => {
    placed = true
    return column({}, intercomSaid.rows.map(r => text(r, { bold: true, ...(intercomSaid.color ? { color: intercomSaid.color } : {}) })))
  }
  const answerAt = place => (!placed && intercomSaid?.at?.includes(place) ? answer() : null)
  const glyph = m => text(m.glyph, { color: m.color })
  const markOf = state => INTERCOM_STATES.find(m => m.state === state)
  const withInfo = ids => ids.filter(id => info.has(id)).map(id => ({ ...info.get(id), id }))

  // The header of a repo group that opens and closes: a plain Button.
  const toggle = (repo, label) => Button({ key: 'repo:' + repo, children: [bold((intercomOpenRepos.has(repo) ? '▾ ' : '▸ ') + label)], plain: true, onPress: () => { if (!intercomOpenRepos.delete(repo)) intercomOpenRepos.add(repo); redraw() } })

  // A message's sessions under a header per repo, each with its state mark. A closed group shows the marks beside its header.
  const groups = (sessions, markFor) => {
    const row = s => box({ gap: 'sm' },
      box({ width: 1, flexShrink: 0 }, glyph(markFor(s))),
      box({ width: 4, flexShrink: 0 }, bold(s.id.slice(0, 4))),
      box({ width: 14, flexShrink: 0 }, dim(activeText(s.act, now))),
      box({ flexGrow: 1, flexShrink: 1 }, text(s.branch || '-', { dimColor: true, wrap: 'truncate-end' })))
    return column({ gap: 'md' }, byRepo(sessions).map(([repo, list]) => {
      const open = intercomOpenRepos.has(repo)
      return column({},
        box({ gap: 'sm', flexWrap: 'wrap', alignItems: 'center' }, toggle(repo, `${clean(repo, 40)} (${list.length})`), open ? null : list.map(s => glyph(markFor(s)))),
        open ? column({ paddingLeft: 'md' }, list.map(row)) : null)
    }))
  }

  const prompt = (caption, body, windDown) => column({ borderStyle: 'round', borderColor: 'promptBorder', padding: 'md' },
    dim(caption), text(body), windDown ? dim('Then the /safe-stop text, so each session runs a safe stop.') : null)

  const round = { borderStyle: 'round', borderColor: 'suggestion', padding: 'md' }
  const noTerms = { ok: true, repos: [], states: [], windows: [], skips: [] }
  const promptOf = () => prompt(draft.due > now ? 'Each session gets this prompt at the due time:' : 'Each session gets this prompt:', draft.text, draft.action === 'wind down')
  const dueRow = () => bold(`Due ${intercomDue(draft.due, now, offset)}.`)
  // Who else gets it: a filtered list is closed; an unfiltered later message also reaches sessions open at its due time.
  const laterRow = to => (draft.filter ? LATER_FILTERED : draft.due > now ? `Sessions open at the due time will get it${to.length ? ' too' : ''}.` : null)

  // A session that cannot write draws no control that a press would refuse.
  const mayWrite = attended === '1'

  // The picks: state and activity, the count with Send, then one row per repo with its sessions. Without mayWrite the picks in
  // force read as text, and only the repo headers are Buttons.
  const picks = () => {
    const parsed = draft.filter ? parseFilter(draft.filter) : noTerms
    const f = parsed.ok ? parsed : noTerms
    const { all, to } = target
    const write = (next, ...at) => () => pickPress($, draft, { ...f, ...next }, at)
    const tick = (on, label) => (on ? '✓ ' : '') + label
    const choice = (at, key, label, on, next) => Button({ key, label: tick(on, label), onPress: write(next, at) })
    const field = (name, ...kids) => box({ alignItems: 'center' }, box({ width: '20%', flexShrink: 0 }, dim(name)), box({ width: '80%', gap: 'xs', flexWrap: 'wrap', alignItems: 'center' }, ...kids))
    const passes = (s, without) => intercomMatch({ ...f, ...without }, [s], now).kept.length === 1

    // The windows a press can land on: each whole hour (or typed minute) at which a session joins, so every number comes
    // from the open sessions. parseFilter reads four digits at most.
    const steps = unit => {
      const per = unit === 'h' ? 3_600_000 : 60_000
      const timed = all.filter(s => typeof s.act === 'number')
      const pool = timed.filter(s => passes(s, { windows: [] }))
      return [...new Set((pool.length ? pool : timed).map(s => Math.max(1, Math.ceil((now - s.act) / per))))].filter(n => n <= 9999).sort((a, b) => a - b)
    }
    const windowRow = () => {
      const w = f.windows
      const set = (key, label, n, unit) => choice('active', key, label, false, { windows: [{ n, unit }] })
      if (!w.length) return steps('h').slice(0, 1).map(n => set('within', `Within ${n}h`, n, 'h'))
      const inForce = bold('✓ Within ' + w.map(x => x.n + x.unit).join(' or '))
      if (w.length > 1) return [inForce]
      const [{ n, unit }] = w
      const list = steps(unit)
      const less = list.filter(x => x < n).pop()
      const more = list.find(x => x > n)
      return [less ? set('less', '-', less, unit) : null, inForce, more ? set('more', '+', more, unit) : null]
    }
    // With no filter and nobody open there is nobody to pick from, so no pick rows.
    const nobody = !draft.filter && !all.length
    const state = (key, label, on, states) => choice('state', key, label, on, { states })
    const who = nobody ? null : !mayWrite ? column({}, filterRows(f, all).map(dim)) : column({ gap: 'sm' },
      field('State', state('state:any', 'Any', !f.states.length, []), state('state:working', 'Working', f.states.includes('working'), ['working']), state('state:waiting', 'Waiting', f.states.includes('waiting'), ['waiting'])),
      answerAt('state'),
      field('Active', choice('active', 'any-time', 'Any time', !f.windows.length, { windows: [] }), windowRow()),
      answerAt('active'))

    const refused = !parsed.ok ? parsed.why : skipClash(parsed, all, now)
    const count = refused.length
      ? refused.map((r, i) => (i ? dim(r) : text(r, { bold: true, color: 'warning' })))
      : draft.filter && !to.length
        ? [text('No open session matches.', { bold: true, color: 'warning' }), mayWrite ? dim('Change a pick, or clear them all.') : null]
        : [all.length ? bold(`${to.length} of ${all.length} open ${all.length === 1 ? 'session gets' : 'sessions get'} it.`) : text('No other session is open now.', { bold: true, color: 'warning' }),
          laterRow(to) ? dim(laterRow(to)) : null,
          target.noAct ? dim(`${target.noAct} left out: no activity time.`) : null,
          ...matchCounts(0, 0, target.missing).map(dim)]
    const send = column({ gap: 'sm', ...round },
      column({}, count),
      answerAt('send'),
      mayWrite ? null : column({}, text(attended === '0' ? 'This session runs unattended, so it cannot send.' : 'Could not tell if anyone is at this session.', { bold: true, color: 'warning' }), dim('The draft stays. To send now, write the message in a session you have open.')),
      mayWrite ? box({ gap: 'xs', flexWrap: 'wrap' },
        sendable ? Button({ key: 'send', label: 'Send', variant: 'primary', onPress: () => sendPress($, draft) }) : null,
        draft.filter ? Button({ key: 'clear', label: 'Clear picks', onPress: write(noTerms, 'send') }) : null,
        Button({ key: 'drop', label: 'Drop draft', onPress: () => dropPress($, draft) })) : null)

    const low = r => r.toLowerCase()
    const id4 = s => s.id.slice(0, 4).toLowerCase()
    const sessionPick = s => {
      const k = id4(s)
      const skipped = f.skips.includes(k)
      const lone = mayWrite && /^[0-9a-f]{4}$/.test(k) && all.filter(o => id4(o) === k).length === 1
      const row = box({ gap: 'sm', alignItems: 'center' },
        box({ width: 13, flexShrink: 0 }, lone ? Button({ key: 'skip:' + s.id, label: (skipped ? 'Keep ' : 'Skip ') + s.id.slice(0, 4), onPress: write({ skips: skipped ? f.skips.filter(x => x !== k) : [...f.skips, k] }, 'skip:' + s.id, 'repo:' + s.repo) }) : bold(s.id.slice(0, 4))),
        box({ flexGrow: 1, columnGap: 'sm', flexWrap: 'wrap' },
          box({ width: 8, flexShrink: 0 }, skipped ? bold('skipped') : dim(s.state === 'working' || s.state === 'waiting' ? s.state : 'unknown')),
          box({ width: 14, flexShrink: 0 }, dim(activeText(s.act, now))),
          box({ width: 16, flexGrow: 1 }, text(s.branch || '-', { dimColor: skipped, wrap: 'truncate-end' }))))
      const said = answerAt('skip:' + s.id)
      return said ? column({}, row, said) : row
    }
    const open = new Map(byRepo(all))
    // A typed filter can name a repo with no open session: it keeps its row, so a press can remove it.
    const names = [...open.keys(), ...f.repos.filter(r => ![...open.keys()].some(k => low(k) === low(r)))].sort()
    const repos = nobody ? null : column({ gap: 'sm' },
      dim(f.repos.length ? 'Only the picked repos get it.' : mayWrite ? 'Every repo gets it. Pick one or more to narrow it.' : 'Every repo gets it.'),
      names.map(repo => {
        const list = open.get(repo) ?? []
        const get = list.filter(s => passes(s))
        const picked = f.repos.some(r => low(r) === low(repo))
        const rows = f.repos.length && !picked ? [] : list.filter(s => get.includes(s) || (f.skips.includes(id4(s)) && passes(s, { skips: [] })))
        const name = `${clean(repo, 40)} (${get.length === list.length ? list.length : `${get.length} of ${list.length}`})`
        const clash = rows.some(s => all.filter(o => id4(o) === id4(s)).length > 1)
        const out = list.length - rows.length
        // Built before the answer under the header, so a Skip or Keep answers at its own session's row.
        const members = rows.length && intercomOpenRepos.has(repo)
          ? column({ gap: 'sm', paddingLeft: 'md' }, rows.map(sessionPick),
            clash ? dim('Two sessions share one id, so neither can be skipped alone.') : null,
            out ? dim(`${out} more ${out === 1 ? 'does' : 'do'} not match.`) : null)
          : null
        return column({ gap: 'xs' },
          box({ gap: 'sm', alignItems: 'center', justifyContent: 'space-between' },
            rows.length ? toggle(repo, name) : dim(name),
            // A filter word holds no comma and no space, so such a repo cannot be picked.
            mayWrite && /^[^,\s]+$/.test(repo) ? Button({ key: 'pick:' + repo, label: tick(picked, picked ? 'Picked' : 'Pick'), onPress: write({ repos: picked ? f.repos.filter(r => low(r) !== low(repo)) : [...f.repos, repo] }, 'repo:' + repo) }) : null),
          answerAt('repo:' + repo),
          members)
      }))
    return [who, send, repos]
  }

  const confirmCard = c => {
    const n = c.ids.length
    const f = draft.filter ? parseFilter(draft.filter) : null
    const repoRows = byRepo(c.to).map(([repo, list]) => text(`${clean(repo, 40)} (${list.length})`))
    const pickRows = f && f.ok ? filterRows({ ...f, repos: [] }, target.all).map(r => text(r)) : []
    // With nobody open, the question itself says who gets it.
    return column({ gap: 'md' },
      bold(n ? `Send to ${n} session${n === 1 ? '' : 's'}?` : 'Send to the sessions open at the due time?'),
      promptOf(),
      column({}, dueRow(), n && laterRow(c.to) ? dim(laterRow(c.to)) : null),
      repoRows.length ? column({}, repoRows) : null,
      pickRows.length ? column({}, pickRows) : null,
      box({ gap: 'sm', flexWrap: 'wrap', ...round },
        Button({ key: 'back', label: 'Go back', onPress: () => { if (intercomConfirm === c) intercomConfirm = null; redraw() } }),
        Button({ key: 'yes', label: n ? `Yes, send to ${n}` : 'Yes, send it', variant: 'primary', onPress: () => yesPress($, c) })))
  }

  const sendable = !!draft && canSend(draft, target, now)

  const draftCard = () => {
    // The draft's due time as words to type. `at` names the next such clock time, so it holds only under a day ahead.
    const when = () => {
      if (draft.due - (draft.due % 60_000) <= now) return ''
      if (draft.due - now < 86_400_000) return `at ${clockText(draft.due, offset)} `
      const min = Math.round((draft.due - now) / 60_000)
      return min <= 9999 ? `in ${min}m ` : `in ${Math.round(min / 60)}h `
    }
    return column({ gap: 'md' },
      column({}, views.length > 1 ? null : bold('Draft'), dim(!mayWrite ? 'Nothing goes out from this session.' : sendable ? 'Nothing goes out until you press Send, then Yes.' : 'Nothing has gone out.')), // the picker already says Draft
      promptOf(),
      dueRow(),
      column({}, dim('To change the words or the time, type:'), text(`/intercom ${when()}${draft.action === 'wind down' ? 'wind down ' : ''}<text>`, { bold: true }),
        draft.filter ? dim('That starts a new draft, and the picks start over.') : null),
      ...picks())
  }

  const stateOf = (item, id) => markOf(intercomState(item.msg, item.acks.get(id), now))

  const messageCard = item => {
    const { msg, acks } = item
    const open = withInfo(msg.recipients)
    const closed = msg.recipients.filter(id => !info.has(id))
    const late = intercomLate(msg, acks)
    const f = msg.filter ? parseFilter(msg.filter) : null
    const key = INTERCOM_STATES.map(m => ({ m, n: open.filter(s => stateOf(item, s.id) === m).length })).filter(k => k.n)
    return column({ gap: 'md' },
      column({}, bold(`From ${clean(msg.fromName, 40) || 'a session'}`), dim(`Saved ${intercomClock(msg.at, now, offset)}.`)),
      prompt('Says:', msg.text, msg.action === 'wind down'),
      column({},
        box({ gap: 'xs', flexWrap: 'wrap' },
          bold(`Due ${intercomClock(msg.due, now, offset)}${late ? ',' : '.'}`),
          late ? text('late.', { bold: true, color: 'warning' }) : null,
          late ? dim(`${late === 1 ? 'One session' : `${late} sessions`} took it more than one beat after.`) : null),
        // The stored token reads as the draft's rows do, never raw.
        f ? (f.ok ? filterRows(f, open).map(r => text(r)) : dim('Filter not understood.')) : null),
      msg.recipients.length
        ? column({ gap: 'md' },
          bold(`Sessions (${msg.recipients.length})`),
          box({ gap: 'md', flexWrap: 'wrap' }, key.map(({ m, n }) => box({ gap: 'xs' }, glyph(m), text(`${n} ${m.state}`, m.color === 'subtle' ? {} : { color: m.color, bold: true })))),
          groups(open, s => stateOf(item, s.id)),
          closed.length ? column({}, text(`Closed (${closed.length})`, { bold: true, dimColor: true }), column({ paddingLeft: 'md' }, closed.map(id => dim(id.slice(0, 4))))) : null)
        : dim('No session was open when you wrote it.'),
      msg.due > msg.at && (msg.filter || now < msg.due) ? text(msg.filter ? LATER_FILTERED : `Sessions open at ${clockText(msg.due, offset)} get it.`) : null)
  }

  // Each message Button leads with the glyph of its worst state, so a refusal shows before its view opens. The chosen
  // Button's glyph takes no colour, so it reads on the primary fill.
  const label = (item, chosen) => {
    const marks = withInfo(item.msg.recipients).map(s => stateOf(item, s.id))
    const worst = INTERCOM_STATES.find(m => marks.includes(m))
    const words = Array.from(clean(item.msg.text, 200))
    const rest = `${intercomClock(item.msg.due, now, offset)}${intercomLate(item.msg, item.acks) ? ', late' : ''}: ${words.length > 12 ? words.slice(0, 11).join('') + '…' : words.join('')}`
    return worst ? [text(worst.glyph, chosen ? {} : { color: worst.color }), ' ' + rest] : [rest]
  }

  const views = [...(draft ? [{ key: 'draft' }] : []), ...items]
  if (!draft || !mayWrite) intercomConfirm = null
  const shown = views.find(v => v.key === intercomPick) ?? views[0]
  const gone = draft ? null : intercomDropped
  const dropped = gone ? column({ gap: 'sm' }, bold('Draft dropped.'), box({}, Button({ key: 'undo', label: 'Put it back', onPress: () => putBackPress($, gone) }))) : null
  if (!views.length) {
    const added = (name, ...values) => column({}, dim(name), column({ paddingLeft: 'md' }, values))
    return page(intercomSaid ? answer() : null, dropped, column({ gap: 'md' },
      dropped ? null : bold('No messages yet.'),
      column({}, dim('To write one, type:'), text('/intercom <text>', { color: 'suggestion', bold: true }), dim('Then pick who gets it here, and send it.')),
      column({ gap: 'md' },
        dim('Before the text you may add, in this order:'),
        added('When', text('at 7am, at 19:30 or in 30m')),
        added('Who', text('to <filter>, words joined by commas:'), dim('working, waiting, repo:<name>, active:<N>m, active:<N>h, skip:<4 hex digits>')),
        added('Then', text('wind down, to add a safe stop')))))
  }
  const picker = views.length > 1
    ? box({ gap: 'xs', flexWrap: 'wrap' }, views.map(v => Button({
      key: 'view:' + v.key,
      ...(v.key === 'draft' ? { label: 'Draft' } : { children: label(v, v === shown) }),
      ...(v === shown ? { variant: 'primary' } : {}),
      onPress: () => { intercomPick = v.key; intercomOpenRepos.clear(); intercomConfirm = null; intercomSaid = null; redraw() },
    })))
    : null
  // The card is built first: it takes the answer when it draws the answer's place.
  const card = shown.key !== 'draft' ? messageCard(shown) : intercomConfirm ? confirmCard(intercomConfirm) : draftCard()
  return page(intercomSaid && !placed ? answer() : null, dropped, picker, card)
}

// On each beat: a due message that lists this session goes to it as one prompt. The ack is written first, so a beat that finds
// it, a failed ack write, or a crash after the submit never sends the message a second time. 'queued' means the host took
// the prompt; the mod cannot see more. A session at or over the wind-down line, or stopped, waits and sends nothing.
// One store.keys and one get per message key; the ack keys come from that same key list.
async function deliverIntercom($) {
  if (delivering) return
  delivering = true
  try {
    const id = await ident($)
    if (ended || !isSessionId(id) || id === staleId) return
    const keys = (await bounded($, $.store.keys())).filter(k => typeof k === 'string')
    const msgKeys = keys.filter(isIcKey).slice(-MAX_KEYS)
    if (!msgKeys.length) return
    const have = new Set(keys)
    const now = await $.clock.now()
    const due = []
    for (const k of msgKeys) {
      let msg = null
      try { msg = readIntercom(await bounded($, $.store.get(k))) } catch { /* one bad key waits for the next beat */ }
      if (!msg || now < msg.due) continue
      if (msg.from === id || retired.has(msg.from)) continue
      // A listed session, or one whose mod loaded by the due time. A /clear keeps the process, so it keeps both. An ack under an
      // id this process left behind means the message already came, so the new id gets none.
      const { id: mid, ack: ackPrefix } = icParts(k)
      const took = [...retired].some(r => have.has(`${ackPrefix}${mid}:${r}`))
      // A filtered message reaches only its frozen list: a session the filter never saw is not one it chose.
      const listed = msg.recipients.find(r => r === id || cleared.has(r)) ?? (!msg.filter && loadedAt !== null && loadedAt <= msg.due && !took ? id : null)
      if (listed && !have.has(`${ackPrefix}${mid}:${listed}`)) due.push({ ack: `${ackPrefix}${mid}:${listed}`, msg })
    }
    if (!due.length || have.has('stopped:' + id)) return
    await readLines($) // the saved lines, as resume reads them
    const { level } = brakeLevelAt(usageWindows, now)
    if (level !== null && level >= brakeWindDown(brake.rows)) return
    due.sort((a, b) => a.msg.due - b.msg.due)
    for (const { ack, msg } of due) {
      if (ended) return
      try { await bounded($, $.store.set(ack, { state: 'sending', at: now })) } catch (err) { note($, 'intercom not claimed: ' + (err && err.message)); continue }
      let state = 'queued'
      try {
        if (msg.action === 'wind down') {
          if (!(await safeStop($, '', false, msg.text)).startsWith(SAFE_STOP_SENT)) state = 'refused'
        } else {
          const sent = await $.prompt.submit({ text: msg.text, asUser: true }) // the person's own words, with no frame
          if (sent && sent.drop) state = 'refused'
        }
      } catch { state = 'refused' }
      try { await bounded($, $.store.set(ack, { state, at: now })) } catch (err) { note($, 'intercom ack not written: ' + (err && err.message)) }
      if (msg.action === 'wind down') return // the session is stopped now: the rest wait
    }
  } catch (err) { note($, 'intercom failed: ' + (err && err.message)) } finally { delivering = false }
}

// The do-not-wake mark (decision session-messages, "The doorbell: mail wait"): at a usage limit or after a safe stop nothing
// wakes this session. This mod is its one writer, `mail peek` (hooks/mail.py) its one reader. It stands while the stop
// mark stands or the level is at or over the wind-down line. It is written and removed only on a change, and only where a
// mailbox is set.
async function syncHoldMark($) {
  if (!mailbox) return
  if (marking) { markAgain = true; return }
  marking = true
  try {
    do {
      markAgain = false
      const id = await ident($)
      if (ended || !isSessionId(id) || id === staleId) return
      let held = !!(await bounded($, $.store.get('stopped:' + id)))
      if (!held) {
        await readLines($)
        // A session with no reading of its own yet takes its peers' newest: a limit is the account's.
        let windows = usageWindows
        if (!windows.length) windows = [...(await savedReadings($)).values()].sort((a, b) => b.at - a.at)[0]?.windows ?? []
        const { level } = brakeLevelAt(windows, await $.clock.now())
        held = level !== null && level >= brakeWindDown(brake.rows)
      }
      if (markIs === id + ':' + held) continue
      if (held) {
        const path = await holdMarkPath($, id)
        if (!path) continue
        await $.fs.write(path, 'held')
        if (gone(id)) await dropHoldMark($, id) // the session ended while the write ran
      } else if (!(await dropHoldMark($, id))) continue
      markIs = id + ':' + held
    } while (markAgain)
  } catch (err) { note($, 'do-not-wake mark failed: ' + (err && err.message)) } finally { marking = false }
}

async function holdMarkPath($, id) {
  const { config, win } = await configFolder($)
  return config ? [config, 'state', 'do-not-wake', id].join(win ? '\\' : '/') : ''
}

// Removes the mark, if one is there. False when it stays: only a missing file counts as no mark.
async function dropHoldMark($, id) {
  if (!mailbox) return true
  markIs = ''
  const path = await holdMarkPath($, id)
  if (!path) return false
  try {
    if (await bounded($, $.fs.exists(path))) await bounded($, $.fs.remove(path))
    return true
  } catch (err) {
    note($, 'do-not-wake mark not removed: ' + clean(err && err.message, 100))
    return false
  }
}

// The stop mark (stopped:<id>) the board reads. A new stop drops an older resume request.
async function markStopped($, id) {
  try {
    await bounded($, $.store.set('stopped:' + id, { at: await $.clock.now() }))
    await bounded($, $.store.delete('resume:' + id))
  } catch (err) { note($, 'stop mark not written: ' + (err && err.message)) }
  await syncHoldMark($)
}

async function unmarkStopped($) {
  try {
    const id = await ident($)
    if (!ended && isSessionId(id) && id !== staleId) await $.store.delete('stopped:' + id)
  } catch (err) { note($, 'stop mark not cleared: ' + (err && err.message)) }
  await syncHoldMark($)
}

// The rows marked stopped, and the unmarked ones at or over the wind-down line by the newest reading of their own account.
async function boardMarks($, rows, now) {
  const stopped = new Set()
  const untold = new Set()
  try {
    await readLines($)
    const keys = new Set(await bounded($, $.store.keys()))
    const readings = await savedReadings($)
    for (const { id } of rows) {
      if (keys.has('stopped:' + id)) { stopped.add(id); continue }
      const mine = readings.get(id)
      if (!mine) continue
      const { level } = brakeLevelAt(accountReading(mine, [...readings.values()]).windows, now)
      if (level !== null && level >= brakeWindDown(brake.rows)) untold.add(id)
    }
  } catch (err) { note($, 'stop marks not read: ' + (err && err.message)) }
  return { stopped, untold }
}

const brakeText = now => brakeReadout(usageWindows, now, brake.lines, brake.custom, !!sharedLines)

// The mode file and hooks/limits.json, read once each: two file reads, no process. limits is '' where no CPU row applies.
async function loadState($) {
  const { config, hooks, win } = await configFolder($)
  if (!config) return { config, mode: 'normal', until: null, limits: '' }
  let file = ''
  try { file = await bounded($, $.fs.read(modeFile(config, win))) } catch { /* no file reads normal */ }
  const { mode, until } = modeInForce(file, await $.clock.now())
  let limits = ''
  try { if (!win) limits = await bounded($, $.fs.read(hooks + '/limits.json')) } catch { /* the mode alone */ }
  return { config, mode, until, limits }
}

// The load brake's mode in force, its end, and the CPU lines it gives.
async function loadText($) {
  if ((await $.env.get('CLAUDE_CODE_REMOTE')) === 'true') return 'Load brake: normal (a cloud session always reads normal).'
  const { config, mode, until, limits } = await loadState($)
  if (!config) return 'Load brake: taken as normal. No config folder was found, so no mode file was read.'
  return `Load brake: ${mode}${until ? `, until ${shortTime(until)}` : ''}.${cpuLines(limits, mode)}`
}

const modeFile = (config, win) => [config, 'state', 'brake-mode.json'].join(win ? '\\' : '/')

// The mode file, written by the mod itself, only in a session the hook env marks as attended. The attended flag is in the
// hook env (`claude -p` has "0"); $.env.get does not hold it. An unread flag refuses and names the typed line. The flag
// does not prove that a person typed the command. { wrote, text }: text is the refusal, or the mode now in force.
async function tryWriteMode($, want) {
  const typed = `Type brake ${want.said} instead.`
  const { cloud, attended } = await attendance($)
  if (cloud) return { wrote: false, text: 'Load brake: this is a cloud session, which always reads normal. Nothing was written.' }
  if (attended !== '1') return { wrote: false, text: `Load brake: nothing written. ${attended === '0' ? 'This session is not attended.' : 'Could not confirm that this session is attended.'} ${typed}` }
  const { config, win } = await configFolder($)
  if (!config) return { wrote: false, text: `Load brake: nothing written. No config folder was found. ${typed}` }
  const now = await $.clock.now()
  const id = await ident($)
  const until = want.ms ? new Date(now + want.ms).toISOString() : null
  await $.fs.write(modeFile(config, win), JSON.stringify({ mode: want.mode, until, id: isSessionId(id) ? id : null, at: new Date(now).toISOString() }))
  return { wrote: true, text: await loadText($) }
}
const writeMode = async ($, want) => (await tryWriteMode($, want)).text

// Whether this is a cloud session, and the hook env's attended flag ('1', '0', or undefined when the env is unread).
async function attendance($) {
  let env = null
  try { env = await bounded($, $.process.hookEnv()) } catch { /* unknown: the caller refuses */ }
  const cloud = env?.CLAUDE_CODE_REMOTE === 'true' || (await $.env.get('CLAUDE_CODE_REMOTE')) === 'true'
  return { cloud, attended: env?.CLAUDE_CODE_SESSION_ATTENDED }
}

async function startUp($) {
  if (loadedAt === null) loadedAt = await $.clock.now()
  tracker.reset()
  staleId = ''
  ended = false
  retired.clear()
  cleared.clear()
  startedLoad = true // bindStarted keeps the count for the same id and drops it for another
  lastDetail = ''
  await $.command.register({ name: 'board', description: 'Show every session on this machine: state, update-ready, agents', argumentHint: '[text]' })
  await $.command.register({ name: 'brake', description: 'Show both brakes, set the usage lines, or switch the load brake', argumentHint: '[usage [<word> <n> | a b c d e]] | [load [light|turbo|normal] [8h|30m]]' })
  await $.command.register({ name: 'safe-stop', description: 'Reach a stopping point and write this session\'s handoff', argumentHint: '[plan]' })
  await $.command.register({ name: 'intercom', description: 'Tell every other local session something, now or at a time', argumentHint: '[at 7am | in 30m] [to repo:a,waiting,active:30m,skip:a3f1] [wind down] <text> | confirm | cancel' })
  await setRepo($)
  if (beat) beat.cancel()
  beat = $.clock.every(HEARTBEAT_MS, () => { void tick($) })
  // The first reading reads the start record back first. It and the sweep of killed sessions'
  // entries share one wait of GRACE_MS.
  markIs = ''
  try { mailbox = !!(await $.env.get('MAILBOX_REPO')) } catch (err) { note($, 'mailbox not read: ' + (err && err.message)) }
  await soon($, Promise.all([refreshAll($, true), sweepAll($)]))
  await soon($, syncHoldMark($))
}

// Once per load and per resume, when the id is bound: the count from this id's start record.
// session.end leaves the record, so a restart under the same id reads it back. Never lowers it.
async function bindStarted($, bound) {
  if (!startedLoad) return
  try {
    const id = bound ?? await ident($)
    if (!isSessionId(id) || id === staleId) return
    const n = startedCount(await bounded($, $.store.get('started:' + id)))
    if (!startedLoad) return // another read landed first
    startedLoad = false
    if (startedOwner && startedOwner !== id) { started = 0; startedFor = '' } // the module now serves another session
    startedOwner = id
    if (n > started) { started = n; startedFor = id }
  } catch (err) { note($, 'start count read failed: ' + (err && err.message)) }
}

async function setRepo($) {
  try {
    const repo = await $.session.repo()
    tracker.setRepo(baseName(repo && repo.root ? repo.root : await $.session.cwd()))
  } catch { /* the repo name stays empty */ }
}

// A failure leaves one line in the debug log (claude --debug) and nothing else.
function note($, text) {
  try { $.ui.log('session-board: ' + clean(text, 160), { to: 'debug' }) } catch { /* nothing to do */ }
}

// One host read, at most READ_BUDGET_MS: a hung read never holds the rest.
function bounded($, p, ms = READ_BUDGET_MS) {
  return new Promise((resolve, reject) => {
    const timer = $.clock.after(ms, () => reject(new Error('timed out')))
    p.then(v => { timer.cancel(); resolve(v) }, err => { timer.cancel(); reject(err) })
  })
}

// Git (turn end only), agents, context, then the write. Never throws.
async function refreshAll($, withGit) {
  if (withGit) await refreshGit($)
  await Promise.all([refreshAgents($), refreshCtx($)])
  await flush($, true)
}

// The work (a refresh, a store write) runs on its own. A hook waits for it at most GRACE_MS, so
// a slow or hung read or write never holds a hook, and a quick one is done before the hook returns.
async function soon($, work) {
  const w = Promise.resolve(work).catch(() => {})
  let timer
  const grace = new Promise(resolve => { timer = $.clock.after(GRACE_MS, resolve) })
  await Promise.race([w, grace])
  timer.cancel()
}

// Heartbeat. It writes the entry on every beat. While the session waits, it reads git again only
// GIT_IDLE_MS after the last read (a turn end and an attach also read). One read at a time: a beat that finds the last read still running skips it. This
// runs from a timer, never inside a hook. A failed read makes the counts unknown.
async function tick($) {
  try {
    if (tracker.isIdle() && !gitBusy && (await $.clock.now()) >= gitNextAt) {
      gitBusy = true
      try { await refreshGit($) } finally { gitBusy = false }
    }
    await refreshAll($, false)
    if (watching) {
      if (++polls > MAX_POLLS) watching = false // no /board call for 10 beats: stop polling
      else await refreshBoard($)
    }
    await loadReadings($)
    await resume($)
    await deliverIntercom($)
    if (intercomPending) redrawIntercom($) // the open pane's states can still change
    await syncHoldMark($) // last: the reading and the stop mark above are in
  } catch { /* the next beat tries again */ }
}

async function ident($) {
  try { sid = await $.session.id() } catch { /* keep the last id */ }
  return sid
}

const gone = id => ended || retired.has(id)

// The entry always; the detail record at turn end and on a beat, only when its content changed.
async function flush($, withDetail) {
  if (ended) return // the session ended: a refresh that lands now writes nothing
  try {
    const id = await ident($)
    if (ended) return
    if (!isSessionId(id)) return note($, 'no usable session id: entry not written')
    if (id === staleId) return // /clear ran and the new id is not bound yet
    staleId = ''
    retired.delete(id) // the host answers this id as current
    await bindStarted($, id)
    const now = await $.clock.now()
    if (ended) return
    await $.store.set('sess:' + id, tracker.entry(now))
    if (started && startedFor !== id) { await $.store.set('started:' + id, { n: started, at: now }); startedFor = id; startedOwner = id }
    if (withDetail && !gone(id)) {
      const detail = tracker.detail(now)
      const key = id + JSON.stringify({ ...detail, at: 0 })
      if (key !== lastDetail) {
        await $.store.set('detail:' + id, detail)
        lastDetail = key
      }
    }
    // A write held at the host can land after the session ended or the id was retired by a
    // /clear or resume. It recreated the records: remove them again.
    if (gone(id)) {
      await $.store.delete('sess:' + id)
      await $.store.delete('detail:' + id)
    }
  } catch (err) { note($, 'store write failed: ' + (err && err.message)) } // the entry goes stale and hides: the safe failure
}

// One cheap git call per turn end, per attach and per GIT_IDLE_MS of idleness. A failed or slow read makes the counts
// unknown. A read that began before the latest turn start is dropped when it lands: it may
// describe the tree from before the turn.
async function refreshGit($) {
  const mine = gen
  try {
    gitNextAt = (await $.clock.now()) + GIT_IDLE_MS // set first: a failed or hung read waits as long as a good one
    const cwd = await bounded($, $.session.cwd())
    const r = await bounded($, $.process.run(gitArgs(), { cwd, timeoutMs: GIT_TIMEOUT_MS }), GIT_TIMEOUT_MS + 1000)
    const at = await $.clock.now()
    if (mine !== gen) return
    if (r.exitCode !== 0) throw new Error('git exited ' + r.exitCode)
    tracker.setGit(parseStatus(r.stdout), at)
  } catch (err) {
    if (mine === gen) {
      tracker.setGit(null)
      note($, 'git read failed: ' + (err && err.message))
    }
  }
}

async function refreshAgents($) {
  try { tracker.setAgents(await bounded($, $.agent.list())) } catch (err) { note($, 'agent list read failed: ' + (err && err.message)) }
}

async function refreshCtx($) {
  try {
    const { context } = await bounded($, $.session.usage())
    if (context && context.window) tracker.setCtx(num(context.percent ?? ((context.tokens ?? 0) / context.window) * 100, 0, 100))
  } catch (err) { note($, 'usage read failed: ' + (err && err.message)) }
}

// Store entries by session id, newest key first, at most MAX_KEYS. total counts every entry key,
// read or not. old lists the ids of entries a day past their last beat: sweep() decides on those.
async function readEntries($) {
  const entries = new Map()
  const old = []
  const now = await $.clock.now()
  const all = await $.store.keys()
  const keys = all.filter(k => typeof k === 'string' && k.startsWith('sess:'))
  const newest = keys.slice().reverse().slice(0, MAX_KEYS)
  await Promise.all(newest.map(async k => {
    try {
      const e = readEntry(await $.store.get(k))
      if (!e) return
      if (now - e.at > GC_MS) old.push(k.slice(5))
      else entries.set(k.slice(5), e)
    } catch { /* one bad key hides one row */ }
  }))
  // A start record outlives its session's end, so a restart reads it back. Once its board entry is
  // gone, a record a day past its last write goes to the sweep alone. A session with a board entry
  // keeps it: that entry's own age decides, and its sweep takes all three records.
  const boards = new Set(keys.map(k => k.slice(5)))
  const starts = all.filter(k => typeof k === 'string' && k.startsWith('started:') && !boards.has(k.slice(8))).slice(-MAX_KEYS)
  const oldStarts = []
  await Promise.all(starts.map(async k => {
    try {
      const r = await $.store.get(k)
      const at = r && typeof r === 'object' ? num(r.at, 0, 8.64e15) : null
      if (at === null || now - at > GC_MS) oldStarts.push(k.slice(8))
    } catch { /* one bad key waits for the next sweep */ }
  }))
  const live = new Set(keys.map(k => k.slice(5)).filter(i => !old.includes(i)))
  return { entries, old, oldStarts, deadKeys: await deadIntercom($, all, now, live), total: keys.length, read: newest.length }
}

// The keys of intercom messages that are a day past their later of sent and due time and have nothing left to send (every listed
// session has acked, or has no session entry left), their acks, and acks whose message is gone. A day alone drops no message.
async function deadIntercom($, all, now, live) {
  const msgKeys = all.filter(k => typeof k === 'string' && isIcKey(k))
  const have = new Set(msgKeys)
  const dead = all.filter(k => typeof k === 'string' && /^ackf?:/.test(k) && !have.has((k.startsWith('ackf:') ? 'intercomf:' : 'intercom:') + k.split(':')[1]))
  await Promise.all(msgKeys.slice(-MAX_KEYS).map(async k => {
    try {
      const msg = readIntercom(await $.store.get(k))
      if (msg && now - Math.max(msg.at, msg.due) <= GC_MS) return
      const { id: mid, ack } = icParts(k)
      if (msg && !msg.recipients.every(id => !live.has(id) || all.includes(`${ack}${mid}:${id}`))) return
      dead.push(k, ...all.filter(a => typeof a === 'string' && a.startsWith(`${ack}${mid}:`)))
    } catch { /* one bad key waits for the next sweep */ }
  }))
  return dead
}

// Removes the records of sessions a day past their last beat, except a session that
// `claude agents` lists as live. live: a Set of ids, or null when that list is unknown: then
// nothing is removed. Removing this session's own detail makes the next beat write it again.
async function sweep($, old, live, oldStarts = [], deadKeys = []) {
  // Intercom messages belong to no live session, so they go whether or not the live list is known.
  for (const k of deadKeys) {
    try { await $.store.delete(k) } catch { /* the next sweep tries again */ }
  }
  if (!live) return
  for (const id of old) {
    if (live.has(id)) continue
    try {
      await $.store.delete('sess:' + id)
      await $.store.delete('detail:' + id)
      await $.store.delete('stopped:' + id)
      await $.store.delete('resume:' + id)
      await $.store.delete('intercom-draft:' + id)
      if (id === sid) lastDetail = ''
      else if (sid) await $.store.delete('started:' + id) // this session's own count stays while it lives; an unknown own id deletes none
    } catch { /* the next sweep tries again */ }
  }
  for (const id of oldStarts) {
    if (live.has(id) || !sid || id === sid) continue
    try { await $.store.delete('started:' + id) } catch { /* the next sweep tries again */ }
  }
}

async function sweepAll($) {
  // The own id first: the sweep keeps this session's start record and must know which one it is.
  const [agents, store] = await Promise.all([readAgents($), readEntries($), ident($)])
  await sweep($, store.old, agents.ok ? new Set(agents.rows.map(r => r.id)) : null, store.oldStarts, store.deadKeys)
}

// One process call to `claude agents --json`. Never fatal: the note says what is missing.
async function readAgents($) {
  try {
    const r = await bounded($, $.process.run(['claude', 'agents', '--json'], { timeoutMs: AGENTS_TIMEOUT_MS }), AGENTS_TIMEOUT_MS + 1000)
    if (r.exitCode !== 0) return { rows: [], ok: false, note: 'claude agents failed: shown from the store only' }
    // Parse once. Anything but a JSON array (a banner line, an object, a string) is not a list:
    // not ok, so the sweep deletes nothing. A valid [] is a real list with no live session.
    let list
    try { list = JSON.parse(String(r.stdout)) } catch { list = null }
    if (!Array.isArray(list)) return { rows: [], ok: false, note: 'claude agents output not usable: shown from the store only' }
    return { rows: agentRows(list), ok: true, note: '' }
  } catch {
    return { rows: [], ok: false, note: 'claude agents unavailable: shown from the store only' }
  }
}

async function loadBoard($) {
  const [agents, store, now] = await Promise.all([readAgents($), readEntries($), $.clock.now()])
  const rows = mergeRows(agents.rows, store.entries, now)
  const marks = await boardMarks($, rows, now)
  board = { rows, ...marks, band: bandText(rows), note: agents.note, now, hidden: store.total - store.read }
  await sweep($, store.old, agents.ok ? new Set(agents.rows.map(r => r.id)) : null, store.oldStarts, store.deadKeys)
  if (view.id) await loadDetail($, view.id, rows)
}

async function refreshBoard($) {
  try { await loadBoard($) } catch { /* keep the last board */ }
  $.ui.invalidate('ui.render')
}

async function loadDetail($, id, rows) {
  const now = await $.clock.now()
  let detail = null
  if (id === sid) detail = tracker.detail(now)
  else detail = readDetail(await $.store.get('detail:' + id))
  view = { id, detail, row: rows.find(r => r.id === id) ?? null }
}

function boardText() {
  if (!board) return 'No board yet.'
  const hidden = board.hidden > 0 ? `+${board.hidden} more entries not read` : ''
  const mark = id => (board.stopped.has(id) ? ' stopped' : board.untold.has(id) ? ' not told' : '')
  return [board.band, headerText(80), ...board.rows.map(r => rowText(r, 80) + mark(r.id)), hidden, board.note].filter(Boolean).join('\n')
}

function paneTree($, e, Box, Text, Button) {
  const cols = e.bodyColumns ?? 80
  const line = (s, dim) => Text({ dimColor: !!dim, children: s })
  const refresh = Button({ key: 'refresh', label: 'Refresh', hotkey: 'r', onPress: () => { void refreshBoard($) } })
  if (!board) return Box({ flexDirection: 'column', children: [line('Loading...', true), refresh] })
  if (view.id) {
    const row = view.row ?? { id: view.id, repo: '?', branch: '', state: 'unknown', ask: false, ready: null, ctx: null, agents: null, detail: false }
    const back = Button({ key: 'back', label: 'Back to all sessions', hotkey: 'b', onPress: () => { view = { id: null, detail: null }; $.ui.invalidate('ui.render') } })
    return Box({ flexDirection: 'column', children: [...detailLines(row, view.detail, board.now).map(s => line(s)), back, refresh] })
  }
  const rows = board.rows.slice(0, 40).flatMap((r, i) => [
    Button({
      key: 'row-' + r.id,
      label: rowText(r, cols) + (board.untold.has(r.id) ? ' not told' : ''),
      ...(i < 9 ? { hotkey: String(i + 1) } : {}),
      onPress: () => { void openSession($, r.id) },
    }),
    ...(board.stopped.has(r.id) ? [Button({ key: 'resume-' + r.id, label: 'Resume', onPress: () => { void requestResume($, [r.id]) } })] : []),
  ])
  const resumeAll = board.stopped.size
    ? [Button({ key: 'resume-all', label: 'Resume all stopped', onPress: () => { void requestResume($, [...board.stopped]) } })]
    : []
  const unseen = Math.max(0, board.rows.length - 40) + Math.max(0, board.hidden)
  const more = unseen > 0 ? [line(`+${unseen} more not shown`, true)] : []
  return Box({
    flexDirection: 'column',
    children: [line(board.band), line(headerText(cols), true), ...rows, ...more, ...(board.note ? [line(board.note, true)] : []), line('Press a number or a row to open one session.', true), ...resumeAll, refresh],
  })
}

// ---- The /brake pane (decision usage-brake, "Saved lines"; decision machine-load-brake, "Modes"). A press calls the functions the
// typed /brake calls: linesSave for the lines and tryWriteMode for the mode, so each check the command has applies to a press.

// Saves five ascending lines to the store key every session reads, then reads them back. false, saving nothing, for any other list.
async function linesSave($, lines) {
  const ok = parseLines(lines)
  if (!ok) return false
  await $.store.set(BRAKE_LEVELS_KEY, { levels: ok, at: await $.clock.now() })
  await readLines($)
  return true
}

// Bare /brake: the pane opens beside the text reply. A host with no pane (claude -p) opens nothing and the reply stands alone.
async function openBrakePane($) {
  try {
    const opened = await $.ui.open({ id: BRAKE_PANE, title: 'Brake' })
    brakeOpen = !!(opened && opened.isPlaced) // a host that places no pane never sends its close
    $.ui.invalidate('ui.render')
  } catch (err) { brakeOpen = false; note($, 'brake pane not opened: ' + (err && err.message)) }
}

// What a press's work returns: text (an answer, '' for none), refusal(text) (an answer the pane draws as an error), or KEEP
// (a stale press that did nothing leaves the last answer as it was).
const KEEP = Symbol('keep')
const refusal = text => ({ refused: text })

// Each press ends in a redraw. A press never throws: a failure is its answer beside the control.
async function brakePress($, field, work) {
  try {
    const r = await work()
    if (r !== KEEP) {
      const refused = !!r && typeof r === 'object'
      brakeNote[field] = (refused ? r.refused : r) || ''
      if (field === 'lines') brakeNote.refused = refused
    }
  } catch (err) {
    brakeNote[field] = 'Not done: ' + clean(err && err.message, 100)
    if (field === 'lines') brakeNote.refused = true
  }
  $.ui.invalidate('ui.render')
}

// The failure a press shows when the saved lines cannot be read: a draft built from the defaults could save them over the person's lines.
const unreadable = err => refusal(`Nothing saved. The saved lines could not be read (${clean(err && err.message, 60)}).`)

const openLine = ($, i) => brakePress($, 'lines', async () => {
  if (!brakeDraft) {
    try { await readLines($, true) } catch (err) { return unreadable(err) } // the draft starts from the lines in force, read now
    brakeDraft = { lines: brake.lines.slice(), sel: i }
  } else brakeDraft.sel = i
})

// One percent per press. A move that breaks the order, or leaves 1 to 100, changes nothing and says which line stops it.
const stepLine = ($, i, dir) => brakePress($, 'lines', async () => {
  if (!brakeDraft) return KEEP
  const d = brakeDraft.lines
  const n = d[i] + dir
  if (i > 0 ? n <= d[i - 1] : n < 1) return refusal(`Not moved. This line must stay ${i > 0 ? `above ${d[i - 1]}, the ${BRAKE_LEVELS[i - 1].word} line` : 'at 1 or more'}.`)
  if (i < d.length - 1 ? n >= d[i + 1] : n > 100) return refusal(`Not moved. This line must stay ${i < d.length - 1 ? `below ${d[i + 1]}, the ${BRAKE_LEVELS[i + 1].word} line` : 'at 100 or less'}.`)
  d[i] = n
  return ''
})

const LINES_SAVED = 'Saved. The lines reach every session on this machine at its next reading.'

// pick is read inside the press, so a press from a tree drawn before the draft closed (or before the lines were reset) finds
// nothing to save, writes nothing and keeps the last answer.
const saveLines = ($, pick) => brakePress($, 'lines', async () => {
  const lines = pick()
  if (!lines) return KEEP
  try { await readLines($, true) } catch (err) { return unreadable(err) }
  if (!(await linesSave($, lines))) return refusal('Not saved. The lines must be five ascending numbers from 1 to 100.')
  brakeDraft = null
  return LINES_SAVED
})

// Deletes the saved lines, so the shared lines, else the defaults, apply. Only while brake.custom holds, so a press from an
// older tree does nothing.
const resetLines = $ => brakePress($, 'lines', async () => {
  if (!brake.custom) return KEEP
  try { await readLines($, true) } catch (err) { return unreadable(err) }
  await $.store.delete(BRAKE_LEVELS_KEY)
  await readLines($)
  brakeDraft = null
  return LINES_SAVED
})

const cancelLines = $ => brakePress($, 'lines', async () => {
  if (!brakeDraft) return KEEP
  brakeDraft = null
  return ''
})

const pressMode = ($, mode) => brakePress($, 'mode', async () => {
  const r = await tryWriteMode($, parseLoad(mode))
  return r.wrote ? '' : refusal(r.text)
})

// The pane's tree: the usage bar for each window, the five lines and their editor, the status lines, then the load brake's switch.
async function brakePaneTree($, surface, Box, Text, Button) {
  const now = await $.clock.now()
  if (!usageWindows.length) await readLines($)
  const box = (p, ...kids) => Box({ ...p, children: kids.flat().filter(Boolean) })
  const text = (s, o) => Text({ ...o, children: s })
  const lines = brakeDraft ? brakeDraft.lines : brake.lines
  const { level } = brakeLevelAt(usageWindows, now)
  const colourAt = pct => (pct >= lines[3] ? 'error' : pct >= lines[0] ? 'warning' : 'success')

  // Six zones, each a whole-percent width from one line to the next; the gap between zones is the tick. A zone fills up to the level.
  // The terminal draws promptBorder near the fill colours, so its empty track is subtle.
  const track = surface === 'terminal' ? 'subtle' : 'promptBorder'
  const bar = (pct, colour) => {
    const edges = [0, ...lines.map(Math.round), 100]
    return box({ gap: 'xs', width: '100%' }, edges.slice(1).map((b, i) => {
      const a = edges[i]
      const w = b - a
      const fill = pct === null || w <= 0 ? 0 : Math.max(0, Math.min(100, Math.round(((pct - a) / w) * 100)))
      return box({ width: w + '%', height: 1, backgroundColor: track }, fill ? box({ width: fill + '%', height: 1, backgroundColor: colour }) : null)
    }))
  }

  const usage = [text('Usage brake', { bold: true })]
  if (!usageWindows.length) {
    usage.push(bar(null), text('No reading yet', { bold: true, dimColor: true }), text('With no reading, the brake refuses no call.', { dimColor: true }))
  } else {
    let told = false // two windows at one percent: only the first says it sets the level
    for (const w of usageWindows) {
      const ms = typeof w.resetsAt === 'string' ? Date.parse(w.resetsAt) : NaN
      const reset = hasReset(w, now)
      const sets = !told && !reset && usageWindows.filter(x => !hasReset(x, now)).length > 1 && w.percentUsed === level
      if (sets) told = true
      const kind = String(w.kind).replace('_', '-')
      usage.push(
        text(`${kind[0].toUpperCase()}${kind.slice(1)} window${reset ? '' : `: ${Number(w.percentUsed.toFixed(1))}% used`}${sets ? ' (this one sets the level)' : ''}`),
        ...(Number.isFinite(ms) ? [text(`Resets ${shortTime(ms)}`, { dimColor: true })] : []),
        reset ? bar(null) : bar(w.percentUsed, colourAt(w.percentUsed)),
        reset ? text('That window has reset, so it sets no level.', { dimColor: true }) : null,
      )
    }
  }
  // The head, the top crossed line with its effects, and the Next line take full weight; the lines under the top one dim.
  const summary = brakeSummary(level, brake.lines)
  const crossed = brakeRows(brake.lines).filter(r => level !== null && level >= r.at)
  const top = crossed.length ? crossed[crossed.length - 1] : null
  const status = summary.map((s, i) => {
    const last = i === summary.length - 1
    const dim = !!top && i >= 2 + top.effects.length && !last && s !== BRAKE_KEEPS_LINE
    // The pane adds what the text read-out leaves out: at the last line only the typed override lifts the brake.
    const shown = top && last && s.startsWith('Next: none') ? s.replace(/\.$/, ', and only your typed override lifts it.') : s
    return text(shown, { bold: i === 0, dimColor: dim })
  })

  const rows = BRAKE_LEVELS
  const ticks = box({ gap: 'xs', flexWrap: 'wrap' }, rows.map((r, i) => Button({
    key: 'line-' + r.word,
    label: `${level !== null && level >= lines[i] ? '●' : '○'} ${lines[i]}%`,
    ...(brakeDraft && brakeDraft.sel === i ? { variant: 'primary' } : {}),
    onPress: () => openLine($, i),
  })))
  // Drawn while a saved line holds over the shared lines, else only while it differs from the defaults.
  const reset = brake.custom ? Button({ key: 'reset-lines', label: 'Reset to defaults', onPress: () => resetLines($) }) : null
  const changed = !!brakeDraft && brakeDraft.lines.some((v, i) => v !== brake.lines[i])
  const edit = brakeDraft ? (() => {
    const i = brakeDraft.sel
    const r = rows[i]
    return box({ flexDirection: 'column', gap: 'xs', borderStyle: 'round', borderColor: brakeNote.refused ? 'error' : 'suggestion', padding: 'xs' },
      text(r.word, { bold: true }),
      box({ gap: 'xs' }, Button({ key: 'minus-' + r.word, label: '-', onPress: () => stepLine($, i, -1) }), text(`${lines[i]}%`, { bold: true }), Button({ key: 'plus-' + r.word, label: '+', onPress: () => stepLine($, i, 1) })),
      brakeNote.lines ? text(brakeNote.lines, { color: 'error' }) : null,
      ...r.effects.map(f => text(f, { dimColor: true })),
      box({ gap: 'xs', flexWrap: 'wrap' }, Button({ key: 'save-lines', label: 'Save lines', variant: 'primary', onPress: () => saveLines($, () => brakeDraft && brakeDraft.lines.slice()) }), Button({ key: 'cancel-lines', label: 'Cancel', onPress: () => cancelLines($) })),
      changed ? text('Not saved yet. Saved lines reach every session on this machine at its next reading.', { dimColor: true }) : null)
  })() : null
  const lineBlock = box({ flexDirection: 'column', gap: 'xs' },
    text(`Lines (${brakeSource(brake.custom, !!sharedLines)})`, { bold: true }),
    ticks,
    edit,
    reset,
    !edit && brakeNote.lines ? text(brakeNote.lines, brakeNote.refused ? { color: 'error' } : { dimColor: true }) : null,
    edit ? null : text('Press a line to move it. /brake usage <word> <n> also sets one.', { dimColor: true }))

  const cloud = (await $.env.get('CLAUDE_CODE_REMOTE')) === 'true'
  const load = [text('Load brake', { bold: true })]
  if (cloud) load.push(text('A cloud session always reads normal. The mode cannot be switched here.', { dimColor: true }))
  else {
    const { mode, until, limits } = await loadState($)
    load.push(
      box({ gap: 'xs', flexWrap: 'wrap' }, BRAKE_MODES.map(m => Button({ key: 'mode-' + m, label: m[0].toUpperCase() + m.slice(1), ...(m === mode ? { variant: 'primary' } : {}), onPress: () => pressMode($, m) }))),
      text('No load reading yet.', { dimColor: true }),
      until ? text(`Mode in force: ${mode}, until ${shortTime(until)}.`) : null,
      ...(cpuLimits(limits, mode) ? [text(cpuLines(limits, mode).trim(), { dimColor: true })] : []),
      brakeNote.mode ? text(brakeNote.mode, { color: 'error' }) : null,
      text('A length such as 8h is typed: /brake load turbo 8h.', { dimColor: true }))
  }
  return box({ flexDirection: 'column', gap: 'sm' }, box({ flexDirection: 'column', gap: 'xs' }, usage), lineBlock, status.length ? box({ flexDirection: 'column' }, status) : null, box({ flexDirection: 'column', gap: 'xs' }, load))
}

async function openSession($, id) {
  try { await loadDetail($, id, board ? board.rows : []) } catch { view = { id, detail: null, row: null } }
  $.ui.invalidate('ui.render')
}

// The Claude config folder and its hooks folder; config is '' when no variable names one.
async function configFolder($) {
  const env = { CLAUDE_CONFIG_DIR: await $.env.get('CLAUDE_CONFIG_DIR'), USERPROFILE: await $.env.get('USERPROFILE'), HOME: await $.env.get('HOME') }
  // A drive-letter USERPROFILE means Windows; the mod has no platform call.
  const win = /^[A-Za-z]:[\\/]/.test(env.USERPROFILE || '')
  const config = configDir(env, win ? 'win32' : 'posix')
  return { config, hooks: config ? config + (win ? '\\' : '/') + 'hooks' : '', win }
}

// One guard.log line through the guard's own locked writer (GUARD_PY), so the cull and the
// guard-log report read it. One python start per line; a failure loses the line and nothing else.
async function guardLog($, decision, matched) {
  try {
    const { config, hooks, win } = await configFolder($)
    if (!config) return note($, 'guard.log line not written: no config folder')
    const id = await ident($)
    let why = ''
    for (const py of win ? ['python', 'python3'] : ['python3', 'python']) {
      try {
        const r = await $.process.run([py, '-I', '-B', '-c', GUARD_PY, hooks, id, decision, QUESTION_RULE, matched], { cwd: config, timeoutMs: 10_000 })
        if (r.exitCode === 0) return
        why = clean(String(r.stderr).trim().split('\n').pop(), 100)
      } catch (err) { why = clean(err && err.message, 100) }
    }
    note($, 'guard.log line failed: ' + why)
  } catch (err) { note($, 'guard.log line failed: ' + (err && err.message)) }
}

// Whether the owner's override lifts this refusal, from one python start that also writes the guard.log line.
// { lifted, offer }. A failed start is no lift: the refusal stands.
async function brakeLift($, id, agentId, tool, matched) {
  try {
    const { config, hooks } = await configFolder($)
    const why = []
    for (const py of ['python3', 'python']) {
      try {
        const args = [py, '-I', '-B', '-c', BRAKE_PY, hooks, id, agentId || '', tool, matched, BRAKE_RULE]
        const r = await bounded($, $.process.run(args, { ...(config ? { cwd: config } : {}), timeoutMs: 5000 }), 6000)
        if (r.exitCode === 0) {
          const [first, ...rest] = String(r.stdout).trim().split('\n')
          return { lifted: first === 'override', offer: clean(rest.join(' '), 200) }
        }
        why.push(clean(String(r.stderr).trim().split('\n').pop(), 100))
      } catch (err) { why.push(clean(err && err.message, 100)) }
    }
    note($, 'usage brake override not read: ' + why.join('; '))
  } catch (err) { note($, 'usage brake override not read: ' + (err && err.message)) }
  return { lifted: false, offer: '' }
}

// The refusal of an agent's MCP call (AGENT_MCP_PY), else ''. A judgment that cannot run refuses.
async function agentMcpRefusal($, id, e) {
  const why = []
  try {
    const { config, hooks } = await configFolder($)
    for (const py of ['python3', 'python']) {
      try {
        const args = [py, '-I', '-B', '-c', AGENT_MCP_PY, hooks, id, e.agentId, e.tool, agentMcpInput(e)]
        const r = await bounded($, $.process.run(args, { ...(config ? { cwd: config } : {}), timeoutMs: 5000 }), 6000)
        if (r.exitCode === 0) {
          const out = String(r.stdout).trim()
          const verdict = out ? JSON.parse(out).hookSpecificOutput : null
          return verdict && verdict.permissionDecision === 'deny' ? String(verdict.permissionDecisionReason) : ''
        }
        why.push(clean(String(r.stderr).trim().split('\n').pop(), 100))
      } catch (err) { why.push(clean(err && err.message, 100)) }
    }
  } catch (err) { why.push(clean(err && err.message, 100)) }
  note($, 'agent MCP call not judged: ' + why.join('; '))
  return AGENT_MCP_NOT_RUN
}

// The refusal text of a session start on this computer (START_LOAD_PY), else ''. It refuses a Full machine and a
// prompt that breaks a lane rule or names nothing. `python` is tried when `python3` does not start, times out or exits
// nonzero with no `full` marker. A printed marker refuses unless a lift exits 0; a run that times out returns no output,
// so it counts as no marker.
async function startRefusal($, id, e) {
  const why = []
  try {
    const { config, hooks, win } = await configFolder($)
    const text = v => (typeof v === 'string' ? v.replace(/\0/g, ' ') : '')
    // A command line has a length limit, the shortest on Windows: a longer prompt is judged by its head.
    const prompt = text(e.prompt).slice(0, win ? START_PROMPT_MAX_WIN : START_PROMPT_MAX)
    let caller = ''
    try { caller = text(await $.session.cwd()) } catch { /* no folder: no name is judged */ }
    const timeoutMs = /(Step|Ruling):/.test(prompt) ? APP_PROCESS_MAX_MS : START_CHECK_MS
    for (const py of ['python3', 'python']) {
      const at = await $.clock.now()
      try {
        const args = [py, '-I', '-B', '-c', START_LOAD_PY, hooks, id, e.agentId || '', e.tool, prompt, text(e.cwd), text(e.repository), caller]
        const r = await $.process.run(args, { ...(config ? { cwd: config } : {}), timeoutMs })
        const lines = String(r.stdout).split(/\r?\n/)
        const [marker, reason, last] = lines
        if (marker === 'full' && !(r.exitCode === 0 && last === 'override')) {
          return clean([reason || 'Load brake (rule load-brake): the machine is full.', r.exitCode === 0 ? String(last || '').replace(/`/g, "'") : ''].filter(Boolean).join(' '), 600)
        }
        if (r.exitCode === 0) {
          const said = mark => { const at = lines.indexOf(mark); return at < 0 ? '' : lines[at + 1] || '' }
          if (said('note')) note($, 'session start: ' + clean(said('note'), 200))
          return said('deny') ? clean(said('deny'), 600) : ''
        }
        why.push(clean(String(r.stderr).trim().split('\n').pop(), 100))
      } catch (err) {
        why.push(clean(err && err.message, 100))
        // A run the app ended at its longest is not run again: a second one would hold the start as long.
        if (timeoutMs === APP_PROCESS_MAX_MS && (await $.clock.now()) - at >= timeoutMs) break
      }
    }
  } catch (err) { why.push(clean(err && err.message, 100)) }
  note($, 'session start not checked: ' + why.join('; '))
  return ''
}

// Python that reuses the installed handoff hook's own path functions, so no second copy of
// the handoff path rules lives here. argv: hooks folder, session id, mode ("plan" makes no folder).
const HANDOFF_PY = [
  'import sys, json',
  'sys.path.append(sys.argv[1])',
  'import precompact_handoff as p',
  'if sys.argv[3] != "plan": p.ensure_handoff_dir(sys.argv[2])',
  'print(json.dumps({"handoff": p.handoff_path(sys.argv[2]), "prompt": p.prompt_path()}))',
].join('\n')

// The handoff and prompt paths from the installed handoff hook. { paths, why }: paths is null when no python gave them.
// mode "plan" makes no folder.
async function handoffPaths($, { config, hooks }, id, mode) {
  const why = []
  for (const py of ['python3', 'python']) {
    try {
      // -I: no current-folder or user-site imports. cwd is the config folder, never the session's:
      // a json.py or datetime.py in a repo must not run.
      const r = await $.process.run([py, '-I', '-B', '-c', HANDOFF_PY, hooks, id, mode], { ...(config ? { cwd: config } : {}), timeoutMs: 10_000 })
      const o = r.exitCode === 0 ? JSON.parse(String(r.stdout).trim().split('\n').pop()) : null
      if (o && typeof o.handoff === 'string' && typeof o.prompt === 'string') return { paths: o, why }
      why.push(`${py}: ${clean(String(r.stderr).trim().split('\n').pop(), 100) || 'no usable output'}`)
    } catch (err) {
      why.push(`${py}: ${clean(err && err.message, 100)}`)
    }
  }
  return { paths: null, why }
}

// strict: no config folder is a refusal to send. The wind-down passes false: python finds the folder itself. lead: words that
// open the same one prompt (an intercom wind-down message).
async function safeStop($, args, strict = true, lead = '') {
  const plan = String(args ?? '').trim() === 'plan'
  const id = await ident($)
  if (!isSessionId(id)) return safeStopPlan(null, ['this session id'])
  const { config, hooks, win } = await configFolder($)
  if (!config && strict) return safeStopPlan(null, ['the config folder (set CLAUDE_CONFIG_DIR, HOME, or USERPROFILE)'])
  const { paths, why } = await handoffPaths($, { config, hooks }, id, plan ? 'plan' : 'run')
  if (!paths) return safeStopPlan(null, [`python with ${hooks}${win ? '\\' : '/'}precompact_handoff.py (${why.join('; ')})`])
  for (const p of [paths.handoff, paths.prompt]) {
    // A path is shown and sent whole or not at all: never a cut path.
    if (Array.from(p).length > MAX_PATH) return `Safe stop: a path from the handoff hook is over ${MAX_PATH} characters. Nothing was sent.`
  }
  const handoff = cleanPath(paths.handoff)
  const text = (lead ? lead + '\n\n' : '') + safeStopMessage(cleanPath(paths.prompt), handoff)
  if (plan) return safeStopPlan(text, [])
  try {
    // A lead is the person's intercom words, so the prompt goes in as theirs; a typed /safe-stop stays framed.
    const sent = await $.prompt.submit({ text, ...(lead ? { asUser: true } : {}) })
    if (sent && sent.drop) throw new Error('dropped: ' + clean(sent.drop, 80))
  } catch (err) {
    return 'Safe stop: could not send (' + clean(err && err.message, 100) + '). Nothing was sent.'
  }
  await markStopped($, id)
  return SAFE_STOP_SENT + ' The prompt is queued until this session is idle. It then writes its handoff at ' + handoff + '.'
}
