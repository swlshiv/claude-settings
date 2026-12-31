// Pure helpers for session-board. No host calls here, so node can test them.

export const STALE_MS = 120_000
export const HEARTBEAT_MS = 30_000
export const ENTRY_MAX_BYTES = 1024
export const DETAIL_MAX_BYTES = 3072
export const MAX_KEYS = 200 // entries read per refresh, newest key first
export const GC_MS = 86_400_000 // an entry this long past its last beat is deleted
export const SKEW_MS = 30_000 // a stamp further ahead than this is not fresh
export const READ_MAX_AGE_MS = 330_000 // a git reading older than this is unknown: the idle read interval plus one beat
export const MAX_POLLS = 10 // board refreshes on the heartbeat with no /board call
export const GRACE_MS = 100 // most a hook waits for its refresh
export const READ_BUDGET_MS = 3000 // most one host read may take
export const MAX_PATH = 4000
export const TO_MAX = 300 // a session name is kept and matched to this length (review round 2 of judge-scope), never the 40-char display cap
export const GIT_IDLE_MS = 300_000 // an idle session reads git at most this often (a turn end or an attach reads too)
export const MAX_RECENT = 5
export const MAX_AGENTS = 8
export const MAX_SPAWN_TYPES = 6
export const MAX_FILES = 2000
export const AGENTS_TIMEOUT_MS = 8000
export const GIT_TIMEOUT_MS = 5000
const EDIT_TOOLS = new Set(['Edit', 'Write', 'MultiEdit', 'NotebookEdit'])
const FILE_TOOLS = new Set(['Read', 'Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'Glob', 'Grep'])
const SPAWN_TOOLS = new Set(['Agent', 'Task'])
const LIVE = new Set(['pending', 'running', 'waiting'])
// Runs of /safe-stop that do not come from the person. Not a list of who may run it: the
// desktop app can arrive as "unclassified", so only these are refused.
const NON_USER_ORIGINS = new Set(['plugin', 'peer', 'peer-send-message', 'projects-relay', 'channel', 'coordinator', 'observer', 'observer-activity', 'task-notification', 'scheduled-trigger', 'auto-continuation'])
export const isUserOrigin = origin => !(origin && typeof origin === 'object' && NON_USER_ORIGINS.has(origin.kind))
// Prompts that end a safe stop. An allow list, unlike isUserOrigin: an origin the host cannot name keeps the stop mark.
// `sdk` is left out: desktop wake notes arrive with it, and no person typed them.
const PERSON_ORIGINS = new Set(['composer', 'bridge'])
export const isPersonPrompt = origin => PERSON_ORIGINS.has(origin?.kind)

// Plain text for anything shown. Control, format and bidi characters become spaces. Markup
// characters become "_". Long runs of combining marks go. The result is short and inert.
export function clean(v, max = 40) {
  let s = typeof v === 'string' ? v : v == null ? '' : String(v)
  s = s.replace(/[\p{C}]/gu, ' ').replace(/[<>&"`]/g, '_')
  s = s.replace(/\p{M}{3,}/gu, '').replace(/\s+/g, ' ').trim()
  const chars = Array.from(s)
  return chars.length > max ? chars.slice(0, Math.max(0, max - 1)).join('') + '…' : s
}

// A path or file path shown or sent whole: control and bidi characters go, nothing else changes.
// Not for names on the board: those go through clean().
export function cleanPath(v) {
  const s = typeof v === 'string' ? v : ''
  return Array.from(s.replace(/\p{C}/gu, '')).slice(0, MAX_PATH).join('')
}

// A whole number in [lo, hi], else null.
export const num = (v, lo = 0, hi = 999_999) =>
  typeof v === 'number' && Number.isFinite(v) ? Math.min(hi, Math.max(lo, Math.round(v))) : null

export const baseName = p => String(p ?? '').split(/[\\/]/).filter(Boolean).pop() ?? ''
// UTF-8 size of the JSON text. The mod runs where there is no Node, so no Buffer.
export function byteLen(o) {
  let n = 0
  for (const ch of JSON.stringify(o)) {
    const c = ch.codePointAt(0)
    n += c < 0x80 ? 1 : c < 0x800 ? 2 : c < 0x10000 ? 3 : 4
  }
  return n
}
const isId = v => typeof v === 'string' && /^[0-9a-zA-Z_-]{8,64}$/.test(v)
export const isSessionId = isId

// The one git call per turn. Hooks, the optional lock and fsmonitor stay off.
export const gitArgs = () => ['git', '-c', 'core.fsmonitor=false', '--no-optional-locks', 'status', '--porcelain=v2', '--branch']

// `git status --porcelain=v2 --branch`. unpushed is null when git gives no ahead count
// (no upstream): unknown, never zero.
export function parseStatus(text) {
  let branch = ''
  let ahead = null
  let dirty = 0
  for (const line of String(text ?? '').split('\n')) {
    if (line.startsWith('# branch.head ')) branch = line.slice(14).trim()
    else if (line.startsWith('# branch.ab ')) {
      const m = line.match(/\+(\d+) -(\d+)/)
      if (m) ahead = Number(m[1])
    } else if (line && line[0] !== '#') dirty++
  }
  return { branch: branch === '(detached)' ? 'detached' : branch, dirty: Math.min(dirty, 9999), unpushed: ahead === null ? null : Math.min(ahead, 9999) }
}

// Names that say they hold secrets. The base-name rules of isSecretPath in mods/plain-diff, copied
// on purpose: each mod stands alone and neither imports the other. plain-diff's full-path rule
// (.kube/config) is not here, as only the base name is judged.
export function isSecretName(name) {
  const b = String(name).replace(/\\/g, '/').split('/').pop().toLowerCase()
  return (
    (/^\.env(\..*)?$/.test(b) && !/\.(example|sample|template|dist)$/.test(b)) ||
    /\.(env|pem|key|p12|pfx|jks|keystore|ppk|asc|tfvars|tfstate|p8)$/.test(b) ||
    /\.tfstate\./.test(b) ||
    b === 'wp-config.php' ||
    b === 'kubeconfig' ||
    /^\.(envrc|npmrc|netrc|pgpass|pypirc|htpasswd|git-credentials)$/.test(b) ||
    b === '_netrc' ||
    /^id_(rsa|dsa|ecdsa|ed25519)$/.test(b) ||
    /^(application_default_)?credentials(\.(json|ya?ml|toml|ini|xml|csv|txt))?$/.test(b) ||
    /^secrets?\.(json|ya?ml|md|txt|env|toml)$/.test(b) ||
    /^service-account.*\.json$/.test(b)
  )
}

// What one tool call adds to the recent list: the tool name and, for a file tool only, a file
// name. An MCP tool, a Bash command and any tool off the list give no name. A Grep or Glob path
// counts only when its last part has an extension: a folder path never shows.
// ponytail: a folder named like a file (v1.2) still passes. Upgrade: ask the file system.
export function toolTarget(tool, input) {
  const i = input && typeof input === 'object' ? input : {}
  const out = { t: clean(tool, 24), f: '', edit: EDIT_TOOLS.has(tool), path: '' }
  if (!FILE_TOOLS.has(tool)) return out
  const path = tool === 'NotebookEdit' ? i.notebook_path : tool === 'Glob' || tool === 'Grep' ? i.path : i.file_path
  if (typeof path !== 'string' || !path) return out
  const name = baseName(path)
  if ((tool === 'Glob' || tool === 'Grep') && !/\.[^.\s]+$/.test(name)) return out
  out.f = isSecretName(name) ? '(secret file)' : clean(name, 40)
  if (out.edit) out.path = path
  return out
}

export const spawnType = input => clean(input && typeof input === 'object' ? input.subagent_type || 'general-purpose' : 'general-purpose', 24)

// Spawn counts as a plain object, from a Map or an object. A type named like an
// Object.prototype key (constructor, __proto__) is an own key here, never the inherited one.
const put = (o, k, n) => Object.defineProperty(o, k, { value: n, enumerable: true, writable: true, configurable: true })
function capSpawns(spawns) {
  const out = {}
  const sums = new Map()
  for (const [k, n] of spawns instanceof Map ? spawns : Object.entries(spawns ?? {})) {
    const key = clean(k, 24)
    const count = num(n, 0, 9999) ?? 0
    if (key && count > 0) sums.set(key, (sums.get(key) ?? 0) + count)
  }
  let other = 0
  ;[...sums].sort((a, b) => b[1] - a[1]).forEach(([k, n], i) => {
    if (i < MAX_SPAWN_TYPES) put(out, k, n)
    else other += n
  })
  if (other) put(out, 'other', (Object.prototype.hasOwnProperty.call(out, 'other') ? out.other : 0) + other)
  return out
}

// Shrink until the JSON fits the cap: spawn types first, then the long text fields.
function fit(obj, cap, steps) {
  for (const step of steps) {
    if (byteLen(obj) <= cap) return obj
    step(obj)
  }
  return byteLen(obj) <= cap ? obj : { v: 1, at: obj.at }
}
const half = (o, k) => { o[k] = Array.from(o[k]).slice(0, Math.max(1, Math.floor(Array.from(o[k]).length / 2))).join('') }

// The `sess:<id>` entry. Under 1 KB. Repo name and branch only: no prompt, no path.
export function buildEntry(s) {
  const e = {
    v: 1,
    repo: clean(s.repo, 40),
    branch: clean(s.branch, 60),
    state: s.ask || !s.working ? 'waiting' : 'working',
    ask: !!s.ask,
    dirty: num(s.dirty, 0, 9999),
    unpushed: num(s.unpushed, 0, 9999),
    agents: num(s.agents, 0, 99) ?? 0,
    spawns: capSpawns(s.spawns),
    ctx: num(s.ctx, 0, 100),
    at: s.now,
  }
  // When the git counts were read. Absent for an entry that has no reading time.
  if (num(s.rt, 0, 8.64e15) !== null) e.rt = num(s.rt, 0, 8.64e15)
  // The last turn start or end. Absent for a session that has had neither.
  if (num(s.act, 0, 8.64e15) !== null) e.act = num(s.act, 0, 8.64e15)
  const dropSpawn = o => { const k = Object.keys(o.spawns).pop(); if (k) delete o.spawns[k] }
  return fit(e, ENTRY_MAX_BYTES, [...Array(MAX_SPAWN_TYPES + 1).fill(dropSpawn), o => half(o, 'branch'), o => half(o, 'branch'), o => half(o, 'repo'), o => half(o, 'repo'), o => half(o, 'repo')])
}

// The `detail:<id>` record. About 3 KB. File names only.
export function buildDetail(s) {
  const d = {
    v: 1,
    at: s.now,
    recent: (s.recent ?? []).slice(-MAX_RECENT).map(r => ({ t: clean(r.t, 24), f: clean(r.f, 40) })),
    files: num(s.files, 0, 99_999) ?? 0,
    agents: (s.agents ?? []).slice(0, MAX_AGENTS).map(a => ({ t: clean(a.type, 24), s: clean(a.status, 12) })),
    spawns: capSpawns(s.spawns),
    perm: { ask: num(s.perm?.ask, 0, 99_999) ?? 0, deny: num(s.perm?.deny, 0, 99_999) ?? 0, wait: num(s.perm?.wait, 0, 99) ?? 0 },
    receipt: s.receipt ? { sec: num(s.receipt.sec, 0, 999_999) ?? 0, tools: num(s.receipt.tools, 0, 99_999) ?? 0, edits: num(s.receipt.edits, 0, 99_999) ?? 0, asks: num(s.receipt.asks, 0, 99_999) ?? 0, aborted: !!s.receipt.aborted } : null,
  }
  return fit(d, DETAIL_MAX_BYTES, [o => { o.agents.length = Math.min(o.agents.length, 3) }, o => { o.recent = o.recent.slice(-2) }, o => { o.agents = [] }, o => { o.recent = [] }, o => { o.spawns = {} }])
}

// Read back from the store: another writer on the machine may have put anything there.
export function readEntry(raw) {
  if (!raw || typeof raw !== 'object' || raw.v !== 1) return null
  const at = num(raw.at, 0, 8.64e15)
  if (at === null) return null
  const spawns = capSpawns(raw.spawns && typeof raw.spawns === 'object' ? raw.spawns : {})
  const e = {
    repo: clean(raw.repo, 40),
    branch: clean(raw.branch, 60),
    // A missing or odd state is unknown, never waiting: waiting would let it count as ready.
    state: raw.state === 'working' || raw.state === 'waiting' ? raw.state : 'unknown',
    ask: raw.ask === true,
    dirty: num(raw.dirty, 0, 9999),
    unpushed: num(raw.unpushed, 0, 9999),
    agents: num(raw.agents, 0, 99) ?? 0,
    spawns,
    ctx: num(raw.ctx, 0, 100),
    at,
  }
  const rt = num(raw.rt, 0, 8.64e15)
  if (rt !== null) e.rt = rt
  // null, not absent: an entry from an older mod has no activity time, and a filter must see that.
  e.act = num(raw.act, 0, 8.64e15)
  return e
}
export function readDetail(raw) {
  if (!raw || typeof raw !== 'object' || raw.v !== 1) return null
  return buildDetail({
    now: num(raw.at, 0, 8.64e15) ?? 0,
    recent: Array.isArray(raw.recent) ? raw.recent.filter(r => r && typeof r === 'object').map(r => ({ t: r.t, f: r.f })) : [],
    files: raw.files,
    agents: Array.isArray(raw.agents) ? raw.agents.filter(a => a && typeof a === 'object').map(a => ({ type: a.t, status: a.s })) : [],
    spawns: raw.spawns && typeof raw.spawns === 'object' ? raw.spawns : {},
    perm: raw.perm && typeof raw.perm === 'object' ? raw.perm : {},
    receipt: raw.receipt && typeof raw.receipt === 'object' ? raw.receipt : null,
  })
}

// Hidden after 2 minutes without a heartbeat. A stamp more than 30 s ahead of now is not fresh.
export const isFresh = (entry, now) => !!entry && entry.at <= now + SKEW_MS && now - entry.at <= STALE_MS

// Update-ready: no running agents, waiting, no permission ask, no unpushed commits, clean tree.
// true, false, or 'unknown' when a git count is missing or its reading (e.rt) is older than
// 330 s or stamped ahead. Only true counts as ready. Without `now`, the reading time is not checked.
export function readiness(e, now) {
  if (!e || e.agents !== 0 || e.state !== 'waiting' || e.ask) return false
  if (e.dirty === null || e.unpushed === null) return 'unknown'
  if (typeof e.rt === 'number' && typeof now === 'number' && (now - e.rt > READ_MAX_AGE_MS || e.rt - now > SKEW_MS)) return 'unknown'
  return e.dirty === 0 && e.unpushed === 0
}
export const isUpdateReady = (e, now) => readiness(e, now) === true

// `claude agents --json` text to rows. Anything else gives []. A "waiting" row is a session
// that waits on a permission answer.
export function parseAgentsJson(text) {
  let list
  try { list = JSON.parse(text) } catch { return [] }
  return agentRows(list)
}

// Rows from an already parsed `claude agents --json` list. Not an array gives [].
export function agentRows(list) {
  if (!Array.isArray(list)) return []
  const state = s => (s === 'busy' ? 'working' : s === 'idle' || s === 'waiting' ? 'waiting' : 'unknown')
  return list
    .filter(r => r && typeof r === 'object' && isId(r.sessionId))
    .map(r => ({ id: r.sessionId, name: typeof r.name === 'string' ? clean(r.name, TO_MAX) : '', repo: clean(baseName(r.cwd), 40), state: state(r.status), ask: r.status === 'waiting' }))
}

// The `claude agents` state of the one row named `name`: busy, idle or waiting (on a permission
// answer). 'unseen' when no row, or more than one row, has that name, or its state is unknown.
export function receiverState(rows, name) {
  const find = n => (rows ?? []).filter(r => n && r.name === n)
  const full = typeof name === 'string' ? clean(name, TO_MAX) : ''
  let hits = find(full)
  // ListAgents prints `name [ref]` when names clash. Only when the full name matches nothing, drop the ref.
  if (!hits.length && typeof name === 'string') hits = find(clean(name.replace(/ \[[^\]]*\]$/, ''), TO_MAX))
  if (hits.length !== 1) return 'unseen'
  const r = hits[0]
  return r.state === 'working' ? 'busy' : r.state !== 'waiting' ? 'unseen' : r.ask ? 'waiting' : 'idle'
}

// Rows for the board: `claude agents` rows seeded first, then fresh store entries merged in by
// session id. A session without an entry shows as "no detail". entries: Map id -> readEntry().
export function mergeRows(agentRows, entries, now) {
  const rows = new Map()
  for (const a of agentRows ?? []) rows.set(a.id, { id: a.id, repo: a.repo, branch: '', state: a.state, ask: !!a.ask, ready: null, ctx: null, agents: null, detail: false })
  for (const [id, e] of entries ?? []) {
    if (!isFresh(e, now) || !isId(id)) continue
    rows.set(id, { id, repo: e.repo, branch: e.branch, state: e.state, ask: e.ask, ready: readiness(e, now), ctx: e.ctx, agents: e.agents, detail: true, at: e.at })
  }
  const order = { working: 0, waiting: 1, unknown: 2 }
  return [...rows.values()].sort((a, b) => order[a.state] - order[b.state] || a.repo.localeCompare(b.repo) || a.branch.localeCompare(b.branch) || a.id.localeCompare(b.id))
}

export function bandText(rows) {
  if (!rows.length) return 'No sessions found'
  const n = s => rows.filter(r => r.state === s).length
  const parts = [`${n('working')} working`, `${n('waiting')} waiting`, `update-ready ${rows.filter(r => r.ready === true).length} of ${rows.length}`]
  if (n('unknown')) parts.push(`${n('unknown')} unknown`)
  const blind = rows.filter(r => !r.detail).length
  if (blind) parts.push(`${blind} no detail`)
  return parts.join(', ')
}

const pad = (s, n) => { const c = Array.from(s); return c.length > n ? c.slice(0, n - 1).join('') + '…' : s + ' '.repeat(n - c.length) }
const stateLabel = r => (r.state === 'waiting' && r.ask ? 'permission' : r.state)
const readyLabel = r => (r.ready === null ? 'no detail' : r.ready === 'unknown' ? 'unknown' : r.ready ? 'ready' : 'not ready')
function widths(cols) {
  const c = num(cols, 40, 400) ?? 80
  return { repo: 18, branch: Math.max(8, Math.min(24, c - 52)), state: 10, ready: 9 }
}
export function headerText(cols) {
  const w = widths(cols)
  return [pad('repo', w.repo), pad('branch', w.branch), pad('state', w.state), pad('update', w.ready), pad('ctx', 4), 'ag'].join(' ')
}
export function rowText(r, cols) {
  const w = widths(cols)
  return [pad(r.repo, w.repo), pad(r.branch || '-', w.branch), pad(stateLabel(r), w.state), pad(readyLabel(r), w.ready), pad(r.ctx === null ? '-' : `${r.ctx}%`, 4), r.agents === null ? '-' : String(r.agents)].join(' ')
}

export const ago = (now, at) => {
  const s = Math.max(0, Math.round((now - at) / 1000))
  return s < 90 ? `${s} s ago` : `${Math.round(s / 60)} min ago`
}

// Lines for the per-session view. row: a mergeRows row; detail: readDetail() or null.
export function detailLines(row, detail, now) {
  const out = [`${clean(row.repo, 24)}  ${clean(row.branch, 32) || '-'}  ${stateLabel(row)}  ${readyLabel(row)}`]
  if (!row.detail || !detail) {
    out.push(row.detail ? 'Detail record not found yet.' : 'No detail: this session does not run the session-board mod.')
    return out
  }
  const spawns = Object.entries(detail.spawns).map(([k, n]) => `${k} ${n}`).join(', ')
  out.push(`Context ${row.ctx === null ? '-' : row.ctx + '%'}   Files touched ${detail.files}   Updated ${ago(now, row.at ?? detail.at)}`)
  out.push(`Agents running ${row.agents ?? 0}: ${detail.agents.map(a => `${a.t} ${a.s}`).join(', ') || 'none'}`)
  out.push(`Spawned: ${spawns || 'none'}`)
  out.push(`Permission checks: ${detail.perm.ask} asked, ${detail.perm.deny} denied, ${detail.perm.wait} waiting now`)
  out.push(`Recent: ${detail.recent.map(r => (r.f ? `${r.t} ${r.f}` : r.t)).join(' | ') || 'none'}`)
  const r = detail.receipt
  out.push(r ? `Last turn: ${r.sec} s, ${r.tools} tool calls, ${r.edits} edits, ${r.asks} permission checks${r.aborted ? ', stopped early' : ''}` : 'Last turn: none yet')
  return out
}

// The Claude config folder: CLAUDE_CONFIG_DIR, else the home folder plus .claude. On win32 the
// home folder is USERPROFILE before HOME: under Git Bash HOME is an MSYS path (/c/Users/x) that
// a Windows program cannot use. env holds CLAUDE_CONFIG_DIR, USERPROFILE and HOME, as set.
export function configDir(env, platform) {
  const e = env ?? {}
  if (e.CLAUDE_CONFIG_DIR) return e.CLAUDE_CONFIG_DIR
  const win = platform === 'win32'
  const home = win ? e.USERPROFILE || e.HOME : e.HOME || e.USERPROFILE
  return home ? home + (win ? '\\' : '/') + '.claude' : ''
}

// The question-box check (rule questions-go-to-owner). A box stops the session until the owner
// answers, and running work goes on with no brake. The agent list is the host's; the background
// tasks (commands and workflows) are the ones this mod saw start and not yet end.
export const QUESTION_RULE = 'question-box-while-work'

// Python that writes one guard.log line through hooks/guard_core.py's own locked writer.
// argv: hooks folder, session id, decision, rule, matched.
export const GUARD_PY = [
  'import sys',
  'sys.path.append(sys.argv[1])',
  'import guard_core as g',
  'g.set_log_session(sys.argv[2])',
  'g.record("AskUserQuestion", sys.argv[3], sys.argv[4], sys.argv[5])',
].join('\n')

// Live agents in the host's list, the asking loop left out: it cannot wait on itself.
export function liveAgentCount(list, selfId) {
  return (Array.isArray(list) ? list : []).filter(a => a && LIVE.has(a.status) && !(selfId && a.id === selfId)).length
}

// The task id and status of a task notice, or null for any other text.
export function taskNotice(text) {
  const s = typeof text === 'string' ? text : ''
  const id = /<task-id>([^<\s]{1,200})<\/task-id>/.exec(s)
  const status = /<status>([^<\s]{1,40})<\/status>/.exec(s)
  return id ? { id: id[1], status: status ? status[1] : '' } : null
}

// The id a TaskStop call stopped: the output's task_id, else the input's task_id or deprecated shell_id,
// else the id in the output message "Successfully stopped task: <id>" (hooks/stall_watch.py STOPPED).
export function stoppedTaskId(out, input) {
  const pick = (...vals) => vals.find(v => typeof v === 'string' && v)
  const msg = out && typeof out.message === 'string' ? /^\s*Successfully stopped task: (\S+)/.exec(out.message) : null
  return pick(out && out.task_id, input && input.task_id, input && input.shell_id, msg && msg[1])
}

// The id in a TaskStop failure "No task found with ID: <id>": no task has that id, so it is not tracked.
// The failure arrives as a thrown error or an error result, so the text is read from either.
export function goneTaskId(failure) {
  let text = ''
  try { text = failure instanceof Error ? failure.message : JSON.stringify(failure) || '' } catch { /* no text */ }
  const m = /No task found with ID: ([^\s"'\\,}]+)/.exec(text)
  return m ? m[1] : undefined
}

const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`

// A tool call that starts another session: the desktop start (hooks/guard.py SESSION_TOOL), the start-lane
// mod's start (hooks/shared_names.py START_LANE_TOOL) or the cloud start. The guard is Python, so its names are
// copied here. Exact MCP names only: a lookalike such as create_session_tags or another server's start_session
// is not a start.
const APP_START_TOOL = 'mcp__ccd_session__start_session'
export const LANE_START_TOOL = 'mcp__start-lane__start_lane' // the start-lane mod's start, which calls APP_START_TOOL
export const LOCAL_START_TOOLS = [APP_START_TOOL, LANE_START_TOOL] // they start on this computer
// The keys of a tool.call event that are not start_lane's own input: the envelope, and the two the start-lane mod sets itself.
const NOT_LANE_INPUT = new Set(['tool', 'tool_use_id', 'agentId', 'consent', 'requestMeta', 'use_worktree', 'initiation'])
// Whether `e` is the start_session call that the start-lane mod raises inside one of `passes`, the running start_lane events
// that cleared the brakes. It spends that pass, so one start_lane lets one start_session through. The host names the plugin
// that raised a call in `origin`; where it names none, the arguments alone decide.
export function takeLanePass(passes, e, origin) {
  if (e.tool !== APP_START_TOOL || (origin && origin.plugin !== 'start-lane')) return false
  for (const outer of passes) {
    if (outer.title === e.title && outer.prompt === e.prompt && Object.keys(e).every(k => NOT_LANE_INPUT.has(k) || outer[k] === e[k])) return passes.delete(outer)
  }
  return false
}
export const SESSION_START_TOOLS = [...LOCAL_START_TOOLS, 'mcp__claude-code-remote__create_session']
export const startsSession = tool => SESSION_START_TOOLS.includes(tool)

// A tool.call result that answered without error (isError or is_error): a deny or an error result is no start.
export const answered = r => !!r && typeof r === 'object' && 'result' in r && !r.deny && r.isError !== true && r.is_error !== true

// The count a start record (store key started:<id>, { n, at }) holds, 0 when it holds none.
export const startedCount = raw => (raw && typeof raw === 'object' ? num(raw.n, 0, 999) ?? 0 : 0)

// The refusal text, or null when nothing runs and no session was started. A started session may
// wait on this one for as long as this one lives.
export function questionRefusal(agents, tasks, started = 0) {
  if (!agents && !tasks && !started) return null
  const why = []
  if (agents || tasks) why.push([agents ? plural(agents, 'agent') : '', tasks ? plural(tasks, 'background task') : ''].filter(Boolean).join(' and ') + ' of this session still run')
  if (started) why.push(`this session started ${plural(started, 'session')}, which may wait on it`)
  return `Question box refused: ${why.join(', and ')}. A box stops the session until the owner answers. Ask in your reply instead, and send the question to the waiting page's writer in the same turn. Then keep working on what does not depend on the answer (rule questions-go-to-owner).`
}

// The usage brake (rule usage-brake). The level is the higher of the all-models five_hour and seven_day windows of the
// session's own measure event, or null with no reading. A per-model window and the gateway's spend_limit set none, so an
// account with neither window never brakes.
export const BRAKE_RULE = 'usage-brake'
const BRAKE_WINDOWS = new Map([['five_hour', 'five-hour'], ['seven_day', 'seven-day']])
// An Agent or Task spawn that lands open work still passes at the spawn row: these types, or a brief that opens with one of these lines.
const BRAKE_SPAWN_TYPES = new Set(['reviewer', 'refuter', 'Explore'])
const BRAKE_BRIEF = /^(?:Round [23] of 3|Fix check)(?![\w])/
// The four git lines the saving step leaves open to the main session: push, status, add, commit.
const BRAKE_GIT = /^\s*git(?:\s+-C\s+\S+)?\s+(?:push|status|add|commit)(?:\s|$)/
const BRAKE_HANDOFF_TOOLS = new Set(['Read', 'Write', 'Edit', 'MultiEdit'])

const isNewWorkSpawn = (tool, input) => SPAWN_TOOLS.has(tool) && !(
  input && typeof input === 'object' && (BRAKE_SPAWN_TYPES.has(input.subagent_type) || BRAKE_BRIEF.test(openingLine(input.prompt))))

// The brake's one table. A threshold is a row, and each row adds to the rows under it: refuses(call) is true for a call
// that row stops. A call is refused at a level when any row at or under the level stops it, and the refusal text comes from
// the highest such row. windDown marks the row where the session gets one /safe-stop prompt per crossing.
// effects: the read-out's lines under the row, one sentence each, in active voice.
// call: { tool, input, sessionId, agentId }
export const BRAKE_LEVELS = [
  { at: 82, word: 'workflows', effects: ['Refuses Workflow.'], text: 'Start no Workflow.', refuses: c => c.tool === 'Workflow' },
  { at: 85, word: 'sessions', effects: ['Refuses session starts too.'], text: 'Start no new session.', refuses: c => startsSession(c.tool) },
  {
    at: 88, windDown: true, word: 'winddown',
    effects: ['Refuses new-work Agent and Task spawns too.', 'Sends one /safe-stop prompt.'],
    text: 'Start no new-work Agent or Task spawn: only a reviewer, a refuter, Explore, or a brief that opens with Round 2 of 3, Round 3 of 3 or Fix check may start. Land the work that is open.',
    refuses: c => isNewWorkSpawn(c.tool, c.input),
  },
  {
    at: 92, word: 'save',
    effects: ['Refuses every call, with one exception.', 'In the main session it allows git push, status, add, commit, and your handoff read and write.'],
    text: "Saving step: every call is refused, an agent's too, except in the main session one git push, status, add or commit line and the read and write of your own handoff. Commit and push your work, write your handoff, and stop.",
    refuses: c => {
      const git = c.tool === 'Bash' && c.input && typeof c.input.command === 'string' && BRAKE_GIT.test(c.input.command) && !chainsCommands(c.input.command)
      return !!c.agentId || !(git || isOwnHandoff(c.tool, c.input, c.sessionId))
    },
  },
  {
    at: 96, word: 'hardstop',
    effects: ['Refuses every call.'],
    text: "Hardstop: every call is refused. Only the person's typed override lifts it.",
    refuses: () => true,
  },
]
// The lines in force are five numbers, one per row, in row order, and replace the `at` of each row. They come from the
// first of: the person's saved lines (store key BRAKE_LEVELS_KEY, written by /brake), the shared userConfig option
// brake_lines (read at load), BRAKE_LEVELS' own numbers. brakeRows is read at each session.measure reading, never once at load.
export const BRAKE_LEVELS_KEY = 'brake-levels'
export const BRAKE_DEFAULT_LINES = BRAKE_LEVELS.map(r => r.at)
// The five lines in ascending order, each a number from 1 to 100, else null. Rows must stay ascending: each row adds to the rows under it.
export function parseLines(list) {
  if (!Array.isArray(list) || list.length !== BRAKE_LEVELS.length) return null
  if (!list.every((n, i) => typeof n === 'number' && Number.isFinite(n) && n >= 1 && n <= 100 && (i === 0 || n > list[i - 1]))) return null
  return list.slice()
}
// The text of /brake's five numbers, or null when it is not five ascending numbers.
export const parseLinesText = text => parseLines(String(text ?? '').trim().split(/[\s,]+/).map(w => (/^\d+(?:\.\d+)?$/.test(w) ? Number(w) : NaN)))
// `<word> <n>`, one line by its row's word; `wind down` and `hard stop` may be two words, and a % may follow the number.
// { row, n }, or null for any other text.
export function parseLineEdit(text) {
  const m = /^(.+?)\s+(\d+(?:\.\d+)?)%?$/.exec(String(text ?? '').trim())
  if (!m) return null
  const word = m[1].toLowerCase().replace(/^(wind|hard)[ -]+(down|stop)$/, '$1$2')
  const row = BRAKE_LEVELS.findIndex(r => r.word === word)
  return row < 0 ? null : { row, n: Number(m[2]) }
}
// What is in force for a store value and the shared lines (null when the option is missing or bad): { lines, custom }.
// custom: saved lines are in force over shared ones, equal or not, or differ from the code defaults where nothing is shared.
// A missing, bad or out-of-order value never means no brake.
export function brakeLines(raw, shared) {
  const base = shared ?? BRAKE_DEFAULT_LINES
  const lines = raw && typeof raw === 'object' ? parseLines(raw.levels) : null
  return lines ? { lines, custom: !!shared || lines.some((n, i) => n !== base[i]) } : { lines: base.slice(), custom: false }
}
// Where the lines in force come from, as the read-out and the pane head them.
export const brakeSource = (custom, shared) => (custom ? 'saved with /brake' : shared ? 'shared setting' : 'default')
export const brakeRows = lines => BRAKE_LEVELS.map((r, i) => ({ ...r, at: lines[i] }))
// Under the lowest row nothing is refused, so a call is not examined at all.
export const brakeLowest = rows => rows[0].at
// The row that sends the wind-down prompt.
export const brakeWindDown = rows => rows.find(r => r.windDown).at

// The load brake's mode file, <config dir>/state/brake-mode.json (decision machine-load-brake, the modes). The mod starts no
// child process and adds no Python entry a session could call, so it cannot ask the Python homes and copies them: the modes
// (BRAKE_MODES) and the typed form (BRAKE_LINE) of hooks/override.py, and the reader (brake_mode) and the factor rows
// (_mode_limit) of hooks/guard_load_brake.py. A change there is made here too.
export const BRAKE_MODES = ['light', 'normal', 'turbo']
const BRAKE_LOAD = new RegExp(`^(${BRAKE_MODES.join('|')})(?:\\s+([1-9]\\d*)([mh]))?$`, 'i')
// `<mode> [<n>h|<n>m]` as { mode, ms, said }, else null. ms is 0 for no length; normal takes none, as the typed line.
export function parseLoad(text) {
  const m = BRAKE_LOAD.exec(String(text ?? '').trim())
  if (!m) return null
  const mode = m[1].toLowerCase()
  const ms = m[2] && mode !== 'normal' ? Number(m[2]) * (m[3].toLowerCase() === 'h' ? 3_600_000 : 60_000) : 0
  return { mode, ms, said: m[0].toLowerCase() }
}
// { mode, until } the reader takes from the file's text at `now`: a text, mode or end it cannot trust reads normal.
export function modeInForce(text, now) {
  const normal = { mode: 'normal', until: null }
  try {
    const { mode, until = null } = JSON.parse(text)
    if (!BRAKE_MODES.includes(mode)) return normal
    if (until === null) return { mode, until }
    const end = typeof until === 'string' ? Date.parse(until) : NaN
    return end > now ? { mode, until: end } : normal
  } catch { return normal }
}
// The Mac CPU rows of hooks/limits.json under `mode`, the only ones a mode moves: { busy, full } in load per CPU, or null when
// the text does not hold them.
export function cpuLimits(text, mode) {
  try {
    const rows = JSON.parse(text).rows
    const value = base => rows.find(r => r.id === `${base}-darwin` && r.platform === 'darwin')?.value
    const busy = value('load-per-cpu')
    const full = value('load-per-cpu-full')
    if (typeof busy !== 'number' || typeof full !== 'number') return null
    const factor = mode === 'normal' ? 1 : value(`load-per-cpu-${mode}-factor`) ?? 1
    const at = v => Number((v * factor).toFixed(2))
    return { busy: at(busy), full: at(full) }
  } catch { return null }
}
// The same limits as one sentence, '' when there are none.
export function cpuLines(text, mode) {
  const l = cpuLimits(text, mode)
  return l ? ` CPU lines on a Mac: busy at ${l.busy}, full at ${l.full} load per CPU.` : ''
}

export const shortTime = ms => new Date(ms).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false, timeZoneName: 'short' })

const READOUT_WIDTH = 60
const EFFECT_INDENT = '    '
// `text` broken at spaces into lines of `width` characters or fewer, each starting with `indent`.
function wrapLines(text, indent, width) {
  const out = []
  let line = ''
  for (const word of text.split(' ')) {
    if (line && indent.length + line.length + 1 + word.length > width) { out.push(indent + line); line = word } else line = line ? `${line} ${word}` : word
  }
  return [...out, indent + line]
}

// The read-out, in groups of lines of 60 characters or fewer, one blank line between groups: each window's last reading and
// reset time, the level in force at `now` and the next line; the five rows with their effects; how to change them.
export function brakeReadout(windows, now, lines, custom, shared) {
  const rows = brakeRows(lines)
  const table = [
    `Lines (${brakeSource(custom, shared)}):`,
    ...rows.flatMap(r => [`${r.at}% ${r.word}`, ...r.effects.flatMap(e => wrapLines(e, EFFECT_INDENT, READOUT_WIDTH))]),
  ]
  const set = ['Change the lines (five ascending numbers):', `/brake usage ${BRAKE_DEFAULT_LINES.join(' ')}`, '/brake usage <word> <n>', '<word> is one of the names above.', 'New lines reach every session at its next reading.']
  if (!windows.length) return ['Usage brake: no reading yet.', 'With no reading, the brake refuses no call.', '', ...table, '', ...set].join('\n')
  const { level } = brakeLevelAt(windows, now)
  const read = windows.flatMap((w, i) => {
    const ms = typeof w.resetsAt === 'string' ? Date.parse(w.resetsAt) : NaN
    return [
      ...(i ? [''] : []),
      `Usage brake: ${Number(w.percentUsed.toFixed(1))}% of the ${BRAKE_WINDOWS.get(w.kind)} limit`,
      ...(Number.isFinite(ms) ? [`Resets ${shortTime(ms)}`] : []),
      ...(hasReset(w, now) ? ['That window has reset, so it sets no level.'] : []),
    ]
  })
  const row = level === null ? undefined : rows.filter(r => level >= r.at).pop()
  const next = rows.find(r => level === null || level < r.at)
  return [
    ...read,
    row ? `In force: ${row.at}% ${row.word}${row === rows[0] ? '' : ' and every line under it'}` : `In force: nothing (under the ${rows[0].at}% line)`,
    next ? `Next: ${next.at}% ${next.word}` : 'Next: none, this is the last line.',
    '',
    ...table,
    '',
    ...set,
  ].join('\n')
}

export const BRAKE_KEEPS_LINE = 'A line keeps every line under it in force.'

// The pane's status lines for a level (null with no reading): "All is well." when no line is crossed, else the crossed lines,
// highest first. The top line shows all its effects, a line under it its first. The brake mode never enters it.
export function brakeSummary(level, lines) {
  if (typeof level !== 'number') return []
  const rows = brakeRows(lines)
  const on = rows.filter(r => level >= r.at).reverse()
  if (!on.length) return ['All is well.']
  const next = rows.find(r => level < r.at)
  return [
    `In force at ${Number(level.toFixed(1))}%`,
    ...on.flatMap((r, i) => (i ? [`${r.at}% ${r.word}: ${r.effects[0]}`] : [`${r.at}% ${r.word}`, ...r.effects])),
    ...(on.length > 1 ? [BRAKE_KEEPS_LINE] : []),
    next ? `Next: ${next.at}% ${next.word}.` : 'Next: none. This is the last line.',
  ]
}

// Whether the shell runs this line as more than one command. One pass over quotes and comments: outside quotes a
// ; | & ` $( or line break chains, and so does a redirect to a file (< or >), except a fd duplicate (>&2, 2>&1). Single
// quotes hide everything; double quotes hide all but $( and a backtick; a # that opens a word starts a comment, which
// hides the rest of its line, but its line break still chains. An unclosed quote is not a clean line.
export function chainsCommands(line) {
  const n = line.length
  for (let i = 0; i < n; i++) {
    const c = line[i]
    if (c === '\\') { i++; continue }
    if (c === "'") {
      i = line.indexOf("'", i + 1)
      if (i < 0) return true
    } else if (c === '"') {
      for (i++; i < n && line[i] !== '"'; i++) {
        if (line[i] === '\\') i++
        else if (line[i] === '`' || (line[i] === '$' && line[i + 1] === '(')) return true
      }
      if (i >= n) return true
    } else if (c === '#' && (i === 0 || /\s/.test(line[i - 1]))) {
      while (i < n && line[i] !== '\n' && line[i] !== '\r') i++
      if (i < n) return true
    } else if (c === '>' || c === '<') {
      if (line[i + 1] !== '&' || !/[\d-]/.test(line[i + 2] ?? '')) return true
      i += 2
    } else if (';|&`\n\r'.includes(c) || (c === '$' && line[i + 1] === '(')) return true
  }
  return false
}

export const hasReset = (w, now) => Date.parse(w.resetsAt) <= now
// { level, name } of the windows still running at `now`: the highest percent and that window's name. A window whose reset
// time has passed sets none, since its reading is from before the refill. level is null with none running.
export function brakeLevelAt(windows, now) {
  let top = null
  for (const w of windows) if (!hasReset(w, now) && (top === null || w.percentUsed > top.percentUsed)) top = w
  return top ? { level: top.percentUsed, name: BRAKE_WINDOWS.get(top.kind) } : { level: null, name: null }
}
// { level, windows } of the all-models windows: each kind's highest entry, and the highest percent among them. level is
// null with no reading.
export function brakeReading(rateLimits) {
  const best = new Map()
  for (const w of Array.isArray(rateLimits) ? rateLimits : []) {
    if (!(w && typeof w === 'object' && BRAKE_WINDOWS.has(w.kind) && typeof w.percentUsed === 'number' && Number.isFinite(w.percentUsed))) continue
    if (!best.has(w.kind) || w.percentUsed > best.get(w.kind).percentUsed) best.set(w.kind, { kind: w.kind, percentUsed: w.percentUsed, resetsAt: typeof w.resetsAt === 'string' ? w.resetsAt : null })
  }
  const windows = [...BRAKE_WINDOWS.keys()].filter(k => best.has(k)).map(k => best.get(k))
  return { level: windows.length ? Math.max(...windows.map(w => w.percentUsed)) : null, windows }
}

// A saved reading (store key usage:<id>, { at, windows }), or null when the value holds none.
export function readSaved(raw) {
  if (!raw || typeof raw !== 'object') return null
  const at = num(raw.at, 0, 8.64e15)
  const { windows } = brakeReading(raw.windows)
  return at !== null && windows.length ? { at, windows } : null
}
// The newest reading of the account of `mine`: `mine`, or a newer one of `others` whose seven-day window resets at the same
// time. That reset time is all that names an account here, so a reading without one matches nothing.
export function accountReading(mine, others) {
  const reset = r => r.windows.find(w => w.kind === 'seven_day')?.resetsAt
  const own = reset(mine)
  return others.reduce((best, o) => (own && o.at > best.at && reset(o) === own ? o : best), mine)
}

const openingLine = text => (typeof text === 'string' ? text.split(/\r?\n/).find(l => l.trim()) ?? '' : '').trim()

// This session's own handoff file, the one file the saving step leaves open: <anything>/handoffs/<session id>.md.
function isOwnHandoff(tool, input, sessionId) {
  const p = input && typeof input === 'object' ? input.file_path : null
  if (!BRAKE_HANDOFF_TOOLS.has(tool) || !isId(sessionId) || typeof p !== 'string') return false
  const path = p.replace(/\\/g, '/')
  return !path.split('/').includes('..') && path.endsWith('/handoffs/' + sessionId + '.md')
}

// { reason, matched } when the brake refuses this call at this level, else null. The reason comes from the highest row that
// stops the call, so it never names a number the table does not hold.
export function brakeRefusal(level, tool, input, sessionId, agentId, table = BRAKE_LEVELS, name = null) {
  if (typeof level !== 'number' || level < brakeLowest(table)) return null
  const call = { tool, input, sessionId, agentId }
  const row = table.filter(r => level >= r.at).reverse().find(r => r.refuses(call))
  if (!row) return null
  const pct = Number(level.toFixed(1))
  return { matched: `${pct}% ${clean(tool, 40)}`, reason: `Usage brake (rule ${BRAKE_RULE}): usage is at ${pct}%${name ? ` of the ${name} limit` : ''}, over the ${row.at}% line. ${row.text}` }
}

// Python for the hooks folder: the one handed in, else the config folder's own (CLAUDE_CONFIG_DIR, else ~/.claude).
// The mod has no platform call, so python finds the folder where the mod cannot.
const HOOKS_PATH_PY = [
  'import os, sys',
  'sys.path.append(sys.argv[1] or os.path.join(os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude"), "hooks"))',
]

// Python that asks hooks/override.py whether the owner's override lifts a usage-brake refusal, and writes the guard.log line
// in the same start. argv: hooks folder, session id, agent id ("" for the main loop), tool, matched, rule. Prints
// the decision on line one (the LIFTED word, or None) and, when nothing lifts, the line that offers the override.
export const BRAKE_PY = [
  ...HOOKS_PATH_PY,
  'import guard_core as g, override',
  'sid, agent, tool, matched, rule = sys.argv[2:7]',
  'g.set_log_session(sid)',
  'g.set_override_context(sid, agent or None)',
  'lifted = override.take(sid, agent or None, override.now(), rule)',
  'g.record(tool, lifted if lifted else "deny", rule, matched)',
  'ok = lifted in override.LIFTS',
  'print(lifted if ok else None)',
  'if not ok: print(override.offer(rule, None, agent or None))',
].join('\n')

// Python for one session start on this computer. argv: hooks folder, session id, agent id ("" for the main loop), tool,
// the start's prompt, its cwd, its repository and the caller's folder.
// First it asks hooks/guard_load_brake.py whether the machine is Full (rule load-brake, decision machine-load-brake):
// load_hit judges it as a start_session call, which refuses at Full only. When Full it prints and flushes `full` and the
// reason before anything that can fail, then the LIFTED word, or the override offer.
// Then, unless the brake refuses, hooks/guard_lane_start.py judges the prompt (decision lane-brief-from-step) and prints
// `deny` or `note` and their line. A load read that fails leaves that check to run.
export const START_LOAD_PY = [
  ...HOOKS_PATH_PY,
  'sid, agent, tool, prompt, cwd, repository, caller = sys.argv[2:9]',
  'full = False',
  'try:',
  '    import guard_core as g, guard_load_brake as b, override',
  '    reason, matched = b.load_hit(b.SESSION_TOOL, {})',
  '    if reason:',
  '        full = True',
  '        print("full\\nLoad brake (rule %s): %s" % (b.LOAD_BRAKE_RULE, reason), flush=True)',
  '        g.set_log_session(sid)',
  '        g.set_override_context(sid, agent or None)',
  '        lifted = override.take(sid, agent or None, override.now(), b.LOAD_BRAKE_RULE)',
  '        ok = lifted in override.LIFTS',
  '        g.record(tool, lifted if ok else "deny", b.LOAD_BRAKE_RULE, matched)',
  '        print(override.LIFTED if ok else override.offer(b.LOAD_BRAKE_RULE, None, agent or None), flush=True)', // one word for every lift
  '        if not ok: sys.exit(0)',
  'except Exception as error:',
  '    if full: raise',
  '    print("note\\nload brake not read: %s" % " ".join(str(error).split()), flush=True)',
  'if prompt:',
  '    import guard_lane_start',
  '    guard_lane_start.desktop_start_check(sid, agent, tool, prompt, cwd, repository, caller)',
].join('\n')

// Python that asks hooks/guard_agent_tools.py about an agent's MCP call (rule agent-mcp-kind). It prints the guard's
// deny object, or nothing for a call that passes. argv: hooks folder, session id, agent id, tool, input JSON.
export const AGENT_MCP_PY = [
  ...HOOKS_PATH_PY,
  'import guard_agent_tools',
  'guard_agent_tools.mod_ask(*sys.argv[2:6])',
].join('\n')

// The refusal when that judgment cannot run: an agent's call never passes unjudged.
export const AGENT_MCP_NOT_RUN = "The check of an agent's MCP call did not run, so the call is refused (rule agent-mcp-kind). Try the call again. If it is refused again, put the exact call in your report, and the session that spawned you makes it."

// The input fields the judgment reads: a simulator action, a terminal folder, and the tool names of a browser batch.
export const agentMcpInput = e => JSON.stringify({
  cwd: typeof e.cwd === 'string' ? e.cwd : undefined,
  action: typeof e.action === 'string' ? e.action : undefined,
  actions: Array.isArray(e.actions) ? e.actions.map(item => ({ name: item && item.name })) : undefined,
})

// What `safeStop` returns once the prompt is queued. The wind-down reads it to know the prompt went.
export const SAFE_STOP_SENT = 'Safe stop sent.'

// How each prompt the mod sends opens.
const SAFE_STOP_LEAD = 'Safe stop. Finish or park the step you are on.'
const RESUME_LEAD = 'Resume. The person pressed Resume on /board.'

// /safe-stop. The text goes to the session as a prompt. The handoff hook's own prompt file holds
// the rules for the file itself. No handoff writer lives in this mod.
export const safeStopMessage = (prompt, handoff) =>
  `${SAFE_STOP_LEAD} Start no new work and no new agent. Then follow ${prompt} and write your handoff at ${handoff}: the whole file, replacing any old one, never append. When done, reply with one blockquote that holds bold Done, Deviations, Input Needed and Next, with the branch, the uncommitted files, the unpushed commits and the running agents`

// What a session sends itself after a Resume press on /board.
export const resumeMessage = handoff =>
  `${RESUME_LEAD} Read your handoff at ${handoff} and go on from its next steps.`

export function safeStopPlan(text, missing) {
  const steps = ["/safe-stop would: (1) ask the installed handoff hook (hooks/precompact_handoff.py) for this session's handoff and prompt paths; (2) send this session one prompt."]
  if (text) steps.push('Prompt: ' + text)
  if (missing.length) steps.push('Missing: ' + missing.join('; ') + '. Nothing was sent.')
  else steps.push('Plan only: nothing was sent.')
  return steps.join('\n')
}

// ---- /intercom: one typed message to every local session (route A: the shared store). Each session's own beat
// reads it and prompts itself, as Resume does; no session is sent anything from here.
const DAY_MS = 86_400_000
const ROW_MAX = 60
export const clockText = (ms, offsetMin) => {
  const d = new Date(ms + offsetMin * 60_000)
  return String(d.getUTCHours()).padStart(2, '0') + ':' + String(d.getUTCMinutes()).padStart(2, '0')
}
const dayNumber = (ms, offsetMin) => Math.floor((ms + offsetMin * 60_000) / DAY_MS)

// Only the leading words are read, so a time word later in the text stays text. "at 7" with no am, pm or minutes is
// refused: it could mean 07:00 or 19:00.
const INTERCOM_AT = /^at\s+(\d{1,2})(?::(\d{2}))?(?:\s*([ap]m))?(?=\s|$)/i
const INTERCOM_IN = /^in\s+(\d{1,4})\s*(minutes?|mins?|m|hours?|hrs?|h)(?=\s|$)/i
// `why` is the rows a refusal shows after its Nothing was saved. row.
const INTERCOM_BAD_TIME = ['Time not understood.', '', 'Use one of:', '/intercom at 7am <text>', '/intercom at 19:30 <text>', '/intercom in 30m <text>']
// The filter words, one per row, for a refusal.
const FILTER_ROWS = ['working', 'waiting', 'repo:<name>', 'active:<N>m or active:<N>h', 'skip:<4 hex digits>']
const FILTER_USE = ['Use these, joined by commas:', ...FILTER_ROWS, '', 'Example:', '/intercom to repo:a,waiting <text>', '', 'A message cannot start with the word to.']
const filterBad = (word, head = 'Filter word not understood: ' + (clean(word, 30) || '(empty)')) => ({ ok: false, why: [head, '', ...FILTER_USE] })
// A filtered message reaches only the sessions that matched when it was written.
export const LATER_FILTERED = 'Sessions that open later do not get it.'
const ACTIVE_USE = 'Use active:<N>m or active:<N>h, N above 0.'

// The typed filter token as terms: repos and skips are lists, states and windows are lists of words and milliseconds.
// Same kind joins with or (repos, states, windows); different kinds join with and; every skip drops its session.
export function parseFilter(token) {
  const f = { ok: true, repos: [], states: [], windows: [], skips: [] }
  const t = String(token ?? '')
  if (!t) return filterBad('', 'Add a filter after to.')
  for (const w of t.split(',')) {
    let m
    if (/^(working|waiting)$/i.test(w)) f.states.push(w.toLowerCase())
    else if ((m = /^repo:(.+)$/i.exec(w))) f.repos.push(m[1])
    else if (/^active:/i.test(w)) {
      m = /^active:(\d{1,4})([mh])$/i.exec(w)
      if (!m || Number(m[1]) < 1) return { ok: false, why: ['Filter word not understood: ' + clean(w, 30), ACTIVE_USE] }
      f.windows.push({ n: Number(m[1]), unit: m[2].toLowerCase(), ms: Number(m[1]) * (m[2].toLowerCase() === 'h' ? 3_600_000 : 60_000) })
    } else if ((m = /^skip:([0-9a-f]{4})$/i.exec(w))) f.skips.push(m[1].toLowerCase())
    else return filterBad(w)
  }
  return f
}

// The filter as one row per kind, for the preview and the zero-match refusal. sessions: every open session, so a skip names
// the repo of each session it drops.
export function filterRows(f, sessions) {
  const rows = []
  if (f.repos.length) rows.push('Repo: ' + f.repos.map(r => clean(r, 40)).join(' or '))
  if (f.states.length) rows.push('State: ' + f.states.join(' or '))
  if (f.windows.length) rows.push('Active within: ' + f.windows.map(w => w.n + w.unit).join(' or '))
  if (f.skips.length) {
    rows.push('Skip: ' + f.skips.map(k => {
      const hit = sessions.filter(x => x.id.slice(0, 4).toLowerCase() === k)
      return hit.length ? `${k} (${clean(hit[0].repo, 20)})` : k
    }).join(', '))
  }
  return rows
}

// The counts under a filtered list. `dropped` open sessions did not match; `noAct` of them have no activity time.
// `missing`: skip ids that no open session has. A 0 count says nothing, so it gets no row.
export function matchCounts(dropped, noAct, missing = []) {
  return [
    ...(dropped ? [`${dropped} open session${dropped === 1 ? ' does' : 's do'} not match.`] : []),
    ...(noAct ? [`${noAct} of them ${noAct === 1 ? 'has' : 'have'} no activity time.`] : []),
    ...missing.map(k => `No open session has the id ${k}.`),
  ]
}

// A skip id that two open sessions share cannot say which to skip: the rows that refuse it, or [] when none is shared.
export function skipClash(f, sessions, now) {
  const rows = []
  for (const k of f.skips) {
    const hit = sessions.filter(x => x.id.slice(0, 4).toLowerCase() === k)
    if (hit.length > 1) rows.push(`More than one session has the id ${k}:`, ...groupRows(hit, now, '  ', (i, x) => sessionRow(i, x, now)), 'Pick by repo with repo:<name> instead.')
  }
  return rows
}

// sessions: [{ id, repo, branch, state, act }]. A session with no act time never matches an active: word, and is counted
// (among those that pass the other words) so the preview can say so. `missing` is the skip ids no session has.
export function intercomMatch(f, sessions, now) {
  const kept = []
  let noAct = 0
  for (const s of sessions) {
    if (f.skips.includes(s.id.slice(0, 4).toLowerCase())) continue
    if (f.repos.length && !f.repos.some(r => r.toLowerCase() === s.repo.toLowerCase())) continue
    if (f.states.length && !f.states.includes(s.state)) continue
    if (f.windows.length) {
      if (typeof s.act !== 'number') { noAct++; continue }
      if (!f.windows.some(w => now - s.act <= w.ms)) continue
    }
    kept.push(s)
  }
  const missing = f.skips.filter(k => !sessions.some(s => s.id.slice(0, 4).toLowerCase() === k))
  return { kept, dropped: sessions.length - kept.length, noAct, missing }
}

export function parseIntercom(args, now, offsetMin) {
  let rest = String(args ?? '').trim()
  let due = now
  if (/^at\s+\d/i.test(rest)) {
    const m = INTERCOM_AT.exec(rest)
    if (!m) return { ok: false, why: INTERCOM_BAD_TIME }
    const minutes = m[2] === undefined ? 0 : Number(m[2])
    const ap = m[3] && m[3].toLowerCase()
    let hour = Number(m[1])
    const valid = minutes <= 59 && (ap ? hour >= 1 && hour <= 12 : hour <= 23 && m[2] !== undefined)
    if (!valid) return { ok: false, why: INTERCOM_BAD_TIME }
    if (ap) hour = (hour % 12) + (ap === 'pm' ? 12 : 0)
    const localMidnight = dayNumber(now, offsetMin) * DAY_MS
    due = localMidnight + (hour * 60 + minutes) * 60_000 - offsetMin * 60_000
    if (due < now) due += DAY_MS
    rest = rest.slice(m[0].length).trim()
  } else if (/^in\s+\d/i.test(rest)) {
    const m = INTERCOM_IN.exec(rest)
    if (!m) return { ok: false, why: INTERCOM_BAD_TIME }
    due = now + Number(m[1]) * (m[2][0].toLowerCase() === 'h' ? 3_600_000 : 60_000)
    rest = rest.slice(m[0].length).trim()
  }
  let filter = ''
  const to = /^to(?=\s|$)/i.exec(rest)
  if (to) {
    rest = rest.slice(to[0].length).trim()
    filter = /^\S*/.exec(rest)[0]
    // A comma at the end of the token, or one starting the text, is a space typed inside the filter.
    if (filter.endsWith(',') || rest.slice(filter.length).trimStart().startsWith(',')) return { ok: false, why: ['Write the filter with no spaces.', '', 'Example:', '/intercom to repo:a,waiting <text>'] }
    const f = parseFilter(filter)
    if (!f.ok) return f
    rest = rest.slice(filter.length).trim()
  }
  let action = 'message'
  const wind = /^wind\s+down(?=\s|$)/i.exec(rest)
  if (wind) { action = 'wind down'; rest = rest.slice(wind[0].length).trim() }
  if (!rest) return { ok: false, why: ['Add the words to send.', '/intercom <text>'] }
  // The message is submitted as the person's own words, and the host rejects such a prompt when it starts with "/".
  if (rest.startsWith('/')) return { ok: false, why: ['A message cannot start with "/".', 'Sessions reject a prompt that starts with it.'] }
  return { ok: true, due, action, text: rest, filter }
}

// The day of a time against another day, in whole local days: '' for the same day.
const dayWord = n => (n === 0 ? '' : n === 1 ? 'tomorrow' : n === -1 ? 'yesterday' : n > 0 ? `in ${n} days` : `${-n} days ago`)

// 'now', or the clock time with its day: "07:00 tomorrow". `from` is the time the day is counted from.
export const intercomDue = (due, from, offsetMin) =>
  due <= from ? 'now' : `${clockText(due, offsetMin)} ${dayWord(dayNumber(due, offsetMin) - dayNumber(from, offsetMin)) || 'today'}`

// The row that says how often an open session looks for a message.
export const INTERCOM_CHECK_ROW = `Each open session checks every ${HEARTBEAT_MS / 1000} s.`

// 'queued' and 'refused' are the receiving mod's own word on its submit. An ack still at 'sending' means the mod claimed the
// message and the submit may have run, but its result was not saved. No ack after the due time is not taken yet for one beat,
// counted from the later of the saved and due time, and not reached after that.
// The mod cannot see whether the session acted, so no state here says so.
export function intercomState(msg, ack, now) {
  if (ack && (ack.state === 'queued' || ack.state === 'refused')) return ack.state
  if (ack && ack.state === 'sending') return 'may be queued'
  if (now < msg.due) return 'not due yet'
  return now - Math.max(msg.at, msg.due) <= HEARTBEAT_MS ? 'not taken yet' : 'not reached'
}

// The pane's mark for each state, worst first: a shape of its own and a ThemeKey, so colour is never the only sign. Queued is
// not success: the mod cannot see that the prompt started a turn.
export const INTERCOM_STATES = [
  { state: 'refused', glyph: '×', color: 'error' },
  { state: 'not reached', glyph: '○', color: 'warning' },
  { state: 'may be queued', glyph: '◐', color: 'warning' },
  { state: 'queued', glyph: '●', color: 'suggestion' },
  { state: 'not taken yet', glyph: '◔', color: 'subtle' },
  { state: 'not due yet', glyph: '◌', color: 'subtle' },
]

// Read back from the store: another writer on the machine may have put anything there.
export function readIntercom(raw) {
  if (!raw || typeof raw !== 'object' || (raw.v !== 1 && raw.v !== 2)) return null
  const at = num(raw.at, 0, 8.64e15)
  const due = num(raw.due, 0, 8.64e15)
  if (at === null || due === null || typeof raw.text !== 'string' || !raw.text || typeof raw.from !== 'string') return null
  if (!Array.isArray(raw.recipients)) return null
  return {
    from: raw.from,
    fromName: clean(raw.fromName, 40),
    at,
    due,
    action: raw.action === 'wind down' ? 'wind down' : 'message',
    text: raw.text,
    recipients: raw.recipients.filter(r => typeof r === 'string').slice(0, MAX_KEYS),
    filter: typeof raw.filter === 'string' ? raw.filter : '',
  }
}

export function readIntercomDraft(raw) {
  if (!raw || typeof raw !== 'object' || (raw.v !== 1 && raw.v !== 2)) return null
  const at = num(raw.at, 0, 8.64e15)
  const due = num(raw.due, 0, 8.64e15)
  if (at === null || due === null || typeof raw.text !== 'string' || !raw.text) return null
  return { at, due, action: raw.action === 'wind down' ? 'wind down' : 'message', text: raw.text, filter: typeof raw.filter === 'string' ? raw.filter : '' }
}

// Greedy wrap: each row is `width` characters or fewer with its indent. A word longer than a row is cut.
function wrapRows(text, width, indent = '') {
  const room = width - Array.from(indent).length
  const out = []
  for (const line of String(text).split('\n')) {
    const words = line.split(/\s+/).filter(Boolean)
    if (!words.length) { out.push(''); continue }
    let row = ''
    const flush = () => { if (row) out.push(indent + row); row = '' }
    for (const word of words) {
      let chars = Array.from(word)
      if (chars.length > room) { flush(); while (chars.length > room) { out.push(indent + chars.slice(0, room).join('')); chars = chars.slice(room) } }
      const piece = chars.join('')
      if (row && Array.from(row).length + 1 + chars.length > room) flush()
      row = row ? row + ' ' + piece : piece
    }
    flush()
  }
  return out
}

// Every reply goes through here, so no row is over ROW_MAX whatever a name or an error holds.
export const intercomText = rows => rows.flatMap(r => (Array.from(r).length > ROW_MAX ? wrapRows(r, ROW_MAX) : [r])).join('\n')

// How long ago a session's last turn start or end was, in the first unit that fits. No time is unknown, never guessed.
export function activeText(act, now) {
  if (typeof act !== 'number') return 'active unknown'
  const min = Math.floor(Math.max(0, now - act) / 60_000)
  if (min < 1) return 'active now'
  if (min < 60) return `active ${min}m ago`
  if (min < 2880) return `active ${Math.floor(min / 60)}h ago`
  return `active ${Math.min(999, Math.floor(min / 1440))}d ago`
}

// One session row: short id, state, activity, then the branch. The branch goes last and takes what room is left, so the row
// never passes ROW_MAX and the state and activity always show. `msgState` is the list's message state, which takes the place of the
// session's own state in a column of 15, so the activity lines up down the list.
function sessionRow(indent, s, now, msgState) {
  const state = msgState === undefined ? (s.state === 'working' || s.state === 'waiting' ? s.state + ' ' : 'unknown ') : msgState.padEnd(15)
  const head = `${indent}${s.id.slice(0, 4)} ${state}${activeText(s.act, now)} `
  const room = Math.max(1, ROW_MAX - Array.from(head).length)
  const branch = Array.from(s.branch || '-')
  return head + (branch.length > room ? branch.slice(0, room - 1).join('') + '…' : branch.join(''))
}

// [repo, sessions] pairs: repos in name order, sessions within a repo most recent activity first.
export function byRepo(sessions) {
  const repos = new Map()
  for (const s of sessions) repos.set(s.repo, [...(repos.get(s.repo) ?? []), s])
  return [...repos.keys()].sort((a, b) => (a < b ? -1 : a > b ? 1 : 0))
    .map(name => [name, repos.get(name).sort((a, b) => (b.act ?? -1) - (a.act ?? -1) || (a.id < b.id ? -1 : 1))])
}

// A header row per repo with its count. rowOf(indent, s) is the row of one session.
function groupRows(sessions, now, indent, rowOf) {
  return byRepo(sessions).flatMap(([name, list]) => [`${indent}${clean(name, 40)} (${list.length})`, ...list.map(s => rowOf(indent + '  ', s))])
}

// A clock time, with its day when that is not the day of `now`.
export const intercomClock = (t, now, offsetMin) => {
  const day = dayWord(dayNumber(t, offsetMin) - dayNumber(now, offsetMin))
  return clockText(t, offsetMin) + (day ? ' ' + day : '')
}

// How many sessions took the message more than one beat past its due time. Any makes it late. A refused or unfinished
// submit is not a session that took it.
export const intercomLate = (msg, acks) => [...acks.values()].filter(a => a && a.state === 'queued' && typeof a.at === 'number' && a.at - msg.due > HEARTBEAT_MS).length

// The rows a filter that matches no open session refuses with.
export function intercomNoMatch(rows, dropped, noAct, stays, missing = []) {
  const counts = matchCounts(dropped, noAct, missing)
  return intercomText(['Nothing was saved.', 'No session matches.', '', ...rows, ...(counts.length ? ['', ...counts] : []), ...(stays ? ['', 'The draft stays.'] : [])])
}

// The preview of a draft: who gets it, when, and the exact words. who: { to: [{ id, repo, branch, state, act }] }; a
// filtered draft also has who.rows (filterRows), who.dropped, who.noAct and who.missing.
export function intercomPreview(draft, who, offsetMin) {
  const to = who.to ?? []
  const filtered = !!(who.rows && who.rows.length)
  const rows = ['Intercom draft. Nothing goes out until you confirm.', 'It reaches local sessions only.', '']
  if (filtered) rows.push(...who.rows, '')
  if (to.length) rows.push(filtered ? `${to.length} session${to.length === 1 ? ' matches' : 's match'}:` : `To ${to.length} session${to.length === 1 ? '' : 's'} open now:`, ...groupRows(to, draft.at, '  ', (i, s) => sessionRow(i, s, draft.at)))
  else rows.push('No other session is open now.')
  const counts = filtered ? matchCounts(who.dropped, who.noAct, who.missing) : []
  if (counts.length) rows.push('', ...counts)
  if (draft.due > draft.at) rows.push('', filtered ? LATER_FILTERED : to.length ? 'Sessions open at the due time will get it too.' : 'Sessions open at the due time will get it.')
  rows.push('', `Due ${intercomDue(draft.due, draft.at, offsetMin)}.`)
  if (draft.action === 'wind down') rows.push('Each session then runs a safe stop.')
  rows.push('', draft.due > draft.at ? 'Each session gets this prompt at the due time:' : 'Each session gets this prompt:', ...wrapRows(draft.text, ROW_MAX, '  '))
  rows.push('', 'To send it, type:', '/intercom confirm', '', 'To drop it, type:', '/intercom cancel')
  return intercomText(rows)
}

// The list: one block per message, its sessions grouped by repo. items: [{ msg, acks: Map(id -> ack) }]; infoOf(id) is the
// session's entry as { repo, branch, state, act }, or null when it has none left (it is listed under Closed, with no message state).
export function intercomList(items, infoOf, now, offsetMin) {
  const rows = ['Intercom reaches local sessions only.', INTERCOM_CHECK_ROW, 'Queued means the session took the prompt.', 'A closed or sleeping session checks again when it wakes.']
  if (!items.length) rows.push('', 'No messages yet. To write one, type:', '/intercom <text>')
  for (const { msg, acks } of items) {
    rows.push('', `From ${clean(msg.fromName, 55) || 'a session'}`)
    if (msg.action === 'wind down') rows.push('  Wind down.')
    const late = intercomLate(msg, acks)
    rows.push(`  Due ${intercomClock(msg.due, now, offsetMin)}${late ? ', late' : ''}.`, `  Says: ${clean(msg.text, 52)}`)
    if (!msg.recipients.length) rows.push('  No session was open when you wrote it.')
    else rows.push('  Sessions:')
    const open = []
    const closed = []
    for (const id of msg.recipients) { const i = infoOf(id); if (i) open.push({ ...i, id }); else closed.push(id) }
    rows.push(...groupRows(open, now, '    ', (i, s) => sessionRow(i, s, now, intercomState(msg, acks.get(s.id), now))))
    if (closed.length) rows.push(`    Closed (${closed.length})`, ...closed.map(id => `      ${id.slice(0, 4)}`))
    // Past the due time the row would promise nothing.
    if (msg.due > msg.at && (msg.filter || now < msg.due)) rows.push(msg.filter ? `  ${LATER_FILTERED}` : `  Sessions open at ${clockText(msg.due, offsetMin)} get it.`)
  }
  return intercomText(rows)
}

// One session's running record. The hooks feed it; entry() and detail() read it.
export function makeTracker() {
  let t
  const reset = () => {
    t = { inTurn: false, pending: new Set(), spawns: new Map(), recent: [], files: new Set(), ask: 0, deny: 0, turn: { tools: 0, edits: 0, asks: 0 }, receipt: null, git: { branch: '', dirty: null, unpushed: null, rt: null }, agents: [], ctx: null, repo: '', act: null }
  }
  reset()
  const live = () => t.agents.filter(a => LIVE.has(a.status))
  return {
    reset,
    isIdle: () => !t.inTurn,
    turnStart() { t.inTurn = true; t.pending.clear(); t.turn = { tools: 0, edits: 0, asks: 0 } },
    // The session's last activity: the host clock at a turn start, a turn end or a /clear. A failed clock read keeps the last one.
    touch(at) { if (typeof at === 'number') t.act = at },
    turnComplete({ durationMs, isAborted }) {
      t.inTurn = false
      t.pending.clear()
      t.receipt = { sec: Math.round((durationMs ?? 0) / 1000), ...t.turn, aborted: !!isAborted }
    },
    // verdict: what the rest of the chain decided: allow, ask or deny. A query has no id: skipped.
    toolCheck({ tool, input, id, verdict }) {
      if (!id) return
      const g = toolTarget(tool, input)
      t.recent.push({ t: g.t, f: g.f })
      t.recent = t.recent.slice(-MAX_RECENT)
      t.turn.tools++
      if (verdict === 'deny') { t.deny++; return }
      if (g.edit) { t.turn.edits++; if (g.path && t.files.size < MAX_FILES) t.files.add(g.path) }
      if (SPAWN_TOOLS.has(tool)) { const k = spawnType(input); t.spawns.set(k, (t.spawns.get(k) ?? 0) + 1) }
      if (verdict === 'ask') { t.ask++; t.turn.asks++; t.pending.add(id) }
    },
    toolCall(id) { return t.pending.delete(id) },
    // g: parseStatus() output read at time `at`; null: the read failed, so the counts are unknown.
    setGit(g, at) { t.git = g ? { ...g, rt: at ?? null } : { branch: t.git.branch, dirty: null, unpushed: null, rt: null } },
    setAgents(list) { t.agents = (list ?? []).map(a => ({ type: a.type, status: a.status })) },
    setCtx(p) { t.ctx = p },
    setRepo(r) { t.repo = r },
    entry(now) {
      return buildEntry({ repo: t.repo, branch: t.git.branch, working: t.inTurn, ask: t.pending.size > 0, dirty: t.git.dirty, unpushed: t.git.unpushed, agents: live().length, spawns: t.spawns, ctx: t.ctx, rt: t.git.rt, act: t.act, now })
    },
    detail(now) {
      return buildDetail({ now, recent: t.recent, files: t.files.size, agents: live(), spawns: t.spawns, perm: { ask: t.ask, deny: t.deny, wait: t.pending.size }, receipt: t.receipt })
    },
  }
}

// The Agent tool's description tells a session to do the work itself and not to start an agent when unsure.
// Both sentences are cut, each on its own, with the space that joins it to its neighbour.
export const AGENT_CUT_SENTENCES = [
  "Do the work yourself when it is a handful of tool calls or a lookup whose target you already know; don't delegate a check you could run inline.",
  "When in doubt, don't spawn.",
]
export const cutAgentSentences = description =>
  AGENT_CUT_SENTENCES.reduce((t, s) => t.replaceAll(' ' + s, '').replaceAll(s + ' ', '').replaceAll(s, ''), description)
