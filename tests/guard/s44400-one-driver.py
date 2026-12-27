# section 44400
FAMILY = "one-driver"
# One driver per simulator, Chrome tab and screen (rule one-driver; owner, 13:48 CST Dec 26 2026). A holder is the
# session and the agent_id, empty for the main loop. An input action takes a hold and is checked; a read never is. The
# main loop's hold never blocks its own session's agents. A hold ends at SubagentStop, or 600 s after the last input.
# Each story runs its own config folder, so its holds are its own, on the fixed clock LOCAL_TIME_NOW. The guard copy is
# section 44350's, whose allow list covers every mcp__ tool, so a refusal is this rule's and an allow is a real one.
# Uses from earlier sections: AMK_GUARD, AMK_SIM (44350); ov_case, ov_want, ov_type, ov_restamp (36421); decide (27664).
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

    def run(self, seconds, session, raw=None, tool="", tool_input=None, agent_id=None):
        case = ov_case(tool, tool_input or {}, NOGIT, self.config, session, seconds, agent_id=agent_id,
                       agent_type="general-purpose" if agent_id else None)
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
        got, reason = self.run(seconds, session, raw=json.dumps({
            "hook_event_name": "SubagentStop", "session_id": session, "agent_id": agent,
            "agent_type": "general-purpose", "cwd": NOGIT}))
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


@od_case("age", "a hold ends 600 s after its holder's last input")
def od_age(story):
    story.sim("allow", "a1", seconds=0)
    story.sim("deny", "a2", seconds=599)
    story.sim("allow", "a2", seconds=601)
    story.sim("deny", "a1", seconds=602)
    story.sim("allow", "a1", device=OD_V, seconds=0)
    story.sim("allow", "a1", device=OD_V, seconds=300)
    story.sim("deny", "a2", device=OD_V, seconds=700)
    story.sim("allow", "a2", device=OD_V, seconds=901)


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


@od_case("override", "`override one-driver` lifts the refusal")
def od_override(story):
    story.sim("allow", "a1")
    story.sim("deny", "other")
    ov_restamp(story.config, -60)  # the refusal the override answers, on the story's clock, not the real one
    note = ov_type(story.config, OD_S2, "override one-driver")
    got, reason = story.run(1, OD_S2, tool=OD_SIM, tool_input={"action": "tap", "device": OD_U})
    problem = ov_want(got, reason, "allow", OD_RULE)
    if problem:
        return story.fault or "the call after the override: %s %s" % (problem, note)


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


@od_case("writes", "a read writes no hold, and a hold is rewritten at most about once a minute")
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
    story.sim("allow", "a1", seconds=30)
    story.sim("deny", "a2", seconds=40)
    story.sim("allow", "a2", "screenshot", seconds=45)
    if os.stat(files[0]).st_mtime_ns != old:
        return story.fault or "the hold was rewritten within a minute of its write, or by a refused call or a read"
    story.sim("allow", "a1", seconds=200)
    files = story.state_files()
    if not files or os.stat(files[0]).st_mtime_ns == old:
        return story.fault or "an input 200 s after the write did not refresh the hold"
