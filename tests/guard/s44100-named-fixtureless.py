# section 44100
# Log checks that run with no full fixture build, named by label because many are closures. They are the split_segments
# check the wrappers suite starts twice, and checks that a guard mutant names as its required case. Each one passed in
# a fresh process with nothing built. A check that names a lazy fixture path and does not call materialize is left out:
# its folder is absent there, so it can pass for the wrong reason. A named check that is not listed still builds every
# fixture. The fixtureless family holds each listed one to the outcome it gives with every fixture built.
import ast

NAMED_FIXTURELESS = (
    # s30130-rule9.py
    'split_segments: a comment starting a word ends its line, letter-before-# and quoted-# stay literal',
    # s21304-diff.py
    'role-diff: every unjudged stop is logged',
    # s22868-paths.py
    'designer-scope: an unread layout allows no path',
    # s23264-builder-refuse.py
    "builder-refuse: a builder's conflicted merge of a product file, both sides changed it, is allowed and logs no builder-diff line",
    "builder-refuse: a builder's conflicted merge of a test file, which it then resets away, is allowed and logs no builder-diff line",
    'builder-refuse: a merge of main with a product-file conflict, while main changed a test file, is allowed at push and stop, and logs no builder-diff line',
    "builder-refuse: a rebase onto main where a test-author's commit and main change the same test file in different hunks is allowed and logs no builder-diff line",
    'builder-refuse: a test-author merge commit that changes a conflicted package.json build script logs author-diff',
    'builder-refuse: a test-author merge commit that keeps a continue-on-error on a test step of a conflicted workflow logs author-diff',
    'builder-refuse: a test-author merge commit that resolves to main and drops the test step the lane added logs author-diff',
    "builder-refuse: a test-author's merge commit that resolves a product-only conflict logs author-diff",
    # s27664-owner-judge.py
    'log: one line per refusal and none for an allow',
    'log: a project config edit is allowed and noted',
    # s30130-rule9.py
    'powershell: a backslash path survives tokenizing, a Bash one does not',
    'merge-checks: a merge tool that cannot load is unknown, and denies',
    'liveness: process_start_ms splits alive/dead/unreadable apart',
    'liveness: windows arm splits dead (error 87) from unreadable (error 5)',
    'liveness: session_is_live carries True/False/None, never coercing unreadable to False',
    'liveness: worktree_live_session answers None on an unreadable record under target',
    'worktree-home: orchestrator, no-record, home, outside-home, edit, read, removed-home, unreadable',
    "worktree-home: any session's write into another checkout of its clone is refused; outside the clone and its own checkout pass",
    'worktree-home: a copy whose source is in another checkout is allowed; a write into another checkout, from a copy or an interpreter body, is refused',
    "worktree-home: a write into a worktree in the session's own scratchpad is allowed; another session's, an agent's, a sessionless, a symlinked and a climbing write are refused",
    'worktree-home: a cd into another checkout of the clone is refused, bare or chained to a build, a write or a mkdir, from a lane or the primary, and names no path',
    'worktree-home: a cd into another checkout is refused when it is a relative climb, a subshell or a PowerShell Set-Location',
    "worktree-home: an agent's cd into a sibling agent tree, or into a folder that only starts with its id, is refused",
    "worktree-home: the cd exemptions pass: an agent's recorded home from outside it, its own red-run folder, a session's recorded home",
    "worktree-home: an agent's write into its own red-run folder, by a cd chained to it, a cp, a Write or an Edit, is allowed; the same writes into a sibling's red-run folder, a prefix-named folder, the primary, or with no agent_id are refused",
    "worktree-home: the own red-run folder's root is refused to rm, mv and a Write, and a cp into it or a write inside it passes",
    "worktree-home: a red-run folder nested under another linked worktree, not the primary's, is refused to a cd, a shell write and a Write",
    'worktree-home: a cd in a comment, in quotes or in a heredoc body is text, and a real cd after one is refused',
    "worktree-home: any session's write into another checkout is refused after a cd the cd act passes, when the write resolves against that cd's folder",
    'worktree-home: an absolute cd into another checkout is refused after an untracked move, a cd - or a missing folder; a relative cd after a missing folder is a declared limit, and ordinary work from a worktree root allows',
    "worktree-home: pushd into another checkout is refused, bare or chained; a pushd within the cwd's own checkout, or outside the clone, passes",
    'worktree-home: a later path field outside the recorded home is refused, not skipped',
    'worktree-home: a /c/ cwd inside the home is inside, and the same form outside it is denied',
    # s32594-worktree-home.py
    'worktree-home: a read-only cd refusal from a session with a recorded home names the home, says git -C or Read or Grep, and names no EnterWorktree',
    'worktree-home: a cd refusal of a redirect write from a session with a recorded home names the home and keeps EnterWorktree',
    'worktree-home: a cd refusal from a session with an empty record names no home path',
    'worktree-home: a bare cd refusal from a session with a recorded home keeps the old text and names no path',
    'worktree-home: an agent whose home was removed is refused from the primary, names the home, and says to spawn a fresh agent',
    # s33527-session-home.py
    'session-home: a session whose worktree is gone is refused a write into the primary checkout, by each write tool and a shell write, naming EnterWorktree and no path',
    'session-home: a session whose worktree folder stands writes into the primary checkout',
    "session-home: records are per session; another session's lost record, or an empty one, does not refuse this session",
    'session-home: an agent call writes and rewrites no session record, and is never refused as session-home',
    "session-home: the session's ExitWorktree clears its record, an agent's leaves it",
    "session-home: while lost, the clone's .git, a folder in no checkout, fetch, status, reads and a live worktree pass; the primary write is refused",
    'session-home: an owner override lifts the refusal, which stays out of never_lifted',
    "session-home: a non-isolated agent, with no record of its own, writes into the primary checkout while the session's record is lost",
    "session-home: an ExitWorktree from the primary checkout leaves a lost session's record in place, and the primary write stays refused",
    'session-home: a write to the lost home path is refused; a write into a live worktree is not named session-home',
    "session-home: while lost, git verbs that change the primary's files or branch are refused; reads, fetch, branch and worktree add pass, and a live -C commit is other-checkout's",
    "session-home: a top-level call inside an agent's worktree writes no session record, and the primary write and commit pass once that tree is removed",
    'session-home: an ExitWorktree from the primary clears a record that names a live worktree, and keeps a lost one',
    'session-home: while lost, a commit whose folder is a shell variable passes, by cd and by -C',
    # s35192-mask-script.py
    'rm-var: counted segment reads and rewrites for 50 and 100 bindings grow at most 3x',
    # s35642-fail-closed.py
    "install-hooks-whole fail-closed: a copy missing proc_env (guard_kill's session-tag read) refuses a Bash call as guard-crash",
    # s36421-override.py
    'override: a one-act override lets through a branch delete of a branch whose only copy is local once, then it is refused again',
    'override: a one-act override lets through a checkout of a path over uncommitted work once, then it is refused again',
    'override: a one-act override lets through a foreground loop that waits for a clock time once, then it is refused again',
    'override: a one-act override lets through a hard reset in a linked worktree, which denies once, then it is refused again',
    'override: a one-act override lets through a kill of a pid list that pgrep made once, then it is refused again',
    'override: a one-act override lets through a kill of a pid this session did not start once, then it is refused again',
    'override: a one-act override lets through a killall by name once, then it is refused again',
    'override: a one-act override lets through a non-forced push of an agent-worktree branch name once, then it is refused again',
    'override: a one-act override lets through a non-forced push of main once, then it is refused again',
    'override: a one-act override lets through a pkill by name once, then it is refused again',
    'override: a one-act override lets through a stash call that reads as a push once, then it is refused again',
    'override: a one-act override lets through a worktree remove of a locked tree once, then it is refused again',
    'override: a one-act override lets through a worktree remove of a tree with uncommitted and untracked work once, then it is refused again',
    'override: a one-act override lets through a worktree remove under a live session once, then it is refused again',
    'override: a refusal an override lifts ends with the main override line',
    'override: a refusal an override lifts ends with the opus override line',
    'override: a kill of pid 1 ends with the no-override line',
    'override: a write of the config settings ends with the no-override line',
    'override: a missing-module deny says that no override lifts it',
    'override: a call that read a one-act override before it was spent is refused',
    'override: a kill of pid 0, 1 or -1 stays refused under a one-act override',
    # s37949-handoff-unread.py
    'handoff-unread: install-hooks-whole: a guard copy without reread_check.py refuses as guard-crash, never allows',
    "handoff-unread: install-hooks-whole: a missing reread_check's refusal names install.sh as the fix",
    'handoff-unread: install-hooks-whole: a guard copy without swlshiv_precompaction.py refuses as guard-crash, never allows',
    # s40805-role-model.py
    'role-model: the no-model refusal stays under an owner override, and spends none',
    # s42840-simulator.py, which makes each one a skip row on Windows
    "simulator: the lease read writes nothing: a dead lease is refused and sim-lease's files keep their bytes",
    "lease names: a duo take resolves slot 1 and slot 2 each to its own device's udid",
    'lease names: a name with two devices refuses the take, it does not take the first',
    "lease names: the pro take resolves to the iPhone 18 Pro's udid, not another device's",
    # s43741-compaction-audit-hold.py
    'compaction-audit hold: Stop blocks while the audit is owed and prints nothing while its agent runs',
    "compaction-audit hold: a background agent's completed notice with no reply opens the hold on the next call",
    'compaction-audit hold: a denied Audit: spawn owes the audit again, and the next call names the remedy',
    # s43893-handoff-lost-ask.py
    'handoff-lost-ask: a Write that removes a lost ask is refused once, and the kept line passes',
)
NAMED_LABEL = "named fixtureless: each listed label is a log check or a skip row, and its check is fixtureless"


def _lazy_named_unbuilt(check):
    """The lazy fixture paths that `check` names, when neither it nor a section helper it names calls materialize; else [].
    Read with ast, so text in a comment or a string is never a name. A helper outside tests/guard is not followed."""
    named, calls, todo, seen, trees = set(), False, [check], set(), {}
    folder = os.path.abspath(SECTION_DIR)
    while todo:
        func = todo.pop()
        code = getattr(func, "__code__", None)
        if code is None or code in seen or os.path.dirname(os.path.abspath(code.co_filename)) != folder:
            continue
        seen.add(code)
        if code.co_filename not in trees:
            with open(code.co_filename, encoding="utf-8") as handle:
                trees[code.co_filename] = list(ast.walk(ast.parse(handle.read())))
        cells = {}
        for name, cell in zip(code.co_freevars, func.__closure__ or ()):
            cells[name] = cell.cell_contents
        values = list(func.__defaults__ or ())
        for node in trees[code.co_filename]:
            if not isinstance(node, (ast.FunctionDef, ast.Lambda)) or node.lineno != code.co_firstlineno:
                continue
            if getattr(node, "name", "<lambda>") != code.co_name:
                continue
            for inner in ast.walk(node):
                if isinstance(inner, ast.Call) and getattr(inner.func, "id", "") == "materialize":
                    calls = True
                if isinstance(inner, ast.Name) and isinstance(inner.ctx, ast.Load):
                    values.append(cells.get(inner.id, func.__globals__.get(inner.id)))
        for value in values:
            if isinstance(value, str) and any(path in LAZY for path in path_and_above(slash(value))):
                named.add(slash(value))
            elif callable(value):
                todo.append(value)
    return [] if calls else sorted(named)


def _windows_labels():
    """(the labels section 42840 records as skip rows on Windows, those it still registers as log checks there): the
    section runs here with os.name read as "nt"."""
    import types
    taken = []
    path = os.path.join(SECTION_DIR, "s42840-simulator.py")
    scope = dict(globals(), os=types.SimpleNamespace(name="nt"), skip_case=lambda label, reason: taken.append(label),
                 LOG_CHECKS=(), LOG_FAMILY={})
    with open(path, encoding="utf-8") as handle:
        exec(compile(handle.read(), path, "exec"), scope)
    return set(taken), {label for label, _check in scope["LOG_CHECKS"]}


def named_fixtureless_case():
    logs = dict(LOG_CHECKS)
    skipped = {label for label, _check in SKIP_ROWS}
    unknown = [label for label in NAMED_FIXTURELESS if label not in logs and label not in skipped]
    if unknown:
        return False, "%d listed label(s) name no log check and no skip row, such as %r" % (len(unknown), unknown[0])
    # Only what section 42840 registers on this system can need a skip row from it. A label of another section runs
    # everywhere or gets its row there.
    rows, run = _windows_labels()
    posix = set(SECTION_LOGS["s42840-simulator.py"])
    unskipped = [label for label in NAMED_FIXTURELESS if label in posix and label not in rows | run]
    if unskipped:
        return False, "%d listed simulator label(s) get no skip row on Windows, such as %r" % (len(unskipped), unskipped[0])
    ran = [label for label in NAMED_FIXTURELESS if label not in skipped]  # a skip row builds nothing, so it owes no more
    lazy = [label for label in ran if logs[label] not in FIXTURELESS_CHECKS]
    if lazy:
        return False, "%d listed check(s) still build every fixture, such as %r" % (len(lazy), lazy[0])
    unbuilt = [(label, _lazy_named_unbuilt(logs[label])) for label in ran]
    unbuilt = [(label, paths) for label, paths in unbuilt if paths]
    if unbuilt:
        return False, "%d listed check(s) name a lazy fixture path and never call materialize, such as %r, which names %s" % (
            len(unbuilt), unbuilt[0][0], os.path.basename(unbuilt[0][1][0]))
    return True, "all %d listed labels are fixtureless" % len(NAMED_FIXTURELESS)


for _label, _check in LOG_CHECKS:
    if _label in NAMED_FIXTURELESS:
        FIXTURELESS_CHECKS.add(_check)
LOG_CHECKS = LOG_CHECKS + ((NAMED_LABEL, named_fixtureless_case),)
LOG_FAMILY[NAMED_LABEL] = "sections"
FIXTURELESS_CHECKS.add(named_fixtureless_case)
