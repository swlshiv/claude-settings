/* The Worker's port of hooks/mail.py build_message: the text of one message file. hooks/mail.py is the one Python home;
   message.test.mjs holds this builder to it byte for byte, and to mail.HEADER. Web globals only, so the Worker runs it. */

const SAFE = /^[A-Za-z0-9._-]+(\/[A-Za-z0-9._-]+)*$/;

/* Port of mail.safe: a path-safe id or address, with no empty part and no `.` or `..` part. */
export function safe(value) {
  return typeof value === "string" && SAFE.test(value) && !value.split("/").some((part) => part === "." || part === "..");
}

/* A message id names one file, `<id>.md`, in the address folder, so a `/` in it would write into a sub-folder. It takes
   safe()'s characters without the `/`, and no `.` or `..`. */
export function safeId(value) {
  return typeof value === "string" && /^[A-Za-z0-9._-]+$/.test(value) && value !== "." && value !== "..";
}

/* A field that lands in the header line must hold no whitespace, or it would shift the fields HEADER reads. The id,
   addresses, kind and re id go through safeId() or safe(), which allow none. */
export function buildMessage(mid, sender, to, kind, reId, attempt, body) {
  if (!safeId(mid)) throw new Error("unsafe id");
  for (const [name, value] of [["sender", sender], ["to", to], ["kind", kind]]) {
    if (!safe(value)) throw new Error(`unsafe ${name}`);
  }
  if (reId !== null && reId !== undefined && !safe(reId)) throw new Error("unsafe re id");
  if (!Number.isInteger(attempt) || attempt < 0) throw new Error("bad attempt");
  if (typeof body !== "string") throw new Error("body is not text");
  // Python's rstrip("\n") strips newlines only, so a trailing space stays. A scan from the end is linear; /\n+$/ retries
  // from each newline of a long run that text follows, which is quadratic.
  let end = body.length;
  while (end > 0 && body.charCodeAt(end - 1) === 10) end--;
  return `Msg ${mid} from ${sender} to ${to} kind ${kind} re ${reId || "-"} try ${attempt}\nReply-to: ${sender}\n\n${body.slice(0, end)}\n`;
}

/* Port of mail.HEADER, held to it by message.test.mjs. No `m` flag: a header quoted in a body does not count. */
const HEADER = /^Msg (\S+) from (\S+) to (\S+) kind (\S+) re (\S+) try (\d+)/;
// The line `mail take` appends (bin/mail take).
const TAKEN_LINE = /\nTaken-by: \S+ \S+ [0-9a-f]{8}\n*$/;

/* The text of a taken file as it was before the take, or null when it carries no Taken-by line. */
export function beforeTake(text) {
  return TAKEN_LINE.test(text) ? text.replace(TAKEN_LINE, "\n") : null;
}

/* One mail file's text as {id, from, to, kind, re, attempt, body}, or null when its first line is no header. The body
   is what follows the header block (header, Reply-to, blank line), without the Taken-by line. */
export function parseMessage(text) {
  const head = HEADER.exec(text);
  if (!head) return null;
  const [, id, from, to, kind, re, attempt] = head;
  const blank = text.indexOf("\n\n");
  const body = blank < 0 ? "" : text.slice(blank + 2).replace(TAKEN_LINE, "\n");
  return { id, from, to, kind, re: re === "-" ? null : re, attempt: Number(attempt), body };
}
