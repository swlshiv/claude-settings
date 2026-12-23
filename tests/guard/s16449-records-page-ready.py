# section 16449
FAMILY = "records-page-ready"
#
# `records-page-ready`. A stale records page refuses no ready mark: CI writes the page (decision records-index-at-merge).
# The fixture below also serves the sections that load it with materialize(RPR).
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
    make_fake_gh(GHREADY_HANG, "main", delay_s=75, **stale)  # outlasts the read the short-budget copy allows (about 20 s, RPR_SHORT_GUARD)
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


def rpr_bash(name, command, expected, fake, cwd=RPR_REPO, tool="Bash"):
    sh(name, command, expected, tool=tool, cwd=cwd, env_path=_rpr_env(fake), config=MERGECFG)


def rpr_mcp(name, expected, fake, cwd=RPR_REPO, **tool_input):
    add(name, expected, tool="mcp__github__update_pull_request", cwd=cwd, env_path=_rpr_env(fake), config=MERGECFG,
        **tool_input)


# No transcript in these cases, so rule ready-mcp-mark-guard judges none of them.
rpr_mcp("records-page-ready: MCP draft false on a stale page is allowed", "allow", GHREADY_NAMED,
        owner="y", repo="x", pullNumber=12, draft=False)
rpr_bash("records-page-ready: gh pr ready 12 on a stale page is allowed", "gh pr ready 12", "allow", GHREADY_STALE)
rpr_bash("records-page-ready: gh pr ready 12 on a current page is allowed (control)", "gh pr ready 12", "allow",
         GHREADY_CURRENT)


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
