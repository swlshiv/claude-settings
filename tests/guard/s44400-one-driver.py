# section 44400
FAMILY = "one-driver"
# One driver per simulator, Chrome tab and screen (rule one-driver; owner, 13:48 CST Dec 26 2026). A holder is the
# session and the agent_id, empty for the main loop. An input action takes a hold and is checked; a read never is. The
# main loop's hold never blocks its own session's agents. A hold ends on an event, never on time (decision
# time-limits-end-hangs-only: a number the repo picks for itself is not a fixed limit): its agent's SubagentStop, the
# main loop's Stop, or, at a conflict, a holder that is surely gone. Each story has a live record for both sessions.
# Each story runs its own config folder, so its holds are its own, on the fixed clock LOCAL_TIME_NOW. The guard copy is
# section 44350's, whose allow list covers every mcp__ tool, so a refusal is this rule's and an allow is a real one.
# Uses from earlier sections: AMK_GUARD, AMK_SIM (44350); ov_case, ov_want, ov_type, ov_restamp (36421); decide (27664).
import time

OD_RULE = "one-driver"
OD_CHROME = "mcp__claude-in-chrome__"
OD_SCREEN = "mcp__computer-use__"
OD_SIM = AMK_SIM + "control"
OD_S1 = "0d000001-0000-4000-8000-000000000001"
OD_S2 = "0d000002-0000-4000-8000-000000000002"
OD_A1, OD_A2 = "a1a1a1a1a1a1a1a1", "a2a2a2a2a2a2a2a2"
OD_U, OD_V = "0D000000-AAAA-4000-8000-000000000001", "0D000000-BBBB-4000-8000-000000000002"
# copy-of: hooks/shared_names.py: written out, so an input action dropped from the code fails here
OD_INPUT_ACTIONS = ("tap", "swipe", "touch_path", "touch2_path", "text", "button", "press_key", "set_appearance",
                    "set_keyboard", "set_posture", "rotate", "open_url", "launch")


def od_who(who):
    """(session, agent_id) of a holder name: "main", "a1" or "a2" of session 1, and the "other" ones of session 2."""
    return {"main": (OD_S1, None), "a1": (OD_S1, OD_A1), "a2": (OD_S1, OD_A2), "other": (OD_S2, None),
            "other-a1": (OD_S2, OD_A1), "other-a2": (OD_S2, OD_A2)}[who]


class OdStory:
    """One config folder and the calls made against it. `fault` holds the first step that did not go as wanted."""

    def __init__(self, name):
        materialize(AMK_GUARD)
        self.config = os.path.join(ROOT, "one-driver", name)
        shutil.rmtree(self.config, ignore_errors=True)
        write(os.path.join(self.config, "settings.json"), "{}\n")
        self.fault = ""
        # A live record per session, each on its own live process, which started before any hold here.
        self.pids = {OD_S1: os.getpid(), OD_S2: os.getppid()}
        for session in self.pids:
            self.records(session, self.live(session))

    def live(self, session, status="busy"):
        pid = self.pids[session]
        return {"sessionId": session, "pid": pid, "startedAt": _real_process_start_ms(pid), "status": status}

    def records(self, session, *records):
        """Replace the session's records with `records`. A str is written as it is: a record file no one can parse."""
        folder = os.path.join(self.config, "sessions")
        os.makedirs(folder, exist_ok=True)
        for name in os.listdir(folder):
            if name.startswith(session):
                os.remove(os.path.join(folder, name))
        for index, record in enumerate(records):
            write(os.path.join(folder, "%s-%d.json" % (session, index)),
                  record if isinstance(record, str) else json.dumps(record))

    def transcript(self, session):
        return os.path.join(self.config, "projects", "p", session + ".jsonl")

    def agent_transcript(self, who, last, earlier=(), run=None):
        """Write the agent's transcript, `earlier` records then `last`, where the Agent tool puts it, or with `run`
        where a Workflow call puts it."""
        session, agent = od_who(who)
        folder = os.path.join(self.transcript(session)[:-len(".jsonl")], "subagents")
        if run:
            folder = os.path.join(folder, "workflows", run)
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "agent-%s.jsonl" % agent)
        write(path, "".join(json.dumps(record) + "\n" for record in list(earlier) + [last]))
        return path

    def main_stop(self, session, active=False):
        """The Stop hook of the session's main loop. Returns what it prints."""
        body = {"hook_event_name": "Stop", "session_id": session, "cwd": NOGIT, "stop_hook_active": active,
                "transcript_path": self.transcript(session)}
        env = dict(os.environ, CLAUDE_CONFIG_DIR=self.config, LOCAL_TIME_NOW=ov_clock(0))
        env.pop("CLAUDE_CODE_SESSION_ID", None)
        run = subprocess.run([sys.executable, os.path.join(os.path.dirname(AMK_GUARD), "stall_watch.py"), "--stop"],
                             input=json.dumps(body), capture_output=True, text=True, env=env, timeout=60)
        if (run.returncode != 0 or "Traceback" in run.stderr) and not self.fault:
            self.fault = "the Stop hook ended %d: %s" % (run.returncode, run.stderr.strip()[-160:])
        return run.stdout

    def run(self, seconds, session, raw=None, tool="", tool_input=None, agent_id=None):
        case = ov_case(tool, tool_input or {}, NOGIT, self.config, session, seconds, agent_id=agent_id,
                       agent_type="general-purpose" if agent_id else None, transcript=self.transcript(session))
        case.update(raw=raw, guard=AMK_GUARD)
        return decide(case)

    def call(self, want, who, tool, tool_input, seconds=0, carries=()):
        session, agent = od_who(who)
        got, reason = self.run(seconds, session, tool=tool, tool_input=dict(tool_input), agent_id=agent)
        problem = ov_want(got, reason, want, OD_RULE)
        if not problem:
            problem = "".join("the refusal does not hold %r: %s" % (part, reason[:160])
                              for part in carries if part not in reason)
        if problem and not self.fault:
            self.fault = "%s's %s %s at %ds: %s" % (who, tool.rpartition("__")[2], json.dumps(tool_input)[:80],
                                                    seconds, problem)

    def sim(self, want, who, action="tap", device=OD_U, seconds=0, carries=(), key="device"):
        tool_input = {"action": action}
        if device:
            tool_input[key] = device
        self.call(want, who, OD_SIM, tool_input, seconds, carries)

    def chrome(self, want, who, short="computer", tool_input=None, tab=7, seconds=0):
        if tool_input is None:
            tool_input = dict({"computer": {"action": "left_click", "coordinate": [1, 1]},
                               "navigate": {"url": "about:blank"}}.get(short, {}), tabId=tab)
        self.call(want, who, OD_CHROME + short, tool_input, seconds)

    def screen(self, want, who, short="left_click", seconds=0, tool_input=None):
        self.call(want, who, OD_SCREEN + short, tool_input or {}, seconds)

    def stop(self, who, seconds=0):
        session, agent = od_who(who)
        # copy-of: hooks/test_precompact_handoff.py: the hook payload's keys come from Claude Code, outside this repo
        got, reason = self.run(seconds, session, raw=json.dumps({
            "hook_event_name": "SubagentStop", "session_id": session, "agent_id": agent,
            "agent_type": "general-purpose", "cwd": NOGIT, "transcript_path": self.transcript(session)}))
        if got != "allow" and not self.fault:
            self.fault = "SubagentStop of %s answered %s: %s" % (who, got, reason[:120])

    def state_files(self):
        """The files under <config>/state/ that name the simulator OD_U: where the hold is kept, by whatever name."""
        found = []
        for folder, _dirs, names in os.walk(os.path.join(self.config, "state")):
            for name in names:
                with open(os.path.join(folder, name), "rb") as handle:
                    if OD_U.encode() in handle.read():
                        found.append(os.path.join(folder, name))
        return found


def od_case(name, what):
    """Register the decorated story function as a log check of this family."""
    def register(story_of):
        def check():
            story = OdStory(name)
            problem = story_of(story) or story.fault
            return (False, problem) if problem else (True, "each step went as wanted")
        label = "one-driver: " + what
        LOG_FAMILY[label] = "one-driver"
        globals()["LOG_CHECKS"] = LOG_CHECKS + ((label, check),)
        return story_of
    return register


@od_case("sim", "a simulator an agent drives is refused to every other holder, and reads of it pass")
def od_sim(story):
    story.sim("allow", "a1")
    story.sim("deny", "a2")
    story.sim("deny", "a2", key="udid")
    story.sim("deny", "main")
    story.sim("deny", "other")
    story.sim("deny", "other-a1")
    story.sim("allow", "a2", device=OD_V)
    for action in ("screenshot", "inspect", "attach"):
        story.sim("allow", "a2", action)
    story.sim("allow", "a1")
    session, agent = od_who("a2")
    _got, reason = story.run(0, session, tool=OD_SIM, tool_input={"action": "tap", "device": OD_U}, agent_id=agent)
    lacks = [part for part in ("agent ends", "turn ends", "reads", "override one-driver") if part not in reason]
    if lacks:
        return story.fault or "the refusal does not say %r: %s" % (lacks, reason[:300])
    timed = re.search(r"\d+\s*(s|sec|seconds?|min|minutes?|hours?)\b", reason)
    if timed:
        return story.fault or "the refusal promises a time, %r" % timed.group(0)


@od_case("actions", "each input action on a held simulator is refused")
def od_actions(story):
    story.sim("allow", "a1")
    for action in OD_INPUT_ACTIONS:
        story.sim("deny", "a2", action)


@od_case("reads-hold-nothing", "a screenshot, inspect or attach takes no hold")
def od_reads(story):
    for action in ("screenshot", "inspect", "attach"):
        story.sim("allow", "a1", action)
    story.sim("allow", "a2")
    story.sim("deny", "a1")


@od_case("parent", "the session's own hold passes to its own agent, and to no other session")
def od_parent(story):
    story.sim("allow", "main")
    story.sim("deny", "other")
    story.sim("deny", "other-a1")
    story.sim("allow", "a1")
    story.sim("deny", "main")
    story.sim("deny", "a2")


@od_case("unnamed", "an agent's simulator input must name its device, and the session's need not")
def od_unnamed(story):
    story.sim("deny", "a1", device="", carries=("UDID",))
    # A device name or "booted" is no UDID: it would be a second key for a device that another holder drives.
    for key in ("device", "udid"):
        for named in ("iPhone 17 Pro", "booted"):
            story.sim("deny", "a1", device=named, carries=("UDID",), key=key)
    story.sim("allow", "a1", device=OD_V.lower())
    story.sim("allow", "a1", "screenshot", device="")
    story.sim("allow", "a1", "screenshot", device="booted")
    story.sim("allow", "main", device="")


@od_case("stop", "a hold ends at its own agent's SubagentStop, not at another's")
def od_stop(story):
    story.sim("allow", "a1")
    story.stop("a2")
    story.stop("other-a1")
    story.sim("deny", "a2")
    story.stop("a1")
    story.sim("allow", "a2")
    story.sim("deny", "a1")


@od_case("age", "a hold does not end with time")
def od_age(story):
    story.sim("allow", "a1")
    for seconds in (601, 86400 * 30):
        story.sim("deny", "a2", seconds=seconds)
        story.sim("deny", "other", seconds=seconds)
    story.sim("allow", "a1", seconds=86400 * 30)


@od_case("main-stop", "the main loop's Stop drops its own hold, not an agent's or another session's")
def od_main_stop(story):
    third = "0D000000-DDDD-4000-8000-000000000004"
    for active, chrome_tab in ((False, 7), (True, 8)):
        story.sim("allow", "main")
        story.chrome("allow", "main", tab=chrome_tab)
        story.sim("allow", "a1", device=OD_V)
        story.sim("allow", "other", device=third)
        story.sim("deny", "other")
        story.main_stop(OD_S1, active)
        story.sim("allow", "other")
        story.chrome("allow", "other", tab=chrome_tab)
        story.sim("deny", "other", device=OD_V)
        story.sim("deny", "main", device=third)
        # The next round starts from free targets.
        story.main_stop(OD_S2)
        story.stop("a1")
        if story.fault:
            return "stop_hook_active %s: %s" % (active, story.fault)


@od_case("main-stop-quiet", "the main loop's Stop writes nothing with no hold, and a broken state changes no output")
def od_main_stop_quiet(story):
    clean = story.main_stop(OD_S1)
    if story.state_files() or os.path.isfile(os.path.join(story.config, "state", "one-driver.json")):
        return "a Stop with no hold wrote a hold file"
    write(os.path.join(story.config, "state", "one-driver.json"), "{not json")
    if story.main_stop(OD_S1) != clean:
        return story.fault or "a corrupt state file changed what the Stop hook prints"
    os.remove(os.path.join(story.config, "state", "one-driver.json"))
    os.makedirs(os.path.join(story.config, "state", "one-driver.json"))
    if story.main_stop(OD_S1) != clean:
        return story.fault or "an unreadable state file changed what the Stop hook prints"


# The harness's own last record of an agent that TaskStop or Esc ended (override.INTERRUPT_NOTE).
def od_said(text, as_list=True):
    content = [{"type": "text", "text": text}] if as_list else text
    return {"type": "user", "isSidechain": True, "message": {"role": "user", "content": content}}


OD_INTERRUPT = "[Request interrupted by user for tool use]"
OD_DONE = {"type": "assistant", "isSidechain": True,
           "message": {"role": "assistant", "content": [{"type": "text", "text": "done"}]}}


def od_api_error(error=None, mark=True):
    """The harness's own record of an API error. Only a rate limit or a failed sign-in ends the agent: after a
    `server_error` (connection lost, computer slept) the agent goes on."""
    record = {"type": "assistant", "isSidechain": True,
              "message": {"role": "assistant", "model": "<synthetic>",
                          "content": [{"type": "text", "text": "API Error"}]}}
    if mark:
        record["isApiErrorMessage"] = True
    if error:
        record["error"] = error
    return record


OD_TERMINAL_ERRORS = ("rate_limit", "authentication_failed")


@od_case("interrupt", "a hold of an agent whose transcript ends on the interrupt note or a terminal API error is dropped "
         "at a conflict")
def od_interrupt(story):
    endings = [("interrupt note", od_said(OD_INTERRUPT), None, "main"),
               ("interrupt note", od_said(OD_INTERRUPT, False), "wf_0000-1", "a2")]
    for error in OD_TERMINAL_ERRORS:
        endings += [(error, od_api_error(error), None, "main"), (error, od_api_error(error), "wf_0000-1", "a2")]
    for ending, last, run, who in endings:
        story.sim("allow", "a1")
        story.agent_transcript("a1", last, earlier=(OD_DONE,), run=run)
        story.sim("allow", who)
        story.sim("deny", "other")
        story.stop("a2")
        story.main_stop(OD_S1)
        shutil.rmtree(os.path.join(story.config, "projects"))
        if story.fault:
            return "%s, workflow run %s: %s" % (ending, run, story.fault)
    story.sim("allow", "a1", device=OD_V)
    story.agent_transcript("a1", od_said(OD_INTERRUPT))
    story.sim("allow", "other", device=OD_V)


@od_case("interrupt-not-last", "a hold stays when the agent's transcript does not end on the interrupt note or a "
         "terminal API error")
def od_interrupt_not_last(story):
    story.sim("allow", "a1")
    story.sim("deny", "a2")  # no transcript on disk
    # An agent's own reply that quotes the note, and records that only quote an API error record, end no hold.
    quoted = {"type": "assistant", "isSidechain": True,
              "message": {"role": "assistant", "content": [{"type": "text", "text": OD_INTERRUPT}]}}
    error_text = json.dumps(od_api_error("rate_limit"))
    error_reply = {"type": "assistant", "isSidechain": True,
                   "message": {"role": "assistant", "content": [{"type": "text", "text": error_text}]}}
    error_read = od_said([{"type": "tool_result", "tool_use_id": "t1", "content": error_text}], as_list=False)
    keeps = [("a reply last", OD_DONE, ()), ("a reply after the note", OD_DONE, (od_said(OD_INTERRUPT),)),
             ("a user message last", od_said("go on"), ()), ("a reply that quotes the note", quoted, ()),
             ("a server_error last", od_api_error("server_error"), ()),
             ("another error value", od_api_error("invalid_request"), ()),
             ("an API error with no `error`", od_api_error(), ()),
             ("`error` with no API error mark", od_api_error("rate_limit", mark=False), ())]
    for error in OD_TERMINAL_ERRORS:
        keeps.append(("a reply after a %s" % error, OD_DONE, (od_api_error(error),)))
    keeps += [("a user message that quotes a rate_limit record", od_said(error_text), ()),
              ("a reply that quotes a rate_limit record", error_reply, ()),
              ("a tool result that quotes a rate_limit record", error_read, ())]
    for what, last, earlier in keeps:
        path = story.agent_transcript("a1", last, earlier=earlier)
        story.sim("deny", "a2")
        story.sim("deny", "main")
        if story.fault:
            return "%s: %s" % (what, story.fault)
    os.remove(path)
    os.makedirs(path)
    story.sim("deny", "a2")


@od_case("session-gone", "another session's hold is dropped when no record of that session can be live")
def od_session_gone(story):
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait(timeout=60)
    gone = {"sessionId": OD_S2, "pid": dead.pid, "startedAt": 0, "status": "busy"}
    for what, records in (("no record", ()), ("a dead record", (gone,))):
        story.sim("allow", "other")
        story.records(OD_S2, *records)
        story.sim("allow", "main")
        story.records(OD_S2, story.live(OD_S2))
        story.sim("deny", "other")
        story.main_stop(OD_S1)
        if story.fault:
            return "%s: %s" % (what, story.fault)


@od_case("session-kept", "another session's hold stays while a record of that session may be live")
def od_session_kept(story):
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait(timeout=60)
    gone = {"sessionId": OD_S2, "pid": dead.pid, "startedAt": 0, "status": "busy"}
    story.sim("allow", "other")
    story.sim("deny", "main")
    # A start time far from the live process's own reads "cannot tell", not dead.
    unsure = dict(story.live(OD_S2), startedAt=story.live(OD_S2)["startedAt"] - 999999999)
    for what, records in (("cannot tell", (unsure,)), ("one dead and one live", (gone, story.live(OD_S2))),
                          ("an unparsable record file", ("{not json",)), ("a record file that holds a list", ("[]",))):
        story.records(OD_S2, *records)
        story.sim("deny", "main")
        story.sim("deny", "a1")
        if story.fault:
            return "%s: %s" % (what, story.fault)
    story.records(OD_S2)
    # The caller's own session needs no record to keep its agent's hold.
    story.records(OD_S1)
    story.sim("allow", "a1", device=OD_V)
    story.sim("deny", "a2", device=OD_V)
    story.sim("deny", "main", device=OD_V)
    if story.fault:
        return "the caller's own session has no record: %s" % story.fault
    folder = os.path.join(story.config, "sessions")
    if os.name != "nt" and os.geteuid() != 0:
        os.chmod(folder, 0)
        try:
            story.sim("deny", "main")
        finally:
            os.chmod(folder, 0o700)
        if story.fault:
            return "a sessions folder that cannot be listed: %s" % story.fault


@od_case("restart", "a hold taken before its session's live process started is dropped")
def od_restart(story):
    story.sim("allow", "other")
    story.sim("allow", "other-a1", device=OD_V)
    story.sim("allow", "a1", device="0D000000-DDDD-4000-8000-000000000004")
    children = []
    try:
        for session in (OD_S1, OD_S2):
            child = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
            children.append(child)
            later = {"sessionId": session, "pid": child.pid, "startedAt": int(time.time() * 1000), "status": "busy"}
            if session == OD_S2:
                # One live record from before the hold keeps it: every live record must be later.
                story.records(session, story.live(session), later)
                story.sim("deny", "main")
                story.sim("deny", "main", device=OD_V)
            story.records(session, later)
        story.sim("allow", "main")
        story.sim("allow", "main", device=OD_V)
        story.sim("allow", "other", device="0D000000-DDDD-4000-8000-000000000004")
    finally:
        for child in children:
            child.stdin.close()
            child.wait(timeout=60)


@od_case("idle", "another session's main-loop hold is dropped when that session reads idle")
def od_idle(story):
    story.sim("allow", "other")
    story.sim("deny", "a1")
    # One busy record of two keeps it: every live record must read idle.
    story.records(OD_S2, story.live(OD_S2, "idle"), story.live(OD_S2))
    story.sim("deny", "a1")
    story.records(OD_S2, story.live(OD_S2, "idle"))
    story.sim("allow", "a1")


@od_case("idle-agent", "an agent's hold stays when its session reads idle")
def od_idle_agent(story):
    story.sim("allow", "other-a1")
    story.records(OD_S2, story.live(OD_S2, "idle"))
    story.sim("deny", "main")
    story.sim("deny", "a1")


@od_case("chrome", "a Chrome tab an agent drives is refused to every other holder, and reads of it pass")
def od_chrome(story):
    story.chrome("allow", "a1")
    for short in ("computer", "navigate", "form_input", "javascript_tool", "tabs_close_mcp"):
        story.chrome("deny", "a2", short)
    story.chrome("deny", "a2", "browser_batch", {"actions": [
        {"name": "computer", "input": {"action": "left_click", "coordinate": [1, 1], "tabId": 7}}]})
    story.chrome("deny", "main")
    story.chrome("deny", "other")
    story.chrome("allow", "a2", "computer", {"action": "screenshot", "tabId": 7})
    for short in ("get_page_text", "read_page", "find"):
        story.chrome("allow", "a2", short)
    story.chrome("allow", "a2", tab=8)
    story.stop("a1")
    story.chrome("allow", "a2")


@od_case("screen", "the screen an agent drives is refused to every other holder in any session, and reads of it pass")
def od_screen(story):
    story.screen("allow", "a1")
    # copy-of: hooks/shared_names.py: written out, so an input call dropped from the code still has its refusal case
    for short in ("left_click", "type", "key", "computer_batch", "open_application", "app_click", "app_type"):
        story.screen("deny", "other-a2", short)
    story.screen("deny", "main")
    for short in ("screenshot", "app_screenshot", "zoom", "cursor_position", "list_apps"):
        story.screen("allow", "other-a2", short)
    story.stop("a1")
    story.screen("allow", "other-a2")


# A batch item names its act in `action`. These only read the screen.
OD_BATCH_READS = [{"action": "screenshot"}, {"action": "zoom", "region": [0, 0, 10, 10]}, {"action": "wait", "duration": 1}]
OD_BATCH_CLICK = {"action": "left_click", "coordinate": [1, 1]}


@od_case("batch-reads", "a computer_batch or app_batch that holds only reads takes no hold and is never refused")
def od_batch_reads(story):
    batches = (("computer_batch", {}), ("app_batch", {"app": "Notes"}))
    for short, extra in batches:
        story.screen("allow", "a1", short, tool_input=dict(extra, actions=OD_BATCH_READS))
    story.screen("allow", "a2")
    for short, extra in batches:
        for who in ("a1", "other", "main"):
            story.screen("allow", who, short, tool_input=dict(extra, actions=OD_BATCH_READS))
        # One input act among the reads makes the batch an input call.
        story.screen("deny", "a1", short, tool_input=dict(extra, actions=OD_BATCH_READS + [OD_BATCH_CLICK]))


@od_case("release-passes", "release_full_control and app_release are never refused, and leave another's hold in place")
def od_release_passes(story):
    story.screen("allow", "a1")
    for short in ("release_full_control", "app_release"):
        for who in ("other", "a2", "main"):
            story.screen("allow", who, short)
    story.screen("deny", "other")


@od_case("release-drops", "release_full_control and app_release drop the caller's own hold and take none")
def od_release_drops(story):
    for short in ("release_full_control", "app_release"):
        story.screen("allow", "a1")
        story.screen("allow", "a1", short)
        story.screen("allow", "other")
        story.screen("allow", "other", short)
        story.screen("allow", "main", short)
        story.screen("allow", "a2")
        story.screen("allow", "a2", short)
    # A screen release drops the screen alone: the caller's simulator hold stays.
    story.stop("a2")
    story.sim("allow", "a1")
    story.screen("allow", "a1")
    story.screen("allow", "a1", "release_full_control")
    story.screen("allow", "other")
    story.sim("deny", "other")


@od_case("refused-holds-nothing", "a call that another rule refuses records no hold")
def od_refused(story):
    session, agent = od_who("a1")
    batch = {"actions": [{"name": "computer", "input": {"action": "left_click", "tabId": 7}},
                         {"name": "file_upload", "input": {"tabId": 7}}]}
    got, reason = story.run(0, session, tool=OD_CHROME + "browser_batch", tool_input=batch, agent_id=agent)
    problem = ov_want(got, reason, "deny", "agent-mcp-kind")
    if problem:
        return "control: the batch with a file_upload is not refused by agent-mcp-kind: " + problem
    story.chrome("allow", "a2")
    story.chrome("deny", "a1")


@od_case("override", "`override one-driver` moves the hold to the caller")
def od_override(story):
    story.sim("allow", "a1")
    story.sim("deny", "other")
    ov_restamp(story.config, -60)  # the refusal the override answers, on the story's clock, not the real one
    note = ov_type(story.config, OD_S2, "override one-driver")
    got, reason = story.run(1, OD_S2, tool=OD_SIM, tool_input={"action": "tap", "device": OD_U})
    problem = ov_want(got, reason, "allow", OD_RULE)
    if problem:
        return story.fault or "the call after the override: %s %s" % (problem, note)
    story.sim("allow", "other", seconds=2)
    story.sim("deny", "a1", seconds=3)


@od_case("corrupt", "a corrupt or unreadable state file allows")
def od_corrupt(story):
    story.sim("allow", "a1")
    story.sim("deny", "a2")
    files = story.state_files()
    if len(files) != 1:
        return story.fault or "want one file under <config>/state/ that names the held device, found %r" % files
    write(files[0], "{not json")
    story.sim("allow", "a2")
    if os.path.isfile(files[0]):
        os.remove(files[0])
    os.makedirs(files[0])
    story.sim("allow", "a2", seconds=1)


@od_case("writes", "a read writes no hold, and a holder's further input writes nothing")
def od_writes(story):
    story.sim("allow", "a1", "screenshot")
    if story.state_files():
        return "a screenshot wrote a hold"
    story.sim("allow", "a1")
    files = story.state_files()
    if len(files) != 1:
        return story.fault or "want one file under <config>/state/ that names the held device, found %r" % files
    old = 10 ** 18  # a fixed past time in ns, so any rewrite shows as another mtime
    os.utime(files[0], ns=(old, old))
    story.sim("allow", "a1", seconds=10)
    story.sim("allow", "a1", seconds=200)
    story.sim("allow", "a1", seconds=5000)
    story.sim("deny", "a2", seconds=5001)
    story.sim("allow", "a2", "screenshot", seconds=5002)
    if os.stat(files[0]).st_mtime_ns != old:
        return story.fault or "the hold was rewritten by its holder's further input, by a refused call or by a read"
