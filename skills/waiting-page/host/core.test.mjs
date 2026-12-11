/* Contract tests for the Worker's send route, host/core.mjs: route(request, env, deps), deps = { fetch, now }.
   fetch(url, init) is the only way out, so no test touches the network. now() returns milliseconds from an injected
   clock. Each case gets its own clock start and installation id, so a token cache holds nothing across cases, wherever
   the core keeps it. Keys are hashed, and the JWT is verified, with node:crypto, not the Worker's Web Crypto, so a bug
   in the Worker's signing fails here instead of matching itself.

   Choices this file pins (the design names none of them):
   - DEVICE_KEY_HASHES is comma-joined `label:sha256hex` entries. The label is the device the matched key belongs to,
     and the message's from line carries it as page/<label>.
   - The device key rides in `Authorization: Bearer <key>`, as mailaudit's does.
   - The POST /send body is JSON {addr, id, re, body}. The Worker writes the message kind as answer.
   - The re-read after a 409 is any GET to api.github.com. The test pins the call order, not the re-read's URL.

   Run one file per call, from the repo root:
     node --test --test-reporter=./skills/waiting-page/tests/fail-line-reporter.mjs skills/waiting-page/host/core.test.mjs */
import { test } from "node:test";
import assert from "node:assert/strict";
import { createHash, createVerify, generateKeyPairSync } from "node:crypto";
import { route } from "./core.mjs";

const sha256 = (s) => createHash("sha256").update(s).digest("hex");
const KEY = "phone-key-7f3a";
const OTHER_KEY = "laptop-key-91bc";
const BAD_KEY = "guessed-key";
const HASHES = `phone:${sha256(KEY)},laptop:${sha256(OTHER_KEY)}`;
const ADDR = "repo/swlshiv-claude-settings";
const MAILBOX = "swlshiv/session-mailbox";
const DAY = 864e5;
const BASE = Date.UTC(2031, 0, 1); // a fixed clock start, never the real date
const GOOD = { addr: ADDR, id: "ans-1", re: "q-1", body: "Ship it — café ✓" };
const MESSAGE_PATH = `https://api.github.com/repos/${MAILBOX}/contents/mail/${ADDR}/ans-1.md`;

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

/* A fresh world per case: an injected clock, a recording fake of GitHub, and the env the core reads.
   `puts` queues the answer to each PUT in order: a status, or "throw" for a PUT whose fetch rejects after the file was
   written (the write committed, the reply was lost). A PUT past the queue is 201, or 422 when its path was already
   written, as GitHub answers a PUT with no sha to a file that exists. */
let worldNo = 0;
function world({ puts = [] } = {}) {
  worldNo++;
  const clock = { t: BASE + worldNo * 30 * DAY };
  const calls = [];
  const tokens = [];
  const putQueue = [...puts];
  const written = new Set();
  const fetch = async (url, init = {}) => {
    const u = String(url);
    const method = (init.method || "GET").toUpperCase();
    calls.push({ url: u, method, headers: new Headers(init.headers || {}), body: init.body ?? null });
    if (method === "POST" && /\/app\/installations\/\d+\/access_tokens$/.test(u)) {
      const token = `ghs_test_${tokens.length + 1}`;
      tokens.push(token);
      return json({ token, expires_at: new Date(clock.t + 3600e3).toISOString() }, 201);
    }
    if (method === "PUT" && u.includes("/contents/mail/")) {
      const next = putQueue.length ? putQueue.shift() : null;
      if (next === "throw") {
        written.add(u);
        throw new TypeError("fetch failed");
      }
      const status = next ?? (written.has(u) ? 422 : 201);
      if (status === 201) written.add(u);
      return json(status === 201 ? { content: { path: u } } : { message: "does not match" }, status);
    }
    if (method === "GET" && u.startsWith("https://api.github.com/")) {
      return json({ ref: "refs/heads/mail", object: { sha: "tip-1" } }, 200);
    }
    return json({ message: "unexpected call" }, 500);
  };
  const env = {
    DEVICE_KEY_HASHES: HASHES,
    ALLOWED_ADDRS: ADDR,
    MAILBOX_REPO: MAILBOX,
    APP_ID: "4242",
    INSTALLATION_ID: String(100 + worldNo),
    APP_PRIVATE_KEY: privateKey,
  };
  return { env, deps: { fetch, now: () => clock.t }, calls, tokens, clock, installId: env.INSTALLATION_ID };
}

/* A request. `key: null` sends no Authorization header; `body: null` sends none. */
function req({ key = KEY, body = GOOD, method = "POST", path = "/send" } = {}) {
  const headers = { "content-type": "application/json" };
  if (key !== null) headers.authorization = `Bearer ${key}`;
  return new Request(`https://worker.example${path}`, {
    method,
    headers,
    body: body === null ? undefined : JSON.stringify(body),
  });
}
const page = { key: null, body: null, method: "GET", path: "/" };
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

test("POST /send with a wrong key gets 401", async () => {
  const w = world();
  const res = await run(w, req({ key: BAD_KEY }));
  assert.equal(res.status, 401, "wrong key: status");
});

test("POST /send with a wrong key makes no upstream call (control)", async () => {
  const w = world();
  await run(w, req({ key: BAD_KEY }));
  assert.equal(w.calls.length, 0, "wrong key: upstream call count");
});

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

test("a good key makes exactly one PUT", async () => {
  const w = world();
  await run(w, req());
  assert.equal(puts(w).length, 1, "good key: PUT count");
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
  assert.equal(
    fileOf(puts(w)[0]).text,
    `Msg ans-1 from page/phone to ${ADDR} kind answer re q-1 try 1\nReply-to: page/phone\n\nShip it — café ✓\n`,
    "message text"
  );
});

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
  const order = w.calls.filter((c) => !c.url.includes("/access_tokens")).map((c) => c.method);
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

test("a PUT that throws after the write may have committed gets 502 that names the id and says the send may have gone through", async () => {
  const w = world({ puts: ["throw"] });
  const res = await run(w, req());
  const text = await res.text();
  assert.equal(res.status, 502, "PUT throws: status");
  assert.match(text, /may have gone through/, "PUT throws: text does not say the send may have gone through");
  assert.ok(text.includes("ans-1"), "PUT throws: text does not name the id");
});

test("a retry of the same id after a PUT that threw gets 200 with already true, in two PUTs", async () => {
  const w = world({ puts: ["throw"] });
  await run(w, req());
  const res = await run(w, req());
  assert.equal(res.status, 200, "retry after a throw: status");
  assert.deepEqual(JSON.parse(await res.text()), { id: "ans-1", already: true }, "retry after a throw: body");
  assert.equal(puts(w).length, 2, "retry after a throw: PUT count");
});

test("a PUT answered 422 for the same id (the file exists) gets 200 with already true", async () => {
  const w = world({ puts: [422] });
  const res = await run(w, req());
  assert.equal(res.status, 200, "422: status");
  assert.deepEqual(JSON.parse(await res.text()), { id: "ans-1", already: true }, "422: body");
});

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

/* ---------- GET /: the form, its CSP and its nonce ---------- */

test("GET / returns status 200", async () => {
  const w = world();
  const res = await run(w, req(page));
  assert.equal(res.status, 200, "GET /: status");
});

test("GET / returns an HTML page", async () => {
  const w = world();
  const res = await run(w, req(page));
  assert.match(res.headers.get("content-type") || "", /text\/html/, "GET /: content-type");
});

test("GET / sends a CSP with connect-src 'self'", async () => {
  const w = world();
  const res = await run(w, req(page));
  assert.match(res.headers.get("content-security-policy") || "", /connect-src 'self'/, "GET /: CSP connect-src");
});

test("GET / puts a script nonce in the CSP", async () => {
  const w = world();
  const res = await run(w, req(page));
  assert.ok(nonceOf(res.headers.get("content-security-policy") || ""), "GET /: CSP script-src nonce");
});

test("GET / gives each load its own nonce", async () => {
  const w = world();
  const first = nonceOf((await run(w, req(page))).headers.get("content-security-policy") || "");
  const second = nonceOf((await run(w, req(page))).headers.get("content-security-policy") || "");
  assert.ok(first && second, "GET /: nonce missing from a load");
  assert.notEqual(first, second, "GET /: two loads share one nonce");
});

test("every script tag in GET / carries the page's nonce (control)", async () => {
  const w = world();
  const res = await run(w, req(page));
  const nonce = nonceOf(res.headers.get("content-security-policy") || "");
  const tags = (await res.text()).match(/<script\b[^>]*>/gi) || [];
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
