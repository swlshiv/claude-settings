# section 43890
# The commit-time check on a Refuter line in a plan (rule refuter-line-unread, decision plan-needs-refuter). A Bash `git
# commit` whose staged change adds a `Refuter: <role> <model>, <date>, <verdict>` line (plain or bold) to a plan in the
# plans home is refused unless the session's transcript holds one finished refuter run whose report opens with that verdict
# word and whose finish date, in US Central time, is that date. The date and the verdict come from the same run.
# A commit that adds no such line, or edits a plan whose line its parent already holds, is not judged. An unreadable
# transcript allows with one stderr line, as case-new-searched does.
FAMILY = "refuter-line-unread"

RU_RULE = "refuter-line-unread"
RU_REMEDY = "spawn a refuter on the plan, then copy its date and verdict"  # the next step, in plain words, every refusal names
RU_NONE = "no refuter has finished in this session"  # the cause when the transcript holds no finished refuter run
RU_MISMATCH = "the line's date and verdict match no finished refuter run"  # the cause when a run finished and none matches
RU_FAIL_OPEN = "refuter-line-unread check failed open"  # the stderr start of an unknown read, as case-new-searched prints it
RU_NO_TRANSCRIPT = "the call has no session transcript to read"
RU_ROOT = os.path.join(ROOT, "refuter-line")
RU_PLAN = "docs/plans/trial-day.md"  # the plans home is docs/plans in a repo rolled out to lint/layout.json
RU_COMMIT = VCS + ' commit -m "add the trial-day plan"'
RU_MERGE_COMMIT = VCS + " commit --no-edit"  # closes a merge that is conflicted and resolved in the index
RU_AGENT = "a1b2c3d4e5f60718"  # the id an agent's own call carries; its commit reads the parent's transcript

# A refuter's report opens with its verdict word on its first line. Its premises may say holds or fails as well.
RU_HOLDS = "holds\n\nNo premise fails, and no simpler route keeps the outcome."
RU_REFUTED = "refuted\n\nThe plan does not reach the task outcome."
RU_BODY_WORD = "revise\n\nPremise 1 holds. Premise 2 fails: the check reads the word, not the writer."

# The transcript stamps each record in UTC, and a run's date is read in US Central time, CST (UTC-6) or CDT (UTC-5) in
# summer. The evening run below falls on the day before its UTC day; the summer run falls after midnight in CDT.
RU_START_EVE, RU_END_EVE = "2026-12-12T03:20:00.000Z", "2026-12-12T03:30:00.000Z"
RU_START_DAY, RU_END_DAY = "2026-12-12T19:50:00.000Z", "2026-12-12T20:05:00.000Z"
RU_START_EARLY, RU_END_EARLY = "2026-12-11T17:40:00.000Z", "2026-12-11T18:00:00.000Z"
RU_START_CDT, RU_END_CDT = "2026-07-01T05:10:00.000Z", "2026-07-01T05:30:00.000Z"
RU_QUIET = "2026-12-01T12:00:00.000Z"  # the finish of an explore run that is no refuter
RU_OTHER_BRIEF = "Refute docs/plans/launch-week.md."  # a brief that names another plan by its file name
RU_NAMED_BRIEF = "Refute docs/plans/trial-day.md."  # a brief that names this plan by its file name
RU_NAMED_REPORT = "holds\n\nThe trial-day plan holds: no premise fails."  # a report that names this plan by its slug


def ru_plan(line):
    """A plan whose one refuter line is `line`."""
    return "# Trial day\n\n" + line + "\n"


def ru_at(line, when):
    """A transcript line with the timestamp the harness gives each record."""
    rec = json.loads(line)
    rec["timestamp"] = when
    return json.dumps(rec)


def ru_run(tool_id, role, report, start, end, brief="Refute the plan."):
    """One finished Agent run of `role`: its call stamped `start`, its brief `brief`, and its result, whose text is `report`,
    stamped `end`."""
    result = {"status": "completed", "agentId": RU_AGENT, "agentType": role}
    return [ru_at(role_use(tool_id, "Agent", {"subagent_type": role, "prompt": brief}), start),
            ru_at(role_result(tool_id, report, result), end)]


def ru_unfinished(tool_id, role, start):
    """An Agent call with no result yet: the run has not finished."""
    return [ru_at(role_use(tool_id, "Agent", {"subagent_type": role, "prompt": "Refute the plan."}), start)]


def ru_async(tool_id, role, start):
    """An Agent call whose start result launches a background run: that run has not finished either."""
    text = "Async agent launched successfully.\nagentId: " + RU_AGENT
    launched = {"isAsync": True, "status": "async_launched", "agentId": RU_AGENT, "agentType": role}
    return ru_unfinished(tool_id, role, start) + [ru_at(role_result(tool_id, text, launched), start)]


def _ru_quiet_runs():
    """Forty finished explore runs and no refuter: a full-size transcript that holds one refuter run after them."""
    lines = []
    for n in range(40):
        lines += ru_run("x%d" % n, "Explore", "holds\n\nNot a plan.", RU_QUIET, RU_QUIET)
    return lines


def ru_message(send_id, when):
    """A SendMessage call to the agent RU_AGENT, which resumes it."""
    return ru_at(role_use(send_id, "SendMessage", {"to": RU_AGENT, "message": "Check the verdict again.", "summary": "Recheck"}), when)


def ru_resumed(send_id, report, when):
    """The completion of the agent RU_AGENT, resumed by the message `send_id`, as the transcript holds it: a queue-operation whose
    content is its task notification, keyed by the agent's task id and by the message's tool-use id."""
    text = ("<task-notification>\n<task-id>%s</task-id>\n<tool-use-id>%s</tool-use-id>\n<output-file>resumed.output</output-file>\n"
            "<status>completed</status>\n<summary>Agent resumed</summary>\n<result>%s</result>\n</task-notification>"
            % (RU_AGENT, send_id, report))
    return ru_at(json.dumps({"type": "queue-operation", "operation": "enqueue", "content": text}), when)


RU_TRANSCRIPTS = {
    "none": [role_use("b1", "Bash", {"command": "git status"}), role_result("b1", "")],
    "unfinished": ru_unfinished("r1", "refuter", RU_START_DAY),
    "async": ru_async("r1", "refuter", RU_START_DAY),
    "explore": ru_run("e1", "Explore", RU_HOLDS, RU_START_DAY, RU_END_DAY),
    "day": ru_run("r1", "refuter", RU_HOLDS, RU_START_DAY, RU_END_DAY),
    "eve": ru_run("r1", "refuter", RU_HOLDS, RU_START_EVE, RU_END_EVE),
    "cdt": ru_run("r1", "refuter", RU_HOLDS, RU_START_CDT, RU_END_CDT),
    "refuted": ru_run("r1", "refuter", RU_REFUTED, RU_START_DAY, RU_END_DAY),
    "body": ru_run("r1", "refuter", RU_BODY_WORD, RU_START_DAY, RU_END_DAY),
    "two": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY)
            + ru_run("r2", "refuter", RU_REFUTED, RU_START_DAY, RU_END_DAY)),
    "many": _ru_quiet_runs() + ru_run("r1", "refuter", RU_HOLDS, RU_START_DAY, RU_END_DAY),
    "compacted": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY)
                  + [ru_at(json.dumps({"type": "system", "subtype": "compact_boundary"}), RU_START_DAY),
                     ru_at(json.dumps({"type": "user", "message": {"role": "user", "content":
                                          "This session is being continued from a previous conversation that ran out of context."}}),
                              RU_START_DAY),
                     ru_at(role_use("b2", "Bash", {"command": "git status"}), RU_START_DAY)]),
    "other-plan": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY, brief=RU_OTHER_BRIEF)
                   + ru_run("r2", "refuter", RU_HOLDS, RU_START_DAY, RU_END_DAY)),
    "named-brief": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY, brief=RU_NAMED_BRIEF)
                    + ru_run("r2", "refuter", RU_HOLDS, RU_START_DAY, RU_END_DAY)),
    "named-report": (ru_run("r1", "refuter", RU_NAMED_REPORT, RU_START_EARLY, RU_END_EARLY)
                     + ru_run("r2", "refuter", RU_HOLDS, RU_START_DAY, RU_END_DAY)),
    "two-named": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY, brief=RU_NAMED_BRIEF)
                  + ru_run("r2", "refuter", RU_REFUTED, RU_START_DAY, RU_END_DAY, brief=RU_NAMED_BRIEF)),
    "heading": ru_run("r1", "refuter", "## Verdict\nrevise\n\nPremise 1 holds. Premise 2 holds.", RU_START_DAY, RU_END_DAY),
    "bold-verdict": ru_run("r1", "refuter", "**Verdict: revise.**\n\nPremise 1 holds.", RU_START_DAY, RU_END_DAY),
    "resumed": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY)
                + [ru_message("s1", RU_START_DAY), ru_resumed("s1", RU_REFUTED, RU_END_DAY)]),
    "resumed-explore": (ru_run("e1", "Explore", "holds\n\nNot a plan.", RU_QUIET, RU_QUIET)
                        + [ru_message("s2", RU_START_DAY), ru_resumed("s2", "holds\n\nNot a plan.", RU_END_DAY)]),
}
RU_TRANSCRIPT_PATHS = {key: os.path.join(RU_ROOT, "transcript", key + ".jsonl")
                       for key in list(RU_TRANSCRIPTS) + ["bad"]}

# The line each staged plan adds. Its date and verdict are what the cases below judge.
RU_LINE = {
    "1211-holds": "Refuter: refuter opus, 2026-12-11, holds",
    "1212-holds": "Refuter: refuter opus, 2026-12-12, holds",
    "1212-refuted": "Refuter: refuter opus, 2026-12-12, refuted",
    "1211-refuted": "Refuter: refuter opus, 2026-12-11, refuted",
    "0630-holds": "Refuter: refuter opus, 2026-06-30, holds",
    "0701-holds": "Refuter: refuter opus, 2026-07-01, holds",
    "bold-1211-holds": "**Refuter:** refuter opus, 2026-12-11, holds",
    "1212-revise": "Refuter: refuter opus, 2026-12-12, revise",
}
RU_OLD_PLAN = "docs/plans/trial-day-draft.md"  # the plan a moved-plan commit renames to RU_PLAN
RU_REPOS = {key: os.path.join(RU_ROOT, "repo", key)
            for key in list(RU_LINE) + ["noline", "head", "outside", "moved-plain", "moved-rewrite", "merge", "merge-new",
                                        "rewrap", "rewrap-joined", "verdict-change"]}


def _ru_git(where, *args):
    done = run_vcs(where, *IDENT, *args)
    if done.returncode != 0:
        sys.exit("fixture setup failed in the refuter-line fixtures: %s %s in %r: %s"
                 % (VCS, " ".join(args), where, done.stderr.strip()))


def _ru_checkout(where, base, staged, removed=()):
    """A checkout whose base commit holds `base` and the rolled-out layout, moved onto branch `topic`, with `staged` written
    and added and each path in `removed` deleted, all in the index. The commit under test is no commit on main."""
    files = dict(base)
    files[".claude/layout-extras.json"] = '{"kinds": {}, "rolled-out": true}\n'  # lint/layout.py refuses a file with no kinds key
    make_repo(where, files)
    _ru_git(where, "checkout", "-q", "-b", "topic")
    for rel in removed:
        _ru_git(where, "rm", "-q", rel)
    for rel, text in staged.items():
        write(os.path.join(where, rel), text)
        _ru_git(where, "add", rel)


def _ru_merge(where, resolved):
    """A merge of main into topic that conflicts on the draft's one line. The resolution `resolved` is staged and not committed,
    so MERGE_HEAD is main, and main holds the line 1211-holds."""
    make_repo(where, {RU_PLAN: "# Trial day\n\nDraft.\n", ".claude/layout-extras.json": '{"kinds": {}, "rolled-out": true}\n'})
    _ru_git(where, "checkout", "-q", "-b", "topic")
    write(os.path.join(where, RU_PLAN), "# Trial day\n\nDraft, edited on topic.\n")
    _ru_git(where, "commit", "-q", "-a", "-m", "Edit the draft on topic")
    _ru_git(where, "checkout", "-q", "main")
    write(os.path.join(where, RU_PLAN), "# Trial day\n\nDraft, edited on main.\n" + RU_LINE["1211-holds"] + "\n")
    _ru_git(where, "commit", "-q", "-a", "-m", "Add the refuter line on main")
    _ru_git(where, "checkout", "-q", "topic")
    run_vcs(where, *IDENT, "merge", "--no-edit", "main")
    _require_conflict(where, RU_PLAN)
    write(os.path.join(where, RU_PLAN), resolved)
    _ru_git(where, "add", RU_PLAN)


def _ru_build():
    readme = {"README.md": "trial day\n"}
    for key, line in RU_LINE.items():
        _ru_checkout(RU_REPOS[key], readme, {RU_PLAN: ru_plan(line)})
    _ru_checkout(RU_REPOS["noline"], readme, {RU_PLAN: "# Trial day\n\nNo review yet.\n"})
    # The base commit holds the line; the staged change adds a line of other text, so the line is not added.
    _ru_checkout(RU_REPOS["head"], {RU_PLAN: ru_plan(RU_LINE["1211-holds"])},
                 {RU_PLAN: ru_plan(RU_LINE["1211-holds"]) + "More text.\n"})
    _ru_checkout(RU_REPOS["outside"], readme, {"docs/decisions/trial-day.md": ru_plan(RU_LINE["1211-holds"])})
    # The plan moves to a new name with its old line: the base holds the old plan, the change deletes it and adds the new one.
    old_plan = ru_plan(RU_LINE["1211-holds"])
    _ru_checkout(RU_REPOS["moved-plain"], {RU_OLD_PLAN: old_plan}, {RU_PLAN: old_plan}, removed=[RU_OLD_PLAN])
    rewritten = "# Trial day, rewritten\n\n" + "".join("Step %d: a new paragraph that shares no words with the old plan.\n"
                                                      % n for n in range(12)) + RU_LINE["1211-holds"] + "\n"
    _ru_checkout(RU_REPOS["moved-rewrite"], {RU_OLD_PLAN: old_plan + "".join("Old step %d: the first draft.\n" % n
                                                                       for n in range(12))},
                 {RU_PLAN: rewritten}, removed=[RU_OLD_PLAN])
    _ru_checkout(RU_REPOS["rewrap"], {RU_PLAN: ru_plan(RU_LINE["1211-holds"])},
                 {RU_PLAN: "# Trial day\n\nRefuter: refuter opus, 2026-12-11,\nholds\n"})
    _ru_checkout(RU_REPOS["rewrap-joined"], {RU_PLAN: ru_plan(RU_LINE["1211-holds"]) + "The lane builds the plan as written.\n"},
                 {RU_PLAN: "# Trial day\n\n" + RU_LINE["1211-holds"] + " The lane builds the plan as written.\n"})
    _ru_checkout(RU_REPOS["verdict-change"], {RU_PLAN: ru_plan(RU_LINE["1211-holds"])}, {RU_PLAN: ru_plan(RU_LINE["1211-refuted"])})
    _ru_merge(RU_REPOS["merge"], "# Trial day\n\nDraft, edited on topic and main.\n" + RU_LINE["1211-holds"] + "\n")
    _ru_merge(RU_REPOS["merge-new"], "# Trial day\n\nDraft, edited on topic and main.\n" + RU_LINE["1212-holds"] + "\n")
    for key, lines in RU_TRANSCRIPTS.items():
        write(RU_TRANSCRIPT_PATHS[key], "\n".join(lines) + "\n")
    os.makedirs(os.path.dirname(RU_TRANSCRIPT_PATHS["bad"]), exist_ok=True)
    with open(RU_TRANSCRIPT_PATHS["bad"], "wb") as handle:
        handle.write(b"\xff\xfe not a transcript\n")  # not UTF-8: the read fails


lazy_fixture(list(RU_REPOS.values()) + list(RU_TRANSCRIPT_PATHS.values()), _ru_build)


def ru_refuse(name, repo, transcript, cause, agent_id=None):
    """A commit the rule refuses. `cause` is the one reason the refusal names: RU_NONE, or RU_MISMATCH when a run finished."""
    other = RU_MISMATCH if cause == RU_NONE else RU_NONE
    add("refuter-line-unread: " + name, "deny", rule=RU_RULE, carries=(RU_REMEDY, cause), lacks=(other,), tool="Bash",
        cwd=RU_REPOS[repo], transcript=RU_TRANSCRIPT_PATHS[transcript], agent_id=agent_id, command=RU_COMMIT)


def ru_allow(name, repo, transcript, agent_id=None):
    """A commit the rule passes: the line's date and verdict match one finished refuter run."""
    add("refuter-line-unread: " + name, "allow", silent=True, tool="Bash", cwd=RU_REPOS[repo],
        transcript=RU_TRANSCRIPT_PATHS[transcript], agent_id=agent_id, command=RU_COMMIT)


def ru_unknown(name, repo, transcript, stderr):
    """A commit the rule cannot judge: it allows, and prints the fail-open line on stderr."""
    add("refuter-line-unread: " + name, "allow", tool="Bash", cwd=RU_REPOS[repo],
        transcript=RU_TRANSCRIPT_PATHS[transcript] if transcript else None, stderr_carries=stderr, command=RU_COMMIT)


ru_refuse("a Refuter line with no finished refuter in the session is refused", "1211-holds", "none", RU_NONE)
ru_refuse("a refuter spawned and not yet finished does not back the line", "1212-holds", "unfinished", RU_NONE)
ru_refuse("a refuter whose start result is a background launch does not back the line", "1212-holds", "async", RU_NONE)
ru_refuse("a finished explore run with the same date does not back the line", "1212-holds", "explore", RU_NONE)
ru_refuse("a bold Refuter line with no finished refuter is refused", "bold-1211-holds", "none", RU_NONE)
ru_refuse("an agent's commit is refused when the parent's transcript holds no finished refuter", "1211-holds", "none", RU_NONE,
        agent_id=RU_AGENT)
ru_refuse("a line dated the day before a refuter finished at 14:05 Central is refused", "1211-holds", "day", RU_MISMATCH)
ru_refuse("a line dated the UTC day of a run that finished at 21:30 Central is refused", "1212-holds", "eve", RU_MISMATCH)
ru_refuse("a verdict the refuter's report did not give is refused", "1212-holds", "refuted", RU_MISMATCH)
ru_refuse("a verdict word the report names only in its body, not as its verdict, is refused", "1212-holds", "body", RU_MISMATCH)
ru_refuse("a date from one run and a verdict from another run is refused", "1211-refuted", "two", RU_MISMATCH)
ru_refuse("a line dated the day before a run that finished at 00:30 CDT is refused", "0630-holds", "cdt", RU_MISMATCH)
ru_refuse("a refuter run for another plan, with the line's date and verdict, does not back the line when the newest run names no plan",
          "1211-holds", "other-plan", RU_MISMATCH)
ru_refuse("a line matches the older of two runs that both name the plan, and the newer one does not match", "1211-holds",
          "two-named", RU_MISMATCH)
ru_refuse("a line that matches the first of two refuter runs, neither naming the plan, is refused: the newest run decides",
          "1211-holds", "two", RU_MISMATCH)

ru_allow("a line dated the Central day of a run that finished at 21:30 Central is allowed", "1211-holds", "eve")
ru_allow("a line dated the day of a run that finished at 14:05 Central is allowed", "1212-holds", "day")
ru_allow("a refuted line backed by a refuted report is allowed", "1212-refuted", "refuted")
ru_allow("a line dated the summer-time day of a run that finished at 00:30 CDT is allowed", "0701-holds", "cdt")
ru_allow("a line that matches one of forty explore runs and one refuter run is allowed", "1212-holds", "many")
ru_allow("a refuter run whose brief names the plan backs the line though a newer run names no plan", "1211-holds", "named-brief")
ru_allow("a refuter run whose report names the plan by its slug backs the line though a newer run names no plan", "1211-holds",
         "named-report")
ru_allow("a line that matches the second of two refuter runs is allowed", "1212-refuted", "two")
ru_allow("a bold Refuter line backed by a finished run is allowed", "bold-1211-holds", "eve")
ru_allow("an agent's commit is allowed when the parent's transcript holds the finished run", "1212-holds", "day",
         agent_id=RU_AGENT)

ru_unknown("a commit with no session transcript allows, with one stderr line", "1212-holds", None,
           (RU_FAIL_OPEN, RU_NO_TRANSCRIPT))
ru_unknown("an unreadable transcript allows, with one stderr line", "1212-holds", "bad", (RU_FAIL_OPEN,))

# Controls: a commit that adds no Refuter line to a plan in the plans home is not judged, and prints nothing.
add("refuter-line-unread: a commit that adds a plan with no Refuter line is not judged", "allow", silent=True, tool="Bash",
    cwd=RU_REPOS["noline"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
add("refuter-line-unread: a commit that edits a plan whose Refuter line its parent holds is not judged", "allow", silent=True,
    tool="Bash", cwd=RU_REPOS["head"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
add("refuter-line-unread: a Refuter line outside the plans home is not judged", "allow", silent=True, tool="Bash",
    cwd=RU_REPOS["outside"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
# Controls: a plan moved to a new name with its old line is not judged, plain or with a heavy rewrite; and a run from before a
# compaction in the same transcript file still backs the line.
add("refuter-line-unread: a plan moved to a new name with its line is not judged", "allow", silent=True, tool="Bash",
    cwd=RU_REPOS["moved-plain"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
add("refuter-line-unread: a plan moved to a new name and rewritten heavily, with its line, is not judged", "allow", silent=True,
    tool="Bash", cwd=RU_REPOS["moved-rewrite"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
ru_allow("a refuter run from before a compaction in the same transcript file still backs the line", "1211-holds", "compacted")

# A refuter resumed by a message: its second completion, under the message's tool-use id, backs the line; an explore agent's
# completion, resumed the same way, backs none.
ru_allow("a refuter resumed by a message backs a line with the verdict of its second completion", "1212-refuted", "resumed")
ru_refuse("an explore agent resumed by a message does not back a line", "1212-holds", "resumed-explore", RU_NONE)

# A Verdict label with its word on the next line, or in bold: both read as the word.
ru_allow("a bare Verdict heading reads as the word on the next line", "1212-revise", "heading")
ru_allow("a bold Verdict label followed by a word reads as that word", "1212-revise", "bold-verdict")

# A conflicted merge of main, closed by git commit: MERGE_HEAD holds the line, so the line is not new in the commit.
add("refuter-line-unread: a conflicted merge closed by commit is allowed when MERGE_HEAD holds the line", "allow", silent=True,
    tool="Bash", cwd=RU_REPOS["merge"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_MERGE_COMMIT)
add("refuter-line-unread: a conflicted merge closed by commit still refuses a line that neither parent holds", "deny", rule=RU_RULE,
    carries=(RU_REMEDY, RU_NONE), lacks=(RU_MISMATCH,), tool="Bash", cwd=RU_REPOS["merge-new"],
    transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_MERGE_COMMIT)

# A rewrap of a line the parent holds is not a new line: the verdict wrapped onto the next line, or the next line's words joined
# after the verdict. A line whose verdict changes is still judged.
add("refuter-line-unread: a rewrap that moves a Refuter line's verdict onto the next line is not judged", "allow", silent=True,
    tool="Bash", cwd=RU_REPOS["rewrap"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
add("refuter-line-unread: a rewrap that joins the next line's words after a Refuter line's verdict is not judged", "allow",
    silent=True, tool="Bash", cwd=RU_REPOS["rewrap-joined"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
ru_refuse("a line whose verdict changes from the one its parent holds is still refused", "verdict-change", "none", RU_NONE)
