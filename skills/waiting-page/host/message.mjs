/* The Worker's port of hooks/mail.py build_message: the text of one message file. hooks/mail.py is the one Python home;
   message.test.mjs holds this builder to it byte for byte, and to mail.HEADER. Web globals only, so the Worker runs it. */

const SAFE = /^[A-Za-z0-9._-]+(\/[A-Za-z0-9._-]+)*$/;

/* Port of mail.safe: a path-safe id or address, with no empty part and no `.` or `..` part. */
export function safe(value) {
  return typeof value === "string" && SAFE.test(value) && !value.split("/").some((part) => part === "." || part === "..");
}

/* A field that lands in the header line must hold no whitespace, or it would shift the fields HEADER reads. The id,
   addresses, kind and re id go through safe(), which allows none. */
export function buildMessage(mid, sender, to, kind, reId, attempt, body) {
  for (const [name, value] of [["id", mid], ["sender", sender], ["to", to], ["kind", kind]]) {
    if (!safe(value)) throw new Error(`unsafe ${name}`);
  }
  if (reId !== null && reId !== undefined && !safe(reId)) throw new Error("unsafe re id");
  if (!Number.isInteger(attempt) || attempt < 0) throw new Error("bad attempt");
  if (typeof body !== "string") throw new Error("body is not text");
  // Python's rstrip("\n") strips newlines only, so a trailing space stays.
  return `Msg ${mid} from ${sender} to ${to} kind ${kind} re ${reId || "-"} try ${attempt}\nReply-to: ${sender}\n\n${body.replace(/\n+$/, "")}\n`;
}
