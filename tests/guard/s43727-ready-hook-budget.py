# section 43727
FAMILY = "ready-mcp-mark-guard"
#
# One call's ready reads share one budget. A hook that runs past its command-hook-timeout lets the call through, so the reads of one
# `gh pr ready` (the transcript read and the agent scan of rule ready-mcp-mark-guard, and its head read) must end inside the
# budget: limits row command-hook-timeout less limits row ready-hook-cleanup, read through limits.limit.
# A call with a readable transcript is judged by the mark rule alone: it reads the pull request's head once, after the agent scan.
# The scan stops once the budget left is at or below the reserve, so the head read keeps its share: limits row ready-mark-head-read,
# read through limits.limit, plus what the start rule asks for before each read (ready_start_needs). A head read that raises, or
# finds less left than one full hang stop, refuses as unknown.
#
# WHY IN PROCESS. The verdict depends on elapsed time, so a synthetic clock stands in for time.monotonic and nothing sleeps.
# Each check loads guard_merge fresh (_load_guard_merge, section 22192, the guard under test), because the budget's clock is
# per process: one fresh load is one hook process. The merge tool, the pass shas and the clock are fakes, patched on that load;
# the guard code between them is real. A transcript case runs the real scan of its file and of the agent files beside it. Names the
# code may rename (READY_HOOK_BUDGET, ready_budget_left, the reserve's own name) are never read here: the claim is the budget the two rows give,
# and the reserve is read from its limits row, so a case that fails fails on an assert, not on a missing name.
#
# SCOPE FIRST. Each case asserts that the reads it measures ran before it asserts what they cost, because a budget that no
# read spent is a budget no read exceeded.
#
# GRANTS. 61a "approved" (owner, 20:56 CST Dec 2 2026) covers a scan stop at the budget's end. Ruling 63b ("approved",
# 09:47 CST Dec 3 2026): the head read comes once, after the agent scan. Ruling 65a ("ya", 11:17 CST Dec 3 2026), which replaces
# 61a's stop: the scan stops at the reserve, which holds one measured head read stored as a limits row. A failed read refuses:
# decision guard-hooks-fail-closed. One head read per call is the planner's and refuter's reading, "owner to confirm".
# 59a "approved" (owner, 20:56 CST Dec 2 2026, relayed) sets the budget: command-hook-timeout less ready-hook-cleanup.
# Nothing is held back from it (owner, 03:38 CST Dec 23 2026: no new fixed number; the time left is tested before a read starts).

import subprocess as _rb_subprocess
import types as _rb_types
import cost_probe as _rb_probe  # one hang stop, what each read asks for (testing/cost_probe.py)
import limits as _rb_limits  # the one home of the fixed limits; the budget's rows are read through limit(), never pinned here

RB_PREFIX = "ready-budget: "


def _rb_kill_less_cleanup():
    """The call's budget: limits row command-hook-timeout less limits row ready-hook-cleanup (ruling 59a)."""
    return float(_rb_limits.limit("command-hook-timeout")) - float(_rb_limits.limit("ready-hook-cleanup"))


RB_BUDGET = _rb_kill_less_cleanup()  # seconds: the total the reads of one call may take, read from the two rows


def _rb_grant_is(grants, want):
    """True when `grants` is exactly one grant, and it is `want` seconds to a float tolerance."""
    return len(grants) == 1 and abs(grants[0] - want) < 1e-6
RB_WHERE = "/work/repo"
RB_STOOD = "aaaaaaa"  # a sha that a ready pass stood for
RB_OLD = "a" * 40     # the head a pass stood for in the transcripts below: the head before it moves during the scan
RB_HEAD = "b" * 40    # the head a fake pull request has when nothing names it: no stood sha is a prefix of it, so a head that is judged refuses
RB_PAIR_HEADS = {12: "c" * 40, 13: "d" * 40}  # two pull requests of one repo, each with its own head, for _RbWorld(heads=...)


class _RbWorld:
    """The ready reads of one hook process against a synthetic clock. Every head read goes to `events` as "pr", in order, with
    the scan's agent opens as "agent". A head read returns its pull request's head, or raises head_error when one is set."""

    def __init__(self, heads=None, head_error=None):
        self.clock = 0.0
        self.events = []              # "pr" and "agent", in the order they happened
        self.head_grants = []         # the deadline of each head read, in order
        self.head_numbers = []        # the pull request number of each head read, in order
        self.opened = []              # the agent of each agent file the scan opened, in order
        self.heads = dict(heads or {})  # pull request number -> its head
        self.mark = None              # ready_mark_hit's answer, as (reason, matched) or None
        self._granted = None
        world = self

        @contextlib.contextmanager
        def shared_deadline(seconds):
            world._granted = seconds
            yield

        class Host:
            def __init__(self, repo=None, cwd=None):
                pass

            def pr_number(self, selector):
                return int(selector) if str(selector).isdigit() else 12

            def pr(self, number):
                world.events.append("pr")
                world.head_grants.append(world._granted)
                world.head_numbers.append(number)
                if head_error is not None:
                    raise head_error
                return {"head": world.heads.get(number, RB_HEAD)}

        self.tool = _rb_types.SimpleNamespace(shared_deadline=shared_deadline, Host=Host)
        self.time = _rb_types.SimpleNamespace(monotonic=lambda: world.clock)


class _RbRealPatterns:
    """The fake merge tool of one judge, with every name it lacks read from the real merge tool (its pass-line patterns)."""

    def __init__(self, fake, real):
        self._fake = fake
        self._real = real

    def __getattr__(self, name):
        return getattr(self._fake, name) if hasattr(self._fake, name) else getattr(self._real, name)


def _rb_hit(result):
    """The refusal in a mark-rule result: (reason, matched), or None. The mark rule may return its hit with the calls it could not judge,
    as (hit, unjudged); this reads the hit either way, and a pair of strings is the hit itself."""
    if isinstance(result, tuple) and len(result) == 2 and not isinstance(result[0], str):
        return result[0]
    return result


def _rb_reserve():
    """The head read's own time inside the scan's reserve: the value of limits row ready-mark-head-read. The reserve adds
    ready_start_needs to it. A row that cannot be read is the whole budget: the scan then opens no agent file."""
    import limits as _rb_limits
    try:
        return float(_rb_limits.limit("ready-mark-head-read"))
    except Exception:
        return float(RB_BUDGET)


def _rb_scan_path(world, flip, open_cost=0.0):
    """agent_transcript_path, counted: each call is one agent file the scan opens. A flip moves pull request 12's head to that sha
    while the scan reads agent files, so the head the scan saw and the head read after it can differ."""
    real_path = own_session.agent_transcript_path

    def counting_path(transcript, agent):
        world.events.append("agent")
        world.opened.append(agent)
        world.clock += open_cost
        if flip is not None:
            world.heads[12] = flip
        return real_path(transcript, agent)
    return counting_path


def _rb_failing_limit(error):
    """limits.limit with the two budget rows raising `error`; every other row reads as it does."""
    real = _rb_limits.limit

    def limit(limit_id, path=None):
        if limit_id in ("command-hook-timeout", "ready-hook-cleanup"):
            raise error
        return real(limit_id, path)
    return limit


def _rb_run(command, stood=None, transcript=None, spend=0.0, heads=None, flip=None, head_error=None, mark_command=None,
            hook_start=None, start_clock=0.0, limit_error=None, open_cost=0.0, behind_git=False, behind=None):
    """One judge of a call by the mark rule on a synthetic clock. With `stood` set, its pass shas are those shas; otherwise the
    real scan reads `transcript`. `spend` is the seconds the transcript read takes on the clock, spent before the scan starts, as
    the read of a slow transcript does. `flip` is the head pull request 12 moves to during the scan. hook_start: the guard's load
    start, set on guard_merge as HOOK_START; start_clock: the clock when the judge starts. limit_error: raised by the two budget rows.
    behind: the ref the merge tool reads as behind, in place of the git read of it.
    open_cost: the seconds each agent file open spends. behind_git: the fake tool sits in a checkout behind origin/stable, and each
    git command the behind read starts goes to world.git."""
    if transcript:
        materialize(transcript)  # a lazy fixture is written on first use: before the scan reads it
    world = _RbWorld(heads=heads, head_error=head_error)
    world.clock = start_clock
    world.git = []
    if behind_git:
        world.tool.__file__ = os.path.join(RB_WHERE, "merge", "merge.py")  # the behind read starts from the loaded tool's folder
    gm = _load_guard_merge()
    real_scan = gm._ready_pass_shas
    real_merge = gm.merge_module() if stood is None else None  # loaded before the patch below
    merge = world.tool if real_merge is None else _RbRealPatterns(world.tool, real_merge)

    def scan(*args, **kwargs):
        world.clock += spend
        if stood is not None:
            return set(stood)
        return real_scan(*args, **kwargs)

    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(gm, "merge_module", lambda: merge))
        stack.enter_context(mock.patch.object(gm, "uses_merge_tool", return_value=True))
        stack.enter_context(mock.patch.object(gm, "_ready_pass_shas", scan))
        stack.enter_context(mock.patch.object(gm, "time", world.time, create=True))
        stack.enter_context(mock.patch.object(own_session, "agent_transcript_path", _rb_scan_path(world, flip, open_cost)))
        if behind is not None:
            stack.enter_context(mock.patch.object(gm, "merge_tool_behind_followed_ref", lambda: behind))
        if hook_start is not None:
            stack.enter_context(mock.patch.object(gm, "HOOK_START", hook_start, create=True))
        if limit_error is not None:
            stack.enter_context(mock.patch.object(_rb_limits, "limit", _rb_failing_limit(limit_error)))
        if behind_git:
            import stale_install
            stack.enter_context(mock.patch.object(stale_install, "_read_hung", False))
            stack.enter_context(mock.patch.object(stale_install, "load_record", lambda: (None, "no install record")))
            stack.enter_context(mock.patch.object(stale_install._nowindow, "run", _rb_behind_git(world, stale_install._nowindow.run)))
        transcript_text = transcript if isinstance(transcript, str) and transcript else "a transcript"
        world.mark = _rb_hit(gm.ready_mark_hit("Bash", {}, transcript_text, RB_WHERE, mark_command or command))
    return world


def _rb_behind_git(world, real_run):
    """_nowindow.run for a checkout one commit behind origin/stable: HEAD names "e" * 40, every other ref "f" * 40, and the ancestry
    read says yes. Each git argv goes to world.git. A program that is not git runs as it did."""
    def run(args, **kwargs):
        if args[0] != "git":
            return real_run(args, **kwargs)
        world.git.append(list(args))
        sha = "e" * 40 if "HEAD^{commit}" in args else "f" * 40
        return _rb_subprocess.CompletedProcess(args, 0, stdout=sha + "\n", stderr="")
    return run


def _rb_behind_mark(**options):
    """(world, refusal) for one gh pr ready judged by the mark rule, on a checkout behind origin/stable."""
    world = _rb_run("gh pr ready 12", stood={RB_STOOD}, behind_git=True, **options)
    return world, world.mark[0] if world.mark else ""


RB_LOW_LEFT = 20.0  # seconds left: some budget, and less than one read under the hang stop needs


# A refused mark on a budget too short for one read starts no git read to name a stale merge tool: each such read may wait a whole
# silence window, past the hook's kill, which lets the mark through.
def rb_case_short_budget_starts_no_behind_read():
    needs = _rb_probe.hang_reserve()
    if needs <= RB_LOW_LEFT:
        return False, "scope: one read needs %s s, so %s s left is not short" % (needs, RB_LOW_LEFT)
    world, reason = _rb_behind_mark(hook_start=0.0, start_clock=RB_BUDGET - RB_LOW_LEFT)
    if world.git:
        return False, "the refusal started %d git reads with %s s left, under the %s s one read needs" % (
            len(world.git), RB_LOW_LEFT, needs)
    if "unknown" not in reason or "read budget of %g s ran out" % RB_BUDGET not in reason:
        return False, "the refusal with %s s left does not read unknown on the budget: %r" % (RB_LOW_LEFT, reason[:200])
    return True, "with %s s left the mark is refused unknown and no git read starts" % RB_LOW_LEFT


# The control: with the whole budget left, a read that fails still names the merge tool that is behind.
def rb_case_full_budget_names_the_behind_tool():
    world, reason = _rb_behind_mark(head_error=RuntimeError("the read failed"))
    if not world.git or "behind origin/stable" not in reason:
        return False, "the refusal with the budget left does not name the tool behind origin/stable: %d git reads, %r" % (
            len(world.git), reason[:200])
    return True, "with the budget left the refusal names the tool behind origin/stable"


RB_SCAN_STEP = 0.5  # seconds each agent file open spends below: more agents than the budget holds, so the scan itself stops
RB_MANY_AGENTS = int(RB_BUDGET / RB_SCAN_STEP) + 20
RB_MANY_PARENT = os.path.join(RPM, "budget-many-agents-parent.jsonl")


def _rb_many_build():
    os.makedirs(RPM, exist_ok=True)
    rows = _rpm_ready_run("rb-many-ready", _rpm_pass(RB_OLD), RPM_DRAFT_LINE)
    for n in range(RB_MANY_AGENTS):
        rows += _rpm_agent_spawn("rb-many-%d" % n, "%016x" % (n + 1), "ready checks")
    with open(RB_MANY_PARENT, "w", encoding="utf-8") as handle:
        handle.write("\n".join(rows) + "\n")


lazy_fixture([RB_MANY_PARENT], _rb_many_build)


# The scan's reserve leaves the head read enough to start: a scan that uses its whole share must not end every mark in a refusal.
def rb_case_head_read_starts_after_a_scan_that_stops_at_its_reserve():
    materialize(RB_MANY_PARENT)
    world = _rb_run("gh pr ready 12", transcript=RB_MANY_PARENT, heads={12: RB_OLD}, open_cost=RB_SCAN_STEP)
    if not 0 < len(world.opened) < RB_MANY_AGENTS:
        return False, "scope: the scan opened %d of %d agents, so it did not stop at its reserve" % (len(world.opened), RB_MANY_AGENTS)
    if "pr" not in world.events:
        return False, "the head read did not start after the scan stopped with %s s left: %r" % (
            RB_BUDGET - world.clock, world.mark and world.mark[0][:200])
    if world.mark is not None:
        return False, "the pass on the head was refused after the scan stopped: %r" % (world.mark[0][:200],)
    return True, "the head read started with %s s left after the scan stopped" % (RB_BUDGET - world.clock)


# 1e. A ready mark judged on a readable transcript reads its head once, after the agent scan, and a pass on that head is allowed.
# The head read is ruling 63b ("approved", 09:47 CST Dec 3 2026).
def rb_case_mark_reads_its_own_head_and_allows_a_pass_on_it():
    world = _rb_run("gh pr ready 12", stood={RB_HEAD})
    if world.head_numbers != [12]:
        return False, "the mark made head reads %r, want one read of #12" % (world.head_numbers,)
    if world.mark is not None:
        return False, "a pass for the head the mark read was refused: %r" % (world.mark,)
    return True, "the mark read #12's head once, and the pass on that head was allowed"


# The control of 1e: a readable transcript with no pass for the head the mark reads refuses it, and names that head. So the refusal
# that case 1e's allow rests on comes from the head the mark read, not from a mark that refuses every head.
def rb_case_mark_refuses_a_head_no_pass_stood_for_and_names_it():
    world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, heads={12: RB_HEAD})
    if world.head_numbers != [12]:
        return False, "scope: the mark made head reads %r, want one read of #12" % (world.head_numbers,)
    if world.mark is None:
        return False, "a head no pass stood for was allowed"
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason or matched != "ready mark with no ready pass #12":
        return False, "refused as %r, want the no-pass refusal of #12 from ready-mcp-mark-guard" % (matched,)
    if RB_HEAD[:9] not in reason:
        return False, "the refusal names no head read by the mark: want %s in the reason" % RB_HEAD[:9]
    return True, "refused #12 and named its head %s" % RB_HEAD[:9]


# 2b. The transcript read spends the call's whole budget, and the pass is for the head. The head read has no time, so the mark
# refuses as unknown: a pass is not allowed on a head that was not read. A failed read refuses (decision guard-hooks-fail-closed).
def rb_case_mark_with_budget_spent_refuses_unknown_not_a_pass():
    world = _rb_run("gh pr ready 12", stood={RB_HEAD}, spend=RB_BUDGET)
    if world.clock < RB_BUDGET:
        return False, "scope: the transcript read should spend the whole %d s budget, the clock is at %s" % (RB_BUDGET, world.clock)
    if world.mark is None:
        return False, "a pass was allowed with the call's budget spent and the head unread"
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason:
        return False, "the mark was refused, but the refusal does not name rule ready-mcp-mark-guard: %r" % (reason[:120],)
    if "unknown" not in matched:
        return False, "the mark refused as %r, want an unknown read: the head was not read" % (matched,)
    return True, "refused as %r: the budget was spent before the head read" % (matched,)


# The control of 2b: with budget left, the same pass on the same head is allowed, so the refusal of 2b comes from the budget.
def rb_case_mark_with_budget_left_allows_the_pass_on_the_head():
    world = _rb_run("gh pr ready 12", stood={RB_HEAD})
    if world.clock != 0:
        return False, "scope: no transcript read should spend time here, the clock is at %s" % (world.clock,)
    if world.mark is not None:
        return False, "a pass for the head was refused with budget left: %r" % (world.mark,)
    return True, "the pass for the head was allowed with the whole budget left"


# 2c. Two pull requests of one repo, each with its own head. A ready mark on PR 13 reads PR 13's head, and PR 12's pass does not
# stand for it, so the mark is refused for #13. Rests on ruling 63b ("approved", 09:47 CST Dec 3 2026): the mark reads the head of the pull request it marks.
def rb_case_mark_on_another_pr_is_refused_on_its_own_head():
    world = _rb_run("gh pr ready 12", stood={RB_PAIR_HEADS[12]}, heads=RB_PAIR_HEADS, mark_command="gh pr ready 13")
    if world.head_numbers != [13]:
        return False, "scope: want one head read, of #13, got head reads of %r" % (world.head_numbers,)
    if world.mark is None:
        return False, "a ready mark on PR 13 was allowed on the pass for PR 12's head"
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason:
        return False, "the mark was refused, but the refusal does not name rule ready-mcp-mark-guard: %r" % (reason[:120],)
    if matched != "ready mark with no ready pass #13":
        return False, "the mark on PR 13 was refused as %r, want no pass for #13" % (matched,)
    if RB_PAIR_HEADS[13][:9] not in reason:
        return False, "the refusal names no head of #13: want %s in the reason" % RB_PAIR_HEADS[13][:9]
    return True, "the mark on PR 13 refused as %r and named its own head" % (matched,)


# The control of 2c: a ready mark on PR 12, with a pass for PR 12's head, is allowed.
def rb_case_mark_on_the_pr_uses_its_own_head():
    world = _rb_run("gh pr ready 12", stood={RB_PAIR_HEADS[12]}, heads=RB_PAIR_HEADS)
    if world.head_numbers != [12]:
        return False, "scope: want one head read, of #12, got head reads of %r" % (world.head_numbers,)
    if world.mark is not None:
        return False, "a ready mark on PR 12 was refused on the pass for its own head: %r" % (world.mark,)
    return True, "the mark on PR 12 was allowed on the pass for PR 12's own head"


# 3. A shell text that holds "already", and no `gh pr ready`, loads no merge tool: it is only parsed.
def rb_case_text_with_already_loads_no_merge_tool():
    text = "echo already done"
    gm = _load_guard_merge()
    if "ready" not in text.lower() or gm.ready_page_calls("Bash", {}, text) != []:
        return False, "scope: want a text that holds `ready` and no ready mark, the parser read %r" % (
            gm.ready_page_calls("Bash", {}, text),)
    world = _rb_run(text, stood={RB_STOOD})
    if world.head_numbers:
        return False, "a text that marks nothing ready read a head: %r" % (world.head_numbers,)
    if world.mark is not None:
        return False, "a text that marks nothing ready was refused: %r" % (world.mark,)
    return True, "no head read, and the call passed"


# The control of 3: a real `gh pr ready` does read the head, so the count above can read a read.
def rb_case_ready_mark_reads_the_head():
    world = _rb_run("gh pr ready 12", stood={RB_STOOD})
    if world.head_numbers != [12]:
        return False, "a gh pr ready made head reads %r, want one of #12" % (world.head_numbers,)
    return True, "a gh pr ready read #12's head once"


# 4. A bare `gh pr ready` (the current branch, no selector) with no ready pass is refused, with no head read to name.
def rb_case_bare_ready_with_no_pass_is_refused():
    world = _rb_run("gh pr ready", stood=set())
    if world.mark is None:
        return False, "a bare gh pr ready with no ready pass was allowed"
    reason, matched = world.mark
    if "merge <pr> --ready" not in reason or "ready-mcp-mark-guard" not in reason:
        return False, "the refusal names neither the rule nor the ready run: %r" % (reason[:120],)
    if world.head_grants:
        return False, "a head read ran with no pass to compare: %r" % (world.head_grants,)
    return True, "refused as %r" % (matched,)


# The mark's head read raises: the call is refused as unknown by ready-mcp-mark-guard, and the pass for the old head does not allow it.
# A failed head read refuses (decision guard-hooks-fail-closed).
def rb_case_head_read_that_raises_refuses_unknown():
    world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, heads={12: RB_OLD}, head_error=RuntimeError("the head read failed"))
    if world.head_numbers != [12]:
        return False, "scope: the mark made head reads %r, want one read of #12" % (world.head_numbers,)
    if world.mark is None:
        return False, "a call whose head read raised was allowed"
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason:
        return False, "the refusal does not name rule ready-mcp-mark-guard: %r" % (reason[:120],)
    if "guard-hooks-fail-closed" not in reason or "unknown" not in matched:
        return False, "refused as %r, want an unknown read that cites guard-hooks-fail-closed" % (matched,)
    return True, "refused as %r, citing guard-hooks-fail-closed" % (matched,)


# The mark has under 1 s of the call's budget left at its head read: the call is refused as unknown, and the head is not read.
# A read that cannot finish refuses as a failed read does (decision guard-hooks-fail-closed). The 1 s floor is cited to no ruling.
def rb_case_head_read_with_under_a_second_left_refuses_unknown():
    world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, heads={12: RB_OLD}, spend=RB_BUDGET - 0.5)
    if world.clock < RB_BUDGET - 0.5:
        return False, "scope: the transcript read should spend %s s, the clock is at %s" % (RB_BUDGET - 0.5, world.clock)
    if world.mark is None:
        return False, "a call with under 1 s of budget left was allowed"
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason or "unknown" not in matched:
        return False, "refused as %r, want an unknown read from ready-mcp-mark-guard" % (matched,)
    # With more than 1 s left but less than one full hang stop takes, no read starts either (start rule).
    needs = _rb_probe.hang_reserve()
    if needs <= 2:
        return False, "scope: one hang stop takes %s s, so no leftover sits between 1 s and it" % needs
    short = RB_BUDGET - (needs - 1)
    world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, heads={12: RB_OLD}, spend=short)
    if world.head_grants or world.mark is None:
        return False, "the mark read the head with less than one hang stop left: grants %r, mark %r" % (
            world.head_grants, world.mark)
    return True, "refused with no head read, under 1 s left and under one hang stop left"


# 6. The agent scan stops at the reserve: with the budget left at the reserve, the scan opens no agent file. The reserve is read from its
# row, so a missing row stops the scan at once (the whole budget is the reserve). Rests on ruling 65a ("ya", 11:17 CST Dec 3 2026): the scan
# stops at the reserve. 61a (owner, 20:56 CST Dec 2 2026) covers only a stop at the budget's end.
def rb_case_scan_opens_no_agent_at_the_reserve():
    reason = _rb_r1_files()
    if reason:
        return False, reason
    reserve = _rb_reserve()
    spend = RB_BUDGET - reserve
    world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, spend=spend, heads={12: RB_OLD})
    if world.clock < spend:
        return False, "scope: the transcript read should spend %s s, the clock is at %s" % (spend, world.clock)
    if world.opened:
        return False, "the scan opened %r with the budget left at the reserve (%s s)" % (world.opened, reserve)
    return True, "the scan opened no agent with the budget left at the reserve (%s s)" % reserve


# 8. A slow transcript read counts against the budget: a read that spends the whole budget leaves the scan no agent file. The budget
# clock starts before the transcript read, so the read's time is in the budget the scan sees. Rests on 61a (owner, 20:56 CST Dec 2 2026),
# the stop at the budget's end.
def rb_case_slow_transcript_read_leaves_the_scan_no_agent():
    reason = _rb_r1_files()
    if reason:
        return False, reason
    world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, spend=RB_BUDGET, heads={12: RB_OLD})
    if world.clock < RB_BUDGET:
        return False, "scope: the transcript read should spend the whole %d s budget, the clock is at %s" % (RB_BUDGET, world.clock)
    if world.opened:
        return False, "the scan opened %r after the transcript read spent the call's whole budget" % (world.opened,)
    return True, "the scan opened no agent after a transcript read that spent the whole budget"


# 5. A head read whose call marks a pull request that is not in the transcript's pass: the scan and the head read run in that order,
# with one head read after the agent file opens. Rests on ruling 63b ("approved", 09:47 CST Dec 3 2026): one head read after the agent scan.
def rb_case_head_read_comes_once_after_the_scan():
    reason = _rb_r1_files()
    if reason:
        return False, reason
    world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, heads={12: RB_OLD}, flip=RB_HEAD)
    if world.opened != [RB_R1_AGENT]:
        return False, "scope: the scan opened %r, want the spawned agent %s" % (world.opened, RB_R1_AGENT)
    if world.events.count("pr") != 1:
        return False, "want exactly one head read, got %d (events %r)" % (world.events.count("pr"), world.events)
    last_open = max(index for index, event in enumerate(world.events) if event == "agent")
    if world.events.index("pr") < last_open:
        return False, "the head read came before the last agent file open: events %r" % (world.events,)
    return True, "one head read, after the agent file opened (events %r)" % (world.events,)


# 1. R1. The head moves while the scan reads an agent file, and the pass is on the old head. The mark judges the head it reads after the
# scan, so the pass does not stand for it and the refusal names the new head. Rests on ruling 63b ("approved", 09:47 CST Dec 3 2026).
def rb_case_head_moved_during_scan_is_judged_after_it():
    reason = _rb_r1_files()
    if reason:
        return False, reason
    world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, heads={12: RB_OLD}, flip=RB_HEAD)
    if world.opened != [RB_R1_AGENT]:
        return False, "scope: the scan opened %r, want the spawned agent %s" % (world.opened, RB_R1_AGENT)
    if world.mark is None:
        return False, "the pass on the old head was allowed after the head moved to %s during the scan" % RB_HEAD[:9]
    reason, matched = world.mark
    if "ready-mcp-mark-guard" not in reason:
        return False, "the refusal does not name rule ready-mcp-mark-guard: %r" % (reason[:120],)
    if RB_HEAD[:9] not in reason:
        return False, "the refusal names no head read after the scan: want %s in the reason, got %r" % (RB_HEAD[:9], reason[:160])
    return True, "refused as %r, naming the head read after the scan (%s)" % (matched, RB_HEAD[:9])


# 7. R7, a mutant-kill case. `gh pr ready 12 && gh pr ready 13` with a pass on 13's head only: #12 is refused, in both selector orders.
# Each selector reads its own head, so a read of one head for every selector, or a read hoisted out of the loop, fails here.
def rb_case_selector_pass_is_judged_per_pull_request():
    for command in ("gh pr ready 12 && gh pr ready 13", "gh pr ready 13 && gh pr ready 12"):
        world = _rb_run(command, stood={RB_PAIR_HEADS[13]}, heads=RB_PAIR_HEADS)
        if 12 not in world.head_numbers:
            return False, "scope: %r read no head of #12, reads %r" % (command, world.head_numbers)
        if world.mark is None:
            return False, "%r was allowed: #12 has no pass on its own head" % (command,)
        reason, matched = world.mark
        if matched != "ready mark with no ready pass #12" or RB_PAIR_HEADS[12][:9] not in reason:
            return False, "%r refused as %r, want the refusal of #12 naming its head %s" % (command, matched, RB_PAIR_HEADS[12][:9])
    return True, "both selector orders refuse #12 on its own head"


# A6. The agent scan counts a ready pass of an agent this session spawned while the budget is left at the scan. The transcript read
# spends RB_A6_SPEND s, which leaves RB_BUDGET - RB_A6_SPEND s at the scan, above the reserve. The agent holds the pass for the head
# the mark reads after the scan, so the pass counts and the mark is allowed. Rests on ruling 65a ("ya", 11:17 CST Dec 3 2026): the scan runs above
# the reserve. Its control rests on 61a (owner, 20:56 CST Dec 2 2026): the stop at the budget's end.
RB_A6_PARENT = os.path.join(RPM, "budget-stop-parent.jsonl")  # this session spawned RB_A6_AGENT, and its ready run passed on RB_STOOD
RB_A6_AGENT = "a1f0e9d8c7b6a507"                              # the agent whose file holds the ready pass on RB_HEAD
RB_A6_SPEND = 35.0                                            # seconds the transcript read of the call spends, before the scan
RB_A6_SCOPE_SPEND = 25.0                                      # the same, for the scope of the control below: budget left at the scan
RB_A6_LABEL = ("ready-mcp-mark: a ready pass of an agent this session spawned counts while the call's budget is left at its scan, "
               "for the head the mark reads after the scan")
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


def rb_case_agent_pass_counts_while_budget_is_left():
    reason = _rb_a6_files()
    if reason:
        return False, reason
    world = _rb_run("gh pr ready 12", transcript=RB_A6_PARENT, spend=RB_A6_SPEND, heads={12: RB_HEAD})
    if world.opened != [RB_A6_AGENT]:
        return False, "scope: with %s s left at the scan, the scan opened %r, want the agent" % (RB_BUDGET - RB_A6_SPEND, world.opened)
    if world.mark is not None:
        return False, ("the mark was refused: the agent's pass for the head the mark read was not counted with %s s left at the scan: %r"
                       % (RB_BUDGET - RB_A6_SPEND, world.mark[0][:120]))
    return True, "the agent's pass for the head the mark read counted with %s s left at the scan" % (RB_BUDGET - RB_A6_SPEND)


# The control of A6: the scan opens the agent while budget is left at it, and opens no agent once the call's whole budget is spent.
# The stop keeps the scan inside the call's budget, so a scan that ran past it would read agent files after the hook's kill is near.
def rb_case_agent_scan_opens_no_agent_once_budget_is_spent():
    reason = _rb_a6_files()
    if reason:
        return False, reason
    world = _rb_run("gh pr ready 12", transcript=RB_A6_PARENT, spend=RB_A6_SCOPE_SPEND, heads={12: RB_HEAD})
    if world.opened != [RB_A6_AGENT]:
        return False, "scope: with %s s left at the scan, the scan opened %r, want the agent" % (RB_BUDGET - RB_A6_SCOPE_SPEND, world.opened)
    spent = _rb_run("gh pr ready 12", transcript=RB_A6_PARENT, spend=RB_BUDGET, heads={12: RB_HEAD})
    if spent.clock < RB_BUDGET:
        return False, "scope: the transcript read should spend the whole %d s budget, the clock is at %s" % (RB_BUDGET, spent.clock)
    if spent.opened:
        return False, "the scan opened agent %r with the call's budget spent" % (spent.opened,)
    return True, "the scan opened the agent with %s s left, and no agent with the budget spent" % (RB_BUDGET - RB_A6_SCOPE_SPEND)


# R1, R2, R5 and R6 read the same parent transcript: this session spawned RB_R1_AGENT, and its ready run passed on RB_OLD.
RB_R1_AGENT = "c3d2e1f0a9b8c7d6"                                       # the agent the scan opens; its file is never read
RB_R1_PARENT = os.path.join(RPM, "budget-old-head-parent.jsonl")        # the parent: a spawn of RB_R1_AGENT, and a pass on RB_OLD


def _rb_r1_build():
    os.makedirs(RPM, exist_ok=True)
    rows = _rpm_agent_spawn("rb-r1-spawn", RB_R1_AGENT, "ready checks on the old head") + _rpm_ready_run(
        "rb-r1-parent-ready", _rpm_pass(RB_OLD), RPM_DRAFT_LINE)
    with open(RB_R1_PARENT, "w", encoding="utf-8") as handle:
        handle.write("\n".join(rows) + "\n")


lazy_fixture([RB_R1_PARENT], _rb_r1_build)


def _rb_r1_files():
    """Materialize the parent transcript and check it spawns the agent and holds the pass on the old head. -> "" or the scope reason."""
    materialize(RB_R1_PARENT)
    if not os.path.isfile(RB_R1_PARENT):
        return "scope: the parent transcript was not built"
    with open(RB_R1_PARENT, encoding="utf-8") as handle:
        text = handle.read()
    if RB_R1_AGENT not in text or _rpm_pass(RB_OLD) not in text:
        return "scope: the parent does not spawn the agent and hold the pass on the old head"
    return ""


def rb_case_unreadable_budget_still_names_the_behind_tool():
    """A budget that cannot be read spent nothing, so the refusal still asks whether the merge tool is behind. With less than one
    hang stop of a readable budget left, that read does not run."""
    world = _rb_run("gh pr ready 12", stood={RB_STOOD}, limit_error=ValueError("no row"), behind="origin/main")
    if world.mark is None:
        return False, "a ready mark with an unreadable budget was allowed"
    if "behind origin/main" not in world.mark[0]:
        return False, "the refusal with an unreadable budget names no behind cause: %r" % world.mark[0][:200]
    needs = _rb_probe.hang_reserve()
    world = _rb_run("gh pr ready 12", stood={RB_STOOD}, behind="origin/main", spend=RB_BUDGET - (needs - 1))
    if world.mark is None or "unknown" not in world.mark[1]:
        return False, "scope: the mark with less than one hang stop left was not refused unknown: %r" % (world.mark,)
    if "behind origin/main" in world.mark[0]:
        return False, "the behind read ran with less than one hang stop left: %r" % world.mark[0][:200]
    return True, "named behind with an unreadable budget, and not with too little left"


def rb_case_no_read_starts_inside_a_deadline_shorter_than_the_start_rule():
    """In the merge tool, a read asked to start with less than the needed seconds left raises before any process starts, and
    the guard names it the spent budget, never a hung read."""
    gm = _load_guard_merge()
    tool = gm.merge_module()
    if tool is None:
        return False, "scope: the guard loaded no merge tool"
    starts, error = [], None

    def run(args, **kwargs):
        starts.append(list(args))
        return _rb_subprocess.CompletedProcess(args, 0, "", "")
    with mock.patch.object(tool._nowindow, "run", run):
        with tool.shared_deadline(10), gm.start_rule(tool, 30):
            try:
                tool.sh(["git", "--version"])
            except _rb_subprocess.TimeoutExpired as raised:
                error = raised
        refused = len(starts)
        with tool.shared_deadline(10):
            tool.sh(["git", "--version"])
    if len(starts) - refused != 1:
        return False, "control: a read under no start rule started %d processes" % (len(starts) - refused)
    if refused or error is None:
        return False, "a read with 10 s left and 30 s needed started %d processes and raised %r" % (refused, error)
    cause = gm.read_cause(error)
    if isinstance(cause, gm.HungCause) or cause != gm.READY_BUDGET_OUT_CAUSE % gm.ready_hook_budget():
        return False, "a read that never started is named %r, want the spent budget" % cause
    return True, "no process started, and the cause is the spent budget"


RB_CHECKS = tuple((RB_PREFIX + label, check) for label, check in (
    ("an unreadable budget still names the merge tool that is behind",
     rb_case_unreadable_budget_still_names_the_behind_tool),
    ("no read starts inside a deadline shorter than the start rule asks",
     rb_case_no_read_starts_inside_a_deadline_shorter_than_the_start_rule),
    ("a mark on a readable transcript reads its own head once, and allows a pass on it", rb_case_mark_reads_its_own_head_and_allows_a_pass_on_it),
    ("a mark on a readable transcript refuses a head no pass stood for, and names it (control)",
     rb_case_mark_refuses_a_head_no_pass_stood_for_and_names_it),
    ("a mark after a transcript read that spent the call's budget refuses unknown, not a pass",
     rb_case_mark_with_budget_spent_refuses_unknown_not_a_pass),
    ("a pass for the head with budget left is allowed (control)", rb_case_mark_with_budget_left_allows_the_pass_on_the_head),
    ("a ready mark on PR 13 is refused on its own head, not PR 12's pass", rb_case_mark_on_another_pr_is_refused_on_its_own_head),
    ("a ready mark on PR 12 is allowed on a pass for its own head (control)", rb_case_mark_on_the_pr_uses_its_own_head),
    ("a shell text holding already, and no gh pr ready, reads no head", rb_case_text_with_already_loads_no_merge_tool),
    ("a gh pr ready reads its head once (control)", rb_case_ready_mark_reads_the_head),
    ("a bare gh pr ready with no ready pass is refused", rb_case_bare_ready_with_no_pass_is_refused),
    ("a head read that raises refuses the mark as unknown, citing guard-hooks-fail-closed",
     rb_case_head_read_that_raises_refuses_unknown),
    ("a head read with under 1 s of budget left refuses the mark as unknown",
     rb_case_head_read_with_under_a_second_left_refuses_unknown),
    ("the scan opens no agent file at the reserve", rb_case_scan_opens_no_agent_at_the_reserve),
    ("a slow transcript read that spends the whole budget leaves the scan no agent file",
     rb_case_slow_transcript_read_leaves_the_scan_no_agent),
    ("the mark makes one head read, after the agent file opens", rb_case_head_read_comes_once_after_the_scan),
    ("a head that moves during the scan is judged after it: the pass on the old head is refused",
     rb_case_head_moved_during_scan_is_judged_after_it),
    ("gh pr ready 12 && gh pr ready 13 refuses #12 in both orders, on its own head (mutant kill)",
     rb_case_selector_pass_is_judged_per_pull_request),
    ("a refusal with under one read of budget left starts no git read for a stale merge tool", rb_case_short_budget_starts_no_behind_read),
    ("a refusal with the budget left names the merge tool that is behind (control)", rb_case_full_budget_names_the_behind_tool),
    ("the head read starts after a scan that stops at its reserve", rb_case_head_read_starts_after_a_scan_that_stops_at_its_reserve),
))
RB_FIXTURELESS = (rb_case_unreadable_budget_still_names_the_behind_tool,
                  rb_case_no_read_starts_inside_a_deadline_shorter_than_the_start_rule,
                  rb_case_mark_reads_its_own_head_and_allows_a_pass_on_it, rb_case_mark_with_budget_spent_refuses_unknown_not_a_pass,
                  rb_case_mark_with_budget_left_allows_the_pass_on_the_head, rb_case_mark_on_another_pr_is_refused_on_its_own_head,
                  rb_case_mark_on_the_pr_uses_its_own_head, rb_case_text_with_already_loads_no_merge_tool,
                  rb_case_ready_mark_reads_the_head, rb_case_bare_ready_with_no_pass_is_refused,
                  rb_case_selector_pass_is_judged_per_pull_request, rb_case_short_budget_starts_no_behind_read,
                  rb_case_full_budget_names_the_behind_tool)
# Late sections join LOG_CHECKS directly: LOG_CHECKS_EXTRA joined in section 40805, and a later append is in no run.
for _label, _check in RB_CHECKS:
    LOG_FAMILY[_label] = FAMILY
    if _check in RB_FIXTURELESS:
        FIXTURELESS_CHECKS.add(_check)  # a fake merge tool and a fake clock: no fixture folder is read
LOG_CHECKS = LOG_CHECKS + RB_CHECKS

# 4, at the hook: the same bare mark through judge_shell. A bare mark resolves through the working directory's branch, so it runs in
# the clone that sits on feat-dev-behind, whose fake gh holds that branch's pull request. The deny must name rule ready-mcp-mark-guard, and the refusal names the ready run and never the mark.
sh("ready-shell-mark: a bare gh pr ready with no ready pass is refused", "gh pr ready", "deny", rule=RPM_RULE,
   cwd=RPR_DEV_BEHIND_CLONE, env_path=_rpr_env(GHREADY_DEV_BEHIND), config=MERGECFG, transcript=RPM_NO_PASS,
   carries=("merge <pr> --ready",), lacks=RPM_TARGET_LACKS)
# The control: the same bare mark after a pass for this head is allowed, so the deny above splits on the transcript alone and the
# bare mark resolved to the clone's pull request.
sh("ready-shell-mark: a bare gh pr ready after a dry-merge pass for this head is allowed", "gh pr ready", "allow",
   cwd=RPR_DEV_BEHIND_CLONE, env_path=_rpr_env(GHREADY_DEV_BEHIND), config=MERGECFG, transcript=RPM_DRY_PASS)


LOG_FAMILY[RB_A6_LABEL] = FAMILY
LOG_FAMILY[RB_A6_CONTROL_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((RB_A6_LABEL, rb_case_agent_pass_counts_while_budget_is_left),
                           (RB_A6_CONTROL_LABEL, rb_case_agent_scan_opens_no_agent_once_budget_is_spent))

# R3, at the hook. A ready mark on a readable transcript with a pass for the head is allowed by guard.py's judge_shell, which runs
# the guard's own call order that the in-process cases above cannot reach. The head read is ruling 63b ("approved", 09:47 CST Dec 3 2026).
RB_R3_LABEL = "ready-budget: hook: a ready mark on a readable transcript with a pass for the head is allowed"
# The variables decide drops from a case's environment (s27664 decide), so the in-process call sees what a hook run sees.
RB_HOOK_DROPS = ("CLAUDE_CODE_SESSION_ID", "CS_SESSION_ROLE", "CLAUDE_CODE_REMOTE_SESSION_ID", "CLAUDE_PROJECT_DIR",
                 "CLAUDE_SCRATCHPAD_BASE", "CLAUDE_CODE_REMOTE")


def _rb_hook_judge(command, transcript, mcp_input=None):
    """One call judged in process, on this file's fakes: a Bash call by guard.py's judge_shell, or with mcp_input the MCP update tool's
    call by its judge(). The fake merge tool is patched on the guard_merge instance that guard.py bound by name,
    and the clock is the synthetic one. The environment is the one decide gives a case: the config folder, the guard's root pid, and a
    PATH with only the fake gh and git. -> (the world, the printed refusal or None)."""
    import contextlib as _rb_contextlib
    import io as _rb_io
    materialize(RPR)  # the clone the call runs in, built on first use
    guard = _load_guard_module()
    gm = sys.modules["guard_merge"]  # the instance guard.py bound by name: a patch on another load would reach none of its rules
    real_merge = gm.merge_module()  # loaded before the patch below, for the pass-line patterns
    world = _RbWorld()
    merge = _RbRealPatterns(world.tool, real_merge)
    env = {k: v for k, v in os.environ.items() if k not in RB_HOOK_DROPS}
    env.update({"CLAUDE_CONFIG_DIR": MERGECFG, "CLAUDE_GUARD_ROOT_PID": str(os.getpid()), "PATH": _rpr_env(GHREADY_DEV_BEHIND)})
    refused = None
    with _rb_contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.dict(os.environ, env, clear=True))
        stack.enter_context(mock.patch.object(gm, "merge_module", lambda: merge))
        stack.enter_context(mock.patch.object(gm, "uses_merge_tool", return_value=True))
        stack.enter_context(mock.patch.object(gm, "time", _RbRealPatterns(world.time, gm.time)))
        stack.enter_context(mock.patch.object(own_session, "agent_transcript_path", _rb_scan_path(world, None)))
        out = _rb_io.StringIO()
        try:
            with _rb_contextlib.redirect_stdout(out):
                if mcp_input is None:
                    guard.judge_shell("Bash", command, RPR_REPO, transcript=transcript)
                else:
                    guard.judge({"tool_name": RB_MCP_TOOL, "tool_input": dict(mcp_input), "cwd": RPR_REPO,
                                 "transcript_path": transcript})
        except SystemExit:  # refuse() prints the deny and exits; an allowed call returns
            refused = out.getvalue()
    return world, refused


def rb_case_hook_pass_is_allowed():
    reason = _rb_a6_files()
    if reason:
        return False, reason
    world, refused = _rb_hook_judge("gh pr ready 12", RB_A6_PARENT)
    if 12 not in world.head_numbers:  # the fake Host is the one the mark reads: the fake is installed at the hook
        return False, "scope: the mark read no head through the fake merge tool, head reads %r" % (world.head_numbers,)
    if world.opened != [RB_A6_AGENT]:
        return False, "scope: the scan opened %r, want the agent whose file holds the pass for the head" % (world.opened,)
    if refused is not None:
        return False, "a pass for the head was refused at the hook: %r" % refused[:160]
    return True, "a pass for the head was allowed at the hook"


LOG_FAMILY[RB_R3_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((RB_R3_LABEL, rb_case_hook_pass_is_allowed),)


# R3, the MCP form, at the hook. The MCP update tool's ready mark (draft false) reaches guard.py's judge(), not judge_shell.
RB_MCP_TOOL = "mcp__github__update_pull_request"
RB_MCP_MARK = {"owner": "y", "repo": "x", "pullNumber": 12, "draft": False}  # a ready mark of #12 by the MCP update tool
RB_MCP_LABEL = "ready-budget: hook: an MCP ready mark (draft false) on a readable transcript with a pass for the head is allowed"


def rb_case_hook_mcp_pass_is_allowed():
    reason = _rb_a6_files()
    if reason:
        return False, reason
    world, refused = _rb_hook_judge("", RB_A6_PARENT, mcp_input=RB_MCP_MARK)
    if 12 not in world.head_numbers:  # the fake Host is the one the mark reads: the fake is installed at judge()
        return False, "scope: the mark read no head through the fake merge tool, head reads %r" % (world.head_numbers,)
    if world.opened != [RB_A6_AGENT]:
        return False, "scope: ready-mcp-mark-guard opened %r, want the agent whose file holds the pass for the head" % (world.opened,)
    if refused is not None:
        return False, "a pass for the head was refused at judge(): %r" % (refused[:160],)
    return True, "the pass for the head was allowed at judge()"


LOG_FAMILY[RB_MCP_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((RB_MCP_LABEL, rb_case_hook_mcp_pass_is_allowed),)


# ---- Ruling 59a (owner, 20:56 CST Dec 2 2026, "approved"): the call's budget is the kill row less the cleanup row, and the head
# read is granted what is left of it. Ruling 58b ("approving this for now with follow ups/re-check as a debt") is the kill row
# these rows came from. Each case reads the rows through limits.limit, so no case pins a number. Each judge is one fresh hook
# process on the synthetic clock: nothing sleeps.

RB_B1_LABEL = "ready-budget: the head read is granted the kill row less the cleanup row (ruling 59a)"
RB_B3_LABEL = "ready-budget: the clock counts from the hook's load start, so a judge 30 s after the load is granted 30 s less (ruling 59a)"
RB_B5_LABEL = "ready-budget: a budget row that cannot be read refuses the mark unknown, and the control allows (ruling 59a)"
RB_B3_LOAD = 100.0    # seconds: the synthetic clock at the hook's load start; not 0, so "when set" cannot read as "when true"


def rb_case_budget_is_kill_less_cleanup():
    world = _rb_run("gh pr ready 12", stood={RB_HEAD})
    if not world.head_grants:
        return False, "scope: no head read reached the fake, so no grant is read"
    want = _rb_kill_less_cleanup()
    if not _rb_grant_is(world.head_grants, want):
        return False, "the head read was granted %s s, want %s s: the kill row less the cleanup row" % (world.head_grants, want)
    return True, "the head read was granted %s s: the kill row less the cleanup row" % (want,)


def rb_case_clock_from_load_start():
    at_load = _rb_run("gh pr ready 12", stood={RB_HEAD}, hook_start=RB_B3_LOAD, start_clock=RB_B3_LOAD)
    later = _rb_run("gh pr ready 12", stood={RB_HEAD}, hook_start=RB_B3_LOAD, start_clock=RB_B3_LOAD + 30.0)
    if not at_load.head_grants or not later.head_grants:
        return False, "scope: a head read did not run in both judges: grants %r and %r" % (at_load.head_grants, later.head_grants)
    cut = at_load.head_grants[0] - later.head_grants[0]
    if abs(cut - 30.0) > 1e-6:
        return False, "30 s before the first read cut the grant by %s s, want 30 s: the clock starts at the first read, not at the load" % (cut,)
    return True, "30 s before the first read cut the grant by 30 s: the clock starts at the load"


def _rb_b5_errors():
    """The three errors a budget row can raise: a missing id, a malformed row, and an unreadable file (limits.rows opens the file)."""
    return (("KeyError", KeyError("command-hook-timeout")),
            ("LimitsError", _rb_limits.LimitsError("row malformed")),
            ("OSError", OSError("limits file unreadable")))


def rb_case_unread_budget_row_mark_refused_unknown():
    control = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, heads={12: RB_OLD})
    if control.mark is not None:
        return False, "control: the pass for the head was refused with the budget rows readable: %r" % (control.mark,)
    for label, error in _rb_b5_errors():
        world = _rb_run("gh pr ready 12", transcript=RB_R1_PARENT, heads={12: RB_OLD}, limit_error=error)
        if world.mark is None:
            return False, "%s from a budget row: the mark was allowed, want a refusal as unknown" % (label,)
        reason, matched = world.mark
        if "ready-mcp-mark-guard" not in reason:
            return False, "%s from a budget row: refused, but the refusal does not name rule ready-mcp-mark-guard: %r" % (label, reason[:120])
        if "unknown" not in matched:
            return False, "%s from a budget row: refused as %r, want an unknown read" % (label, matched)
    return True, "a budget row that raises KeyError, LimitsError or OSError refuses the mark unknown; the rows readable allow the pass"


LOG_FAMILY[RB_B1_LABEL] = FAMILY
LOG_FAMILY[RB_B3_LABEL] = FAMILY
LOG_FAMILY[RB_B5_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((RB_B1_LABEL, rb_case_budget_is_kill_less_cleanup),
                           (RB_B3_LABEL, rb_case_clock_from_load_start),
                           (RB_B5_LABEL, rb_case_unread_budget_row_mark_refused_unknown))
