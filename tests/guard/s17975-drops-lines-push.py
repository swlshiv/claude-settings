# section 17975
FAMILY = "octopus-push"
# The drops-lines-trailer push refusal (decision silent-undo-check-design, the Push guard). A push whose unsent range holds a
# commit with a `Drops-lines:` line that git does not read as a trailer is refused: the line sits outside the last paragraph,
# or shares that paragraph with prose, so the silent-undo check excuses nothing. The range reader is octopus_push_hit's
# (hooks/guard_merge.py). The helpers are section 17973's and section 17500's; the fixtures are conflict-markers folders,
# so materialize_all leaves them to the cases that name them.
DL_RULE = "drops-lines-trailer"
DL_WHY = "Drops-lines: a.txt -- the lane changes a.txt"   # the line a lane writes; a misplaced one starts its own paragraph
DL_CO = "Co-Authored-By: Someone"
DL_MERGE = os.path.join(CMKROOT, "dl-merge")       # topic: one commit, then a two-parent merge of x whose line sits above Co-Authored-By
DL_PROSE = os.path.join(CMKROOT, "dl-prose")       # topic: a commit whose last paragraph holds prose and the line together
DL_MIDDLE = os.path.join(CMKROOT, "dl-middle")     # topic: a misplaced commit, then a clean commit on top, so the tip is clean
DL_CLEAN = os.path.join(CMKROOT, "dl-clean")       # topic: a commit whose last paragraph is one trailer block with the line and Co-Authored-By
DL_SAMEPATH = os.path.join(CMKROOT, "dl-samepath")  # topic: a misplaced line on a.txt, then a clean commit whose trailer names a.txt
DL_LITERAL = os.path.join(CMKROOT, "dl-literal")   # topic: the key mid-line, indented and backticked in prose, no line that starts with it
DL_RECORD = os.path.join(CMKROOT, "dl-record")     # topic: a misplaced line that names a record path, at the tip
DL_SHARED = os.path.join(CMKROOT, "dl-shared")     # origin/main holds a misplaced commit; topic merges origin/main, so the push sends none of it
DL_AMEND = os.path.join(CMKROOT, "dl-amend")       # topic: a misplaced tip, unpushed, which a same-call amend rewrites clean
DL_SAME = os.path.join(CMKROOT, "dl-same")         # topic at the base and pushed: nothing unpushed, so only a same-call message is judged
DL_MAIN = os.path.join(CMKROOT, "dl-main")         # main: a misplaced commit, unpushed; the destination is main
DL_PATHLESS = os.path.join(CMKROOT, "dl-pathless")  # topic: one commit whose prose line starts `Drops-lines:` with no ` -- `, a line no empty commit clears
DL_MIXED = os.path.join(CMKROOT, "dl-mixed")       # topic: a path-bearing misplaced commit, then a path-less misplaced commit
DL_PROSE_LINE = "Drops-lines: the macOS-jobs sentence of the CI daily-schedule line"   # a path-less key line: no ` -- ` in its value
# Acts a refusal must never name as its remedy (the forbidden targets of git-remedy-never-names-target).
DL_FORBIDDEN_REMEDY = ("push --force", "--force", "rebase", "amend a pushed commit")
# The one heredoc head and tail of a same-call message. section 43400 holds the same pair, but it loads after this one.
DL_HEREDOC_HEAD = VCS + ' commit -m "$(cat <<\'EOF\'\n'
DL_HEREDOC_TAIL = '\nEOF\n)" && ' + VCS + " push"


def _dl_commit(where, rel, text, *paragraphs):
    """Stage `rel` with `text` and commit it. Each paragraph is one `-m`, so git joins them as a lane's message reads."""
    _cmk_stage(where, rel, text)
    message = []
    for paragraph in paragraphs:
        message += ["-m", paragraph]
    _cmk_run(where, "commit", "-q", *message)


def _dl_read(where, rev):
    """The Drops-lines trailer values git reads in `rev`'s message: '' when git reads none."""
    return _cmk_run(where, "log", "-1", "--format=%(trailers:key=Drops-lines,valueonly)", rev)


def _dl_must(where, rev, read, what):
    """Stop the suite unless git reads a Drops-lines trailer in `rev` (`read` True) or none (False). A case's scope is
    read this way before its verdict is judged, so a fixture that holds the wrong message fails here, not as a wrong case."""
    got = bool(_dl_read(where, rev))
    if got != read:
        sys.exit("fixture setup failed in the drops-lines-trailer fixtures: %s: git reads a Drops-lines trailer in %r: %s, want %s"
                 % (what, rev, got, read))


def _dl_count(where, rng, want, what):
    """Stop the suite unless `rng` lists `want` commits, as git's rev-list reads it. `rng` is words, as `HEAD --not --remotes=origin`."""
    got = len(_cmk_run(where, "rev-list", *rng.split()).split())
    if got != want:
        sys.exit("fixture setup failed in the drops-lines-trailer fixtures: %s: %r lists %d commits, want %d"
                 % (what, rng, got, want))


def _build_dl_merge():
    _cmk_pushed(DL_MERGE, {"a.txt": "base\n"})
    _cmk_commit(DL_MERGE, "t1.txt", "t1\n", "topic one")
    _oct_branch(DL_MERGE, "x", "x.txt", "x\n")
    _oct_merge(DL_MERGE, "topic", ["x"], message="Merge x into topic\n\n" + DL_WHY + "\n\n" + DL_CO)
    _oct_must(DL_MERGE, "origin/topic..HEAD", [2], "the unpushed two-parent merge")
    _dl_must(DL_MERGE, "HEAD", False, "the line sits above Co-Authored-By, one paragraph up")


def _build_dl_prose():
    _cmk_pushed(DL_PROSE, {"a.txt": "base\n"})
    _dl_commit(DL_PROSE, "p.txt", "p\n", "Prose commit", "A prose line that ends the message.\n" + DL_WHY)
    _dl_must(DL_PROSE, "HEAD", False, "prose shares the last paragraph with the line")


def _build_dl_middle():
    _cmk_pushed(DL_MIDDLE, {"a.txt": "base\n"})
    _dl_commit(DL_MIDDLE, "m.txt", "m\n", "Middle commit", DL_WHY, DL_CO)
    _cmk_commit(DL_MIDDLE, "c.txt", "c\n", "clean commit on top")
    _dl_must(DL_MIDDLE, "HEAD~1", False, "the misplaced commit")
    _dl_must(DL_MIDDLE, "HEAD", False, "the clean tip")


def _build_dl_clean():
    _cmk_pushed(DL_CLEAN, {"a.txt": "base\n"})
    _dl_commit(DL_CLEAN, "c.txt", "c\n", "Clean commit", "Why the change.", DL_WHY + "\n" + DL_CO)
    _dl_must(DL_CLEAN, "HEAD", True, "the line is in the last paragraph with Co-Authored-By")


def _build_dl_samepath():
    _cmk_pushed(DL_SAMEPATH, {"a.txt": "base\n"})
    _dl_commit(DL_SAMEPATH, "m.txt", "m\n", "Misplaced commit", DL_WHY, DL_CO)
    _dl_commit(DL_SAMEPATH, "c.txt", "c\n", "Clean commit", "Why.", DL_WHY + "\n" + DL_CO)
    _dl_must(DL_SAMEPATH, "HEAD~1", False, "the misplaced commit")
    _dl_must(DL_SAMEPATH, "HEAD", True, "the later commit's trailer names a.txt")


def _build_dl_literal():
    _cmk_pushed(DL_LITERAL, {"a.txt": "base\n"})
    _dl_commit(DL_LITERAL, "l.txt", "l\n", "Explain the key",
               "We say Drops-lines: a.txt -- r in prose.\n  " + DL_WHY + "\nThe `" + DL_WHY + "` form is the key.", DL_CO)
    _dl_must(DL_LITERAL, "HEAD", False, "no line of the message starts with the key")


def _build_dl_record():
    _cmk_pushed(DL_RECORD, {"a.txt": "base\n"})
    _dl_commit(DL_RECORD, "r.txt", "r\n", "Record commit",
               "Drops-lines: docs/decisions/silent-undo-check-design.md -- superseded by a later record", DL_CO)
    _dl_must(DL_RECORD, "HEAD", False, "the record-path line sits above Co-Authored-By")


def _build_dl_shared():
    _cmk_pushed(DL_SHARED, {"a.txt": "base\n"})
    _cmk_run(DL_SHARED, "checkout", "-q", "-b", "src", "main")
    _dl_commit(DL_SHARED, "m.txt", "m\n", "Src commit", DL_WHY, DL_CO)
    _cmk_run(DL_SHARED, "push", "-q", "origin", "src:refs/heads/main")
    _dl_must(DL_SHARED, "origin/main", False, "the misplaced commit on origin/main")
    _cmk_run(DL_SHARED, "checkout", "-q", "topic")
    _cmk_run(DL_SHARED, "merge", "-q", "--no-ff", "--no-edit", "origin/main")
    _oct_must(DL_SHARED, "origin/topic..HEAD", [2], "the merge; the misplaced commit is in the tracking range too")
    _dl_count(DL_SHARED, "HEAD --not --remotes=origin", 1, "the merge alone is new to the remote")


def _build_dl_amend():
    _cmk_pushed(DL_AMEND, {"a.txt": "base\n"})
    _dl_commit(DL_AMEND, "m.txt", "m\n", "Tip commit", DL_WHY, DL_CO)
    _dl_must(DL_AMEND, "HEAD", False, "the unpushed tip is misplaced")
    write(os.path.join(DL_AMEND, "msg.txt"), "subj\n\n" + DL_WHY + "\n\n" + DL_CO + "\n")


def _build_dl_same():
    _cmk_pushed(DL_SAME, {"a.txt": "base\n"})
    _dl_count(DL_SAME, "origin/topic..HEAD", 0, "nothing is unpushed")
    # A message file that cite-by-id can read (a file it cannot read is its own refusal), holding a misplaced line. The
    # -F message is unjudged by this rule, so the line in it neither refuses nor excuses anything.
    write(os.path.join(DL_SAME, "msg.txt"), "subj\n\n" + DL_WHY + "\n\n" + DL_CO + "\n")


def _build_dl_main():
    _cmk_pushed(DL_MAIN, {"a.txt": "base\n"})
    _cmk_run(DL_MAIN, "checkout", "-q", "main")
    _dl_commit(DL_MAIN, "m.txt", "m\n", "Main commit", DL_WHY, DL_CO)
    # force-push reads the remote's URL, and a local bare path is no network remote, so the main refusal would go silent.
    # Give origin the network URL the default-branch fixtures use (PUSHREMOTE). The guard never contacts it.
    _cmk_run(DL_MAIN, "config", "remote.origin.url", PUSHREMOTE)


def _build_dl_pathless():
    _cmk_pushed(DL_PATHLESS, {"a.txt": "base\n"})
    _dl_commit(DL_PATHLESS, "p.txt", "p\n", "Prose line commit", DL_PROSE_LINE, DL_CO)
    _dl_must(DL_PATHLESS, "HEAD", False, "the path-less line sits above Co-Authored-By, one paragraph up")


def _build_dl_mixed():
    _cmk_pushed(DL_MIXED, {"a.txt": "base\n"})
    _dl_commit(DL_MIXED, "m.txt", "m\n", "Path commit", DL_WHY, DL_CO)
    _dl_commit(DL_MIXED, "p.txt", "p\n", "Prose line commit", DL_PROSE_LINE, DL_CO)
    _dl_must(DL_MIXED, "HEAD~1", False, "the path-bearing misplaced commit")
    _dl_must(DL_MIXED, "HEAD", False, "the path-less misplaced commit")


lazy_fixture([DL_MERGE], _build_dl_merge)
lazy_fixture([DL_PROSE], _build_dl_prose)
lazy_fixture([DL_MIDDLE], _build_dl_middle)
lazy_fixture([DL_CLEAN], _build_dl_clean)
lazy_fixture([DL_SAMEPATH], _build_dl_samepath)
lazy_fixture([DL_LITERAL], _build_dl_literal)
lazy_fixture([DL_RECORD], _build_dl_record)
lazy_fixture([DL_SHARED], _build_dl_shared)
lazy_fixture([DL_AMEND], _build_dl_amend)
lazy_fixture([DL_SAME], _build_dl_same)
lazy_fixture([DL_MAIN], _build_dl_main)
lazy_fixture([DL_PATHLESS], _build_dl_pathless)
lazy_fixture([DL_MIXED], _build_dl_mixed)


def dl_refuse(name, command, cwd):
    sh("drops-lines-trailer: %s is refused" % name, command, "deny", DL_RULE, cwd=cwd)


def dl_allow(name, command, cwd):
    sh("drops-lines-trailer: %s is allowed" % name, command, "allow", cwd=cwd)


# Refused: the range holds a commit whose Drops-lines line git does not read as a trailer. D1 is a
# lane's two-parent merge; its line is a paragraph above Co-Authored-By. It also pins a known false alarm: prose that
# starts a line with the key is refused, because the reader cannot tell prose from a lane's line.
dl_refuse("a push of a two-parent merge whose line sits in its own paragraph above Co-Authored-By", VCS + " push", DL_MERGE)
# D2, the same-call message: a commit made earlier in the call, whose line sits in a middle paragraph. Its message also holds
# a quoted `>`, which is text and no redirect: a cut there would unbalance the quote, leave the commit unread, and allow the push.
dl_refuse("a commit whose line sits in a middle paragraph, then a push, in one call",
          VCS + ' commit -m s -m "' + DL_WHY + '" -m "Why a > b." -m "' + DL_CO + '" && ' + VCS + " push", DL_SAME)
# A dry run between the commit and the real push. A dry run sends nothing, so it must not clear the commit the call made:
# the push that does send that commit is judged with it.
dl_refuse("a commit whose line sits in a middle paragraph, then a dry run and a push, in one call",
          VCS + ' commit -m s -m "' + DL_WHY + '" -m "' + DL_CO + '" && ' + VCS + " push --dry-run origin topic && "
          + VCS + " push origin topic", DL_SAME)
# D3, a heredoc message whose last paragraph holds prose and the line together: git reads no trailer there either.
dl_refuse("a heredoc commit whose last paragraph holds prose and the line, then a push",
          DL_HEREDOC_HEAD + "subj\n\nprose line\n" + DL_WHY + DL_HEREDOC_TAIL, DL_SAME)
dl_refuse("a pushed commit whose last paragraph holds prose and the line together", VCS + " push", DL_PROSE)
# D4, a misplaced commit below a clean one. The refusal names the empty-commit fix, which the remedy check reads in full.
sh("drops-lines-trailer: a misplaced commit below a clean commit is refused, and the refusal names the empty-commit fix",
   VCS + " push", "deny", DL_RULE, cwd=DL_MIDDLE, carries=("empty commit",))

# A path-less key line: prose that starts `Drops-lines:` with no ` -- `. No empty commit clears it, since a line with no path
# is never exempt, so the refusal says to reword the line before the push (the commit is unpushed). It names no forbidden remedy.
sh("drops-lines-trailer: a push of a path-less Drops-lines line is refused, and the refusal says to reword the line, not add an empty commit",
   VCS + " push", "deny", DL_RULE, cwd=DL_PATHLESS,
   carries=("reword",), lacks=("empty commit", "--allow-empty") + DL_FORBIDDEN_REMEDY)
# A mixed range: a path-bearing line gets the empty-commit fix, a path-less one the reword, so the refusal names both.
sh("drops-lines-trailer: a range with a path-less line and a path-bearing one is refused, and the refusal names both fixes",
   VCS + " push", "deny", DL_RULE, cwd=DL_MIXED, carries=("reword", "empty commit"))

# Allowed: a clean trailer block, a misplaced line that the remote already holds, and a path a later trailer names.
dl_allow("a push of a commit whose last paragraph is one trailer block with the line and Co-Authored-By", VCS + " push", DL_CLEAN)
dl_allow("a push of a topic that merges origin/main, whose misplaced commit origin/main already holds",
         VCS + " push origin topic", DL_SHARED)
dl_allow("a push of a misplaced line whose path a later commit's parsed trailer names", VCS + " push", DL_SAMEPATH)
dl_allow("a misplaced line whose path a later commit in the same call names in a parsed trailer",
         VCS + ' commit -m s -m "' + DL_WHY + '" -m "' + DL_CO + '" && '
         + VCS + ' commit --allow-empty -m t -m "' + DL_WHY + '" && ' + VCS + " push", DL_SAME)
# A4: a key that is mid-line, indented or backticked is prose. Only a line that starts with the key counts.
dl_allow("a push of a message that mentions the key mid-line, indented and backticked", VCS + " push", DL_LITERAL)

# A redirection is no push argument. git_call_of kept `2>&1` as a push word, so a bare push read it as the remote name:
# `--remotes=2>&1` names no ref, and the range judged all of HEAD's history, which holds the misplaced commit that origin/main
# already has. The same push without the redirect is allowed.
dl_allow("push redirect: a bare push with a merged-output redirect, 2>&1, whose misplaced commit origin/main holds is allowed",
         VCS + " push 2>&1", DL_SHARED)

# A5: a dry run and a deletion send nothing; a push to main is refused by force-push, and this rule does not name it.
dl_allow("a dry run, --dry-run, of a push whose range holds a misplaced line", VCS + " push --dry-run origin topic", DL_MIDDLE)
dl_allow("a dry run, -n, of a push whose range holds a misplaced line", VCS + " push -n origin topic", DL_MIDDLE)
dl_allow("a deletion push of one named branch, whose range holds a misplaced line", VCS + " push origin :topic", DL_MIDDLE)
sh("drops-lines-trailer: a push to main with a misplaced line is denied by force-push, not by this rule",
   VCS + " push origin main", "deny", PUSH_MAIN_RULE, cwd=DL_MAIN)

# A6: a message the guard cannot read (a -F file, or an amend with -F) leaves that commit unjudged.
dl_allow("a commit from a message file, -F, then a push, whose message the guard cannot read",
         VCS + " commit -F msg.txt && " + VCS + " push", DL_SAME)
dl_allow("an amend from a message file, --amend -F, then a push, whose message the guard cannot read",
         VCS + " commit --amend -F msg.txt && " + VCS + " push", DL_AMEND)

# A7: an amend that gives the misplaced tip a clean message, then a push. The message the amend writes is the tip's.
dl_allow("an amend that gives a misplaced tip a clean message, then a push",
         DL_HEREDOC_HEAD.replace("commit -m", "commit --amend -m", 1) + "Tip commit\n\nWhy.\n\n" + DL_WHY + "\n" + DL_CO
         + DL_HEREDOC_TAIL, DL_AMEND)
# The guard's own read of the tip fails. `HEAD^!` is a revision `git log` reads as the tip alone, but `rev-parse --verify`
# does not resolve it to one commit, so the guard cannot tell which commit the amend rewrites. A refusal must not come from
# the guard's own failed read, so the chain is allowed. git gives this answer on Windows too, so no stand-in git is needed.
dl_allow("an amend that gives a misplaced tip a clean message, then a push whose tip read does not resolve",
         VCS + ' commit --amend -m "Tip commit" -m "Why." && ' + VCS + " push origin HEAD^!:topic", DL_AMEND)
# A PowerShell here-string message is unreadable to the guard: its `@'` and `'@` delimiters are not message text, so that commit
# is unjudged and never refused. A clean trailer block in one is allowed, and so is a misplaced line in one.
DL_CLEAN_HERE = "Clean commit\n\nWhy the change.\n\n" + DL_WHY + "\n" + DL_CO
DL_MISPLACED_HERE = "Misplaced commit\n\n" + DL_WHY + "\n\nWhy the change."
sh("drops-lines-trailer: a PowerShell here-string commit with a clean trailer block, then a push, is allowed",
   VCS + " commit -m @'\n" + DL_CLEAN_HERE + "\n'@; " + VCS + " push", "allow", tool="PowerShell", cwd=DL_SAME)
sh("drops-lines-trailer: a PowerShell here-string commit with a misplaced line, then a push, is unjudged and allowed",
   VCS + " commit -m @'\n" + DL_MISPLACED_HERE + "\n'@; " + VCS + " push", "allow", tool="PowerShell", cwd=DL_SAME)
# A same-call amend judges its new message: a line in a middle paragraph of the new message is refused, whatever the old tip held.
dl_refuse("a same-call amend whose new message has a misplaced line, then a push, is refused",
          VCS + ' commit --amend -m "Tip commit" -m "' + DL_WHY + '" -m "Why." && ' + VCS + " push", DL_AMEND)

# A9: a misplaced line that names a record path is refused by this rule. cite-by-id reads a commit message at commit time, not
# a push, so no other rule speaks here, and the refusal names no record path.
sh("drops-lines-trailer: a misplaced line that names a record path is refused by this rule, and the refusal names no record path",
   VCS + " push", "deny", DL_RULE, cwd=DL_RECORD, lacks=("docs/decisions",))


def drops_remedy_case():
    """The refusal of a misplaced commit names the empty-commit fix and embeds the hint line that check_silent_undo's
    misplaced() returns for the range, read from that one home, not a restated copy. It names no forbidden remedy."""
    import check_silent_undo as dl_undo
    materialize(DL_MIDDLE)
    hint = dl_undo.misplaced(DL_MIDDLE, "origin/topic..HEAD")
    if len(hint) != 1:
        return False, "fixture: misplaced() gives %d hint lines, want 1: %r" % (len(hint), hint)
    got, reason = decide({
        "raw": None, "tool": "Bash", "cwd": DL_MIDDLE, "session": None,
        "env_path": None, "tool_input": {"command": VCS + " push"},
    })
    if got != "deny":
        return False, "expected deny, got %s" % got
    if hint[0] not in reason:
        return False, "the refusal does not embed the hint line %r: %s" % (hint[0], reason[:120])
    if "empty commit" not in reason:
        return False, "the refusal does not name the empty-commit fix: %s" % reason[:120]
    for word in DL_FORBIDDEN_REMEDY:
        if word in reason:
            return False, "the refusal names the forbidden remedy %r" % word
    return True, "refused; the refusal embeds misplaced()'s hint line and names the empty-commit fix, and no forbidden remedy"


DL_REMEDY_LABEL = "drops-lines-trailer: the refusal embeds the hint line and names the empty-commit fix, and no forbidden remedy"
