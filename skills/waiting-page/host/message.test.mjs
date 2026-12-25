/* Contract tests for the Worker's message builder, host/message.mjs: buildMessage(mid, sender, to, kind, reId, attempt, body).
   Python is the oracle. hooks/mail.build_message is the one Python home of the text (bin/mail send calls it), so the
   builder's bytes must equal it, and hooks/mail.HEADER must parse the first line the builder writes. An id or address
   that fails mail.safe() is refused by the builder, which throws.

   Run one file per call, from the repo root:
     node --test --test-reporter=./skills/waiting-page/tests/fail-line-reporter.mjs skills/waiting-page/host/message.test.mjs
   The reporter prints one FAIL line per failing case, the line red-run reads as an assert. */
import { test } from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { dirname, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import * as message from "./message.mjs";

const { buildMessage } = message;

const REPO = resolve(dirname(fileURLToPath(import.meta.url)), "../../..");
const HOOKS = resolve(REPO, "hooks");

/* One Python call. The input goes in on stdin as UTF-8, so None, unicode and newlines reach Python unchanged. */
function py(script, stdin) {
  const run = spawnSync("python3", ["-I", "-c", script, HOOKS], { input: stdin, cwd: REPO, timeout: 20000 });
  assert.equal(run.status, 0, `python3 exited ${run.status}: ${run.stderr.toString("utf8")}`);
  return run.stdout.toString("utf8");
}

const BUILD_PY = `
import json, sys
sys.path.insert(0, sys.argv[1])
import mail
a = json.loads(sys.stdin.buffer.read().decode("utf-8"))
sys.stdout.buffer.write(mail.build_message(a["mid"], a["sender"], a["to"], a["kind"], a["re"], a["attempt"], a["body"]).encode("utf-8"))
`;

const HEADER_PY = `
import json, sys
sys.path.insert(0, sys.argv[1])
import mail
text = sys.stdin.buffer.read().decode("utf-8")
found = mail.HEADER.match(text.split("\\n", 1)[0])
sys.stdout.write(json.dumps(list(found.groups()) if found else None))
`;

const TO = "repo/swlshiv-claude-settings";
const SENDER = "page/phone";
const base = { mid: "ans-1", sender: SENDER, to: TO, kind: "answer", re: "q-7", attempt: 1 };

/* Inputs that reach the states real use reaches: plain, the newline edges, several lines, unicode, a kind other than
   answer, attempt 3, no re id, an empty body and a full-size body. */
const ROWS = {
  "plain body, attempt 1": { ...base, body: "Yes, ship it." },
  "body with a trailing newline": { ...base, body: "Ship it.\n" },
  "multi-line body with a blank line": { ...base, body: "first line\n\nthird line\n" },
  "unicode body": { ...base, body: "café — ✓ 日本語" },
  "kind ask at attempt 3": { ...base, mid: "ask-2", kind: "ask", re: "q-8", attempt: 3, body: "Retry this" },
  "no re id (the header writes -)": { ...base, re: null, body: "no thread" },
  "empty body": { ...base, body: "" },
  "full-size body (about 64 KB)": { ...base, body: "a line of answer text\n".repeat(2800) },
  "2000-newline runs, inner run kept and trailing run stripped": { ...base, body: "a" + "\n".repeat(2000) + "b" + "\n".repeat(2000) },
};

const args = (r) => [r.mid, r.sender, r.to, r.kind, r.re, r.attempt, r.body];
const pyText = (r) => py(BUILD_PY, JSON.stringify(r));

for (const [name, row] of Object.entries(ROWS)) {
  test(`buildMessage matches mail.build_message byte for byte: ${name}`, () => {
    const js = buildMessage(...args(row));
    const want = pyText(row);
    assert.equal(typeof js, "string", "buildMessage did not return text");
    assert.equal(JSON.stringify(js), JSON.stringify(want), "text differs from mail.build_message");
    assert.ok(Buffer.from(js, "utf8").equals(Buffer.from(want, "utf8")), "bytes differ from mail.build_message");
  });
}

test("hooks/mail.HEADER parses the first line of every row, with the same fields", () => {
  for (const [name, r] of Object.entries(ROWS)) {
    const text = buildMessage(...args(r));
    const groups = JSON.parse(py(HEADER_PY, String(text)));
    assert.notEqual(groups, null, `${name}: HEADER does not match the first line`);
    assert.deepEqual(groups, [r.mid, r.sender, r.to, r.kind, r.re ?? "-", String(r.attempt)], `${name}: HEADER fields`);
  }
});

/* The builder refuses an id that fails mail.safe(): the SAFE pattern, and no . or .. part. */
for (const id of ["../x", "a/../b", "a b", "", "a/b"]) {
  test(`buildMessage refuses an unsafe id: ${JSON.stringify(id)}`, () => {
    assert.throws(() => buildMessage(id, SENDER, TO, "answer", null, 1, "x"));
  });
}

/* The same rule for the addresses: the to address and the sender. */
for (const [field, addr] of [["to", "repo/../x"], ["to", "/abs"], ["to", "repo/a b"], ["sender", "page/../x"]]) {
  test(`buildMessage refuses an unsafe ${field} address: ${JSON.stringify(addr)}`, () => {
    const to = field === "to" ? addr : TO;
    const sender = field === "sender" ? addr : SENDER;
    assert.throws(() => buildMessage("ans-1", sender, to, "answer", null, 1, "x"));
  });
}

/* Control: a builder that throws on every input would pass the refusal rows above, so this row must stay green. The ids
   use every character the SAFE set allows, so a builder that narrows the set is caught too. */
test("buildMessage accepts a safe id and safe addresses (control)", () => {
  assert.doesNotThrow(() => buildMessage("ans-1", SENDER, TO, "answer", "q-7", 1, "ok"));
  assert.doesNotThrow(() => buildMessage("A.b_9-z", SENDER, TO, "answer", "q-7", 1, "ok"));
});

/* A run of newlines before text is the shape that made the old /\n+$/ trim quadratic: about 12 s on the old code at 160000
   newlines, where a trailing run alone takes 0 ms. The builder runs in a child process under a hang guard: a quadratic
   trim outlasts the cap and the child is killed, while a linear trim ends far inside it. The cap is a wall-clock limit,
   so the assert reads the child's exit and its output, never a time. */
const MESSAGE_URL = pathToFileURL(resolve(dirname(fileURLToPath(import.meta.url)), "message.mjs")).href;
const NEWLINE_RUN_CHILD = `
  const { buildMessage } = await import(${JSON.stringify(MESSAGE_URL)});
  const head = ${JSON.stringify(args(base).slice(0, 6))};
  const text = buildMessage(...head, "\\n".repeat(160000) + "end");
  process.stdout.write(JSON.stringify({ length: text.length, tail: text.slice(-4) }));
`;

test("buildMessage finishes a run of 160000 newlines before text, under a hang guard", () => {
  const run = spawnSync(process.execPath, ["--input-type=module", "-e", NEWLINE_RUN_CHILD], { encoding: "utf8", timeout: 3000 });
  assert.notEqual(run.error?.code, "ETIMEDOUT", "the child built no message within 3 s: the trim is slow");
  assert.equal(run.status, 0, `the child exited ${run.status}: ${run.stderr}`);
  const got = JSON.parse(run.stdout);
  assert.equal(got.tail, "end\n", "the text does not end in the body's last line and one newline");
  assert.equal(got.length, buildMessage(...args({ ...base, body: "end" })).length + 160000, "the newline run was not kept whole");
});

/* parseMessage, the reader of the chat view. It is read off the module namespace, so a missing export fails these cases
   and not the file. */
function parse(text) {
  assert.equal(typeof message.parseMessage, "function", "message.mjs exports no parseMessage");
  return message.parseMessage(text);
}
const noTrim = (s) => String(s).replace(/\n+$/, "");
const fields = (m) => [m.id, m.from, m.to, m.kind, m.re === null ? "-" : m.re, String(m.attempt)];

for (const [name, row] of Object.entries(ROWS)) {
  test(`parseMessage reads a mail.build_message text back: ${name}`, () => {
    const got = parse(pyText(row));
    assert.notEqual(got, null, "parseMessage gave null");
    assert.deepEqual(fields(got), [row.mid, row.sender, row.to, row.kind, row.re ?? "-", String(row.attempt)], "header fields");
    assert.equal(noTrim(got.body), noTrim(row.body), "body is not the text after the header block");
  });
}

test("parseMessage removes the trailing Taken-by line, and keeps one quoted mid-body", () => {
  const body = "Taken-by: quoted\nlast line";
  const taken = `${pyText({ ...base, body })}Taken-by: pc/host/repo 2031-01-01T00:00:00Z 0a1b2c3d\n`;
  assert.equal(noTrim(parse(taken)?.body), body, "body");
});

/* First lines beside the good one. mail.HEADER is the oracle for which match and with what fields. */
const GOOD_LINE = "Msg a-1 from page/phone to repo/x kind ask re q-1 try 2";
const HEADER_LINES = [
  GOOD_LINE, `${GOOD_LINE} trailing words`, `${GOOD_LINE}x`, ` ${GOOD_LINE}`, `> ${GOOD_LINE}`, `not a header\n${GOOD_LINE}`,
  GOOD_LINE.replace("Msg", "msg"), GOOD_LINE.replace(" from ", "  from "), GOOD_LINE.replace(" from ", "\tfrom "),
  GOOD_LINE.replace("try 2", "try two"), GOOD_LINE.replace(" try 2", ""), GOOD_LINE.replace(" re q-1", ""),
  GOOD_LINE.replace("a-1", "a 1"), GOOD_LINE.replace("re q-1", "re -"), "",
];

test("parseMessage matches exactly the first lines hooks/mail.HEADER matches, with the same fields", () => {
  for (const line of HEADER_LINES) {
    const text = `${line}\nReply-to: page/phone\n\nhi\n`;
    const want = JSON.parse(py(HEADER_PY, text));
    const got = parse(text);
    assert.deepEqual(got === null ? null : fields(got), want, `first line ${JSON.stringify(line)}`);
  }
});
