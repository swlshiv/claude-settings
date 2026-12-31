/* Contract tests for the Worker's send route, host/core.mjs: route(request, env, deps), deps = { fetch, now }.
   fetch(url, init) is the only way out, so no test touches the network. now() returns milliseconds from an injected
   clock. Each case gets its own clock start and installation id, so a token cache holds nothing across cases, wherever
   the core keeps it. Keys are hashed, and the JWT is verified, with node:crypto, not the Worker's Web Crypto, so a bug
   in the Worker's signing fails here instead of matching itself.

   Choices this file pins (the design names none of them):
   - DEVICE_KEY_HASHES is comma-joined `label:sha256hex` entries. The label is the device the matched key belongs to,
     and the message's from line carries it as page/<label>.
   - The device key rides in `Authorization: Bearer <key>`, as mailaudit's does.
   - The POST /send body is JSON {addr, id, re, body, kind}. kind is "answer" (the default), "ask", "read" or "undo"; any
     other value is refused. A comment and a park travel as kind answer. body is opaque text to the Worker for answer and ask.
   - A read mark is kind "read". Its body is the JSON text of {coll, id, dismissed, at}: coll is "items" or "asks",
     dismissed is a time or null (mark unread), and at orders it against a later mark. The re line is not pinned.
   - An undo is kind "undo". Its body is the JSON text of {coll, id, of, prior, at, act?}. store_write.py `undo_body` and
     `capture` (the id, `DOC_ID`) say which bodies capture takes. The Worker refuses the rest, and an `at` that is no
     time, which undo_body does not read. The re line is not pinned.
   - The re-read after a 409 is any GET to api.github.com. The test pins the call order, not the re-read's URL.
   - GET /state?addr= and GET /status?addr= take the device key as POST /send does, and a refused address is 400 as
     POST /send's is. The view and status files are waiting/view.json and waiting/status.json on the repo and branch
     STORE_REPOS maps the address to. Each is read from the Contents API with the installation token, the raw media
     type and `cache: "no-store"`, never from the raw host, whose CDN serves a branch name's old bytes. A read that
     fails or is not 200 is a 502.
   - GET /state reads the view only after the mail read has answered. A capture writes the view and then takes the
     mail, so one that lands between the two reads still leaves the answer in the reply.
   - The mail read is one GraphQL call. Its reply the route reads is data.repository.object, the tree at mail/<addr>
     with `oid` and `entries`, and data.repository.ref.target.history.nodes: the first node's `author.name` is the
     folder's last-commit author. A blob's `object` holds `text`. The request names `mail:mail/<addr>` in the mailbox repo.
   - GET /state replies {"v":1,"view":<view bytes>,"mail":[{id,text,author}...]}, the view spliced in verbatim. GET
     /status replies GitHub's body of the status file as a stream it never reads, with GitHub's content-encoding.
     /state carries a quoted ETag, and If-None-Match on it gets 304 with no body. /status carries none.
   - GET /design?addr=&item=&design= takes the key and address as the other read routes do. The design is the entry of
     view.items[item].designs (a list) whose `slug` is `design`, and holds `file` and `commit`. The file is read from the
     repo STORE_REPOS maps the address to, at `commit`, through the Contents API with the raw media type. A design that
     cannot be named or read safely is 404 with a JSON `error`. A failed view or file read, a file missing at its commit
     included, is 502, as on the other read routes.
   - POST /undo takes the device key as POST /send does, and JSON {addr, id}. It reads the open file
     mail/<addr>/<id>.md on branch mail, then deletes it with that read's blob sha. A file the page wrote is one whose
     first line says it is from page/<label>. A mail already taken (only done/<addr>/<id>.md is there) gets 409.
   - GET / takes no key. It serves skills/waiting-page/page.html of swlshiv/claude-settings, branch stable, read from
     raw.githubusercontent.com with no token and no App config, so a keyless load spends none of the App's API quota. The
     upstream's cache headers hold for that read. `?addr=` picks the address, else the first of ALLOWED_ADDRS; one not listed
     is 400 as on the other routes. The served page is a doctype, the file, and the hostConfig block before its first
     script. A failed read, or a file with no script tag, is 502. The bare send form is at GET /form.

   - One Worker serves every repo of the org swlshiv. The address repo/swlshiv-<name> means swlshiv/<name> at branch
     roadmap with no list entry; a STORE_REPOS entry wins, and is the only way in for a repo outside the org.
   - The store reads (view, status, design, the page mark and GET /repos) take a token of the read App:
     READ_APP_ID, READ_INSTALLATION_ID, READ_APP_PRIVATE_KEY. With none of them set, they take the mailbox App's token.
     Mail reads and writes only ever take the mailbox App's.
   - A repo has a page when waiting/meta/page.json on its record branch holds `hosted: true`. POST /send reads that file
     through the Contents API, and writes only to a marked repo.
   - GET /repos takes the device key and replies {"v":1,"repos":[{addr,name,colour}]}, name and colour from the mark
     file's identity.name and identity.brand. The GraphQL reply it reads is data.organization.repositories with
     pageInfo {hasNextPage, endCursor} and nodes {name, object}, where `object` is null or the blob {text, isTruncated}
     of roadmap:waiting/meta/page.json.
   - A store read (status, view, the page mark) that gets 404 asks GET /repos/{owner}/{repo} once. A repo the token sees
     has only a missing file: GET /status replies 200 {"none":true} and a missing mark refuses a send with 403. A repo it
     does not see, or that read failing, is 502 and writes nothing. A store read that hits makes no such call.
   - POST /send reads GET /repos/{owner}/{repo} once, and writes only when `full_name` is the address's repo exactly. A
     case variant, a renamed or a moved repo gets 400 that names the repo as GitHub does.
   - No GitHub read follows a redirect. The fake models `redirect` as the Workers runtime does: "follow" by default,
     "manual" hands back the 301, and "error" throws.
   - POST /send and POST /undo write only when SEND_ONLY_ADDRS is `*` (every address) or lists the address. Unset or
     empty refuses every write. world()'s env holds `*`.
   - An address takes sends when SEND_ONLY_ADDRS allows it, and its page mark holds `hosted: true` or the address is
     named there itself. `*` names no address. POST /send and POST /undo write only then, and GET /state says it in the
     boolean `takesSends`, which it leaves out when the mark cannot be read.
   - GET /repos needs the read App: with none set it is 500 that names the READ_ settings.
   - GET /threads[?before=] and GET /chat are the chat view (CHAT_KEY_HASHES). The fake answers the history query
     (aliases `tip` and `page`, variable `from`), the recursive tree REST read and the blob query (aliases b0..bN of
     `object(oid:"<sha>")`), from `state.chat`.
   - GET /live?addr=[&list=pulls|landed|leases&after=<cursor>] takes the key and address as the other read routes do. It
     sends one GraphQL query with the read App's token, with the aliased fields pulls, landed, leases (refs under
     refs/heads/lease/) and stepsTree (roadmap:roadmap/data/steps), for the address's repo, and passes GitHub's body on
     unread, as GET /status does. `after` without `list`, another list name or a cursor that is no base64 text is 400 with
     no GitHub call. A GitHub answer that is not 200 is 502. The fake answers the query from `state.live`.
   - POST /chat/send takes only CHAT_SEND_KEY_HASHES and JSON {to, id, body, kind?, re?}. It reads
     done/<to>/<id>.md on branch mail before its PUT, and its sender is chat/<label>.

   Run one file per call, from the repo root:
     node --test --test-reporter=./skills/waiting-page/tests/fail-line-reporter.mjs skills/waiting-page/host/core.test.mjs */
import { test } from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { createHash, createVerify, generateKeyPairSync } from "node:crypto";
import { spawnSync } from "node:child_process";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { runInNewContext } from "node:vm";
import { gzipSync } from "node:zlib";
import { route } from "./core.mjs";
import { buildMessage } from "./message.mjs";

const sha256 = (s) => createHash("sha256").update(s).digest("hex");
const KEY = "phone-key-7f3a";
const OTHER_KEY = "laptop-key-91bc";
const BAD_KEY = "guessed-key";
const READ_KEY = "cloud-read-key-6a1e"; // on READ_KEY_HASHES only
const HASHES = `phone:${sha256(KEY)},laptop:${sha256(OTHER_KEY)}`;
const ADDR = "repo/swlshiv-claude-settings";
const MAILBOX = "swlshiv/session-mailbox";
const DAY = 864e5;
const BASE = Date.UTC(2031, 0, 1); // a fixed clock start, never the real date
const GOOD = { addr: ADDR, id: "ans-1", re: "q-1", body: "Ship it — café ✓" };
const MESSAGE_PATH = `https://api.github.com/repos/${MAILBOX}/contents/mail/${ADDR}/ans-1.md`;
const GOOD_TEXT = `Msg ans-1 from page/phone to ${ADDR} kind answer re q-1 try 1\nReply-to: page/phone\n\nShip it — café ✓\n`;

const { publicKey, privateKey } = generateKeyPairSync("rsa", {
  modulusLength: 2048,
  publicKeyEncoding: { type: "spki", format: "pem" },
  privateKeyEncoding: { type: "pkcs8", format: "pem" },
});
const { privateKey: pkcs1Key } = generateKeyPairSync("rsa", {
  modulusLength: 2048,
  publicKeyEncoding: { type: "spki", format: "pem" },
  privateKeyEncoding: { type: "pkcs1", format: "pem" },
});

const json = (body, status) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const GRAPHQL = "https://api.github.com/graphql";
// Where the view and status files live: another repo and branch than the mail's.
const STORE_REPO = "swlshiv/page-test";
const STORE_BRANCH = "roadmap";
const RAW_TYPE = "application/vnd.github.raw+json";
const storeUrl = (kind) => `https://api.github.com/repos/${STORE_REPO}/contents/waiting/${kind}.json?ref=${STORE_BRANCH}`;
const RAW_HOST = `https://raw.githubusercontent.com/${STORE_REPO}/${STORE_BRANCH}/waiting/`;
/* The view and status files are valid JSON with odd whitespace, on purpose: a route that parses and re-serialises
   either one changes its bytes, and the reply must carry them as they are. */
const VIEW = '{ "v" :1,\r\n\t"items": [ {"id": "q-1", "kind": "answer"} ],\r\n\t"meta":{"page" : {"hosted":true}}  }\n';
const STATUS = '{\n\t"open": 3,  "state" : "waiting" }\n';
const ODD_VIEWS = {
  "CRLF and tabs": '{\r\n\t"v"\t:1,\r\n\t"items":[\r\n\t]\r\n}\r\n',
  "one line, no spaces": '{"v":1,"items":[{"id":"q-1","kind":"answer"}]}',
};
/* Open mail files as the route reads them: id and text. */
const mailOf = (n) =>
  Array.from({ length: n }, (_, i) => ({
    id: `q-${i + 1}`,
    text: `Msg q-${i + 1} from repo/swlshiv-claude-settings kind question\n\nQuestion ${i + 1}?\n`,
  }));
/* The GraphQL reply the route reads: the tree at mail/<addr>/, one blob per open file, then the done/ folder, which the
   route must leave out; and the history of that path on the branch, whose first node carries the folder's last-commit
   author. `noHistory` leaves the node list empty. */
function treeReply(state) {
  const files = state.mail.map((m) => ({
    name: `${m.id}.md`,
    type: "blob",
    object: { oid: `blob-${m.id}`, text: m.text },
  }));
  const done = { name: "done", type: "tree", object: { oid: "tree-done" } };
  const nodes = state.noHistory ? [] : [{ author: { name: state.folderAuthor } }];
  return {
    data: {
      repository: {
        object: { oid: state.treeOid, entries: [...files, done] },
        ref: { target: { history: { nodes } } },
      },
    },
  };
}

/* GET /design: one mockup, named by an item and a design of the view, read at the entry's commit. */
const COMMIT = "a1b2c3d4e5f60718293a4b5c6d7e8f9012345678";
const OTHER_COMMIT = `${"0".repeat(39)}f`;
const MOCKUP_FILE = "docs/design/1263-key/page-device-key_bar.v2.html";
const MOCKUP = "<!doctype html>\r\n<title>Sample — café ✓</title>\n<script>1</script>\n";
const mockupUrl = (file = MOCKUP_FILE, commit = COMMIT) => `https://api.github.com/repos/${STORE_REPO}/contents/${file}?ref=${commit}`;
const GOOD_DESIGN = { slug: "m1", label: "Bar", file: MOCKUP_FILE, commit: COMMIT };
/* A view as view.py builds it: items keyed by doc id. q-1 carries the good design beside `designs`; `items` adds more. */
const designView = (designs = [], items = {}) =>
  JSON.stringify({ v: 1, items: { "q-1": { kind: "decision", designs: [GOOD_DESIGN, ...designs] }, ...items } });

// The page GET / serves: another repo and branch than the mail's or the store's.
const PAGE_URL = "https://raw.githubusercontent.com/swlshiv/claude-settings/stable/skills/waiting-page/page.html";
/* A small page with what a tag scanner can trip on: a script tag in a comment, a style, a string and on its own line
   inside a multi-line template literal; comment openers inside strings; a lone quote in text. */
const PAGE_FIXTURE = `<meta charset="utf-8">
<title>CNS</title>
<p>Don't</p>
<!-- a comment that names <script> -->
<style>.a::after{content:"<script>"}</style>
<script type="application/json" id="designData">{}</script>
<script>
const a = "<script>x()<\\/script>", b = "/*", c = "// <script>";
const t = \`
<script>
not a tag
\`;
</script>
<p>between</p>
<script>
const e = '<script src=y>';
</script>
`;

/* The chat view's mailbox. `log` is the mail branch's commits, newest first, each a headline; `files` maps a path under
   the branch to its text. `fail` breaks one read: history, tree or blobs, as a status, "throw", "errors" (a 200 whose
   GraphQL reply holds errors beside partial data), or "truncated". */
const CHAT_KEY = "reader-key-55d2";
const CHAT_HASHES = `reader:${sha256(CHAT_KEY)}`;
const CHAT_URL = "https://raw.githubusercontent.com/swlshiv/claude-settings/stable/skills/waiting-page/host/chat.html";
const oidOf = (i) => createHash("sha1").update(`commit ${i}`).digest("hex");
const sentAt = (i) => new Date(BASE - i * 60e3).toISOString();
function chatBox(headlines, files) {
  return { log: headlines.map((messageHeadline, i) => ({ oid: oidOf(i), messageHeadline, committedDate: sentAt(i) })), files, fail: {} };
}
function chatGraphQL(chat, sent) {
  const { query, variables } = sent;
  const blobs = [...query.matchAll(/(\w+)\s*:\s*object\(\s*oid\s*:\s*"([0-9a-f]{40})"/g)];
  const how = chat.fail[blobs.length ? "blobs" : "history"];
  if (how === "throw") throw new TypeError("fetch failed");
  if (typeof how === "number") return json({ message: "refused" }, how);
  let repository;
  if (blobs.length) {
    const byOid = new Map(Object.values(chat.files).map((text) => [blobSha(text), text]));
    repository = Object.fromEntries(blobs.map(([, alias, oid]) =>
      [alias, byOid.has(oid) ? { text: byOid.get(oid), isTruncated: how === "truncated" } : null]));
  } else {
    let from = 0;
    if (variables.from !== "mail") {
      const parent = /^([0-9a-f]{40})~1$/.exec(variables.from);
      from = chat.log.findIndex((c) => c.oid === parent?.[1]) + 1;
      if (!from) return json({ data: { repository: { tip: { target: { oid: oidOf("tip") } }, page: null } } }, 200);
    }
    repository = {
      tip: { target: { oid: oidOf("tip") } },
      page: { history: { pageInfo: { hasNextPage: chat.log.length > from + 100 }, nodes: chat.log.slice(from, from + 100) } },
    };
  }
  return json({ data: { repository }, ...(how === "errors" ? { errors: [{ message: "timeout" }] } : {}) }, 200);
}
function chatTree(chat) {
  const how = chat.fail.tree;
  if (how === "throw") throw new TypeError("fetch failed");
  if (typeof how === "number") return json({ message: "refused" }, how);
  const tree = Object.entries(chat.files).map(([path, text]) => ({ path, type: "blob", sha: blobSha(text) }));
  return json({ sha: oidOf("tree"), tree, truncated: how === "truncated" }, 200);
}

const SEND_KEY = "sender-key-c04e";

/* The read App's own key pair, so a store token request proves which key signed it. */
const { publicKey: readPublicKey, privateKey: readPrivateKey } = generateKeyPairSync("rsa", {
  modulusLength: 2048,
  publicKeyEncoding: { type: "spki", format: "pem" },
  privateKeyEncoding: { type: "pkcs8", format: "pem" },
});

/* waiting/meta/page.json as a record branch holds it. */
const metaFile = (name, brand, extra = { hosted: true }) =>
  JSON.stringify({ checked: "2031-01-01", identity: { brand, face: "sans", name }, parked: [], ...extra });

/* A fresh world per case: an injected clock, a recording fake of GitHub, and the env the core reads.
   `puts` queues the answer to each PUT in order: a status, or "throw" for a PUT whose fetch rejects after the file was
   written (the write committed, the reply was lost). A PUT past the queue is 201, or 422 when its path already holds a
   file, as GitHub answers a PUT with no sha to a file that exists. A 422 carries GitHub's own message for that case.
   `files` seeds the branch: path -> text. `gets` queues the answer to each GET of a file on the branch: a status, or
   "throw". A GET past the queue reads the stored file as GitHub does (base64 with a line break every 60 characters),
   or 404 when the path holds no file.
   A raw read of the status file answers a body that no byte leaves until a reader asks: `state.statusPulls` counts the
   asks, and `state.statusHeaders` adds GitHub's headers to that reply. */
const NO_SHA = 'Invalid request.\n\n"sha" wasn\'t supplied.';
const wrap64 = (text) => Buffer.from(text, "utf8").toString("base64").replace(/(.{60})/g, "$1\n");
const blobSha = (text) => createHash("sha1").update(`blob ${Buffer.byteLength(text)}\0${text}`).digest("hex");
const takenText = (text) => `${text}Taken-by: pc/host/repo 2031-01-01T00:00:00Z 0a1b2c3d\n`;
let worldNo = 0;
function world({ puts = [], files = {}, gets = [], dels = [] } = {}) {
  worldNo++;
  const clock = { t: BASE + worldNo * 30 * DAY };
  const calls = [];
  const tokens = [];
  const tokenInstall = new Map(); // authorization header -> the installation that minted it
  const putQueue = [...puts];
  const getQueue = [...gets];
  const delQueue = [...dels];
  const store = new Map(Object.entries(files));
  // The read side: `state` is what GitHub holds now, and a case changes it between requests. `viewFails` and
  // `statusFails` are "throw" or the status the store file's read answers. `answered` runs after a store, mail or file
  // read has taken its copy of `state`, so a case can change the branch between the two.
  /* `meta` is STORE_REPO's page mark. `repos` holds the other store repos: "owner/name" -> {view, status, meta}, a
     missing one of which answers 404. `org` is what GET /repos reads: pages of GraphQL nodes, and `fail`. */
  /* The repos the token sees are STORE_REPO and `repos`, matched without case as GitHub does. `repoFails` is "throw" or
     the status GET /repos/{owner}/{repo} answers. `repoLocation` makes that read a 301 to the URL it holds. `moved` maps a repo's old "owner/name" to its new one. */
  // GET /live's read: `live` is GitHub's GraphQL answer, a body nothing has read (`livePulls` counts the asks); `liveFails` is "throw" or a status.
  // `sessions`, `sessionsPulls` and `sessionsFails` are the same three for the mailbox's session state refs.
  const state = { live: '{ "data" :{"repository":{}}}\n', liveFails: false, livePulls: 0, liveHeaders: {}, sessions: '{ "data" :{"repository":{"sessions":null}}}\n', sessionsFails: false, sessionsPulls: 0, repoFails: false, repoLocation: null, moved: {}, meta: metaFile("Page test", "#123456"), repos: {}, org: { pages: [[]], fail: null }, page: PAGE_FIXTURE, pageFails: false, view: VIEW, status: STATUS, mail: mailOf(1), treeOid: "tree-1", mailStatus: 200, viewFails: false, statusFails: false, statusPulls: 0, statusHeaders: {}, folderAuthor: "page-host[bot]", noHistory: false, answered: null, chat: null, chatHtml: PAGE_FIXTURE, chatHtmlFails: false, mockups: { [`${MOCKUP_FILE}@${COMMIT}`]: MOCKUP }, mockupFails: false };
  // The raw host's CDN: the first bytes it served for a file, whatever the branch holds since.
  const cdn = new Map();
  const answer = (response) => {
    state.answered?.();
    return response;
  };
  const storeRead = (kind, serve) => {
    const fails = state[`${kind}Fails`];
    if (fails === "throw") throw new TypeError("fetch failed");
    return answer(fails ? json({ message: "refused" }, fails) : serve());
  };
  const repoNamed = (asked) => [STORE_REPO, ...Object.keys(state.repos)].find((name) => name.toLowerCase() === asked.toLowerCase());
  const answerFetch = async (u, init, method) => {
    if (method === "POST" && /\/app\/installations\/\d+\/access_tokens$/.test(u)) {
      const token = `ghs_test_${tokens.length + 1}`;
      tokens.push(token);
      tokenInstall.set(`Bearer ${token}`, /installations\/(\d+)\//.exec(u)[1]);
      return json({ token, expires_at: new Date(clock.t + 3600e3).toISOString() }, 201);
    }
    if (method === "POST" && u === GRAPHQL) {
      // One macrotask, so a store read started beside this one takes its copy first.
      await new Promise(setImmediate);
      const list = /refs\/heads\/lease\//.test(init.body) ? "live" : /refs\/heads\/state\//.test(init.body) ? "sessions" : null;
      if (list) {
        const fails = state[`${list}Fails`];
        if (fails === "throw") throw new TypeError("fetch failed");
        if (fails) return json({ message: "refused" }, fails);
        return new Response(new ReadableStream({
          pull(body) {
            state[`${list}Pulls`]++;
            body.enqueue(Buffer.from(state[list]));
            body.close();
          },
        }, { highWaterMark: 0 }), { status: 200, headers: state.liveHeaders });
      }
      if (/\borganization\b/.test(JSON.parse(init.body).query)) return orgGraphQL(state.org, JSON.parse(init.body));
      if (state.chat) return chatGraphQL(state.chat, JSON.parse(init.body));
      if (state.mailStatus !== 200) return json({ message: "API rate limit exceeded" }, state.mailStatus);
      return answer(json(treeReply(state), 200));
    }
    if (method === "GET" && u === CHAT_URL) {
      if (state.chatHtmlFails === "throw") throw new TypeError("fetch failed");
      if (state.chatHtmlFails) return new Response("upstream says no", { status: state.chatHtmlFails });
      return new Response(state.chatHtml, { status: 200 });
    }
    if (method === "GET" && state.chat && u === `https://api.github.com/repos/${MAILBOX}/git/trees/${oidOf("tip")}?recursive=1`) {
      return chatTree(state.chat);
    }
    if (method === "GET" && u === PAGE_URL) {
      if (state.pageFails === "throw") throw new TypeError("fetch failed");
      if (state.pageFails) return new Response("upstream says no", { status: state.pageFails });
      return new Response(state.page, { status: 200, headers: { "cache-control": "max-age=300" } });
    }
    const fileAt = /^https:\/\/api\.github\.com\/repos\/([^/]+\/[^/]+)\/contents\/([^?]*)/.exec(u);
    const repoAt = /^https:\/\/api\.github\.com\/repos\/([^/?]+\/[^/?]+)(?=$|[/?])/.exec(u);
    const held = repoAt && repoNamed(repoAt[1]);
    if (method === "GET" && repoAt && repoAt[1] !== MAILBOX) {
      if (u === repoAt[0]) {
        if (state.repoFails === "throw") throw new TypeError("fetch failed");
        if (state.repoFails) return json({ message: "refused" }, state.repoFails);
        if (state.repoLocation) return new Response("{}", { status: 301, headers: { location: state.repoLocation } });
        return held ? json({ name: held.split("/")[1], full_name: held }, 200) : json({ message: "Not Found" }, 404);
      }
      if (!held) return json({ message: "Not Found" }, 404);
    }
    const inStore = method === "GET" && fileAt && held;
    const served = (text) => {
      if (new Headers(init.headers).get("accept") === RAW_TYPE) return new Response(text, { status: 200 });
      return json({ type: "file", encoding: "base64", content: wrap64(text) }, 200);
    };
    const unread = (text) => new Response(new ReadableStream({
      pull(body) {
        state.statusPulls++;
        body.enqueue(Buffer.from(text));
        body.close();
      },
    }, { highWaterMark: 0 }), { status: 200, headers: state.statusHeaders });
    const stored = inStore && /^waiting\/(view|status|meta\/page)\.json$/.exec(fileAt[2]);
    if (stored) {
      const kind = stored[1] === "meta/page" ? "meta" : stored[1];
      return storeRead(kind, () => {
        const text = (held === STORE_REPO ? state : state.repos[held])[kind];
        if (new URL(u).searchParams.get("ref") !== STORE_BRANCH || text === undefined) return json({ message: "Not Found" }, 404);
        return kind === "status" && new Headers(init.headers).get("accept") === RAW_TYPE ? unread(text) : served(text);
      });
    }
    // A file of a store repo outside waiting/: `state.mockups` maps `path@ref` to its text.
    if (inStore && !fileAt[2].startsWith("waiting/")) {
      if (state.mockupFails === "throw") throw new TypeError("fetch failed");
      if (state.mockupFails) return json({ message: "refused" }, state.mockupFails);
      const key = `${fileAt[2].split("/").map(decodeURIComponent).join("/")}@${new URL(u).searchParams.get("ref")}`;
      if (!Object.hasOwn(state.mockups, key)) return json({ message: "Not Found" }, 404);
      return served(state.mockups[key]);
    }
    if (method === "GET" && u.startsWith(RAW_HOST)) {
      const kind = u.slice(RAW_HOST.length).replace(/\.json.*$/, "");
      return storeRead(kind, () => {
        if (!cdn.has(kind)) cdn.set(kind, state[kind]);
        return new Response(cdn.get(kind), { status: 200 });
      });
    }
    if (method === "PUT" && u.includes("/contents/mail/")) {
      const text = Buffer.from(JSON.parse(init.body).content, "base64").toString("utf8");
      const next = putQueue.length ? putQueue.shift() : null;
      if (next === "throw") {
        store.set(u, text);
        throw new TypeError("fetch failed");
      }
      const status = next ?? (store.has(u) ? 422 : 201);
      if (status === 201) {
        store.set(u, text);
        return json({ content: { path: u } }, 201);
      }
      return json({ message: status === 422 ? NO_SHA : "does not match" }, status);
    }
    if (method === "DELETE" && u.includes("/contents/")) {
      let next = delQueue.length ? delQueue.shift() : null;
      if (next === "taken" || next === "taken, 404") {
        take(u);
        next = next === "taken" ? 409 : 404;
      }
      if (next === "throw") {
        store.delete(u);
        throw new TypeError("fetch failed");
      }
      if (next !== null) return json({ message: "refused" }, next);
      if (!store.has(u)) return json({ message: "Not Found" }, 404);
      const { sha } = JSON.parse(init.body);
      if (!sha) return json({ message: NO_SHA }, 422);
      if (sha !== blobSha(store.get(u))) return json({ message: "does not match" }, 409);
      store.delete(u);
      return json({ content: null }, 200);
    }
    if (method === "GET" && /\/contents\/(mail|done)\//.test(u)) {
      const next = getQueue.length ? getQueue.shift() : null;
      if (next === "throw") throw new TypeError("fetch failed");
      if (next !== null) return json({ message: "refused" }, next);
      const path = u.split("?")[0];
      if (!store.has(path)) return answer(json({ message: "Not Found" }, 404));
      return answer(json({ type: "file", encoding: "base64", content: wrap64(store.get(path)), sha: blobSha(store.get(path)), path }, 200));
    }
    if (method === "GET" && u.startsWith("https://api.github.com/")) {
      return json({ ref: "refs/heads/mail", object: { sha: "tip-1" } }, 200);
    }
    return json({ message: "unexpected call" }, 500);
  };
  /* A moved repo answers its old name with a 301 to /repositories/<id>, whose body names no repo, as GitHub does. */
  const fetch = async (url, init = {}) => {
    const u = String(url);
    const method = (init.method || "GET").toUpperCase();
    calls.push({ url: u, method, headers: new Headers(init.headers || {}), body: init.body ?? null, cache: init.cache, cf: init.cf });
    if (init.redirect === "error") throw new TypeError('Invalid redirect value, must be one of "follow" or "manual"');
    const byId = /^https:\/\/api\.github\.com\/repositories\/(\d+)(.*)$/.exec(u);
    if (byId) return answerFetch(`https://api.github.com/repos/${Object.values(state.moved)[byId[1]]}${byId[2]}`, init, method);
    const prefix = (name) => `https://api.github.com/repos/${name}`;
    const old = Object.keys(state.moved).find((name) => u.startsWith(prefix(name)) && /^($|[/?])/.test(u.slice(prefix(name).length)));
    if (old === undefined) return answerFetch(u, init, method);
    const location = `https://api.github.com/repositories/${Object.keys(state.moved).indexOf(old)}${u.slice(prefix(old).length)}`;
    if (init.redirect === "manual") {
      return new Response(JSON.stringify({ message: "Moved Permanently", url: location }), { status: 301, headers: { location } });
    }
    return fetch(location, init);
  };
  const env = {
    DEVICE_KEY_HASHES: HASHES,
    READ_KEY_HASHES: `cloud:${sha256(READ_KEY)}`,
    CHAT_KEY_HASHES: CHAT_HASHES,
    CHAT_SEND_KEY_HASHES: `writer:${sha256(SEND_KEY)}`,
    ALLOWED_ADDRS: ADDR,
    MAILBOX_REPO: MAILBOX,
    APP_ID: "4242",
    INSTALLATION_ID: String(100 + worldNo),
    APP_PRIVATE_KEY: privateKey,
    STORE_REPOS: `${ADDR}=${STORE_REPO}@${STORE_BRANCH}`,
    SEND_ONLY_ADDRS: "*",
  };
  const deps = { fetch, now: () => clock.t };
  // `bin/mail take` in one step: the file leaves mail/ and lands in done/ with its Taken-by line.
  function take(url) {
    store.set(url.replace("/contents/mail/", "/contents/done/"), takenText(store.get(url)));
    store.delete(url);
  }
  const installOf = (call) => tokenInstall.get(call.headers.get("authorization"));
  return { env, deps, calls, tokens, installOf, clock, installId: env.INSTALLATION_ID, state, store };
}

/* GET /repos' GraphQL reply: the page of `org.pages` that the request's cursor names. */
function orgGraphQL(org, sent) {
  if (org.fail === "throw") throw new TypeError("fetch failed");
  if (typeof org.fail === "number") return json({ message: "refused" }, org.fail);
  if (org.fail === "no organization") return json({ data: { organization: null } }, 200);
  const asked = JSON.stringify(sent);
  let at = 0;
  for (let i = 1; i < org.pages.length; i++) if (asked.includes(`cursor-${i}`)) at = i;
  const pageInfo = { hasNextPage: at + 1 < org.pages.length, endCursor: `cursor-${at + 1}` };
  const data = { organization: { repositories: { pageInfo, nodes: org.pages[at] } } };
  return json({ data, ...(org.fail === "errors" ? { errors: [{ message: "timeout" }] } : {}) }, 200);
}

/* A request. `key: null` sends no Authorization header; `body: null` sends none; `ifNoneMatch` sends that header. */
function req({ key = KEY, body = GOOD, method = "POST", path = "/send", ifNoneMatch = null } = {}) {
  const headers = { "content-type": "application/json" };
  if (key !== null) headers.authorization = `Bearer ${key}`;
  if (ifNoneMatch !== null) headers["if-none-match"] = ifNoneMatch;
  return new Request(`https://worker.example${path}`, {
    method,
    headers,
    body: body === null ? undefined : JSON.stringify(body),
  });
}
const page = { key: null, body: null, method: "GET", path: "/" };
const formReq = { ...page, path: "/form" };
const run = (w, request, env = w.env) => route(request, env, w.deps);
const puts = (w) => w.calls.filter((c) => c.method === "PUT");
const tokenCalls = (w) => w.calls.filter((c) => c.url.includes("/access_tokens"));
const nonceOf = (csp) => (/script-src[^;]*'nonce-([^']+)'/.exec(csp) || [])[1] ?? null;

/* The file a PUT writes: its path, its branch, and its content decoded from base64 as UTF-8. */
function fileOf(call) {
  const b = JSON.parse(call.body);
  assert.equal(typeof b.content, "string", "PUT has no base64 content");
  return { url: call.url, branch: b.branch, text: Buffer.from(b.content, "base64").toString("utf8") };
}

/* ---------- auth: a refused key never reaches GitHub ---------- */

test("POST /send with no key gets 401", async () => {
  const w = world();
  const res = await run(w, req({ key: null }));
  assert.equal(res.status, 401, "no key: status");
});

test("POST /send with no key makes no upstream call (control)", async () => {
  const w = world();
  await run(w, req({ key: null }));
  assert.equal(w.calls.length, 0, "no key: upstream call count");
});

for (const [label, key] of [["a wrong key", BAD_KEY], ["the read key", READ_KEY]]) {
  test(`POST /send with ${label} gets 401`, async () => {
    const w = world();
    const res = await run(w, req({ key }));
    assert.equal(res.status, 401, `${label}: status`);
  });

  test(`POST /send with ${label} makes no upstream call (control)`, async () => {
    const w = world();
    await run(w, req({ key }));
    assert.equal(w.calls.length, 0, `${label}: upstream call count`);
  });
}

test("no response echoes a device key (control)", async () => {
  const w = world();
  const cases = {
    "no key": req({ key: null }),
    "wrong key": req({ key: BAD_KEY }),
    "refused address": req({ body: { ...GOOD, addr: "repo/other-repo" } }),
    "good key": req(),
    "GET /": req(page),
    "unknown path": req({ method: "GET", path: "/nope", body: null }),
  };
  for (const [label, request] of Object.entries(cases)) {
    const res = await run(w, request);
    const seen = `${await res.text()}\n${JSON.stringify([...res.headers])}`;
    for (const secret of [KEY, OTHER_KEY, BAD_KEY]) assert.ok(!seen.includes(secret), `${label}: a response echoes a device key`);
  }
});

/* ---------- a good send: one PUT, the message text, the App token ---------- */

test("a good key gets 200 with the message id", async () => {
  const w = world();
  const res = await run(w, req());
  assert.equal(res.status, 200, "good key: status");
  assert.equal(JSON.parse(await res.text()).id, "ans-1", "good key: reply id");
});

test("a good key makes exactly one PUT and no GET of the file", async () => {
  const w = world();
  await run(w, req());
  assert.equal(puts(w).length, 1, "good key: PUT count");
  assert.equal(fileReads(w).length, 0, "good key: GET count of the file");
});

test("the PUT goes to the message path on branch mail", async () => {
  const w = world();
  await run(w, req());
  assert.ok(puts(w).length >= 1, "no PUT was made");
  assert.equal(fileOf(puts(w)[0]).url, MESSAGE_PATH, "PUT path");
  assert.equal(JSON.parse(puts(w)[0].body).branch, "mail", "PUT branch");
});

test("the PUT carries the message text, with the body as UTF-8", async () => {
  const w = world();
  await run(w, req());
  assert.ok(puts(w).length >= 1, "no PUT was made");
  assert.equal(fileOf(puts(w)[0]).text, GOOD_TEXT, "message text");
});

/* The record shapes page.html writes, sent as the body text. The Worker does not read them, so a comment keeps the
   commentOnly mark that stops it reading as a pick. */
const AT = "2031-01-01T00:00:00.000Z";
const RECORDS = {
  "a comment": ["q-1", { item: "q-1", n: 7, at: AT, note: "why this one?", choice: "none", label: "comment", commentOnly: true }],
  "a park of an open item": ["q-1", { item: "q-1", n: 7, at: AT, act: "park", note: "later" }],
  "an unpark of a parked line": ["park.line-1", { parked: true, id: "line-1", act: "unpark", ref: "step", note: "", at: AT }],
};

for (const [what, [re, record]] of Object.entries(RECORDS)) {
  test(`the PUT carries the message text of ${what} unchanged, as kind answer`, async () => {
    const w = world();
    const body = JSON.stringify(record);
    await run(w, req({ body: { ...GOOD, re, body } }));
    assert.ok(puts(w).length >= 1, "no PUT was made");
    assert.equal(fileOf(puts(w)[0]).text, `Msg ans-1 from page/phone to ${ADDR} kind answer re ${re} try 1\nReply-to: page/phone\n\n${body}\n`, "message text");
  });
}

/* ---------- ask and read: the other mail kinds ---------- */

/* The two asks page.html sendAsk writes: a new one, and a reply in a thread, which carries the answered ask's id. */
const ASKS = {
  "a new ask": { re: null, record: { id: "ask-1", text: "Can it wait?", at: AT } },
  "a reply in an ask thread": { re: "ask-0", record: { id: "ask-1", text: "Why?", at: AT, re: "ask-0", about: 7 } },
};

/* hooks/mail.open_messages over one file, with its git calls faked: grep answers with the file's first line, as
   `git grep -e "^Msg "` prints it at a tip, and the age log answers with no row. */
const LIST_PY = `
import json, sys
sys.path.insert(0, sys.argv[1])
import mail
a = json.loads(sys.stdin.buffer.read().decode("utf-8"))
def fake(args, env, cache, bound, *rest, **kw):
    return (0, "tip:%s:%s\\n" % (a["path"], a["text"].split("\\n", 1)[0]) if args[0] == "grep" else "", "")
found = mail.open_messages({}, "tip", [a["addr"]], run=fake, grep_bound=1, log_bound=1)
sys.stdout.write(json.dumps(found))
`;
const HOOKS = resolve(dirname(fileURLToPath(import.meta.url)), "../../../hooks");

/* What mail.open_messages lists for the file `mail/<ADDR>/<id>.md` holding `text`. */
function openMessages(id, text) {
  const input = JSON.stringify({ path: `mail/${ADDR}/${id}.md`, addr: ADDR, text });
  const py = spawnSync("python3", ["-I", "-c", LIST_PY, HOOKS], { input, timeout: 20000, encoding: "utf8" });
  assert.equal(py.status, 0, `python3 exited ${py.status}: ${py.stderr}`);
  return JSON.parse(py.stdout);
}

for (const [what, { re, record }] of Object.entries(ASKS)) {
  test(`${what} is written as kind ask, and mail.open_messages lists it as one`, async () => {
    const w = world();
    const body = JSON.stringify(record);
    const res = await run(w, req({ body: { addr: ADDR, id: "ask-1", re, kind: "ask", body } }));
    assert.equal(res.status, 200, "ask: status");
    assert.equal(puts(w).length, 1, "ask: PUT count");
    const { text } = fileOf(puts(w)[0]);
    const listed = openMessages("ask-1", text).map((m) => ({ id: m.id, addr: m.addr, from: m.from, kind: m.kind, re: m.re }));
    assert.deepEqual(listed, [{ id: "ask-1", addr: ADDR, from: "page/phone", kind: "ask", re: re ?? "-" }], "open_messages listing");
    assert.equal(text, `Msg ask-1 from page/phone to ${ADDR} kind ask re ${re ?? "-"} try 1\nReply-to: page/phone\n\n${body}\n`, "message text");
  });
}

const READS = {
  "a read mark on an item": { coll: "items", id: "q-1", dismissed: AT, at: AT },
  "an unread mark on an ask": { coll: "asks", id: "ask-0", dismissed: null, at: "2031-01-02T00:00:00.000Z" },
};

for (const [what, mark] of Object.entries(READS)) {
  test(`${what} is written as kind read, and mail.open_messages lists it as one`, async () => {
    const w = world();
    const res = await run(w, req({ body: { addr: ADDR, id: "read-1", kind: "read", body: JSON.stringify(mark) } }));
    assert.equal(res.status, 200, "read: status");
    assert.equal(puts(w).length, 1, "read: PUT count");
    const { url, text } = fileOf(puts(w)[0]);
    assert.equal(url, `https://api.github.com/repos/${MAILBOX}/contents/mail/${ADDR}/read-1.md`, "read: PUT path");
    const listed = openMessages("read-1", text).map((m) => ({ id: m.id, addr: m.addr, from: m.from, kind: m.kind }));
    assert.deepEqual(listed, [{ id: "read-1", addr: ADDR, from: "page/phone", kind: "read" }], "open_messages listing");
    assert.deepEqual(JSON.parse(text.slice(text.indexOf("\n\n") + 2)), mark, "read: message body");
  });
}

/* A mark reaches only the items and asks collections; capture never writes answers from one. */
const BAD_MARKS = {
  "coll answers": JSON.stringify({ coll: "answers", id: "q-1", dismissed: AT, at: AT }),
  "no coll": JSON.stringify({ id: "q-1", dismissed: AT, at: AT }),
  "a body that is not JSON": "mark q-1 read",
  "a body of JSON null": "null",
  "an unsafe id": JSON.stringify({ coll: "items", id: "../q-1", dismissed: AT, at: AT }),
  "no id": JSON.stringify({ coll: "items", dismissed: AT, at: AT }),
  "no dismissed": JSON.stringify({ coll: "items", id: "q-1", at: AT }),
  "a dismissed time with no zone": JSON.stringify({ coll: "items", id: "q-1", dismissed: "2031-01-01T00:00:00", at: AT }),
  "no at": JSON.stringify({ coll: "items", id: "q-1", dismissed: AT }),
  "an at that is no time": JSON.stringify({ coll: "items", id: "q-1", dismissed: AT, at: "yesterday" }),
};

for (const [what, body] of Object.entries(BAD_MARKS)) {
  test(`a read mark with ${what} gets 400 and makes no upstream call`, async () => {
    const w = world();
    const res = await run(w, req({ body: { addr: ADDR, id: "read-1", kind: "read", body } }));
    assert.equal(res.status, 400, "refused mark: status");
    assert.equal(w.calls.length, 0, "refused mark: upstream call count");
  });
}

/* The undo bodies both checks run: this file, and test_store_write.py for capture's. */
const CASES = JSON.parse(readFileSync(new URL("../tests/undo_cases.json", import.meta.url), "utf8"));
const UNDOS = Object.fromEntries(CASES.good.map(({ what, body }) => [what, body]));
const sendUndo = (w, body) => run(w, req({ body: { addr: ADDR, id: "undo-1", kind: "undo", body } }));

for (const [what, record] of Object.entries(UNDOS)) {
  test(`${what} is written as kind undo, and mail.open_messages lists it as one`, async () => {
    const w = world();
    const res = await sendUndo(w, JSON.stringify(record));
    assert.equal(res.status, 200, "undo mail: status");
    assert.equal(puts(w).length, 1, "undo mail: PUT count");
    const { url, text } = fileOf(puts(w)[0]);
    assert.equal(url, `https://api.github.com/repos/${MAILBOX}/contents/mail/${ADDR}/undo-1.md`, "undo mail: PUT path");
    const listed = openMessages("undo-1", text).map((m) => ({ id: m.id, addr: m.addr, from: m.from, kind: m.kind }));
    assert.deepEqual(listed, [{ id: "undo-1", addr: ADDR, from: "page/phone", kind: "undo" }], "open_messages listing");
    assert.deepEqual(JSON.parse(text.slice(text.indexOf("\n\n") + 2)), record, "undo mail: message body");
  });
}

const UNDO_OK = CASES.good[0].body;
const BAD_UNDOS = {
  ...Object.fromEntries(CASES.bad.map(({ what, body }) => [what, JSON.stringify(body)])),
  // Not objects, so they never reach undo_body: these two stay here.
  "a body that is not JSON": "undo q-1",
  "a body of JSON null": "null",
};

test("the shared undo case file holds rows of all three kinds", () => {
  for (const kind of ["good", "bad", "differ"]) assert.ok(CASES[kind].length > 0, `no ${kind} rows`);
});

/* The named exceptions: the Worker's verdict here, capture's in test_store_write.py. */
for (const { what, takes, body } of CASES.differ) {
  const status = takes === "worker" ? 200 : 400;
  test(`where the Worker and capture differ, an undo with ${what} gets ${status} from the Worker`, async () => {
    const res = await sendUndo(world(), JSON.stringify(body));
    assert.equal(res.status, status, "named exception: status");
  });
}

for (const [what, body] of Object.entries(BAD_UNDOS)) {
  test(`an undo mail with ${what} gets 400 and makes no upstream call`, async () => {
    const control = world();
    assert.equal((await sendUndo(control, JSON.stringify(UNDO_OK))).status, 200, "control, a good undo body: status");
    const w = world();
    const res = await sendUndo(w, body);
    assert.equal(res.status, 400, "refused undo mail: status");
    assert.equal(w.calls.length, 0, "refused undo mail: upstream call count");
  });
}

test("a kind of answer is sent as kind answer (control)", async () => {
  const w = world();
  const res = await run(w, req({ body: { ...GOOD, kind: "answer" } }));
  assert.equal(res.status, 200, "kind answer: status");
  assert.equal(fileOf(puts(w)[0]).text, GOOD_TEXT, "message text");
});

/* A session mailbox kind, a page record that is no mail kind, and the empty string: a phone key must not write any of them. */
for (const kind of ["request", "park", ""]) {
  test(`a kind other than answer, ask, read or undo gets 400 and makes no upstream call: ${JSON.stringify(kind)}`, async () => {
    const w = world();
    const res = await run(w, req({ body: { ...GOOD, kind } }));
    assert.equal(res.status, 400, "refused kind: status");
    assert.equal(w.calls.length, 0, "refused kind: upstream call count");
  });
}

test("from names the device whose key matched", async () => {
  const w = world();
  await run(w, req({ key: OTHER_KEY }));
  assert.ok(puts(w).length >= 1, "no PUT was made");
  assert.match(fileOf(puts(w)[0]).text, /^Msg ans-1 from page\/laptop to /, "from");
});

test("the App token request is a Bearer JWT, RS256, verified by the app's public key", async () => {
  const w = world();
  await run(w, req());
  assert.equal(tokenCalls(w).length, 1, "token request count");
  const auth = tokenCalls(w)[0].headers.get("authorization") || "";
  assert.match(auth, /^Bearer [^.]+\.[^.]+\.[^.]+$/, "token request auth is not a JWT");
  const [h, p, s] = auth.slice(7).split(".");
  assert.equal(JSON.parse(Buffer.from(h, "base64url").toString("utf8")).alg, "RS256", "JWT alg");
  const verify = createVerify("RSA-SHA256");
  verify.update(`${h}.${p}`);
  verify.end();
  assert.ok(verify.verify(publicKey, Buffer.from(s, "base64url")), "JWT signature does not verify with the app key");
});

test("the JWT iss is APP_ID, and its iat and exp bracket the injected clock", async () => {
  const w = world();
  await run(w, req());
  assert.equal(tokenCalls(w).length, 1, "token request count");
  const [, p] = tokenCalls(w)[0].headers.get("authorization").slice(7).split(".");
  const claims = JSON.parse(Buffer.from(p, "base64url").toString("utf8"));
  const now = Math.floor(w.clock.t / 1000);
  assert.equal(String(claims.iss), "4242", "JWT iss");
  assert.ok(claims.iat <= now, "JWT iat is later than the injected now");
  assert.ok(Math.abs(now - claims.iat) <= 600, "JWT iat is not near the injected now");
  assert.ok(claims.exp > now, "JWT exp is not after the injected now");
  assert.ok(claims.exp - claims.iat <= 600, "JWT exp is more than 10 minutes after iat");
});

test("the token request goes to the installation's access_tokens endpoint", async () => {
  const w = world();
  await run(w, req());
  assert.equal(tokenCalls(w).length, 1, "token request count");
  assert.equal(tokenCalls(w)[0].method, "POST", "token request method");
  assert.equal(tokenCalls(w)[0].url, `https://api.github.com/app/installations/${w.installId}/access_tokens`, "token URL");
});

test("the PUT is authorized with the installation token", async () => {
  const w = world();
  await run(w, req());
  assert.ok(puts(w).length >= 1, "no PUT was made");
  assert.equal(puts(w)[0].headers.get("authorization"), `Bearer ${w.tokens[0]}`, "PUT authorization");
});

test("a PKCS#1 key gets 500 that names the openssl pkcs8 conversion", async () => {
  const w = world();
  const res = await run(w, req(), { ...w.env, APP_PRIVATE_KEY: pkcs1Key });
  assert.equal(res.status, 500, "PKCS#1 key: status");
  assert.match(await res.text(), /openssl pkcs8/, "PKCS#1 key: message names the conversion");
});

test("two sends within the token's expiry share one token request", async () => {
  const w = world();
  await run(w, req());
  await run(w, req({ body: { ...GOOD, id: "ans-2" } }));
  assert.equal(tokenCalls(w).length, 1, "token request count");
});

test("a send after the token expires asks for a new token", async () => {
  const w = world();
  await run(w, req());
  w.clock.t += 2 * 3600e3;
  await run(w, req({ body: { ...GOOD, id: "ans-2" } }));
  assert.equal(tokenCalls(w).length, 2, "token request count");
});

/* ---------- refusals of the send: 400 and no PUT ---------- */

test("an address not in ALLOWED_ADDRS gets 400", async () => {
  const w = world();
  const res = await run(w, req({ body: { ...GOOD, addr: "repo/other-repo" } }));
  assert.equal(res.status, 400, "unlisted address: status");
});

test("an address not in ALLOWED_ADDRS makes no PUT (control)", async () => {
  const w = world();
  await run(w, req({ body: { ...GOOD, addr: "repo/other-repo" } }));
  assert.equal(puts(w).length, 0, "unlisted address: PUT count");
});

for (const id of ["../x", "a/../b", "a b", "", "a/b"]) {
  test(`an unsafe id gets 400: ${JSON.stringify(id)}`, async () => {
    const w = world();
    const res = await run(w, req({ body: { ...GOOD, id } }));
    assert.equal(res.status, 400, "unsafe id: status");
  });
}

for (const addr of ["repo/../x", "repo/a b", "/abs"]) {
  test(`an unsafe address gets 400 even when ALLOWED_ADDRS lists it: ${JSON.stringify(addr)}`, async () => {
    const w = world();
    const res = await run(w, req({ body: { ...GOOD, addr } }), { ...w.env, ALLOWED_ADDRS: addr });
    assert.equal(res.status, 400, "unsafe address: status");
  });
}

test("a refused id or address makes no PUT (control)", async () => {
  for (const body of [
    { ...GOOD, id: "../x" },
    { ...GOOD, id: "a b" },
    { ...GOOD, id: "a/b" },
    { ...GOOD, addr: "repo/other-repo" },
    { ...GOOD, addr: "repo/../x" },
  ]) {
    const w = world();
    await run(w, req({ body }), { ...w.env, ALLOWED_ADDRS: `${ADDR},repo/../x` });
    assert.equal(puts(w).length, 0, `refused ${JSON.stringify(body)}: PUT count`);
  }
});

/* ---------- body size: over 64 KB is refused before any upstream call ---------- */

/* The limit counts bytes. The CJK body has 25000 characters, under 64K of them, but about 75 KB of UTF-8. */
const OVER_64_KB = {
  "70 KB of ASCII": "a".repeat(70 * 1024),
  "25000 CJK characters, about 75 KB of UTF-8": "日".repeat(25000),
};
for (const [label, body] of Object.entries(OVER_64_KB)) {
  test(`a body over 64 KB gets 413: ${label}`, async () => {
    const w = world();
    const res = await run(w, req({ body: { ...GOOD, body } }));
    assert.equal(res.status, 413, `${label}: status`);
  });

  test(`a body over 64 KB makes no upstream call: ${label}`, async () => {
    const w = world();
    await run(w, req({ body: { ...GOOD, body } }));
    assert.equal(w.calls.length, 0, `${label}: upstream call count`);
  });
}

test("a body of 60 KB is sent (control)", async () => {
  const w = world();
  const res = await run(w, req({ body: { ...GOOD, body: "a".repeat(60 * 1024) } }));
  assert.equal(res.status, 200, "60 KB body: status");
});

/* ---------- 409 on the PUT: one re-read, one retry, then 503 ---------- */

test("a 409 on the PUT is retried, and the retry's 201 gives 200", async () => {
  const w = world({ puts: [409, 201] });
  const res = await run(w, req());
  assert.equal(res.status, 200, "409 then 201: status");
});

test("a 409 on the PUT makes exactly two PUTs", async () => {
  const w = world({ puts: [409, 201] });
  await run(w, req());
  assert.equal(puts(w).length, 2, "409 then 201: PUT count");
});

test("a 409 is followed by one re-read of the branch, before the retry", async () => {
  const w = world({ puts: [409, 201] });
  await run(w, req());
  const checks = [...w.calls.filter((c) => c.url.includes("/access_tokens") || c.url.includes("/waiting/")), ...repoReads(w)];
  const order = w.calls.filter((c) => !checks.includes(c)).map((c) => c.method);
  assert.deepEqual(order, ["PUT", "GET", "PUT"], "call order after the token request");
});

test("a second 409 gets 503", async () => {
  const w = world({ puts: [409, 409] });
  const res = await run(w, req());
  assert.equal(res.status, 503, "409 then 409: status");
});

test("a second 409 makes no third PUT", async () => {
  const w = world({ puts: [409, 409] });
  await run(w, req());
  assert.equal(puts(w).length, 2, "409 then 409: PUT count");
});

/* ---------- a PUT that fails, and a repeat of the same id ---------- */

/* A PUT whose reply never came, or that answered 502 or 504: the write may have gone through, so the reply names the id
   and says so. */
const UNSURE_PUTS = [
  ["throws after the write may have committed", "throw"],
  ["is answered 502", 502],
  ["is answered 504", 504],
];
for (const [what, reply] of UNSURE_PUTS) {
  test(`a PUT that ${what} gets 502 that names the id and says the send may have gone through`, async () => {
    const w = world({ puts: [reply] });
    const res = await run(w, req());
    const text = await res.text();
    assert.equal(res.status, 502, `PUT ${what}: status`);
    assert.ok(text.includes("ans-1"), `PUT ${what}: text does not name the id`);
    assert.match(text, /may have gone through/, `PUT ${what}: text does not say the send may have gone through`);
  });
}

test("a retry of the same id after a PUT that threw gets 200 with already true, in two PUTs", async () => {
  const w = world({ puts: ["throw"] });
  await run(w, req());
  const res = await run(w, req());
  assert.equal(res.status, 200, "retry after a throw: status");
  assert.deepEqual(JSON.parse(await res.text()), { id: "ans-1", already: true }, "retry after a throw: body");
  assert.equal(puts(w).length, 2, "retry after a throw: PUT count");
});

/* A PUT answered 422 means the path already holds a file. The Worker reads that file back on branch mail, and calls the
   send done only when the file holds the text this send was about to write. */
const HELD = { [MESSAGE_PATH]: GOOD_TEXT };
test("a PUT answered 422 for the same id (the file exists) gets 200 with already true", async () => {
  const w = world({ puts: [422], files: HELD });
  const res = await run(w, req());
  assert.equal(res.status, 200, "422: status");
  assert.deepEqual(JSON.parse(await res.text()), { id: "ans-1", already: true }, "422: body");
  assert.equal(fileReads(w).length, 1, "422: GET count of the file");
  assert.equal(fileReads(w)[0].url, `${MESSAGE_PATH}?ref=mail`, "422: read-back URL");
});

const NOT_THE_SAME = [
  ["holds other text", { [MESSAGE_PATH]: GOOD_TEXT.replace("Ship it", "Hold it") }, {}],
  ["is missing (GET 404)", {}, {}],
  ["cannot be read (GET throws)", HELD, { gets: ["throw"] }],
  ["cannot be read (GET 500)", HELD, { gets: [500] }],
];
for (const [label, files, extra] of NOT_THE_SAME) {
  test(`a PUT answered 422 for the same id, where the branch file ${label}, gets 502 that names the id and says not sent`, async () => {
    const w = world({ puts: [422], files, ...extra });
    const res = await run(w, req());
    const text = await res.text();
    assert.equal(res.status, 502, `422, file ${label}: status`);
    assert.ok(text.includes("ans-1"), `422, file ${label}: text does not name the id`);
    assert.match(text, /not sent/, `422, file ${label}: text does not say not sent`);
  });
}

test("a PUT answered 422 for the same id makes one PUT (control)", async () => {
  const w = world({ puts: [422] });
  await run(w, req());
  assert.equal(puts(w).length, 1, "422: PUT count");
});

test("a second POST with the same id after a 200 gets 200 with already true, in two PUTs", async () => {
  const w = world();
  const first = await run(w, req());
  assert.equal(first.status, 200, "first send: status");
  const second = await run(w, req());
  assert.equal(second.status, 200, "second send, same id: status");
  assert.deepEqual(JSON.parse(await second.text()), { id: "ans-1", already: true }, "second send, same id: body");
  assert.equal(puts(w).length, 2, "second send, same id: PUT count");
});

for (const status of [401, 403]) {
  test(`a PUT answered ${status} gets 502 with the status in the text and no key echoed`, async () => {
    const w = world({ puts: [status] });
    const res = await run(w, req());
    const text = await res.text();
    assert.equal(res.status, 502, `PUT ${status}: status`);
    assert.ok(text.includes(String(status)), `PUT ${status}: text does not carry the status`);
    for (const secret of [KEY, "ghs_test_1"]) assert.ok(!text.includes(secret), `PUT ${status}: a response echoes a key`);
  });
}

/* ---------- GET /: the page ---------- */

const CONFIG_BLOCK = /<script type="application\/json" id="hostConfig"[^>]*>([^<]*)<\/script>\n?/;
const cspOf = (res) => Object.fromEntries((res.headers.get("content-security-policy") || "").split(";").map((d) => d.trim().split(/\s+/)).map(([name, ...rest]) => [name, rest]));
const getPage = async (w, path = "/", env = w.env) => {
  const res = await run(w, req({ ...page, path }), env);
  return { res, text: await res.text() };
};
/* The served text with the config block and any nonce on a JSON block taken out. What is left must hold the file, with
   the nonce on its executable tags. */
const fileIn = (text) => text.replace(CONFIG_BLOCK, "").replace(/(<script type="application\/json"[^>]*?) nonce="[^"]*"/g, "$1");
const withNonce = (file, nonce) => file.replace(/^<script>$/gm, () => `<script nonce="${nonce}">`);

test("GET / serves page.html of branch stable, with a doctype and the address's config block before its first script", async () => {
  const w = world();
  const { res, text } = await getPage(w);
  assert.deepEqual(w.calls.map((c) => c.url), [PAGE_URL], "GET /: the upstream calls are not the one raw read of page.html");
  const [read] = w.calls;
  assert.equal(read.headers.get("authorization"), null, "GET /: the raw read carries an authorization header");
  assert.notEqual(read.cache, "no-store", "GET /: the raw read overrides the upstream's cache headers");
  assert.deepEqual([read.cf?.cacheTtl, read.cf?.cacheTtlByStatus], [undefined, undefined], "GET /: the raw read sets its own cache time");
  assert.ok(text.includes("<p>between</p>"), "GET /: the reply does not hold the page file");
  assert.equal(res.status, 200, "GET /: status");
  assert.match(res.headers.get("content-type") || "", /text\/html;\s*charset=utf-8/i, "GET /: content-type");
  assert.equal(res.headers.get("cache-control"), "no-store", "GET /: cache-control");
  assert.match(text, /^<!doctype html>/i, "GET /: no doctype first");
  // page.html has no viewport meta of its own: the artifact host adds it (tests/host-wrapper.txt), so the Worker must.
  assert.match(text, /<meta name="?viewport"? content="width=device-width,\s*initial-scale=1,\s*viewport-fit=cover"/i, "GET /: no viewport meta, so a phone lays the page out at desktop width");
  const block = CONFIG_BLOCK.exec(text);
  assert.ok(block, "GET /: no hostConfig block");
  const { fileMax, ...named } = JSON.parse(block[1]); // fileMax is the /file cases' claim
  assert.deepEqual(named, { addr: ADDR }, "GET /: the config block's content");
  assert.ok(block.index < text.indexOf('id="designData"'), "GET /: the config block is not before the page's scripts");
  w.state.page = PAGE_FIXTURE.replace("between", "edited");
  w.clock.t += DAY;
  assert.ok((await getPage(w)).text.includes("<p>edited</p>"), "GET /: a page edit on stable is not served a day later");
});

test("GET / puts the page under the same base style as tests/host-wrapper.txt", async () => {
  const wrapper = readFileSync(resolve(dirname(fileURLToPath(import.meta.url)), "../tests/host-wrapper.txt"), "utf8");
  const styleOf = (html) => (/<style>([\s\S]*?)<\/style>/.exec(html) || [])[1];
  const want = styleOf(wrapper);
  assert.ok(want, "setup: tests/host-wrapper.txt holds no style");
  // The first style of the reply is the one the Worker adds before the file.
  const { text } = await getPage(world());
  assert.equal(styleOf(text), want, "GET /: the style is not the one in tests/host-wrapper.txt");
});

test("GET / puts the CSP's nonce on the page's two real script tags, and on no script tag inside a string or comment", async () => {
  const w = world();
  const { res, text } = await getPage(w);
  const nonce = nonceOf(res.headers.get("content-security-policy") || "");
  assert.ok(text.includes("<p>between</p>"), "GET /: the reply does not hold the page file");
  assert.ok(nonce, "GET /: no script nonce in the CSP");
  // The fixture's third `<script>` line is inside a template literal, so only the two real tags are named here.
  const want = PAGE_FIXTURE.replace("<script>\nconst a", `<script nonce="${nonce}">\nconst a`).replace("<script>\nconst e", `<script nonce="${nonce}">\nconst e`);
  assert.ok(fileIn(text).includes(want), "GET /: the file is changed somewhere other than its two real script tags");
});

test("GET / serves the real page.html unchanged but for the nonce on its two script tags", async () => {
  const w = world();
  const real = readFileSync(resolve(dirname(fileURLToPath(import.meta.url)), "../page.html"), "utf8");
  assert.equal((real.match(/^<script>$/gm) || []).length, 2, "setup: page.html no longer has two bare script lines");
  w.state.page = real;
  const { res, text } = await getPage(w);
  const nonce = nonceOf(res.headers.get("content-security-policy") || "");
  assert.ok(fileIn(text).includes(withNonce(real, nonce)), "GET /: the served page is not page.html with a nonce on its two script tags");
});

test("GET / sends a policy that lets only nonce'd scripts run and keeps the key on this origin, with a new nonce each load", async () => {
  const w = world();
  const { res, text } = await getPage(w);
  assert.ok(text.includes("<p>between</p>"), "GET /: the reply does not hold the page file");
  const csp = cspOf(res);
  const nonce = nonceOf(res.headers.get("content-security-policy") || "");
  assert.deepEqual(csp["script-src"], [`'nonce-${nonce}'`], "GET /: script-src allows more than the nonce");
  assert.deepEqual(csp["connect-src"], ["'self'"], "GET /: connect-src");
  // A file of an ask is fetched with the key and shown from an object URL (page item 1465 a).
  assert.deepEqual(csp["img-src"], ["data:", "blob:"], "GET /: img-src");
  assert.deepEqual(csp["media-src"], ["blob:"], "GET /: media-src");
  assert.deepEqual(csp["default-src"], ["'none'"], "GET /: default-src");
  assert.deepEqual(csp["base-uri"], ["'none'"], "GET /: base-uri");
  assert.deepEqual(csp["form-action"], ["'none'"], "GET /: form-action");
  assert.deepEqual(csp["frame-ancestors"], ["'none'"], "GET /: frame-ancestors");
  const again = nonceOf((await getPage(w)).res.headers.get("content-security-policy") || "");
  assert.notEqual(again, nonce, "GET /: two loads share one nonce");
});

test("GET / needs no key and its HTML holds no key, token or secret", async () => {
  const w = world();
  const { res, text } = await getPage(w);
  assert.ok(text.includes("<p>between</p>"), "GET /: the reply does not hold the page file");
  assert.equal(res.status, 200, "GET / with no key: status");
  const secrets = { "a device key": KEY, "a device key hash": sha256(KEY), "the installation token": "ghs_test_1", "the App key": privateKey.split("\n")[1] };
  for (const [what, secret] of Object.entries(secrets)) assert.ok(!text.includes(secret), `GET /: the HTML holds ${what}`);
});

test("GET /?addr= names that listed address in the config block, and with none the first listed", async () => {
  const w = world();
  const env = { ...w.env, ALLOWED_ADDRS: `${ADDR},repo/second` };
  const block = async (path) => {
    const { fileMax, ...named } = JSON.parse((CONFIG_BLOCK.exec((await getPage(w, path, env)).text) || [])[1] || "{}");
    return named;
  };
  assert.deepEqual(await block("/?addr=repo%2Fsecond"), { addr: "repo/second" }, "GET /?addr=repo/second: the config block");
  assert.deepEqual(await block("/"), { addr: ADDR }, "GET /: the config block with no addr");
});

for (const [what, addr] of [["an address outside ALLOWED_ADDRS", "repo/other"], ["an address that climbs out", "repo/.."]]) {
  test(`GET /?addr= of ${what} gets 400 and reads nothing`, async () => {
    const w = world();
    const env = { ...w.env, ALLOWED_ADDRS: `${ADDR},repo/..` };
    const { res, text } = await getPage(w, `/?addr=${encodeURIComponent(addr)}`, env);
    assert.equal(res.status, 400, `GET / for ${what}: status`);
    assert.match(text, /address not allowed/, `GET / for ${what}: the reply does not say the address is refused`);
    assert.equal(w.calls.length, 0, `GET / for ${what}: an upstream call was made`);
  });
}

for (const [what, set] of [
  ["answered 404", { pageFails: 404 }],
  ["answered 429", { pageFails: 429 }],
  ["answered 500", { pageFails: 500 }],
  ["answered 503", { pageFails: 503 }],
  ["that throws", { pageFails: "throw" }],
  ["of an empty file", { page: "" }],
  ["of a file with no script tag to put the config block before", { page: '<meta charset="utf-8">\n<p>half a page</p>\n' }],
]) {
  test(`GET / on a page read ${what} gets 502 with a plain message`, async () => {
    const w = world();
    Object.assign(w.state, set);
    const { res, text } = await getPage(w);
    assert.ok(w.calls.some((c) => c.url === PAGE_URL), `GET / on a page read ${what}: the raw host was not asked`);
    assert.equal(res.status, 502, `GET / on a page read ${what}: status`);
    assert.ok(text.trim(), `GET / on a page read ${what}: a blank reply`);
    assert.match(text, /page/i, `GET / on a page read ${what}: the message does not name the page`);
    for (const secret of ["ghs_test_1", "half a page", "upstream says no"]) assert.ok(!text.includes(secret), `GET / on a page read ${what}: the reply holds ${secret}`);
    assert.equal((await run(w, req())).status, 200, `POST /send after a page read ${what}: status`);
    assert.equal((await run(w, req({ method: "GET", body: null, path: `/state?addr=${encodeURIComponent(ADDR)}` }))).status, 200, `GET /state after a page read ${what}: status`);
  });
}

for (const [what, app] of [
  ["no App config", { APP_ID: undefined, INSTALLATION_ID: undefined, APP_PRIVATE_KEY: undefined }],
  ["an App key that cannot be read", { APP_PRIVATE_KEY: "not a key" }],
]) {
  test(`GET / on a Worker with ${what} still serves the page and tells a keyless caller nothing of the config`, async () => {
    const w = world();
    const { res, text } = await getPage(w, "/", { ...w.env, ...app });
    assert.doesNotMatch(text, /APP_PRIVATE_KEY|PKCS/, `GET / with ${what}: the reply holds the config's error text`);
    assert.equal(res.status, 200, `GET / with ${what}: status`);
    assert.ok(text.includes("<p>between</p>"), `GET / with ${what}: the reply does not hold the page file`);
  });
}

/* ---------- page.html's own markup: nothing the served policy blocks ---------- */

/* Python's HTML tokenizer reads the markup, so a comment, a script or style body and a quoted value are never read as
   tags. It prints the ids it saw, and each `tag attribute` that is an inline handler or a javascript: link. Markup that a
   script builds from strings is not read. */
const INLINE_PY = `
import html.parser, json, re, sys
ids, hits = [], []
class Scan(html.parser.HTMLParser):
    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            url = re.sub("[\\x00-\\x20]", "", value or "").lower()
            if name == "id":
                ids.append(value)
            if re.match("on[a-z]", name) or (name in ("href", "src", "action", "formaction", "xlink:href") and url.startswith("javascript:")):
                hits.append(tag + " " + name)
scan = Scan(convert_charrefs=True)
scan.feed(sys.stdin.read())
scan.close()
print(json.dumps({"ids": ids, "hits": hits}))
`;
function inlineScan(markup) {
  const py = spawnSync("python3", ["-I", "-c", INLINE_PY], { input: markup, timeout: 20000, encoding: "utf8", maxBuffer: 1 << 24 });
  assert.equal(py.status, 0, `python3 exited ${py.status}: ${py.stderr}`);
  return JSON.parse(py.stdout);
}

test("the inline-handler scan finds handlers and javascript: links in markup, and none in comments, strings or text", () => {
  const markup = `<p>Don't</p>
<!-- <i onclick="a()"> -->
<script>
const a = '<i onclick="a()">', b = "/*", c = "// <a href='javascript:a()'>";
const t = \`
<i onclick="a()">
\`;
</script>
<style>.a::after{content:"<i onclick=a()>"}</style>
<p>write onclick="a()" or href="javascript:a()"</p>
<i title="<i onclick=a()>" data-on="1">/* // #</i>
<button ONCLICK="a()"></button>
<img src=x onerror=a()>
<a href=" JavaScript:a()">x</a>
<form action="java&#9;script&#58;a()"></form>
`;
  assert.deepEqual(inlineScan(markup).hits, ["button onclick", "img onerror", "a href", "form action"]);
});

test("page.html's markup holds no inline handler and no javascript: link, which the served policy blocks", () => {
  const { ids, hits } = inlineScan(readFileSync(resolve(dirname(fileURLToPath(import.meta.url)), "../page.html"), "utf8"));
  assert.ok(ids.includes("askForm"), "setup: the scan did not reach page.html's ask form");
  assert.deepEqual(hits, [], "page.html's markup holds an inline handler or a javascript: link");
});

/* ---------- GET /form: the bare form, its CSP and its nonce ---------- */

test("GET /form returns status 200", async () => {
  const w = world();
  const res = await run(w, req(formReq));
  assert.equal(res.status, 200, "GET /form: status");
});

test("GET /form returns an HTML page", async () => {
  const w = world();
  const res = await run(w, req(formReq));
  assert.match(res.headers.get("content-type") || "", /text\/html/, "GET /form: content-type");
});

test("GET /form sends a CSP with connect-src 'self'", async () => {
  const w = world();
  const res = await run(w, req(formReq));
  assert.match(res.headers.get("content-security-policy") || "", /connect-src 'self'/, "GET /form: CSP connect-src");
});

test("GET /form puts a script nonce in the CSP", async () => {
  const w = world();
  const res = await run(w, req(formReq));
  assert.ok(nonceOf(res.headers.get("content-security-policy") || ""), "GET /form: CSP script-src nonce");
});

test("GET /form gives each load its own nonce", async () => {
  const w = world();
  const first = nonceOf((await run(w, req(formReq))).headers.get("content-security-policy") || "");
  const second = nonceOf((await run(w, req(formReq))).headers.get("content-security-policy") || "");
  assert.ok(first && second, "GET /form: nonce missing from a load");
  assert.notEqual(first, second, "GET /form: two loads share one nonce");
});

test("every script tag in GET /form carries the page's nonce (control)", async () => {
  const w = world();
  const res = await run(w, req(formReq));
  const nonce = nonceOf(res.headers.get("content-security-policy") || "");
  const tags = (await res.text()).match(/<script\b[^>]*>/gi) || [];
  assert.ok(tags.length, "GET /form: no script tag in the reply");
  for (const tag of tags) assert.ok(nonce && tag.includes(`nonce="${nonce}"`), `script tag without the page nonce: ${tag}`);
});

/* ---------- any other path or method ---------- */

test("GET /nope gets 404", async () => {
  const w = world();
  const res = await run(w, req({ method: "GET", path: "/nope", body: null }));
  assert.equal(res.status, 404, "unknown path: status");
});

test("GET /send gets 405", async () => {
  const w = world();
  const res = await run(w, req({ method: "GET", body: null }));
  assert.equal(res.status, 405, "GET /send: status");
});

/* ---------- GET /form: the bare form keeps one id per answer until a 200 ---------- */

/* The form's script, from the GET /form body, run in node:vm against a fake DOM and a scripted fetch. A reply is a status,
   or "throw" for a fetch that rejects. `sent` holds each body the script posted; submit() resolves once that send has
   settled. This runs the served script, so it proves the form's id policy, not the browser's DOM. */
async function bareForm(replies) {
  const html = await (await run(world(), req(formReq))).text();
  const script = (/<script nonce="[^"]+">([\s\S]*?)<\/script>/.exec(html) || [])[1];
  assert.ok(script, "GET /form: no nonce'd script to run");
  const els = {
    f: { listeners: {}, addEventListener(type, fn) { this.listeners[type] = fn; } },
    key: { value: KEY, textContent: "" },
    addr: { value: ADDR, textContent: "" },
    re: { value: "", textContent: "" },
    body: { value: "Ship it", textContent: "" },
    out: { value: "", textContent: "" },
  };
  const sent = [];
  let uuids = 0;
  const sandbox = {
    document: { getElementById: (id) => els[id] ?? null },
    crypto: { randomUUID: () => `uuid${++uuids}` },
    Date: { now: () => BASE },
    fetch: async (_url, init) => {
      sent.push(JSON.parse(init.body));
      const reply = replies.shift();
      if (reply === "throw") throw new TypeError("fetch failed");
      return { ok: reply === 200, status: reply, text: async () => "refused" };
    },
  };
  try {
    runInNewContext(script, sandbox);
  } catch (err) {
    assert.fail(`GET /form: the form's script did not load in the fake DOM: ${err.message}`);
  }
  assert.ok(els.f.listeners.submit, "GET /form: the form's script registers no submit handler");
  return {
    sent,
    submit: async () => {
      try {
        await els.f.listeners.submit({ preventDefault() {} });
      } catch (err) {
        assert.fail(`the form's submit handler threw: ${err.message}`);
      }
    },
  };
}

for (const failure of [502, "throw"]) {
  test(`a submit after a failed send (${failure}) carries the id of that send, not a new one`, async () => {
    const form = await bareForm([failure, 200]);
    await form.submit();
    await form.submit();
    assert.equal(form.sent.length, 2, "submits posted");
    assert.equal(form.sent[1].id, form.sent[0].id, "id of the send after a failed one");
  });
}

test("a submit after a 200 carries a new id (control)", async () => {
  const form = await bareForm([200, 200]);
  await form.submit();
  await form.submit();
  assert.equal(form.sent.length, 2, "submits posted");
  assert.notEqual(form.sent[1].id, form.sent[0].id, "id of the send after a 200");
});

/* ---------- GET /state and GET /status: the device key first, then the reads ---------- */

/* Each case first asserts that the request reached the route (its status), then asserts the claim. */
const READ_ROUTES = ["/state", "/status"];
const subrequests = (w) => w.calls.length;
/* The store file reads a route made, wherever it sent them. */
const storeCalls = (w) => w.calls.filter((c) => c.url.includes("/waiting/"));
/* The one store read of `kind` is the Contents API's, on the store branch, with the App's token, raw and uncached. */
function assertStoreRead(w, kind, route) {
  assert.deepEqual(storeCalls(w).map((c) => c.url), [storeUrl(kind)], `GET ${route}: ${kind} file read URL`);
  const [read] = storeCalls(w);
  assert.equal(read.headers.get("authorization"), `Bearer ${w.tokens[0]}`, `GET ${route}: ${kind} read authorization`);
  assert.equal(read.headers.get("accept"), RAW_TYPE, `GET ${route}: ${kind} read accept`);
  assert.equal(read.cache, "no-store", `GET ${route}: ${kind} read cache mode`);
}
/* The GET /repos/{owner}/{repo} calls. */
const repoReads = (w, repo = "[^/]+/[^/?]+") => w.calls.filter((c) => c.method === "GET" && new RegExp(`^https://api\\.github\\.com/repos/${repo}$`).test(c.url));
const graphQL = (w) => w.calls.filter((c) => c.url === GRAPHQL && c.method === "POST");
const etagOf = (res) => res.headers.get("etag") || "";
/* The store file each route serves, and a changed copy of the view: /state's ETag must move when its body does. */
const BODY_OF = { "/state": "view", "/status": "status" };
const CHANGED_VIEW = VIEW.replace("answer", "question");
/* A GET of a read route for one address, as the page sends it: the address in the query, percent-encoded. */
function readReq({ route = "/state", addr = ADDR, key = KEY, ifNoneMatch = null } = {}) {
  const id = { "/mail": "&id=ans-1", "/design": "&item=q-1&design=m1" }[route] || "";
  return req({ key, body: null, method: "GET", path: `${route}?addr=${encodeURIComponent(addr)}${id}`, ifNoneMatch });
}

/* A world whose view names the good design, so GET /design with a good key has a mockup to serve. */
function designWorld(view = designView()) {
  const w = world();
  w.state.view = view;
  return w;
}

/* The key, address and header rules hold for every GET read route; the ETag rules only for /state. */
for (const route of [...READ_ROUTES, "/mail", "/design", "/live"]) {
  const cacheControl = route === "/design" ? "private, no-cache" : "no-store";
  for (const [label, key, extra = {}] of [
    ["no key", null],
    ["a wrong key", BAD_KEY],
    ["the read key with READ_KEY_HASHES unset", READ_KEY, { READ_KEY_HASHES: undefined }],
    ["the read key with READ_KEY_HASHES empty", READ_KEY, { READ_KEY_HASHES: "" }],
  ]) {
    test(`GET ${route} with ${label} gets 401`, async () => {
      const w = world();
      const res = await run(w, readReq({ route, key }), { ...w.env, ...extra });
      assert.equal(res.status, 401, `GET ${route}, ${label}: status`);
    });

    test(`GET ${route} with ${label} makes no upstream call or read`, async () => {
      const w = world();
      const res = await run(w, readReq({ route, key }), { ...w.env, ...extra });
      assert.equal(res.status, 401, `GET ${route}, ${label}: status`);
      assert.equal(subrequests(w), 0, `GET ${route}, ${label}: subrequest count`);
    });
  }

  test(`GET ${route} for an address outside ALLOWED_ADDRS gets 400`, async () => {
    const w = world();
    const res = await run(w, readReq({ route, addr: "repo/other-repo" }));
    assert.equal(res.status, 400, `GET ${route}, unlisted address: status`);
  });

  test(`GET ${route} for an address outside ALLOWED_ADDRS makes no upstream call or read`, async () => {
    const w = world();
    const res = await run(w, readReq({ route, addr: "repo/other-repo" }));
    assert.equal(res.status, 400, `GET ${route}, unlisted address: status`);
    assert.equal(subrequests(w), 0, `GET ${route}, unlisted address: subrequest count`);
  });

  test(`GET ${route} for an unsafe address the config lists gets 400 and makes no upstream call or read`, async () => {
    const w = world();
    const addr = "repo/../x";
    const res = await run(w, readReq({ route, addr }), { ...w.env, ALLOWED_ADDRS: addr });
    assert.equal(res.status, 400, `GET ${route}, unsafe address: status`);
    assert.equal(subrequests(w), 0, `GET ${route}, unsafe address: subrequest count`);
  });

  test(`GET ${route} echoes no device key or App token`, async () => {
    const w = designWorld();
    const res = await run(w, readReq({ route }));
    assert.equal(res.status, 200, `GET ${route}, good key: status`);
    const seen = `${await res.text()}\n${JSON.stringify([...res.headers])}`;
    for (const secret of [KEY, OTHER_KEY, BAD_KEY, "ghs_test_1"]) {
      assert.ok(!seen.includes(secret), `GET ${route}: a response echoes a key`);
    }
  });

  test(`GET ${route} sends Cache-Control ${cacheControl}, X-Content-Type-Options nosniff, and no CORS header`, async () => {
    const w = designWorld();
    const res = await run(w, readReq({ route }));
    assert.equal(res.status, 200, `GET ${route}: status`);
    assert.equal(res.headers.get("cache-control"), cacheControl, `GET ${route}: cache-control`);
    assert.equal(res.headers.get("x-content-type-options"), "nosniff", `GET ${route}: x-content-type-options`);
    const cors = [...res.headers.keys()].filter((k) => k.startsWith("access-control-"));
    assert.deepEqual(cors, [], `GET ${route}: CORS headers`);
  });

}

for (const route of ["/state"]) {
  test(`GET ${route} gives a quoted ETag`, async () => {
    const w = world();
    const res = await run(w, readReq({ route }));
    assert.equal(res.status, 200, `GET ${route}: status`);
    assert.match(etagOf(res), /^"[^"]+"$/, `GET ${route}: ETag`);
  });

  test(`GET ${route} gives the same ETag on a repeat read with nothing changed`, async () => {
    const w = world();
    const first = await run(w, readReq({ route }));
    assert.equal(first.status, 200, `GET ${route}, first read: status`);
    const second = await run(w, readReq({ route }));
    assert.equal(second.status, 200, `GET ${route}, repeat read: status`);
    assert.equal(etagOf(second), etagOf(first), `GET ${route}: ETag of a repeat read`);
  });

  test(`GET ${route} with If-None-Match equal to its ETag gets 304 with an empty body`, async () => {
    const w = world();
    const first = await run(w, readReq({ route }));
    assert.equal(first.status, 200, `GET ${route}, first read: status`);
    const etag = etagOf(first);
    assert.ok(etag, `GET ${route}, first read: no ETag to send back`);
    const again = await run(w, readReq({ route, ifNoneMatch: etag }));
    assert.equal(again.status, 304, `GET ${route}, repeat with If-None-Match: status`);
    assert.equal(await again.text(), "", `GET ${route}, repeat with If-None-Match: body`);
  });

  test(`GET ${route}'s ETag changes when its body changes`, async () => {
    const w = world();
    const first = await run(w, readReq({ route }));
    assert.equal(first.status, 200, `GET ${route}, first read: status`);
    w.state.view = CHANGED_VIEW;
    const second = await run(w, readReq({ route }));
    assert.equal(second.status, 200, `GET ${route}, after a change: status`);
    assert.notEqual(etagOf(second), etagOf(first), `GET ${route}: ETag after its body changed`);
  });

  test(`GET ${route} with an ETag from before its body changed gets 200 with the new body`, async () => {
    const w = world();
    const first = await run(w, readReq({ route }));
    assert.equal(first.status, 200, `GET ${route}, first read: status`);
    const stale = etagOf(first);
    w.state.view = CHANGED_VIEW;
    const second = await run(w, readReq({ route, ifNoneMatch: stale }));
    assert.equal(second.status, 200, `GET ${route}, stale ETag: status`);
    assert.ok((await second.text()).includes(CHANGED_VIEW), `GET ${route}, stale ETag: body does not carry the new bytes`);
  });
}

/* ---------- GET /design: one mockup of one item, at the commit its entry names ---------- */

/* A GET of /design as the page sends it; `item: null` or `design: null` leaves that parameter out. */
function designReq({ item = "q-1", design = "m1", commit = null, key = KEY, ifNoneMatch = null } = {}) {
  const query = Object.entries({ addr: ADDR, item, design, commit })
    .filter(([, v]) => v !== null)
    .map(([k, v]) => `${k}=${encodeURIComponent(v)}`)
    .join("&");
  return req({ key, body: null, method: "GET", path: `/design?${query}`, ifNoneMatch });
}
/* The calls that are neither the token request nor the view read: the mockup reads, wherever they went. */
const fileCalls = (w) => w.calls.filter((c) => !c.url.includes("/access_tokens") && c.url !== storeUrl("view"));

/* The good design is served in this world first, so a 404 after it is a refusal and not a missing route. */
async function assertRefused(w, params, label) {
  const good = await run(w, designReq());
  assert.equal(good.status, 200, `control, the good design beside ${label}: status`);
  w.calls.length = 0;
  const res = await run(w, designReq(params));
  assert.equal(res.status, 404, `${label}: status`);
  const { error } = JSON.parse(await res.text());
  assert.ok(typeof error === "string" && error !== "", `${label}: no reason in the reply`);
  assert.deepEqual(fileCalls(w).map((c) => c.url), [], `${label}: a file was read`);
}

test("GET /design with a good key gets 200 with the mockup's bytes as text/plain", async () => {
  const w = designWorld();
  const res = await run(w, designReq());
  assert.equal(res.status, 200, "GET /design: status");
  assert.equal(await res.text(), MOCKUP, "GET /design: body");
  assert.equal(res.headers.get("content-type"), "text/plain; charset=utf-8", "GET /design: content-type");
  assert.match(etagOf(res), /^"[^"]+"$/, "GET /design: ETag");
});

test("GET /design reads the view, then the file at its commit through the Contents API with the App token", async () => {
  const w = designWorld();
  const res = await run(w, designReq());
  assert.equal(res.status, 200, "GET /design: status");
  assertStoreRead(w, "view", "/design");
  assert.deepEqual(fileCalls(w).map((c) => c.url), [mockupUrl()], "GET /design: file read URL");
  const [read] = fileCalls(w);
  assert.equal(read.headers.get("authorization"), `Bearer ${w.tokens[0]}`, "GET /design: file read authorization");
  assert.equal(read.headers.get("accept"), RAW_TYPE, "GET /design: file read accept");
});

test("GET /design makes three subrequests: the token, the view and the file", async () => {
  const w = designWorld();
  const res = await run(w, designReq());
  assert.equal(res.status, 200, "GET /design: status");
  assert.equal(subrequests(w), 3, "GET /design: subrequest count");
});

/* The item and design ids. Each `stored` id is in the view with a good file and commit, so only the id rule refuses it. */
const storedItem = { designs: [GOOD_DESIGN] };
const ID_VIEW = designView(
  ["a b", ".m1", "a/b"].map((slug) => ({ ...GOOD_DESIGN, slug })),
  { "a b": storedItem, ".q": storedItem, "a/b": storedItem },
);
for (const [label, params] of [
  ["no item parameter", { item: null }],
  ["no design parameter", { design: null }],
  ["an item the view does not hold", { item: "q-9" }],
  ["a design the item does not carry", { design: "m9" }],
  ...["constructor", "__proto__", "toString", "", "a b", ".q", "a/b"].map((item) => [`item id ${JSON.stringify(item)}`, { item }]),
  ...["constructor", "__proto__", "", "a b", ".m1", "a/b"].map((design) => [`design id ${JSON.stringify(design)}`, { design }]),
]) {
  test(`GET /design with ${label} gets 404 and reads no file`, async () => {
    await assertRefused(designWorld(ID_VIEW), params, label);
  });
}

/* Items that do not hold the real shape, a list of {slug, file, commit} under `designs`. */
for (const [label, item] of [
  ["an item that names a design on an option only", { options: [{ key: "a", design: "m1" }] }],
  ["designs keyed by slug, not a list", { designs: { m1: GOOD_DESIGN } }],
  ["designs null", { designs: null }],
  ["an item that is null", null],
]) {
  test(`GET /design on ${label} gets 404 and reads no file`, async () => {
    await assertRefused(designWorld(designView([], { "q-2": item })), { item: "q-2" }, label);
  });
}

const badEntry = (fields) => designWorld(designView([{ ...GOOD_DESIGN, slug: "bad", ...fields }]));
for (const file of [
  undefined,
  7,
  "",
  "/docs/design/a.html",
  "docs//a.html",
  "docs/./a.html",
  "./a.html",
  "docs/../a.html",
  "../a.html",
  "docs/design/",
  "docs/design/a.md",
  "docs/design/a.html/b",
  "docs/design/a.html?ref=main",
  "docs/design/a#b.html",
  "docs/design/%2e%2e/a.html",
  "docs\\design\\a.html",
  "https://example.com/a.html",
]) {
  const label = `an entry whose file is ${JSON.stringify(file) ?? "missing"}`;
  test(`GET /design on ${label} gets 404 and reads no file`, async () => {
    await assertRefused(badEntry({ file }), { design: "bad" }, label);
  });
}

for (const commit of [undefined, null, "", "main", "HEAD", COMMIT.slice(1), `${COMMIT}0`, `g${COMMIT.slice(1)}`, `${COMMIT}&x=1`, [COMMIT]]) {
  const label = `an entry whose commit is ${JSON.stringify(commit) ?? "missing"}`;
  test(`GET /design on ${label} gets 404 and reads no file`, async () => {
    await assertRefused(badEntry({ commit }), { design: "bad" }, label);
  });
}

/* A failed read answers as the other read routes do: 502 with a reason, never an empty 200. */
for (const [label, fail] of [
  ["a mockup missing at its commit", (w) => (w.state.mockups = {})],
  ["a file read GitHub answers 500", (w) => (w.state.mockupFails = 500)],
  ["a file read GitHub answers 401", (w) => (w.state.mockupFails = 401)],
  ["a file read that throws", (w) => (w.state.mockupFails = "throw")],
  ["a view read GitHub answers 500", (w) => (w.state.viewFails = 500)],
  ["a view read GitHub answers 401", (w) => (w.state.viewFails = 401)],
  ["a view that is not JSON", (w) => (w.state.view = "{")],
]) {
  test(`GET /design on ${label} gets 502 with a reason`, async () => {
    const w = designWorld();
    fail(w);
    const res = await run(w, designReq());
    assert.equal(res.status, 502, `${label}: status`);
    const { error } = JSON.parse(await res.text());
    assert.ok(typeof error === "string" && error !== "", `${label}: no reason in the reply`);
  });
}

test("GET /design asks for a new App token after a file read answered 401", async () => {
  const w = designWorld();
  w.state.mockupFails = 401;
  assert.equal((await run(w, designReq())).status, 502, "file read answered 401: status");
  w.state.mockupFails = false;
  assert.equal((await run(w, designReq())).status, 200, "the next request: status");
  assert.equal(tokenCalls(w).length, 2, "token requests after a 401");
});

test("GET /design with If-None-Match equal to its ETag gets 304 with an empty body", async () => {
  const w = designWorld();
  const first = await run(w, designReq());
  assert.equal(first.status, 200, "first read: status");
  const etag = etagOf(first);
  const again = await run(w, designReq({ ifNoneMatch: etag }));
  assert.equal(again.status, 304, "repeat with If-None-Match: status");
  assert.equal(await again.text(), "", "repeat with If-None-Match: body");
  assert.equal(etagOf(again), etag, "repeat with If-None-Match: ETag");
});

test("GET /design with a wrong key and a matching If-None-Match gets 401, not 304, and reads nothing", async () => {
  const w = designWorld();
  const first = await run(w, designReq());
  assert.equal(first.status, 200, "first read: status");
  w.calls.length = 0;
  const res = await run(w, designReq({ key: BAD_KEY, ifNoneMatch: etagOf(first) }));
  assert.equal(res.status, 401, "wrong key with a matching ETag: status");
  assert.equal(subrequests(w), 0, "wrong key with a matching ETag: subrequest count");
});

for (const [label, changed, file, commit] of [
  ["commit", { commit: OTHER_COMMIT }, MOCKUP_FILE, OTHER_COMMIT],
  ["file", { file: "docs/design/other.html" }, "docs/design/other.html", COMMIT],
]) {
  test(`GET /design with an ETag from before its entry's ${label} changed gets 200 with a new ETag`, async () => {
    const w = designWorld();
    const first = await run(w, designReq());
    assert.equal(first.status, 200, "first read: status");
    w.state.view = JSON.stringify({ v: 1, items: { "q-1": { designs: [{ ...GOOD_DESIGN, ...changed }] } } });
    w.state.mockups[`${file}@${commit}`] = "<p>redrawn</p>\n";
    const second = await run(w, designReq({ ifNoneMatch: etagOf(first) }));
    assert.equal(second.status, 200, `stale ETag after the ${label} changed: status`);
    assert.equal(await second.text(), "<p>redrawn</p>\n", `after the ${label} changed: body`);
    assert.notEqual(etagOf(second), etagOf(first), `ETag after the ${label} changed`);
  });
}

/* The page names the commit it draws, so a Worker whose view lags does not answer with another commit's file. */
test("GET /design with a commit that the entry does not have gets a 404 of its own and reads no file, with a matching ETag too", async () => {
  const w = designWorld();
  const first = await run(w, designReq({ commit: COMMIT }));
  assert.equal(first.status, 200, "control, the entry's own commit: status");
  w.calls.length = 0;
  for (const ifNoneMatch of [null, etagOf(first)]) {
    const res = await run(w, designReq({ commit: OTHER_COMMIT, ifNoneMatch }));
    assert.equal(res.status, 404, `another commit, If-None-Match ${ifNoneMatch}: status`);
    assert.deepEqual(fileCalls(w).map((c) => c.url), [], "another commit: a file was read");
    const moved = await res.text();
    const none = await (await run(w, designReq({ design: "m9", commit: OTHER_COMMIT }))).text();
    assert.notEqual(moved, none, "a moved commit reads the same as a design the item does not have");
  }
});

/* ---------- GET /frame: the one fixed page "Open full size" opens ---------- */

const frameReq = (method = "GET") => req({ key: null, body: null, method, path: "/frame" });

test("GET /frame with no key is one fixed page that may frame only a data: document and connect nowhere, with no CORS header, cookie or upstream call", async () => {
  const w = world();
  const res = await run(w, frameReq());
  assert.equal(res.status, 200, "GET /frame: status");
  assert.equal(res.headers.get("content-type"), "text/html; charset=utf-8", "GET /frame: content-type");
  assert.equal(res.headers.get("x-content-type-options"), "nosniff", "GET /frame: nosniff");
  assert.equal(res.headers.get("access-control-allow-origin"), null, "GET /frame: a CORS header");
  assert.equal(res.headers.get("set-cookie"), null, "GET /frame: a cookie");
  const policy = Object.fromEntries((res.headers.get("content-security-policy") || "").split(";").map((d) => d.trim().split(/\s+/)).filter((d) => d[0]).map(([name, ...values]) => [name, values.sort().join(" ")]));
  assert.deepEqual(policy, {
    "default-src": "'none'",
    "connect-src": "'none'",
    "frame-src": "data:",
    "script-src": "'unsafe-inline'",
    "style-src": "'unsafe-inline' https://fonts.googleapis.com",
    "font-src": "https://fonts.gstatic.com",
    "img-src": "blob: data:",
    "frame-ancestors": "'none'",
    "form-action": "'none'",
    "base-uri": "'none'",
  }, "GET /frame: the policy");
  const body = await res.text();
  assert.ok(!body.includes(ADDR), "GET /frame: the page names an address");
  assert.equal(body, await (await run(w, frameReq())).text(), "GET /frame: two loads differ");
  assert.equal(subrequests(w), 0, "GET /frame: subrequest count");
});

test("POST /frame gets 405", async () => {
  assert.equal((await run(world(), frameReq("POST"))).status, 405, "POST /frame: status");
});

/* ---------- GET /state: the view bytes, the mail list, one GraphQL call, and its failures ---------- */

test("GET /state with a good key gets 200", async () => {
  const w = world();
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
});

test('GET /state opens with {"v":1,"view":, then the view bytes spliced in verbatim', async () => {
  const w = world();
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
  assert.ok(
    (await res.text()).startsWith(`{"v":1,"view":${VIEW},"mail":[`),
    "GET /state: reply does not open with the page layout and the view's bytes",
  );
});

for (const [label, view] of Object.entries(ODD_VIEWS)) {
  test(`GET /state splices a view of ${label} byte for byte`, async () => {
    const w = world();
    w.state.view = view;
    const res = await run(w, readReq());
    assert.equal(res.status, 200, `GET /state, ${label} view: status`);
    assert.ok((await res.text()).includes(`"view":${view},"mail":[`), `GET /state, ${label} view: bytes changed`);
  });
}

test("GET /state's reply parses as v 1, the view as its JSON value, and mail entries of id, text and author", async () => {
  const w = world();
  w.state.mail = mailOf(2);
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
  const body = JSON.parse(await res.text());
  assert.equal(body.v, 1, "GET /state: v");
  assert.deepEqual(body.view, JSON.parse(VIEW), "GET /state: view");
  assert.ok(Array.isArray(body.mail), "GET /state: mail is not a list");
  const entries = body.mail.map(({ id, text, author }) => ({ id, text, author }));
  assert.deepEqual(
    entries.map(({ id, text }) => ({ id, text })),
    w.state.mail,
    "GET /state: mail entries of id and text",
  );
  assert.deepEqual(
    entries.map(({ author }) => author),
    w.state.mail.map(() => w.state.folderAuthor),
    "GET /state: mail entries' author is not the folder's last-commit author",
  );
});

test("GET /state with no history node in the GraphQL reply still gets 200, with each mail entry's author null", async () => {
  const w = world();
  w.state.noHistory = true;
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state, no history node: status");
  const body = JSON.parse(await res.text());
  assert.deepEqual(body.mail.map((m) => m.author), [null], "GET /state, no history node: mail authors");
});

test("GET /state's mail holds only files directly under the address folder, never done/", async () => {
  const w = world();
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
  const body = JSON.parse(await res.text());
  assert.ok(Array.isArray(body.mail), "GET /state: mail is not a list");
  assert.deepEqual(
    body.mail.map((m) => m.id),
    ["q-1"],
    "GET /state: mail ids, with the done/ folder left out",
  );
});

test("GET /state returns all ten open mail files, with no cap on their count", async () => {
  const w = world();
  w.state.mail = mailOf(10);
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
  const body = JSON.parse(await res.text());
  assert.ok(Array.isArray(body.mail), "GET /state: mail is not a list");
  assert.deepEqual(
    body.mail.map((m) => m.id).sort(),
    mailOf(10).map((m) => m.id).sort(),
    "GET /state: ids of the ten open files",
  );
});

test('GET /state with no open mail carries an empty "mail" list after the stored view', async () => {
  const w = world();
  w.state.mail = [];
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
  const text = await res.text();
  assert.deepEqual(JSON.parse(text).mail, [], "GET /state: mail is not an empty list");
  assert.ok(text.startsWith(`{"v":1,"view":${VIEW},"mail":[]`), "GET /state: view bytes before the mail list changed");
});

test("GET /state reads mail/<addr>/ with one GraphQL call, authorized with the App's installation token", async () => {
  const w = world();
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
  assert.equal(graphQL(w).length, 1, "GET /state: GraphQL call count");
  assert.equal(graphQL(w)[0].headers.get("authorization"), `Bearer ${w.tokens[0]}`, "GET /state: GraphQL authorization");
});

test("GET /state's GraphQL request names mail:mail/<addr> in the mailbox repo and never done/", async () => {
  const w = world();
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
  assert.equal(graphQL(w).length, 1, "GET /state: GraphQL call count");
  const sent = graphQL(w)[0].body;
  assert.ok(sent.includes(`mail:mail/${ADDR}`), "GET /state: GraphQL request does not name mail:mail/<addr>");
  assert.ok(sent.includes(MAILBOX.split("/")[1]), "GET /state: GraphQL request does not name the mailbox repo");
  assert.ok(!sent.includes("/done"), "GET /state: GraphQL request names done/");
});

test("GET /state makes at most three subrequests: the token, the view and the mail", async () => {
  const w = world();
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state: status");
  assert.ok(subrequests(w) <= 3, `GET /state: subrequest count is ${subrequests(w)}`);
  assert.equal(repoReads(w).length, 0, "GET /state: a hit read the repo");
  assertStoreRead(w, "view", "/state");
  assert.equal((await res.json()).takesSends, true, "GET /state, a view that carries the mark: takesSends");
});

test("GET /state keeps an answer in the reply when a capture lands between its two reads", async () => {
  const w = world();
  const warm = await run(w, readReq()); // caches the token, so it does not order the reads below
  assert.equal(warm.status, 200, "GET /state, first read: status");
  const captured = VIEW.replace('"answer"', '"answered"');
  // The capture: the view takes the answer and the mail is taken, once, after whichever read answers first.
  w.state.answered = () => {
    w.state.answered = null;
    w.state.view = captured;
    w.state.mail = [];
  };
  const res = await run(w, readReq());
  assert.equal(res.status, 200, "GET /state, capture between the reads: status");
  const text = await res.text();
  assert.ok(
    text.includes(`"view":${captured},`) || text.includes('"id":"q-1","text"'),
    "GET /state: the answer is in neither the mail nor the view, so the answered card reopens",
  );
});

test("GET /state's ETag changes when the mail tree changes, with the view unchanged", async () => {
  const w = world();
  const first = await run(w, readReq());
  assert.equal(first.status, 200, "GET /state, first read: status");
  w.state.treeOid = "tree-2";
  const second = await run(w, readReq());
  assert.equal(second.status, 200, "GET /state, after a tree change: status");
  assert.notEqual(etagOf(second), etagOf(first), "GET /state: ETag after the mail tree changed");
});

/* How a store file's read fails: a thrown fetch, a missing file, a refused token. */
const STORE_FAILURES = ["throw", 404, 403];

test("GET /state answers 502 that names the view when the view read fails, with no partial reply", async () => {
  for (const how of STORE_FAILURES) {
    const w = world();
    w.state.viewFails = how;
    const res = await run(w, readReq());
    const text = await res.text();
    assert.equal(res.status, 502, `GET /state, view read ${how}: status`);
    assert.match(text, /view/i, `GET /state, view read ${how}: text does not name the view`);
    assert.ok(!text.includes('"view":') && !text.includes('"mail":['), `GET /state, view read ${how}: partial reply`);
    assert.ok(!text.includes("ghs_test_"), `GET /state, view read ${how}: the reply echoes the App token`);
  }
});

for (const code of [403, 502]) {
  test(`GET /state answers 502 that names the mail when GitHub answers ${code}, with no partial list`, async () => {
    const w = world();
    w.state.mailStatus = code;
    const res = await run(w, readReq());
    const text = await res.text();
    assert.equal(res.status, 502, `GET /state, GitHub ${code}: status`);
    assert.match(text, /mail/i, `GET /state, GitHub ${code}: text does not name the mail`);
    assert.ok(!text.includes('"mail":['), `GET /state, GitHub ${code}: partial list`);
  });
}

/* ---------- GET /status: the status file's bytes ---------- */

test("GET /status with a good key gets 200 with the status file's bytes verbatim", async () => {
  const w = world();
  const res = await run(w, readReq({ route: "/status" }));
  assert.equal(res.status, 200, "GET /status: status");
  assert.equal(w.state.statusPulls, 0, "GET /status: the Worker read the status body before it replied");
  assert.equal(await res.text(), STATUS, "GET /status: body is not the status file's bytes");
});

test("GET /status keeps GitHub's content-encoding and its bytes, and sends no ETag", async () => {
  const packed = gzipSync(STATUS);
  const w = world();
  w.state.status = packed;
  w.state.statusHeaders = { "content-encoding": "gzip", etag: 'W/"github-etag"' };
  const res = await run(w, readReq({ route: "/status" }));
  assert.equal(res.status, 200, "GET /status, packed: status");
  assert.equal(res.headers.get("content-encoding"), "gzip", "GET /status: GitHub's content-encoding is lost");
  assert.equal(res.headers.get("etag"), null, "GET /status: the reply carries an ETag");
  assert.deepEqual(Buffer.from(await res.arrayBuffer()), packed, "GET /status, packed: the bytes changed");
});

test("GET /status sends no header of GitHub's but content-encoding, and names its own JSON type", async () => {
  const w = world();
  w.state.statusHeaders = {
    "content-type": RAW_TYPE,
    "cache-control": "private, max-age=60",
    "last-modified": "Wed, 01 Jan 2031 00:00:00 GMT",
    "set-cookie": "a=b",
    "x-ratelimit-remaining": "4999",
  };
  const res = await run(w, readReq({ route: "/status" }));
  assert.equal(res.status, 200, "GET /status: status");
  assert.equal(res.headers.get("content-type"), "application/json", "GET /status: content-type");
  assert.equal(res.headers.get("cache-control"), "no-store", "GET /status: cache-control");
  assert.equal(res.headers.get("x-content-type-options"), "nosniff", "GET /status: x-content-type-options");
  const leaked = ["last-modified", "set-cookie", "x-ratelimit-remaining", "content-encoding"].filter((h) => res.headers.has(h));
  assert.deepEqual(leaked, [], "GET /status: headers of GitHub's reply, or one it never sent, reached the page");
});

test("GET /status reads the status file once, for the address", async () => {
  const w = world();
  const res = await run(w, readReq({ route: "/status" }));
  assert.equal(res.status, 200, "GET /status: status");
  assertStoreRead(w, "status", "/status");
  assert.equal(repoReads(w).length, 0, "GET /status: a hit read the repo");
});

test("GET /status answers 502 that names the status when its read fails", async () => {
  for (const how of ["throw", 403, 500]) {
    const w = world();
    w.state.statusFails = how;
    const res = await run(w, readReq({ route: "/status" }));
    const text = await res.text();
    assert.equal(res.status, 502, `GET /status, read ${how}: status`);
    assert.equal(text, '{"error":"status read failed"}', `GET /status, read ${how}: text`);
    assert.ok(!text.includes("ghs_test_"), `GET /status, read ${how}: the reply echoes the App token`);
  }
});

test("GET /status of a repo with no status file answers 200 none yet, not a failure", async () => {
  const w = world();
  w.state.status = undefined;
  const res = await run(w, readReq({ route: "/status" }));
  assert.equal(res.status, 200, "GET /status, no status file: status");
  assert.equal(res.headers.get("content-type"), "application/json", "GET /status, no status file: content-type");
  assert.deepEqual(await res.json(), { none: true }, "GET /status, no status file: body");
  assert.equal(repoReads(w).length, 1, "GET /status, no status file: repo reads");
});

/* ---------- GET /live: one GraphQL query for the open and merged pulls and the step leases ---------- */

const liveReq = (query = "", addr = ADDR) => req({ key: KEY, body: null, method: "GET", path: `/live?addr=${encodeURIComponent(addr)}${query}` });
const sentQuery = (w) => JSON.parse(graphQL(w)[0].body);

test("GET /live sends one query with the read App's token for the address's repo, and passes GitHub's answer on unread", async () => {
  const w = withReadApp(world());
  const res = await run(w, liveReq());
  assert.equal(res.status, 200, "GET /live: status");
  assert.equal(w.state.livePulls, 0, "GET /live: the Worker read GitHub's body before it replied");
  assert.equal(await res.text(), w.state.live, "GET /live: the body is not GitHub's bytes");
  assert.equal(graphQL(w).length, 1, "GET /live: GraphQL calls");
  assert.equal(upstream(w).length, 1, "GET /live: calls beside the token request");
  assert.equal(w.installOf(graphQL(w)[0]), w.readInstall, "GET /live: not the read App's token");
  const { query, variables } = sentQuery(w);
  for (const alias of ["pulls", "landed", "leases", "stepsTree"]) assert.match(query, new RegExp(`\\b${alias}\\s*:`), `GET /live: the query has no ${alias} field`);
  assert.match(query, /roadmap:roadmap\/data\/steps/, "GET /live: the query does not name the step files' tree");
  const sent = query + JSON.stringify(variables ?? {});
  assert.ok(sent.includes("page-test") && sent.includes("swlshiv"), "GET /live: the query does not name the address's repo: " + sent);
});

test("GET /live of another repo of the org names that repo, not the listed one", async () => {
  const w = world();
  const res = await run(w, liveReq("", "repo/swlshiv-widgets"));
  assert.equal(res.status, 200, "GET /live, org address: status");
  const { query, variables } = sentQuery(w);
  const sent = query + JSON.stringify(variables ?? {});
  assert.ok(sent.includes("widgets"), "GET /live: the query does not name widgets: " + sent);
  assert.ok(!sent.includes("page-test"), "GET /live: the query names another address's repo");
});

test("GET /live keeps GitHub's content-encoding and bytes, as GET /status does", async () => {
  const w = world();
  const packed = gzipSync('{"data":{}}');
  w.state.live = packed;
  w.state.liveHeaders = { "content-encoding": "gzip", "x-ratelimit-remaining": "4999" };
  const res = await run(w, liveReq());
  assert.equal(res.status, 200, "GET /live, packed: status");
  assert.equal(res.headers.get("content-encoding"), "gzip", "GET /live: GitHub's content-encoding is lost");
  assert.equal(res.headers.get("x-ratelimit-remaining"), null, "GET /live: a GitHub header reached the page");
  assert.deepEqual(Buffer.from(await res.arrayBuffer()), packed, "GET /live, packed: the bytes changed");
});

for (const list of ["pulls", "leases", "sessions"]) {
  test(`GET /live sends the cursor of list=${list} to GitHub`, async () => {
    const w = world();
    const res = await run(w, liveReq(`&list=${list}&after=${encodeURIComponent("Y3Vyc29yOjEwMA==")}`));
    assert.equal(res.status, 200, `GET /live, list=${list}: status`);
    assert.equal(graphQL(w).length, 1, "GraphQL calls");
    const { query, variables } = sentQuery(w);
    assert.ok((query + JSON.stringify(variables ?? {})).includes("Y3Vyc29yOjEwMA=="), `GET /live, list=${list}: the cursor is not sent`);
  });
}

for (const [label, query] of [
  ["an unknown list", "&list=mail&after=Y3Vyc29y"],
  ["a cursor holding a quote", `&list=pulls&after=${encodeURIComponent('a"){x}')}`],
  ["a cursor holding a space", "&list=pulls&after=a%20b"],
  ["a cursor with no list", "&after=Y3Vyc29y"],
]) {
  test(`GET /live with ${label} gets 400 and makes no GitHub call`, async () => {
    const w = world();
    const res = await run(w, liveReq(query));
    assert.equal(res.status, 400, `GET /live, ${label}: status`);
    assert.equal(subrequests(w), 0, `GET /live, ${label}: subrequest count`);
  });
}

test("GET /live answers 502 with no token in the text when GitHub's answer is not 200", async () => {
  for (const how of ["throw", 403, 500]) {
    const w = world();
    w.state.liveFails = how;
    const res = await run(w, liveReq());
    const text = await res.text();
    assert.equal(res.status, 502, `GET /live, ${how}: status`);
    assert.ok(!text.includes("ghs_test_"), `GET /live, ${how}: the reply echoes the App token`);
  }
});

// Decision `session-state-ref`: each session's state is the message of its tip commit, on a ref under refs/heads/state/
// of the mailbox repo.
test("GET /live?list=sessions reads the mailbox's state refs with the read App's token, and passes GitHub's answer on unread", async () => {
  const w = withReadApp(world());
  const message = 'state session_01Probe\n{"id":"session_01Probe","state":"waiting"}';
  w.state.sessions = JSON.stringify({ data: { repository: { sessions: { pageInfo: { hasNextPage: false, endCursor: null }, nodes: [{ name: "session_01Probe", target: { message } }] } } } });
  const res = await run(w, liveReq("&list=sessions"));
  assert.equal(res.status, 200, "GET /live?list=sessions: status");
  assert.equal(w.state.sessionsPulls, 0, "GET /live?list=sessions: the Worker read GitHub's body before it replied");
  assert.equal(await res.text(), w.state.sessions, "GET /live?list=sessions: the body is not GitHub's bytes");
  assert.equal(graphQL(w).length, 1, "GET /live?list=sessions: GraphQL calls");
  assert.equal(upstream(w).length, 1, "GET /live?list=sessions: calls beside the token request");
  assert.equal(w.installOf(graphQL(w)[0]), w.readInstall, "GET /live?list=sessions: not the read App's token");
  const { query, variables } = sentQuery(w);
  assert.match(query, /\bsessions\s*:\s*refs\(\s*refPrefix:\s*"refs\/heads\/state\/"\s*,\s*first:\s*100\b/, "GET /live?list=sessions: no `sessions` field over the first 100 state refs");
  for (const part of [/pageInfo\s*\{[^}]*\bhasNextPage\b[^}]*\}/, /pageInfo\s*\{[^}]*\bendCursor\b[^}]*\}/]) assert.match(query, part, "GET /live?list=sessions: the query cannot follow pages");
  assert.match(query, /nodes\s*\{\s*name\b/, "GET /live?list=sessions: the query does not ask each ref's name");
  assert.match(query, /\.\.\.\s*on\s+Commit\s*\{[^}]*\bmessage\b/, "GET /live?list=sessions: the query does not ask the tip's message");
  const sent = query + JSON.stringify(variables ?? {});
  const [owner, name] = MAILBOX.split("/");
  assert.ok(sent.includes(owner) && sent.includes(name), "GET /live?list=sessions: the query does not name the mailbox repo: " + sent);
  assert.ok(!sent.includes("page-test"), "GET /live?list=sessions: the query names the address's store repo");
});

test("GET /live?list=sessions answers 502 when the mailbox read fails, and the other live lists still read", async () => {
  for (const how of ["throw", 403, 500]) {
    const w = withReadApp(world());
    w.state.sessionsFails = how;
    const failed = await run(w, liveReq("&list=sessions"));
    const text = await failed.text();
    assert.equal(failed.status, 502, `GET /live?list=sessions, ${how}: status`);
    assert.ok(!text.includes("ghs_test_"), `GET /live?list=sessions, ${how}: the reply echoes the App token`);
    const rest = await run(w, liveReq());
    assert.equal(rest.status, 200, `GET /live beside a failed sessions read, ${how}: status`);
    assert.equal(await rest.text(), w.state.live, `GET /live beside a failed sessions read, ${how}: body`);
    assert.ok(!graphQL(w).at(-1).body.includes("refs/heads/state/"), "GET /live: the plain query reads the mailbox's state refs");
  }
});

/* ---------- POST /undo: delete an open mail the page wrote ---------- */

const DONE_PATH = MESSAGE_PATH.replace("/contents/mail/", "/contents/done/");
const UNDO = { addr: ADDR, id: "ans-1" };
const OPEN = { [MESSAGE_PATH]: GOOD_TEXT };
const undo = ({ body = UNDO, ...rest } = {}) => req({ path: "/undo", body, ...rest });
const deletes = (w) => w.calls.filter((c) => c.method === "DELETE");
const mailGets = (w) => w.calls.filter((c) => c.method === "GET" && /\/contents\/(mail|done)\//.test(c.url));
const held = (w) => Object.fromEntries(w.store);

test("POST /undo of an open page mail gets 200 with the id, and the file is gone", async () => {
  const w = world({ files: OPEN });
  const res = await run(w, undo());
  assert.equal(res.status, 200, "undo: status");
  assert.equal(JSON.parse(await res.text()).id, "ans-1", "undo: reply id");
  assert.equal(deletes(w).length, 1, "undo: DELETE count");
  assert.deepEqual(held(w), {}, "undo: files left on the branch");
});

test("POST /undo reads the open file on branch mail, then deletes that path with the read's sha and the App token", async () => {
  const w = world({ files: OPEN });
  await run(w, undo());
  assert.equal(deletes(w).length, 1, "undo: DELETE count");
  const [del] = deletes(w);
  const body = JSON.parse(del.body);
  assert.equal(del.url, MESSAGE_PATH, "undo: DELETE path");
  assert.equal(body.branch, "mail", "undo: DELETE branch");
  assert.equal(body.sha, blobSha(GOOD_TEXT), "undo: DELETE sha");
  assert.ok(body.message, "undo: DELETE has no commit message");
  assert.equal(del.headers.get("authorization"), `Bearer ${w.tokens[0]}`, "undo: DELETE authorization");
  const reads = mailGets(w);
  assert.equal(reads[0].url, `${MESSAGE_PATH}?ref=mail`, "undo: read URL");
});

for (const [label, key] of [["no key", null], ["a wrong key", BAD_KEY], ["the read key", READ_KEY]]) {
  test(`POST /undo with ${label} gets 401 and makes no upstream call`, async () => {
    const w = world({ files: OPEN });
    const res = await run(w, undo({ key }));
    assert.equal(res.status, 401, `${label}: status`);
    assert.equal(w.calls.length, 0, `${label}: upstream call count`);
  });
}

/* [label, body, ALLOWED_ADDRS]. The config lists the unsafe address, so only safe() stands between it and the path. */
const BAD_TARGETS = [
  ["an unlisted address", { ...UNDO, addr: "repo/other-repo" }, ADDR],
  ["an unsafe address the config lists", { ...UNDO, addr: "repo/../x" }, "repo/../x"],
  ["an id that climbs out of the address", { ...UNDO, id: "../x" }, ADDR],
  ["an id in a sub-folder", { ...UNDO, id: "a/b" }, ADDR],
  ["an empty id", { ...UNDO, id: "" }, ADDR],
];
for (const [label, body, allowed] of BAD_TARGETS) {
  test(`POST /undo of ${label} gets 400 and makes no upstream call`, async () => {
    const w = world({ files: OPEN });
    const res = await run(w, undo({ body }), { ...w.env, ALLOWED_ADDRS: allowed });
    assert.equal(res.status, 400, `${label}: status`);
    assert.equal(w.calls.length, 0, `${label}: upstream call count`);
  });
}

test("POST /undo of a mail already taken gets 409 that names the id, and deletes nothing", async () => {
  const files = { [DONE_PATH]: takenText(GOOD_TEXT) };
  const w = world({ files });
  const res = await run(w, undo());
  assert.equal(res.status, 409, "taken: status");
  assert.ok((await res.text()).includes("ans-1"), "taken: text does not name the id");
  assert.equal(deletes(w).length, 0, "taken: DELETE count");
  assert.deepEqual(held(w), files, "taken: files on the branch");
});

for (const [answer, del] of [["409", "taken"], ["404", "taken, 404"]]) {
  test(`POST /undo of a mail taken between the read and a DELETE answered ${answer} gets 409, with no second DELETE`, async () => {
    const w = world({ files: OPEN, dels: [del] });
    const res = await run(w, undo());
    assert.equal(res.status, 409, `taken mid-undo, ${answer}: status`);
    assert.equal(deletes(w).length, 1, `taken mid-undo, ${answer}: DELETE count`);
    assert.deepEqual(held(w), { [DONE_PATH]: takenText(GOOD_TEXT) }, `taken mid-undo, ${answer}: files on the branch`);
  });
}

test("a DELETE answered 403 gets 502 that says the undo is not done, with no second DELETE", async () => {
  const w = world({ files: OPEN, dels: [403] });
  const res = await run(w, undo());
  assert.equal(res.status, 502, "DELETE 403: status");
  assert.match(await res.text(), /refused \(403\); undo ans-1 not done/, "DELETE 403: text");
  assert.equal(deletes(w).length, 1, "DELETE 403: DELETE count");
  assert.deepEqual(held(w), OPEN, "DELETE 403: files on the branch");
});

test("POST /undo of a mail in neither mail/ nor done/ gets 404 that names the id", async () => {
  const w = world();
  const res = await run(w, undo());
  assert.equal(res.status, 404, "no such mail: status");
  assert.ok((await res.text()).includes("ans-1"), "no such mail: text does not name the id");
  assert.equal(deletes(w).length, 0, "no such mail: DELETE count");
});

test("POST /undo with one device's key deletes a mail the page wrote under another label", async () => {
  const w = world({ files: { [MESSAGE_PATH]: GOOD_TEXT.replaceAll("page/phone", "page/laptop") } });
  const res = await run(w, undo({ key: KEY }));
  assert.equal(res.status, 200, "another label's mail: status");
  assert.deepEqual(held(w), {}, "another label's mail: files left on the branch");
});

/* A session's mail, as hooks/mail.py writes it, and two that only look like the page's. */
const sessionMail = (from, body = "hold") => `Msg ans-1 from ${from} to ${ADDR} kind inform re - try 1\nReply-to: ${from}\n\n${body}\n`;
const NOT_THE_PAGES = [
  ["a session wrote", sessionMail("pc/host/repo/abc")],
  ["from a sender that only starts like the page", sessionMail("pages/x")],
  ["a session wrote with a page header quoted in its body", sessionMail("pc/host/repo/abc", GOOD_TEXT)],
];
for (const [what, text] of NOT_THE_PAGES) {
  test(`POST /undo of a mail ${what} gets 403, and the file stays`, async () => {
    const w = world({ files: { [MESSAGE_PATH]: text } });
    const res = await run(w, undo());
    assert.equal(res.status, 403, `mail ${what}: status`);
    assert.equal(deletes(w).length, 0, `mail ${what}: DELETE count`);
    assert.deepEqual(held(w), { [MESSAGE_PATH]: text }, `mail ${what}: files on the branch`);
  });
}

test("a 409 on the DELETE with the mail still open is retried once, and the retry gives 200", async () => {
  const w = world({ files: OPEN, dels: [409] });
  const res = await run(w, undo());
  assert.equal(res.status, 200, "409 then 200: status");
  assert.equal(deletes(w).length, 2, "409 then 200: DELETE count");
  assert.deepEqual(held(w), {}, "409 then 200: files left on the branch");
});

test("a second 409 on the DELETE gets 503, with no third DELETE", async () => {
  const w = world({ files: OPEN, dels: [409, 409] });
  const res = await run(w, undo());
  assert.equal(res.status, 503, "409 then 409: status");
  assert.equal(deletes(w).length, 2, "409 then 409: DELETE count");
});

for (const [what, reply] of [["throws after the delete may have committed", "throw"], ["is answered 502", 502], ["is answered 504", 504]]) {
  test(`a DELETE that ${what} gets 502 that names the id and says the undo may have gone through`, async () => {
    const w = world({ files: OPEN, dels: [reply] });
    const res = await run(w, undo());
    const text = await res.text();
    assert.equal(res.status, 502, `DELETE ${what}: status`);
    assert.ok(text.includes("ans-1"), `DELETE ${what}: text does not name the id`);
    assert.match(text, /may have gone through/, `DELETE ${what}: text does not say the undo may have gone through`);
  });
}

/* [which read and how it fails, gets]. The done/ read is asked only after a 404 from the mail/ read. */
const FAILED_READS = [
  ["file read throws", ["throw"]],
  ["file read is answered 500", [500]],
  ["done/ read is answered 500", [404, 500]],
];
for (const [what, gets] of FAILED_READS) {
  test(`POST /undo whose ${what} gets 502 and deletes nothing`, async () => {
    const w = world({ files: OPEN, gets });
    const res = await run(w, undo());
    const readCount = mailGets(w).length;
    assert.equal(readCount, gets.length, `${what}: read count`);
    assert.equal(res.status, 502, `${what}: status`);
    assert.equal(deletes(w).length, 0, `${what}: DELETE count`);
  });
}

test("GET /undo gets 405", async () => {
  const w = world();
  const res = await run(w, req({ method: "GET", path: "/undo", body: null }));
  assert.equal(res.status, 405, "GET /undo: status");
});

/* ---------- GET /mail: what became of one mail the page sent ---------- */

const mailReq = ({ addr = ADDR, id = "ans-1" } = {}) =>
  req({ body: null, method: "GET", path: `/mail?${new URLSearchParams(id === null ? { addr } : { addr, id })}` });
const fileReads = (w) => w.calls.filter((c) => c.method === "GET" && /\/contents\/(mail|done)\//.test(c.url));
const writes = (w) => w.calls.filter((c) => c.method !== "GET" && !c.url.includes("/access_tokens"));
const MAIL_STATES = [
  ["open", "in mail/", OPEN],
  ["taken", "in done/", { [DONE_PATH]: takenText(GOOD_TEXT) }],
  ["gone", "in neither mail/ nor done/", {}],
];
for (const [state, where, files] of MAIL_STATES) {
  test(`GET /mail of a mail ${where} answers 200 state ${state}`, async () => {
    const w = world({ files });
    const res = await run(w, mailReq());
    assert.equal(res.status, 200, `GET /mail, ${state}: status`);
    assert.deepEqual(await res.json(), { state }, `GET /mail, ${state}: body`);
  });

  test(`GET /mail answering ${state} writes nothing`, async () => {
    const w = world({ files });
    const res = await run(w, mailReq());
    assert.equal(res.status, 200, `GET /mail, ${state}: status`);
    assert.deepEqual(writes(w).map((c) => `${c.method} ${c.url}`), [], `GET /mail, ${state}: write calls`);
    assert.deepEqual(held(w), files, `GET /mail, ${state}: files on the branch`);
  });
}

test("GET /mail reads mail/ and then done/ on branch mail, uncached, with the App token", async () => {
  const w = world();
  const res = await run(w, mailReq());
  assert.equal(res.status, 200, "GET /mail: status");
  const reads = fileReads(w);
  assert.deepEqual(reads.map((c) => c.url), [`${MESSAGE_PATH}?ref=mail`, `${DONE_PATH}?ref=mail`], "GET /mail: read URLs in order");
  assert.deepEqual(reads.map((c) => c.cache), ["no-store", "no-store"], "GET /mail: read cache modes");
  const auth = `Bearer ${w.tokens[0]}`;
  assert.deepEqual(reads.map((c) => c.headers.get("authorization")), [auth, auth], "GET /mail: read authorization");
});

/* `open` is allowed: the answer came from before the take, and the next poll corrects it. */
test("GET /mail of a mail taken between its two reads answers open or taken, never gone", async () => {
  const w = world({ files: OPEN });
  // `bin/mail take` moves the file in one commit, right after the first read took its copy of the branch.
  w.state.answered = () => {
    w.state.answered = null;
    w.store.delete(MESSAGE_PATH);
    w.store.set(DONE_PATH, takenText(GOOD_TEXT));
  };
  const res = await run(w, mailReq());
  assert.equal(res.status, 200, "GET /mail, taken mid-read: status");
  const { state } = await res.json();
  assert.ok(["open", "taken"].includes(state), `GET /mail, taken mid-read: state is ${state}`);
});

/* [label, id]. A null id sends none. */
const BAD_IDS = [
  ["an id that climbs out of the address", "../x"],
  ["an id in a sub-folder", "a/b"],
  ["an id of two dots", ".."],
  ["an empty id", ""],
  ["no id", null],
];
for (const [label, id] of BAD_IDS) {
  test(`GET /mail with ${label} gets 400 and makes no upstream call`, async () => {
    const w = world({ files: OPEN });
    const res = await run(w, mailReq({ id }));
    assert.equal(res.status, 400, `GET /mail, ${label}: status`);
    assert.equal(w.calls.length, 0, `GET /mail, ${label}: upstream call count`);
  });
}

/* [which read, the answers queued before the failing one]. The done/ read fails after a 404 from the mail/ read. A
   false `gone` would drop a live pick from the owner's screen. */
const READ_PLACES = [["mail/", []], ["done/", [404]]];
for (const [place, before] of READ_PLACES) {
  for (const failure of [401, 403, 500, "throw"]) {
    const what = failure === "throw" ? "throws" : `is answered ${failure}`;
    test(`GET /mail whose ${place} read ${what} gets 502 that names the mail read, and no state`, async () => {
      const w = world({ files: OPEN, gets: [...before, failure] });
      const res = await run(w, mailReq());
      assert.equal(res.status, 502, `${place} read ${what}: status`);
      assert.ok(fileReads(w).length > before.length, `${place} read ${what}: the failing read was never made`);
      const body = await res.json();
      assert.match(String(body.error), /mail read failed/, `${place} read ${what}: error text`);
      assert.equal(body.state, undefined, `${place} read ${what}: state`);
    });
  }

  test(`GET /mail after a 401 on its ${place} read asks for a fresh App token`, async () => {
    const w = world({ files: OPEN, gets: [...before, 401] });
    const first = await run(w, mailReq());
    assert.equal(first.status, 502, `401 on ${place}: status`);
    const made = fileReads(w).length;
    const second = await run(w, mailReq());
    assert.equal(second.status, 200, `request after a 401 on ${place}: status`);
    assert.equal(tokenCalls(w).length, 2, `request after a 401 on ${place}: token request count`);
    const auth = fileReads(w).slice(made).map((c) => c.headers.get("authorization"));
    assert.ok(auth.length && auth.every((a) => a === `Bearer ${w.tokens[1]}`), `request after a 401 on ${place}: reads kept the refused token`);
  });
}

/* ---------- the chat view: GET /threads and GET /chat ---------- */

const OTHER_ADDR = "pc/host/repo/abc"; // not in ALLOWED_ADDRS: the chat key reads all mail
const msg = (id, { from = "pc/host/repo", to = ADDR, kind = "inform", re = "-", body = `body of ${id}` } = {}) =>
  `Msg ${id} from ${from} to ${to} kind ${kind} re ${re} try 1\nReply-to: ${from}\n\n${body}\n`;
/* Newest first: an open reply, a taken page send, a send later undone, a take and an undo commit, an unreadable file. */
const ODD_TEXT = "not a header\nkept whole\n";
const KEPT_BODY = "Taken-by: quoted mid-body\nthe last line";
const BOX = () => chatBox(
  ["mail r-1", "take t-1", "page send t-1", "page send u-1", "page undo u-1", "mail x-1", "take t-0", "mail c-1"],
  {
    [`mail/${OTHER_ADDR}/r-1.md`]: msg("r-1", { from: "page/phone", to: OTHER_ADDR, kind: "reply", re: "q-9" }),
    [`done/${ADDR}/t-1.md`]: takenText(msg("t-1", { body: KEPT_BODY })),
    [`mail/${ADDR}/x-1.md`]: ODD_TEXT,
    [`mail/${ADDR}/c-1.md`]: msg("c-1"),
  },
);
const threadsReq = ({ key = CHAT_KEY, query = "", ifNoneMatch = null, method = "GET" } = {}) =>
  req({ key, method, body: null, path: `/threads${query}`, ifNoneMatch });
function chatWorld(chat = BOX()) {
  const w = world();
  w.state.chat = chat;
  return w;
}
const threads = async (w, opts, env) => {
  const res = await run(w, threadsReq(opts), env);
  assert.equal(res.status, 200, "GET /threads: status");
  return res.json();
};
const noTrim = (s) => String(s).replace(/\n+$/, "");
/* The calls that change nothing: the token request and GraphQL queries are the only POSTs a read may make. */
function assertReadOnly(w, where) {
  for (const c of w.calls) {
    assert.ok(c.method === "GET" || c.method === "POST", `${where}: a ${c.method} call`);
    if (c.method === "POST") {
      assert.ok(c.url === GRAPHQL || c.url.includes("/access_tokens"), `${where}: POST to ${c.url}`);
      assert.ok(!String(c.body).includes("mutation"), `${where}: a GraphQL mutation`);
    }
  }
}

test("GET /threads with the chat key lists open and taken mail newest send first, with each field", async () => {
  const w = chatWorld();
  const got = await threads(w);
  assert.equal(got.v, 1, "version");
  assert.deepEqual(got.messages.map((m) => m.id), ["r-1", "t-1", "x-1", "c-1"], "ids, newest send first");
  const [open, taken] = got.messages;
  assert.deepEqual(
    { ...open, body: noTrim(open.body) },
    { id: "r-1", addr: OTHER_ADDR, box: "open", sent: sentAt(0), from: "page/phone", to: OTHER_ADDR, kind: "reply", re: "q-9", body: "body of r-1" },
    "the open message",
  );
  assert.deepEqual(
    { ...taken, body: noTrim(taken.body) },
    { id: "t-1", addr: ADDR, box: "taken", sent: sentAt(2), from: "pc/host/repo", to: ADDR, kind: "inform", re: null, body: KEPT_BODY },
    "the taken message: sent is its send commit, the Taken-by line is gone, a quoted one stays",
  );
});

test("GET /threads gives a file with no header line as unreadable, with its whole text", async () => {
  const got = await threads(chatWorld());
  assert.deepEqual(got.messages.find((m) => m.id === "x-1"),
    { id: "x-1", addr: ADDR, box: "open", sent: sentAt(5), unreadable: true, body: ODD_TEXT }, "unreadable message");
});

test("GET /threads skips a send whose id is in neither mail/ nor done/, and takes no message from take or undo commits", async () => {
  const chat = chatBox(["mail gone-1", "take c-1", "page undo c-1", "mail c-1"], { [`mail/${ADDR}/c-1.md`]: msg("c-1") });
  const got = await threads(chatWorld(chat));
  assert.deepEqual(got.messages.map((m) => [m.id, m.sent]), [["c-1", sentAt(3)]], "one message, dated by its send commit");
});

test("GET /threads of an empty history answers no messages, older null, with one GraphQL call", async () => {
  const w = chatWorld(chatBox([], {}));
  assert.deepEqual(await threads(w), { v: 1, messages: [], older: null }, "empty reply");
  assert.equal(graphQL(w).length, 1, "GraphQL call count with no files");
});

/* 101 send commits: a full first page and one older commit. */
const FULL = () => {
  const ids = Array.from({ length: 101 }, (_, i) => `m-${i}`);
  return chatBox(ids.map((id) => `mail ${id}`), Object.fromEntries(ids.map((id) => [`mail/${ADDR}/${id}.md`, msg(id)])));
};

test("GET /threads of a full history page gives 100 messages, older its oldest commit, in at most 4 subrequests", async () => {
  const w = chatWorld(FULL());
  const got = await threads(w);
  assert.equal(got.messages.length, 100, "message count");
  assert.equal(got.older, oidOf(99), "older");
  assert.ok(subrequests(w) <= 4, `subrequest count is ${subrequests(w)}`);
});

test("GET /threads?before= reads the history from that commit's parent, and older is null at the end", async () => {
  const w = chatWorld(FULL());
  const got = await threads(w, { query: `?before=${oidOf(99)}` });
  assert.deepEqual(got.messages.map((m) => m.id), ["m-100"], "older page");
  assert.equal(got.older, null, "older at the end of the history");
  assert.equal(JSON.parse(graphQL(w)[0].body).variables.from, `${oidOf(99)}~1`, "the from variable");
});

const BAD_BEFORE = { "too short": "abc123", "not hex": "g".repeat(40), "a revision expression": `${"a".repeat(40)}~2`, "41 hex": "a".repeat(41), "empty": "" };

test("GET /threads with a bad before gets 400 and makes no upstream call", async () => {
  for (const [what, before] of Object.entries(BAD_BEFORE)) {
    const w = chatWorld();
    const res = await run(w, threadsReq({ query: `?before=${encodeURIComponent(before)}` }));
    assert.equal(res.status, 400, `${what}: status`);
    assert.equal(w.calls.length, 0, `${what}: upstream call count`);
  }
});

test("GET /threads only reads: the App token, GraphQL queries and GETs, never PUT or DELETE", async () => {
  const w = chatWorld();
  await threads(w);
  assertReadOnly(w, "GET /threads");
  const upstream = w.calls.filter((c) => !c.url.includes("/access_tokens"));
  assert.ok(upstream.every((c) => c.headers.get("authorization") === `Bearer ${w.tokens[0]}`), "a read without the App token");
});

/* [label, the key sent, what the env holds]. None may reach GitHub. */
const REFUSED = [
  ["no key", null, {}],
  ["a wrong key", BAD_KEY, {}],
  ["the page key", KEY, {}],
  ["the read key", READ_KEY, {}],
  ["the chat key with CHAT_KEY_HASHES unset", CHAT_KEY, { CHAT_KEY_HASHES: undefined }],
  ["the page key with CHAT_KEY_HASHES unset", KEY, { CHAT_KEY_HASHES: undefined }],
  ["an empty key hash list", CHAT_KEY, { CHAT_KEY_HASHES: "" }],
];
for (const [label, key, extra] of REFUSED) {
  test(`GET /threads with ${label} gets 401 and makes no upstream call`, async () => {
    const w = chatWorld();
    const res = await run(w, threadsReq({ key, query: "?before=bad" }), { ...w.env, ...extra });
    assert.equal(res.status, 401, `${label}: status`);
    assert.equal(w.calls.length, 0, `${label}: upstream call count`);
  });
}

const PAGE_KEY_ROUTES = {
  "POST /send": { path: "/send" },
  "POST /undo": { path: "/undo", body: UNDO },
  "GET /state": { method: "GET", body: null, path: `/state?addr=${ADDR}` },
  "GET /status": { method: "GET", body: null, path: `/status?addr=${ADDR}` },
  "GET /mail": { method: "GET", body: null, path: `/mail?addr=${ADDR}&id=ans-1` },
};

for (const [label, request] of Object.entries(PAGE_KEY_ROUTES)) {
  test(`the chat key reads /threads and gets 401 on ${label}, with no upstream call`, async () => {
    const w = chatWorld();
    await threads(w);
    const made = w.calls.length;
    const res = await run(w, req({ key: CHAT_KEY, ...request }));
    assert.equal(res.status, 401, `${label}: status`);
    assert.equal(w.calls.length, made, `${label}: upstream call count`);
  });
}

/* [which read, how it fails]. Each must be a 502 with an error and no list. */
const BROKEN_READS = [
  ["history", 403], ["history", 500], ["history", "errors"], ["history", "throw"],
  ["tree", 404], ["tree", 500], ["tree", "truncated"], ["tree", "throw"],
  ["blobs", 502], ["blobs", "errors"], ["blobs", "truncated"], ["blobs", "throw"],
];
for (const [place, how] of BROKEN_READS) {
  test(`GET /threads whose ${place} read is ${how} gets 502 with an error and no list`, async () => {
    const w = chatWorld();
    w.state.chat.fail[place] = how;
    const res = await run(w, threadsReq());
    assert.equal(res.status, 502, `${place} ${how}: status`);
    const body = await res.json();
    assert.ok(body.error, `${place} ${how}: no error text`);
    assert.equal(body.messages, undefined, `${place} ${how}: a partial list`);
  });
}

test("GET /threads whose blob read finds no object for a listed file gets 502", async () => {
  const chat = BOX();
  const w = chatWorld(chat);
  // The tree names a blob that the blob query does not find.
  const files = chat.files;
  let reads = 0;
  Object.defineProperty(chat, "files", { get: () => (reads++ ? {} : files) });
  const res = await run(w, threadsReq());
  assert.equal(res.status, 502, "missing blob: status");
  assert.ok(reads >= 2, "missing blob: the blob read was never made");
});

test("GET /threads with a PKCS#1 App key gets 500 with a JSON error", async () => {
  const w = chatWorld();
  const res = await run(w, threadsReq(), { ...w.env, APP_PRIVATE_KEY: pkcs1Key });
  assert.equal(res.status, 500, "config error: status");
  assert.ok((await res.json()).error, "config error: no error text");
});

test("GET /threads carries an ETag and no-store, answers 304 to it, and changes it when the mail changes", async () => {
  const w = chatWorld();
  const first = await run(w, threadsReq());
  assert.equal(first.status, 200, "first read: status");
  const etag = first.headers.get("etag");
  assert.match(String(etag), /^"[^"]+"$/, "ETag");
  assert.equal(first.headers.get("cache-control"), "no-store", "Cache-Control");
  const same = await run(w, threadsReq({ ifNoneMatch: etag }));
  assert.equal(same.status, 304, "unchanged mail: status");
  assert.equal(await same.text(), "", "304 body");
  // `mail take` moves one file to done/, so the message's box changes.
  const from = `mail/${ADDR}/c-1.md`;
  w.state.chat.files[from.replace("mail/", "done/")] = takenText(w.state.chat.files[from]);
  delete w.state.chat.files[from];
  const changed = await run(w, threadsReq({ ifNoneMatch: etag }));
  assert.equal(changed.status, 200, "after a take: status");
  assert.notEqual(changed.headers.get("etag"), etag, "after a take: ETag");
});

for (const path of ["/threads", "/chat"]) {
  test(`POST, PUT and DELETE on ${path} get 405 and make no upstream call`, async () => {
    for (const method of ["POST", "PUT", "DELETE"]) {
      const w = chatWorld();
      const res = await run(w, req({ key: CHAT_KEY, method, body: null, path }));
      assert.equal(res.status, 405, `${method} ${path}: status`);
      assert.equal(w.calls.length, 0, `${method} ${path}: upstream call count`);
    }
  });
}

const chatPage = { key: null, body: null, method: "GET", path: "/chat" };

test("GET /chat with no key serves chat.html from stable, and reads nothing else", async () => {
  const w = chatWorld();
  const res = await run(w, req(chatPage));
  assert.equal(res.status, 200, "GET /chat: status");
  assert.match(res.headers.get("content-type"), /^text\/html/, "content type");
  assert.deepEqual(w.calls.map((c) => [c.method, c.url]), [["GET", CHAT_URL]], "upstream calls");
  assert.equal(w.calls[0].cf?.cacheEverything, true, "cf.cacheEverything");
  assert.equal(w.calls[0].headers.get("authorization"), null, "the raw read carries a token");
  const html = await res.text();
  assert.equal(html.replace(/ nonce="[^"]+"/g, ""), PAGE_FIXTURE, "the body is not chat.html plus nonces: it holds added data");
});

test("GET /chat puts a fresh nonce on each script that runs, under the chat CSP", async () => {
  const w = chatWorld();
  const seen = [];
  for (let load = 0; load < 2; load++) {
    const res = await run(w, req(chatPage));
    assert.equal(res.status, 200, "GET /chat: status");
    const csp = res.headers.get("content-security-policy") || "";
    const nonce = nonceOf(csp);
    assert.ok(nonce, "no script nonce in the CSP");
    seen.push(nonce);
    const directives = Object.fromEntries(csp.split(";").map((d) => d.trim().split(/\s+/)).map(([name, ...v]) => [name, v.join(" ")]));
    assert.deepEqual(directives, {
      "default-src": "'none'", "script-src": `'nonce-${nonce}'`, "style-src": "'unsafe-inline'", "connect-src": "'self'",
      "form-action": "'none'", "base-uri": "'none'", "frame-ancestors": "'none'", "object-src": "'none'",
    }, "CSP");
    const html = await res.text();
    assert.equal(html.split(` nonce="${nonce}"`).length - 1, 2, "nonce count: the fixture has two scripts that run");
  }
  assert.notEqual(seen[0], seen[1], "the nonce repeats across loads");
});

test("GET /chat whose chat.html read fails gets 502", async () => {
  for (const how of [404, 500, "throw"]) {
    const w = chatWorld();
    w.state.chatHtmlFails = how;
    const res = await run(w, req(chatPage));
    assert.equal(res.status, 502, `read ${how}: status`);
    assert.ok(w.calls.some((c) => c.url === CHAT_URL), `read ${how}: chat.html was never asked for`);
  }
});

/* What a text holds that would turn mail text into markup: the three HTML sinks anywhere, and an on*= attribute in a
   tag. One forward pass reads attributes only in tags, never in a comment or in the text of a script or style. */
function htmlSinks(source) {
  const found = ["innerHTML", "outerHTML", "insertAdjacentHTML"].filter((name) => source.includes(name));
  const markup = /<!--|<([a-z][a-z0-9-]*)((?:[^>"']|"[^"]*"|'[^']*')*)>/gi;
  for (let tag; (tag = markup.exec(source)); ) {
    if (!tag[1]) {
      const end = source.indexOf("-->", tag.index + 2);
      if (end < 0) break;
      markup.lastIndex = end + 3;
      continue;
    }
    for (const [, name] of tag[2].matchAll(/([^\s=/"'>]+)(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?/g)) {
      if (/^on/i.test(name)) found.push(name);
    }
    if (/^(script|style)$/i.test(tag[1])) {
      const close = new RegExp(`</${tag[1]}`, "gi");
      close.lastIndex = markup.lastIndex;
      if (!close.exec(source)) break;
      markup.lastIndex = close.lastIndex;
    }
  }
  return found;
}

test("host/chat.html holds no innerHTML, outerHTML, insertAdjacentHTML or on*= attribute", () => {
  // The scan itself first: what it must find, and what it must pass over.
  assert.deepEqual(htmlSinks(`<a href="x" onclick="y()">a</a><img src=x ONERROR=y>`), ["onclick", "ONERROR"], "scan: attributes");
  assert.deepEqual(htmlSinks("<script>a.innerHTML = b; c.outerHTML; d.insertAdjacentHTML()</script>"),
    ["innerHTML", "outerHTML", "insertAdjacentHTML"], "scan: sinks");
  assert.deepEqual(htmlSinks(`<p title="/* onclick=1">Don't</p><!-- <a onclick=1> --><script>el.onclick = f; const s = "//", t = \`
<b onload=1>
\`;</script><style>a::after{content:"<i onclick=1>"}</style>`), [], "scan: strings, comments, a template literal, a lone quote");
  const file = resolve(dirname(fileURLToPath(import.meta.url)), "chat.html");
  assert.ok(existsSync(file), "host/chat.html is missing");
  assert.deepEqual(htmlSinks(readFileSync(file, "utf8")), [], "host/chat.html");
});

/* ---------- the chat view: POST /chat/send ---------- */

const SESSION = "cloud/session_01AbC";
const CHAT_SEND = { to: SESSION, id: "0a1b2c3d4e5f", body: "Which branch? — café ✓" };
const chatSendReq = ({ key = SEND_KEY, body = CHAT_SEND, method = "POST" } = {}) =>
  req({ key, method, body: method === "GET" ? null : body, path: "/chat/send" });
const fileUrl = (folder, to = SESSION, id = CHAT_SEND.id) =>
  `https://api.github.com/repos/${MAILBOX}/contents/${folder}/${to}/${id}.md`;
/* The text the Worker must write for CHAT_SEND with these fields, from the builder message.test.mjs holds to Python. */
const chatText = ({ to = SESSION, id = CHAT_SEND.id, kind = "request", re = null, body = CHAT_SEND.body } = {}) =>
  buildMessage(id, "chat/writer", to, kind, re, 1, body);
const UNCERTAIN = /may have gone through; send the same id again/;

const SESSION_ADDRS = {
  "a cloud session": SESSION,
  "a PC repo address": "pc/host/owner-repo",
  "a PC session address": "pc/host/owner-repo/0a1b2c3d",
};
for (const [what, to] of Object.entries(SESSION_ADDRS)) {
  test(`POST /chat/send to ${what} writes one request from chat/<label> on branch mail`, async () => {
    const w = world();
    const res = await run(w, chatSendReq({ body: { ...CHAT_SEND, to } }));
    assert.equal(res.status, 200, "chat send: status");
    assert.deepEqual(await res.json(), { id: CHAT_SEND.id }, "chat send: reply");
    assert.equal(puts(w).length, 1, "chat send: PUT count");
    const { url, branch, text } = fileOf(puts(w)[0]);
    assert.equal(url, fileUrl("mail", to), "chat send: PUT path");
    assert.equal(branch, "mail", "chat send: PUT branch");
    assert.equal(text, chatText({ to }), "chat send: message text");
    assert.equal(JSON.parse(puts(w)[0].body).message, `page send ${CHAT_SEND.id}`, "chat send: commit message");
    assert.equal(puts(w)[0].headers.get("authorization"), `Bearer ${w.tokens[0]}`, "chat send: PUT authorization");
  });
}

test("POST /chat/send of a reply writes kind reply and the re id", async () => {
  const w = world();
  const res = await run(w, chatSendReq({ body: { ...CHAT_SEND, kind: "reply", re: "r-1" } }));
  assert.equal(res.status, 200, "reply: status");
  assert.equal(fileOf(puts(w)[0]).text, chatText({ kind: "reply", re: "r-1" }), "reply: message text");
});

test("POST /chat/send takes a body of exactly 64 KB", async () => {
  const w = world();
  const res = await run(w, chatSendReq({ body: { ...CHAT_SEND, body: "é".repeat(32 * 1024) } }));
  assert.equal(res.status, 200, "64 KB body: status");
  assert.equal(puts(w).length, 1, "64 KB body: PUT count");
});

/* [label, the key sent, what the env holds]. None may reach GitHub. */
const SEND_REFUSED = [
  ["no key", null, {}],
  ["a wrong key", BAD_KEY, {}],
  ["the page key", KEY, {}],
  ["the chat read key", CHAT_KEY, {}],
  ["the read key", READ_KEY, {}],
  ["the send key with CHAT_SEND_KEY_HASHES unset", SEND_KEY, { CHAT_SEND_KEY_HASHES: undefined }],
  ["the chat read key with CHAT_SEND_KEY_HASHES unset", CHAT_KEY, { CHAT_SEND_KEY_HASHES: undefined }],
  ["the page key with CHAT_SEND_KEY_HASHES unset", KEY, { CHAT_SEND_KEY_HASHES: undefined }],
  ["an empty send key hash list", SEND_KEY, { CHAT_SEND_KEY_HASHES: "" }],
];
for (const [label, key, extra] of SEND_REFUSED) {
  test(`POST /chat/send with ${label} gets 401 and makes no upstream call`, async () => {
    const w = world();
    const res = await run(w, chatSendReq({ key }), { ...w.env, ...extra });
    assert.equal(res.status, 401, `${label}: status`);
    assert.equal(w.calls.length, 0, `${label}: upstream call count`);
  });
}

const SEND_KEY_REFUSED_ON = {
  ...PAGE_KEY_ROUTES,
  "GET /design": { method: "GET", body: null, path: `/design?addr=${ADDR}&item=q-1&design=m1` },
  "GET /threads": { method: "GET", body: null, path: "/threads" },
};
for (const [label, request] of Object.entries(SEND_KEY_REFUSED_ON)) {
  test(`the send key sends on /chat/send and gets 401 on ${label}, with no upstream call`, async () => {
    const w = chatWorld();
    assert.equal((await run(w, chatSendReq())).status, 200, "control, the send key on /chat/send: status");
    const made = w.calls.length;
    const res = await run(w, req({ key: SEND_KEY, ...request }));
    assert.equal(res.status, 401, `${label}: status`);
    assert.equal(w.calls.length, made, `${label}: upstream call count`);
  });
}

/* [what, fields over CHAT_SEND, status, error]. An undefined field is left out of the JSON. */
const SEND_BAD = [
  ...[
    ["a repo address, which is page mail", ADDR],
    ["a chat address", "chat/writer"],
    ["a page address", "page/phone"],
    ["a done path", "done/cloud/x"],
    ["cloud with no id", "cloud"],
    ["a cloud address with an extra part", "cloud/a/b"],
    ["a cloud address that climbs", "cloud/.."],
    ["a PC address with no repo", "pc/host"],
    ["a PC address with an extra part", "pc/host/owner-repo/abc/def"],
    ["a PC address that climbs", "pc/host/../x"],
    ["an empty address", ""],
    ["a number as the address", 7],
    ["no address", undefined],
  ].map(([what, to]) => [what, { to }, 400, "address not allowed"]),
  ...["answer", "ask", "read", "undo", "inform", ""].map((kind) => [`kind ${JSON.stringify(kind)}`, { kind }, 400, "bad kind"]),
  ...[["a path as re", "a/b"], ["a climbing re", ".."], ["an empty re", ""], ["a number as re", 5]]
    .map(([what, re]) => [what, { re }, 400, "bad re"]),
  ...[["a path as the id", "a/b"], ["a climbing id", "../x"], ["an empty id", ""], ["no id", undefined]]
    .map(([what, id]) => [what, { id }, 400, "bad id"]),
  ...[["a blank body", " \n\t "], ["an empty body", ""], ["a number as the body", 5], ["no body", undefined]]
    .map(([what, body]) => [what, { body }, 400, "bad body"]),
];
for (const [what, fields, status, error] of SEND_BAD) {
  test(`POST /chat/send with ${what} gets ${status} "${error}" and makes no upstream call`, async () => {
    const w = world();
    const res = await run(w, chatSendReq({ body: { ...CHAT_SEND, ...fields } }));
    assert.equal(res.status, status, `${what}: status`);
    assert.equal((await res.json()).error, error, `${what}: error text`);
    assert.equal(w.calls.length, 0, `${what}: upstream call count`);
  });
}

test("POST /chat/send with a body over 64 KB of UTF-8 gets 413 and makes no upstream call", async () => {
  const w = world();
  const res = await run(w, chatSendReq({ body: { ...CHAT_SEND, body: `${"é".repeat(32 * 1024)}x` } }));
  assert.equal(res.status, 413, "over 64 KB: status");
  assert.ok((await res.json()).error, "over 64 KB: no error text");
  assert.equal(w.calls.length, 0, "over 64 KB: upstream call count");
});

test("POST /chat/send with a request that is not JSON gets 400 \"bad body\" and makes no upstream call", async () => {
  const w = world();
  const request = new Request("https://worker.example/chat/send", { method: "POST", headers: { authorization: `Bearer ${SEND_KEY}` }, body: "{to:" });
  const res = await run(w, request);
  assert.equal(res.status, 400, "not JSON: status");
  assert.equal((await res.json()).error, "bad body", "not JSON: error text");
  assert.equal(w.calls.length, 0, "not JSON: upstream call count");
});

test("POST /chat/send with a send key label that is not path-safe gets 500 and writes nothing", async () => {
  const w = world();
  const res = await run(w, chatSendReq(), { ...w.env, CHAT_SEND_KEY_HASHES: `bad label:${sha256(SEND_KEY)}` });
  assert.equal(res.status, 500, "unsafe label: status");
  assert.ok((await res.json()).error, "unsafe label: no error text");
  assert.equal(puts(w).length, 0, "unsafe label: PUT count");
});

test("GET, PUT and DELETE on /chat/send get 405 and make no upstream call", async () => {
  for (const method of ["GET", "PUT", "DELETE"]) {
    const w = world();
    const res = await run(w, chatSendReq({ method }));
    assert.equal(res.status, 405, `${method} /chat/send: status`);
    assert.equal(w.calls.length, 0, `${method} /chat/send: upstream call count`);
  }
});

/* The done/ read before the PUT: `mail take` moves a message there, so a retry after a take must not write it again. */
test("POST /chat/send reads done/ on branch mail before its PUT, and a 404 lets the PUT go", async () => {
  const w = world();
  const res = await run(w, chatSendReq());
  assert.equal(res.status, 200, "404 from done/: status");
  const order = w.calls.filter((c) => c.url.includes("/contents/")).map((c) => [c.method, c.url]);
  assert.deepEqual(order, [["GET", `${fileUrl("done")}?ref=mail`], ["PUT", fileUrl("mail")]], "404 from done/: file calls in order");
});

test("POST /chat/send of a message already taken answers already:true and writes nothing", async () => {
  const w = world({ files: { [fileUrl("done")]: takenText(chatText()) } });
  const res = await run(w, chatSendReq());
  assert.equal(res.status, 200, "taken: status");
  assert.deepEqual(await res.json(), { id: CHAT_SEND.id, already: true }, "taken: reply");
  assert.equal(puts(w).length, 0, "taken: PUT count");
});

const OTHER_DONE = {
  "another message": takenText(chatText({ body: "something else" })),
  "a longer body that starts with the sent one": takenText(chatText({ body: `${CHAT_SEND.body}\nand more` })),
  "the sent text with no Taken-by line": chatText(),
};
for (const [what, stored] of Object.entries(OTHER_DONE)) {
  test(`POST /chat/send whose done/ file holds ${what} gets 502 that the id is taken, and writes nothing`, async () => {
    const w = world({ files: { [fileUrl("done")]: stored } });
    const res = await run(w, chatSendReq());
    assert.equal(res.status, 502, `${what}: status`);
    const { error } = await res.json();
    assert.match(String(error), /taken/, `${what}: error text`);
    assert.doesNotMatch(String(error), UNCERTAIN, `${what}: a taken id reads as uncertain`);
    assert.equal(puts(w).length, 0, `${what}: PUT count`);
  });
}

for (const failure of [401, 403, 500, "throw"]) {
  test(`POST /chat/send whose done/ read is ${failure} gets 502 "may have gone through" and writes nothing`, async () => {
    const w = world({ gets: [failure] });
    const res = await run(w, chatSendReq());
    assert.equal(res.status, 502, `done/ read ${failure}: status`);
    assert.match(String((await res.json()).error), UNCERTAIN, `done/ read ${failure}: error text`);
    assert.equal(puts(w).length, 0, `done/ read ${failure}: PUT count`);
  });
}

/* The PUT's replies, as POST /send takes them. */
test("POST /chat/send whose PUT gets 422 for its own text answers already:true", async () => {
  const w = world({ files: { [fileUrl("mail")]: chatText() } });
  const res = await run(w, chatSendReq());
  assert.equal(res.status, 200, "422, same text: status");
  assert.deepEqual(await res.json(), { id: CHAT_SEND.id, already: true }, "422, same text: reply");
});

test("POST /chat/send whose PUT gets 422 for another file gets 502 that the id is taken", async () => {
  const w = world({ files: { [fileUrl("mail")]: chatText({ body: "something else" }) } });
  const res = await run(w, chatSendReq());
  assert.equal(res.status, 502, "422, other text: status");
  assert.match(String((await res.json()).error), /taken/, "422, other text: error text");
});

test("POST /chat/send whose first PUT gets 409 puts once more and answers 200", async () => {
  const w = world({ puts: [409] });
  const res = await run(w, chatSendReq());
  assert.equal(res.status, 200, "one 409: status");
  assert.equal(puts(w).length, 2, "one 409: PUT count");
});

test("POST /chat/send whose two PUTs get 409 gets 503", async () => {
  const w = world({ puts: [409, 409] });
  const res = await run(w, chatSendReq());
  assert.equal(res.status, 503, "two 409s: status");
  assert.ok((await res.json()).error, "two 409s: no error text");
  assert.equal(puts(w).length, 2, "two 409s: PUT count");
});

for (const failure of [502, 504, "throw"]) {
  test(`POST /chat/send whose PUT is ${failure} gets 502 "may have gone through"`, async () => {
    const w = world({ puts: [failure] });
    const res = await run(w, chatSendReq());
    assert.equal(res.status, 502, `PUT ${failure}: status`);
    assert.match(String((await res.json()).error), UNCERTAIN, `PUT ${failure}: error text`);
  });
}

/* ---------- every repo of the org, with no list entry ---------- */

const ORG_ADDR = "repo/swlshiv-degen";
const ORG_REPO = "swlshiv/degen";
const OUTSIDE_ADDR = "repo/compassdc-q_max";
const repoFiles = (extra = {}) => ({ view: designView(), status: STATUS, meta: metaFile("Degen desk", "#0a7f5a"), ...extra });
/* A world where swlshiv/degen is a repo that no env list names. */
function orgWorld(files = repoFiles()) {
  const w = world();
  w.state.repos[ORG_REPO] = files;
  return w;
}
const contentsOf = (repo, path, ref = STORE_BRANCH) => `https://api.github.com/repos/${repo}/contents/${path}?ref=${ref}`;
const readsOf = (w, part) => w.calls.filter((c) => c.method === "GET" && c.url.includes(part));

test("an org repo in no list serves /state, /status and /design from swlshiv/<name> at roadmap", async () => {
  for (const name of ["degen", "frag-head-beta"]) {
    const addr = `repo/swlshiv-${name}`;
    const repo = `swlshiv/${name}`;
    const w = world();
    w.state.repos[repo] = repoFiles();
    for (const route of ["/state", "/status"]) {
      const res = await run(w, readReq({ route, addr }));
      assert.equal(res.status, 200, `GET ${route} of ${addr}: status`);
      const file = contentsOf(repo, `waiting/${BODY_OF[route]}.json`);
      assert.equal(readsOf(w, file).length, 1, `GET ${route} of ${addr}: no read of ${file}`);
    }
    const res = await run(w, readReq({ route: "/design", addr }));
    assert.equal(res.status, 200, `GET /design of ${addr}: status`);
    assert.equal(await res.text(), MOCKUP, `GET /design of ${addr}: body`);
    assert.equal(readsOf(w, contentsOf(repo, MOCKUP_FILE, COMMIT)).length, 1, `GET /design of ${addr}: mockup read`);
  }
});

test("an org repo in no list is an address for GET /, GET /mail and POST /undo", async () => {
  const w = orgWorld();
  const { res } = await getPage(w, `/?addr=${encodeURIComponent(ORG_ADDR)}`);
  assert.equal(res.status, 200, "GET /?addr= of an org repo: status");
  assert.equal((await run(w, readReq({ route: "/mail", addr: ORG_ADDR }))).status, 200, "GET /mail of an org repo: status");
  const gone = await run(w, undo({ body: { addr: ORG_ADDR, id: "ans-1" } }));
  assert.equal(gone.status, 404, "POST /undo of an org repo with no such mail: status");
});

test("another owner's or a malformed address gets 400 with no upstream call (control)", async () => {
  const bad = ["repo/other-repo", OUTSIDE_ADDR, "repo/swlshivx-degen", "swlshiv-degen", "pc/host/repo", "repo/swlshiv-",
    "repo/swlshiv-.", "repo/swlshiv-..", "repo/swlshiv-a/b", "repo/swlshiv-a b", "repo/swlshiv-a?ref=x", "repo/swlshiv-a%2F.."];
  for (const addr of bad) {
    const w = world();
    for (const request of [readReq({ addr }), readReq({ route: "/status", addr }), req({ body: { ...GOOD, addr } })]) {
      const where = `${new URL(request.url).pathname} of ${JSON.stringify(addr)}`;
      assert.equal((await run(w, request)).status, 400, `${where}: status`);
    }
    assert.equal(w.calls.length, 0, `${addr}: upstream call count`);
  }
});

test("a STORE_REPOS entry maps a repo outside the org, with no other list", async () => {
  const w = world();
  w.state.repos["compassdc/q_max"] = repoFiles();
  const env = { ...w.env, STORE_REPOS: `${OUTSIDE_ADDR}=compassdc/q_max@${STORE_BRANCH}` };
  const res = await run(w, readReq({ route: "/status", addr: OUTSIDE_ADDR }), env);
  assert.equal(res.status, 200, "GET /status of an exception address: status");
  assert.equal(readsOf(w, contentsOf("compassdc/q_max", "waiting/status.json")).length, 1, "the exception's status read");
});

/* ---------- POST /send: only to a repo that is marked hosted ---------- */

/* The checks cost a send two reads, GET /repos/{owner}/{repo} and the Contents API GET of waiting/meta/page.json, and
   with a read App one token request more while that App's token is cold. */
test("a send to a marked org repo in no list is written, at the cost of two reads", async () => {
  const w = orgWorld();
  const res = await run(w, req({ body: { ...GOOD, addr: ORG_ADDR } }));
  assert.equal(res.status, 200, "send to a marked repo: status");
  assert.deepEqual(puts(w).map((c) => c.url), [MESSAGE_PATH.replace(ADDR, ORG_ADDR)], "send to a marked repo: PUT");
  const others = w.calls.filter((c) => c.method !== "PUT" && !c.url.includes("/access_tokens"));
  const reads = [`https://api.github.com/repos/${ORG_REPO}`, contentsOf(ORG_REPO, "waiting/meta/page.json")];
  assert.deepEqual(others.map((c) => c.url).sort(), reads, "the extra reads of a send");
  assert.equal(tokenCalls(w).length, 1, "token requests of a send with no read App");
});

const UNMARKED = {
  "has no meta/page file": undefined,
  "has no hosted key": metaFile("Degen desk", "#0a7f5a", {}),
  "holds hosted false": metaFile("Degen desk", "#0a7f5a", { hosted: false }),
  'holds hosted "true", a string': metaFile("Degen desk", "#0a7f5a", { hosted: "true" }),
};
for (const [what, meta] of Object.entries(UNMARKED)) {
  test(`a send to a repo that ${what} is refused with a plain error and writes nothing`, async () => {
    const w = orgWorld(repoFiles({ meta }));
    // The list entry is what lets the old code reach its write; the mark alone must refuse it.
    const env = { ...w.env, ALLOWED_ADDRS: `${ADDR},${ORG_ADDR}` };
    const res = await run(w, req({ body: { ...GOOD, addr: ORG_ADDR } }), env);
    assert.equal(puts(w).length, 0, `unmarked repo (${what}): PUT count`);
    w.store.set(mailUrl(ORG_ADDR), GOOD_TEXT);
    const undone = await run(w, undo({ body: { addr: ORG_ADDR, id: "ans-1" } }), env);
    assert.equal(deletes(w).length, 0, `unmarked repo (${what}): DELETE count`);
    assert.equal(undone.status, 403, `unmarked repo (${what}): undo status`);
    assert.ok(res.status >= 400 && res.status < 500 && res.status !== 401, `unmarked repo (${what}): status ${res.status}`);
    const { error } = await res.json();
    assert.ok(typeof error === "string" && error !== "", `unmarked repo (${what}): no reason in the reply`);
    if (meta === undefined) {
      assert.equal(res.status, 403, `unmarked repo (${what}): status`);
      assert.equal(repoReads(w, ORG_REPO).length, 1, `unmarked repo (${what}): repo reads`);
    }
  });
}

/* ---------- a repo the token cannot see, or that has another name ---------- */

const CANNOT_READ = /repo(sitory)?\b[^.]*cannot be read/i;
const UNSEEN = {
  "GET /status": () => readReq({ route: "/status", addr: ORG_ADDR }),
  "GET /state": () => readReq({ addr: ORG_ADDR }),
  "POST /send": () => req({ body: { ...GOOD, addr: ORG_ADDR } }),
};
for (const [what, ask] of Object.entries(UNSEEN)) {
  test(`${what} of a repo the token cannot see gets 502 that says so, and writes nothing`, async () => {
    const w = world(); // ORG_REPO is not a repo the token sees: every read of it is 404.
    const res = await run(w, ask());
    assert.equal(res.status, 502, `${what}, unseen repo: status`);
    assert.match(String((await res.json()).error), CANNOT_READ, `${what}, unseen repo: error text`);
    assert.equal(repoReads(w, ORG_REPO).length, 1, `${what}, unseen repo: repo reads`);
    assert.equal(puts(w).length, 0, `${what}, unseen repo: PUT count`);
  });
}

test("a missing status file whose repo read fails is 502, never none yet", async () => {
  for (const how of ["throw", 403, 500]) {
    const w = orgWorld(repoFiles({ status: undefined }));
    w.state.repoFails = how;
    const res = await run(w, readReq({ route: "/status", addr: ORG_ADDR }));
    assert.equal(res.status, 502, `repo read ${how}: status`);
  }
});

test("a send whose repo read fails gets 502 and writes nothing", async () => {
  for (const how of ["throw", 403, 500]) {
    const w = world();
    w.state.repoFails = how;
    const res = await run(w, req());
    assert.equal(puts(w).length, 0, `repo read ${how}: PUT count`);
    assert.equal(res.status, 502, `repo read ${how}: status`);
  }
});

/* GitHub serves a repo's files under any case of its name, so only `full_name` tells the two apart. */
test("a send to an address in another case than the repo's name gets 400 with the right name, and writes nothing", async () => {
  const w = world();
  w.state.repos["swlshiv/claude-settings"] = repoFiles();
  const res = await run(w, req({ body: { ...GOOD, addr: "repo/swlshiv-Claude-SETTINGS" } }));
  assert.equal(puts(w).length, 0, "other case: PUT count");
  assert.equal(res.status, 400, "other case: status");
  assert.match(String((await res.json()).error), /swlshiv[/-]claude-settings/, "other case: the reply names the repo");
});

for (const [what, to, named] of [["renamed", "swlshiv/degen-two", /degen-two/], ["moved to another owner", "other-org/degen", /other-org[/-]degen/]]) {
  test(`a send to a repo that was ${what} gets 400 with the right name, and writes nothing`, async () => {
    const w = world();
    w.state.repos[to] = repoFiles();
    w.state.moved = { [ORG_REPO]: to };
    const res = await run(w, req({ body: { ...GOOD, addr: ORG_ADDR } }));
    assert.equal(puts(w).length, 0, `${what}: PUT count`);
    assert.equal(res.status, 400, `${what}: status`);
    assert.match(String((await res.json()).error), named, `${what}: the reply names the repo`);
  });
}

/* The 301 of a send's repo read is fetched by hand, with the App's token, so only GitHub's API may be its target. */
for (const location of ["https://api.github.com.evil.example/x", "https://api.github.com@evil.example/x", "http://api.github.com/x"]) {
  test(`a send whose repo read is a 301 to ${location} gets 502, never fetches it and writes nothing`, async () => {
    const w = world();
    w.state.repos["swlshiv/old"] = repoFiles();
    w.state.repoLocation = location;
    const res = await run(w, req({ body: { ...GOOD, addr: "repo/swlshiv-old" } }));
    assert.equal(w.calls.filter((c) => c.url === location).length, 0, `301 to ${location}: calls to it`);
    assert.equal(res.status, 502, `301 to ${location}: status`);
    assert.equal(puts(w).length, 0, `301 to ${location}: PUT count`);
  });
}

const MOVED_READS = [["/status", ORG_REPO, ORG_ADDR], ["/state", ORG_REPO, ORG_ADDR], ["/design", ORG_REPO, ORG_ADDR], ["/mail", MAILBOX, ADDR]];
for (const [route, from, addr] of MOVED_READS) {
  test(`GET ${route} of a moved repo gets 502: the read does not follow the redirect`, async () => {
    const w = orgWorld();
    const to = "swlshiv/moved-here";
    // What a followed redirect would find: the other repo's files, or the other mailbox's open mail.
    w.state.repos[to] = repoFiles();
    w.store.set(MESSAGE_PATH.replace(MAILBOX, to), GOOD_TEXT);
    w.state.moved = { [from]: to };
    const res = await run(w, readReq({ route, addr }));
    assert.equal(res.status, 502, `GET ${route} of a moved repo: status`);
  });
}

/* ---------- a read App set wrong: every read route says the same ---------- */

for (const [what, unset, extra] of [
  ["set in part", "READ_APP_PRIVATE_KEY", {}],
  ["holding a PKCS#1 key", null, { READ_APP_PRIVATE_KEY: pkcs1Key }],
]) {
  test(`GET /state with a read App ${what} gets the 500 and words of GET /status`, async () => {
    const w = withReadApp(world());
    const env = { ...w.env, ...extra };
    if (unset) delete env[unset];
    const status = await run(w, readReq({ route: "/status" }), env);
    assert.equal(status.status, 500, "control, GET /status: status");
    const state = await run(w, readReq(), env);
    assert.equal(state.status, 500, `read App ${what}: GET /state status`);
    assert.deepEqual(await state.json(), await status.json(), `read App ${what}: GET /state words`);
  });
}

test("a send whose page mark cannot be read gets 502 and writes nothing", async () => {
  for (const how of ["throw", 403, 500]) {
    const w = world();
    w.state.metaFails = how;
    const res = await run(w, req());
    assert.equal(puts(w).length, 0, `mark read ${how}: PUT count`);
    assert.equal(res.status, 502, `mark read ${how}: status`);
    w.store.set(MESSAGE_PATH, GOOD_TEXT);
    const undone = await run(w, undo());
    assert.equal(deletes(w).length, 0, `mark read ${how}: DELETE count`);
    assert.equal(undone.status, 502, `mark read ${how}: undo status`);
  }
});

/* ---------- SEND_ONLY_ADDRS: the writes held to the listed addresses ---------- */

const HELD_TO = "repo/swlshiv-page-test";
const mailUrl = (addr) => MESSAGE_PATH.replace(ADDR, addr);
/* A world where ADDR, an org repo and HELD_TO would each take a write with the var `*`: each is an allowed address of a
   marked repo and holds one open page mail, ans-1. */
function heldWorld() {
  const w = orgWorld();
  for (const addr of [ADDR, ORG_ADDR, HELD_TO]) w.store.set(mailUrl(addr), GOOD_TEXT);
  w.env = { ...w.env, ALLOWED_ADDRS: `${ADDR},${HELD_TO}`, STORE_REPOS: `${w.env.STORE_REPOS},${HELD_TO}=${STORE_REPO}@${STORE_BRANCH}` };
  return w;
}
const writesOf = (w) => w.calls.filter((c) => (c.method === "PUT" || c.method === "DELETE") && c.url.includes("/contents/"));
const HELD_ROUTES = {
  "/send": (addr) => req({ body: { ...GOOD, addr, id: "ans-2" } }),
  "/undo": (addr) => undo({ body: { addr, id: "ans-1" } }),
};

const unmarkedFile = metaFile("Page test", "#123456", {});
const UNMARKED_VIEW = '{"v":1,"items":{},"meta":{}}';
/* The states of a store whose page mark does not say hosted, or cannot be read. */
const NO_MARK = {
  "no mark file": (state) => { state.meta = undefined; state.view = UNMARKED_VIEW; },
  "a mark with no hosted key": (state) => { state.meta = unmarkedFile; state.view = UNMARKED_VIEW; },
  "a mark that cannot be read": (state) => { state.metaFails = 500; state.view = UNMARKED_VIEW; },
};

for (const [path, ask] of Object.entries(HELD_ROUTES)) {
  test(`POST ${path} with SEND_ONLY_ADDRS set refuses every other address and writes nothing`, async () => {
    for (const addr of [ADDR, ORG_ADDR]) {
      const control = heldWorld();
      assert.equal((await run(control, ask(addr))).status, 200, `control, ${addr} with the var *: status`);
      const w = heldWorld();
      const res = await run(w, ask(addr), { ...w.env, SEND_ONLY_ADDRS: HELD_TO });
      assert.equal(res.status, 400, `${addr}, not listed: status`);
      assert.equal(writesOf(w).length, 0, `${addr}, not listed: write count`);
    }
  });

  test(`POST ${path} with SEND_ONLY_ADDRS set writes for the listed address`, async () => {
    for (const [what, set] of Object.entries(NO_MARK)) {
      const w = heldWorld();
      set(w.state);
      const res = await run(w, ask(HELD_TO), { ...w.env, SEND_ONLY_ADDRS: HELD_TO });
      assert.equal(res.status, 200, `listed address, ${what}: status`);
      assert.equal(writesOf(w).length, 1, `listed address, ${what}: write count`);
    }
  });

  for (const value of [undefined, "", "   ", ",", " , , "]) {
    test(`POST ${path} with SEND_ONLY_ADDRS ${value === undefined ? "unset" : JSON.stringify(value)} refuses every address and writes nothing`, async () => {
      for (const addr of [ADDR, ORG_ADDR, HELD_TO]) {
        const w = heldWorld();
        const env = { ...w.env, SEND_ONLY_ADDRS: value };
        if (value === undefined) delete env.SEND_ONLY_ADDRS;
        const res = await run(w, ask(addr), env);
        assert.equal(res.status, 400, `${addr}: status`);
        assert.equal(writesOf(w).length, 0, `${addr}: write count`);
      }
    });
  }
}

/* The committed settings file: its text, and each `NAME = "value"` line, comments left out. */
const committedToml = () => readFileSync(new URL("./wrangler.toml", import.meta.url), "utf8");
const committedVars = () => Object.fromEntries([...committedToml().matchAll(/^([A-Z_]+) = "([^"]*)"/gm)].map((m) => [m[1], m[2]]));

test("the committed wrangler.toml lets a repo marked hosted send and undo, and no other, so the deploy alone opens nothing", async () => {
  const vars = committedVars();
  const SELF_REPO = "swlshiv/claude-settings";
  /* claude-settings as `mark` marks it, under the three committed address vars. The store of the test address is unmarked. */
  const committedWorld = (mark) => {
    const w = world();
    w.state.meta = undefined;
    w.state.repos[SELF_REPO] = repoFiles({ meta: mark });
    for (const addr of [ADDR, HELD_TO]) w.store.set(mailUrl(addr), GOOD_TEXT);
    for (const name of ["SEND_ONLY_ADDRS", "ALLOWED_ADDRS", "STORE_REPOS"]) {
      delete w.env[name];
      if (name in vars) w.env[name] = vars[name];
    }
    return w;
  };
  const marked = metaFile("claude-settings", "#123456");
  for (const [path, ask] of Object.entries(HELD_ROUTES)) {
    const w = committedWorld(marked);
    const res = await run(w, ask(ADDR));
    assert.equal(res.status, 200, `POST ${path} for claude-settings marked hosted: status`);
    assert.equal(writesOf(w).length, 1, `POST ${path} for claude-settings marked hosted: write count`);
    const refused = {
      "claude-settings with no mark file": [ADDR, undefined],
      "claude-settings marked hosted false": [ADDR, metaFile("claude-settings", "#123456", { hosted: false })],
      "the test address, claude-settings marked hosted": [HELD_TO, marked],
      "the test address, claude-settings unmarked": [HELD_TO, undefined],
    };
    for (const [what, [addr, mark]] of Object.entries(refused)) {
      const w = committedWorld(mark);
      const res = await run(w, ask(addr));
      assert.equal(res.status, 403, `POST ${path}, ${what}: status`);
      assert.equal(writesOf(w).length, 0, `POST ${path}, ${what}: write count`);
    }
  }
  const { text } = await getPage(committedWorld(marked), "/");
  const { fileMax, ...named } = JSON.parse((CONFIG_BLOCK.exec(text) || [])[1] || "{}"); // fileMax is the /file cases' claim
  assert.deepEqual(named, { addr: ADDR }, "GET / with no addr: the address the page opens with");
});

test("the committed wrangler.toml sets no READ_ name as a var, and its comment lists each as a secret", () => {
  const names = ["READ_APP_ID", "READ_INSTALLATION_ID", "READ_APP_PRIVATE_KEY", "READ_KEY_HASHES"];
  const vars = committedVars();
  assert.deepEqual(names.filter((name) => name in vars), [], "wrangler.toml: a var that clashes with the secret of the same name");
  const comments = [...committedToml().matchAll(/^# ?(.*)$/gm)].map((m) => m[1]).join(" ");
  const secrets = (/Secrets are never listed here:([^.]*)\./.exec(comments) || [])[1] || "";
  assert.deepEqual(names.filter((name) => !new RegExp(`\\b${name}\\b`).test(secrets)), [], "wrangler.toml: READ_ names its list of secrets leaves out");
});

/* ---------- GET /state: takesSends, the answer POST /send and POST /undo act on ---------- */

async function stateOf(w, addr, only) {
  const res = await run(w, readReq({ addr }), { ...w.env, SEND_ONLY_ADDRS: only });
  assert.equal(res.status, 200, "GET /state: status");
  return { res, body: await res.json() };
}

test("GET /state says takesSends true for an address SEND_ONLY_ADDRS names, whatever its page mark", async () => {
  for (const [what, set] of Object.entries(NO_MARK)) {
    const w = heldWorld();
    set(w.state);
    const { body } = await stateOf(w, HELD_TO, HELD_TO);
    assert.equal(body.takesSends, true, `named address, ${what}: takesSends`);
  }
});

test("GET /state under SEND_ONLY_ADDRS * takes takesSends from the page mark, and leaves it out when the mark cannot be read", async () => {
  const marks = { "hosted true": [metaFile("Page test", "#123456"), true], "hosted false": [metaFile("Page test", "#123456", { hosted: false }), false], "no hosted key": [unmarkedFile, false], "no mark file": [undefined, false] };
  for (const [what, [meta, takes]] of Object.entries(marks)) {
    const w = world();
    w.state.meta = meta;
    w.state.view = UNMARKED_VIEW;
    const { body } = await stateOf(w, ADDR, "*");
    assert.equal(body.takesSends, takes, `${what}: takesSends`);
  }
  for (const how of ["throw", 403, 500]) {
    const w = world();
    w.state.metaFails = how;
    w.state.view = UNMARKED_VIEW;
    const { body } = await stateOf(w, ADDR, "*");
    assert.ok(!("takesSends" in body), `mark read ${how}: takesSends is ${body.takesSends}, not left out`);
  }
});

test("GET /state says takesSends false for an address SEND_ONLY_ADDRS does not allow, marked or not", async () => {
  for (const only of [HELD_TO, "", undefined]) {
    const w = world();
    const { body } = await stateOf(w, ADDR, only);
    assert.equal(body.takesSends, false, `SEND_ONLY_ADDRS ${JSON.stringify(only)}: takesSends`);
  }
});

test("GET /state's ETag changes when takesSends does, with the view and the mail unchanged", async () => {
  const w = world();
  const { res: first } = await stateOf(w, ADDR, "*");
  const env = { ...w.env, SEND_ONLY_ADDRS: HELD_TO };
  const second = await run(w, readReq({ ifNoneMatch: etagOf(first) }), env);
  assert.equal(second.status, 200, "GET /state with the old ETag after takesSends changed: status");
  assert.notEqual(etagOf(second), etagOf(first), "GET /state: ETag after takesSends changed");
});

/* ---------- the two Apps: store reads take the read App's token, mail takes the mailbox App's ---------- */

/* `w` with the read App set. Its installation id is the case's own, so no token cache is shared. */
function withReadApp(w) {
  w.readInstall = `9${w.installId}`;
  w.env = { ...w.env, READ_APP_ID: "7777", READ_INSTALLATION_ID: w.readInstall, READ_APP_PRIVATE_KEY: readPrivateKey };
  return w;
}
const upstream = (w) => w.calls.filter((c) => !c.url.includes("/access_tokens"));
/* Each call is made with a token of the App whose side of the split it is on: mail is the mailbox repo's files and its
   GraphQL reads; every other call is a store read. */
function assertApps(w, calls, label) {
  assert.ok(calls.length, `${label}: no call was made`);
  for (const c of calls) {
    const mail = c.url.includes(`/repos/${MAILBOX}/`) || (c.url === GRAPHQL && !/\borganization\b/.test(c.body));
    assert.equal(w.installOf(c), mail ? w.installId : w.readInstall, `${label}: the ${mail ? "mailbox" : "read"} App's token on ${c.url}`);
  }
}

test("with a read App, the view, status and design reads take its token and the mail reads do not", async () => {
  const w = withReadApp(designWorld());
  for (const route of ["/state", "/status", "/design", "/mail"]) {
    const res = await run(w, readReq({ route }));
    assert.equal(res.status, 200, `GET ${route}: status`);
  }
  assertApps(w, upstream(w), "the read routes");
});

test("the read App's token request is a JWT of READ_APP_ID, signed by READ_APP_PRIVATE_KEY", async () => {
  const w = withReadApp(world());
  await run(w, readReq({ route: "/status" }));
  const [call] = tokenCalls(w);
  assert.equal(call.url, `https://api.github.com/app/installations/${w.readInstall}/access_tokens`, "token request URL");
  const [head, payload, sig] = call.headers.get("authorization").replace("Bearer ", "").split(".");
  assert.equal(JSON.parse(Buffer.from(payload, "base64url")).iss, "7777", "JWT iss");
  assert.ok(createVerify("RSA-SHA256").update(`${head}.${payload}`).verify(readPublicKey, sig, "base64url"), "JWT signature");
});

test("with a read App, a send reads the mark with its token and writes with the mailbox App's", async () => {
  const w = withReadApp(world());
  const res = await run(w, req());
  assert.equal(res.status, 200, "send: status");
  assert.equal(readsOf(w, "waiting/meta/page.json").length, 1, "send: no read of the page mark");
  assertApps(w, upstream(w), "a send");
  assert.equal(tokenCalls(w).length, 2, "token requests of a cold send with a read App");
});

test("with a read App, a file read answered 401 asks for a new token of the read App", async () => {
  const w = withReadApp(designWorld());
  w.state.mockupFails = 401;
  assert.equal((await run(w, designReq())).status, 502, "file read answered 401: status");
  w.state.mockupFails = false;
  assert.equal((await run(w, designReq())).status, 200, "the next request: status");
  const asked = tokenCalls(w).map((c) => c.url.includes(`/${w.readInstall}/`));
  assert.deepEqual(asked, [true, true], "the token requests, both for the read App");
});

/* ---------- GET /repos ---------- */

const reposReq = ({ key = KEY } = {}) => req({ key, body: null, method: "GET", path: "/repos" });
const node = (name, meta) => ({ name, object: meta === null ? null : { text: meta, isTruncated: false } });
const ORG_NODES = [
  node("degen", metaFile("Degen desk", "#0a7f5a")),
  node("banchi", metaFile("Banchi", "#111111", {})),
  node("home", null),
  node("joyous", metaFile("Joyous", "#222222", { hosted: false })),
  node("mailaudit", metaFile("Mail audit", "#333333", { hosted: "true" })),
  node("frag-head-beta", metaFile("Frag head", "#8844aa")),
];
const LISTED = [
  { addr: "repo/swlshiv-degen", name: "Degen desk", colour: "#0a7f5a" },
  { addr: "repo/swlshiv-frag-head-beta", name: "Frag head", colour: "#8844aa" },
];
/* GET /repos needs the read App, so its world has one. */
function listWorld(pages = [ORG_NODES], fail = null) {
  const w = withReadApp(world());
  w.state.org = { pages, fail };
  return w;
}
const listed = async (res) => (await res.json()).repos.slice().sort((a, b) => a.addr.localeCompare(b.addr));

for (const [label, key, extra = {}] of [
  ["no key", null],
  ["a wrong key", BAD_KEY],
  ["the read key with READ_KEY_HASHES unset", READ_KEY, { READ_KEY_HASHES: undefined }],
  ["the read key with READ_KEY_HASHES empty", READ_KEY, { READ_KEY_HASHES: "" }],
]) {
  test(`GET /repos with ${label} gets 401 and makes no upstream call`, async () => {
    const w = listWorld();
    const res = await run(w, reposReq({ key }), { ...w.env, ...extra });
    assert.equal(res.status, 401, `GET /repos, ${label}: status`);
    assert.equal(w.calls.length, 0, `GET /repos, ${label}: upstream call count`);
  });
}

test("GET /repos lists only the org's marked repos, each with its address, name and colour", async () => {
  const w = listWorld();
  const res = await run(w, reposReq());
  assert.equal(res.status, 200, "GET /repos: status");
  assert.deepEqual(await listed(res), LISTED, "GET /repos: the list");
  const [call, more] = graphQL(w);
  assert.equal(more, undefined, "GET /repos of one page made a second GraphQL call");
  assert.match(call.body, /roadmap:waiting\/meta\/page\.json/, "the query names no mark file on roadmap");
  assert.match(call.body, /swlshiv/, "the query names no org");
  assert.equal(w.installOf(call), w.readInstall, "GET /repos: the read App's token");
});

test("GET /repos sends the repo's own name for a mark's bad name, and null for a bad colour", async () => {
  // [repo, the mark's name, the mark's brand, the name sent, the colour sent]
  const rows = [
    ["number-name", 7, "#111111", "number-name", "#111111"],
    ["object-name", { a: "b" }, "#222222", "object-name", "#222222"],
    ["null-name", null, "#333333", "null-name", "#333333"],
    ["empty-name", "", "#444444", "empty-name", "#444444"],
    ["blank-name", "   ", "#555555", "blank-name", "#555555"],
    ["good-name", "Good name", "#666666", "Good name", "#666666"],
    ["number-colour", "Number colour", 7, "Number colour", null],
  ];
  const w = listWorld([rows.map(([repo, name, brand]) => node(repo, metaFile(name, brand)))]);
  const res = await run(w, reposReq());
  assert.equal(res.status, 200, "GET /repos with bad mark fields: status");
  const want = rows.map(([repo, , , name, colour]) => ({ addr: `repo/swlshiv-${repo}`, name, colour }));
  assert.deepEqual(await listed(res), want.sort((a, b) => a.addr.localeCompare(b.addr)), "GET /repos: a mark's name or colour");
});

test("GET /repos with no read App gets 500 that names the READ_ settings, never a short list", async () => {
  const w = listWorld();
  const env = { ...w.env };
  const names = ["READ_APP_ID", "READ_INSTALLATION_ID", "READ_APP_PRIVATE_KEY"];
  for (const name of names) delete env[name];
  const res = await run(w, reposReq(), env);
  assert.equal(res.status, 500, "GET /repos, no read App: status");
  const body = await res.json();
  assert.equal(body.repos, undefined, "GET /repos, no read App: a list was sent");
  for (const name of names) assert.ok(String(body.error).includes(name), `GET /repos, no read App: the error does not name ${name}`);
});

test("GET /repos lists the repos of every page of the org", async () => {
  const w = listWorld([ORG_NODES.slice(0, 3), ORG_NODES.slice(3)]);
  const res = await run(w, reposReq());
  assert.equal(res.status, 200, "GET /repos over two pages: status");
  assert.deepEqual(await listed(res), LISTED, "GET /repos over two pages: the list");
});

const CUT = { name: "cut", object: { text: '{"hosted":', isTruncated: true } };
for (const [what, pages, fail] of [
  ["holds errors beside partial data", [ORG_NODES], "errors"],
  ["is answered 500", [ORG_NODES], 500],
  ["throws", [ORG_NODES], "throw"],
  ["names no organization", [ORG_NODES], "no organization"],
  ["cuts a mark file short", [[...ORG_NODES, CUT]], null],
]) {
  test(`GET /repos whose GraphQL read ${what} gets 502, never a short list`, async () => {
    const w = listWorld(pages, fail);
    const res = await run(w, reposReq());
    assert.equal(res.status, 502, `GraphQL read ${what}: status`);
    const body = await res.json();
    assert.equal(body.repos, undefined, `GraphQL read ${what}: a list was sent`);
    assert.ok(typeof body.error === "string" && body.error !== "", `GraphQL read ${what}: no reason in the reply`);
  });
}

/* ---------- /file: the bytes of a file on an ask (docs/plans/page-files.md, page item 1465 a) ---------- */

/* POST /file?addr= takes the body of GitHub's blob create, {"content": <base64>, "encoding": "base64"}, as the phone wrote
   it, and replies {"id": <the file's commit>}. GET /file?addr=&id= replies the file's bytes. DELETE /file?addr=&id= takes
   them back. The fake below adds GitHub's git database routes to world(), and leaves every other call to it. */
const GIT = `https://api.github.com/repos/${MAILBOX}/git`;
const fileAtCommit = (id) => `https://api.github.com/repos/${MAILBOX}/contents/file?ref=${id}`;
const FILE_ID = "9".repeat(39) + "a";
const BLOB_BODY = JSON.stringify({ content: Buffer.from("png bytes").toString("base64"), encoding: "base64" });
const sha1 = (text) => createHash("sha1").update(text).digest("hex");

/* `fails` maps a step, "blobs", "trees", "commits" or "refs", to a status or "throw". `files` maps a commit id to the
   bytes GET serves; `state.filePulls` counts the asks for them. */
function fileWorld({ fails = {}, files = {} } = {}) {
  const w = world();
  const inner = w.deps.fetch;
  w.state.filePulls = 0;
  w.deps.fetch = async (url, init = {}) => {
    const u = String(url), method = (init.method || "GET").toUpperCase();
    const file = /\/contents\/file\?ref=([^&]*)$/.exec(u);
    if (!u.startsWith(`${GIT}/`) && !file) return inner(url, init);
    w.calls.push({ url: u, method, headers: new Headers(init.headers || {}), body: init.body ?? null });
    if (file) {
      if (!Object.hasOwn(files, file[1])) return json({ message: "Not Found" }, 404);
      return new Response(new ReadableStream({
        pull(body) {
          w.state.filePulls++;
          body.enqueue(Buffer.from(files[file[1]]));
          body.close();
        },
      }, { highWaterMark: 0 }), { status: 200 });
    }
    if (method === "DELETE") return new Response(null, { status: 204 });
    const step = u.slice(GIT.length + 1);
    if (fails[step] === "throw") throw new TypeError("fetch failed");
    if (fails[step]) return json({ message: "refused" }, fails[step]);
    // A commit's sha is of its content, so two equal requests make one commit, as git does with one author and second.
    const sent = step === "blobs" ? "" : init.body;
    return json({ sha: sha1(`${step} ${sent}`) }, 201);
  };
  return w;
}
function fileReq({ method = "POST", key = KEY, addr = ADDR, id = null, body = BLOB_BODY, length } = {}) {
  const headers = {};
  if (key !== null) headers.authorization = `Bearer ${key}`;
  const post = method === "POST";
  if (post && length !== null) headers["content-length"] = String(length ?? Buffer.byteLength(body));
  const query = `?addr=${encodeURIComponent(addr)}${id === null ? "" : `&id=${encodeURIComponent(id)}`}`;
  return new Request(`https://worker.example/file${query}`, { method, headers, body: post ? body : undefined });
}
const upstreamOf = (w) => w.calls.filter((c) => !c.url.includes("/access_tokens"));
const made = (w, step) => w.calls.filter((c) => c.method === "POST" && c.url === `${GIT}/${step}`);
const fileMaxOf = async () => JSON.parse((CONFIG_BLOCK.exec((await getPage(world())).text) || [])[1] || "{}").fileMax;

test("file: GET / names in hostConfig the largest file the page may send", async () => {
  const max = await fileMaxOf();
  assert.ok(Number.isInteger(max) && max > 0 && max <= 32 * 1024 * 1024, `hostConfig.fileMax is ${max}`);
});

test("file: POST /file writes one blob, a tree with the one path file, a commit with no parent and its own ref, and replies the commit", async () => {
  const w = fileWorld();
  const request = fileReq();
  const res = await run(w, request);
  assert.equal(res.status, 200, "POST /file: status");
  const [blob] = made(w, "blobs"), [tree] = made(w, "trees"), [commit] = made(w, "commits"), [ref] = made(w, "refs");
  assert.ok(blob && tree && commit && ref, `POST /file: the calls made were ${upstreamOf(w).map((c) => c.url)}`);
  assert.equal(blob.body, request.body, "POST /file: the blob call does not get the request's own stream");
  assert.equal(request.bodyUsed, false, "POST /file: the Worker read the body");
  assert.equal(w.installOf(blob), w.installId, "POST /file: the blob call does not use the mailbox App's token");
  const entries = JSON.parse(tree.body).tree;
  assert.deepEqual(entries, [{ path: "file", mode: "100644", type: "blob", sha: sha1("blobs ") }], "POST /file: the tree");
  const made_ = JSON.parse(commit.body);
  assert.equal(made_.tree, sha1(`trees ${tree.body}`), "POST /file: the commit's tree");
  assert.deepEqual(made_.parents ?? [], [], "POST /file: the commit has a parent");
  const id = sha1(`commits ${commit.body}`);
  assert.deepEqual(JSON.parse(ref.body), { ref: `refs/page-files/${id}`, sha: id }, "POST /file: the ref");
  assert.deepEqual(await res.json(), { id }, "POST /file: the reply");
});

test("file: the same file sent twice gets two ids", async () => {
  const w = fileWorld();
  const ids = [];
  for (let i = 0; i < 2; i++) {
    const res = await run(w, fileReq());
    assert.equal(res.status, 200, "POST /file: status");
    ids.push((await res.json()).id);
  }
  assert.notEqual(ids[0], ids[1], "two sends of one file got one id, so removing one removes the other");
});

test("file: a body that encodes a file of fileMax is passed on", async () => {
  const max = await fileMaxOf();
  assert.ok(max > 0, `hostConfig.fileMax is ${max}`);
  const w = fileWorld();
  const res = await run(w, fileReq({ length: Math.ceil(max / 3) * 4 + 100 }));
  assert.equal(res.status, 200, "POST /file of fileMax: status");
});

for (const [what, request, statuses, extra = {}] of [
  ["POST with no key", { key: null }, [401]],
  ["POST with a wrong key", { key: BAD_KEY }, [401]],
  ["POST for an address that takes no send", { addr: "repo/other-repo" }, [400]],
  ["POST with no length", { length: null }, [400, 411]],
  ["POST with a length that is no number", { length: "lots" }, [400, 411]],
  ["POST with a length of 0", { length: 0 }, [400, 411]],
  ["POST over the largest file", { length: 200 * 1024 * 1024 }, [413]],
  ["GET with no key", { method: "GET", id: FILE_ID, key: null }, [401]],
  ["GET for a refused address", { method: "GET", id: FILE_ID, addr: "repo/other-repo" }, [400]],
  ["GET with no id", { method: "GET" }, [400]],
  ["GET with an id of another store", { method: "GET", id: "asset-1" }, [400]],
  ["GET with a branch name for an id", { method: "GET", id: "mail" }, [400]],
  ["DELETE with no key", { method: "DELETE", id: FILE_ID, key: null }, [401]],
  ["DELETE for a refused address", { method: "DELETE", id: FILE_ID, addr: "repo/other-repo" }, [400]],
  ["DELETE with an id that climbs out", { method: "DELETE", id: "../heads/mail" }, [400]],
  ["POST with the read key", { key: READ_KEY }, [401]],
  ["DELETE with the read key", { method: "DELETE", id: FILE_ID, key: READ_KEY }, [401]],
  ["GET with the read key and READ_KEY_HASHES unset", { method: "GET", id: FILE_ID, key: READ_KEY }, [401], { READ_KEY_HASHES: undefined }],
  ["GET with the read key and READ_KEY_HASHES empty", { method: "GET", id: FILE_ID, key: READ_KEY }, [401], { READ_KEY_HASHES: "" }],
]) {
  test(`file: ${what} is refused with no upstream call`, async () => {
    const w = fileWorld();
    const res = await run(w, fileReq(request), { ...w.env, ...extra });
    assert.ok(statuses.includes(res.status), `/file, ${what}: status ${res.status}, not ${statuses.join(" or ")}`);
    assert.equal(w.calls.length, 0, `/file, ${what}: an upstream call was made`);
  });
}

test("file: POST for a repo with no page gets 403 and writes nothing", async () => {
  const w = fileWorld();
  w.state.meta = metaFile("Page test", "#123456", { hosted: false });
  const res = await run(w, fileReq());
  assert.equal(res.status, 403, "unmarked repo: status");
  assert.deepEqual(upstreamOf(w).filter((c) => c.method !== "GET"), [], "unmarked repo: a write was made");
});

for (const step of ["blobs", "trees", "commits", "refs"]) {
  for (const fail of [500, 422, "throw"]) {
    test(`file: POST whose ${step} call ${fail === "throw" ? "throws" : `answers ${fail}`} gets 502 and no id`, async () => {
      const w = fileWorld({ fails: { [step]: fail } });
      const res = await run(w, fileReq());
      assert.equal(res.status, 502, `${step} ${fail}: status`);
      assert.equal((await res.json()).id, undefined, `${step} ${fail}: an id was replied`);
      assert.equal(made(w, step).length, 1, `${step} ${fail}: the failing step was not reached`);
    });
  }
}

test("file: GET streams the path file of that commit as bytes no browser runs", async () => {
  const svg = "<svg xmlns='http://www.w3.org/2000/svg'><script>1</script></svg>";
  const w = fileWorld({ files: { [FILE_ID]: svg } });
  const res = await run(w, fileReq({ method: "GET", id: FILE_ID }));
  assert.equal(res.status, 200, "GET /file: status");
  assert.equal(res.headers.get("content-type"), "application/octet-stream", "GET /file: content-type");
  assert.equal(res.headers.get("x-content-type-options"), "nosniff", "GET /file: nosniff");
  assert.equal(w.state.filePulls, 0, "GET /file: the Worker read the file");
  assert.equal(await res.text(), svg, "GET /file: the bytes");
  assert.deepEqual(upstreamOf(w).map((c) => c.url), [fileAtCommit(FILE_ID)], "GET /file: the calls made");
  assert.equal(upstreamOf(w)[0].headers.get("accept"), RAW_TYPE, "GET /file: the read does not ask for the raw bytes");
});

test("file: GET of a commit with no path file, such as a mail commit, gives no content", async () => {
  const w = fileWorld();
  const res = await run(w, fileReq({ method: "GET", id: FILE_ID }));
  assert.ok([404, 502].includes(res.status), `GET /file of no file: status ${res.status}`);
  assert.deepEqual(upstreamOf(w).map((c) => c.url), [fileAtCommit(FILE_ID)], "GET /file of no file: the calls made");
});

test("file: DELETE removes that file's ref and nothing else", async () => {
  const w = fileWorld();
  const res = await run(w, fileReq({ method: "DELETE", id: FILE_ID }));
  assert.ok(res.ok, `DELETE /file: status ${res.status}`);
  assert.deepEqual(upstreamOf(w).filter((c) => c.method !== "GET").map((c) => [c.method, c.url]), [["DELETE", `${GIT}/refs/page-files/${FILE_ID}`]], "DELETE /file: the writes made");
});

/* [route, its world, its request under a key]. These are all the routes the read key opens. */
const READ_KEY_OPENS = [
  ["/state", () => world(), (key) => readReq({ route: "/state", key })],
  ["/status", () => world(), (key) => readReq({ route: "/status", key })],
  ["/live", () => world(), (key) => readReq({ route: "/live", key })],
  ["/mail", () => world(), (key) => readReq({ route: "/mail", key })],
  ["/design", () => designWorld(), (key) => designReq({ key })],
  ["/repos", () => listWorld(), (key) => reposReq({ key })],
  ["/file", () => fileWorld({ files: { [FILE_ID]: "png bytes" } }), (key) => fileReq({ method: "GET", id: FILE_ID, key })],
];
for (const [route, make, ask] of READ_KEY_OPENS) {
  test(`GET ${route} with the read key gets 200, as with a device key`, async () => {
    assert.equal((await run(make(), ask(KEY))).status, 200, `control, GET ${route} with a device key: status`);
    assert.equal((await run(make(), ask(READ_KEY))).status, 200, `GET ${route} with the read key: status`);
  });
}
