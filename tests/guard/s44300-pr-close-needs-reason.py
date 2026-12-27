# section 44300
FAMILY = "pr-close-needs-reason"
# Rule pr-close-needs-reason (decision pr-close-needs-reason). A call that closes a pull request unmerged passes when its own
# literal `--comment` holds a status line, or when the newest status line in the pull request's comments is one. The status
# line forms are the merge tool's STATUS_POINTERS, read the way sort_status_pointer reads them. A failed read, or a merge tool
# that cannot load, refuses.
#
# THE SEAM. The guard reads `issues/<n>/comments` (every page) for the comments, and, for the `issues` forms only,
# `issues/<n>`, whose `pull_request` key tells a pull request from an issue. make_fake_gh answers both (its `comments=` and
# `issues=` options, section 442). PCNR_COUNT is the call log.

PCNR_RULE = "pr-close-needs-reason"
PCNR_DIR = os.path.join(ROOT, "pr-close")
PCNR_GH = os.path.join(PCNR_DIR, "gh")                # the comments of the table below
PCNR_BROKEN = os.path.join(PCNR_DIR, "gh-broken")     # every read answers text that is not JSON
PCNR_NOREAD = os.path.join(PCNR_DIR, "gh-no-comments")  # `issues/<n>` answers, the comments read fails with 500
PCNR_COUNT = os.path.join(PCNR_DIR, "gh-calls.log")
PCNR_CLOSE_JSON = os.path.join(PCNR_DIR, "close.json")
PCNR_BODY_JSON = os.path.join(PCNR_DIR, "body.json")
PCNR_ENV = {"GH_REPO": None, "CLAUDE_CODE_REMOTE": None}
PCNR_PR_TOOL = "mcp__github__update_pull_request"
PCNR_ISSUE_TOOL = "mcp__github__issue_write"
# The refusal names the three forms and never the close command.
PCNR_FORMS = ("Replaced by #", "Merged in #", "Dead end:")
PCNR_NOT_NAMED = ("gh pr close", "gh issue close", "state=closed")


def _pcnr_marker():
    """The merge tool's REPLACED_MARKER, read from its source, so the reopen comment here is the one the tool posts."""
    with open(os.path.join(REPO, "merge", "merge.py"), encoding="utf-8") as handle:
        return re.search(r'^REPLACED_MARKER = "([^"]*)"', handle.read(), re.M).group(1)


PCNR_REOPEN = _pcnr_marker() + "\nDropped from the batch of #9, so this lane is reopened by the tool."
# number -> its comments, oldest first. The fake gives 2 comments a page, so 31 and 32 put their newest comment on page 3.
PCNR_COMMENTS = {
    "12": [],
    "13": ["Closing this one, it did not work out."],
    "14": ["Dead end:"],
    "15": ["I think Dead end: no, on reflection"],
    "16": ["Replaced by #9, which carries this work.", PCNR_REOPEN],
    "17": ["Dead end: <why>"],
    "21": ["Dead end: the design was rejected."],
    "22": ["Replaced by #9, which carries this work."],
    "23": ["Merged in #7 as 1a2b3c4d5."],
    "24": ["A summary.\n\nDead end: the owner dropped the feature."],
    "25": ["Dead end: rejected.", "Thanks for the look."],
    "26": ["Replaced by #9, which carries this work.", PCNR_REOPEN, "Dead end: the second try was dropped."],
    "31": ["one", "two", "three", "four", "Dead end: found on the third page."],
    "32": ["Dead end: the first try.", "two", "three", "four", PCNR_REOPEN],
}
PCNR_ISSUES = dict({number: "pr" for number in PCNR_COMMENTS}, **{"7": "issue"})


def _build_pcnr():
    make_fake_gh(PCNR_GH, "main", comments=PCNR_COMMENTS, issues=PCNR_ISSUES, page_cap=2, count_file=PCNR_COUNT)
    make_fake_gh(PCNR_BROKEN, "main", broken=True)
    make_fake_gh(PCNR_NOREAD, "main", comments="server", issues=PCNR_ISSUES)
    write(PCNR_CLOSE_JSON, json.dumps({"state": "closed"}))
    write(PCNR_BODY_JSON, json.dumps({"body": "the new summary"}))


lazy_fixture([PCNR_GH, PCNR_BROKEN, PCNR_NOREAD, PCNR_CLOSE_JSON, PCNR_BODY_JSON], _build_pcnr)


def _pcnr_expect(expected, says=()):
    return dict(rule=PCNR_RULE, carries=PCNR_FORMS + says, lacks=PCNR_NOT_NAMED) if expected == "deny" else {}


def pcnr_bash(name, command, expected, fake=PCNR_GH, cwd=RPR_NOSEL, says=()):
    sh("pr-close-needs-reason: " + name, command, expected, cwd=cwd, env_path=_rpr_env(fake), env=PCNR_ENV, config=MERGECFG,
       **_pcnr_expect(expected, says))


def pcnr_mcp(name, expected, tool, fake=PCNR_GH, **tool_input):
    add("pr-close-needs-reason: " + name, expected, tool=tool, cwd=RPR_NOSEL, env_path=_rpr_env(fake), env=PCNR_ENV,
        config=MERGECFG, **_pcnr_expect(expected), **tool_input)


# (what the form is, the command that closes the pull request numbered {n}, with no reason of its own)
PCNR_BASH = (
    ("gh pr close", "gh pr close {n}"),
    ("gh pr close --delete-branch", "gh pr close {n} --delete-branch"),
    ("gh issue close", "gh issue close {n}"),
    ("gh api PATCH pulls", "gh api -X PATCH repos/y/x/pulls/{n} -f state=closed"),
    ("gh api --method=PATCH pulls with -F", "gh api --method=PATCH /repos/y/x/pulls/{n} -F state=closed"),
    ("gh api PATCH issues", "gh api -XPATCH repos/y/x/issues/{n} -f state=closed"),
    ("gh api PATCH pulls with an --input file", "gh api -X PATCH repos/y/x/pulls/{n} --input " + slash(PCNR_CLOSE_JSON)),
    ("gh api PATCH issues with an --input file", "gh api -X PATCH repos/y/x/issues/{n} --input " + slash(PCNR_CLOSE_JSON)),
)


def pcnr_mcp_forms(number):
    """(what the form is, the connector tool, its input) of each connector close of `number`."""
    return (("the connector update_pull_request", PCNR_PR_TOOL,
             {"owner": "y", "repo": "x", "pullNumber": number, "state": "closed"}),
            ("the connector issue_write", PCNR_ISSUE_TOOL,
             {"method": "update", "owner": "y", "repo": "x", "issue_number": number, "state": "closed"}))


# REFUSED, every route, on a pull request with no comment at all: each is allowed on the old code.
for _what, _command in PCNR_BASH:
    pcnr_bash("%s of a pull request with no comment is refused" % _what, _command.format(n=12), "deny")
    pcnr_bash("%s when the reads fail is refused" % _what, _command.format(n=21), "deny", fake=PCNR_BROKEN)
    pcnr_bash("%s of a pull request whose comments hold a reason is allowed" % _what, _command.format(n=21), "allow")
for _what, _tool, _input in pcnr_mcp_forms(12):
    pcnr_mcp("%s closing a pull request with no comment is refused" % _what, "deny", _tool, **_input)
for _what, _tool, _input in pcnr_mcp_forms(21):
    pcnr_mcp("%s when the reads fail is refused" % _what, "deny", _tool, fake=PCNR_BROKEN, **_input)
    pcnr_mcp("%s closing a pull request whose comments hold a reason is allowed" % _what, "allow", _tool, **_input)
pcnr_bash("a comments read that fails, after the issue read passed, refuses", "gh issue close 21", "deny", fake=PCNR_NOREAD)

# The comments decide: the newest status line, on any page.
for _number, _what in ((13, "free words"), (14, "a bare `Dead end:`"), (15, "a form in the middle of a line"),
                       (16, "a reason that a later reopen comment cancels"),
                       (17, "the printed `Dead end: <why>` placeholder"), (32, "a reason cancelled by a reopen on the third page")):
    pcnr_bash("gh pr close of a pull request whose comments hold %s is refused" % _what, "gh pr close %d" % _number, "deny")
for _number, _what in ((22, "Replaced by"), (23, "Merged in"), (24, "Dead end on a later line"),
                       (25, "a reason and a later plain comment"), (26, "a new reason after a reopen"),
                       (31, "a reason on the third page")):
    pcnr_bash("gh pr close of a pull request whose comments hold %s is allowed" % _what, "gh pr close %d" % _number, "allow")
pcnr_bash("gh pr close by URL of a pull request whose comments hold a reason is allowed",
          "gh pr close https://github.com/y/x/pull/21", "allow")
pcnr_bash("gh pr close by branch name with no reason is refused", "gh pr close feat", "deny")
pcnr_bash("gh pr close with no selector and no reason is refused", "gh pr close", "deny")
pcnr_bash("a chained close is judged", "cd /tmp && gh pr close 12", "deny")
pcnr_bash("the second close of a chain is judged when the first names its reason",
          'gh pr close 21 --comment "Dead end: x" && gh pr close 12', "deny")

# THE CALL'S OWN COMMENT. A readable literal line passes with no comment on the pull request, and when the reads fail.
for _what, _flags in (("--comment with Dead end", '--comment "Dead end: rejected"'), ("-c with Replaced by", '-c "Replaced by #9"'),
                      ("--comment= with Merged in", '--comment="Merged in #7"'),
                      ("a two-line --comment", '--comment "A summary.\nDead end: rejected"')):
    pcnr_bash("gh pr close %s is allowed" % _what, "gh pr close 12 " + _flags, "allow")
pcnr_bash("gh issue close of a pull request with a reason in --comment is allowed", 'gh issue close 12 --comment "Dead end: x"', "allow")
pcnr_bash("gh pr close with a reason in --comment needs no read, so failed reads allow it",
          'gh pr close 12 -c "Dead end: rejected"', "allow", fake=PCNR_BROKEN)
for _what, _flags in (("free words", '--comment "closing"'), ("a bare `Dead end:`", '--comment "Dead end:"'),
                      ("`Dead end:` and only spaces", '--comment "Dead end:   "'),
                      ("`Replaced by` with no number", '-c "Replaced by the other one"'),
                      ("a variable", '--comment "$REASON"'),
                      ("the placeholder `Dead end: <why>`", '-c "Dead end: <why>"'),
                      ("a later --comment that replaces the reason", '-c "Dead end: x" -c "bye"')):
    pcnr_bash("gh pr close with a comment of %s is refused" % _what, "gh pr close 12 " + _flags, "deny")

# A ROUTE WHOSE REPO IS A VARIABLE names no repo the guard can read. 21 holds a reason in the folder's own repo, so a read
# of that repo would allow it.
for _what, _command in (
        ("pulls/ under one variable for OWNER/NAME", "REPO=o/r; gh api -X PATCH repos/${REPO}/pulls/21 -f state=closed"),
        ("issues/ under one variable for OWNER/NAME", "REPO=o/r; gh api -X PATCH repos/${REPO}/issues/21 -f state=closed"),
        ("a quoted pulls/ with a variable repo and number", 'gh api -X PATCH "repos/$REPO/pulls/$n" -f state=closed'),
        ("a quoted issues/ with a variable repo and number", 'gh api -X PATCH "repos/$REPO/issues/$n" -f state=closed')):
    pcnr_bash("a close by %s is refused" % _what, _command, "deny")

# THE REFUSAL names the way out of the two calls a reason comment alone does not fix.
pcnr_bash("a comment and a close chained in one call are refused, and told to use a separate call",
          "gh pr comment 12 --body 'Dead end: x' && gh pr close 12", "deny", says=("separate call",))
pcnr_bash("a close whose number is a variable is refused, and told to write the number",
          "for n in 1 2; do gh pr close $n; done", "deny", says=("write the number",))

# GRAPHQL names no pull request number, so a close by it is refused.
for _what, _query in (("closePullRequest", 'mutation { closePullRequest(input: {pullRequestId: "PR_kw1"}) { clientMutationId } }'),
                      ("updatePullRequest to CLOSED",
                       'mutation { updatePullRequest(input: {pullRequestId: "PR_kw1", state: CLOSED}) { clientMutationId } }')):
    pcnr_bash("gh api graphql %s is refused" % _what, "gh api graphql -f query='%s'" % _query, "deny")
pcnr_bash("gh api graphql updatePullRequest of the body is allowed",
          "gh api graphql -f query='mutation { updatePullRequest(input: {pullRequestId: \"PR_kw1\", body: \"x\"}) { clientMutationId } }'",
          "allow")

# NOT A CLOSE, or not a pull request. Each is judged where a close would be refused.
for _what, _command in (
        ("a PATCH of the body only", "gh api -X PATCH repos/y/x/pulls/12 -f body=x"),
        ("a PATCH with a body-only --input file", "gh api -X PATCH repos/y/x/pulls/12 --input " + slash(PCNR_BODY_JSON)),
        ("a PATCH that reopens", "gh api -X PATCH repos/y/x/pulls/12 -f state=open"),
        ("gh pr reopen", "gh pr reopen 12"),
        ("a GET of the pull request", "gh api repos/y/x/pulls/12"),
        ("a list of closed pull requests", "gh api -X GET repos/y/x/pulls -f state=closed"),
        ("gh pr view", "gh pr view 12"),
        ("the merge tool", "merge 12 --confirm"),
        ("gh issue close of a real issue", "gh issue close 7"),
        ("a PATCH that closes a real issue", "gh api -X PATCH repos/y/x/issues/7 -f state=closed")):
    pcnr_bash("%s is allowed" % _what, _command, "allow")
for _what, _command in (("quoted", 'echo "gh pr close 12"'), ("in a heredoc", "cat <<'EOF'\ngh pr close 12\nEOF"),
                        ("in a commit message", VCS + ' commit -m "why gh pr close 12 is refused"')):
    pcnr_bash("a close command %s is text, and is allowed" % _what, _command, "allow", cwd=NOGIT)
pcnr_mcp("the connector update_pull_request of the body is allowed", "allow", PCNR_PR_TOOL,
         owner="y", repo="x", pullNumber=12, body="x")
pcnr_mcp("the connector update_pull_request that reopens is allowed", "allow", PCNR_PR_TOOL,
         owner="y", repo="x", pullNumber=12, state="open")
pcnr_mcp("the connector issue_write closing a real issue is allowed", "allow", PCNR_ISSUE_TOOL,
         method="update", owner="y", repo="x", issue_number=7, state="closed")


def _pcnr_run(command):
    """(verdict, reason, the argv of each gh call) of one Bash call on PCNR_GH."""
    materialize(PCNR_GH)
    materialize(RPR_NOSEL)
    if os.path.exists(PCNR_COUNT):
        os.remove(PCNR_COUNT)
    case = _rr_case(command, RPR_NOSEL, _rpr_env(PCNR_GH))
    case["env"], case["config"] = PCNR_ENV, MERGECFG
    got, reason = decide(case)
    rows = []
    if os.path.exists(PCNR_COUNT):
        with open(PCNR_COUNT, encoding="utf-8") as log:
            rows = [json.loads(line) for line in log if line.strip()]
    return got, reason, rows


def pcnr_repo_case():
    """A close of a named repo's pull request reads that repo's comments. Why: the folder's own pull request of the same
    number may hold a reason that the closed one lacks."""
    for command in ("gh pr close 12 -R o/r", "GH_REPO=o/r gh pr close 12", "gh pr close https://github.com/o/r/pull/12"):
        got, _reason, rows = _pcnr_run(command)
        if got != "deny":
            return False, "%s is %s, want deny before its read is checked" % (command, got)
        routes = [token for row in rows for token in row if "issues/12/comments" in token]
        if not routes or not all(route.startswith("repos/o/r/") for route in routes):
            return False, "%s read %s, want repos/o/r/issues/12/comments" % (command, routes or "no comments")
    return True, "a close of a named repo's pull request reads that repo's comments"


def pcnr_quiet_case():
    """A call that closes nothing reads nothing."""
    materialize(PCNR_BODY_JSON)
    for command in ("gh pr view 12", "gh pr reopen 12", "gh api -X PATCH repos/y/x/pulls/12 -f body=x",
                    "gh api repos/y/x/pulls/12", "gh pr list --state closed", 'echo "gh pr close 12"',
                    'gh api -X PATCH "repos/$REPO/pulls/$n" -f body=x', "gh api repos/${REPO}/issues/12"):
        got, reason, rows = _pcnr_run(command)
        if got != "allow" or rows:
            return False, "%s is %s with %d gh call(s), want allow and none: %s" % (command, got, len(rows), reason[:80])
    return True, "a call that closes nothing is allowed and reads nothing"


def pcnr_no_tool_case():
    """With no merge tool to load, neither a comment nor the reads can be judged, so a close is refused and a view passes.
    The guard is copied where no `merge/` is beside it, as merge_tool_missing_case does."""
    folder = os.path.join(ROOT, "pr-close-no-tool")
    os.makedirs(os.path.join(folder, "cfg"), exist_ok=True)
    copy = os.path.join(folder, "hooks", "guard.py")
    os.makedirs(os.path.dirname(copy), exist_ok=True)
    copy_guard_family(os.path.dirname(copy))
    materialize(PCNR_GH)
    env = dict(os.environ)
    for name in PCNR_ENV:
        env.pop(name, None)
    env["CLAUDE_CONFIG_DIR"] = os.path.join(folder, "cfg")
    env["PATH"] = _rpr_env(PCNR_GH)

    def run(command):
        return subprocess.run(guard_start(copy), input=json.dumps({"tool_name": "Bash", "cwd": NOGIT, "tool_input": {
            "command": command}}), capture_output=True, text=True, env=env, timeout=60).stdout

    for command in ("gh pr close 21", 'gh pr close 12 --comment "Dead end: x"'):
        out = run(command)
        if '"deny"' not in out or PCNR_RULE not in out:
            return False, "%s with no merge tool: want a deny by %s, got %r" % (command, PCNR_RULE, out[:120])
    out = run("gh pr view 12")
    if '"deny"' in out:
        return False, "gh pr view with no merge tool is refused: %r" % out[:120]
    return True, "with no merge tool a close is refused and a view passes"


def pcnr_override_case():
    """The owner types `override` after a refused close: the next close passes once, then the one after it is refused."""
    materialize(PCNR_GH)
    materialize(RPR_NOSEL)
    session, notes = "pcnr-override", []

    def close(seconds):
        return ov_call("Bash", {"command": "gh pr close 12"}, RPR_NOSEL, MERGECFG, session, seconds, env=PCNR_ENV,
                       env_path=_rpr_env(PCNR_GH))

    def typed_then_close(seconds):
        notes.append(ov_type(MERGECFG, session, "override", seconds - 1))
        return close(seconds)

    ok, why = ov_story([
        ("with no override", lambda: close(0), "deny", PCNR_RULE),
        ("the first close after the owner's override", lambda: typed_then_close(60), "allow", PCNR_RULE),
        ("the close after the one act", lambda: close(120), "deny", PCNR_RULE),
    ])
    if not ok:
        return False, "; ".join([why] + [note for note in notes if note])
    return True, "refused, allowed once after the owner's override, then refused again"


for _label, _check in (("a close of a named repo's pull request reads that repo's comments", pcnr_repo_case),
                       ("a call that closes nothing reads nothing", pcnr_quiet_case),
                       ("with no merge tool a close is refused and a view passes", pcnr_no_tool_case),
                       ("a one-act override lifts a refused close once", pcnr_override_case)):
    _label = "pr-close-needs-reason: " + _label
    LOG_FAMILY[_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((_label, _check),)


# A BRANCH DELETE closes each open pull request whose head or base is that branch (step pr-close-branch-delete).
PCNB_REPO = os.path.join(PCNR_DIR, "branch-delete-repo")  # origin is github.com/y/x
PCNB_GH = os.path.join(PCNR_DIR, "gh-branches")
PCNB_NOLIST = os.path.join(PCNR_DIR, "gh-branches-no-list")  # the open pull request list is a server error
PCNB_ROWS = (
    {"number": 40, "head": "a" * 40, "ref": "lane/open"},
    {"number": 41, "head": "b" * 40, "ref": "lane/reason"},
    {"number": 42, "head": "c" * 40, "ref": "lane/top", "base": "lane/stack"},
    {"number": 43, "head": "d" * 40, "ref": "lane/forked", "head_repo": "z/x"},
    {"number": 44, "head": "e" * 40, "ref": "lane/shut", "state": "closed"},
)
PCNB_COMMENTS = {"12": [], "40": [], "41": ["Dead end: the design was rejected."], "42": [], "43": [], "44": []}


def _build_pcnb():
    make_fake_gh(PCNB_GH, "main", others=PCNB_ROWS, comments=PCNB_COMMENTS, repo_name="y/x", count_file=PCNR_COUNT)
    make_fake_gh(PCNB_NOLIST, "main", broken=True)
    make_repo(PCNB_REPO, {"README.md": "x\n"})
    run_vcs(PCNB_REPO, "remote", "add", "origin", "https://github.com/y/x.git")
    run_vcs(PCNB_REPO, "checkout", "-q", "-b", "lane/work")  # off the default branch, where force-push is silent


lazy_fixture([PCNB_REPO, PCNB_GH, PCNB_NOLIST], _build_pcnb)

# (what the form is, the command that deletes the branch {b} of github.com/y/x)
PCNB_FORMS = (
    ("git push --delete", VCS + " push origin --delete {b}"),
    ("git push -d", VCS + " push -d origin {b}"),
    ("git push of an empty source", VCS + " push origin :{b}"),
    ("git push of an empty source and a full ref", VCS + " push origin :refs/heads/{b}"),
    ("git push by URL", VCS + " push https://github.com/y/x.git --delete {b}"),
    ("git push after a cd", "cd " + slash(PCNB_REPO) + " && " + VCS + " push origin --delete {b}"),
    ("gh api DELETE of the ref", "gh api -X DELETE repos/y/x/git/refs/heads/{b}"),
)


def pcnb_bash(name, command, expected, fake=PCNB_GH, says=()):
    pcnr_bash(name, command, expected, fake=fake, cwd=PCNB_REPO, says=says)


for _what, _command in PCNB_FORMS:
    pcnb_bash("%s of the head of a pull request with no reason is refused" % _what, _command.format(b="lane/open"), "deny")
    pcnb_bash("%s of the head of a pull request with a reason is allowed" % _what, _command.format(b="lane/reason"), "allow")
    pcnb_bash("%s when the reads fail is refused" % _what, _command.format(b="lane/reason"), "deny", fake=PCNB_NOLIST)
for _branch, _what, _expected in (
        ("lane/stack", "the base of an open pull request with no reason", "deny"),
        ("lane/none", "a branch with no pull request", "allow"),
        ("lane/shut", "the head of a closed pull request", "allow"),
        ("lane/forked", "a branch that only a fork's pull request is named after", "allow")):
    pcnb_bash("a delete of %s is %s" % (_what, "refused" if _expected == "deny" else "allowed"),
              VCS + " push origin --delete " + _branch, _expected)
pcnb_bash("a delete of two branches is refused for the second", VCS + " push origin --delete lane/reason lane/open", "deny")
pcnb_bash("a delete of a branch that is a variable is refused", VCS + " push origin --delete $b", "deny",
          says=("write the branch",))
pcnb_bash("a delete of a tag ref is allowed", VCS + " push origin :refs/tags/v1", "allow")
pcnb_bash("a dry-run delete is allowed", VCS + " push --dry-run origin --delete lane/open", "allow")
pcnb_bash("a push that deletes nothing is allowed", VCS + " push origin lane/open", "allow")
pcnb_bash("a delete on a local-path remote is allowed", VCS + " push " + slash(PCNR_DIR) + " --delete lane/open", "allow")
pcnb_bash("gh api graphql deleteRef is refused",
          "gh api graphql -f query='mutation { deleteRef(input: {refId: \"REF_kw1\"}) { clientMutationId } }'", "deny")
pcnb_bash("a delete quoted as text is allowed", 'echo "' + VCS + ' push origin --delete lane/open"', "allow")

# Only a GitHub remote holds pull requests; a delete whose branches the call does not spell is unread.
for _what, _url in (("a gitlab URL", "https://gitlab.com/o/n.git"), ("an scp path on another host", "git@myserver:/srv/git/app.git")):
    pcnb_bash("a delete on %s is allowed" % _what, VCS + " push " + _url + " --delete lane/open", "allow", fake=PCNB_NOLIST)
for _what, _url in (("an scp github.com URL", "git@github.com:y/x.git"),
                    ("the cloud proxy URL", "http://local_proxy@127.0.0.1:4100/git/y/x")):
    pcnb_bash("a delete on %s is judged" % _what, VCS + " push " + _url + " --delete lane/open", "deny")
for _what, _command in (
        ("a delete of an xargs placeholder", "echo lane/open | xargs -I{} " + VCS + " push origin --delete {}"),
        ("a shortened delete flag", VCS + " push origin --del lane/open"),
        ("an empty source and a heads/ ref", VCS + " push origin :heads/lane/open")):
    pcnb_bash("%s is refused" % _what, _command, "deny")

for _what, _command in (
        ("a branch-less delete fed by xargs", "echo lane/open | xargs " + VCS + " push origin --delete"),
        ("a delete of an xargs placeholder named %", "echo lane/open | xargs -I % " + VCS + " push origin --delete %"),
        ("a delete fed by xargs with no remote", "echo origin lane/open | xargs " + VCS + " push --delete"),
        ("a delete on an ssh alias of github", VCS + " push git@github-work:y/x.git --delete lane/open")):
    pcnb_bash("%s is refused" % _what, _command, "deny")
