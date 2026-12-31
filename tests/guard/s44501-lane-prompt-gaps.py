# section 44501
# The lane prompt gaps on a cloud start (ruling own-lane-start-refused-without-brief, "which is correct/fine."): a
# create_session is refused when it has no `Lane brief:` line and is no standing role and no not-a-lane start
# (lane-start-no-brief-line), and when it gives the lane's merge to another session.
FAMILY = "rule9"

LPG_TOKEN = "lane-prompt-gaps"  # every label carries it, so MUTATE_ONLY=lane-prompt-gaps runs these cases alone
LPG_NO_BRIEF = "lane-start-no-brief-line"
LPG_MERGE_AWAY = "lane-start-merge-away"
LPG_TEMPLATES = os.path.join(REPO, "skills", "project-ops", "templates")
# copy-of: hooks/guard_lane_start.py: a refusal case states the other rules it must not name, written out here
LPG_OTHER_RULES = ("lane-one-topic", "lane-effort-pin", "lane-start-settings", "brief-ids-in-roster", "lane-step-dup")
LPG_NOT_PRINTED = LPG_OTHER_RULES + ("lane-start rules broken",)  # nor the count line of several rules
# The sentence that handed a lane's merge away, word for word.
LPG_INCIDENT_SENTENCE = "Send questions and merge requests by mail to repo/swlshiv-claude-settings/triage."
# The three lane start prompts of Dec 30, 2026, word for word. None has a brief line, and each hands the merge away.
LPG_INCIDENTS = (
    (
        "You are taking over lane lanes-clash-same-files (parts three and four) for swlshiv/claude-settings; the old cloud session ended because I switched accounts. git fetch origin roadmap, then read handoffs/port-2026-12-30/lanes-clash-same-files.md on it, all of it. It is the old session's notes: check each fact before you act. Tell me what waits on me, then wait for my go.\n"
        'The triage session you ask to merge is session_01CTP6d5zFrC3QdFxD4GTqRv.'
    ),
    (
        'You are a lane: build "each pull request says done or what is left, and the step closes or files the rest" in swlshiv/claude-settings.\n'
        '\n'
        'The owner\'s go: card 1467 on the waiting page, picked option e (owner, 2026-12-30 19:10 CST): "The brief carries the exact line, a pull request without it is refused, the next page save closes the step or files the rest, and agents judge today\'s backlog once." Loss he accepted: "A wrong done that the reviewer misses closes a step, and a step shows doing only once its pull request is open."\n'
        '\n'
        'Read first, on branch roadmap: plans/step-closing-2026-12-30.md (two planners, two refuters; the refuter fixes stand where they disagree) and roadmap/data/steps/step-state-reads-live.json. Then decision stalled-steps on main. Build in the order the plan gives, smallest correct slices, record change first. Triage stays the only writer of the roadmap: no CI job writes steps.\n'
        '\n'
        'Your triage session is session_01CTP6d5zFrC3QdFxD4GTqRv (it asks the owner and writes the page). Send it questions and merge requests by mail to repo/swlshiv-claude-settings/triage. Open your own draft pull requests and have each reviewed by a fresh reviewer.'
    ),
    (
        'You are a lane in swlshiv/claude-settings. Build two things the owner picked on the waiting page (2026-12-30 19:10 CST).\n'
        '\n'
        '1. Card 1476: a rule that no session raises, proposes or adds privacy work the owner did not ask for, in a public repo or on his Mac. He picked "Rule only and/or a judge that we already have can probably find this". Build the rule line now (the privacy-stance line in lint/layout.json, the shared CLAUDE.md, decision public-paths-no-scrub). Do not yet add any sentence to hooks/privacy_stance.py: that is option c, still open on his card; triage will tell you.\n'
        '2. Card 1477, option a "Shrink it": the public and unknown caution acts in lint/layout.json warn only before a home address, email or phone number lands in a public repo; reword the matching lines in agents/designer.md and skills/ci-hygiene/SKILL.md to say secrets. Secret probes and the waiting-page export\'s refusals stay.\n'
        '\n'
        'Read first: roadmap/data/steps/no-unasked-privacy-work.json on branch roadmap, and mail from the banchi session is quoted in it. When the rule is on main, mail repo/swlshiv-banchi.\n'
        '\n'
        'Your triage session is session_01CTP6d5zFrC3QdFxD4GTqRv. Send questions and merge requests by mail to repo/swlshiv-claude-settings/triage. Open your own draft pull request and have it reviewed by a fresh reviewer.'
    ),
)
# The other two sentences that handed the merge away, word for word.
LPG_ASK_SENTENCE = "The triage session you ask to merge is session_01CTP6d5zFrC3QdFxD4GTqRv."
LPG_SEND_IT_SENTENCE = "Send it questions and merge requests by mail to repo/swlshiv-claude-settings/triage."


def lpg_template_lines(name):
    with open(os.path.join(LPG_TEMPLATES, name), encoding="utf-8") as handle:
        return handle.read().splitlines()


def lpg_case(name, expected, prompt, rule=None, **kw):
    """One create_session with every lane field a lane start needs, so only its prompt decides."""
    add(LPG_TOKEN + ": " + name, expected, rule, tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, prompt=prompt,
        effort=LANE_EFFORT_FIELD, model="sonnet", source_url=LANE_SOURCE_URL,
        transcript=role_path("lane-start-listed"), env_path=LANE_START_PATH, **kw)


def lpg_no_brief(name, prompt):
    lpg_case(name, "deny", prompt, LPG_NO_BRIEF, carries=("bin/lane-start",), lacks=LPG_NOT_PRINTED)


def lpg_brief(body):
    return lane_start_prompt(LANE_GRANT + "\n" + body)


# ---- No brief line.
lpg_no_brief("a hand-typed lane prompt with no brief line is refused", LANE_GRANT + "\nBuild the exporter.")
lpg_no_brief("a not-a-lane line with no Push to line is refused", "Not a lane: a side session.\nRead the log.")
lpg_no_brief("a not-a-lane line that names a branch to push to is refused",
             "Not a lane: a side session.\nPush to: lane/side-work")
lpg_no_brief("Push to: none inside a sentence does not allow a not-a-lane start",
             "Not a lane: a side session.\nThe brief said Push to: none, so read the log.")
lpg_no_brief("a not-a-lane line below the first line is refused", "Build the exporter.\n" + NOT_A_LANE)
lpg_no_brief("a role line below the first line is refused",
             "Build the exporter.\nTriage brief: swlshiv/claude-settings. Record branch: roadmap.")

# ---- Allowed starts that are no lane. Each role line is read from its own template, with each placeholder filled.
for _role in ("coordinator", "triage", "consultant", "arbiter"):
    _line = re.sub(r"\{\{\w+\}\}", "demo", lpg_template_lines("brief-%s.md" % _role)[1])
    lpg_case("the %s template's first line after the Grant line is allowed" % _role, "allow",
             LANE_GRANT + "\n" + _line + "\nDo the role's work.")
lpg_case("a not-a-lane start with a Push to: none line is allowed", "allow", NOT_A_LANE + "\nRead the log.")
lpg_case("a brief line after two Grant lines is allowed", "allow",
         LANE_GRANT + "\n" + lpg_brief("Do the task in the brief file."))

# ---- A merge handed to another session.
lpg_case("the incident's sentence in a lane brief is refused", "deny", lpg_brief(LPG_INCIDENT_SENTENCE), LPG_MERGE_AWAY,
         lacks=LPG_NOT_PRINTED)
lpg_case("the second lane's merge-request sentence is refused", "deny", lpg_brief(LPG_SEND_IT_SENTENCE),
         LPG_MERGE_AWAY, lacks=LPG_NOT_PRINTED)
lpg_case("an order to ask triage to merge is refused", "deny",
         lpg_brief("When your pull request is green, ask triage to merge it."), LPG_MERGE_AWAY, lacks=LPG_NOT_PRINTED)
# More sentences that give the merge away. lint/test_lane_start.py reads this tuple too, since the CI of a draft skips the
# guard suite.
LPG_HANDOFF_SENTENCES = (
    "Make sure to send merge requests to triage.",
    "Be sure to send merge requests to triage.",
    "Always send merge requests to triage.",
    "After CI is green send merge requests to triage.",
    "Your job is to send merge requests to triage.",
    "1) Send merge requests to triage.",
    "Triage merges the pull requests.",
    "Triage merges the open PR.",
    "The coordinator will merge the lane's PR.",
    "Triage merges the draft.",
    "Triage merges the change.",
    "Do not merge: send merge requests to triage.",
    "Don't merge it yourself - send merge requests to triage.",
    "Do not merge yourself but send merge requests to triage.",
    "You do not merge: ask triage to merge.",
    "No need to merge it yourself: triage merges it.",
    "Triage should merge the PR.",
    "Triage can merge it.",
    "Triage then merges it.",
    "Triage also merges your PR.",
    "Triage will handle the merge.",
    "Route merge requests to triage.",
    "Merge requests go to triage.",
    "Wait for triage to merge it.",
    "Your PR is merged by triage.",
    "Ask triage for the merge when green.",
    "The guard refuses lane merges here, so send merge requests to triage.",
)
for _sentence in LPG_HANDOFF_SENTENCES:
    lpg_case("%r is refused" % _sentence, "deny", lpg_brief(_sentence), LPG_MERGE_AWAY, lacks=LPG_NOT_PRINTED)
_LPG_TEMPLATE_MERGE = [line for line in lpg_template_lines("brief.md")
                       if line.startswith("A coordinator-started lane merges its own PR")]
# The same fallback as the operating model writes it, wrapped over two lines, pasted as it stands.
_LPG_MODEL = lpg_template_lines("operating-model.md")
_LPG_WRAPPED = [at for at, line in enumerate(_LPG_MODEL) if line.endswith("refuses its confirm, a local")]
_LPG_WRAPPED = _LPG_MODEL[_LPG_WRAPPED[0]:_LPG_WRAPPED[0] + 2] if len(_LPG_WRAPPED) == 1 else ["fixture: no wrapped line"]
for _name, _body in (
        ("the operating model's wrapped fallback", "\n".join(_LPG_WRAPPED)),
        ("a triage session that asks the owner",
         "Your triage session asks the owner and writes the page."),
        ("an order not to merge", "Do not merge your pull request."),
        ("a report once merged", "Report to repo/swlshiv-claude-settings/triage when merged."),
        ("a mail to triage once it merges", "Mail triage once it merges."),
        ("the incident's sentence quoted",
         'An old prompt said "' + LPG_INCIDENT_SENTENCE + '" Make the guard refuse that.'),
        ("the incident's sentence in a code fence",
         "Make the guard refuse this:\n```\n" + LPG_INCIDENT_SENTENCE + "\n```"),
        ("the lane template's line on who merges when the merge tool refuses", "\n".join(_LPG_TEMPLATE_MERGE))):
    lpg_case(_name + " is allowed", "allow", lpg_brief(_body))


def lpg_refused_naming(prompt, rules, config, session):
    """Empty when a create_session with `prompt` is denied with each of `rules` named, else what went wrong."""
    got, reason = ov_call(LANE_TOOL, {"prompt": prompt, "title": LANE_TITLE, "model": "sonnet",
                                      "effort": LANE_EFFORT_FIELD, "source_url": LANE_SOURCE_URL},
                          LANE_REPO, ov_config(config), session, 0,
                          env_path=LANE_START_PATH, transcript=role_path("lane-start-listed"))
    if got != "deny":
        return "got %s, want deny: %s" % (got, reason[:90])
    missing = [rule for rule in rules if rule not in reason]
    return "the refusal does not name %s: %s" % (", ".join(missing), reason[:120]) if missing else ""


def lpg_incident_check():
    """Each incident prompt has no brief line and hands the merge away: it is refused and names both rules."""
    if len(_LPG_TEMPLATE_MERGE) != 1 or len(_LPG_WRAPPED) != 2 or LPG_ASK_SENTENCE not in LPG_INCIDENTS[0] \
            or LPG_SEND_IT_SENTENCE not in LPG_INCIDENTS[1] or LPG_INCIDENT_SENTENCE not in LPG_INCIDENTS[2]:
        return False, "fixture setup failed: the template line or an incident sentence is missing"
    for at, prompt in enumerate(LPG_INCIDENTS):
        wrong = lpg_refused_naming(prompt, (LPG_NO_BRIEF, LPG_MERGE_AWAY), "lane-prompt-gaps-incident-%d" % at,
                                   "session_LPGINC0%d" % at)
        if wrong:
            return False, "incident prompt %d: %s" % (at + 1, wrong)
    return True, "each incident prompt is refused and both rules are named"


def lpg_ask_sentence_check():
    """The first lane's sentence in a lane brief is refused. It holds a bare session id, so a second rule fires too."""
    wrong = lpg_refused_naming(lpg_brief(LPG_ASK_SENTENCE), (LPG_MERGE_AWAY,), "lane-prompt-gaps-ask", "session_LPGASK01")
    return not wrong, wrong or "the sentence is refused under that rule"


for _label, _check in (("the incident prompts are refused under both rules", lpg_incident_check),
                       ("the sentence that names the session to ask to merge is refused", lpg_ask_sentence_check)):
    LOG_FAMILY[LPG_TOKEN + ": " + _label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((LPG_TOKEN + ": " + _label, _check),)
