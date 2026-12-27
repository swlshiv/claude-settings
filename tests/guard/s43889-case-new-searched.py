# section 43889
FAMILY = "case-new-searched"  # the commit-time check on a `Case: new: none covers <behaviour>` line (rule case-new-searched)

# A Bash `git commit` whose -m holds `Case: new: none covers <behaviour>` is refused unless the session's transcript, or an
# agent it spawned, holds an item-search whose printed stores line names a test folder and whose words share a root with
# <behaviour>. A search over the decision stores alone, a search whose words share no root, and a grep do not back the line.
# A `Case: extended` commit passes with no search. The guard never judges whether the case is new. Each DENY row is refused
# on this rule, and each ALLOW row passes with nothing printed. A commit with two `Case: new` lines needs an item-search for
# each behaviour.
CNS_RULE = "case-new-searched"
CNS_BEHAVIOUR = "search the suite before a new case"  # the <behaviour> the commits below name
CNS_NEW_LINE = "Case: new: none covers " + CNS_BEHAVIOUR
CNS_EXT_LINE = "Case: extended lint/test_check_red_run.py::CaseNewCaptureCase.test_case_new_captures_the_behaviour"
CNS_DIR = os.path.join(ROOT, "case-new-searched")
CNS_UNSEARCHED = os.path.join(CNS_DIR, "unsearched.jsonl")  # the session ran git status and no search
CNS_DOCS = os.path.join(CNS_DIR, "docs-only.jsonl")  # the whole phrase, searched over the decision stores only
CNS_NOROOT = os.path.join(CNS_DIR, "no-root.jsonl")  # a 0-hit search of an unrelated word over tests/guard
CNS_HITS = os.path.join(CNS_DIR, "hits.jsonl")  # an item-search over tests/guard of "new case", with hits
CNS_AGENT = os.path.join(CNS_DIR, "agent-session.jsonl")  # no search of its own; the agent beside it holds the hits search
CNS_AGENT_FILE = os.path.join(CNS_DIR, "agent-session", "subagents", "agent-a1.jsonl")
# Agents a Workflow call started keep their transcripts one level down: <session>/subagents/workflows/<run id>/.
CNS_WF = os.path.join(CNS_DIR, "workflow-session.jsonl")  # no search of its own; an agent of its second run searched
CNS_WF_QUIET = os.path.join(CNS_DIR, "workflow-session", "subagents", "workflows", "wf_a", "agent-a1.jsonl")
CNS_WF_UNREADABLE = os.path.join(CNS_DIR, "workflow-session", "subagents", "workflows", "wf_b", "agent-a0.jsonl")  # a folder
CNS_WF_SEARCH = os.path.join(CNS_DIR, "workflow-session", "subagents", "workflows", "wf_b", "agent-a2.jsonl")
CNS_WFQ = os.path.join(CNS_DIR, "workflow-quiet.jsonl")  # no search of its own, and none by its workflow agent
CNS_WFQ_AGENT = os.path.join(CNS_DIR, "workflow-quiet", "subagents", "workflows", "wf_a", "agent-a1.jsonl")
CNS_TESTS_CMD = 'bin/item-search --in tests/guard "new case"'
CNS_DOCS_CMD = 'bin/item-search "search the suite before a new case"'
CNS_NOROOT_CMD = "bin/item-search --in tests/guard zzqxw"
CNS_TESTS_OUT = ("tests/guard/s43410-red-run-commit.py:12: a new case in the red run commit fixtures\n"
                 "2 hits in docs/decisions, docs/debts, docs/notes, docs/todo.md, tests/guard for new case")
CNS_DOCS_OUT = "2 hits in docs/decisions, docs/debts, docs/notes, docs/todo.md for search the suite before a new case"
CNS_NOROOT_OUT = "0 hits in tests/guard for zzqxw"
CNS_LINT_CMD = 'bin/item-search --in lint "new case"'  # the lint folder is a store whose files are tests only in part
CNS_LINT_TEST = os.path.join(CNS_DIR, "lint-test-hits.jsonl")  # that search, whose printed hit lines name a test file
CNS_LINT_NO_TEST = os.path.join(CNS_DIR, "lint-no-test-hits.jsonl")  # that search, whose printed hit lines name no test file
CNS_LINT_TEST_CRLF = os.path.join(CNS_DIR, "lint-test-crlf.jsonl")  # that search again, its printed lines CRLF as on Windows
CNS_LINT_TEST_OUT = ("lint/test_check_red_run.py:1061: # a new case is pinned by CaseNewCaptureCase\n"
                     "2 hits in docs/decisions, docs/debts, docs/notes, docs/todo.md, lint for new case")
CNS_LINT_NO_TEST_OUT = ("docs/decisions/case-new-searched.md:18: a new case is pinned by the guard\n"
                        "lint/check_red_run.py:77: a new case line of the commit message\n"
                        "2 hits in docs/decisions, docs/debts, docs/notes, docs/todo.md, lint for new case")
# A checkout in miniature, read as the cwd of a commit: lint holds a test file, and the docs hold none.
CNS_REPO = os.path.join(ROOT, "cns-repo")
CNS_REPO_TEST = os.path.join(CNS_REPO, "lint", "test_x.py")
CNS_REPO_SRC = os.path.join(CNS_REPO, "lint", "x.py")
CNS_REPO_DOC = os.path.join(CNS_REPO, "docs", "decisions", "x.md")
CNS_REPO_LINT_ABS = CNS_REPO.replace("\\", "/") + "/lint"  # the lint folder by its absolute path, as a Windows user types `--in`
CNS_ABS_LINT_CMD = 'bin/item-search --in %s "new case"' % CNS_REPO_LINT_ABS
CNS_ABS_LINT = os.path.join(CNS_DIR, "abs-lint-hits.jsonl")  # that search: its stores line names the folder by the absolute label
# The hit lines print repo-relative paths whatever `--in` names, so the test file's hit is `lint/test_x.py`, not an absolute path.
CNS_ABS_LINT_OUT = ("docs/decisions/case-new-searched.md:18: a new case is pinned by the guard\n"
                    "lint/test_x.py:1: # a new case is pinned by the guard\n"
                    "2 hits in docs/decisions, docs/debts, docs/notes, docs/todo.md, %s for new case" % CNS_REPO_LINT_ABS)
CNS_CAP_LINT = os.path.join(CNS_DIR, "capped-lint.jsonl")  # an item-search over lint, capped: its shown hits are all docs
CNS_CAP_DOCS = os.path.join(CNS_DIR, "capped-docs.jsonl")  # the whole phrase over the decision stores, capped the same way
# item-search shows at most SHOWN_MAX (40) hit lines across its stores, then `(N more hits not shown)`, then the count line.
CNS_CAP_HITS = "\n".join("docs/decisions/case-new-searched.md:%d: a new case is pinned by the guard" % n for n in range(1, 41))
CNS_CAP_LINT_OUT = (CNS_CAP_HITS + "\n(12 more hits not shown)\n"
                    "52 hits in docs/decisions, docs/debts, docs/notes, docs/todo.md, lint for new case")
CNS_CAP_DOCS_OUT = (CNS_CAP_HITS + "\n(12 more hits not shown)\n"
                    "52 hits in docs/decisions, docs/debts, docs/notes, docs/todo.md for search the suite before a new case")
CNS_CAP_LINT_CRLF = os.path.join(CNS_DIR, "capped-lint-crlf.jsonl")  # the capped lint search again, its printed lines CRLF as on Windows
CNS_PIPE_BEHAVIOUR = "refuse a piped git write"  # the second behaviour of a two-line commit: no root in common with "new case"
CNS_PIPE_LINE = "Case: new: none covers " + CNS_PIPE_BEHAVIOUR
CNS_PIPE_CMD = 'bin/item-search --in tests/guard "piped git"'
CNS_PIPE_OUT = ("tests/guard/s42841-readonly-shell-write.py:7: a piped git write is refused\n"
                "2 hits in docs/decisions, docs/debts, docs/notes, docs/todo.md, tests/guard for piped git")
CNS_TWO = os.path.join(CNS_DIR, "two-searches.jsonl")  # the "new case" search, then a "piped git" search: each behaviour backed


def cns_searched(tool_id, command, text, eol="\n"):
    """One paired Bash call of an item-search and its printed result. `eol` is the printed line end: a CRLF result (a Windows
    console or a transcript written on Windows) is the same text with "\\r\\n" line ends, and a final one, as the transcript holds it."""
    if eol != "\n":
        text = text.replace("\n", eol) + eol
    return [role_use(tool_id, "Bash", {"command": command}), role_result(tool_id, text)]


def write_cns_transcripts():
    os.makedirs(os.path.dirname(CNS_AGENT_FILE), exist_ok=True)
    os.makedirs(os.path.dirname(CNS_REPO_TEST), exist_ok=True)
    os.makedirs(os.path.dirname(CNS_REPO_DOC), exist_ok=True)
    for path, text in ((CNS_REPO_TEST, "def test_x():\n    pass\n"), (CNS_REPO_SRC, "X = 1\n"), (CNS_REPO_DOC, "# x\n")):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
    unsearched = [role_said("Commit the new case."), role_use("u1", "Bash", {"command": "git status"}), role_result("u1", "")]
    for path in (CNS_WF_QUIET, CNS_WF_SEARCH, CNS_WFQ_AGENT):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    os.makedirs(CNS_WF_UNREADABLE, exist_ok=True)
    for path, lines in ((CNS_UNSEARCHED, unsearched), (CNS_AGENT, unsearched),
                        (CNS_WF, unsearched), (CNS_WF_QUIET, unsearched), (CNS_WFQ, unsearched), (CNS_WFQ_AGENT, unsearched),
                        (CNS_WF_SEARCH, cns_searched("w1", CNS_TESTS_CMD, CNS_TESTS_OUT)),
                        (CNS_DOCS, cns_searched("d1", CNS_DOCS_CMD, CNS_DOCS_OUT)),
                        (CNS_NOROOT, cns_searched("z1", CNS_NOROOT_CMD, CNS_NOROOT_OUT)),
                        (CNS_HITS, cns_searched("h1", CNS_TESTS_CMD, CNS_TESTS_OUT)),
                        (CNS_AGENT_FILE, cns_searched("a1", CNS_TESTS_CMD, CNS_TESTS_OUT)),
                        (CNS_LINT_TEST, cns_searched("l1", CNS_LINT_CMD, CNS_LINT_TEST_OUT)),
                        (CNS_LINT_NO_TEST, cns_searched("l2", CNS_LINT_CMD, CNS_LINT_NO_TEST_OUT)),
                        (CNS_LINT_TEST_CRLF, cns_searched("l3", CNS_LINT_CMD, CNS_LINT_TEST_OUT, eol="\r\n")),
                        (CNS_CAP_LINT, cns_searched("c1", CNS_LINT_CMD, CNS_CAP_LINT_OUT)),
                        (CNS_CAP_LINT_CRLF, cns_searched("c3", CNS_LINT_CMD, CNS_CAP_LINT_OUT, eol="\r\n")),
                        (CNS_ABS_LINT, cns_searched("b1", CNS_ABS_LINT_CMD, CNS_ABS_LINT_OUT)),
                        (CNS_CAP_DOCS, cns_searched("c2", CNS_DOCS_CMD, CNS_CAP_DOCS_OUT)),
                        (CNS_TWO, cns_searched("h1", CNS_TESTS_CMD, CNS_TESTS_OUT) + cns_searched("p1", CNS_PIPE_CMD, CNS_PIPE_OUT))):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([CNS_UNSEARCHED, CNS_AGENT, CNS_DOCS, CNS_NOROOT, CNS_HITS, CNS_AGENT_FILE, CNS_LINT_TEST, CNS_LINT_NO_TEST, CNS_LINT_TEST_CRLF,
              CNS_CAP_LINT, CNS_CAP_LINT_CRLF, CNS_CAP_DOCS, CNS_TWO, CNS_ABS_LINT, CNS_REPO, CNS_REPO_TEST, CNS_REPO_SRC, CNS_REPO_DOC,
              CNS_WF, CNS_WF_QUIET, CNS_WF_UNREADABLE, CNS_WF_SEARCH, CNS_WFQ, CNS_WFQ_AGENT],
             write_cns_transcripts)


def cns_commit(line, *more):
    """A commit whose -m values hold `line`, then each of `more`, one -m each. The word git is assembled from parts, as the
    other section files do."""
    return VCS + ' commit -m "add the search check"' + "".join(' -m "%s"' % text for text in (line,) + more)


def cns_refuse(name, transcript, line, command=None, cwd=NOGIT):
    """A commit the rule refuses: its line claims a new case, and the transcript backs no search of a test folder for it.
    `command` is the whole commit call when the message is not a -m line (default: cns_commit(line)). `cwd` is the commit's
    folder, which a capped search reads its tree from."""
    add("case-new-searched: " + name, "deny", rule=CNS_RULE, carries=("item-search",), tool="Bash", cwd=cwd,
        transcript=transcript, command=cns_commit(line) if command is None else command)


def cns_allow(name, transcript, line, command=None, cwd=NOGIT):
    """A commit the rule passes: no new-case line, or a line that a search of a test folder backs. `command` and `cwd` as in
    cns_refuse."""
    add("case-new-searched: " + name, "allow", silent=True, tool="Bash", cwd=cwd, transcript=transcript,
        command=cns_commit(line) if command is None else command)


# The message from a heredoc: `-F -` reads the body from stdin, and `-m "$(cat <<'EOF' ...)"` takes the body as its message.
CNS_HEREDOC_F = VCS + " commit -F - <<'EOF'\nadd the search check\n\n" + CNS_NEW_LINE + "\nEOF"
CNS_HEREDOC_SUB = VCS + " commit -m \"$(cat <<'EOF'\nadd the search check\n\n" + CNS_NEW_LINE + "\nEOF\n)\""
# A `#`, a `;` and an apostrophe sit in the behaviour's words, inside the double quotes of -m. The words a search shares a
# root with come after all three, so a parse that cuts the line at any one of them loses the claim.
CNS_PUNCT_BEHAVIOUR = "search the suite # ; don't new case"
CNS_PUNCT_LINE = "Case: new: none covers " + CNS_PUNCT_BEHAVIOUR

cns_refuse("a Case: new line with no item-search this session is refused", CNS_UNSEARCHED, CNS_NEW_LINE)
cns_refuse("an item-search of the whole phrase over the decision stores only, naming no test folder, is refused",
           CNS_DOCS, CNS_NEW_LINE)
cns_refuse("an item-search over tests/guard whose words share no root with the behaviour is refused",
           CNS_NOROOT, CNS_NEW_LINE)
cns_refuse("a Case: new line in a heredoc given as -F - is refused with no item-search this session", CNS_UNSEARCHED,
           CNS_NEW_LINE, command=CNS_HEREDOC_F)
cns_refuse("a Case: new line in a heredoc inside -m $(cat) is refused with no item-search this session", CNS_UNSEARCHED,
           CNS_NEW_LINE, command=CNS_HEREDOC_SUB)
cns_refuse("a -m with a #, a ; and an apostrophe in the behaviour is refused with no item-search this session", CNS_UNSEARCHED,
           CNS_PUNCT_LINE)
cns_refuse("an item-search over lint whose hit lines name no test file is refused", CNS_LINT_NO_TEST, CNS_NEW_LINE)

cns_allow("an item-search over tests/guard with the behaviour's words and hits is allowed", CNS_HITS, CNS_NEW_LINE)
cns_allow("an item-search that ran in an agent the session spawned is allowed", CNS_AGENT, CNS_NEW_LINE)
# The first run's agent searched nothing and one file of the second run cannot be read: the search beside them still counts.
cns_allow("an item-search that ran in an agent of a Workflow run is allowed", CNS_WF, CNS_NEW_LINE)
cns_refuse("a Workflow agent that ran no item-search backs nothing", CNS_WFQ, CNS_NEW_LINE)
cns_allow("a Case: extended commit with no search is allowed", CNS_UNSEARCHED, CNS_EXT_LINE)
cns_allow("a Case: new line in a heredoc given as -F - is allowed with a backed item-search", CNS_HITS, CNS_NEW_LINE,
          command=CNS_HEREDOC_F)
cns_allow("a Case: new line in a heredoc inside -m $(cat) is allowed with a backed item-search", CNS_HITS, CNS_NEW_LINE,
          command=CNS_HEREDOC_SUB)
cns_allow("a -m with a #, a ; and an apostrophe in the behaviour is allowed with a backed item-search", CNS_HITS,
          CNS_PUNCT_LINE)
cns_allow("an item-search over lint whose hit lines name a test file, with the behaviour's words, is allowed", CNS_LINT_TEST,
          CNS_NEW_LINE)
# The same search with the folder named by its absolute path: the hit lines still name the test file by its repo-relative path.
cns_allow("an item-search over lint whose hit lines name a test file, with an absolute --in label, is allowed", CNS_ABS_LINT,
          CNS_NEW_LINE, cwd=CNS_REPO)
# Uncapped, so the count line is the one that must read with CRLF ends: the test hit is then found as the LF row finds it.
cns_allow("an item-search over lint, CRLF line ends, whose hit lines name a test file, is allowed", CNS_LINT_TEST_CRLF,
          CNS_NEW_LINE)
# A capped search printed at most 40 hit lines, so the test-folder hit may be one it left out: the folder is read from the tree.
cns_allow("a capped item-search over lint, whose shown hits are all docs, is allowed when lint holds a test file", CNS_CAP_LINT,
          CNS_NEW_LINE, cwd=CNS_REPO)
# The same capped search as Windows prints it: each line ends in CRLF, so the `(N more hits not shown)` line still reads as capped.
cns_allow("a capped item-search over lint, CRLF line ends, whose shown hits are all docs, is allowed when lint holds a test file",
          CNS_CAP_LINT_CRLF, CNS_NEW_LINE, cwd=CNS_REPO)
cns_refuse("a capped item-search over the decision stores, where no folder holds a test file, is refused", CNS_CAP_DOCS,
           CNS_NEW_LINE, cwd=CNS_REPO)
# A cwd that is not an absolute folder gives no root to read the tree from. A missing cwd does not: the guard then reads its own folder.
cns_refuse("a capped item-search over lint is refused when its cwd is not an absolute folder", CNS_CAP_LINT, CNS_NEW_LINE,
           cwd="cns-repo")
# Two `Case: new` lines in one commit: each behaviour needs an item-search of its own. CNS_HITS backs only the first, so the
# commit is refused. The control holds a second search for the second behaviour, so the same commit is allowed.
cns_refuse("two Case: new lines, an item-search backs only the first, is refused", CNS_HITS, CNS_NEW_LINE,
           command=cns_commit(CNS_NEW_LINE, CNS_PIPE_LINE))
cns_allow("two Case: new lines, an item-search backs each, is allowed", CNS_TWO, CNS_NEW_LINE,
          command=cns_commit(CNS_NEW_LINE, CNS_PIPE_LINE))


def cns_opens(line, transcript):
    """(verdict, reason, opens) of one commit of `line`, as guard_probe reads it."""
    return guard_opens("Bash", {"command": cns_commit(line)}, transcript)


def cns_control_check():
    """Scope before subject: the probe sees the transcript open on a Case: new commit that a search backs. Without that
    read, the bound below proves nothing."""
    verdict, reason, opened = cns_opens(CNS_NEW_LINE, CNS_HITS)
    if verdict == "error":
        return False, "the guard run failed under the open counter: %s" % reason
    if opened == 0:
        return False, "a Case: new commit with a backed search opened its transcript 0 times, so the probe sees no read"
    return True, "a Case: new commit with a backed search opened its transcript %d time(s)" % opened


def cns_bound_check():
    """Cost pin: a Case: new commit that a search backs is allowed, and opens its transcript at most once."""
    verdict, reason, opened = cns_opens(CNS_NEW_LINE, CNS_HITS)
    if verdict == "error":
        return False, "the guard run failed under the open counter: %s" % reason
    if verdict != "allow":
        return False, "a Case: new commit backed by a search was not allowed: %s" % reason[:100]
    if opened > 1:
        return False, "a Case: new commit opened its transcript %d times, not at most 1" % opened
    return True, "a Case: new commit with a backed search opens its transcript %d time(s)" % opened


def cns_extended_check():
    """Cost pin: a Case: extended commit opens no transcript."""
    verdict, reason, opened = cns_opens(CNS_EXT_LINE, CNS_UNSEARCHED)
    if verdict == "error":
        return False, "the guard run failed under the open counter: %s" % reason
    if opened:
        return False, "a Case: extended commit opened its transcript %d time(s), not 0" % opened
    return True, "a Case: extended commit opens its transcript 0 times"


CNS_CONTROL_LABEL = "case-new-searched: the probe sees a transcript open on a Case: new commit that a search backs"
CNS_BOUND_LABEL = "case-new-searched: a Case: new commit opens its transcript at most once"
CNS_EXTENDED_LABEL = "case-new-searched: a Case: extended commit opens no transcript"
for _label, _check in ((CNS_CONTROL_LABEL, cns_control_check), (CNS_BOUND_LABEL, cns_bound_check),
                       (CNS_EXTENDED_LABEL, cns_extended_check)):
    LOG_FAMILY[_label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((_label, _check),)
