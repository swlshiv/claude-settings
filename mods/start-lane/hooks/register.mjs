// start-lane: one tool, start_lane. It calls the desktop app's start_session tool through $.mcp.call, so the
// start is made by installed code. The app refuses a start the model makes on a turn the owner's own message
// did not open; a start made by installed code passes (decision start-lane-mod).
//
// One call, never a retry: a refusal comes back as text, and a second call after a thrown error could start
// twice. The tool never throws. A failure reads as the error text.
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

// The arguments of one start_session call: only the named keys, none that are undefined, and initiation
// last, so no input can change it.
export function buildStartArgs(input) {
  const src = input && typeof input === "object" ? input : {};
  const args = {};
  for (const k of START_KEYS) {
    if (src[k] !== undefined) args[k] = src[k];
  }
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

// One start, as a string. It takes the call as a parameter so a test can stand one in.
export async function startLane(call, input) {
  try {
    const text = resultText(await call(SERVER, APP_TOOL, buildStartArgs(input)));
    return text || "start_lane: the app answered with no text";
  } catch (err) {
    return `start_lane: the start failed: ${msg(err)}`;
  }
}

export function register(on) {
  on("session.start", async ($, e, next) => {
    await $.tool.register({
      name: "start_lane",
      description:
        "Start a session through installed code. Takes the inputs of the app's start_session tool; initiation is always user_asked. Returns the app's text as it came, a refusal too. One call, no retry. The Coordinator calls this in place of start_session to start a lane.",
      inputSchema: {
        type: "object",
        properties: Object.fromEntries([
          ...STRING_KEYS.map((k) => [k, { type: "string" }]),
          ...BOOLEAN_KEYS.map((k) => [k, { type: "boolean" }]),
        ]),
        additionalProperties: false,
      },
      isDeferred: false,
    });
    return next(e);
  });

  on("tool.run", { tool: "mcp__start-lane__start_lane" }, async ($, e) => {
    return { result: await startLane((server, tool, args) => $.mcp.call(server, tool, args), e.input) };
  });
}
