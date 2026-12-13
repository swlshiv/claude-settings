# section 43890
# The commit-time check on a Refuter line in a plan (rule refuter-line-unread, decision plan-needs-refuter). A Bash `git
# commit` whose staged change adds a `Refuter: <role> <model>, <date>, <verdict> (run <agent id>)` line (plain or bold) to a
# plan directly in the plans home is refused unless the run that id names is one finished refuter run of the session, whose
# finish date in US Central time is the line's date and whose report opens with the line's verdict word. Nothing else picks
# the run: no plan name and no newest run. A line with no run id is refused, and so is one run id on two plans in one commit.
# The refusal prints, newest first, the line each finished refuter run of the session gives, so a copied line passes.
# A commit that adds no such line, or whose line a parent already holds, is not judged. An unreadable transcript allows with
# one stderr line, as case-new-searched does.
FAMILY = "refuter-line-unread"

RU_RULE = "refuter-line-unread"
RU_REMEDY_NONE = "spawn a refuter on the plan"  # the remedy when no refuter run of the session has finished
RU_REMEDY_COPY = "copy the line of the run that vetted this plan"  # the remedy when the refusal prints a finished run's line
RU_REMEDY_SILENT = "A finished run whose report gives no verdict word"  # the remedy when the finished runs give no verdict word to copy
RU_NO_ID = "it names no run"  # the cause of a Refuter line with no `(run <agent id>)`
RU_FAIL_OPEN = "refuter-line-unread check failed open"  # the stderr start of an unknown read, as case-new-searched prints it
RU_NO_TRANSCRIPT = "the call has no session transcript to read"
RU_ROOT = os.path.join(ROOT, "refuter-line")
RU_PLAN = "docs/plans/trial-day.md"  # the plans home is docs/plans in a repo rolled out to lint/layout.json
RU_PLAN_B = "docs/plans/trial-day-b.md"  # a second plan in the same plans home
RU_HEAD_PLAN = "docs/plans/launch-week.md"  # a plan that HEAD already holds
RU_OLD_PLAN = "docs/plans/trial-day-draft.md"  # the plan a moved-plan commit renames to RU_PLAN
RU_COMMIT = VCS + ' commit -m "add the trial-day plan"'
RU_MERGE_COMMIT = VCS + " commit --no-edit"  # closes a merge that is conflicted and resolved in the index

# The agent ids the runs carry. A Refuter line names one of them, and each transcript gives its runs their own ids.
RU_RUN_A = "a1b2c3d4e5f60718"  # the refuter run most cases name
RU_RUN_B = "b2c3d4e5f6071829"  # a second refuter run, finished after run A
RU_RUN_X = "c3d4e5f607182930"  # an explore run, which is no refuter
RU_RUN_NONE = "d4e5f60718293a4b"  # an id that no transcript holds
RU_COMMITTER = "e5f6071829304a5b"  # the id an agent's own call carries; its commit reads the parent's transcript
RU_EXPLORE_PREFIX = "(run e0"  # the ids of the forty explore runs of one transcript start with this
RU_MODEL = "claude-opus-5"  # a launch result's resolvedModel: a copy line names its family, opus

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
RU_PROMPT = "Refute the plan."  # the brief of most runs; a refusal prints it under each run's copy line
RU_PROMPT_B = "Re-check the plan's second step."  # the brief of run B, so each run's row names its own subject


def ru_plan(line):
    """A plan whose one refuter line is `line`."""
    return "# Trial day\n\n" + line + "\n"


def ru_line(day, verdict, run=RU_RUN_A, bold=False):
    """A Refuter line in the form the guard reads: `Refuter: refuter <model>, <date>, <verdict> (run <agent id>)`."""
    return ("**Refuter:**" if bold else "Refuter:") + " refuter opus, %s, %s (run %s)" % (day, verdict, run)


# The lines a refusal prints for the two refuter runs of transcript "two", as the guard copies them: run B is the newer.
RU_COPY_A = ru_line("2026-12-11", "holds", run=RU_RUN_A)
RU_COPY_B = ru_line("2026-12-12", "refuted", run=RU_RUN_B)


def ru_at(line, when):
    """A transcript line with the timestamp the harness gives each record."""
    rec = json.loads(line)
    rec["timestamp"] = when
    return json.dumps(rec)


def ru_run(tool_id, role, report, start, end, agent=RU_RUN_A, prompt=RU_PROMPT):
    """One finished Agent run of `role`, named by the agent id `agent`, briefed with `prompt`: its call stamped `start`, and its
    result, whose text is `report`, stamped `end`."""
    result = {"status": "completed", "agentId": agent, "agentType": role, "resolvedModel": RU_MODEL}
    return [ru_at(role_use(tool_id, "Agent", {"subagent_type": role, "prompt": prompt}), start),
            ru_at(role_result(tool_id, report, result), end)]


def ru_unfinished(tool_id, role, start):
    """An Agent call with no result yet: the run has not finished, and its id is not in the transcript."""
    return [ru_at(role_use(tool_id, "Agent", {"subagent_type": role, "prompt": "Refute the plan."}), start)]


def ru_async(tool_id, role, start, agent):
    """An Agent call whose start result launches a background run `agent`: that run has not finished either."""
    text = "Async agent launched successfully.\nagentId: " + agent
    launched = {"isAsync": True, "status": "async_launched", "agentId": agent, "agentType": role}
    return ru_unfinished(tool_id, role, start) + [ru_at(role_result(tool_id, text, launched), start)]


def _ru_quiet_runs():
    """Forty finished explore runs and no refuter: a full-size transcript that holds one refuter run after them."""
    lines = []
    for n in range(40):
        lines += ru_run("x%d" % n, "Explore", "holds\n\nNot a plan.", RU_QUIET, RU_QUIET, agent="e%015d" % n)
    return lines


def ru_message(send_id, when, agent):
    """A SendMessage call to the agent `agent`, which resumes it."""
    return ru_at(role_use(send_id, "SendMessage", {"to": agent, "message": "Check the verdict again.", "summary": "Recheck"}),
                 when)


def ru_resumed(send_id, report, when, agent):
    """The completion of the agent `agent`, resumed by the message `send_id`, as the transcript holds it: a queue-operation whose
    content is its task notification, keyed by the agent's task id and by the message's tool-use id."""
    text = ("<task-notification>\n<task-id>%s</task-id>\n<tool-use-id>%s</tool-use-id>\n<output-file>resumed.output</output-file>\n"
            "<status>completed</status>\n<summary>Agent resumed</summary>\n<result>%s</result>\n</task-notification>"
            % (agent, send_id, report))
    return ru_at(json.dumps({"type": "queue-operation", "operation": "enqueue", "content": text}), when)


RU_TRANSCRIPTS = {
    "none": [role_use("b1", "Bash", {"command": "git status"}), role_result("b1", "")],
    "unfinished": ru_unfinished("r1", "refuter", RU_START_DAY),
    "async": ru_async("r1", "refuter", RU_START_DAY, RU_RUN_A),
    "explore": ru_run("e1", "Explore", RU_HOLDS, RU_START_DAY, RU_END_DAY, agent=RU_RUN_X),
    "day": ru_run("r1", "refuter", RU_HOLDS, RU_START_DAY, RU_END_DAY),
    "eve": ru_run("r1", "refuter", RU_HOLDS, RU_START_EVE, RU_END_EVE),
    "cdt": ru_run("r1", "refuter", RU_HOLDS, RU_START_CDT, RU_END_CDT),
    "refuted": ru_run("r1", "refuter", RU_REFUTED, RU_START_DAY, RU_END_DAY),
    "body": ru_run("r1", "refuter", RU_BODY_WORD, RU_START_DAY, RU_END_DAY),
    "heading": ru_run("r1", "refuter", "## Verdict\nrevise\n\nPremise 1 holds. Premise 2 holds.", RU_START_DAY, RU_END_DAY),
    "bold-verdict": ru_run("r1", "refuter", "**Verdict: revise.**\n\nPremise 1 holds.", RU_START_DAY, RU_END_DAY),
    "two": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY, agent=RU_RUN_A)
            + ru_run("r2", "refuter", RU_REFUTED, RU_START_DAY, RU_END_DAY, agent=RU_RUN_B, prompt=RU_PROMPT_B)),
    "many": _ru_quiet_runs() + ru_run("r1", "refuter", RU_HOLDS, RU_START_DAY, RU_END_DAY),
    "compacted": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY)
                  + [ru_at(json.dumps({"type": "system", "subtype": "compact_boundary"}), RU_START_DAY),
                     ru_at(json.dumps({"type": "user", "message": {"role": "user", "content":
                                          "This session is being continued from a previous conversation that ran out of context."}}),
                              RU_START_DAY),
                     ru_at(role_use("b2", "Bash", {"command": "git status"}), RU_START_DAY)]),
    # Run A finishes twice: at its first result, then again when a message resumes it.
    "resumed": (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY)
                + [ru_message("s1", RU_START_DAY, RU_RUN_A), ru_resumed("s1", RU_REFUTED, RU_END_DAY, RU_RUN_A)]),
    "resumed-explore": (ru_run("e1", "Explore", "holds\n\nNot a plan.", RU_QUIET, RU_QUIET, agent=RU_RUN_X)
                        + [ru_message("s2", RU_START_DAY, RU_RUN_X),
                           ru_resumed("s2", "holds\n\nNot a plan.", RU_END_DAY, RU_RUN_X)]),
}
# Report shapes the verdict reader reads past or through: a harness notice, the artifact-content tag raw or escaped with its
# sentence, a list marker before a bold Verdict label, and a parenthesized list marker. Each row is (transcript key, the report,
# its verdict word, the repo whose line is honest, the repo whose line has a wrong date, the shape's name).
RU_SHAPES = (
    ("shape-harness", "[harness: the report was cut to fit the brief]\nholds\n\nPremise 1 holds.", "holds",
     "1212-holds", "1211-holds", "a harness notice ahead of the report"),
    ("shape-tag-raw", "<artifact-content-authored-by-others/>\nThis agent read Artifact content written by people other than you.\n\n"
     "refuted\n\nPremise 1 fails.", "refuted", "1212-refuted", "1211-refuted", "an artifact-content tag, raw, with its sentence"),
    ("shape-tag-escaped", "&lt;artifact-content-authored-by-others/&gt;\nThis agent read Artifact content written by people other than you.\n\n"
     "revise\n\nPremise 2 fails.", "revise", "1212-revise", "1211-revise", "an artifact-content tag, escaped, with its sentence"),
    ("shape-list-verdict", "1. **Verdict: holds**\n\nPremise 1 holds.", "holds", "1212-holds", "1211-holds",
     "a list marker before a bold Verdict label"),
    ("shape-paren-verdict", "(1) revise\n\nPremise 2 fails.", "revise", "1212-revise", "1211-revise",
     "a parenthesized list marker"),
    ("shape-plain-label", "Premise 1 holds.\n\nPremise 2 fails.\n\nVerdict: revise.", "revise", "1212-revise", "1211-revise",
     "a plain Verdict label below premise lines that name holds"),
    ("shape-bracketed", "STANDS WITH CHANGES (revise)\n\nPremise 1 holds.", "revise", "1212-revise", "1211-revise",
     "a verdict word in brackets after words that give none"),
    ("shape-mid-line", "**revise.**\n\nPremise 1 holds.\n\nPremise 2 is sound: the verdict is holds.", "revise", "1212-revise",
     "1211-revise", "a verdict word mid-line, below a first line with a word, is no label"),
)
for _key, _report, _verdict, _honest, _wrong, _shape in RU_SHAPES:
    RU_TRANSCRIPTS[_key] = ru_run("r1", "refuter", _report, RU_START_DAY, RU_END_DAY)

# The one finished refuter run gives a report with no verdict word: its first line is a date, and no verdict word is in its head.
RU_NO_WORD = "2026-12-12\n\nThe steps are in order. No step needs a second read."
RU_TRANSCRIPTS["silent"] = ru_run("r1", "refuter", RU_NO_WORD, RU_START_DAY, RU_END_DAY)
# A verdict label reads its own line and the next one, and no further. A label with no word gives none, though a word follows it.
RU_TRANSCRIPTS["label-no-word"] = ru_run("r1", "refuter", "**Verdict: STANDS WITH CHANGES.**\n\nThe plan reads well as written.\n\n"
                                         "The steps are in order.\n\nPremise 2 holds.", RU_START_DAY, RU_END_DAY)
# A bare Verdict heading reads the line after it. A word two lines past the heading is not read.
RU_TRANSCRIPTS["label-two-past"] = ru_run("r1", "refuter", "## Verdict\n\nThe plan reads well as written.\n\nholds, on a second read.",
                                          RU_START_DAY, RU_END_DAY)
# The first paragraph gives no verdict word, and a later paragraph says holds. The reader reads the first paragraph only, so none.
RU_TRANSCRIPTS["later-paragraph"] = ru_run("r1", "refuter", "The plan reads well as written.\n\nPremise 1 holds. Premise 2 holds.\n\n"
                                           "No step needs a second read.", RU_START_DAY, RU_END_DAY)
# A title heading, a blank line, then a Verdict heading and its word. The title ends the section and is the first paragraph, which
# gives no word, so the report reads none. Its own verdict is holds.
RU_TRANSCRIPTS["title-verdict"] = ru_run("r1", "refuter", "# Refuter report\n\n## Verdict\nholds\n\nPremise 1 holds. Premise 2 fails.",
                                         RU_START_DAY, RU_END_DAY)
# One run, finished twice: the first finish gives holds, and the resumed finish gives no word.
RU_TRANSCRIPTS["worded-then-silent"] = (ru_run("r1", "refuter", RU_HOLDS, RU_START_EARLY, RU_END_EARLY)
                                        + [ru_message("s1", RU_START_DAY, RU_RUN_A),
                                           ru_resumed("s1", RU_NO_WORD, RU_END_DAY, RU_RUN_A)])
# One run, finished twice, and both finishes give no word.
RU_TRANSCRIPTS["silent-twice"] = (ru_run("r1", "refuter", RU_NO_WORD, RU_START_EARLY, RU_END_EARLY)
                                  + [ru_message("s1", RU_START_DAY, RU_RUN_A),
                                     ru_resumed("s1", RU_NO_WORD, RU_END_DAY, RU_RUN_A)])
def _ru_refuters(count):
    """`count` finished refuter runs, each with its own agent id, finish date and verdict word, so each gives its own copy line."""
    lines = []
    for n in range(count):
        lines += ru_run("s%d" % n, "refuter", ["holds", "refuted", "revise"][n % 3] + "\n\nPremise 1 holds.",
                        "2026-12-12T18:%02d:00.000Z" % (2 * n), "2026-12-12T18:%02d:30.000Z" % (2 * n), agent="%016x" % (0xf100 + n))
    return lines


# Seven runs give more copy lines than a refusal lists; five give exactly as many.
RU_TRANSCRIPTS["seven"] = _ru_refuters(7)
RU_TRANSCRIPTS["five"] = _ru_refuters(5)
RU_TRANSCRIPT_PATHS = {key: os.path.join(RU_ROOT, "transcript", key + ".jsonl")
                       for key in list(RU_TRANSCRIPTS) + ["bad"]}
# The transcripts whose finished runs give no verdict word: a refusal names their runs and briefs, and prints no copy line.
RU_SILENT = ("silent", "label-no-word", "label-two-past", "later-paragraph", "title-verdict", "silent-twice")
# The transcripts that finish at least one refuter run, so a refusal prints a line to copy.
RU_WITH_RUNS = (("day", "eve", "cdt", "refuted", "body", "two", "many", "resumed", "worded-then-silent")
                + tuple(row[0] for row in RU_SHAPES) + ("seven", "five"))

# The line each staged plan adds. Its run, date and verdict are what the cases below judge.
RU_LINE = {
    "1211-holds": ru_line("2026-12-11", "holds"),
    "1212-holds": ru_line("2026-12-12", "holds"),
    "1212-refuted": ru_line("2026-12-12", "refuted"),
    "1211-refuted": ru_line("2026-12-11", "refuted"),
    "1212-revise": ru_line("2026-12-12", "revise"),
    "0630-holds": ru_line("2026-06-30", "holds"),
    "0701-holds": ru_line("2026-07-01", "holds"),
    "bold-1211-holds": ru_line("2026-12-11", "holds", bold=True),
    "1211-noid": "Refuter: refuter opus, 2026-12-11, holds",
    "bold-1211-noid": "**Refuter:** refuter opus, 2026-12-11, holds",
    "1212-holds-x": ru_line("2026-12-12", "holds", run=RU_RUN_X),
    "1212-holds-none": ru_line("2026-12-12", "holds", run=RU_RUN_NONE),
    "1211-refuted-b": ru_line("2026-12-11", "refuted", run=RU_RUN_B),
    "1212-refuted-b": RU_COPY_B,
    "1211-revise": ru_line("2026-12-11", "revise"),
    # A Refuter line with no run id, then a line the join must not read onto it: a list item, a heading or another Refuter line.
    "1211-noid-list": "Refuter: refuter opus, 2026-12-11, holds\n- (run %s)" % RU_RUN_A,
    "1211-noid-heading": "Refuter: refuter opus, 2026-12-11, holds\n## Next steps (run %s)" % RU_RUN_A,
    "1211-noid-refuter": "Refuter: refuter opus, 2026-12-11, holds\n" + ru_line("2026-12-11", "holds"),
}
RU_REPOS = {key: os.path.join(RU_ROOT, "repo", key)
            for key in list(RU_LINE) + ["noline", "head", "outside", "moved-plain", "moved-rewrite", "merge", "merge-new",
                                        "rewrap", "rewrap-joined", "verdict-change", "two-plans", "two-ids", "head-id",
                                        "deleted", "dir-link", "own-verdict", "moved-verdict"]}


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


def _ru_link_repo(where):
    """A checkout whose HEAD holds the line's plan, and whose plan on disk is a link to a folder. `git commit -a` reads the plan
    from disk, where the read fails with something other than a missing file."""
    make_repo(where, {RU_PLAN: ru_plan(RU_LINE["1211-holds"]), ".claude/layout-extras.json": '{"kinds": {}, "rolled-out": true}\n'})
    os.makedirs(os.path.join(where, "elsewhere"))
    os.remove(os.path.join(where, RU_PLAN))
    os.symlink(os.path.join(where, "elsewhere"), os.path.join(where, RU_PLAN), target_is_directory=True)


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
    # The line wraps over three more lines, its verdict on the last: the claim (the text through the verdict) is the parent's, so the
    # line is not added. A reader that joins only two more lines cuts the claim short, and judges it as a new line.
    _ru_checkout(RU_REPOS["rewrap"], {RU_PLAN: ru_plan(RU_LINE["1211-holds"])},
                 {RU_PLAN: "# Trial day\n\nRefuter: refuter\nopus,\n2026-12-11,\nholds (run %s)\n" % RU_RUN_A})
    _ru_checkout(RU_REPOS["rewrap-joined"], {RU_PLAN: ru_plan(RU_LINE["1211-holds"]) + "The lane builds the plan as written.\n"},
                 {RU_PLAN: "# Trial day\n\n" + RU_LINE["1211-holds"] + " The lane builds the plan as written.\n"})
    _ru_checkout(RU_REPOS["verdict-change"], {RU_PLAN: ru_plan(RU_LINE["1211-holds"])},
                 {RU_PLAN: ru_plan(RU_LINE["1211-refuted"])})
    _ru_merge(RU_REPOS["merge"], "# Trial day\n\nDraft, edited on topic and main.\n" + RU_LINE["1211-holds"] + "\n")
    _ru_merge(RU_REPOS["merge-new"], "# Trial day\n\nDraft, edited on topic and main.\n" + RU_LINE["1212-holds"] + "\n")
    # Two plans in one commit: both name run A, or each names its own run.
    _ru_checkout(RU_REPOS["two-plans"], readme,
                 {RU_PLAN: ru_plan(RU_LINE["1212-holds"]), RU_PLAN_B: ru_plan(RU_LINE["1212-holds"])})
    _ru_checkout(RU_REPOS["two-ids"], readme, {RU_PLAN: ru_plan(RU_LINE["1211-holds"]), RU_PLAN_B: ru_plan(RU_COPY_B)})
    # HEAD already holds a plan that names run A; the staged plan names run A too.
    _ru_checkout(RU_REPOS["head-id"], {RU_HEAD_PLAN: ru_plan(RU_LINE["1212-holds"])}, {RU_PLAN: ru_plan(RU_LINE["1212-holds"])})
    _ru_checkout(RU_REPOS["deleted"], {RU_PLAN: ru_plan(RU_LINE["1211-holds"])}, {}, removed=[RU_PLAN])
    # HEAD holds the plan with run A's line at holds; the change moves the verdict to refuted, which run A gives.
    _ru_checkout(RU_REPOS["own-verdict"], {RU_PLAN: ru_plan(RU_LINE["1212-holds"])}, {RU_PLAN: ru_plan(RU_LINE["1212-refuted"])})
    _ru_checkout(RU_REPOS["moved-verdict"], {RU_OLD_PLAN: ru_plan(RU_LINE["1212-holds"])}, {RU_PLAN: ru_plan(RU_LINE["1212-refuted"])},
                 removed=[RU_OLD_PLAN])
    if LINKS_MADE:  # the link fixture needs a symlink; the cases that read it are registered only where one can be made
        _ru_link_repo(RU_REPOS["dir-link"])
    for key, lines in RU_TRANSCRIPTS.items():
        write(RU_TRANSCRIPT_PATHS[key], "\n".join(lines) + "\n")
    os.makedirs(os.path.dirname(RU_TRANSCRIPT_PATHS["bad"]), exist_ok=True)
    with open(RU_TRANSCRIPT_PATHS["bad"], "wb") as handle:
        handle.write(b"\xff\xfe not a transcript\n")  # not UTF-8: the read fails


lazy_fixture(list(RU_REPOS.values()) + list(RU_TRANSCRIPT_PATHS.values()), _ru_build)


def ru_none(run=RU_RUN_A):
    """The cause when the run a line names is no finished refuter run of the session."""
    return "run %s is no finished refuter run of this session" % run


def ru_gives(text, run=RU_RUN_A):
    """The cause when the run a line names gives other dates and verdicts: `text` lists what it gives, newest first."""
    return "run %s gives %s" % (run, text)


def ru_refuse(name, repo, transcript, cause, agent_id=None, more=(), lacks=(), command=RU_COMMIT):
    """A commit the rule refuses. `cause` is the one reason the refusal names; the remedy follows the transcript: a finished
    refuter run whose line it prints, or none to spawn. `more` are fragments the refusal must carry, such as the copy lines,
    and `lacks` fragments it must not."""
    remedy = RU_REMEDY_SILENT if transcript in RU_SILENT else RU_REMEDY_COPY if transcript in RU_WITH_RUNS else RU_REMEDY_NONE
    add("refuter-line-unread: " + name, "deny", rule=RU_RULE, carries=(cause, remedy) + tuple(more), lacks=lacks, tool="Bash",
        cwd=RU_REPOS[repo], transcript=RU_TRANSCRIPT_PATHS[transcript], agent_id=agent_id, command=command)


def ru_allow(name, repo, transcript, agent_id=None):
    """A commit the rule passes: the run its line names finished, with the line's date and verdict."""
    add("refuter-line-unread: " + name, "allow", silent=True, tool="Bash", cwd=RU_REPOS[repo],
        transcript=RU_TRANSCRIPT_PATHS[transcript], agent_id=agent_id, command=RU_COMMIT)


def ru_unknown(name, repo, transcript, stderr):
    """A commit the rule cannot judge: it allows, and prints the fail-open line on stderr."""
    add("refuter-line-unread: " + name, "allow", tool="Bash", cwd=RU_REPOS[repo],
        transcript=RU_TRANSCRIPT_PATHS[transcript] if transcript else None, stderr_carries=stderr, command=RU_COMMIT)


# Refusals. Each names one cause for its line, and the remedy the transcript calls for.
ru_refuse("a Refuter line with no run id is refused", "1211-noid", "day", RU_NO_ID)
ru_refuse("a bold Refuter line with no run id is refused", "bold-1211-noid", "day", RU_NO_ID)
# The join of a Refuter line stops at the next list item, heading or Refuter line, so a run named below it is no run on that line.
ru_refuse("a Refuter line with no run id is refused, though a list item below it names the run", "1211-noid-list", "eve", RU_NO_ID)
ru_refuse("a Refuter line with no run id is refused, though a heading below it names the run", "1211-noid-heading", "eve", RU_NO_ID)
ru_refuse("a Refuter line with no run id is refused, though a Refuter line below it names the run", "1211-noid-refuter", "eve", RU_NO_ID)
ru_refuse("a line naming a run that no finished refuter of the session holds is refused", "1211-holds", "none", ru_none())
ru_refuse("a refuter spawned and not yet finished does not back the line", "1212-holds", "unfinished", ru_none())
ru_refuse("a refuter whose start result is a background launch does not back the line", "1212-holds", "async", ru_none())
ru_refuse("a finished explore run's id does not back the line", "1212-holds-x", "explore", ru_none(RU_RUN_X))
ru_refuse("an explore agent resumed by a message does not back a line", "1212-holds-x", "resumed-explore", ru_none(RU_RUN_X))
ru_refuse("a run id that no transcript holds is refused", "1212-holds-none", "day", ru_none(RU_RUN_NONE))
ru_refuse("an agent's commit is refused when the parent's transcript holds no finished refuter", "1211-holds", "none",
          ru_none(), agent_id=RU_COMMITTER)
ru_refuse("a line dated the day before the run finished at 14:05 Central is refused", "1211-holds", "day",
          ru_gives("2026-12-12, holds"))
ru_refuse("a line dated the UTC day of a run that finished at 21:30 Central is refused", "1212-holds", "eve",
          ru_gives("2026-12-11, holds"))
ru_refuse("a verdict the run's report did not give is refused", "1212-holds", "refuted", ru_gives("2026-12-12, refuted"))
ru_refuse("a verdict word the report names only in its body is refused", "1212-holds", "body", ru_gives("2026-12-12, revise"))
ru_refuse("a run id with another run's date is refused, and prints each run's line, newest first", "1212-holds", "two",
          ru_gives("2026-12-11, holds"),
          more=("- " + RU_COPY_B + "\n    brief: " + RU_PROMPT_B + "\n- " + RU_COPY_A + "\n    brief: " + RU_PROMPT,))
ru_refuse("a date from one run and a verdict from another run is refused", "1211-refuted-b", "two",
          ru_gives("2026-12-12, refuted", RU_RUN_B))
ru_refuse("a line dated the day before a run that finished at 00:30 CDT is refused", "0630-holds", "cdt",
          ru_gives("2026-07-01, holds"))
ru_refuse("a resumed refuter's two finishes both print a line to copy, newest first", "1212-holds", "resumed",
          ru_gives("2026-12-12, refuted; 2026-12-11, holds"),
          more=("- " + RU_LINE["1212-refuted"] + "\n    brief: " + RU_PROMPT + "\n- " + RU_COPY_A + "\n    brief: " + RU_PROMPT,))
ru_refuse("one run id on two plans in one commit is refused", "two-plans", "day",
          "run %s is named by %s as well" % (RU_RUN_A, RU_PLAN_B))
ru_refuse("a line whose verdict changes from the one its parent holds is still refused", "verdict-change", "eve",
          ru_gives("2026-12-11, holds"))
ru_refuse("a conflicted merge closed by commit still refuses a line that neither parent holds", "merge-new", "none", ru_none(),
          command=RU_MERGE_COMMIT)
ru_refuse("a refusal names no explore run in the line it prints", "1212-holds-none", "many", ru_none(RU_RUN_NONE),
          lacks=(RU_EXPLORE_PREFIX,))
ru_refuse("a run id another plan on HEAD already carries is refused", "head-id", "day", RU_HEAD_PLAN)

# Allowed: each line names its run, and the run matches its date and verdict.
ru_allow("a line dated the Central day of a run that finished at 21:30 Central is allowed", "1211-holds", "eve")
ru_allow("a line dated the day of a run that finished at 14:05 Central is allowed", "1212-holds", "day")
ru_allow("a refuted line backed by a refuted report is allowed", "1212-refuted", "refuted")
ru_allow("a summer-time line backed by a run that finished at 00:30 CDT is allowed", "0701-holds", "cdt")
ru_allow("a line naming one refuter run among forty explore runs is allowed", "1212-holds", "many")
ru_allow("a plan naming the older of two refuter runs is allowed", "1211-holds", "two")
ru_allow("the copy line a refusal prints for the newer of two runs passes when pasted into a plan", "1212-refuted-b", "two")
ru_allow("two plans in one commit, each naming its own run, both pass", "two-ids", "two")
ru_allow("a bold Refuter line backed by a finished run is allowed", "bold-1211-holds", "eve")
ru_allow("an agent's commit is allowed when the parent's transcript holds the finished run", "1212-holds", "day",
         agent_id=RU_COMMITTER)
ru_allow("a refuter run from before a compaction in the same transcript file still backs the line", "1211-holds", "compacted")
ru_allow("a refuter resumed by a message backs a line with the verdict of its second completion", "1212-refuted", "resumed")
ru_allow("a refuter resumed by a message backs a line with the verdict of its first finish", "1211-holds", "resumed")
ru_allow("a bare Verdict heading reads as the word on the next line", "1212-revise", "heading")
ru_allow("a bold Verdict label followed by a word reads as that word", "1212-revise", "bold-verdict")
# Report shapes, one table: the honest line passes, and a wrong date is refused with the line to copy printed under its brief.
for _key, _report, _verdict, _honest, _wrong, _shape in RU_SHAPES:
    ru_allow("%s: the honest line passes" % _shape, _honest, _key)
    ru_refuse("%s: a wrong date is refused, and the line to copy is printed" % _shape, _wrong, _key,
              ru_gives("2026-12-12, %s" % _verdict), more=("- " + ru_line("2026-12-12", _verdict) + "\n    brief: " + RU_PROMPT,))
# A report with no verdict word: its run backs a line that names it with any date and verdict word. A refusal lists the run and its
# brief, never a copy line with an empty verdict, and a line that names no finished run is still refused.
ru_allow("a report with no readable verdict: a line that names its run passes", "1212-holds", "silent")
ru_refuse("a report with no readable verdict: a refusal lists its run and brief, and prints no line with an empty verdict",
          "1212-holds-none", "silent", ru_none(RU_RUN_NONE), more=("- run " + RU_RUN_A + "\n    brief: " + RU_PROMPT,),
          lacks=("\n- Refuter: refuter",))
# A verdict label reads its own line and the next one, and no further. A label with no word gives none, so a word after it is no verdict.
ru_allow("a verdict label with no word reads none, though a word follows it", "1212-revise", "label-no-word")
ru_allow("a word two lines past a bare Verdict heading reads none", "1212-revise", "label-two-past")
# A first paragraph with no verdict word, then a later paragraph with holds: the reader reads the first paragraph only, so none.
ru_allow("a verdict word in a later paragraph is not read when the first paragraph has none", "1212-revise", "later-paragraph")
# A title heading, a blank line, then a Verdict heading and its word: the reader gives none, so a line with another verdict passes.
ru_allow("a title heading before a Verdict heading reads none, so a line with another verdict passes", "1212-revise", "title-verdict")
# A run whose finish gives no word backs a line with the finish date. A wrong date is refused, and the refusal names the finish day.
ru_refuse("a wordless run: a line dated the day before its only finish is refused, and the refusal names that finish day", "1211-holds",
          "silent", ru_gives("2026-12-12"), more=("finished: 2026-12-12",))
# A run with one worded finish and one wordless finish: the wordless day backs no word, and the worded day prints its copy line.
ru_refuse("a worded and a wordless finish: a line dated the wordless day with a word is refused, and the worded finish is printed",
          "1212-refuted", "worded-then-silent", ru_gives("2026-12-12; 2026-12-11, holds"),
          more=("- " + RU_COPY_A + "\n    brief: " + RU_PROMPT,))
ru_refuse("a wordless run finished twice: the refusal lists both finish days", "1212-holds-none", "silent-twice", ru_none(RU_RUN_NONE),
          more=("- run " + RU_RUN_A + "\n    brief: " + RU_PROMPT + "\n    finished: 2026-12-11, 2026-12-12",))
# More runs than a refusal lists: it lists five and says there are seven. Five runs get no count.
ru_refuse("a refusal of seven finished runs lists five of them, and says there are seven", "1212-holds-none", "seven",
          ru_none(RU_RUN_NONE), more=("showing 5 of 7",))
ru_refuse("a refusal of five finished runs lists them, and says no count", "1212-holds-none", "five", ru_none(RU_RUN_NONE),
          lacks=("showing",))
# A plan on disk that cannot be read as a file fails open: one stderr line names the cause, and nothing is refused.
if LINKS_MADE:
    add("refuter-line-unread: a plan on disk that is a link to a folder fails open with a stderr line, and refuses nothing", "allow",
        tool="Bash", cwd=RU_REPOS["dir-link"], transcript=RU_TRANSCRIPT_PATHS["none"], stderr_carries=(RU_FAIL_OPEN, "IsADirectoryError"),
        command=VCS + ' commit -a -m "add the trial-day plan"')
# A plan the commit deletes adds no line, and the commit passes silently.
ru_allow("a plan the commit deletes adds no line and passes silently", "deleted", "none")
# The excuse for a plan's own HEAD copy, and for the plan it was renamed from: a changed verdict the run gives is allowed. Each case
# needs its own excuse, so cutting either one refuses only its case.
ru_allow("a plan's own HEAD copy of a run's line may change to the verdict that run gives", "own-verdict", "refuted")
ru_allow("a plan renamed with its run's line may change to the verdict that run gives", "moved-verdict", "refuted")
# A control: the refusal names the cause only, so it stays green on a reader that names no remedy for a silent run.
add("refuter-line-unread: a report with no readable verdict: a line naming a run no finished refuter holds is still refused", "deny",
    rule=RU_RULE, carries=(ru_none(RU_RUN_X),), tool="Bash", cwd=RU_REPOS["1212-holds-x"],
    transcript=RU_TRANSCRIPT_PATHS["silent"], command=RU_COMMIT)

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
# Controls: a plan moved to a new name with its old line is not judged, plain or with a heavy rewrite.
add("refuter-line-unread: a plan moved to a new name with its line is not judged", "allow", silent=True, tool="Bash",
    cwd=RU_REPOS["moved-plain"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
add("refuter-line-unread: a plan moved to a new name and rewritten heavily, with its line, is not judged", "allow", silent=True,
    tool="Bash", cwd=RU_REPOS["moved-rewrite"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
# Controls: a conflicted merge closed by commit, whose MERGE_HEAD holds the line, is not judged.
add("refuter-line-unread: a conflicted merge closed by commit is allowed when MERGE_HEAD holds the line", "allow", silent=True,
    tool="Bash", cwd=RU_REPOS["merge"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_MERGE_COMMIT)
# Controls: a rewrap of a line the parent holds is not a new line, whether the verdict wraps or the next line's words join it.
add("refuter-line-unread: a rewrap that wraps a Refuter line over three more lines, its verdict last, is not judged", "allow", silent=True,
    tool="Bash", cwd=RU_REPOS["rewrap"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)
add("refuter-line-unread: a rewrap that joins the next line's words after a Refuter line's verdict is not judged", "allow",
    silent=True, tool="Bash", cwd=RU_REPOS["rewrap-joined"], transcript=RU_TRANSCRIPT_PATHS["none"], command=RU_COMMIT)


# The words the guard reads as a verdict are the words agents/refuter.md gives under "Give one verdict", one bullet each, with the
# word first in backticks. A word added to either side alone fails this check.
def refuter_verdict_words_check():
    """VERDICT_WORD's alternatives are the words the bullets under `Give one verdict:` in agents/refuter.md open with."""
    import re
    import guard_search_claim
    word = getattr(guard_search_claim, "VERDICT_WORD", None)
    if word is None:
        return False, "hooks/guard_search_claim.py has no VERDICT_WORD"
    code = set(re.search(r"\(([a-z|]+)\)", word.pattern).group(1).split("|"))
    doc, reading = set(), False
    with open(os.path.join(REPO, "agents", "refuter.md"), encoding="utf-8") as handle:
        for line in handle:
            if line.startswith("Give one verdict:"):
                reading = True
            elif reading and line.startswith("- "):
                found = re.match(r"- `([a-z]+)`:", line)
                doc.add(found.group(1) if found else "(unparsed) " + line.strip())
            elif reading and line.strip():
                break
    if doc != code:
        return False, "VERDICT_WORD reads %s, and the bullets under Give one verdict give %s" % (
            ", ".join(sorted(code)), ", ".join(sorted(doc)) or "none")
    return True, "VERDICT_WORD reads the bullets under Give one verdict in agents/refuter.md: %s" % ", ".join(sorted(doc))


VERDICT_WORDS_LABEL = "refuter-line-unread: VERDICT_WORD reads the words the bullets under Give one verdict in agents/refuter.md give"
# The join of LOG_CHECKS_EXTRA runs in section 40805, before this section, so this check joins LOG_CHECKS directly.
LOG_CHECKS = LOG_CHECKS + ((VERDICT_WORDS_LABEL, refuter_verdict_words_check),)
LOG_FAMILY[VERDICT_WORDS_LABEL] = FAMILY
FIXTURELESS_CHECKS.add(refuter_verdict_words_check)
