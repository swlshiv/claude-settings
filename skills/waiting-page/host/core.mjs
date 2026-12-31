/* The waiting-page Worker's core: route(request, env, deps) -> Response, deps = { fetch, now }.
   Web globals only (fetch, crypto.subtle, TextEncoder, atob/btoa, URL, Response), so a plain node test runs the same
   code the Worker runs. No `node:` import: that would need the nodejs_compat flag and test another runtime.

   Routes: POST /send writes one mail file through the GitHub Contents API, GET / serves the page (page.html of
   PAGE_URL, under a nonce policy), GET /form serves a bare send form, and GET
   /state and GET /status read the store (the view and status files, and the open mail). GET /status passes GitHub's body of
   the status file through unread, with its content-encoding and no ETag: the file is too large to read, hash and encode
   inside the CPU limit. GET /live?addr=[&list=&after=] sends one GraphQL query for the repo's open and merged pulls,
   step leases and step files' tree, and passes GitHub's body through unread, as GET /status does; with list=sessions it
   reads the session state refs of MAILBOX_REPO instead. GET /design?addr=&item=&design=
   reads one mockup of one item. GET /frame is the fixed
   page that shows a mockup full size. GET /mail?addr=&id= says whether one mail is open, taken or gone. POST /undo {addr, id} deletes
   one open mail the page wrote: its first line says it is from page/<label>, for any label. GET /repos lists the org's
   repos that have a page. POST, GET and DELETE /file?addr= keep a file of an ask in the mailbox repo: POST passes the
   body of GitHub's blob create on unread and replies the file's commit as its id; GET streams the file of that commit;
   DELETE removes its ref.

   One Worker serves every repo of the org: repo/swlshiv-<name> is swlshiv/<name> at branch roadmap, with no list entry.
   A repo has a page when its waiting/meta/page.json holds `hosted: true`: this repo has switched to the hosted page.
   An address takes sends when SEND_ONLY_ADDRS allows it, and its repo has switched or SEND_ONLY_ADDRS names the address
   itself; `*` names none. POST /send and POST /undo write only then, and GET /state says it in `takesSends`.

   env: DEVICE_KEY_HASHES (comma-joined `label:sha256hex`), READ_KEY_HASHES (the same form: keys that open GET /state,
   /status, /live, /mail, /design, /repos and /file and never write; unset or empty accepts none), ALLOWED_ADDRS (comma-joined addresses allowed beside the
   org's; the first is the page's default), STORE_REPOS (comma-joined `addr=owner/repo@branch`, for a repo outside the
   org or one that keeps its files elsewhere), SEND_ONLY_ADDRS (comma-joined: the addresses POST /send and POST /undo
   may write for, each with or without the page mark; `*` alone for every marked address; unset or empty for none), MAILBOX_REPO, APP_ID, INSTALLATION_ID and APP_PRIVATE_KEY (PKCS#8 PEM): the App that reads and
   writes mail. READ_APP_ID, READ_INSTALLATION_ID, READ_APP_PRIVATE_KEY: the read-only App for the store reads and the
   session state read; with
   none set, those use the mail App, and GET /repos is refused. deps: fetch, now, readView(addr), the view's
   text, and readStatus(addr), a 200 Response whose body nothing has read.

   The chat view reads all mail and sends to a session: GET /chat serves host/chat.html, GET /threads lists messages and
   POST /chat/send {to, id, body, kind, re} writes one mail. It has two key lists of its own: CHAT_KEY_HASHES reads
   (/threads) and CHAT_SEND_KEY_HASHES sends (/chat/send). No other route reads either. */
import { beforeTake, buildMessage, parseMessage, safe, safeId } from "./message.mjs";

const GITHUB = "https://api.github.com";
const MAX_BODY_BYTES = 64 * 1024;
// The largest file of an ask. GET / tells the page as hostConfig.fileMax.
const FILE_MAX = 32 * 1024 * 1024;
// The body that carries such a file: its base64, and room for the JSON around it.
const FILE_BODY_MAX = Math.ceil(FILE_MAX / 3) * 4 + 1024;
// A file's id is its commit, whose only path is `file`, held by its own ref outside the mail branch.
const FILE_REFS = "refs/page-files";
const FILE_ID = /^[0-9a-f]{40}$/;
const MAIL_BRANCH = "mail";
const ORG = "swlshiv";
const RECORD_BRANCH = "roadmap";
// repo/swlshiv-<name>, with a name GitHub could give a repo. `.` and `..` would climb in a URL path.
const ORG_ADDR = new RegExp(`^repo/${ORG}-(?!\\.\\.?$)([A-Za-z0-9_.-]+)$`);
// The page mark of every repo of the org, a hundred repos to a call.
const REPOS_QUERY = `query($cursor:String){
  organization(login:"${ORG}"){ repositories(first:100,after:$cursor){
    pageInfo { hasNextPage endCursor }
    nodes { name object(expression:"${RECORD_BRANCH}:waiting/meta/page.json"){ ... on Blob { text isTruncated } } }
  } }
}`;
// The page GET / serves. `stable` moves only on a green main, so a page edit goes live with no deploy.
// GET / takes no key, so it reads the public raw host with no token: a stranger's loads cannot spend the App's API quota.
const PAGE_URL = "https://raw.githubusercontent.com/swlshiv/claude-settings/stable/skills/waiting-page/page.html";
const CHAT_URL = "https://raw.githubusercontent.com/swlshiv/claude-settings/stable/skills/waiting-page/host/chat.html";
/* The base style the artifact host puts around page.html, so the served page lays out as it does there: the safe-area
   padding above all. A copy of the style in tests/host-wrapper.txt, which the Worker cannot import. */
const HOST_STYLE = ":root{color-scheme:light;box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}html{scroll-padding-top:env(safe-area-inset-top,0px)}body{margin:0;padding:0;font:14px -apple-system,BlinkMacSystemFont,sans-serif;background:#fff;color:#000}img{max-width:100%}[hidden]:not([hidden=until-found i]){display:none!important}";
// The mail kinds a device key may write. buildMessage takes any path-safe kind, so the limit is here.
const SEND_KINDS = ["answer", "ask", "read", "undo"];
// The mail kinds the chat view's send key may write.
const CHAT_SEND_KINDS = ["request", "reply"];
// The collections a read mark may name, and those an undo may name.
const MARK_COLLS = ["items", "asks"];
const UNDO_COLLS = ["answers", "asks"];
// One store doc id. A copy of store_write.py DOC_ID, the home: the Worker cannot import Python.
const DOC_ID = /^[A-Za-z0-9][A-Za-z0-9_.-]*$/;
const TOKEN_MARGIN_MS = 60e3;
const JWT_BACKDATE_S = 60; // GitHub advises an iat in the past, for clock drift
const JWT_LIFETIME_S = 600; // GitHub's cap on a JWT's life is 10 minutes
const pkcs1Fix = (secret) => `the App key is PKCS#1 (BEGIN RSA PRIVATE KEY), which WebCrypto cannot import: convert it with \`openssl pkcs8 -topk8 -nocrypt -in <downloaded.pem> -out <pkcs8.pem>\` and put the PKCS#8 file in the ${secret} secret`;

/* Installation tokens by app and installation, so a send inside a token's hour makes no token request. It lives as long
   as the Worker's isolate; a cold isolate asks again. */
const tokenCache = new Map();

const enc = new TextEncoder();

function base64(bytes) {
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
const base64url = (bytes) => base64(bytes).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const jsonPart = (value) => base64url(enc.encode(JSON.stringify(value)));

async function sha256hex(text) {
  const digest = new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(text)));
  return [...digest].map((b) => b.toString(16).padStart(2, "0")).join("");
}

/* The label of the device whose key matches in `hashes`, or null. Every entry is compared, so the time does not say
   which one hit. */
async function deviceOf(key, hashes) {
  const got = await sha256hex(key);
  let label = null;
  for (const entry of (hashes || "").split(",")) {
    const at = entry.indexOf(":");
    if (at < 1) continue;
    const want = entry.slice(at + 1).trim();
    let diff = want.length ^ got.length;
    for (let i = 0; i < got.length; i++) diff |= got.charCodeAt(i) ^ (want.charCodeAt(i) || 0);
    if (diff === 0) label = entry.slice(0, at).trim();
  }
  return label;
}

class ConfigError extends Error {}
/* A PUT or DELETE whose reply never came: the branch may have changed. */
class WriteUncertain extends Error {}

/* An App is {id, install, key, secret}: `secret` is the env name of its key, for the error that names it. */
const mailApp = (env) => ({ id: env.APP_ID, install: env.INSTALLATION_ID, key: env.APP_PRIVATE_KEY, secret: "APP_PRIVATE_KEY" });

/* The App the store reads use. A read App set in part is an error, never a quiet fall back to the mail App, as is one
   not set at all where the caller needs it. */
function readApp(env, needed = false) {
  const names = ["READ_APP_ID", "READ_INSTALLATION_ID", "READ_APP_PRIVATE_KEY"];
  const unset = names.filter((name) => !env[name]);
  if (unset.length === names.length && !needed) return mailApp(env);
  if (unset.length) throw new ConfigError(`the read App is ${unset.length === names.length ? "not set" : "set in part"}: ${unset.join(", ")} missing`);
  return { id: env.READ_APP_ID, install: env.READ_INSTALLATION_ID, key: env.READ_APP_PRIVATE_KEY, secret: "READ_APP_PRIVATE_KEY" };
}

async function importAppKey({ key: pem, secret }) {
  if (typeof pem !== "string" || !pem.includes("-----BEGIN")) throw new ConfigError(`${secret} is not a PEM key`);
  if (pem.includes("BEGIN RSA PRIVATE KEY")) throw new ConfigError(pkcs1Fix(secret));
  const body = /-----BEGIN PRIVATE KEY-----([\s\S]*?)-----END PRIVATE KEY-----/.exec(pem);
  if (!body) throw new ConfigError(`${secret} is not a PKCS#8 PEM key (BEGIN PRIVATE KEY)`);
  try {
    const der = Uint8Array.from(atob(body[1].replace(/\s/g, "")), (c) => c.charCodeAt(0));
    return await crypto.subtle.importKey("pkcs8", der, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["sign"]);
  } catch {
    throw new ConfigError(`${secret} could not be imported as a PKCS#8 RSA key`);
  }
}

async function appJwt(app, nowMs) {
  const key = await importAppKey(app);
  const iat = Math.floor(nowMs / 1000) - JWT_BACKDATE_S;
  const head = `${jsonPart({ alg: "RS256", typ: "JWT" })}.${jsonPart({ iat, exp: iat + JWT_LIFETIME_S, iss: String(app.id) })}`;
  const sig = new Uint8Array(await crypto.subtle.sign("RSASSA-PKCS1-v1_5", key, enc.encode(head)));
  return `${head}.${base64url(sig)}`;
}

const ghHeaders = (auth) => ({
  authorization: `Bearer ${auth}`,
  accept: "application/vnd.github+json",
  "x-github-api-version": "2022-11-28",
  "user-agent": "page-host", // GitHub refuses a request with none
});

async function installationToken(app, deps) {
  const id = `${app.id}:${app.install}`;
  const hit = tokenCache.get(id);
  if (hit && hit.expires - deps.now() > TOKEN_MARGIN_MS) return hit.token;
  const jwt = await appJwt(app, deps.now());
  const res = await deps.fetch(`${GITHUB}/app/installations/${app.install}/access_tokens`, {
    method: "POST",
    headers: ghHeaders(jwt),
  });
  if (res.status !== 201) throw new Error(`token request ${res.status}`);
  const { token, expires_at: expiresAt } = await res.json();
  const expires = Date.parse(expiresAt);
  if (!token || Number.isNaN(expires)) throw new Error("token reply unreadable");
  tokenCache.set(id, { token, expires });
  return token;
}

// GitHub refused the token, so the next request asks for a fresh one.
function dropRefusedToken(app, status) {
  if (status === 401) tokenCache.delete(`${app.id}:${app.install}`);
}

// An ISO time with a zone, as toISOString writes it.
const isTime = (v) => typeof v === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?(Z|[+-]\d\d:\d\d)$/.test(v) && !Number.isNaN(Date.parse(v));

/* A read mark's body: JSON {coll, id, dismissed, at}. dismissed null means unread. */
function isMark(text) {
  let mark;
  try {
    mark = JSON.parse(text);
  } catch {
    return false;
  }
  const { coll, id, dismissed, at } = mark || {};
  return MARK_COLLS.includes(coll) && safeId(id) && (dismissed === null || isTime(dismissed)) && isTime(at);
}

/* An undo's body: JSON {coll, id, of, prior, at, act?}. The shape rules are a port of store_write.py `undo_body`, the
   home, plus the id (`capture`, DOC_ID). The time check is isTime, not Python's: it wants a zone and an `at`, and takes
   a day such as 30 February, which capture refuses. Capture's private-data scan is not ported. */
function isUndo(text) {
  let undo;
  try {
    undo = JSON.parse(text);
  } catch {
    return false;
  }
  const { coll, id, of, prior, at, act = null } = undo || {};
  if (!UNDO_COLLS.includes(coll) || typeof id !== "string" || !DOC_ID.test(id) || !isTime(at)) return false;
  // A missing `prior` is refused, a null one is not.
  if (prior === undefined || ![null, "withdraw", "unwithdraw"].includes(act)) return false;
  if (coll === "asks") {
    if (act !== null || prior !== null) return false;
  } else if (prior !== null) {
    const messages = Array.isArray(prior.messages) ? prior.messages : [];
    if (![prior, ...messages].some((node) => isTime(node?.at))) return false;
  }
  return act === "unwithdraw" ? prior !== null : isTime(of);
}

function reply(body, status) {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
}

/* One PUT of the message file onto the mail branch. A 409 means the branch moved under the write: re-read the branch
   tip, then PUT once more. A second 409 is the caller's 503. A PUT that throws may have committed before its reply was
   lost, so it surfaces as WriteUncertain; a failed token or re-read call wrote nothing and does not. */
async function putMessage(env, deps, token, path, text, id) {
  const url = `${GITHUB}/repos/${env.MAILBOX_REPO}/contents/${path}`;
  const put = async () => {
    try {
      return await deps.fetch(url, {
        method: "PUT",
        headers: { ...ghHeaders(token), "content-type": "application/json" },
        body: JSON.stringify({ message: `page send ${id}`, content: base64(enc.encode(text)), branch: MAIL_BRANCH }),
      });
    } catch {
      throw new WriteUncertain();
    }
  };
  let res = await put();
  if (res.status === 409) {
    await deps.fetch(`${GITHUB}/repos/${env.MAILBOX_REPO}/git/ref/heads/${MAIL_BRANCH}`, { headers: ghHeaders(token) });
    res = await put();
  }
  return res;
}

const uncertainText = (id) => `send ${id} may have gone through; send the same id again to find out`;

/* One file on the mail branch: {status, text, sha}, text and sha only on a 200. A thrown fetch or a 200 with no
   readable content rejects. */
async function readMailFile(env, deps, token, path) {
  const res = await deps.fetch(`${GITHUB}/repos/${env.MAILBOX_REPO}/contents/${path}?ref=${MAIL_BRANCH}`, { headers: ghHeaders(token), cache: "no-store", redirect: "manual" });
  if (res.status !== 200) return { status: res.status };
  const file = await res.json();
  if (file.encoding !== "base64" || typeof file.content !== "string") throw new Error("file reply unreadable");
  const bytes = Uint8Array.from(atob(file.content.replace(/\s/g, "")), (c) => c.charCodeAt(0));
  return { status: 200, text: new TextDecoder().decode(bytes), sha: file.sha };
}

/* True only when the file on the mail branch decodes to exactly `text`. A missing file, other text, or a failed or
   thrown read all give false, so the caller never calls the send done on a guess. */
async function storedTextIs(env, deps, token, path, text) {
  try {
    return (await readMailFile(env, deps, token, path)).text === text;
  } catch {
    return false;
  }
}

/* The label of the device whose key rides in `Authorization: Bearer <key>`, or null. */
async function authorize(request, hashes) {
  const bearer = /^Bearer (.+)$/.exec(request.headers.get("authorization") || "");
  return bearer ? deviceOf(bearer[1], hashes) : null;
}

/* The label for a key that may read: a device key, or one of the read-only list. No write route asks this. */
async function authorizeRead(request, env) {
  return (await authorize(request, env.DEVICE_KEY_HASHES)) || authorize(request, env.READ_KEY_HASHES);
}

const listOf = (text) => (text || "").split(",").map((part) => part.trim());

/* A repo of the org, one of ALLOWED_ADDRS, or one STORE_REPOS maps. The lists are config, so safe() is checked as well:
   a listed address with `..` must not reach a path. */
function addrAllowed(addr, env) {
  if (!safe(addr)) return false;
  return ORG_ADDR.test(addr) || listOf(env.ALLOWED_ADDRS).includes(addr) || listOf(env.STORE_REPOS).some((e) => e.startsWith(`${addr}=`));
}

// Whether SEND_ONLY_ADDRS allows writes for an address. A lost or emptied value refuses every write.
function writeAllowed(addr, env) {
  const only = (env.SEND_ONLY_ADDRS || "").trim();
  return addrAllowed(addr, env) && (only === "*" || listOf(only).includes(addr));
}

/* Whether an address takes sends: the one rule POST /send, POST /undo and GET /state act on. SEND_ONLY_ADDRS allows it,
   and either names the address itself (`*` names none) or its page mark says this repo has switched to the hosted page.
   `view`, when the caller has read it, saves the mark read if it carries the mark. A mark that cannot be read throws,
   so it is never taken for a no. A 404 is no mark, with no repo read: an unseen repo is refused all the same. */
async function takesSends(addr, env, deps, view) {
  if (!writeAllowed(addr, env)) return false;
  if (listOf(env.SEND_ONLY_ADDRS).includes(addr) || viewMarked(view)) return true;
  try {
    return JSON.parse(await readStoreText("meta/page", addr, env, deps, true))?.hosted === true;
  } catch (err) {
    if (err instanceof ReadFailed && err.status === 404) return false;
    throw err;
  }
}

function viewMarked(view) {
  try {
    return JSON.parse(view)?.meta?.page?.hosted === true;
  } catch {
    return false;
  }
}

/* null when the address takes sends, else the reply that refuses the write; `not` opens its reason. */
async function refusesSends(addr, env, deps, not) {
  try {
    if (await takesSends(addr, env, deps)) return null;
    return reply({ error: `${not}: this repo has no page (waiting/meta/page.json does not hold hosted: true)` }, 403);
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: `${not}: the repo's page mark could not be read` }, 502);
  }
}

/* The message one device sends: {text}, or {refused} when buildMessage will not take it. */
function deviceMessage(id, sender, to, kind, re, body) {
  try {
    return { text: buildMessage(id, sender, to, kind, re, 1, body) };
  } catch (err) {
    // A label from a key hash list that is not path-safe is config, not the caller's input.
    return { refused: safe(sender) ? reply({ error: String(err.message) }, 400) : reply({ error: "device label is not path-safe" }, 500) };
  }
}

const takenIdText = (id) => `send ${id} not sent: the id is taken by a different file`;

/* The reply when done/ already decides a send, or null to go on with the PUT. `mail take` moves a message to done/, so
   without this read a retry after a take would deliver it twice. A read that fails leaves that doubt open. */
async function takenReply(env, deps, token, addr, id, text) {
  let done;
  try {
    done = await readMailFile(env, deps, token, `done/${addr}/${id}.md`);
  } catch {
    return reply({ error: uncertainText(id) }, 502);
  }
  if (done.status === 404) return null;
  if (done.status !== 200) {
    dropRefusedToken(mailApp(env), done.status);
    return reply({ error: uncertainText(id) }, 502);
  }
  return beforeTake(done.text) === text ? reply({ id, already: true }, 200) : reply({ error: takenIdText(id) }, 502);
}

/* The one write of a send, for POST /send and POST /chat/send: the file mail/<addr>/<id>.md, and the reply. checkTaken
   reads done/ first. */
async function writeMail(env, deps, addr, id, text, checkTaken = false) {
  try {
    const token = await installationToken(mailApp(env), deps);
    if (checkTaken) {
      const taken = await takenReply(env, deps, token, addr, id, text);
      if (taken) return taken;
    }
    const res = await putMessage(env, deps, token, `mail/${addr}/${id}.md`, text, id);
    if (res.status === 200 || res.status === 201) return reply({ id }, 200);
    // The PUT carries no sha, so GitHub answers 422 when the file exists. That is no proof this send landed: another
    // answer may hold the id, so the id counts as sent only when the stored file holds this send's text.
    if (res.status === 422) {
      return (await storedTextIs(env, deps, token, `mail/${addr}/${id}.md`, text))
        ? reply({ id, already: true }, 200)
        : reply({ error: takenIdText(id) }, 502);
    }
    // A gateway error leaves the same doubt as a lost reply: GitHub may have committed before it failed.
    if (res.status === 502 || res.status === 504) return reply({ error: uncertainText(id) }, 502);
    if (res.status === 409) return reply({ error: "mailbox busy, try again" }, 503);
    dropRefusedToken(mailApp(env), res.status);
    return reply({ error: `mailbox write refused (${res.status})` }, 502);
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    if (err instanceof WriteUncertain) return reply({ error: uncertainText(id) }, 502);
    return reply({ error: "mailbox unreachable" }, 502);
  }
}

async function send(request, env, deps) {
  const label = await authorize(request, env.DEVICE_KEY_HASHES);
  if (!label) return reply({ error: "unauthorized" }, 401);

  let input;
  try {
    input = await request.json();
  } catch {
    return reply({ error: "bad body" }, 400);
  }
  const { addr, id, re = null, body, kind = "answer" } = input && typeof input === "object" ? input : {};
  if (typeof body !== "string") return reply({ error: "bad body" }, 400);
  if (!SEND_KINDS.includes(kind)) return reply({ error: "bad kind" }, 400);
  if (!writeAllowed(addr, env)) return reply({ error: "address not allowed" }, 400);
  if (!safeId(id)) return reply({ error: "bad id" }, 400);
  // Bytes, not characters: the file holds UTF-8.
  if (enc.encode(body).length > MAX_BODY_BYTES) return reply({ error: "body over 64 KB" }, 413);
  if (kind === "read" && !isMark(body)) return reply({ error: "bad mark" }, 400);
  if (kind === "undo" && !isUndo(body)) return reply({ error: "bad undo" }, 400);

  const { text, refused } = deviceMessage(id, `page/${label}`, addr, kind, re, body);
  return refused || (await misnamed(addr, env, deps)) || (await refusesSends(addr, env, deps, "not sent")) || writeMail(env, deps, addr, id, text);
}

/* null when GitHub calls the address's repo exactly what the address does, else the reply that refuses the send. GitHub
   serves a repo under any case of its name, and under its old name after a rename or a move. */
async function misnamed(addr, env, deps) {
  try {
    const { repo } = storeTarget(addr, env);
    const name = (await readRepo(env, deps, repo, true))?.full_name;
    if (typeof name !== "string") throw new RepoUnreadable(repo, "the reply names no repo");
    return name === repo ? null : reply({ error: `not sent: the address names the repo ${repo}, and GitHub calls it ${name}` }, 400);
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: err instanceof RepoUnreadable ? `not sent: ${err.message}` : "not sent: the repo could not be read" }, 502);
  }
}

/* ---------- POST /chat/send ---------- */

/* cloud/<id>, pc/<host>/<owner>-<repo> and pc/<host>/<owner>-<repo>/<session id>. */
function isSessionAddr(addr) {
  if (typeof addr !== "string") return false;
  const [head, ...rest] = addr.split("/");
  const counts = { cloud: [1], pc: [2, 3] };
  return Object.hasOwn(counts, head) && counts[head].includes(rest.length) && rest.every(safeId);
}

/* A message from the chat view. Its sender is chat/<label>, never page/<label>, so nothing reads it as page mail. */
async function chatSend(request, env, deps) {
  const label = await authorize(request, env.CHAT_SEND_KEY_HASHES);
  if (!label) return reply({ error: "unauthorized" }, 401);

  let input;
  try {
    input = await request.json();
  } catch {
    return reply({ error: "bad body" }, 400);
  }
  const { to, id, re = null, body, kind = "request" } = input && typeof input === "object" ? input : {};
  if (!isSessionAddr(to)) return reply({ error: "address not allowed" }, 400);
  if (!CHAT_SEND_KINDS.includes(kind)) return reply({ error: "bad kind" }, 400);
  if (re !== null && !safeId(re)) return reply({ error: "bad re" }, 400);
  if (!safeId(id)) return reply({ error: "bad id" }, 400);
  if (typeof body !== "string" || !body.trim()) return reply({ error: "bad body" }, 400);
  if (enc.encode(body).length > MAX_BODY_BYTES) return reply({ error: "body over 64 KB" }, 413);

  const { text, refused } = deviceMessage(id, `chat/${label}`, to, kind, re, body);
  return refused || writeMail(env, deps, to, id, text, true);
}

/* ---------- POST /undo ---------- */

// The header line of a message the page wrote (message.mjs buildMessage, sender page/<label>). No `m` flag: a header
// quoted in a body does not count.
const FROM_PAGE = /^Msg \S+ from page\/\S+ to /;

/* Read the open file, then delete it with that read's sha. A 409 or 404 on the DELETE means the branch changed under
   it, so the file is read and judged again before one more DELETE. */
async function deleteOpenMail(env, deps, token, addr, id) {
  const openPath = `mail/${addr}/${id}.md`;
  const refused = (what, status) => {
    dropRefusedToken(mailApp(env), status);
    return reply({ error: `mailbox ${what} refused (${status}); undo ${id} not done` }, 502);
  };
  for (let attempt = 1; ; attempt++) {
    const file = await readMailFile(env, deps, token, openPath);
    if (file.status === 404) {
      const taken = await readMailFile(env, deps, token, `done/${addr}/${id}.md`);
      if (taken.status === 200) return reply({ error: `mail ${id} is already taken` }, 409);
      if (taken.status === 404) return reply({ error: `no open mail ${id}` }, 404);
      return refused("read", taken.status);
    }
    if (file.status !== 200) return refused("read", file.status);
    if (!FROM_PAGE.test(file.text)) return reply({ error: `mail ${id} was not written by the page` }, 403);

    let res;
    try {
      res = await deps.fetch(`${GITHUB}/repos/${env.MAILBOX_REPO}/contents/${openPath}`, {
        method: "DELETE",
        headers: { ...ghHeaders(token), "content-type": "application/json" },
        body: JSON.stringify({ message: `page undo ${id}`, sha: file.sha, branch: MAIL_BRANCH }),
      });
    } catch {
      throw new WriteUncertain();
    }
    if (res.status === 200) return reply({ id }, 200);
    if (res.status === 502 || res.status === 504) throw new WriteUncertain();
    if (res.status !== 409 && res.status !== 404) return refused("delete", res.status);
    if (attempt === 2) return reply({ error: "mailbox busy, try again" }, 503);
  }
}

async function undo(request, env, deps) {
  if (!(await authorize(request, env.DEVICE_KEY_HASHES))) return reply({ error: "unauthorized" }, 401);

  let input;
  try {
    input = await request.json();
  } catch {
    return reply({ error: "bad body" }, 400);
  }
  const { addr, id } = input && typeof input === "object" ? input : {};
  if (!writeAllowed(addr, env)) return reply({ error: "address not allowed" }, 400);
  if (!safeId(id)) return reply({ error: "bad id" }, 400);
  const refused = await refusesSends(addr, env, deps, `undo ${id} not done`);
  if (refused) return refused;

  try {
    return await deleteOpenMail(env, deps, await installationToken(mailApp(env), deps), addr, id);
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    if (err instanceof WriteUncertain) {
      return reply({ error: `undo ${id} may have gone through; undo the same id again to find out` }, 502);
    }
    return reply({ error: "mailbox unreachable" }, 502);
  }
}

/* ---------- POST, GET and DELETE /file ---------- */

/* One POST to the mailbox repo's git database: the new object's sha. Any answer but 201 throws. */
async function gitMake(env, deps, token, what, body) {
  const res = await deps.fetch(`${GITHUB}/repos/${env.MAILBOX_REPO}/git/${what}`, {
    method: "POST",
    headers: { ...ghHeaders(token), "content-type": "application/json" },
    body,
    duplex: "half", // node wants it for a stream body
  });
  if (res.status !== 201) {
    dropRefusedToken(mailApp(env), res.status);
    throw new Error(`${what} answered ${res.status}`);
  }
  return (await res.json()).sha; // a ref reply has none
}

/* The phone's body is GitHub's blob create body, passed on as a stream the Worker never reads: reading or encoding a
   file costs more than the CPU limit. */
async function fileWrite(addr, request, env, deps) {
  const length = request.headers.get("content-length") || "";
  if (!/^[0-9]+$/.test(length) || Number(length) === 0) return reply({ error: "no length" }, 411);
  if (Number(length) > FILE_BODY_MAX) return reply({ error: "file too large" }, 413);
  const refused = await refusesSends(addr, env, deps, "not uploaded");
  if (refused) return refused;
  try {
    const token = await installationToken(mailApp(env), deps);
    const blob = await gitMake(env, deps, token, "blobs", request.body);
    const tree = await gitMake(env, deps, token, "trees", JSON.stringify({ tree: [{ path: "file", mode: "100644", type: "blob", sha: blob }] }));
    // The random id gives equal files their own commits, so removing one leaves the other.
    const id = await gitMake(env, deps, token, "commits", JSON.stringify({ message: `page file ${crypto.randomUUID()}`, tree, parents: [] }));
    await gitMake(env, deps, token, "refs", JSON.stringify({ ref: `${FILE_REFS}/${id}`, sha: id }));
    return reply({ id }, 200);
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: "the file was not uploaded" }, 502);
  }
}

/* The bytes of `file` at that commit, streamed on. A commit of the mail branch has no such path. */
async function fileRead(id, env, deps) {
  try {
    const token = await installationToken(mailApp(env), deps);
    const res = await deps.fetch(`${GITHUB}/repos/${env.MAILBOX_REPO}/contents/file?ref=${id}`, {
      headers: { ...ghHeaders(token), accept: "application/vnd.github.raw+json" },
      cache: "no-store",
      redirect: "manual",
    });
    if (res.status !== 200) {
      dropRefusedToken(mailApp(env), res.status);
      return res.status === 404 ? reply({ error: "no such file" }, 404) : reply({ error: "file read failed" }, 502);
    }
    // Never a type a browser runs: the page picks the type it shows the bytes as.
    const headers = { "content-type": "application/octet-stream", "cache-control": "no-store", "x-content-type-options": "nosniff" };
    const packing = res.headers.get("content-encoding");
    if (packing) headers["content-encoding"] = packing;
    return new Response(res.body, { headers });
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: "file read failed" }, 502);
  }
}

async function fileDelete(addr, id, env, deps) {
  const refused = await refusesSends(addr, env, deps, "not removed");
  if (refused) return refused;
  try {
    const token = await installationToken(mailApp(env), deps);
    const res = await deps.fetch(`${GITHUB}/repos/${env.MAILBOX_REPO}/git/${FILE_REFS}/${id}`, { method: "DELETE", headers: ghHeaders(token) });
    // GitHub answers 422 for a ref that is already gone.
    if (res.status === 204 || res.status === 422) return reply({ id }, 200);
    dropRefusedToken(mailApp(env), res.status);
    return reply({ error: `file removal refused (${res.status})` }, 502);
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: "mailbox unreachable" }, 502);
  }
}

/* The key first, then the address, then the id. A write needs the device key, and also needs an address that takes sends. */
async function fileRoute(request, env, deps) {
  const label = request.method === "GET" ? await authorizeRead(request, env) : await authorize(request, env.DEVICE_KEY_HASHES);
  if (!label) return reply({ error: "unauthorized" }, 401);
  const params = new URL(request.url).searchParams;
  const addr = params.get("addr"), id = params.get("id");
  if (!(request.method === "GET" ? addrAllowed(addr, env) : writeAllowed(addr, env))) return reply({ error: "address not allowed" }, 400);
  if (request.method === "POST") return fileWrite(addr, request, env, deps);
  if (!FILE_ID.test(id || "")) return reply({ error: "bad id" }, 400);
  return request.method === "GET" ? fileRead(id, env, deps) : fileDelete(addr, id, env, deps);
}

/* ---------- GET /state, GET /status, GET /live, GET /mail and GET /design ---------- */

// `status` is GitHub's HTTP status, when the failure is one.
class ReadFailed extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

// The token does not see the repo, or the read that would say so failed.
class RepoUnreadable extends ReadFailed {
  constructor(repo, why) {
    super(`the repo cannot be read: ${repo} (${why})`);
  }
}

const repoReason = (err) => (err instanceof RepoUnreadable ? ` (${err.message})` : "");

/* GET /repos/{owner}/{repo}: the repo as GitHub describes it. Anything but a 200 throws RepoUnreadable. With `moved`,
   one 301 is fetched by hand, on GitHub's API only, so the caller learns the repo's new name. */
async function readRepo(env, deps, repo, moved = false) {
  const app = readApp(env);
  const token = await installationToken(app, deps);
  const get = (url) => deps.fetch(url, { headers: ghHeaders(token), cache: "no-store", redirect: "manual" });
  let res, found;
  try {
    res = await get(`${GITHUB}/repos/${repo}`);
    const to = res.headers.get("location");
    if (moved && res.status === 301 && to?.startsWith(`${GITHUB}/`)) res = await get(to);
    if (res.status === 200) found = await res.json();
  } catch {
    throw new RepoUnreadable(repo, "GitHub was unreachable or its answer unreadable");
  }
  if (res.status !== 200) {
    dropRefusedToken(app, res.status);
    throw new RepoUnreadable(repo, `GitHub answered ${res.status}`);
  }
  return found;
}

/* GitHub's unread 200 reply with one file at a branch, read raw through the Contents API: the raw host's CDN serves a branch name's old bytes.
   A failed token or fetch, or a non-200 answer, rejects; `what` names the file in that error. No redirect is followed: it
   would read another repo. GitHub answers 404 for a repo the token cannot see as for a missing file, so a 404 asks for
   the repo too, unless the caller has `seen` it. */
async function readRaw(env, deps, repo, path, ref, what, seen = false) {
  const app = readApp(env);
  const token = await installationToken(app, deps);
  const res = await deps.fetch(`${GITHUB}/repos/${repo}/contents/${path}?ref=${encodeURIComponent(ref)}`, {
    headers: { ...ghHeaders(token), accept: "application/vnd.github.raw+json" },
    cache: "no-store",
    redirect: "manual",
  });
  if (res.status !== 200) {
    dropRefusedToken(app, res.status);
    if (res.status === 404 && !seen) await readRepo(env, deps, repo);
    throw new ReadFailed(`${what} answered ${res.status}`, res.status);
  }
  return res;
}

/* The repo and branch that hold an address's store: its STORE_REPOS entry, else the org repo it names. Neither throws. */
function storeTarget(addr, env) {
  const entry = listOf(env.STORE_REPOS).find((e) => e.startsWith(`${addr}=`));
  const org = ORG_ADDR.exec(addr);
  if (!entry && org) return { repo: `${ORG}/${org[1]}`, branch: RECORD_BRANCH };
  const target = entry ? entry.slice(addr.length + 1) : "";
  const at = target.indexOf("@");
  if (at < 1 || at === target.length - 1) throw new ReadFailed(`no store repo is set for ${addr}`);
  return { repo: target.slice(0, at), branch: target.slice(at + 1) };
}

/* The store file waiting/<kind>.json for one address, as readRaw's reply: the file is never parsed here. A
   missing mapping or a failed read rejects. */
async function readStoreFile(kind, addr, env, deps, seen) {
  const { repo, branch } = storeTarget(addr, env);
  return readRaw(env, deps, repo, `waiting/${kind}.json`, branch, `${kind} file`, seen);
}

const readStoreText = async (...args) => (await readStoreFile(...args)).text();

// A repo whose first status file is not written yet: that is a state, not a failed read.
async function readStatusFile(addr, env, deps) {
  try {
    return await readStoreFile("status", addr, env, deps);
  } catch (err) {
    if (err instanceof ReadFailed && err.status === 404) return new Response('{"none":true}');
    throw err;
  }
}

/* One GraphQL call: the files directly under mail/<addr>/ with their text, and the author of the last commit that
   touched that folder. A blob has no commit of its own in GraphQL, so the author is the folder's. The done/ folder
   comes back as a tree entry and is left out below. */
const MAIL_QUERY = `query($owner:String!,$name:String!,$tree:String!,$branch:String!,$path:String!){
  repository(owner:$owner,name:$name){
    object(expression:$tree){ ... on Tree { oid entries { name type object { ... on Blob { oid text isTruncated } } } } }
    ref(qualifiedName:$branch){ target { ... on Commit { history(path:$path,first:1){ nodes { author { name } } } } } }
  }
}`;

/* The open mail for one address: {oid, mail}. A failed or partial read throws ReadFailed, never a short list. */
async function readMail(env, deps, addr) {
  const token = await installationToken(mailApp(env), deps);
  const [owner, name] = String(env.MAILBOX_REPO).split("/");
  const path = `mail/${addr}`;
  let res;
  try {
    res = await deps.fetch(`${GITHUB}/graphql`, {
      method: "POST",
      headers: { ...ghHeaders(token), "content-type": "application/json" },
      body: JSON.stringify({ query: MAIL_QUERY, variables: { owner, name, tree: `${MAIL_BRANCH}:${path}`, branch: MAIL_BRANCH, path } }),
    });
  } catch {
    throw new ReadFailed("GitHub was unreachable");
  }
  if (res.status !== 200) {
    dropRefusedToken(mailApp(env), res.status);
    throw new ReadFailed(`GitHub answered ${res.status}`);
  }
  let answer;
  try {
    answer = await res.json();
  } catch {
    throw new ReadFailed("GitHub's answer was unreadable");
  }
  const repo = answer && answer.data && answer.data.repository;
  if (!repo || (Array.isArray(answer.errors) && answer.errors.length)) throw new ReadFailed("GitHub's answer held errors");
  // No folder yet (a null object) is no open mail.
  const tree = repo.object;
  if (!tree) return { oid: "none", mail: [] };
  if (!Array.isArray(tree.entries) || typeof tree.oid !== "string") throw new ReadFailed("GitHub's answer had no file list");
  const nodes = repo.ref && repo.ref.target && repo.ref.target.history && repo.ref.target.history.nodes;
  const author = (nodes && nodes[0] && nodes[0].author && nodes[0].author.name) || null;
  const mail = [];
  for (const entry of tree.entries) {
    if (entry.type !== "blob" || !entry.name.endsWith(".md")) continue;
    const blob = entry.object;
    if (!blob || typeof blob.text !== "string" || blob.isTruncated) throw new ReadFailed(`${entry.name} could not be read whole`);
    mail.push({ id: entry.name.slice(0, -3), text: blob.text, author });
  }
  return { oid: tree.oid, mail };
}

/* What became of one mail: "open" in mail/, "taken" in done/, "gone" in neither. mail/ is read first: `mail take` moves
   the file in one commit, so a mail taken between the two reads is found in done/. Only a 404 counts as absent. */
async function readMailState(env, deps, addr, id) {
  const token = await installationToken(mailApp(env), deps);
  for (const [folder, state] of [["mail", "open"], ["done", "taken"]]) {
    const { status } = await readMailFile(env, deps, token, `${folder}/${addr}/${id}.md`);
    if (status === 200) return state;
    if (status !== 404) {
      dropRefusedToken(mailApp(env), status);
      throw new ReadFailed(`GitHub answered ${status}`);
    }
  }
  return "gone";
}

const mailReadFailed = (reason) => `mail read failed${reason instanceof ReadFailed ? ` (${reason.message})` : ""}`;

const etagMatches = (header, etag) =>
  (header || "").split(",").some((t) => t.trim() === "*" || t.trim().replace(/^W\//, "") === etag);

/* A read route's reply: the bytes as they are, with an ETag, or a 304 with no body when If-None-Match holds it. */
function bytesReply(request, text, etag, type = "application/json", cache = "no-store") {
  const headers = { etag, "cache-control": cache, "x-content-type-options": "nosniff" };
  if (etagMatches(request.headers.get("if-none-match"), etag)) return new Response(null, { status: 304, headers });
  return new Response(text, { status: 200, headers: { ...headers, "content-type": type } });
}

// A dep's text. The async wrapper turns a dep that throws before it returns a promise into a rejection too.
async function readText(dep, addr) {
  const text = await dep(addr);
  if (typeof text !== "string") throw new ReadFailed("not text");
  return text;
}

/* A mockup's path in the store repo: relative, ending .html, each segment a plain name (safeId refuses an empty one,
   `.` and `..`). */
const isMockupPath = (file) => typeof file === "string" && file.endsWith(".html") && file.split("/").every(safeId);

/* The {file, commit} of one design of one item of the view, or a string that says why there is none. The view holds
   items by doc id, and an item holds its designs as a list, each named by its `slug`. */
function findDesign(view, item, design) {
  const items = view?.items;
  if (!items || !Object.hasOwn(items, item)) return "no such item";
  const designs = items[item]?.designs;
  const entry = Array.isArray(designs) ? designs.find((d) => d?.slug === design) : undefined;
  if (!entry) return "no such design on the item";
  const { file, commit } = entry;
  if (!isMockupPath(file)) return "the design names no readable .html file";
  if (typeof commit !== "string" || !/^[0-9a-f]{40}$/.test(commit)) return "the design names no commit";
  return { file, commit };
}

/* GET /design's part after the key and address checks: the mockup's source as plain text, so it never opens as a page
   on the origin that holds the device key. The request names ids only, never a path. `commit`, when sent, is the one the
   page draws: a view whose entry has another one gets a 404 with `moved` and no file read. A file at a fixed commit never
   changes, so a matching ETag needs no file read. */
async function designRoute(addr, request, env, deps) {
  const query = new URL(request.url).searchParams;
  const [item, design] = [query.get("item") ?? "", query.get("design") ?? ""];
  if (!DOC_ID.test(item) || !DOC_ID.test(design)) return reply({ error: "bad item or design id" }, 404);
  try {
    const found = findDesign(JSON.parse(await readText(deps.readView, addr)), item, design);
    if (typeof found === "string") return reply({ error: found }, 404);
    const { file, commit } = found;
    const want = query.get("commit");
    if (want !== null && want !== commit) return reply({ error: "the view names another commit", moved: true }, 404);
    const etag = `"${await sha256hex(`${commit}\n${file}`)}"`;
    // isMockupPath allows only characters that a URL path takes as they are.
    const text = etagMatches(request.headers.get("if-none-match"), etag)
      ? null
      : await (await readRaw(env, deps, storeTarget(addr, env).repo, file, commit, "design file")).text();
    return bytesReply(request, text, etag, "text/plain; charset=utf-8", "private, no-cache");
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: `design read failed${repoReason(err)}` }, 502);
  }
}

/* GitHub's body as it is: unread, so the runtime sends its packed bytes on and content-encoding names them. No other
   header of GitHub's goes on. */
function passOn(upstream) {
  const headers = { "content-type": "application/json", "cache-control": "no-store", "x-content-type-options": "nosniff" };
  const packing = upstream.headers.get("content-encoding");
  if (packing) headers["content-encoding"] = packing;
  return new Response(upstream.body, { headers });
}

/* ---------- GET /live ---------- */

// The lists GET /live can read past one page. Each name is a field of its query and that field's cursor variable.
const LIVE_LISTS = ["pulls", "landed", "leases", "sessions"];
// base64 or base64url text, as GitHub writes a cursor.
const CURSOR = /^[A-Za-z0-9+/_-]+={0,2}$/;
const LIVE_QUERY = `query($owner:String!,$name:String!,$pulls:String,$landed:String,$leases:String){
  repository(owner:$owner,name:$name){
    defaultBranchRef { name }
    pulls: pullRequests(states:OPEN,first:100,after:$pulls,orderBy:{field:UPDATED_AT,direction:DESC}){
      pageInfo { hasNextPage endCursor }
      nodes { number title url headRefName isDraft createdAt updatedAt body }
    }
    landed: pullRequests(states:MERGED,first:100,after:$landed,orderBy:{field:UPDATED_AT,direction:DESC}){
      pageInfo { hasNextPage endCursor }
      nodes { number title url mergedAt updatedAt baseRefName }
    }
    leases: refs(refPrefix:"refs/heads/lease/",first:100,after:$leases){
      pageInfo { hasNextPage endCursor }
      nodes { name target { oid ... on Commit { message } } }
    }
    stepsTree: object(expression:"${RECORD_BRANCH}:roadmap/data/steps"){ oid }
  }
}`;

// Each session's state is the message of the tip commit of its ref in the mailbox repo (decision `session-state-ref`).
const SESSIONS_QUERY = `query($owner:String!,$name:String!,$sessions:String){
  repository(owner:$owner,name:$name){
    sessions: refs(refPrefix:"refs/heads/state/",first:100,after:$sessions){
      pageInfo { hasNextPage endCursor }
      nodes { name target { ... on Commit { message } } }
    }
  }
}`;

/* GET /live's part after the key and address checks. */
async function liveRoute(addr, request, env, deps) {
  const query = new URL(request.url).searchParams;
  const [list, after] = [query.get("list"), query.get("after")];
  if ((list === null && after !== null) || (list !== null && !LIVE_LISTS.includes(list))) return reply({ error: "bad list" }, 400);
  if (after !== null && !CURSOR.test(after)) return reply({ error: "bad cursor" }, 400);
  let res;
  try {
    const sessions = list === "sessions";
    const [owner, name] = (sessions ? String(env.MAILBOX_REPO) : storeTarget(addr, env).repo).split("/");
    const app = readApp(env);
    const token = await installationToken(app, deps);
    res = await deps.fetch(`${GITHUB}/graphql`, {
      method: "POST",
      headers: { ...ghHeaders(token), "content-type": "application/json" },
      body: JSON.stringify({ query: sessions ? SESSIONS_QUERY : LIVE_QUERY, variables: { owner, name, ...(after === null ? {} : { [list]: after }) } }),
    });
    if (res.status !== 200) {
      dropRefusedToken(app, res.status);
      throw new ReadFailed(`GitHub answered ${res.status}`);
    }
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: `live read failed${err instanceof ReadFailed ? ` (${err.message})` : ""}` }, 502);
  }
  return passOn(res);
}

/* A read key first, then the address, then any read. */
async function readRoute(kind, request, env, deps) {
  if (!(await authorizeRead(request, env))) return reply({ error: "unauthorized" }, 401);
  const addr = new URL(request.url).searchParams.get("addr");
  if (!addrAllowed(addr, env)) return reply({ error: "address not allowed" }, 400);
  if (kind === "design") return designRoute(addr, request, env, deps);
  if (kind === "live") return liveRoute(addr, request, env, deps);
  if (kind === "mail") {
    const id = new URL(request.url).searchParams.get("id");
    if (!safeId(id)) return reply({ error: "bad id" }, 400);
    let body;
    try {
      body = JSON.stringify({ state: await readMailState(env, deps, addr, id) });
    } catch (err) {
      if (err instanceof ConfigError) return reply({ error: err.message }, 500);
      return reply({ error: mailReadFailed(err) }, 502);
    }
    return bytesReply(request, body, `"${await sha256hex(body)}"`);
  }
  if (kind === "status") {
    let upstream;
    try {
      upstream = await deps.readStatus(addr);
    } catch (err) {
      if (err instanceof ConfigError) return reply({ error: err.message }, 500);
      return reply({ error: `status read failed${repoReason(err)}` }, 502);
    }
    return passOn(upstream);
  }
  // Mail first, then the view. A capture writes the view and then takes the mail, so one that lands between the two
  // reads leaves the answer in the reply. Reads started together could miss it in both.
  const [mail] = await Promise.allSettled([readMail(env, deps, addr)]);
  if (mail.status === "rejected" && mail.reason instanceof ConfigError) return reply({ error: mail.reason.message }, 500);
  const [view] = await Promise.allSettled([readText(deps.readView, addr)]);
  if (view.status === "rejected" && view.reason instanceof ConfigError) return reply({ error: view.reason.message }, 500);
  const failed = [];
  if (view.status === "rejected") failed.push(`view read failed${repoReason(view.reason)}`);
  if (mail.status === "rejected") failed.push(mailReadFailed(mail.reason));
  if (failed.length) return reply({ error: failed.join("; ") }, 502);
  // A mark that cannot be read leaves takesSends out, and POST /send decides again when the page sends.
  let takes;
  try {
    takes = await takesSends(addr, env, deps, view.value);
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
  }
  const field = takes === undefined ? "" : `,"takesSends":${takes}`;
  const text = `{"v":1,"view":${view.value},"mail":${JSON.stringify(mail.value.mail)}${field}}`;
  return bytesReply(request, text, `"${await sha256hex(`${mail.value.oid}\n${takes}\n${view.value}`)}"`);
}

/* ---------- the chat view: GET /threads ---------- */

const PAGE_COMMITS = 100; // GitHub's cap on one history page
// The commit headline of a send: bin/mail's and putMessage's.
const SEND_HEADLINE = /^(?:mail|page send) (\S+)$/;
const MAIL_PATH = /^(mail|done)\/(.+)\/([^/]+)\.md$/;

const HISTORY_QUERY = `query($owner:String!,$name:String!,$branch:String!,$from:String!){
  repository(owner:$owner,name:$name){
    tip: ref(qualifiedName:$branch){ target { oid } }
    page: object(expression:$from){ ... on Commit { history(first:${PAGE_COMMITS}){
      pageInfo { hasNextPage } nodes { oid messageHeadline committedDate } } } }
  }
}`;

/* One read-only GraphQL call's `data[root]`. A failed or partial answer throws ReadFailed. */
async function queryGraph(app, deps, token, query, variables, root) {
  let res, answer;
  try {
    res = await deps.fetch(`${GITHUB}/graphql`, {
      method: "POST",
      headers: { ...ghHeaders(token), "content-type": "application/json" },
      body: JSON.stringify({ query, variables }),
    });
    if (res.status === 200) answer = await res.json();
  } catch {
    throw new ReadFailed("GitHub was unreachable or its answer unreadable");
  }
  if (res.status !== 200) {
    dropRefusedToken(app, res.status);
    throw new ReadFailed(`GitHub answered ${res.status}`);
  }
  const found = answer && answer.data && answer.data[root];
  if (!found || (Array.isArray(answer.errors) && answer.errors.length)) throw new ReadFailed("GitHub's answer held errors");
  return found;
}

/* The mailbox repo's `repository`. */
async function queryRepo(env, deps, token, query, variables) {
  const [owner, name] = String(env.MAILBOX_REPO).split("/");
  return queryGraph(mailApp(env), deps, token, query, { owner, name, ...variables }, "repository");
}

/* The files of the whole tree at one commit, as [{path, sha}]. */
async function readTree(env, deps, token, oid) {
  let res, tree;
  try {
    res = await deps.fetch(`${GITHUB}/repos/${env.MAILBOX_REPO}/git/trees/${oid}?recursive=1`, { headers: ghHeaders(token), cache: "no-store", redirect: "manual" });
    if (res.status === 200) tree = await res.json();
  } catch {
    throw new ReadFailed("GitHub was unreachable or its answer unreadable");
  }
  if (res.status !== 200) {
    dropRefusedToken(mailApp(env), res.status);
    throw new ReadFailed(`the file list answered ${res.status}`);
  }
  if (tree.truncated || !Array.isArray(tree.tree)) throw new ReadFailed("the file list was cut");
  return tree.tree.filter((e) => e.type === "blob");
}

/* One page of messages, newest send first: the sends among PAGE_COMMITS commits of the mail branch, from the tip or from
   the parent of `before`. A send whose file is in neither mail/ nor done/ was undone and is left out. Three subrequests
   after the token. */
async function readThreads(env, deps, before) {
  const token = await installationToken(mailApp(env), deps);
  const from = before ? `${before}~1` : MAIL_BRANCH;
  const repo = await queryRepo(env, deps, token, HISTORY_QUERY, { branch: MAIL_BRANCH, from });
  // No mail branch yet is an empty mailbox.
  if (!repo.tip && !before) return { v: 1, messages: [], older: null };
  const history = repo.page && repo.page.history;
  if (!repo.tip || !history || !Array.isArray(history.nodes)) throw new ReadFailed("GitHub's answer had no history");
  const older = history.pageInfo.hasNextPage ? history.nodes[history.nodes.length - 1].oid : null;

  const files = new Map(); // id -> [{box, addr, sha}]
  for (const { path, sha } of await readTree(env, deps, token, repo.tip.target.oid)) {
    const at = MAIL_PATH.exec(path);
    if (!at) continue;
    const [, folder, addr, id] = at;
    if (!files.has(id)) files.set(id, []);
    files.get(id).push({ box: folder === "mail" ? "open" : "taken", addr, sha });
  }
  const found = [];
  for (const node of history.nodes) {
    const sent = SEND_HEADLINE.exec(node.messageHeadline);
    if (!sent) continue;
    for (const file of files.get(sent[1]) || []) found.push({ id: sent[1], sent: node.committedDate, ...file });
    // A file's send is its id's newest one, so an older commit of the same id adds nothing.
    files.delete(sent[1]);
  }
  if (!found.length) return { v: 1, messages: [], older };

  // A sha is checked before it goes into the query text.
  if (!found.every((f) => /^[0-9a-f]{40}$/.test(f.sha))) throw new ReadFailed("GitHub's file list held a bad id");
  const blobs = found.map((f, i) => `b${i}: object(oid:"${f.sha}"){ ... on Blob { text isTruncated } }`).join("\n");
  const read = await queryRepo(env, deps, token, `query($owner:String!,$name:String!){ repository(owner:$owner,name:$name){\n${blobs}\n} }`, {});
  const messages = found.map(({ id, addr, box, sent, sha }, i) => {
    const blob = read[`b${i}`];
    if (!blob || typeof blob.text !== "string" || blob.isTruncated) throw new ReadFailed(`${id} could not be read whole`);
    const parsed = parseMessage(blob.text);
    if (!parsed) return { id, addr, box, sent, unreadable: true, body: blob.text };
    const { from: sender, to, kind, re, body } = parsed;
    return { id, addr, box, sent, from: sender, to, kind, re, body };
  });
  return { v: 1, messages, older };
}

/* The chat key first, then the cursor, then any read. */
async function threadsRoute(request, env, deps) {
  if (!(await authorize(request, env.CHAT_KEY_HASHES))) return reply({ error: "unauthorized" }, 401);
  const before = new URL(request.url).searchParams.get("before");
  if (before !== null && !/^[0-9a-f]{40}$/.test(before)) return reply({ error: "bad before" }, 400);
  let text;
  try {
    text = JSON.stringify(await readThreads(env, deps, before));
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: mailReadFailed(err) }, 502);
  }
  return bytesReply(request, text, `"${await sha256hex(text)}"`);
}

/* ---------- GET /repos ---------- */

/* The list entry of one repository node, or null when its mark does not hold `hosted: true`. A mark that could not be
   read whole throws, so the list is never short. */
function repoEntry({ name, object }) {
  if (!object) return null;
  if (typeof object.text !== "string" || object.isTruncated) throw new ReadFailed(`${name}'s page mark could not be read whole`);
  let mark;
  try {
    mark = JSON.parse(object.text);
  } catch {
    return null;
  }
  if (mark?.hosted !== true) return null;
  const { name: title, brand } = mark.identity ?? {};
  return {
    addr: `repo/${ORG}-${name}`,
    name: typeof title === "string" && title.trim() ? title : name,
    colour: typeof brand === "string" ? brand : null,
  };
}

/* The org's repos that have a page: one GraphQL call for each hundred repos. */
async function listRepos(env, deps) {
  // The mail App sees the mailbox repo alone, so its list would be short.
  const app = readApp(env, true);
  const token = await installationToken(app, deps);
  const repos = [];
  let cursor = null;
  do {
    const org = await queryGraph(app, deps, token, REPOS_QUERY, { cursor }, "organization");
    const { nodes, pageInfo } = org.repositories || {};
    if (!Array.isArray(nodes) || !pageInfo) throw new ReadFailed("GitHub's answer had no repository list");
    repos.push(...nodes.map(repoEntry).filter(Boolean));
    if (pageInfo.hasNextPage && !pageInfo.endCursor) throw new ReadFailed("GitHub's answer had no next page");
    cursor = pageInfo.hasNextPage ? pageInfo.endCursor : null;
  } while (cursor);
  return repos;
}

/* A read key first, then any read. */
async function reposRoute(request, env, deps) {
  if (!(await authorizeRead(request, env))) return reply({ error: "unauthorized" }, 401);
  let body;
  try {
    body = JSON.stringify({ v: 1, repos: await listRepos(env, deps) });
  } catch (err) {
    if (err instanceof ConfigError) return reply({ error: err.message }, 500);
    return reply({ error: `repo list read failed${err instanceof ReadFailed ? ` (${err.message})` : ""}` }, 502);
  }
  return bytesReply(request, body, `"${await sha256hex(body)}"`);
}

const escapeHtml =(s) => s.replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

const newNonce = () => base64url(crypto.getRandomValues(new Uint8Array(16)));

// The address a page names when its request names none.
const firstAddr = (env) => (env.ALLOWED_ADDRS || "").split(",")[0].trim();

// Each HTML reply: its policy, never stored, and no referrer.
function htmlReply(html, csp) {
  return new Response(html, {
    status: 200,
    headers: {
      "content-type": "text/html; charset=utf-8",
      "content-security-policy": csp.join("; "),
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
      "referrer-policy": "no-referrer",
    },
  });
}

/* GET /frame: the window "Open full size" opens, one fixed page with no data and no key, on this origin. It takes the mockup from its opener by
   message, once and only from this site, drops the opener and shows the mockup in a sandboxed frame from a data: URL. A data: document has an
   origin of its own, which its own inner frames share, so the mockup's scripts can work them and reach nothing else. Never srcdoc or blob: there,
   as `allow-same-origin` would give either one the origin that holds the device key. */
const FRAME_PAGE = `<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>Design</title>
<body style="font:15px system-ui;padding:20px">
<p id="say">This window shows a design. Open it with "Open full size" on the waiting page.</p>
<script>
(() => {
  const from = window.opener, say = document.getElementById("say");
  if (!from) return;
  const take = (e) => {
    if (e.source !== from || e.origin !== location.origin || !e.data) return;
    if (e.data.wframe === "note") say.textContent = e.data.note;
    if (e.data.wframe !== "mockup") return;
    removeEventListener("message", take);
    window.opener = null;
    const frame = document.createElement("iframe"), read = new FileReader();
    frame.title = "Design";
    frame.sandbox = "allow-scripts allow-same-origin";
    frame.style.cssText = "position:fixed;inset:0;width:100%;height:100%;border:0";
    // The Blob is only the way to UTF-8 base64: the frame takes the data: URL.
    read.onload = () => { frame.src = read.result; document.body.replaceChildren(frame); };
    read.readAsDataURL(new Blob([e.data.html], { type: "text/html;charset=utf-8" }));
  };
  addEventListener("message", take);
  from.postMessage({ wframe: "ready" }, location.origin);
})();
</script>
`;
// The mockup's data: frame inherits this policy.
const framePage = () => htmlReply(FRAME_PAGE, [
  "default-src 'none'",
  "connect-src 'none'",
  "frame-src data:",
  "script-src 'unsafe-inline'",
  "style-src 'unsafe-inline' https://fonts.googleapis.com",
  "font-src https://fonts.gstatic.com",
  "img-src data: blob:",
  "frame-ancestors 'none'",
  "form-action 'none'",
  "base-uri 'none'",
]);

/* The page with `config` before its first script tag and the nonce on each script tag that runs, or null when no script
   runs. One forward pass that reads tags only where HTML does: never inside a comment, a quoted attribute, or the text of
   a script, style, textarea or title element. */
function addNonce(page, config, nonce) {
  // A comment opener, or a start tag with its quoted attribute values.
  const markup = /<!--|<([a-z][a-z0-9-]*)(?:[^>"']|"[^"]*"|'[^']*')*>/gi;
  const textEnds = { script: /<\/script/gi, style: /<\/style/gi, textarea: /<\/textarea/gi, title: /<\/title/gi };
  const parts = [];
  let copied = 0;
  let configured = false;
  let runs = false;
  const insert = (at, text) => {
    parts.push(page.slice(copied, at), text);
    copied = at;
  };
  for (let tag; (tag = markup.exec(page)); ) {
    if (!tag[1]) {
      const end = page.indexOf("-->", tag.index + 2);
      if (end < 0) break;
      markup.lastIndex = end + 3;
      continue;
    }
    const name = tag[1].toLowerCase();
    if (name === "script") {
      if (!configured) insert(tag.index, config);
      configured = true;
      // A JSON block is data: the policy does not ask a nonce of it.
      if (!/\stype="application\/json"/i.test(tag[0])) {
        insert(tag.index + "<script".length, ` nonce="${nonce}"`);
        runs = true;
      }
    }
    const textEnd = Object.hasOwn(textEnds, name) ? textEnds[name] : null;
    if (textEnd) {
      textEnd.lastIndex = markup.lastIndex;
      if (!textEnd.exec(page)) break;
      markup.lastIndex = textEnd.lastIndex;
    }
  }
  return runs ? parts.join("") + page.slice(copied) : null;
}

/* GET /: the page. It takes no key and its HTML holds none: the page reads the device key from the phone and sends it
   only to this origin (connect-src 'self'). */
async function servePage(request, env, deps) {
  const addr = new URL(request.url).searchParams.get("addr") ?? firstAddr(env);
  if (!addrAllowed(addr, env)) return reply({ error: "address not allowed" }, 400);
  const unread = () => reply({ error: "the page could not be read" }, 502);
  let page;
  try {
    /* The Workers cache does not keep HTML or text by default. cacheEverything makes it keep this subrequest for as long
       as the upstream's own cache headers say. cacheTtl would set a number of ours. */
    const res = await deps.fetch(PAGE_URL, { cf: { cacheEverything: true } });
    if (res.status !== 200) return unread();
    page = await res.text();
  } catch {
    return unread();
  }
  const nonce = newNonce();
  // `<` is escaped so no address can end the block.
  const json = JSON.stringify({ addr, fileMax: FILE_MAX }).replace(/</g, "\\u003c");
  const body = addNonce(page, `<script type="application/json" id="hostConfig">${json}</script>\n`, nonce);
  if (body === null) return unread();
  const head = `<!doctype html>\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<style>${HOST_STYLE}</style>\n`;
  return htmlReply(head + body, [
    "default-src 'none'",
    `script-src 'nonce-${nonce}'`,
    // No nonce or hash here: either one turns 'unsafe-inline' off, and the page writes style attributes.
    "style-src 'unsafe-inline' https://fonts.googleapis.com",
    "font-src https://fonts.gstatic.com",
    // blob: a file of an ask, fetched with the key, is shown from an object URL.
    "img-src data: blob:",
    "media-src blob:",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'none'",
    "frame-ancestors 'none'",
  ]);
}

/* GET /chat: the chat view's page. Like GET /, it takes no key, holds no data and is read from `stable` with no token. */
async function serveChat(deps) {
  const unread = () => reply({ error: "the page could not be read" }, 502);
  let page;
  try {
    const res = await deps.fetch(CHAT_URL, { cf: { cacheEverything: true } });
    if (res.status !== 200) return unread();
    page = await res.text();
  } catch {
    return unread();
  }
  const nonce = newNonce();
  const body = addNonce(page, "", nonce);
  if (body === null) return unread();
  return htmlReply(body, [
    "default-src 'none'",
    `script-src 'nonce-${nonce}'`,
    "style-src 'unsafe-inline'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'none'",
    "frame-ancestors 'none'",
  ]);
}

/* The bare form. Its script and style carry the per-load nonce; the CSP allows nothing else to run, and connect-src
   'self' keeps a script that did run from sending the device key anywhere but this origin. The key is typed per send and
   held in no storage. */
function formPage(env) {
  const nonce = newNonce();
  const csp = [
    "default-src 'none'",
    `script-src 'nonce-${nonce}'`,
    `style-src 'nonce-${nonce}'`,
    "connect-src 'self'",
    "form-action 'none'",
    "base-uri 'none'",
    "frame-ancestors 'none'",
  ];
  const script = `
const $ = (name) => document.getElementById(name);
let id = null;
$("f").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("out").textContent = "sending";
  // The id is the retry key: a failed send keeps it so the retry cannot write the answer twice; only a 200 clears it.
  id = id || "ans-" + Date.now().toString(36) + "-" + crypto.randomUUID().slice(0, 8);
  try {
    const res = await fetch("/send", {
      method: "POST",
      headers: { "content-type": "application/json", authorization: "Bearer " + $("key").value },
      body: JSON.stringify({ addr: $("addr").value, id, re: $("re").value || null, body: $("body").value }),
    });
    if (res.ok) {
      $("out").textContent = "sent " + id;
      id = null;
    } else {
      $("out").textContent = "failed: " + res.status + " " + (await res.text());
    }
  } catch (err) {
    $("out").textContent = "failed: " + err.message;
  }
});`;
  const html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Send</title>
<style nonce="${nonce}">body{font:16px system-ui;margin:16px;max-width:32rem}label{display:block;margin:12px 0 4px}input,textarea,button{font:inherit;width:100%;box-sizing:border-box;padding:8px}</style>
</head><body>
<form id="f">
<label for="key">Device key</label><input id="key" type="password" autocomplete="off" required>
<label for="addr">Address</label><input id="addr" value="${escapeHtml(firstAddr(env))}" required>
<label for="re">Re (item id, optional)</label><input id="re">
<label for="body">Answer</label><textarea id="body" rows="5" required></textarea>
<button type="submit">Send</button>
</form>
<p id="out" role="status"></p>
<script nonce="${nonce}">${script}</script>
</body></html>`;
  return htmlReply(html, csp);
}

export async function route(request, env, deps = {}) {
  // A bare fetch taken off globalThis throws "illegal invocation" in a Worker, so the default wraps it.
  const d = { fetch: deps.fetch || ((...args) => fetch(...args)), now: deps.now || (() => Date.now()) };
  d.readView = deps.readView || ((addr) => readStoreText("view", addr, env, d));
  d.readStatus = deps.readStatus || ((addr) => readStatusFile(addr, env, d));
  const path = new URL(request.url).pathname;
  if (path === "/") return request.method === "GET" ? servePage(request, env, d) : reply({ error: "method not allowed" }, 405);
  if (path === "/frame") return request.method === "GET" ? framePage() : reply({ error: "method not allowed" }, 405);
  if (path === "/chat") return request.method === "GET" ? serveChat(d) : reply({ error: "method not allowed" }, 405);
  if (path === "/threads") return request.method === "GET" ? threadsRoute(request, env, d) : reply({ error: "method not allowed" }, 405);
  if (path === "/chat/send") return request.method === "POST" ? chatSend(request, env, d) : reply({ error: "method not allowed" }, 405);
  if (path === "/form") return request.method === "GET" ? formPage(env) : reply({ error: "method not allowed" }, 405);
  if (path === "/send") return request.method === "POST" ? send(request, env, d) : reply({ error: "method not allowed" }, 405);
  if (path === "/undo") return request.method === "POST" ? undo(request, env, d) : reply({ error: "method not allowed" }, 405);
  if (path === "/file") return ["POST", "GET", "DELETE"].includes(request.method) ? fileRoute(request, env, d) : reply({ error: "method not allowed" }, 405);
  if (path === "/repos") return request.method === "GET" ? reposRoute(request, env, d) : reply({ error: "method not allowed" }, 405);
  if (path === "/state" || path === "/status" || path === "/live" || path === "/mail" || path === "/design") {
    return request.method === "GET" ? readRoute(path.slice(1), request, env, d) : reply({ error: "method not allowed" }, 405);
  }
  return reply({ error: "not found" }, 404);
}

export default { fetch: (request, env) => route(request, env) };
