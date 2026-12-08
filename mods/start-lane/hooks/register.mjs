// start-lane: one tool, start_lane. It calls the desktop app's start_session tool through $.mcp.call, so the
// start is made by installed code. The app refuses a start the model makes on a turn the owner's own message
// did not open; a start made by installed code passes (decision start-lane-mod).
//
// One call, never a retry: a second call after a thrown error could start twice. The tool never throws. A
// refusal or a failure comes back as an error ({ deny: text }), so the audit and the session board count it as
// a failed call, not a started one.
//
// The host reads on(...) and $.noun.method(...) from source, so they are spelled literally.

// The server name and tool name the app registers its session start under.
const SERVER = "ccd_session";
const APP_TOOL = "start_session";

// The keys start_lane passes on. `initiation` is not one of them: it is always user_asked.
export const START_KEYS = [
  "title",
  "prompt",
  "background",
  "context",
  "use_worktree",
  "branch_name",
  "source_branch",
  "model",
  "effort",
  "name",
  "permission_mode",
  "wake_when_done",
];

const BOOLEAN_KEYS = ["use_worktree", "wake_when_done"];
const STRING_KEYS = START_KEYS.filter((k) => !BOOLEAN_KEYS.includes(k));

// The keys the tool advertises. use_worktree is not one: buildStartArgs forces it true, so an input could not change it.
const ADVERTISED_BOOLEAN_KEYS = BOOLEAN_KEYS.filter((k) => k !== "use_worktree");

// The answer when a subagent calls the tool: no call is made. A subagent's event carries agentId; the main loop's does not.
export const SUBAGENT_DENY = "start_lane: a subagent may not start sessions";
export const isSubagentCall = (e) => Boolean(e && typeof e.agentId === "string" && e.agentId !== "");

// The arguments of one start_session call. In a tool.run hook the tool's arguments sit on the event itself, beside
// the envelope keys (tool, tool_use_id, consent, agentId, requestMeta), so the event is passed whole; none of the
// named keys is an envelope key. It keeps only the named keys, none that are undefined, a worktree always
// (the own-worktree rule: a lane never shares the caller's checkout), and initiation last, so no input can change it.
export function buildStartArgs(input) {
  const src = input && typeof input === "object" ? input : {};
  const args = {};
  for (const k of START_KEYS) {
    if (src[k] !== undefined) args[k] = src[k];
  }
  args.use_worktree = true;
  args.initiation = "user_asked";
  return args;
}

// The app's text, verbatim: the text blocks of the MCP result joined with a newline. An error result reads
// the same way, so a refusal comes back as the app wrote it.
export function resultText(r) {
  const blocks = r && Array.isArray(r.content) ? r.content : [];
  const texts = blocks.filter((b) => b && b.type === "text" && typeof b.text === "string").map((b) => b.text);
  return texts.join("\n");
}

const msg = (err) => String((err && err.message) || err);

// The app's refusal opens its text with this, with or without isError set.
const REFUSAL_PREFIX = "Not started:";

// One start, as { text, isError }. It takes the call as a parameter so a test can stand one in. An error is a
// result the app marks isError, a text that begins "Not started:", or a thrown error.
export async function startLaneResult(call, input) {
  try {
    const r = await call(SERVER, APP_TOOL, buildStartArgs(input));
    const text = resultText(r) || "start_lane: the app answered with no text";
    return { text, isError: Boolean(r && r.isError) || text.trimStart().startsWith(REFUSAL_PREFIX) };
  } catch (err) {
    return { text: `start_lane: the call threw: ${msg(err)}. A session may have started; check the session list before you call again.`, isError: true };
  }
}

// One start, as the text alone.
export async function startLane(call, input) {
  return (await startLaneResult(call, input)).text;
}

export function register(on) {
  on("session.start", async ($, e, next) => {
    await $.tool.register({
      name: "start_lane",
      description:
        "Start a session through installed code. Takes the inputs of the app's start_session tool; initiation is always user_asked. Returns the app's text as it came. A refusal or a failed start comes back as an error with that text. One call, no retry. The Coordinator calls this in place of start_session to start a lane. A subagent may not call it.",
      inputSchema: {
        type: "object",
        properties: Object.fromEntries([
          ...STRING_KEYS.map((k) => [k, { type: "string" }]),
          ...ADVERTISED_BOOLEAN_KEYS.map((k) => [k, { type: "boolean" }]),
        ]),
        additionalProperties: false,
      },
      isDeferred: false,
    });
    return next(e);
  });

  on("tool.run", { tool: "mcp__start-lane__start_lane" }, async ($, e) => {
    if (isSubagentCall(e)) return { deny: SUBAGENT_DENY };
    const { text, isError } = await startLaneResult((server, tool, args) => $.mcp.call(server, tool, args), e);
    return isError ? { deny: text } : { result: text };
  });
}
