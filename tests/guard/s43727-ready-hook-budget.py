# section 43727
FAMILY = "ready-mcp-mark-guard"
#
# One call's ready reads share one budget. A hook that runs past its 60 s timeout lets the call through, so the reads of one
# `gh pr ready` (the records-page read of rule records-page-ready, its worktree's removal, and the reads of rule
# ready-mcp-mark-guard) must end inside 50 s of the first read. The page read keeps 10 s back for the removal. The page read reads
# the pull request's head once, and the mark rule judges that head: it reads no head of its own. A page read that finds under 1 s
# left to use reads as unknown and refuses. A mark with no page read handed over refuses. The agent scan of the mark rule stops
# at the budget's end.
#
# WHY IN PROCESS. The verdict depends on elapsed time, so a synthetic clock stands in for time.monotonic and nothing sleeps.
# Each check loads guard_merge fresh (_load_guard_merge, section 22192, the guard under test), because the budget's clock is
# per process: one fresh load is one hook process. The merge tool, the pass shas and the clock are fakes, patched on that load;
# the guard code between them is real, and ci_wake.triggers, the one parser of a ready mark, reads each command for real.
# Names the code may rename (READY_HOOK_BUDGET, ready_budget_left) are never read here: the claim is the literal 50 s, so a
# case that fails fails on an assert, not on a missing name.
#
# SCOPE FIRST. Each case asserts that the reads it measures ran before it asserts what they cost, because a budget that no
# read spent is a budget no read exceeded.

import types as _rb_types

RB_PREFIX = "ready-budget: "
RB_BUDGET = 50        # seconds: the total the reads of one call may take
RB_CLEANUP = 10       # seconds: the worktree's removal after a page read, which merge.py runs under its own 10 s
RB_WHERE = "/work/repo"
RB_STOOD = "aaaaaaa"  # a sha that a ready pass stood for
RB_HEAD = "b" * 40    # the head of a fake pull request that `heads` does not name: no stood sha is a prefix of it, so a head that is judged refuses
RB_PAIR_HEADS = {12: "c" * 40, 13: "d" * 40}  # two pull requests of one repo, each with its own head, for _RbWorld(heads=...)


class _RbWorld:
    """The ready reads of one hook process against a synthetic clock. A fake page read reads its pull request's head first, as
    merge.ready_page_state does, then spends page_spend(granted) seconds: the head read is inside that spend. `granted` is the
    deadline the guard asked for. page_state is the state the fake page read returns: "current", or "skip" for a pull request the
    page rule does not judge (a base that is not the default branch, a Record-claim head, a head behind the base tip). `heads`
    gives a pull request its own head, by number; a number it does not name has RB_HEAD."""

    def __init__(self, page_spend, page_state="current", heads=None):
        self.clock = 0.0
        self.loads = 0                # merge_module() calls
        self.page_grants = []         # the deadline of each page read, in order
        self.head_grants = []         # the deadline of each head read, in order: the page reads' and the mark's
        self.head_numbers = []        # the pull request number of each head read, in order
        self.heads = dict(heads or {})  # pull request number -> its head
        self.page = None              # ready_page_hit's answer
        self.mark = None              # ready_mark_hit's answer
        self._granted = None
        world = self

        @contextlib.contextmanager
        def shared_deadline(seconds):
            world._granted = seconds
            yield

        class Host:
            def __init__(self, repo=None, cwd=None):
                self.head = None  # the head of the last pr() read, which the page rule hands to the mark rule

            def pr_number(self, selector):
                return int(selector) if str(selector).isdigit() else 12

            def pr(self, number):
                world.head_grants.append(world._granted)
                world.head_numbers.append(number)
                self.head = world.heads.get(number, RB_HEAD)
                return {"head": self.head}

        def ready_page_state(where, number, host):
            world.page_grants.append(world._granted)
            host.pr(number)  # merge.ready_page_state reads the head before anything else
            world.clock += page_spend(world._granted)
            return page_state

        self.tool = _rb_types.SimpleNamespace(shared_deadline=shared_deadline, Host=Host, ready_page_state=ready_page_state)
        self.time = _rb_types.SimpleNamespace(monotonic=lambda: world.clock)
        self._active = self.tool

    def module(self):
        self.loads += 1
        return self._active

    def judge(self, command, stood, page=True, transcript=None, mark_command=None):
        """ready_page_hit and then ready_mark_hit, as judge_shell calls them, on one fresh guard_merge. A refused page read ends
        the call, as it does there, so the mark is judged only when the page read passed. page=False judges the mark alone.
        transcript=None patches the pass shas to `stood`. A transcript path runs the real scan of that file, and of the agent
        files beside it; `stood` is then unused. The real merge tool answers every name the fake does not, so the pass lines
        are read as the tool prints them."""
        gm = _load_guard_merge()
        real = gm.merge_module() if transcript is not None else None  # loaded before the patch below
        self._active = self.tool if real is None else _RbRealPatterns(self.tool, real)
        scan = mock.patch.object(gm, "_ready_pass_shas", return_value=stood) if transcript is None else contextlib.nullcontext()
        with mock.patch.object(gm, "merge_module", self.module), \
                mock.patch.object(gm, "uses_merge_tool", return_value=True), \
                scan, \
                mock.patch.object(gm, "time", self.time, create=True):
            if page:
                self.page = gm.ready_page_hit("Bash", {}, command, RB_WHERE)
            if self.page is None:
                self.mark = gm.ready_mark_hit("Bash", {}, transcript or "a transcript", RB_WHERE, mark_command or command)
        return self


class _RbRealPatterns:
    """The fake merge tool of one judge, with every name it lacks read from the real merge tool (its pass-line patterns)."""

    def __init__(self, fake, real):
        self._fake = fake
        self._real = real

    def __getattr__(self, name):
        return getattr(self._fake, name) if hasattr(self._fake, name) else getattr(self._real, name)


def _rb_whole_deadline(granted):
    return granted


def _rb_whole_deadline_and_removal(granted):
    return granted + RB_CLEANUP


def _rb_fast(granted):
    return 5.0


# 1. A page read that spends its whole deadline is the call's only head read: the mark rule reads no head of its own, so the reads
# of the call stay within the budget. Rests on ruling 34d, one head read shared by both rules (owner, 20:56 CST Dec 2 2026).
def rb_case_page_read_is_the_only_head_read():
    world = _RbWorld(_rb_whole_deadline).judge("gh pr ready 12", {RB_STOOD})
    if len(world.page_grants) != 1 or not world.head_grants:
        return False, "scope: want one page read with its head read, got page grants %r and head reads %r" % (
            world.page_grants, world.head_grants)
    if len(world.head_grants) != 1:
        return False, "the mark made a head read of its own after the page read: head reads %r, want the page read's only" % (
            world.head_grants,)
    if world.clock > RB_BUDGET:
        return False, "the reads spent %s s on the synthetic clock, over the %d s call budget" % (world.clock, RB_BUDGET)
    return True, "page read %s s with its one head read, within %d s" % (world.page_grants[0], RB_BUDGET)


# The control of 1: a quick page read hands its head to the mark, and a head no pass stood for is refused. So the head that case 1
# counts is the head the mark judges, and the refusal comes from that head. Rests on ruling 34d, one head read shared by both
# rules (owner, 20:56 CST Dec 2 2026).
def rb_case_quick_page_read_hands_its_head_to_the_mark():
    world = _RbWorld(_rb_fast).judge("gh pr ready 12", {RB_STOOD})
    if world.page is not None:
        return False, "scope: the page read refused: %r" % (world.page,)
    if not world.head_grants:
        return False, "scope: the page read made no head read"
    if world.mark is None or not world.mark[1].startswith("ready mark with no ready pass"):
        return False, "the head no pass stood for was not refused: %r" % (world.mark,)
    return True, "the page read's head read ran, and the mark refused the head no pass stood for"


# 2a. With the call's budget spent, a page read reads unknown and refuses. The second mark of one call begins after the first
# mark's page read spent its whole deadline and its removal.
def rb_case_page_read_with_budget_spent_refuses_unknown():
    world = _RbWorld(_rb_whole_deadline_and_removal).judge("gh pr ready 12 && gh pr ready 13", {RB_STOOD})
    if world.clock < RB_BUDGET or world.page_grants[:1] != [40]:
        return False, "scope: the first page read should spend the whole %d s budget, got grants %r and a clock at %s" % (
            RB_BUDGET, world.page_grants, world.clock)
    if world.page is None:
        return False, "the second page read, begun with the %d s spent, was allowed with %r s granted" % (
            RB_BUDGET, world.page_grants[1:])
    if world.page[1] != "ready, page read unknown":
        return False, "the second page read was refused as %r, want an unknown read" % (world.page[1],)
    if len(world.page_grants) != 1:
        return False, "the second page read started with no budget left: grants %r" % (world.page_grants,)
    return True, "the second page read refused as unknown and started no read"


# The control of 2a: after a quick first read, the second page read runs and passes.
def rb_case_page_read_with_budget_left_runs():
    world = _RbWorld(_rb_fast).judge("gh pr ready 12 && gh pr ready 13", {RB_STOOD})
    if world.page is not None:
        return False, "the second page read refused with budget left: %r" % (world.page,)
    if len(world.page_grants) != 2:
        return False, "want both page reads to run, got grants %r" % (world.page_grants,)
    return True, "both page reads ran, with %r s granted" % (world.page_grants,)


# 2b. With the call's budget spent, the mark judges the head the page read handed over: a pass for another head refuses it.
# Rests on ruling 34d, one head read shared by both rules (owner, 20:56 CST Dec 2 2026): the mark reads no head of its own.
def rb_case_mark_after_spent_budget_refuses_a_pass_for_another_head():
    world = _RbWorld(_rb_whole_deadline_and_removal).judge("gh pr ready 12", {RB_STOOD})
    if world.page is not None or len(world.page_grants) != 1 or world.clock < RB_BUDGET:
        return False, "scope: want one page read that passed and spent the %d s budget, got %r, grants %r, clock %s" % (
            RB_BUDGET, world.page, world.page_grants, world.clock)
    if world.mark is None:
        return False, "the mark was allowed after the page read spent the whole %d s budget, with a pass for another head" % RB_BUDGET
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason:
        return False, "the mark was refused, but the refusal does not name rule ready-mcp-mark-guard: %r" % (reason[:120],)
    return True, "refused as %r: the head the page read handed over had no pass" % (matched,)


# The control of 2b: after the same spent budget, a pass on the page read's head is allowed, so the refusal of 2b comes from the
# head the mark judges and not from the budget.
def rb_case_mark_after_spent_budget_allows_a_pass_on_the_page_head():
    world = _RbWorld(_rb_whole_deadline_and_removal).judge("gh pr ready 12", {RB_HEAD})
    if world.page is not None or len(world.page_grants) != 1 or world.clock < RB_BUDGET:
        return False, "scope: want one page read that passed and spent the %d s budget, got %r, grants %r, clock %s" % (
            RB_BUDGET, world.page, world.page_grants, world.clock)
    if world.mark is not None:
        return False, "a pass on the page read's head was refused after the budget was spent: %r" % (world.mark,)
    return True, "the pass on the page read's head was allowed after the %d s budget was spent" % RB_BUDGET


# 1b. After a quick page read, a ready pass for the head that page read handed over is allowed, and the mark reads no head of its own.
def rb_case_mark_after_quick_page_read_reads_no_head():
    world = _RbWorld(_rb_fast).judge("gh pr ready 12", {RB_HEAD})
    if world.page is not None or len(world.page_grants) != 1:
        return False, "scope: want one page read that passed, got %r with grants %r" % (world.page, world.page_grants)
    if not world.head_grants:
        return False, "scope: the page read made no head read, so the mark has no head to judge"
    if len(world.head_grants) != 1:
        return False, "the mark made a second head read: head reads %r, want the page read's only" % (world.head_grants,)
    if world.mark is not None:
        return False, "a pass on the page read's head was refused: %r" % (world.mark,)
    return True, "one head read, the page read's, and the pass on that head was allowed"


# The control of 1c: a page read the page rule skips (a pull request whose base is not the default branch) still hands its head
# over, so a pass on that head is allowed. The skip is decided after the head read, so the mark has the head either way.
def rb_case_skip_page_read_hands_its_head_to_the_mark():
    world = _RbWorld(_rb_fast, page_state="skip").judge("gh pr ready 12", {RB_HEAD})
    if world.page is not None:
        return False, "scope: the skip page read refused the call: %r" % (world.page,)
    if not world.head_grants:
        return False, "scope: the skip page read made no head read"
    if world.mark is not None:
        return False, "a pass on the head of a pull request the page rule skipped was refused: %r" % (world.mark,)
    return True, "the skip page read handed its head over, and the pass on that head was allowed"


# 1d. A mark judged with no page read in its call refuses, even on a pass for the head: no page read handed a head over, so the
# mark has no head it may judge.
def rb_case_mark_with_no_page_read_is_refused():
    world = _RbWorld(_rb_fast).judge("gh pr ready 12", {RB_HEAD}, page=False)
    if world.loads != 1:
        return False, "scope: a gh pr ready should load the merge tool once, it loaded it %d time(s)" % world.loads
    if world.mark is None:
        return False, "a pass on the head was allowed with no page read to hand the head over"
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason:
        return False, "the refusal does not name rule ready-mcp-mark-guard: %r" % (reason[:120],)
    return True, "refused as %r: the mark had no page head to judge" % (matched,)


# 3. A shell text that holds "already", and no `gh pr ready`, loads no merge tool: it is only parsed.
def rb_case_text_with_already_loads_no_merge_tool():
    text = "echo already done"
    gm = _load_guard_merge()
    if "ready" not in text.lower() or gm.ready_page_calls("Bash", {}, text) != []:
        return False, "scope: want a text that holds `ready` and no ready mark, the parser read %r" % (
            gm.ready_page_calls("Bash", {}, text),)
    world = _RbWorld(_rb_fast).judge(text, {RB_STOOD}, page=False)
    if world.loads:
        return False, "ready_mark_hit loaded the merge tool %d time(s) for a text that marks nothing ready" % world.loads
    if world.mark is not None:
        return False, "a text that marks nothing ready was refused: %r" % (world.mark,)
    return True, "no merge tool load, and the call passed"


# The control of 3: a real `gh pr ready` does load it, so the count above can read a load.
def rb_case_ready_mark_loads_the_merge_tool():
    world = _RbWorld(_rb_fast).judge("gh pr ready 12", {RB_STOOD}, page=False)
    if world.loads != 1:
        return False, "a gh pr ready loaded the merge tool %d time(s), want 1" % world.loads
    return True, "a gh pr ready loaded the merge tool once"


# 4. A bare `gh pr ready` (the current branch, no selector) with no ready pass is refused, with no head read to name.
def rb_case_bare_ready_with_no_pass_is_refused():
    world = _RbWorld(_rb_fast).judge("gh pr ready", set(), page=False)
    if world.loads != 1:
        return False, "scope: a bare gh pr ready should load the merge tool once, it loaded it %d time(s)" % world.loads
    if world.mark is None:
        return False, "a bare gh pr ready with no ready pass was allowed"
    reason, matched = world.mark
    if "merge <pr> --ready" not in reason or "ready-mcp-mark-guard" not in reason:
        return False, "the refusal names neither the rule nor the ready run: %r" % (reason[:120],)
    if world.head_grants:
        return False, "a head read ran with no pass to compare: %r" % (world.head_grants,)
    return True, "refused as %r" % (matched,)


# 2c. Two pull requests of one repo, each with its own head. The page read of PR 12 hands its head over for PR 12 only. A ready
# mark on PR 13 has no head handed over for it, so PR 12's pass does not stand for PR 13: the mark is refused.
# Rests on ruling 34d, one head read shared by both rules (owner, 20:56 CST Dec 2 2026): the mark judges the head its own page read handed over.
def rb_case_mark_on_another_pr_is_refused_on_the_page_pr_pass():
    world = _RbWorld(_rb_fast, heads=RB_PAIR_HEADS).judge("gh pr ready 12", {RB_PAIR_HEADS[12]}, mark_command="gh pr ready 13")
    if world.page is not None or world.head_numbers != [12]:
        return False, "scope: want the page read of PR 12 to pass and be the only head read, got page %r and head reads of %r" % (
            world.page, world.head_numbers)
    if world.mark is None:
        return False, "a ready mark on PR 13 was allowed on the pass for PR 12's head, which only PR 12's page read handed over"
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason:
        return False, "the mark was refused, but the refusal does not name rule ready-mcp-mark-guard: %r" % (reason[:120],)
    if matched != "ready mark with no ready pass #13":
        return False, "the mark on PR 13 was refused as %r, want no head handed over for #13" % (matched,)
    return True, "the mark on PR 13 refused as %r: PR 12's page read handed over PR 12's head only" % (matched,)


# The control of 2c: a ready mark on PR 12, judged after PR 12's own page read, is allowed on a pass for PR 12's head. The refusal
# of 2c comes from PR 13 having no head handed over, not from the fake giving every pull request one head.
def rb_case_mark_on_the_page_pr_uses_its_own_head():
    world = _RbWorld(_rb_fast, heads=RB_PAIR_HEADS).judge("gh pr ready 12", {RB_PAIR_HEADS[12]})
    if world.page is not None or world.head_numbers != [12]:
        return False, "scope: want the page read of PR 12 to pass and be the only head read, got page %r and head reads of %r" % (
            world.page, world.head_numbers)
    if world.mark is not None:
        return False, "a ready mark on PR 12 was refused on the pass for its own head: %r" % (world.mark,)
    return True, "the mark on PR 12 was allowed on the pass for PR 12's own head"


RB_CHECKS = tuple((RB_PREFIX + label, check) for label, check in (
    ("page read that spends its whole deadline is the only head read, within the budget",
     rb_case_page_read_is_the_only_head_read),
    ("a quick page read hands its head to the mark, and a head no pass stood for is refused (control)",
     rb_case_quick_page_read_hands_its_head_to_the_mark),
    ("a page read with the call's budget spent reads unknown and refuses",
     rb_case_page_read_with_budget_spent_refuses_unknown),
    ("a page read with budget left runs (control)", rb_case_page_read_with_budget_left_runs),
    ("a mark after a page read that spent the call's budget refuses a pass for another head",
     rb_case_mark_after_spent_budget_refuses_a_pass_for_another_head),
    ("a mark after a page read that spent the call's budget allows a pass on the page read's head (control)",
     rb_case_mark_after_spent_budget_allows_a_pass_on_the_page_head),
    ("a mark after a quick page read reads no head of its own",
     rb_case_mark_after_quick_page_read_reads_no_head),
    ("a skip page read, for a pull request off the default base, hands its head to the mark (control)",
     rb_case_skip_page_read_hands_its_head_to_the_mark),
    ("a mark with no page read in its call is refused, though a pass names the head",
     rb_case_mark_with_no_page_read_is_refused),
    ("a shell text holding already, and no gh pr ready, loads no merge tool",
     rb_case_text_with_already_loads_no_merge_tool),
    ("a gh pr ready loads the merge tool (control)", rb_case_ready_mark_loads_the_merge_tool),
    ("a bare gh pr ready with no ready pass is refused", rb_case_bare_ready_with_no_pass_is_refused),
    ("a ready mark on PR 13 after PR 12's page read is refused, though PR 12's head has a pass",
     rb_case_mark_on_another_pr_is_refused_on_the_page_pr_pass),
    ("a ready mark on PR 12 after its own page read is allowed on a pass for its head (control)",
     rb_case_mark_on_the_page_pr_uses_its_own_head)))
# Late sections join LOG_CHECKS directly: LOG_CHECKS_EXTRA joined in section 40805, and a later append is in no run.
for _label, _check in RB_CHECKS:
    LOG_FAMILY[_label] = FAMILY
    FIXTURELESS_CHECKS.add(_check)  # a fake merge tool and a fake clock: no fixture folder is read
LOG_CHECKS = LOG_CHECKS + RB_CHECKS

# 4, at the hook: the same bare mark through judge_shell. A bare mark resolves through the working directory's branch, so it runs in
# the clone that sits on feat-dev-behind, whose fake gh holds that branch's pull request (the page read then passes: its base is not
# the default branch). The deny must name rule ready-mcp-mark-guard, and the refusal names the ready run and never the mark.
sh("ready-shell-mark: a bare gh pr ready with no ready pass is refused", "gh pr ready", "deny", rule=RPM_RULE,
   cwd=RPR_DEV_BEHIND_CLONE, env_path=_rpr_env(GHREADY_DEV_BEHIND), config=MERGECFG, transcript=RPM_NO_PASS,
   carries=("merge <pr> --ready",), lacks=RPM_TARGET_LACKS)
# The control: the same bare mark after a pass for this head is allowed, so the deny above splits on the transcript alone and the
# bare mark resolved to the clone's pull request.
sh("ready-shell-mark: a bare gh pr ready after a dry-merge pass for this head is allowed", "gh pr ready", "allow",
   cwd=RPR_DEV_BEHIND_CLONE, env_path=_rpr_env(GHREADY_DEV_BEHIND), config=MERGECFG, transcript=RPM_DRY_PASS)


# 6. The agent scan counts a ready pass of an agent this session spawned while the call's budget is left at the scan. An agent holds
# the only pass on the current head. The records-page read spends RB_A6_PAGE_SPEND s of the call's RB_BUDGET s, which leaves
# RB_BUDGET - RB_A6_PAGE_SPEND s at the scan. The head that page read handed over is the current head, so the agent's pass counts
# for it and the mark is allowed.
RB_A6_PARENT = os.path.join(RPM, "budget-stop-parent.jsonl")  # this session spawned RB_A6_AGENT, and its ready run passed on RB_STOOD
RB_A6_AGENT = "a1f0e9d8c7b6a507"                              # the agent whose file holds the ready pass on RB_HEAD
RB_A6_PAGE_SPEND = 35.0                                       # seconds the records-page read of the call spends, its head read included
RB_A6_SCOPE_SPEND = 25.0                                      # the same, for the scope of the control below: budget left at the scan
RB_A6_LABEL = ("ready-mcp-mark: a ready pass of an agent this session spawned counts while the call's budget is left at its scan, "
               "on the head the page read handed over")
RB_A6_CONTROL_LABEL = ("ready-mcp-mark: the agent scan opens no agent file once the call's budget is spent (control)")


def _rb_a6_build():
    os.makedirs(RPM, exist_ok=True)
    spawn = _rpm_agent_spawn("rb-a6-spawn", RB_A6_AGENT, "ready checks, the only pass on the current head")
    parent_rows = spawn + _rpm_ready_run("rb-a6-parent-ready", _rpm_pass(RB_STOOD), RPM_DRAFT_LINE)
    with open(RB_A6_PARENT, "w", encoding="utf-8") as handle:
        handle.write("\n".join(parent_rows) + "\n")
    agent_rows = _rpm_ready_run("rb-a6-agent-ready", _rpm_pass(RB_HEAD), RPM_DRAFT_LINE)
    path = own_session.agent_transcript_path(RB_A6_PARENT, RB_A6_AGENT)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(agent_rows) + "\n")


lazy_fixture([RB_A6_PARENT], _rb_a6_build)


def _rb_a6_files():
    """Materialize the parent transcript and the agent's file beside it, and check they hold what the A6 cases need. -> "" or the scope reason."""
    materialize(RB_A6_PARENT)
    agent_file = own_session.agent_transcript_path(RB_A6_PARENT, RB_A6_AGENT)
    if not os.path.isfile(RB_A6_PARENT) or not os.path.isfile(agent_file):
        return "scope: the parent transcript or the agent's file was not built"
    with open(RB_A6_PARENT, encoding="utf-8") as handle:
        parent_text = handle.read()
    with open(agent_file, encoding="utf-8") as handle:
        agent_text = handle.read()
    if RB_A6_AGENT not in parent_text or _rpm_pass(RB_STOOD) not in parent_text or _rpm_pass(RB_HEAD) in parent_text:
        return "scope: the parent does not spawn the agent and hold the pass on the older head alone"
    if _rpm_pass(RB_HEAD) not in agent_text:
        return "scope: the agent's file does not hold the pass on the current head"
    return ""


def _rb_a6_scan(page_spend):
    """One judge of the parent transcript, with a records-page read that spends page_spend s. -> (the agents the scan opened, the world).
    An agent is opened through own_session.agent_transcript_path, the one place the scan names an agent's file."""
    opened = []
    real_path = own_session.agent_transcript_path

    def counting_path(transcript, agent):
        opened.append(agent)
        return real_path(transcript, agent)

    with mock.patch.object(own_session, "agent_transcript_path", counting_path):
        world = _RbWorld(lambda granted: page_spend).judge("gh pr ready 12", None, transcript=RB_A6_PARENT)
    return opened, world


# Rests on ruling 61a, the agent scan stops at the budget's end (owner, 20:56 CST Dec 2 2026). The scan here runs with budget left,
# so the agent's pass on the handed-over head counts.
def rb_case_agent_pass_counts_while_budget_is_left():
    reason = _rb_a6_files()
    if reason:
        return False, reason
    world = _RbWorld(lambda granted: RB_A6_PAGE_SPEND).judge("gh pr ready 12", None, transcript=RB_A6_PARENT)
    if world.page is not None or len(world.page_grants) != 1:
        return False, "scope: the records-page read should pass and run once, got %r with grants %r" % (world.page, world.page_grants)
    if world.mark is not None:
        return False, ("the mark was refused: the agent's pass on the head the page read handed over was not counted with %s s left at the scan: %r"
                       % (RB_BUDGET - RB_A6_PAGE_SPEND, world.mark[0][:120]))
    return True, "the agent's pass on the page read's head counted with %s s left at the scan" % (RB_BUDGET - RB_A6_PAGE_SPEND)


# The control of 6: the scan opens the agent while budget is left at it, and opens no agent once the call's whole budget is spent.
# The stop at the budget's end keeps the scan inside the call's budget, so a scan that ran past it would read agent files after the
# hook's kill is near.
def rb_case_agent_scan_opens_no_agent_once_budget_is_spent():
    reason = _rb_a6_files()
    if reason:
        return False, reason
    opened, _ = _rb_a6_scan(RB_A6_SCOPE_SPEND)
    if opened != [RB_A6_AGENT]:
        return False, "scope: with %s s left at the scan, the scan opened %r, want the agent" % (RB_BUDGET - RB_A6_SCOPE_SPEND, opened)
    opened, world = _rb_a6_scan(RB_BUDGET)
    if world.page is not None or world.clock < RB_BUDGET:
        return False, "scope: want the records-page read to pass and spend the whole %d s budget, got %r at clock %s" % (
            RB_BUDGET, world.page, world.clock)
    if opened:
        return False, "the scan opened agent %r with the call's budget spent" % (opened,)
    return True, "the scan opened the agent with %s s left, and no agent with the budget spent" % (RB_BUDGET - RB_A6_SCOPE_SPEND)


LOG_FAMILY[RB_A6_LABEL] = FAMILY
LOG_FAMILY[RB_A6_CONTROL_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((RB_A6_LABEL, rb_case_agent_pass_counts_while_budget_is_left),
                           (RB_A6_CONTROL_LABEL, rb_case_agent_scan_opens_no_agent_once_budget_is_spent))
