# section 16449
FAMILY = "records-page-ready"
#
# `records-page-ready`. Marking a pull request ready is refused while its head holds a stale records page: the merge
# tool rebuilds the page only on a draft, before the branch goes ready (decision records-index-at-merge). The rule
# asks ready_page_state (merge/merge_ready_pass.py) about the head. A read that cannot run is refused unknown.
#
# THE FIXTURE. One bare origin with real branches, a checkout on main (the folder a case runs in), a checkout on
# feat-stale (the no-selector form reads the folder's branch), and a repo with no stamp file (not a merge-tool repo).
# Each case's fake gh answers for its own pull request with the head's real sha. The fixture assumes the base's
# .github/stamp.json names the default branch, read from origin/<base>, and that the page is what lint/hook_catalog.py writes.
RPR = os.path.join(ROOT, "readypage")
RPR_ORIGIN = os.path.join(RPR, "origin.git")
RPR_SEED = os.path.join(RPR, "seed")
RPR_REPO = os.path.join(RPR, "clone")          # the folder most cases run in: on main
RPR_NOSEL = os.path.join(RPR, "clone-feat")    # the same origin, on feat-stale: the no-selector form
RPR_PLAIN = os.path.join(RPR, "plain")         # a repo with no .github/stamp.json: it does not use the merge tool
RPR_GEN = os.path.join(REPO, "lint", "hook_catalog.py")
RPR_COUNT = os.path.join(RPR, "gh-calls.log")  # the count fake's log: one line per gh call
RPR_RULE = "records-page-ready"
RPR_CARRY = ("Return #12 to draft",)           # the stale remedy's first step (merge.stale_page_remedy)
RPR_DEBT = "# Gap one\n\n- **What.** The check misses one case.\n- **Where.** x\n- **Decision.** none\n- **Retire.** y\n"
RPR_STAMP = json.dumps({"defaultBranch": "main", "kinds": [],
                        "merge": {"method": "merge", "deadlineMinutes": 5, "afterMerge": [], "deleteBranch": True}})
RPR_READY_CHECK = json.dumps({"defaultBranch": "main", "kinds": [],
                              "merge": {"method": "merge", "deadlineMinutes": 5, "afterMerge": [], "deleteBranch": True,
                                        "readyChecks": ["check invariants"]}})  # a repo that declares ready checks: merge.py prints their pass line
GHREADY_STALE = os.path.join(RPR, "gh-stale")      # feat-stale, base main: a debt with no page
GHREADY_NAMED = os.path.join(RPR, "gh-named")      # the same, and every call must name repos/y/x
GHREADY_CURRENT = os.path.join(RPR, "gh-current")  # feat-current: a debt and the page the generator writes
GHREADY_CLAIM = os.path.join(RPR, "gh-claim")      # feat-claim: its head commit holds a Record-claim
GHREADY_BEHIND = os.path.join(RPR, "gh-behind")    # feat-behind: cut before main moved on
GHREADY_DEV = os.path.join(RPR, "gh-dev")          # feat-dev: base dev, not the default branch
GHREADY_EMPTY = os.path.join(RPR, "gh-empty")      # feat-empty: no record in the tree
GHREADY_BAD = os.path.join(RPR, "gh-bad")          # feat-bad: a record the generator refuses
GHREADY_HANG = os.path.join(RPR, "gh-hang")        # feat-stale, every answer delayed past the short budget's read
GHREADY_COUNT = os.path.join(RPR, "gh-count")      # feat-stale, one log line per gh call
GHREADY_PLAIN = os.path.join(RPR, "gh-plain")      # feat-stale, for the repo that does not use the merge tool
RPR_SHALLOW = os.path.join(RPR, "shallow")         # a shallow clone of origin: it holds main's tip and cuts feat-behind's path to it
RPR_SHALLOW_WT = os.path.join(RPR, "shallow-wt")   # a worktree of that clone at feat-behind, for the scope read in the fixture
GHREADY_SHALLOW = os.path.join(RPR, "gh-shallow")  # feat-behind in RPR_SHALLOW: the ancestry is unknown, so the ready mark is refused
GHREADY_SHALLOW_NAMED = os.path.join(RPR, "gh-shallow-named")  # the same, and every call must name repos/y/x
RPR_DEV_BEHIND_CLONE = os.path.join(RPR, "clone-dev-behind")  # a clone checked out at feat-dev-behind: its stamp declares ready checks
GHREADY_DEV_BEHIND = os.path.join(RPR, "gh-dev-behind")       # feat-dev-behind, base dev: a head that lacks the dev tip
RPR_UNKNOWN_LACKS = ("--confirm", "merge <pr>", "merge 12")  # the unknown reason names no merge command: it says to retry, or to draft first


def _rpr_git(where, *args):
    done = run_vcs(where, *IDENT, *args)
    if done.returncode != 0:
        sys.exit("fixture setup failed in the records-page-ready fixtures: %s %s in %r: %s"
                 % (VCS, " ".join(args), where, done.stderr.strip()))
    return done.stdout.strip()


def _rpr_need(ok, what):
    if not ok:
        sys.exit("fixture setup failed in the records-page-ready fixtures: " + what)


def _build_ready_page():
    os.makedirs(RPR, exist_ok=True)
    _rpr_git(RPR, "init", "-q", "--bare", "-b", "main", RPR_ORIGIN)
    os.makedirs(RPR_SEED, exist_ok=True)
    _rpr_git(RPR_SEED, "init", "-q", "-b", "main", ".")
    _rpr_git(RPR_SEED, "remote", "add", "origin", RPR_ORIGIN)

    def commit(message, files=None, page=False):
        for rel, text in (files or {}).items():
            write(os.path.join(RPR_SEED, *rel.split("/")), text)
        if page:  # the generator writes the page for this tree, as the merge tool does before the branch goes ready
            done = subprocess.run([sys.executable, RPR_GEN, "--root", RPR_SEED, "--records-only"], capture_output=True, text=True)
            _rpr_need(done.returncode == 0, "the generator refused the seed tree: " + done.stderr.strip())
        _rpr_git(RPR_SEED, "add", "-A")
        _rpr_git(RPR_SEED, "commit", "-q", "-m", message)

    def branch(name, base):
        _rpr_git(RPR_SEED, "checkout", "-q", "-B", name, base)

    commit("base", {".github/stamp.json": RPR_STAMP, "README.md": "base\n"})
    branch("feat-behind", "main")                         # cut here, before main moves on
    commit("a debt, cut before main moved", {"debts/gap-one.md": RPR_DEBT})
    _rpr_git(RPR_SEED, "checkout", "-q", "main")
    commit("main moves on", {"README.md": "main moved\n"})
    branch("feat-stale", "main")
    commit("a debt and no page", {"debts/gap-one.md": RPR_DEBT})
    branch("feat-current", "main")
    commit("a debt and the page the generator writes", {"debts/gap-one.md": RPR_DEBT}, page=True)
    branch("feat-claim", "main")
    commit("Claim record numbers\n\nRecord-claim: D-002", {"debts/gap-one.md": RPR_DEBT})
    branch("feat-empty", "main")
    commit("a note and no record", {"notes.txt": "a note\n"})
    branch("feat-bad", "main")
    commit("a record the generator refuses", {"debts/bad.md": "# Bad\n\n- **Where.** x\n"})
    branch("dev", "main")
    branch("feat-dev-behind", "dev")                      # cut before dev moves on, so its head lacks the dev tip
    commit("a debt aimed at dev, cut before dev moved", {"debts/gap-one.md": RPR_DEBT, ".github/stamp.json": RPR_READY_CHECK})  # glossary-ok: .github/stamp.json is the real config file name
    _rpr_git(RPR_SEED, "checkout", "-q", "dev")
    commit("dev moves on", {"dev.txt": "dev side\n"})
    branch("feat-dev", "dev")
    commit("a debt aimed at dev", {"debts/gap-one.md": RPR_DEBT})
    _rpr_git(RPR_SEED, "push", "-q", "origin", "main", "dev", "feat-behind", "feat-stale", "feat-current",
             "feat-claim", "feat-empty", "feat-bad", "feat-dev", "feat-dev-behind")

    # Scope before subject: each head is the state its case names.
    _rpr_need(run_vcs(RPR_SEED, "merge-base", "--is-ancestor", "main", "feat-behind").returncode == 1,
              "feat-behind holds the base tip, so it has no lack to skip for")
    _rpr_need(run_vcs(RPR_SEED, "merge-base", "--is-ancestor", "dev", "feat-dev-behind").returncode == 1,
              "feat-dev-behind holds the dev tip, so it has no lack to skip for")
    _rpr_need("gap-one" in _rpr_git(RPR_SEED, "show", "feat-current:docs/records.md"), "feat-current carries no page")
    _rpr_need(_rpr_git(RPR_SEED, "ls-tree", "--name-only", "feat-stale", "--", "docs/records.md") == "", "feat-stale carries a page")
    _rpr_need("**What.**" not in _rpr_git(RPR_SEED, "show", "feat-bad:debts/bad.md"), "feat-bad holds a What line")

    _rpr_git(RPR, "clone", "-q", RPR_ORIGIN, RPR_REPO)
    _rpr_git(RPR, "clone", "-q", RPR_ORIGIN, RPR_NOSEL)
    _rpr_git(RPR_NOSEL, "checkout", "-q", "feat-stale")
    _rpr_git(RPR, "clone", "-q", RPR_ORIGIN, RPR_DEV_BEHIND_CLONE)
    _rpr_git(RPR_DEV_BEHIND_CLONE, "checkout", "-q", "feat-dev-behind")
    make_repo(RPR_PLAIN, {"README.md": "plain\n", "debts/gap-one.md": RPR_DEBT})

    def head(name):
        return _rpr_git(RPR_SEED, "rev-parse", "--verify", name)
    stale = dict(head_sha=head("feat-stale"), head_ref="feat-stale", draft=True)
    make_fake_gh(GHREADY_STALE, "main", **stale)
    make_fake_gh(GHREADY_NAMED, "main", need=["y/x"], **stale)
    make_fake_gh(GHREADY_HANG, "main", delay_s=75, **stale)  # outlasts the read the short-budget copy allows (what is left of 30 s, RPR_SHORT_GUARD)
    make_fake_gh(GHREADY_COUNT, "main", count_file=RPR_COUNT, **stale)
    make_fake_gh(GHREADY_PLAIN, "main", **stale)
    make_fake_gh(GHREADY_CURRENT, "main", head_sha=head("feat-current"), head_ref="feat-current", draft=True)
    make_fake_gh(GHREADY_CLAIM, "main", head_sha=head("feat-claim"), head_ref="feat-claim", draft=True)
    make_fake_gh(GHREADY_BEHIND, "main", head_sha=head("feat-behind"), head_ref="feat-behind", draft=True)
    make_fake_gh(GHREADY_DEV, "dev", head_sha=head("feat-dev"), head_ref="feat-dev", draft=True)
    make_fake_gh(GHREADY_DEV_BEHIND, "dev", head_sha=head("feat-dev-behind"), head_ref="feat-dev-behind", draft=True)
    make_fake_gh(GHREADY_EMPTY, "main", head_sha=head("feat-empty"), head_ref="feat-empty", draft=True)
    make_fake_gh(GHREADY_BAD, "main", head_sha=head("feat-bad"), head_ref="feat-bad", draft=True)

    # The unknown ancestry: a shallow clone holds main's tip and cuts the path from feat-behind to it, so the read
    # answers None, never False (testing/shallow_clone.py, the one shallow fixture). Scope first, in the clone and in a worktree.
    error = shallow_clone.make(RPR_ORIGIN, RPR_SHALLOW, head("main"))
    _rpr_need(not error, "the shallow fixture could not be built: " + error)
    _rpr_git(RPR_SHALLOW, "fetch", "origin", "+refs/heads/feat-behind:refs/remotes/origin/feat-behind")
    behind = head("feat-behind")
    facts = shallow_clone.facts(RPR_SHALLOW, head("main"), behind)
    _rpr_need(facts["shallow"] and facts["pin_present"] and facts["ancestor_rc"] == 1,
              "the shallow clone does not reach the unknown shape: %r" % (facts,))
    _rpr_git(RPR_SHALLOW, "worktree", "add", "--detach", RPR_SHALLOW_WT, behind)
    _rpr_need(_load_git_reads().branch_is_ancestor(RPR_SHALLOW_WT, behind, "refs/remotes/origin/main") is None,
              "the worktree's ancestry read is not unknown")
    _rpr_git(RPR_SHALLOW, "worktree", "remove", "--force", RPR_SHALLOW_WT)
    behind_pr = dict(head_sha=behind, head_ref="feat-behind", draft=True)
    make_fake_gh(GHREADY_SHALLOW, "main", **behind_pr)
    make_fake_gh(GHREADY_SHALLOW_NAMED, "main", need=["y/x"], **behind_pr)


lazy_fixture([RPR], _build_ready_page)


def _rpr_git_usr_bin():
    """Git's usr\\bin folder on Windows, found from git's own program folder by walking up to the install root (the folder that holds
    usr\\bin). Elsewhere, or when no such folder is found, "". A Windows git built under mingw64 crashes on a local fetch unless its
    usr\\bin is on the PATH too."""
    if os.name != "nt":
        return ""
    folder = GIT_PATH
    while True:
        candidate = os.path.join(folder, "usr", "bin")
        if os.path.isdir(candidate):
            return candidate
        parent = os.path.dirname(folder)
        if parent == folder:
            return ""
        folder = parent


def _rpr_env(fake):
    """The guard's PATH: the fake gh's folder, git, git's usr\\bin on Windows, and the interpreter's folder. Nothing else, so no real gh is reached."""
    usr = _rpr_git_usr_bin()
    return os.pathsep.join([fake, GIT_PATH] + ([usr] if usr else []) + [PY_PATH])


def rpr_bash(name, command, expected, fake, cwd=RPR_REPO, tool="Bash", carries=(), lacks=()):
    sh(name, command, expected, rule=RPR_RULE if expected == "deny" else None, tool=tool, cwd=cwd,
       env_path=_rpr_env(fake), config=MERGECFG, carries=carries, lacks=lacks)


def rpr_mcp(name, expected, fake, carries=(), lacks=(), cwd=RPR_REPO, **tool_input):
    add(name, expected, rule=RPR_RULE if expected == "deny" else None, tool="mcp__github__update_pull_request",
        cwd=cwd, env_path=_rpr_env(fake), config=MERGECFG, carries=carries, lacks=lacks, **tool_input)


RPR_STALE_LACKS = ("unknown",)  # a stale refusal names the page, never an unread
# Refused: the page is stale on the head, and the refusal names the remedy. Each form of the call is its own case.
rpr_mcp("records-page-ready: MCP draft false on a stale page is refused", "deny", GHREADY_NAMED,
        carries=RPR_CARRY, lacks=RPR_STALE_LACKS, owner="y", repo="x", pullNumber=12, draft=False)
rpr_bash("records-page-ready: gh pr ready 12 on a stale page is refused", "gh pr ready 12", "deny", GHREADY_STALE,
         carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
rpr_bash("records-page-ready: gh pr ready with no selector on a stale branch is refused", "gh pr ready", "deny",
         GHREADY_STALE, cwd=RPR_NOSEL, carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
rpr_bash("records-page-ready: gh pr ready by URL on a stale page is refused",
         "gh pr ready https://github.com/y/x/pull/12", "deny", GHREADY_NAMED, carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
rpr_bash("records-page-ready: gh pr ready \"#12\" on a stale page is refused", 'gh pr ready "#12"', "deny",
         GHREADY_STALE, carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
rpr_bash("records-page-ready: GH_REPO=y/x gh pr ready 12 on a stale page is refused", "GH_REPO=y/x gh pr ready 12", "deny",
         GHREADY_NAMED, carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
rpr_bash("records-page-ready: gh pr ready 12 -R y/x on a stale page is refused", "gh pr ready 12 -R y/x", "deny",
         GHREADY_NAMED, carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
rpr_bash("records-page-ready: a PowerShell gh pr ready 12 on a stale page is refused", "gh pr ready 12", "deny",
         GHREADY_STALE, tool="PowerShell", carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
# Refused unknown: the read cannot run, so the rule cannot clear the head. The unknown reason names no merge command
# (RPR_UNKNOWN_LACKS): a ready mark that is already set would be merged by the --confirm it names.
rpr_bash("records-page-ready: a page the generator refuses is refused unknown", "gh pr ready 12", "deny", GHREADY_BAD,
         carries=("unknown",), lacks=RPR_UNKNOWN_LACKS)
# THE SHORT BUDGET. The ready budget is limits row command-hook-timeout less limits row ready-hook-cleanup, read from the
# limits file beside the guard (hooks/limits.py). The copy below carries the real rows with those two set, so the budget is
# 30 s and the read gets what is left of it. The 75 s fake outlasts that read; the real budget would wait the fake out instead. A copy
# with no limits file refuses unread before any read starts.
import guard_merge  # noqa: E402  the one home of the budget's cause text (hooks/guard_merge.py)
sys.path.insert(0, os.path.join(REPO, "testing"))
import merge_tool_copy  # noqa: E402  the merge tool and the family files it loads by path (testing/merge_tool_copy.py)
RPR_SHORT_ROWS = {"command-hook-timeout": 35, "ready-hook-cleanup": 5}  # a 30 s budget
RPR_SHORT_BUDGET = os.path.join(RPR, "guard-short-budget")         # a copy of the guard family, with a limits file for RPR_SHORT_ROWS
RPR_SHORT_GUARD = os.path.join(RPR_SHORT_BUDGET, "hooks", "guard.py")
RPR_NOFILE_BUDGET = os.path.join(RPR, "guard-no-limits-file")      # the same copy with no limits file: the budget cannot be read
RPR_NOFILE_GUARD = os.path.join(RPR_NOFILE_BUDGET, "hooks", "guard.py")
RPR_SHORT_WINDOW = os.path.join(RPR, "guard-short-window")        # the same copy with a 1 s silence window, and the hang check
RPR_SHORT_WINDOW_GUARD = os.path.join(RPR_SHORT_WINDOW, "hooks", "guard.py")
RPR_TIMED_OUT = "a read timed out after"                           # read_cause's text for a read that the budget cut
RPR_HANG_MAX_SECONDS = 120                                         # a hang guard above the run (see the note above the cases)


def _rpr_limits_text(rows):
    """hooks/limits.json as the real file gives it, with the value of each row in `rows` (row id -> value) set. Read at build
    time, so the copy carries the real rows and nothing else changes."""
    with open(os.path.join(REPO, "hooks", "limits.json"), encoding="utf-8") as handle:
        data = json.load(handle)
    listed = {row.get("id") for row in data.get("rows", []) if isinstance(row, dict)}
    _rpr_need(set(rows) <= listed, "the real limits file lacks a row the short budget sets: %r" % sorted(set(rows) - listed))
    for row in data["rows"]:
        if row["id"] in rows:
            row["value"] = rows[row["id"]]
    return json.dumps(data, indent=2) + "\n"


def _rpr_probe_copy(folder):
    """Scope before subject: the copy's merge tool loads from the copy, and `limits` then resolves to the copy's own file. The
    tool puts hooks/ first on sys.path as it loads, so without its own copy beside the guard, the repo's limits file would win."""
    hooks = os.path.join(folder, "hooks")
    probe = ("import sys; sys.path.insert(0, %r); import guard_merge; tool = guard_merge.merge_module(); import limits; "
             "print(tool.__file__); print(limits.limits_path())") % hooks
    done = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, cwd=folder, timeout=120)
    lines = done.stdout.splitlines()
    _rpr_need(done.returncode == 0 and len(lines) == 2,
              "the guard copy in %r did not load its merge tool: %s" % (folder, done.stderr.strip()[-200:]))
    _rpr_need(os.path.realpath(lines[0]) == os.path.realpath(os.path.join(folder, "merge", "merge.py")),
              "the guard copy in %r loads %r, not its own merge tool" % (folder, lines[0]))
    _rpr_need(os.path.realpath(lines[1]) == os.path.realpath(os.path.join(hooks, "limits.json")),
              "the merge tool's import put the repo's limits in front of the copy's: %r" % lines[1])


def _build_guard_copy(folder, limits_text, verdict=False):
    """A copy of the guard family in folder/hooks, with the limits file beside it when limits_text is given. The copy also holds
    this repo's merge tool and lint/ folder, unchanged, so the tool loads from the copy (see _rpr_probe_copy). `verdict`: the copy
    also holds bin/verdict, the hang check: without it a read under a silence window runs with no limit at all."""
    hooks = os.path.join(folder, "hooks")
    os.makedirs(hooks, exist_ok=True)
    copy_guard_family(hooks)
    os.makedirs(os.path.join(folder, "merge"), exist_ok=True)
    merge_tool_copy.copy_merge_tool(REPO, folder)  # merge.py and each family file it loads by path, from its load_family calls
    # merge.py reads actions/ci-alarm/events.json when it loads, and loads clear_rule.py beside it: both come along.
    shutil.copytree(os.path.join(REPO, "actions", "ci-alarm"), os.path.join(folder, "actions", "ci-alarm"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "test_*"))
    shutil.copytree(os.path.join(REPO, "lint"), os.path.join(folder, "lint"),
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "test_*"))
    if limits_text is not None:
        write(os.path.join(hooks, "limits.json"), limits_text)
    _rpr_probe_copy(folder)
    if verdict:
        os.makedirs(os.path.join(folder, "bin"), exist_ok=True)
        shutil.copy2(os.path.join(REPO, "bin", "verdict"), os.path.join(folder, "bin", "verdict"))


def _build_short_window():
    _build_guard_copy(RPR_SHORT_WINDOW, _rpr_limits_text({"hook-read-silence-seconds": 1}), verdict=True)


def _build_short_budget():
    _build_guard_copy(RPR_SHORT_BUDGET, _rpr_limits_text(RPR_SHORT_ROWS))


def _build_no_limits_file():
    _build_guard_copy(RPR_NOFILE_BUDGET, None)


lazy_fixture([RPR_SHORT_GUARD], _build_short_budget)
lazy_fixture([RPR_SHORT_WINDOW_GUARD], _build_short_window)
lazy_fixture([RPR_NOFILE_GUARD], _build_no_limits_file)
# A read that never answers is refused unknown, with the cut read named. On the short budget the fake outlasts the read, so the
# read is cut. The refusal must carry the cut (RPR_TIMED_OUT) and not the unread budget, so a copy that ran without its limits
# file fails here as well; the control below shows that refusal. The clock does not show the cut: on Windows the fake's Python
# child outlives the kill of its gh.cmd and holds the read's pipe, so the cut read returns when the fake's 75 s sleep ends.
add("records-page-ready: a read that never answers is refused unknown", "deny", rule=RPR_RULE, tool="Bash", cwd=RPR_REPO,
    env_path=_rpr_env(GHREADY_HANG), config=MERGECFG, carries=("unknown", RPR_TIMED_OUT),
    lacks=RPR_UNKNOWN_LACKS + (guard_merge.READY_BUDGET_UNREAD_CAUSE,), guard=RPR_SHORT_GUARD,
    max_seconds=RPR_HANG_MAX_SECONDS, command="gh pr ready 12")
# The control: the same copy with no limits file. The budget cannot be read, so the refusal names that and no read starts.
add("records-page-ready: a guard copy with no limits file is refused unknown for the unread budget", "deny", rule=RPR_RULE,
    tool="Bash", cwd=RPR_REPO, env_path=_rpr_env(GHREADY_HANG), config=MERGECFG,
    carries=("unknown", guard_merge.READY_BUDGET_UNREAD_CAUSE), lacks=RPR_UNKNOWN_LACKS + (RPR_TIMED_OUT,),
    guard=RPR_NOFILE_GUARD, command="gh pr ready 12")
# An unknown ancestry (merge-base reads None in a shallow clone) is unknown, not off main: the ready mark is refused, on both forms.
rpr_bash("records-page-ready: gh pr ready 12 with an unknown ancestry in a shallow clone is refused unknown", "gh pr ready 12",
         "deny", GHREADY_SHALLOW, cwd=RPR_SHALLOW, carries=("unknown",), lacks=RPR_UNKNOWN_LACKS)
rpr_mcp("records-page-ready: MCP draft false with an unknown ancestry in a shallow clone is refused unknown", "deny",
        GHREADY_SHALLOW_NAMED, cwd=RPR_SHALLOW, carries=("unknown",), lacks=RPR_UNKNOWN_LACKS,
        owner="y", repo="x", pullNumber=12, draft=False)
# A scanner must read the call as the parser does: text in quotes, heredocs and comments is no call.
rpr_bash("records-page-ready: a quoted # before the call does not hide it", 'echo "#" && gh pr ready 12', "deny",
         GHREADY_STALE, carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
rpr_bash("records-page-ready: an apostrophe in a word does not hide the call", "echo Don't && gh pr ready 12", "deny",
         GHREADY_STALE, carries=RPR_CARRY, lacks=RPR_STALE_LACKS)
rpr_bash("records-page-ready: the call on a line of a multi-line quoted string is no call",
         'echo "start\ngh pr ready 12\nend"', "allow", GHREADY_STALE)
rpr_bash("records-page-ready: the call in a heredoc body is no call", "cat <<'EOF'\ngh pr ready 12\nEOF", "allow", GHREADY_STALE)
rpr_bash("records-page-ready: the call in a comment is no call", "echo ok # gh pr ready 12", "allow", GHREADY_STALE)
# Allowed: each control changes one thing from the refused case.
rpr_mcp("records-page-ready: MCP draft false on a current page is allowed", "allow", GHREADY_CURRENT,
        owner="y", repo="x", pullNumber=12, draft=False)
rpr_bash("records-page-ready: gh pr ready 12 on a current page is allowed", "gh pr ready 12", "allow", GHREADY_CURRENT)
rpr_bash("records-page-ready: a stale page into a base that is not the default is allowed", "gh pr ready 12", "allow",
         GHREADY_DEV)
rpr_bash("records-page-ready: a head holding a Record-claim is allowed", "gh pr ready 12", "allow", GHREADY_CLAIM)
rpr_bash("records-page-ready: a head that lacks the base tip is allowed", "gh pr ready 12", "allow", GHREADY_BEHIND)
rpr_bash("records-page-ready: a head with no record folders is allowed", "gh pr ready 12", "allow", GHREADY_EMPTY)
rpr_bash("records-page-ready: gh pr ready --undo on a stale page is allowed", "gh pr ready 12 --undo", "allow", GHREADY_STALE)
rpr_mcp("records-page-ready: MCP draft true on a stale page is allowed", "allow", GHREADY_NAMED,
        owner="y", repo="x", pullNumber=12, draft=True)
rpr_bash("records-page-ready: gh pr ready 12 in a repo that does not use the merge tool is allowed", "gh pr ready 12",
         "allow", GHREADY_PLAIN, cwd=RPR_PLAIN)
rpr_bash("records-page-ready: gh pr view 12 on a stale page is allowed", "gh pr view 12", "allow", GHREADY_STALE)


# THE SHARED CHECKOUT. guard_merge.settings_roots puts the checkout a hook runs from first, so a copy of the guard family
# there loads that checkout's merge/merge.py. The merge tool here is a stand-in whose read of a head cannot run. Its
# checkout's HEAD stands behind, now at, ahead of, or diverged from origin/main. Only the behind refusal names the
# stale-checkout cause, and its remedy runs the reinstall from main, never a write in the shared checkout. The other
# three keep the retry remedy.
RPR_TOOL_V1 = '''"""A merge tool stand-in for the records-page-ready fixture: its read of a head cannot run."""
import contextlib

SH_TIMEOUT = None


@contextlib.contextmanager
def shared_deadline(seconds):
    yield


class Host:
    def __init__(self, repo=None, cwd=None):
        self.repo, self.cwd = repo, cwd

    def pr_number(self, selector):
        raise RuntimeError("this merge tool cannot read the records of the head")


def ready_page_state(root, number, host):
    return host.pr_number(number)


def stale_page_remedy(number, claim=""):
    return "Return #%s to draft" % number
'''
RPR_TOOL_V2 = RPR_TOOL_V1 + "\n# A later commit of the same tool.\n"
RPR_TOOL_V3 = RPR_TOOL_V1 + "\n# A local commit of the same tool.\n"
RPR_SHARED_BEHIND = os.path.join(RPR, "shared-behind")      # its origin/main is one commit past its HEAD
RPR_SHARED_NOW = os.path.join(RPR, "shared-now")            # its origin/main is its HEAD
RPR_SHARED_AHEAD = os.path.join(RPR, "shared-ahead")        # its HEAD is one local commit past origin/main
RPR_SHARED_DIVERGED = os.path.join(RPR, "shared-diverged")  # HEAD and origin/main each hold a commit the other lacks
RPR_SHARED_GUARD = os.path.join(RPR_SHARED_BEHIND, "hooks", "guard.py")
RPR_SHARED_NOW_GUARD = os.path.join(RPR_SHARED_NOW, "hooks", "guard.py")
RPR_SHARED_AHEAD_GUARD = os.path.join(RPR_SHARED_AHEAD, "hooks", "guard.py")
RPR_SHARED_DIVERGED_GUARD = os.path.join(RPR_SHARED_DIVERGED, "hooks", "guard.py")
RPR_SHARED_STABLE_BEHIND = os.path.join(RPR, "shared-stable-behind")  # its HEAD is origin/stable, and origin/main is one commit past it
RPR_SHARED_STABLE_BEHIND_GUARD = os.path.join(RPR_SHARED_STABLE_BEHIND, "hooks", "guard.py")
RPR_SHARED_ENV = {"CLAUDE_SETTINGS_REF": None}  # the case unsets CLAUDE_SETTINGS_REF; no guard path reads it (install_from_main.sh and launch.py do), so the ref compared is origin/stable
RPR_SHARED_CAUSE = ("behind origin/", "install_from_main.sh")  # the cause names the ref compared, then the remedy: reinstall from main
RPR_SHARED_WRITE = ("bring the shared checkout", "pull it")  # the old remedy: a session writes in the shared checkout
RPR_SHARED_LACKS = RPR_UNKNOWN_LACKS + ("gh pr ready",)  # the refused command is no remedy
RPR_SHARED_NO_STALE = RPR_SHARED_CAUSE + RPR_SHARED_WRITE  # a head ahead of or diverged from main names neither


def _rpr_shared_checkout(folder, relation):
    """A checkout with a copy of the guard family and merge/merge.py, committed on origin/main. Its HEAD stands in
    `relation` to origin/main: "behind" (origin/main gets one more commit), "now" (the same commit), "ahead" (HEAD gets
    one local commit, origin/main stays), "diverged" (origin/main and HEAD each get a commit the other lacks) or
    "stable-behind" (origin/stable stays at HEAD, and origin/main gets one more commit). Every relation but
    "stable-behind" sets origin/stable to origin/main's tip, so the ref the install follows is read in each case, and a
    control proves the followed-ref compare rather than its absence. (The "behind" checkout's origin/stable moves to
    origin/main's tip, so the ref it follows is the one that is behind.)"""
    os.makedirs(RPR, exist_ok=True)
    origin, seed = folder + "-origin.git", folder + "-seed"
    _rpr_git(RPR, "init", "-q", "--bare", "-b", "main", origin)
    os.makedirs(os.path.join(seed, "hooks"), exist_ok=True)
    _rpr_git(seed, "init", "-q", "-b", "main", ".")
    _rpr_git(seed, "remote", "add", "origin", origin)
    copy_guard_family(os.path.join(seed, "hooks"))
    write(os.path.join(seed, "merge", "merge.py"), RPR_TOOL_V1)
    _rpr_git(seed, "add", "-A")
    _rpr_git(seed, "commit", "-q", "-m", "the shared checkout's tool")
    _rpr_git(seed, "push", "-q", "origin", "main")
    if relation in ("now", "ahead"):  # origin/stable is origin/main's first commit, the one the clone starts from
        _rpr_git(seed, "push", "-q", "origin", "main:refs/heads/stable")
    _rpr_git(RPR, "clone", "-q", origin, folder)
    if relation in ("behind", "diverged", "stable-behind"):
        if relation == "stable-behind":  # origin/stable stays on the first commit, the one HEAD holds
            _rpr_git(seed, "push", "-q", "origin", "main:refs/heads/stable")
        write(os.path.join(seed, "merge", "merge.py"), RPR_TOOL_V2)
        _rpr_git(seed, "add", "-A")
        _rpr_git(seed, "commit", "-q", "-m", "the tool moves on")
        _rpr_git(seed, "push", "-q", "origin", "main")
        if relation in ("behind", "diverged"):  # the install follows origin/stable, so this checkout's stable is main's new tip
            _rpr_git(seed, "push", "-q", "origin", "main:refs/heads/stable")
        _rpr_git(folder, "fetch", "-q", "origin")
    if relation in ("ahead", "diverged"):
        write(os.path.join(folder, "merge", "merge.py"), RPR_TOOL_V3)
        _rpr_git(folder, "add", "-A")
        _rpr_git(folder, "commit", "-q", "-m", "a local change to the tool")
    head, main = _rpr_git(folder, "rev-parse", "HEAD"), _rpr_git(folder, "rev-parse", "origin/main")

    def ancestor(a, b):
        return run_vcs(folder, "merge-base", "--is-ancestor", a, b).returncode == 0
    if relation in ("behind", "now", "ahead", "diverged"):  # scope before subject: the ref the install follows is read as main's tip
        _rpr_need(_rpr_git(folder, "rev-parse", "origin/stable") == main, "the %r checkout's origin/stable is not origin/main" % relation)
    stable_behind = (relation == "stable-behind" and head == _rpr_git(folder, "rev-parse", "origin/stable")
                     and ancestor("HEAD", "origin/main") and head != main)
    shape = {"stable-behind": stable_behind, "behind": ancestor("HEAD", "origin/main") and head != main,
             "now": head == main,
             "ahead": ancestor("origin/main", "HEAD") and head != main,
             "diverged": not ancestor("HEAD", "origin/main") and not ancestor("origin/main", "HEAD")}
    _rpr_need(shape[relation], "the shared checkout %r does not stand %r to origin/main" % (folder, relation))
    _rpr_need(os.path.isfile(os.path.join(folder, "hooks", "guard.py")), "the shared checkout holds no guard copy")
    # Scope before subject: the merge tool the guard loads from this checkout is this checkout's own stand-in.
    probe = "import sys; sys.path.insert(0, %r); import guard_merge; print(guard_merge.merge_module().__file__)" % (
        os.path.join(folder, "hooks"))
    loaded = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, cwd=folder, timeout=120)
    _rpr_need(os.path.realpath(loaded.stdout.strip()) == os.path.realpath(os.path.join(folder, "merge", "merge.py")),
              "the guard copy in %r loads %r, not its own merge tool: %s" % (folder, loaded.stdout.strip(),
                                                                             loaded.stderr.strip()[-200:]))


def _build_shared_behind():
    _rpr_shared_checkout(RPR_SHARED_BEHIND, "behind")


def _build_shared_now():
    _rpr_shared_checkout(RPR_SHARED_NOW, "now")


def _build_shared_ahead():
    _rpr_shared_checkout(RPR_SHARED_AHEAD, "ahead")


def _build_shared_diverged():
    _rpr_shared_checkout(RPR_SHARED_DIVERGED, "diverged")


lazy_fixture([RPR_SHARED_GUARD], _build_shared_behind)
lazy_fixture([RPR_SHARED_NOW_GUARD], _build_shared_now)
lazy_fixture([RPR_SHARED_AHEAD_GUARD], _build_shared_ahead)
lazy_fixture([RPR_SHARED_DIVERGED_GUARD], _build_shared_diverged)


def _build_shared_stable_behind():
    _rpr_shared_checkout(RPR_SHARED_STABLE_BEHIND, "stable-behind")


lazy_fixture([RPR_SHARED_STABLE_BEHIND_GUARD], _build_shared_stable_behind)
# RE-POINTED (owner, 14:27 CST Nov 25, "(b) Stay on stable + a PR check": "this is approved"). The install follows origin/stable,
# not origin/main, so this checkout's origin/stable is pushed at main's tip: HEAD is behind the ref it follows, and the cause holds.
add("records-page-ready: a read that fails in a merge tool behind origin/main names that cause and the reinstall",
    "deny", rule=RPR_RULE, tool="Bash", cwd=RPR_REPO, env_path=_rpr_env(GHREADY_STALE), config=MERGECFG,
    carries=RPR_SHARED_CAUSE, lacks=RPR_SHARED_LACKS, guard=RPR_SHARED_GUARD, command="gh pr ready 12", env=RPR_SHARED_ENV)
# The reason names the ref the check compares, not origin/main: the install follows origin/stable, and this checkout's stable is behind.
add("records-page-ready: a merge tool behind the ref it follows names that ref in the cause",
    "deny", rule=RPR_RULE, tool="Bash", cwd=RPR_REPO, env_path=_rpr_env(GHREADY_STALE), config=MERGECFG,
    carries=("behind origin/stable",), guard=RPR_SHARED_GUARD, command="gh pr ready 12", env=RPR_SHARED_ENV)
add("records-page-ready: a merge tool behind origin/main gets no remedy that writes in the shared checkout",
    "deny", rule=RPR_RULE, tool="Bash", cwd=RPR_REPO, env_path=_rpr_env(GHREADY_STALE), config=MERGECFG,
    carries=("behind origin/",), lacks=RPR_SHARED_WRITE, guard=RPR_SHARED_GUARD, command="gh pr ready 12", env=RPR_SHARED_ENV)
add("records-page-ready: a read that fails in a merge tool ahead of origin/main names no stale cause",
    "deny", rule=RPR_RULE, tool="Bash", cwd=RPR_REPO, env_path=_rpr_env(GHREADY_STALE), config=MERGECFG,
    carries=("unknown",), lacks=RPR_SHARED_NO_STALE, guard=RPR_SHARED_AHEAD_GUARD, command="gh pr ready 12", env=RPR_SHARED_ENV)
add("records-page-ready: a read that fails in a merge tool diverged from origin/main names no stale cause",
    "deny", rule=RPR_RULE, tool="Bash", cwd=RPR_REPO, env_path=_rpr_env(GHREADY_STALE), config=MERGECFG,
    carries=("unknown",), lacks=RPR_SHARED_NO_STALE, guard=RPR_SHARED_DIVERGED_GUARD, command="gh pr ready 12", env=RPR_SHARED_ENV)
add("records-page-ready: a read that fails in a merge tool at origin/main keeps the retry remedy",
    "deny", rule=RPR_RULE, tool="Bash", cwd=RPR_REPO, env_path=_rpr_env(GHREADY_STALE), config=MERGECFG,
    carries=("retry when the read works",), lacks=("behind origin/",), guard=RPR_SHARED_NOW_GUARD,
    command="gh pr ready 12", env=RPR_SHARED_ENV)
# T3. The installed copy stands at origin/stable, and origin/main is one commit past it. The reinstall would land on the same
# commit, so the behind cause and its reinstall remedy are wrong here: the read's failure keeps the plain unknown reason.
add("records-page-ready: a read that fails in a merge tool at origin/stable, with origin/main ahead, names no behind cause",
    "deny", rule=RPR_RULE, tool="Bash", cwd=RPR_REPO, env_path=_rpr_env(GHREADY_STALE), config=MERGECFG,
    carries=("unknown",), lacks=RPR_SHARED_NO_STALE, guard=RPR_SHARED_STABLE_BEHIND_GUARD, command="gh pr ready 12",
    env=RPR_SHARED_ENV)


def _rpr_no_read(tool_input):
    """An MCP update that marks nothing ready (a title edit, or a close) is allowed, and starts no gh call."""
    if os.path.exists(RPR_COUNT):
        os.remove(RPR_COUNT)
    case = {"raw": None, "tool": "mcp__github__update_pull_request", "cwd": RPR_REPO, "session": None,
            "env_path": _rpr_env(GHREADY_COUNT), "config": MERGECFG, "tool_input": tool_input,
            "transcript": None, "agent_id": None, "agent_type": None, "event": None, "stop_active": False,
            "no_root": False, "max_seconds": None, "env": None, "temp": None, "guard": None, "silent": False}
    got, reason = decide(case)
    calls = open(RPR_COUNT, encoding="utf-8").read().splitlines() if os.path.exists(RPR_COUNT) else []
    if got != "allow":
        return False, "want allow, got %s: %s" % (got, reason[:110])
    if calls:
        return False, "%d gh call(s) for a call that marks nothing ready" % len(calls)
    return True, "allowed, no gh call"


def rpr_title_only_case():
    return _rpr_no_read({"owner": "y", "repo": "x", "pullNumber": 12, "title": "A new title"})


def rpr_closed_case():
    return _rpr_no_read({"owner": "y", "repo": "x", "pullNumber": 12, "state": "closed"})


# =========================================================================== 5c. the records page
