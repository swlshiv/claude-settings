# section 43400
FAMILY = "red-run"  # the push check on test commits (rule red-run, decision red-run-trailer-on-test-commits)

# A Bash `git push` is refused when a commit the push sends adds lines to a test path and carries no valid
# Red-run trailer. A valid trailer is `Red-run: <command> -> <N> failed on <sha>` (N 1 or more, sha 7 or more hex
# digits) or `Red-run: none: <reason>`. A refusal names only acts the guard allows: no force push, except the lease
# push that a rewritten branch is told to run (rr_rewritten_remedy_case). The check runs one `git log` per push and no diff.
RR_RULE = "red-run"
RR_TEST = "hooks/test_x.py"
RR_TEST_TEXT = "def test_x():\n    assert 1 == 1\n"
RR_SUBJECT = "add hooks/test_x.py"
RR_BASE = {"a.txt": "base\n"}
RR_RED_LINE = "Red-run: python3 -m pytest x -> 1 failed on abc1234"
RR_NONE_LINE = "Red-run: none: x"
RR_PAREN_LINE = "Red-run: none (x)"
RR_ZERO_LINE = "Red-run: pytest x -> 0 failed on abc1234"
RR_NOARROW_LINE = "Red-run: pytest x failed"
RR_SHORTSHA_LINE = "Red-run: pytest x -> 1 failed on abc12"
# The acts a refusal must never name: the replacement route of the old CLI remedy, which needs a branch switch,
# a cherry-pick and a replacement pull request, and a force push (the lease push of a rewritten branch is the one
# exception, rr_rewritten_remedy_case).
RR_REMEDY_LACKS = ("git switch", "cherry-pick", "replacement PR", "--force")

RRROOT = os.path.join(ROOT, "redrun")                  # one folder per run, under the run folder
RR_PLAIN = os.path.join(RRROOT, "rr-plain")            # topic: an unpushed commit adding hooks/test_x.py, no trailer
RR_RED = os.path.join(RRROOT, "rr-red")                # the same commit, with a valid red-run line
RR_NONE = os.path.join(RRROOT, "rr-none")              # the same commit, with `none: x`
RR_PAREN = os.path.join(RRROOT, "rr-paren")            # the same commit, with `none (x)`
RR_ZERO = os.path.join(RRROOT, "rr-zero")              # the same commit, with a zero count
RR_NOARROW = os.path.join(RRROOT, "rr-noarrow")        # the same commit, with no arrow and no sha
RR_SHORTSHA = os.path.join(RRROOT, "rr-shortsha")      # the same commit, with a five-digit sha
RR_COMMENT = os.path.join(RRROOT, "rr-comment")        # a comment line reworded in hooks/test_x.py, no trailer
RR_COMMENT_NONE = os.path.join(RRROOT, "rr-commentnone")  # the same reword, with `none: x`
RR_DOCS = os.path.join(RRROOT, "rr-docs")              # one commit: a docs file, a product file and a spec doc
RR_DELETE = os.path.join(RRROOT, "rr-delete")          # one commit that deletes hooks/test_x.py
RR_SIX = os.path.join(RRROOT, "rr-six")                # one commit adding six test files, none with a trailer
RR_EMPTY = os.path.join(RRROOT, "rr-empty")            # pushed, with nothing unpushed
RR_MERGE = os.path.join(RRROOT, "rr-merge")            # topic merged main, which holds an untrailered test commit
RR_REBASE = os.path.join(RRROOT, "rr-rebase")          # topic rebased onto main, which holds one
RR_LANEMERGE = os.path.join(RRROOT, "rr-lanemerge")    # topic's own untrailered test commit, then a merge of main
RR_LANEREBASE = os.path.join(RRROOT, "rr-lanerebase")  # the same, then a rebase onto main
RR_CHAIN = os.path.join(RRROOT, "rr-chain")            # a fresh branch, no upstream, untracked test and docs files
RR_NOBASE = os.path.join(RRROOT, "rr-nobase")          # no remote, no tracking ref, no main
RR_GAPDOCS = os.path.join(RRROOT, "rr-gapdocs")        # an untrailered test commit, then a docs commit on top of it
RR_HEREDOC = os.path.join(RRROOT, "rr-heredoc")        # test lines staged and not committed: the commit is in the call
RR_BELOW = os.path.join(RRROOT, "rr-below")            # an untrailered test commit, then a docs commit on top of it
RR_LIMIT = os.path.join(RRROOT, "rr-limit")            # an untrailered test commit, then a docs file staged for the commit forms below
RR_TRAILER_FIXTURES = (
    (RR_PLAIN, None),
    (RR_RED, RR_RED_LINE),
    (RR_NONE, RR_NONE_LINE),
    (RR_PAREN, RR_PAREN_LINE),
    (RR_ZERO, RR_ZERO_LINE),
    (RR_NOARROW, RR_NOARROW_LINE),
    (RR_SHORTSHA, RR_SHORTSHA_LINE),
)
RR_FIXTURES = [where for where, _ in RR_TRAILER_FIXTURES] + [
    RR_COMMENT, RR_COMMENT_NONE, RR_DOCS, RR_DELETE, RR_SIX, RR_EMPTY, RR_MERGE, RR_REBASE,
    RR_LANEMERGE, RR_LANEREBASE, RR_CHAIN, RR_NOBASE, RR_GAPDOCS]


def _rr_run(where, *args):
    """One git call that builds a fixture. A failure stops the suite here, not in a case."""
    done = run_vcs(where, *IDENT, *args)
    if done.returncode != 0:
        sys.exit("fixture setup failed in the red-run push fixtures: git %s in %r: %s"
                 % (" ".join(args), where, done.stderr.strip()))


def _rr_commit(where, files, *paragraphs):
    """Write `files` and commit them. `paragraphs` are the message's -m paragraphs: the subject first."""
    for rel, text in files.items():
        write(os.path.join(where, rel), text)
    _rr_run(where, "add", "-A")
    message = []
    for paragraph in paragraphs:
        message += ["-m", paragraph]
    _rr_run(where, "commit", "-q", *message)


def _rr_main_test_commit(where):
    """Main gets an untrailered test commit and is pushed, so origin/main holds it. Topic is checked out again."""
    _rr_run(where, "checkout", "-q", "main")
    _rr_commit(where, {"hooks/test_main.py": RR_TEST_TEXT}, "add hooks/test_main.py")
    _rr_run(where, "push", "-q", "origin", "main")
    _rr_run(where, "checkout", "-q", "topic")


def _build_red_run_push():
    for where, trailer in RR_TRAILER_FIXTURES:
        _cmk_pushed(where, RR_BASE)
        _rr_commit(where, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, *([trailer] if trailer else []))

    old = "# old note\n" + RR_TEST_TEXT
    new = "# new note\n" + RR_TEST_TEXT
    _cmk_pushed(RR_COMMENT, {RR_TEST: old})
    _rr_commit(RR_COMMENT, {RR_TEST: new}, "reword a comment in hooks/test_x.py")
    _cmk_pushed(RR_COMMENT_NONE, {RR_TEST: old})
    _rr_commit(RR_COMMENT_NONE, {RR_TEST: new}, "reword a comment in hooks/test_x.py", RR_NONE_LINE)

    _cmk_pushed(RR_DOCS, RR_BASE)
    _rr_commit(RR_DOCS, {"docs/x.md": "# X\n", "lib/product.py": "x = 1\n", "docs/spec/api.md": "# API\n"},
               "docs, a product file and a spec doc")

    _cmk_pushed(RR_DELETE, {RR_TEST: RR_TEST_TEXT})
    os.remove(os.path.join(RR_DELETE, RR_TEST))
    _rr_run(RR_DELETE, "add", "-A")
    _rr_run(RR_DELETE, "commit", "-q", "-m", "delete hooks/test_x.py")

    _cmk_pushed(RR_SIX, RR_BASE)
    _rr_commit(RR_SIX, {"hooks/test_%d.py" % number: RR_TEST_TEXT for number in range(1, 7)},
               "add six test files")

    _cmk_pushed(RR_EMPTY, RR_BASE)

    _cmk_pushed(RR_MERGE, RR_BASE)
    _rr_main_test_commit(RR_MERGE)
    _rr_commit(RR_MERGE, {"b.txt": "lane\n"}, "lane change")
    _rr_run(RR_MERGE, "merge", "-q", "--no-edit", "main")

    _cmk_pushed(RR_REBASE, RR_BASE)
    _rr_main_test_commit(RR_REBASE)
    _rr_commit(RR_REBASE, {"b.txt": "lane\n"}, "lane change")
    _rr_run(RR_REBASE, "rebase", "-q", "main")

    _cmk_pushed(RR_LANEMERGE, RR_BASE)
    _rr_commit(RR_LANEMERGE, {"hooks/test_own.py": RR_TEST_TEXT}, "add hooks/test_own.py")
    _rr_main_test_commit(RR_LANEMERGE)
    _rr_run(RR_LANEMERGE, "merge", "-q", "--no-edit", "main")

    _cmk_pushed(RR_LANEREBASE, RR_BASE)
    _rr_commit(RR_LANEREBASE, {"hooks/test_own.py": RR_TEST_TEXT}, "add hooks/test_own.py")
    _rr_main_test_commit(RR_LANEREBASE)
    _rr_run(RR_LANEREBASE, "rebase", "-q", "main")

    _cmk_pushed(RR_GAPDOCS, RR_BASE)
    _rr_commit(RR_GAPDOCS, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT)
    _rr_commit(RR_GAPDOCS, {"docs/x.md": "# X\n"}, "docs on top of an untrailered test commit")

    _cmk_pushed(RR_CHAIN, RR_BASE)
    _rr_run(RR_CHAIN, "checkout", "-q", "-b", "fresh")
    write(os.path.join(RR_CHAIN, RR_TEST), RR_TEST_TEXT)       # untracked: the chain adds it
    write(os.path.join(RR_CHAIN, "docs", "x.md"), "# X\n")     # untracked

    os.makedirs(RR_NOBASE, exist_ok=True)
    _rr_run(RR_NOBASE, "init", "-q", "-b", "topic", ".")
    _rr_commit(RR_NOBASE, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT)


lazy_fixture(RR_FIXTURES, _build_red_run_push)


def _rr_case(command, cwd, env_path=None):
    """A case built by hand for a checker that runs decide on one command. decide reads these keys."""
    return {"raw": None, "tool": "Bash", "cwd": cwd, "session": None, "env_path": env_path, "config": None,
            "agent_id": None, "agent_type": None, "event": None, "stop_active": False, "transcript": None,
            "env": None, "temp": None, "guard": None, "no_root": False, "tool_input": {"command": command}}


def rr_refuse(name, command, cwd):
    sh("red-run: %s is refused" % name, command, "deny", RR_RULE, cwd=cwd, lacks=RR_REMEDY_LACKS)


def rr_allow(name, command, cwd):
    sh("red-run: %s is allowed" % name, command, "allow", cwd=cwd)


# 1. A push that sends a test commit with no Red-run line is refused.
rr_refuse("a push of an unpushed commit that adds hooks/test_x.py with no Red-run line", VCS + " push", RR_PLAIN)

# 2. A malformed Red-run line is no line: a zero count, no arrow and no sha, and a sha of five digits.
rr_refuse("a test commit with Red-run: pytest x -> 0 failed on abc1234, a zero count", VCS + " push", RR_ZERO)
rr_refuse("a test commit with Red-run: pytest x failed, no arrow and no sha", VCS + " push", RR_NOARROW)
rr_refuse("a test commit with Red-run: pytest x -> 1 failed on abc12, a sha of five digits", VCS + " push", RR_SHORTSHA)

# 3. `none` takes a colon and a reason. `none (x)` is refused; `none: x` is allowed.
rr_refuse("a test commit with Red-run: none (x), no colon after none", VCS + " push", RR_PAREN)
rr_allow("a test commit with Red-run: none: x", VCS + " push", RR_NONE)

# 4. A comment-only edit to a test file is a test line too, so it needs a line. Its `none` control is allowed.
rr_refuse("a comment-only reword in hooks/test_x.py with no Red-run line", VCS + " push", RR_COMMENT)
rr_allow("a comment-only reword in hooks/test_x.py with Red-run: none: x", VCS + " push", RR_COMMENT_NONE)

# 5. A merge of main or a rebase onto main brings main's commits in, and they are not judged. The lane's own
# untrailered test commit is judged, merged or rebased alike.
rr_allow("a lane that merged main, which holds an untrailered test commit", VCS + " push", RR_MERGE)

# A topic pushed without -u has no upstream. Its own untrailered test commit is on origin/topic, which a bare push reads as the
# tracking ref. A remote named `2>&1` has no such ref, so the range falls back to the default base and judges that commit again.
RR_SENT = os.path.join(RRROOT, "rr-sent")               # topic pushed without -u, holding its own untrailered test commit, then a clean commit


def _build_red_run_sent():
    remote = os.path.join(CMKREMOTE, os.path.basename(RR_SENT) + ".git")
    make_repo(RR_SENT, RR_BASE)
    os.makedirs(remote, exist_ok=True)
    _cmk_run(remote, "init", "-q", "--bare")
    _cmk_run(RR_SENT, "remote", "add", "origin", remote)
    _cmk_run(RR_SENT, "push", "-q", "-u", "origin", "main")
    _cmk_run(RR_SENT, "checkout", "-q", "-b", "topic")
    _rr_commit(RR_SENT, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT)
    _rr_run(RR_SENT, "push", "-q", "origin", "topic")
    _rr_commit(RR_SENT, {"b.txt": "lane\n"}, "lane change")


lazy_fixture([RR_SENT], _build_red_run_sent)
# The spaced `>& log` is the same redirect as `2>&1`: a bare push must not read its target as the remote name.
for push_redirect in ("2>&1", ">& log"):
    rr_allow("push redirect: a bare push with a merged-output redirect, %s, of a topic pushed without -u, holding its own sent test commit"
             % push_redirect, VCS + " push " + push_redirect, RR_SENT)
rr_allow("a lane that rebased onto main, which holds an untrailered test commit", VCS + " push", RR_REBASE)
rr_refuse("a lane's own untrailered test commit, then a merge of main that holds another", VCS + " push",
          RR_LANEMERGE)
rr_refuse("a lane's own untrailered test commit, then a rebase onto main that holds another", VCS + " push",
          RR_LANEREBASE)

# 6. A valid trailer lets the push through. A range git cannot read is no hit.
rr_allow("a test commit with Red-run: python3 -m pytest x -> 1 failed on abc1234", VCS + " push", RR_RED)
rr_allow("a push where git reads no base: no remote, no tracking ref, no main", VCS + " push origin topic", RR_NOBASE)

# 7. Full size and empty. Six test files in one commit name more paths than the judge lists. A push with
# nothing unpushed sends nothing, and a commit that only deletes a test file adds no test line.
rr_refuse("a commit that adds six test files, none with a trailer", VCS + " push", RR_SIX)
rr_allow("a push with nothing unpushed", VCS + " push", RR_EMPTY)
rr_allow("a commit that only deletes hooks/test_x.py", VCS + " push", RR_DELETE)
rr_allow("a push of a docs file, a product file and a spec doc, none a test path", VCS + " push", RR_DOCS)

# 8. The refusal's remedy is an amend with a Red-run line, then a push, and no branch switch or force push. The
# chain forms read the commit's own message: a valid line lets the amend or the commit pass, and no line refuses it.
rr_allow("a commit --amend that gives the test commit a Red-run line, then a push",
         VCS + ' commit --amend -m s -m "Red-run: none: x" && ' + VCS + " push", RR_PLAIN)
rr_refuse("a commit --amend that gives the test commit no Red-run line, then a push",
          VCS + " commit --amend -m s && " + VCS + " push", RR_PLAIN)
rr_allow("a commit --amend of a docs-only commit, then a push",
         VCS + " commit --amend -m s && " + VCS + " push", RR_DOCS)
rr_allow("add a test file, commit with a Red-run line, then a push of a fresh branch",
         VCS + " add " + RR_TEST + " && " + VCS + ' commit -m m -m "Red-run: none: x" && ' + VCS
         + " push origin fresh", RR_CHAIN)
rr_refuse("add a test file, commit with no Red-run line, then a push of a fresh branch",
          VCS + " add " + RR_TEST + " && " + VCS + " commit -m m && " + VCS + " push origin fresh", RR_CHAIN)
rr_allow("add a docs file, commit, then a push of a fresh branch",
         VCS + " add docs/x.md && " + VCS + " commit -m m && " + VCS + " push origin fresh", RR_CHAIN)
# A valid line on the last commit does not clear an untrailered test commit below it: the push sends both, so it is
# refused. A check that reads only HEAD's own message would allow it.
rr_refuse("a commit --amend that gives the docs commit on top a Red-run line, with an untrailered test commit below",
          VCS + ' commit --amend -m s -m "Red-run: none: x" && ' + VCS + " push", RR_GAPDOCS)


def _build_red_run_heredoc_below_limit():
    _cmk_pushed(RR_HEREDOC, RR_BASE)
    write(os.path.join(RR_HEREDOC, RR_TEST), RR_TEST_TEXT)
    _rr_run(RR_HEREDOC, "add", "-A")

    _cmk_pushed(RR_BELOW, RR_BASE)
    _rr_commit(RR_BELOW, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT)
    _rr_commit(RR_BELOW, {"docs/x.md": "# X\n"}, "docs on top of an untrailered test commit")

    _cmk_pushed(RR_LIMIT, RR_BASE)
    _rr_commit(RR_LIMIT, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT)
    write(os.path.join(RR_LIMIT, "docs", "y.md"), "# Y\n")
    _rr_run(RR_LIMIT, "add", "-A")
    write(os.path.join(RR_LIMIT, "msg.txt"), "docs y\n")


lazy_fixture([RR_HEREDOC, RR_BELOW, RR_LIMIT], _build_red_run_heredoc_below_limit)

# 9. A heredoc message is judged on its body, so a Red-run trailer in the body is a valid line. The bare heredoc is
# the green control: a body with no trailer is refused.
HEREDOC_HEAD = VCS + ' commit -m "$(cat <<\'EOF\'\n'
HEREDOC_TAIL = '\nEOF\n)" && ' + VCS + " push"
rr_allow("a heredoc commit message with a Red-run trailer in its body, then a push",
         HEREDOC_HEAD + RR_SUBJECT + "\n\n" + RR_NONE_LINE + HEREDOC_TAIL, RR_HEREDOC)
rr_refuse("a heredoc commit message with no Red-run trailer in its body, then a push",
          HEREDOC_HEAD + RR_SUBJECT + HEREDOC_TAIL, RR_HEREDOC)
# 9b. `commit -F -` reads its message from a heredoc body too. The header's `<< 'EOF'` is a redirect, so the word `EOF` is no
# pathspec. A pathspec would narrow the commit away from the staged test lines, and the check would not run.
F_HEREDOC_HEAD = VCS + " commit -F - << 'EOF' && " + VCS + " push\n"
F_HEREDOC_TAIL = "\nEOF"
rr_allow("a heredoc message read by commit -F -, with a Red-run trailer in its body, then a push",
         F_HEREDOC_HEAD + RR_SUBJECT + "\n\n" + RR_NONE_LINE + F_HEREDOC_TAIL, RR_HEREDOC)
rr_refuse("a heredoc message read by commit -F -, with no Red-run trailer in its body, then a push",
          F_HEREDOC_HEAD + RR_SUBJECT + F_HEREDOC_TAIL, RR_HEREDOC)

# 10. A flagged commit below the tip. The refusal must print a git command that names that commit, and the guard must
# allow each such command, run in the fixture. The push is left out: its range is the rewritten history, which the
# fixture does not hold. Why: a remedy that amends only the tip does not reach the commit that was flagged.
RR_BELOW_LACKS = ("git switch", "git checkout", "cherry-pick", "new branch", "replacement PR", "--force")
RR_BELOW_LABEL = ("red-run: a flagged commit below the tip: the refusal prints a git command that names that commit, "
                  "and each such command, run in the fixture, is allowed")
LOG_FAMILY[RR_BELOW_LABEL] = FAMILY


def rr_below_remedy_case():
    """The refusal of a push that sends a flagged test commit below the tip prints a remedy that reaches that commit."""
    materialize(RR_BELOW)
    got, reason = decide(_rr_case(VCS + " push", RR_BELOW))
    if got != "deny" or RR_RULE not in reason:
        return False, "a push of an untrailered test commit below the tip is %s, want deny under %s: %s" % (
            got, RR_RULE, reason[:100])
    remedy = reason.split("Remedy:", 1)[-1]
    lacked = [fragment for fragment in RR_BELOW_LACKS if fragment in remedy]
    if lacked:
        return False, "the refusal's remedy names %r, which is no act the guard allows with no force push" % lacked[0]
    below = run_vcs(RR_BELOW, "rev-parse", "HEAD~1").stdout.strip()
    short = below[:7]
    commands = [span for span in re.findall(r"`([^`]*)`", remedy) if "git " in span]
    names = [span for span in commands if "<sha>" in span or short in span]
    if not names:
        return False, "the refusal prints no git command that names the commit below the tip: %s" % remedy[:120]
    for span in names:
        if re.search(r"\bgit push\b", span):
            continue
        filled = _rr_fill(span, short)
        got, reason = decide(_rr_case(filled, RR_BELOW))
        if got != "allow":
            return False, "the printed command `%s`, run in the fixture, is %s, want allow: %s" % (
                filled, got, reason[:100])
    return True, "the refusal prints a git command that names the commit below the tip, and each one is allowed"


# 11. known-limit: a commit whose message comes from a place the guard cannot read (-C, -c, -t, --fixup or --squash)
# makes the whole push no-hit, so an untrailered test commit below it is allowed. This pins the current behaviour, not
# a desired one. A fix that reads these forms turns these cases red, and then they are re-pointed.
LIMIT_COMMIT_THEN_PUSH = VCS + " commit %s && " + VCS + " push"
for limit_form in ("-C HEAD", "-c HEAD", "-t msg.txt", "--fixup=HEAD", "--squash=HEAD"):
    rr_allow("known-limit: a commit with %s, then a push, sends an untrailered test commit below it and is allowed"
             % limit_form, LIMIT_COMMIT_THEN_PUSH % limit_form, RR_LIMIT)
rr_refuse("message file: a commit with -F msg.txt, a file that exists, then a push, sends an untrailered test commit "
          "below it", LIMIT_COMMIT_THEN_PUSH % "-F msg.txt", RR_LIMIT)

def rr_remedy_case():
    """The refusal of a test commit with no Red-run line prints only commit and push, and the amend it prints, run
    with a Red-run line and then a push, is allowed. Scope first: the push is refused under the rule. Why: a remedy
    that needs a branch switch or a force push sent the lanes to replacement pull requests (decision
    red-run-trailer-on-test-commits, incidents of Nov 7 to 10)."""
    materialize(RR_PLAIN)
    got, reason = decide(_rr_case(VCS + " push", RR_PLAIN))
    if got != "deny" or RR_RULE not in reason:
        return False, "a push of a test commit with no Red-run line is %s, want deny under %s: %s" % (
            got, RR_RULE, reason[:100])
    verbs = sorted(set(re.findall(r"\bgit ([a-z][a-z-]*)", reason)))
    if not verbs:
        return False, "the refusal names no git act, so it prints no remedy: %s" % reason[:100]
    extra = [verb for verb in verbs if verb not in ("commit", "push")]
    if extra:
        return False, "the refusal names git %s, which is no act the guard allows with no force push" % extra[0]
    printed = re.search(r'git commit --amend\b[^`\n]*?-m\s+"Red-run:[^"]*"', reason)
    if not printed:
        return False, "the refusal prints no amend that carries a Red-run line: %s" % reason[:100]
    amend = re.sub(r'-m\s+"Red-run:[^"]*"', '-m "Red-run: none: x"', printed.group(0))
    amend = re.sub(r"<[^>]*>", "s", amend)
    remedy = amend + " && " + VCS + " push"
    got, reason = decide(_rr_case(remedy, RR_PLAIN))
    if got != "allow":
        return False, "the printed remedy, run as `%s`, is %s, want allow: %s" % (remedy, got, reason[:100])
    return True, "the refusal names only commit and push, and its printed amend, run with a Red-run line, is allowed"


RR_REMEDY_LABEL = ("red-run: the refusal of a test commit names only commit and push, and its printed amend, "
                   "run with a Red-run line, is allowed")
LOG_FAMILY[RR_REMEDY_LABEL] = FAMILY
# LOG_CHECKS_EXTRA joined LOG_CHECKS in section 40805, so this check joins LOG_CHECKS here, as section 42840 does.
LOG_CHECKS = LOG_CHECKS + ((RR_REMEDY_LABEL, rr_remedy_case), (RR_BELOW_LABEL, rr_below_remedy_case))

# 12-15. The printed remedy runs for real. Each case copies its fixture under this run's folder and runs the printed git
# commands there, in order, so the fixture stays as built. The lane's commits are judged by check_red_run over
# main..HEAD, which holds no main commit: the same range the push judges, less the commits the default base holds.
RR_MERGEBELOW = os.path.join(RRROOT, "rr-undermerge")  # an untrailered test commit, a merge of main, then a docs commit on top
RR_REWRITTEN = os.path.join(RRROOT, "rr-rewritten")    # an untrailered test commit pushed, then amended: the branch rewritten since its push


def _build_red_run_merge_below_rewritten():
    _cmk_pushed(RR_MERGEBELOW, RR_BASE)
    _rr_commit(RR_MERGEBELOW, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT)
    _rr_main_test_commit(RR_MERGEBELOW)
    _rr_run(RR_MERGEBELOW, "merge", "--no-edit", "main")
    _rr_commit(RR_MERGEBELOW, {"docs/x.md": "# X\n"}, "docs on top of a merge of main")

    _cmk_pushed(RR_REWRITTEN, RR_BASE)
    _rr_commit(RR_REWRITTEN, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT)
    _rr_run(RR_REWRITTEN, "push", "origin", "topic")
    _rr_run(RR_REWRITTEN, "commit", "-q", "--amend", "-m", "add hooks/test_x.py, reworded")


lazy_fixture([RR_MERGEBELOW, RR_REWRITTEN], _build_red_run_merge_below_rewritten)


def _rr_copy(where, name):
    """A copy of a fixture under this run's folder, so a printed remedy runs in the copy and the fixture stays as built."""
    dest = os.path.join(ROOT, "redrun", "copies", name)
    shutil.rmtree(dest, ignore_errors=True)
    shutil.copytree(where, dest, symlinks=True)
    return dest


def _rr_fill(span, sha, words=None):
    """One printed span as a shell command: `sha` fills <sha>, the Red-run trailer gets a value, and each other placeholder
    a word a shell passes through unchanged. `words` maps a placeholder's name to its word, such as {"branch": "topic"}."""
    filled = span.replace("<sha>", sha)
    filled = re.sub(r"Red-run: \.\.\.", "Red-run: none: x", filled)
    for name, word in (words or {}).items():
        filled = filled.replace("<%s>" % name, word)
    return re.sub(r"<[^>]*>", "s", filled)


def _rr_remedy_commands(remedy, short):
    """The git commands a refusal prints, in order, minus the push, each one filled by _rr_fill."""
    return [_rr_fill(span, short) for span in re.findall(r"`([^`]*)`", remedy)
            if "git " in span and not re.search(r"\bgit push\b", span)]


def _rr_run_printed(copy, commands):
    """Run each printed command in order in `copy`. Returns (the command that fails, its output tail), or (None, '')."""
    env = dict(os.environ, GIT_AUTHOR_NAME="cases", GIT_AUTHOR_EMAIL="cases@example.invalid",
               GIT_COMMITTER_NAME="cases", GIT_COMMITTER_EMAIL="cases@example.invalid")
    for command in commands:
        done = subprocess.run(command, shell=True, cwd=copy, env=env, capture_output=True, text=True)
        if done.returncode != 0:
            return command, (done.stdout + done.stderr).strip()[-200:]
    return None, ""


def _rr_lane_judge(copy, main):
    """(exit code, FAIL lines) from check_red_run over main..HEAD, the lane's commits. Exit 0 is clean; 2 is unknown."""
    done = subprocess.run([sys.executable, os.path.join(REPO, "lint", "check_red_run.py"), "--base", main, "--root", copy],
                          capture_output=True, text=True)
    return done.returncode, [line for line in done.stdout.splitlines() if line.startswith("check_red_run: FAIL")]


def _rr_merges(copy, main):
    """How many merge commits the lane holds above main, or -1 when git cannot read them."""
    done = run_vcs(copy, "rev-list", "--merges", "--count", main + "..HEAD")
    return int(done.stdout.strip()) if done.returncode == 0 else -1


def _rr_remedy_holds(where, name, remedy, flagged, main):
    """'' when the commands the remedy prints, run in a copy of `where`, leave the lane's commits judged clean and keep
    every merge above `main`. Otherwise one line that names the cause."""
    commands = _rr_remedy_commands(remedy, flagged)
    if not commands:
        return "the refusal prints no git command for flagged commit %s: %s" % (flagged, remedy[:120])
    merges = _rr_merges(where, main)
    copy = _rr_copy(where, name)
    failed, output = _rr_run_printed(copy, commands)
    if failed:
        return "the printed command `%s` fails in the fixture: %s" % (failed, output)
    kept = _rr_merges(copy, main)
    if kept != merges:
        return "the printed commands drop the merge: %d merge commit(s) above main before, %d after" % (merges, kept)
    code, fails = _rr_lane_judge(copy, main)
    if code != 0 or fails:
        return "after the printed commands, check_red_run still flags: %s" % (fails[0] if fails else "exit %d" % code)
    return ""


RR_MERGE_TIP_LABEL = ("red-run: a flagged commit under a merge at the tip: the refusal prints no git commit --amend, and each "
                      "printed command, run in the fixture, leaves the lane's commits judged clean")
LOG_FAMILY[RR_MERGE_TIP_LABEL] = FAMILY


def rr_merge_tip_remedy_case():
    """A flagged commit with a merge of main above it. The refusal must not print an amend: it reaches the merge, not the
    flagged commit. Each printed command, run in the fixture, must leave the lane's commits judged clean. Why: a Red-run
    trailer on the merge leaves the flagged commit with none, so the push is refused again."""
    materialize(RR_LANEMERGE)
    flagged = run_vcs(RR_LANEMERGE, "rev-parse", "HEAD^1").stdout.strip()[:7]
    main = run_vcs(RR_LANEMERGE, "rev-parse", "origin/main").stdout.strip()
    got, reason = decide(_rr_case(VCS + " push", RR_LANEMERGE))
    if got != "deny" or RR_RULE not in reason:
        return False, "a push of a flagged commit under a merge at the tip is %s, want deny under %s: %s" % (
            got, RR_RULE, reason[:100])
    if flagged not in reason:
        return False, "the refusal does not name flagged commit %s: %s" % (flagged, reason[:100])
    remedy = reason.split("Remedy:", 1)[-1]
    if "git commit --amend" in remedy:
        return False, "the refusal prints `git commit --amend`, which reaches the merge at the tip, not flagged commit %s" % flagged
    problem = _rr_remedy_holds(RR_LANEMERGE, "merge-tip", remedy, flagged, main)
    if problem:
        return False, problem
    return True, "the refusal for a flagged commit under a merge at the tip prints no amend, and its printed commands leave the lane clean"


RR_MERGE_BELOW_LABEL = ("red-run: a flagged commit below a merge of main and a docs commit: each printed command, run in the "
                        "fixture, leaves the lane's commits judged clean and keeps the merge")
LOG_FAMILY[RR_MERGE_BELOW_LABEL] = FAMILY


def rr_merge_below_remedy_case():
    """A flagged commit below a merge, with a docs commit on top. Each printed command, run in the fixture, must leave the
    lane's commits judged clean, with no main commit flagged, and the merge still in the history. Why: a rebase that does
    not keep merges drops the merge and replays main's commit under a new sha, so the judge reads that commit as an
    untrailered test commit."""
    materialize(RR_MERGEBELOW)
    flagged = run_vcs(RR_MERGEBELOW, "rev-parse", "HEAD~1^1").stdout.strip()[:7]
    main = run_vcs(RR_MERGEBELOW, "rev-parse", "origin/main").stdout.strip()
    got, reason = decide(_rr_case(VCS + " push", RR_MERGEBELOW))
    if got != "deny" or RR_RULE not in reason:
        return False, "a push of a flagged commit below a merge is %s, want deny under %s: %s" % (got, RR_RULE, reason[:100])
    if flagged not in reason:
        return False, "the refusal does not name flagged commit %s: %s" % (flagged, reason[:100])
    remedy = reason.split("Remedy:", 1)[-1]
    problem = _rr_remedy_holds(RR_MERGEBELOW, "merge-below", remedy, flagged, main)
    if problem:
        return False, problem
    return True, "the printed commands below a merge keep the merge and leave the lane clean, with no main commit flagged"


RR_BELOW_CONTROL_LABEL = ("red-run: a flagged commit below the tip with no merge: each printed command, run in the fixture, "
                          "leaves the lane's commits judged clean (the green control for the run)")
LOG_FAMILY[RR_BELOW_CONTROL_LABEL] = FAMILY


def rr_below_control_case():
    """The green control for the shared run: a linear flagged commit below the tip. Its printed amend and rebase, run in a
    copy, leave the lane clean and keep no merge. A failure here is in the run itself, not in the remedy."""
    materialize(RR_BELOW)
    flagged = run_vcs(RR_BELOW, "rev-parse", "HEAD~1").stdout.strip()[:7]
    main = run_vcs(RR_BELOW, "rev-parse", "origin/main").stdout.strip()
    got, reason = decide(_rr_case(VCS + " push", RR_BELOW))
    if got != "deny" or RR_RULE not in reason:
        return False, "a push of a flagged commit below the tip is %s, want deny under %s: %s" % (got, RR_RULE, reason[:100])
    if flagged not in reason:
        return False, "the refusal does not name flagged commit %s: %s" % (flagged, reason[:100])
    remedy = reason.split("Remedy:", 1)[-1]
    problem = _rr_remedy_holds(RR_BELOW, "below-control", remedy, flagged, main)
    if problem:
        return False, problem
    return True, "the printed commands below the tip, run in a copy, leave the lane clean"


RR_REWRITTEN_LABEL = ("red-run: a branch rewritten since its push: the refusal prints a --force-with-lease= push that the guard "
                      "allows once the reword is in and the placeholders are filled, names no branch switch, cherry-pick or "
                      "pull request, does not send the session to the owner, and names no default branch")
LOG_FAMILY[RR_REWRITTEN_LABEL] = FAMILY
from guard_push_delete import DEFAULT_BRANCH_FALLBACK  # noqa: E402  the default branch names (hooks/guard_push_delete.py)
# What a rewritten-branch remedy never names: the RR_BELOW_LACKS words but `--force`, which the lease push's flag contains,
# plus bare `checkout` and the replacement pull request.
RR_REWRITTEN_LACKS = tuple(word for word in RR_BELOW_LACKS if word not in ("--force", "git checkout")) + (
    "checkout", "pull request")


def rr_rewritten_remedy_case():
    """A flagged commit on a branch rewritten since its push. The refusal prints the lease push that follows the reword. The
    case fills that push's placeholders with the branch and its remote sha, puts the reword in front of it, and asks the
    guard whether it allows the chain. A verdict of the guard, not the wording, decides the push: a lease with no sha, a
    force flag or a plus refspec is refused. The reword comes first because red-run judges the untrailered tip, so a
    refusal of the bare push would name red-run, not the lease. The case also names the rule of any refusal, so the two
    causes read apart. It names no branch switch, cherry-pick or pull request, does not send the session to the owner, and
    names no default branch (a push of main is the shape the guard refuses). Why: the owner ruled that a reword of a pushed
    commit on a rewritten branch needs no owner word (ruling, owner, 12:16 CST Dec 14, 2026), and the lease push refuses to
    overwrite a newer remote."""
    materialize(RR_REWRITTEN)
    rewritten = run_vcs(RR_REWRITTEN, "merge-base", "--is-ancestor", "origin/topic", "HEAD")
    if rewritten.returncode != 1:
        return False, "the fixture is not rewritten: origin/topic is an ancestor of HEAD, so no refusal reads a rewritten branch"
    got, reason = decide(_rr_case(VCS + " push", RR_REWRITTEN))
    if got != "deny" or RR_RULE not in reason:
        return False, "a push of a rewritten branch is %s, want deny under %s: %s" % (got, RR_RULE, reason[:100])
    remedy = reason.split("Remedy:", 1)[-1]
    if "owner" in remedy.lower():
        return False, "the refusal for a rewritten branch sends the session to the owner: %s" % remedy[:120]
    for name in DEFAULT_BRANCH_FALLBACK:
        named = re.search(r"\b%s\b" % re.escape(name), remedy)
        if named:
            return False, ("the refusal for a rewritten branch names the default branch %r (%r): %s"
                           % (name, named.group(0), remedy[:120]))
    for word in RR_REWRITTEN_LACKS:
        if word in remedy:
            return False, "the refusal for a rewritten branch names %r, which no refusal names: %s" % (word, remedy[:120])
    printed = re.search(r"\bgit push\b[^,`\n]*", remedy)
    if not printed:
        return False, "the refusal for a rewritten branch prints no git push command: %s" % remedy[:120]
    push = printed.group(0).strip()
    if "--force-with-lease=" not in push:
        return False, "the push the refusal prints for a rewritten branch has no --force-with-lease=, so it is no lease: %s" % push
    placeholders = set(re.findall(r"<([^>]*)>", push))
    if not placeholders <= {"ref", "branch", "sha"}:
        return False, "the push the refusal prints names %s, which this case does not fill: %s" % (sorted(placeholders), push)
    branch = run_vcs(RR_REWRITTEN, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    sha = run_vcs(RR_REWRITTEN, "rev-parse", "origin/" + branch).stdout.strip()
    filled = _rr_fill(push, sha, {"ref": branch, "branch": branch})
    chain = VCS + ' commit --amend -m "add hooks/test_x.py, reworded" -m "Red-run: none: x" && ' + filled
    got, reason = decide(_rr_case(chain, RR_REWRITTEN))
    if got != "allow":
        return False, ("the reword, then `%s`, run in the fixture, is %s under rule %r, want allow: %s"
                       % (filled, got, printed_rule(reason), reason[:100]))
    return True, ("the refusal for a rewritten branch prints a lease push that the guard allows once the reword is in, "
                  "and names no branch switch, cherry-pick or pull request, and no default branch")


RR_SHELL_NEUTRAL_LABEL = ("red-run: each git command a refusal prints starts with `git` and ends in no caret, so cmd.exe, "
                          "PowerShell and bash all run it")
LOG_FAMILY[RR_SHELL_NEUTRAL_LABEL] = FAMILY


def rr_shell_neutral_remedy_case():
    """Every printed git command, for a flagged commit below the tip and below a merge. Why: `NAME=value git ...` is bash
    only (cmd.exe says the name is not recognized, PowerShell reads it as a command), and a caret ends a cmd.exe line."""
    for where, rev in ((RR_BELOW, "HEAD~1"), (RR_MERGEBELOW, "HEAD~1^1")):
        materialize(where)
        flagged = run_vcs(where, "rev-parse", rev).stdout.strip()[:7]
        got, reason = decide(_rr_case(VCS + " push", where))
        if got != "deny" or RR_RULE not in reason:
            return False, "a push of a flagged commit is %s, want deny under %s: %s" % (got, RR_RULE, reason[:100])
        for span in _rr_remedy_commands(reason.split("Remedy:", 1)[-1], flagged):
            if not span.startswith("git "):
                return False, "the printed command `%s` does not start with `git`, so only bash runs it" % span
            if span.endswith("^"):
                return False, "the printed command `%s` ends in a caret, which cmd.exe reads as a line join" % span
    return True, "each printed git command starts with git and ends in no caret"


# 12. A redirect after a commit's args is no pathspec. `2>&1 | tail -3`, `>file`, `2>file`, `&>file` and `<file` name no
# path, so the commit takes what is staged, and the push after it sends the untrailered test commit: it is refused. Each
# form has a trailer control, allowed on the same fixture. A real pathspec still narrows the commit, so it is allowed.
RR_ADD_TEST = VCS + " add " + RR_TEST + " && "         # the test file joins the commit in the same call
RR_PUSH_FRESH = " && " + VCS + " push origin fresh"     # the push of RR_CHAIN's fresh branch
RR_REDIRECT_FORMS = ("2>&1 | tail -3", ">out.txt", "2>err.txt", "&>out.txt", "<msg.txt")
# pipe-hides-git-failure refuses a piped git write that a later command follows, unless pipefail is set before it and
# joined by && (or -e and pipefail are both set before it). The allow controls for a pipe set both, so the red-run
# verdict is what they test.
RR_PIPE_COVER = "set -euo pipefail; "
for redirect_form in RR_REDIRECT_FORMS:
    rr_refuse("add a test file, then a commit -m with no Red-run line and %s, then a push of a fresh branch"
              % redirect_form, RR_ADD_TEST + VCS + ' commit -m "add test" ' + redirect_form + RR_PUSH_FRESH, RR_CHAIN)
    rr_cover = RR_PIPE_COVER if "|" in redirect_form else ""
    rr_allow("add a test file, then a commit -m with a Red-run line and %s, then a push of a fresh branch"
             % redirect_form, rr_cover + RR_ADD_TEST + VCS + ' commit -m "add test" -m "%s" ' % RR_RED_LINE + redirect_form
             + RR_PUSH_FRESH, RR_CHAIN)
rr_allow("add a test file, then a commit -- docs/x.md, a real pathspec with no test path, then a push of a fresh branch",
         RR_ADD_TEST + VCS + ' commit -m "docs" -- docs/x.md' + RR_PUSH_FRESH, RR_CHAIN)
rr_allow("add a docs file, then a commit -m with 2>&1 | tail -3, then a push of a fresh branch",
         RR_PIPE_COVER + VCS + " add docs/x.md && " + VCS + ' commit -m "docs" 2>&1 | tail -3' + RR_PUSH_FRESH, RR_CHAIN)
# A spaced redirection puts its target in the next word: `>> log.txt` is an operator and a file, not one word. Each form
# is refused; the control keeps the same fixture with a Red-run line, and is allowed.
RR_SPACED_FORMS = (">> log.txt", ">| log.txt", "&>> log.txt", ">& log.txt", "2> log.txt", '>"run log.txt"')
for spaced_form in RR_SPACED_FORMS:
    rr_refuse("add a test file, then a commit -m with no Red-run line and %s, then a push of a fresh branch"
              % spaced_form, RR_ADD_TEST + VCS + ' commit -m "add test" ' + spaced_form + RR_PUSH_FRESH, RR_CHAIN)
rr_allow("add a test file, then a commit -m with a Red-run line and >> log.txt, then a push of a fresh branch",
         RR_ADD_TEST + VCS + ' commit -m "add test" -m "%s" >> log.txt' % RR_RED_LINE + RR_PUSH_FRESH, RR_CHAIN)
# A commit in a subshell: the `)` that closes it follows the redirect, so it is read as the target's end and is no pathspec.
# A `)` left as a word would narrow the commit to a path that is not there, and its check would not run.
rr_refuse("add a test file, then (cd docs && commit -m with no Red-run line and 2>&1), then a push of a fresh branch",
          RR_ADD_TEST + '(cd docs && ' + VCS + ' commit -m "add test" 2>&1)' + RR_PUSH_FRESH, RR_CHAIN)
rr_allow("add a test file, then (cd docs && commit -m with a Red-run line and 2>&1), then a push of a fresh branch",
         RR_ADD_TEST + '(cd docs && ' + VCS + ' commit -m "add test" -m "%s" 2>&1)' % RR_RED_LINE + RR_PUSH_FRESH, RR_CHAIN)


LOG_CHECKS = LOG_CHECKS + ((RR_BELOW_CONTROL_LABEL, rr_below_control_case), (RR_MERGE_TIP_LABEL, rr_merge_tip_remedy_case),
                           (RR_MERGE_BELOW_LABEL, rr_merge_below_remedy_case), (RR_REWRITTEN_LABEL, rr_rewritten_remedy_case),
                           (RR_SHELL_NEUTRAL_LABEL, rr_shell_neutral_remedy_case))

# 13. A Case trailer that check_red_run's CLI fails is a push refusal too, once the Case read has landed. The base holds
# lint/check_red_run.py with the Case rollout marker, at HEAD and at each parent, so the read judges each commit. A
# correction is a `Case-fix: <sha> extended <path>::<case>` line on a later commit: it names the commit it corrects
# by sha, and the case must be in that commit's parent tree. Each refusal has a green control on the same or next fixture.
RRC_ROOT = os.path.join(RRROOT, "case")                       # this section's folder under the red-run folder
RRC_BAD = os.path.join(RRC_ROOT, "rrc-bad")                   # an unpushed test commit that cites a case its parent lacks
RRC_OK = os.path.join(RRC_ROOT, "rrc-ok")                     # an unpushed test commit that cites a case its parent holds
RRC_NEW = os.path.join(RRC_ROOT, "rrc-new")                   # an unpushed test commit with Case: new beside Red-run: none
RRC_BELOW = os.path.join(RRC_ROOT, "rrc-below")               # the bad-cite test commit, then a docs commit on top
RRC_PUSHED = os.path.join(RRC_ROOT, "rrc-pushed")             # the bad-cite test commit on origin/topic, then a docs commit
RRC_FIX_BAD = os.path.join(RRC_ROOT, "rrc-fix-bad")           # the bad-cite commit, then a docs commit whose Case-fix names a missing case
RRC_FIX_OK = os.path.join(RRC_ROOT, "rrc-fix-ok")             # the same push, with a Case-fix in the cite's file that names a case it holds
RRC_NONE = os.path.join(RRC_ROOT, "rrc-none")                 # an unpushed test commit with Red-run: none and no Case line
RRC_NONE_BELOW = os.path.join(RRC_ROOT, "rrc-none-below")     # the same, then a docs commit on top
RRC_NONE_OK = os.path.join(RRC_ROOT, "rrc-none-ok")           # the same, with a Case cite the parent holds in place of no Case line
RRC_FIXP_BAD = os.path.join(RRC_ROOT, "rrc-fixp-bad")         # the bad-cite commit on origin/topic, then a docs commit whose Case-fix names a missing case
RRC_FIXP_OK = os.path.join(RRC_ROOT, "rrc-fixp-ok")           # the same, with a Case-fix in the cite's file that names a case it holds
RRC_FIXP_OTHER = os.path.join(RRC_ROOT, "rrc-fixp-other")     # the same, with a Case-fix that names a case in another file
RRC_FIXP_TWO = os.path.join(RRC_ROOT, "rrc-fixp-two")         # the same, with two wrong cites in one file and one Case-fix in it
RRC_MARKER = "# case-trailer-rollout-1\n"                     # the rollout marker that a check file holds once the Case read landed
RRC_BASE = {"a.txt": "base\n", "lint/check_red_run.py": RRC_MARKER, "hooks/test_keep.py": "def test_keep():\n    assert 1 == 1\n",
            "lib/test_other.py": "def test_other():\n    assert 1 == 1\n"}
RRC_CITE_BAD = "Case: extended hooks/test_x.py::test_x"      # the commit's own file: the parent lacks it
RRC_CITE_OK = "Case: extended hooks/test_keep.py::test_keep"  # a function the parent holds
RRC_CITE_MISS = "Case: extended hooks/test_keep.py::test_missing"  # a wrong cite in a file the parent holds, as the fix names
RRC_CITE_GONE = "Case: extended hooks/test_keep.py::test_gone"     # a second wrong cite in that same file
RRC_NEW_LINE = "Case: new: none covers a commit that names no case"
RRC_AMEND = (VCS + ' commit --amend -m s -m "%s" -m "%s" && ' % (RR_RED_LINE, RRC_CITE_OK)) + VCS + " push"


def _rr_head(where):
    return run_vcs(where, "rev-parse", "HEAD").stdout.strip()


def _build_red_run_case_lines():
    _cmk_pushed(RRC_BAD, RRC_BASE)
    _rr_commit(RRC_BAD, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_RED_LINE, RRC_CITE_BAD)

    _cmk_pushed(RRC_OK, RRC_BASE)
    _rr_commit(RRC_OK, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_RED_LINE, RRC_CITE_OK)

    _cmk_pushed(RRC_NEW, RRC_BASE)
    _rr_commit(RRC_NEW, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_NONE_LINE, RRC_NEW_LINE)

    _cmk_pushed(RRC_NONE, RRC_BASE)
    _rr_commit(RRC_NONE, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_NONE_LINE)

    _cmk_pushed(RRC_NONE_BELOW, RRC_BASE)
    _rr_commit(RRC_NONE_BELOW, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_NONE_LINE)
    _rr_commit(RRC_NONE_BELOW, {"docs/x.md": "# X\n"}, "docs on top of a Red-run none test commit with no Case line")

    _cmk_pushed(RRC_NONE_OK, RRC_BASE)
    _rr_commit(RRC_NONE_OK, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_NONE_LINE, RRC_CITE_OK)

    _cmk_pushed(RRC_BELOW, RRC_BASE)
    _rr_commit(RRC_BELOW, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_RED_LINE, RRC_CITE_BAD)
    _rr_commit(RRC_BELOW, {"docs/x.md": "# X\n"}, "docs on top of a test commit that cites a missing case")

    _cmk_pushed(RRC_PUSHED, RRC_BASE)
    _rr_commit(RRC_PUSHED, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_RED_LINE, RRC_CITE_BAD)
    _rr_run(RRC_PUSHED, "push", "-q", "origin", "topic")   # origin/topic holds the bad-cite commit
    _rr_commit(RRC_PUSHED, {"docs/x.md": "# X\n"}, "docs on top of a pushed test commit")

    for where, cites, cite, pushed in ((RRC_FIX_BAD, (RRC_CITE_BAD,), "hooks/test_missing.py::test_missing", False),
                                       (RRC_FIX_OK, (RRC_CITE_MISS,), "hooks/test_keep.py::test_keep", False),
                                       (RRC_FIXP_BAD, (RRC_CITE_BAD,), "hooks/test_missing.py::test_missing", True),
                                       (RRC_FIXP_OK, (RRC_CITE_MISS,), "hooks/test_keep.py::test_keep", True),
                                       (RRC_FIXP_OTHER, (RRC_CITE_MISS,), "lib/test_other.py::test_other", True),
                                       (RRC_FIXP_TWO, (RRC_CITE_MISS, RRC_CITE_GONE), "hooks/test_keep.py::test_keep", True)):
        _cmk_pushed(where, RRC_BASE)
        _rr_commit(where, {RR_TEST: RR_TEST_TEXT}, RR_SUBJECT, RR_RED_LINE, *cites)
        wrong = _rr_head(where)
        if pushed:
            _rr_run(where, "push", "-q", "origin", "topic")   # origin/topic holds the target, so the push sends the fix only
        _rr_commit(where, {"docs/x.md": "# X\n"}, "docs, with a correction of the case line",
                   "Case-fix: %s extended %s" % (wrong[:7], cite))


lazy_fixture([RRC_BAD, RRC_OK, RRC_NEW, RRC_BELOW, RRC_PUSHED, RRC_FIX_BAD, RRC_FIX_OK, RRC_NONE, RRC_NONE_BELOW, RRC_NONE_OK,
              RRC_FIXP_BAD, RRC_FIXP_OK, RRC_FIXP_OTHER, RRC_FIXP_TWO], _build_red_run_case_lines)
# Each refusal is paired with an allow on a fixture that differs in the one thing the refusal judges. The label of
# each case starts `red-run: a Case`, so MUTATE_ONLY='red-run: a Case' runs this section alone.
rr_refuse("a Case trailer that names a case the parent lacks, on an unpushed test commit", VCS + " push", RRC_BAD)
rr_allow("a Case trailer that names a case the parent holds, on an unpushed test commit", VCS + " push", RRC_OK)
rr_refuse("a Case: new trailer beside Red-run: none, on an unpushed test commit", VCS + " push", RRC_NEW)
rr_refuse("a Case trailer that names a case the parent lacks, on a test commit below a docs commit", VCS + " push", RRC_BELOW)
rr_allow("a Case trailer that names a case the parent lacks, on a test commit the remote already holds", VCS + " push", RRC_PUSHED)
rr_allow("a Case trailer that names a case the parent lacks, amended to name one it holds, then a push", RRC_AMEND, RRC_BAD)
rr_refuse("a Case-fix line that names a case the parent of the commit it fixes lacks", VCS + " push", RRC_FIX_BAD)
rr_refuse("a Case-fix line in the same push as its target, correcting a cite in that file", VCS + " push", RRC_FIX_OK)
# A test commit with Red-run: none and no Case line is refused once the Case read has landed, at the tip and below a
# docs commit. The control names a case the parent holds in place of the missing line, and is allowed.
rr_refuse("a Case trailer missing beside Red-run: none, on an unpushed test commit at the tip", VCS + " push", RRC_NONE)
rr_refuse("a Case trailer missing beside Red-run: none, on a test commit below a docs commit", VCS + " push", RRC_NONE_BELOW)
rr_allow("a Case trailer that names a case the parent holds beside Red-run: none, on an unpushed test commit", VCS + " push",
         RRC_NONE_OK)
# A Case-fix line counts only for a target the remote already holds. The push sends only the fix, and the target is judged
# from the lane. A line in the same push as its target is refused (RRC_FIX_OK). A line clears one wrong cite of its target,
# the cite in the file it names. A fix that names another file, or a target with a second wrong cite in the same file,
# leaves a FAIL. Each refusal's control is the same fixture with the line in the cite's file, which is allowed.
rr_refuse("a Case-fix line on a target the remote holds, naming a case the parent of that commit lacks", VCS + " push", RRC_FIXP_BAD)
rr_allow("a Case-fix line on a target the remote holds, correcting a cite in the file it names", VCS + " push", RRC_FIXP_OK)
rr_refuse("a Case-fix line on a target the remote holds, naming a case in a file other than its cite's", VCS + " push", RRC_FIXP_OTHER)
rr_refuse("a Case-fix line on a target the remote holds, with two wrong cites in one file, correcting one", VCS + " push", RRC_FIXP_TWO)

# 12. -F, --file=<file> and --file <file> that name a plain file, present before the call and not written by it, are
# read and judged as a -m text is. git keeps comment lines of such a file (its cleanup for -F is `whitespace`).
RR_FILE = os.path.join(RRROOT, "rr-file")              # test lines staged and not committed, with untracked message files
RRC_FILE = os.path.join(RRC_ROOT, "rrc-file")          # the same, on the base that holds the Case rollout marker


def _rr_message(*paragraphs):
    return "\n\n".join((RR_SUBJECT,) + paragraphs) + "\n"


def _build_red_run_message_file():
    for where, base, files in (
            (RR_FILE, RR_BASE, {
                "good.txt": _rr_message(RR_NONE_LINE),
                "none.txt": _rr_message(),
                "rel.txt": _rr_message(RR_NONE_LINE),            # the decoy of sub/rel.txt, which has no line
                os.path.join("sub", "rel.txt"): _rr_message(),
                "hash.txt": "# a kept line\n\n" + _rr_message(),
                "hooks/test_new.py": RR_TEST_TEXT,                # untracked: the incident's call adds it
            }),
            (RRC_FILE, RRC_BASE, {
                "new.txt": _rr_message(RR_NONE_LINE, RRC_NEW_LINE),
                "cite.txt": _rr_message(RR_NONE_LINE, RRC_CITE_OK),
            })):
        _cmk_pushed(where, base)
        write(os.path.join(where, RR_TEST), RR_TEST_TEXT)
        _rr_run(where, "add", RR_TEST)
        for rel, text in files.items():
            write(os.path.join(where, rel), text)
    with open(os.path.join(RR_FILE, "latin1.txt"), "wb") as handle:
        handle.write(b"add hooks/test_x.py \xe9\n")
    write(os.path.join(RR_FILE, "huge.txt"), _rr_message() + ("x" * 99 + "\n") * 80000)   # 8 MB


lazy_fixture([RR_FILE, RRC_FILE], _build_red_run_message_file)

RR_PUSH_AFTER = " && " + VCS + " push"


def _rr_file_commit(flag):
    return VCS + " commit " + flag + RR_PUSH_AFTER


rr_allow("message file: commit -F of a file with a Red-run line, then a push", _rr_file_commit("-F good.txt"), RR_FILE)
rr_refuse("message file: commit -F of a file with no Red-run line, then a push", _rr_file_commit("-F none.txt"), RR_FILE)
rr_refuse("message file: commit --file=<absolute file> with no Red-run line, then a push",
          _rr_file_commit('--file="%s"' % os.path.join(RR_FILE, "none.txt").replace(os.sep, "/")), RR_FILE)
rr_refuse("message file: commit --file <file> with no Red-run line, then a push", _rr_file_commit("--file none.txt"),
          RR_FILE)
rr_refuse("message file: a lone commit -F of a file with no Red-run line", VCS + " commit -F none.txt", RR_FILE)
rr_refuse("message file: a relative path after cd, to the file in that folder, which has no Red-run line",
          "cd sub && " + _rr_file_commit("-F rel.txt"), RR_FILE)
rr_refuse("message file: a relative path with git -C, to the file in that folder, which has no Red-run line",
          VCS + " -C sub commit -F rel.txt && " + VCS + " -C sub push", RR_FILE)
# The Case read. The -m refusal is the control: the fixture does refuse this message.
rr_refuse("message file: the control, -m with Case: new beside Red-run: none, then a push",
          VCS + ' commit -m s -m "%s" -m "%s"' % (RR_NONE_LINE, RRC_NEW_LINE) + RR_PUSH_AFTER, RRC_FILE)
rr_refuse("message file: commit -F of a file with Case: new beside Red-run: none, then a push",
          _rr_file_commit("-F new.txt"), RRC_FILE)
rr_allow("message file: commit -F of a file with a Case cite the parent holds, then a push",
         _rr_file_commit("-F cite.txt"), RRC_FILE)
# A file the red-run read does not judge. Where the file exists, it holds no Red-run line. cite-by-id already refuses a
# file it cannot open (decision cite-by-id-refuses-unread-file), so for those the pin is that its refusal still answers.
for unread_name, unread_flag in (("a file that is missing", "-F absent.txt"), ("a path that is a folder", "-F sub"),
                                 ("a path with a variable", '-F "$MSG"'),
                                 ("a path with a substitution", '-F "$(echo none.txt)"')):
    sh("red-run: message file: %s is refused by cite-by-id, not by red-run" % unread_name, _rr_file_commit(unread_flag),
       "deny", "cite-by-id", cwd=RR_FILE)
rr_allow("message file: a file that is not UTF-8", _rr_file_commit("-F latin1.txt"), RR_FILE)
rr_allow("message file: a file of 8 MB", _rr_file_commit("-F huge.txt"), RR_FILE)
rr_allow("message file: a file that a redirect of the same call writes",
         "printf 's\\n\\nRed-run: none: x\\n' > none.txt && " + _rr_file_commit("-F none.txt"), RR_FILE)
rr_allow("message file: a file that a cp of the same call writes",
         "cp good.txt none.txt && " + _rr_file_commit("-F none.txt"), RR_FILE)

# 13. The call that made pull request 5806 need a replacement: reads around an add, a commit -F and a push of HEAD.
rr_refuse("message file: the call with git branch --show-current, git add, commit -F, push and git rev-parse, whose file "
          "has no Red-run line",
          VCS + " branch --show-current; " + VCS + " add hooks/test_new.py && " + VCS + " commit -F none.txt && " + VCS
          + " push origin HEAD:topic; " + VCS + " rev-parse HEAD", RR_FILE)
rr_allow("message file: the same call, whose file has a Red-run line,",
         VCS + " branch --show-current; " + VCS + " add hooks/test_new.py && " + VCS + " commit -F good.txt && " + VCS
         + " push origin HEAD:topic; " + VCS + " rev-parse HEAD", RR_FILE)

# 14. A --trailer value is part of the message git writes (debt red-run-trailer-flag-skipped). A --trailer with no
# Red-run line clears nothing.
RR_TRAILER_PUSH = VCS + " commit -m m --trailer%s" + RR_PUSH_AFTER
rr_allow("message file: a commit -m with --trailer=Red-run: none: x, then a push", RR_TRAILER_PUSH % '="Red-run: none: x"',
         RR_HEREDOC)
rr_refuse("message file: a commit -m whose only --trailer is Co-Authored-By, then a push",
          RR_TRAILER_PUSH % ' "Co-Authored-By: x <x@example.invalid>"', RR_HEREDOC)

RR_HASH_LABEL = ("red-run: message file: a line that starts with # is kept, as git keeps it: the refusal of the push "
                 "names it as the commit's subject")
LOG_FAMILY[RR_HASH_LABEL] = FAMILY


def rr_hash_line_case():
    """git keeps a `#` line of an -F file, so a first line that starts with `#` is the commit's subject, and the refusal's
    row for the commit names it."""
    materialize(RR_FILE)
    got, reason = decide(_rr_case(_rr_file_commit("-F hash.txt"), RR_FILE))
    if got != "deny" or RR_RULE not in reason:
        return False, "a commit -F of a file with no Red-run line, then a push, is %s, want deny under %s: %s" % (
            got, RR_RULE, reason[:100])
    if "new # a kept line" not in reason:
        return False, "the refusal does not name the # line as the commit's subject: %s" % reason[:200]
    return True, "the refusal names the # line as the commit's subject"


LOG_CHECKS = LOG_CHECKS + ((RR_HASH_LABEL, rr_hash_line_case),)
