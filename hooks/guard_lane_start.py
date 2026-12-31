"""The guard's lane-start combiner: the owner-typed model-word reader and the one-pass lane-start rules.

guard.py is the only entry point of the hooks. The session-board mod reads `desktop_start_check`, the checks of a desktop
session start. The family holds `owner_names_family` and `owner_names_model` (the one reader of an
owner-typed model word), and the lane-start combiner: `lane_start_hits` collects each lane-start rule a create_session call
breaks, `lane_start_text` words the refusal and `refuse_lane_start` files it, with `LANE_START_COUNT`. judge() in guard.py,
bin/lane-start and hooks/start_check.py read them through `guard`. Each rule it calls stays in its own module.
This module's own `Rule index:` section lists each rule added
here; guard.py's header lists the earlier ones.

Rule index:
  lane-start-no-brief-line  deny. A `create_session` whose first non-blank line after any Grant lines is no `Lane brief:`
                       line, no standing role's template line and no `Not a lane:` line with a `Push to: none` line, and
                       that holds no `Lane brief:` line lower down (that one is lane-one-topic's). (lane-brief-from-step)
  lane-start-merge-away  deny. A `create_session` that is no standing role's start and no start that is no lane, whose
                       prompt, outside fences, quotes and blockquotes, holds a sentence that gives the lane's merge to
                       another session. (lane-brief-from-step)

A desktop start (`desktop_start_check`) meets both rules and brief-dead-name. There a start is a lane only when its first
line after any Grant lines calls itself one (NAMED_LANE); the merge-away rule also reads a start with a Lane brief line.
"""
# INSTALL_ID = "uninstalled"

import os
import re
import sys
import threading

import guard_core as g
import override
from guard_agent_spawn import hold_covers_role
from guard_core import refuse
from guard_merge import (
    BRIEF_ID_REASON, BRIEF_TOPIC_REASON, STEP_DUP_REASON, brief_hit, brief_roster_hit, step_dup_hit, step_pr_hit,
)
from guard_rule9 import (
    FLOOR_WORD, LANE_EFFORT_REASON, LANE_MODEL_FLOOR_REASON, LANE_START_SETTINGS_REASON,
    below_the_floor, floor_hit, held_model, lane_effort_hit,
    lane_start_settings_hit,
)
from shared_names import (
    CREATE_SESSION_TOOL, LANE_BRIEF_MARKER_LINE, NAMED_LANE, NOT_A_LANE_MARKER, NOT_A_LANE_PUSH_LINE, QUOTED_SPAN,
    STANDING_ROLE_BRIEF_LINES, fence_pairs, is_lane_create_session, line_after_grants,
)

LANE_NO_BRIEF_REASON = (
    "this start has no `Lane brief:` line. A lane start opens with its Grant line, then `Lane brief: <step>. Topic: "
    "<topic>.`; `~/.claude/bin/lane-start <step> <topic> '<grant line>' <brief file>` prints the fields of one. A standing "
    "role's start opens with its template's role line. A start that is no lane opens `Not a lane:` and holds the line "
    "`Push to: none`. (decision lane-brief-from-step, lane starts)"
)
LANE_MERGE_AWAY_REASON = (
    "this prompt hands the lane's merge to another session. A lane merges its own pull request: take the sentence out, or "
    "quote it when it is only an example. (decision lane-brief-from-step, lane starts)"
)

# A sentence that gives the lane's merge to another session, by its shape. It must name a session role.
_ROLE = r"(?:triage|coordinator|consultant|arbiter|parent|session)"
_HAS_ROLE = re.compile(r"(?i)\b%s\b" % _ROLE)
_TO_MERGE = r"(?<!whether )(?<!how )\bto\s+merge\b(?!\s+(?:origin/)?main\b)"  # merging main into a branch hands nothing off
# Words that may stand between a role and its verb: "triage should then merge".
_AUX = r"(?:will|shall|should|can|could|may|might|must|would|then|also)"
_WHO = r"\b%s(?:\s+session)?(?:,\s*who)?" % _ROLE  # the role that does the next thing
_A = r"(?:(?:the|your|a)\s+)?"
_NOT_MAIN = r"(?!\s+(?:(?:origin/)?main|its\s+own)\b)"  # merging main, or a role's own pull request, hands nothing off
_MERGE_AWAY = (
    # "Send questions and merge requests by mail to ..."
    re.compile(r"(?i)\b(?:send|mail|message|file|report|pass|post|hand|give|forward|route|direct|submit)\b"
               r".*?\bmerge[- ]requests?\b"),
    # "merge requests go to triage"
    re.compile(r"(?i)\bmerge[- ]requests?\s+(?:%s\s+)*(?:go|goes)\s+to\b" % _AUX),
    # "ask triage to merge it", "mail triage when it is ready to merge", "the session you ask to merge is ..."
    re.compile(r"(?i)\b(?:ask|tell|request|get|have|mail|message|send|report|ping|notify)\b(?!\s+you\b)[^,:]*?" + _TO_MERGE),
    # "wait for triage to merge it"
    re.compile(r"(?i)\bfor\s+%s%s\s+to\s+merge\b%s" % (_A, _ROLE, _NOT_MAIN)),
    # "ask triage for the merge"
    re.compile(r"(?i)\b(?:ask|tell|request|ping)\s+%s%s\b[^,:]*?\bfor\s+%smerge\b" % (_A, _ROLE, _A)),
    # "triage merges the open PR", "triage should merge it", "triage will merge": whatever it merges
    re.compile(r"(?i)%s(?:(?:\s+%s)+\s+merges?|\s+merges|\s+merge(?=\s+(?:it|them|your|the|this)\b))\b%s"
               % (_WHO, _AUX, _NOT_MAIN)),
    # "triage will handle the merge"
    re.compile(r"(?i)%s(?:\s+%s)*\s+handles?\s+(?:(?:the|your|all)\s+)?merg(?:es?|ing)\b" % (_WHO, _AUX)),
    # "your PR is merged by triage"
    re.compile(r"(?i)\bmerged\s+by\s+%s%s\b" % (_A, _ROLE)),
    # "leave the merge to the coordinator"
    re.compile(r"(?i)\b(?:leave|hand|give|pass)\b[^,:]*?\bmerg(?:e|ing)\b[^,:]*?\bto\s+%s%s\b" % (_A, _ROLE)),
    # "hand the pull request to triage for merging"
    re.compile(r"(?i)\bto\s+%s%s\s+for\s+%smerg(?:e|ing)\b" % (_A, _ROLE, _A)),
)
_NEGATION = re.compile(r"(?i)\b(?:not|never|no)\b|n't\b")
_CLAUSE_END = re.compile(r"(?i)[,:()]|\s-+\s|[\u2013\u2014]|\bbut\b")  # a negation before one of these says nothing after it
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")
_OWN_BLOCK = re.compile(r"\s*(?:[-*+#|]|\d+[.)])")  # a list item, a heading or a table row never continues the line above


def _paragraphs(prompt: str) -> list:
    """The prompt's own words as paragraphs, a wrapped line joined to the one above it, so a sentence reads whole. A
    fenced block, a blockquote row and a quoted or backticked span are another text's words: each is left out, and the
    first two end a paragraph, as a blank line does."""
    lines = prompt.splitlines()
    fenced = {at for first, last in fence_pairs(lines) or () for at in range(first, last + 1)}
    paragraphs, open_one = [], False
    for at, line in enumerate(lines):
        if at in fenced or not line.strip() or line.lstrip().startswith(">"):
            open_one = False
            continue
        text = QUOTED_SPAN.sub(" q ", line).strip()  # line by line, so a lone quote never spans two
        if open_one and not _OWN_BLOCK.match(line):
            paragraphs[-1] += " " + text
        else:
            paragraphs.append(text)
        open_one = True
    return paragraphs


def _merge_away_sentence(prompt: str) -> str:
    """The first sentence of `prompt`'s own words (_paragraphs) that gives the lane's merge away, or "". A sentence that
    says the merge tool refuses its confirm is the lane template's own line on who merges then."""
    for paragraph in _paragraphs(prompt):
        for sentence in _SENTENCE_END.split(paragraph):
            if not _HAS_ROLE.search(sentence) or "refuses its confirm" in sentence:
                continue
            for shape in _MERGE_AWAY:
                found = shape.search(sentence)
                # A negation in the match, or just before it in its own clause, turns the order around.
                if found and not _NEGATION.search(_CLAUSE_END.split(sentence[:found.start()])[-1][-30:] + found.group(0)):
                    return sentence.strip()
    return ""


def _prompt_hits(tool: str, tool_input) -> list:
    """The hits of the two rules that judge a create_session by its prompt, lane start or not. A standing role's start and
    a start that is no lane are no lane, so neither rule reads them further."""
    if tool != CREATE_SESSION_TOOL or not isinstance(tool_input, dict):
        return []
    prompt = tool_input.get("prompt")
    prompt = prompt if isinstance(prompt, str) else ""
    hits = []
    if not is_lane_create_session(tool, tool_input):
        first = line_after_grants(prompt)
        if first.startswith(STANDING_ROLE_BRIEF_LINES):
            return []
        if first.startswith(NOT_A_LANE_MARKER) and any(line.strip() == NOT_A_LANE_PUSH_LINE for line in prompt.splitlines()):
            return []
        hits.append(("lane-start-no-brief-line", LANE_NO_BRIEF_REASON, first[:80] or "a start with no prompt"))
    away = _merge_away_sentence(prompt)
    if away:
        hits.append(("lane-start-merge-away", LANE_MERGE_AWAY_REASON, away[:120]))
    return hits


# A desktop start's refusals. No pointer to bin/lane-start, which prints the fields of a cloud start. The mod cuts a
# refusal at 600 characters, so these stay short.
DESKTOP_NO_BRIEF_REASON = (
    "a lane start needs a line 'Lane brief: STEP. Topic: TOPIC.'; a start that is no lane opens 'Not a lane:' and holds "
    "'Push to: none'."
)
DESKTOP_MERGE_AWAY_REASON = "a lane merges its own pull request: cut the sentence that hands the merge away, or quote it."
# The seconds the name check may take. The mod stops the whole run at 50 for a prompt with a name (register.mjs
# NAMED_CHECK_MS), which would lose the lane refusals, so this check ends first and the start runs with a note. A dead
# ruling is the slow case: it searches every record before it refuses.
NAME_CHECK_SECONDS = 45


def desktop_lane_hits(prompt: str) -> list:
    """[(rule, reason, matched)] for the lane rules a desktop session start breaks, or []. Most desktop starts are no
    lane, so only a start that calls itself one on its first line needs a Lane brief line."""
    first = line_after_grants(prompt)
    if first.startswith(STANDING_ROLE_BRIEF_LINES):
        return []
    lines = prompt.splitlines()
    if first.startswith(NOT_A_LANE_MARKER) and any(line.strip() == NOT_A_LANE_PUSH_LINE for line in lines):
        return []
    fenced = {at for start, end in fence_pairs(lines) or () for at in range(start, end + 1)}
    briefed = any(LANE_BRIEF_MARKER_LINE.match(line) for at, line in enumerate(lines) if at not in fenced)
    named = bool(NAMED_LANE.search(first))
    hits = []
    if named and not briefed:
        hits.append(("lane-start-no-brief-line", DESKTOP_NO_BRIEF_REASON, first[:80]))
    away = _merge_away_sentence(prompt) if named or briefed else ""
    if away:
        hits.append(("lane-start-merge-away", DESKTOP_MERGE_AWAY_REASON, away[:120]))
    return hits


def _start_folder(cwd: str, repository: str, caller: str) -> str:
    """The folder whose records judge a start's names, or "" when that is not sure. The start's own `cwd` wins. A start
    that names a repository and no folder may run anywhere, so the caller's folder says nothing of it."""
    if cwd:
        folder = os.path.expanduser(cwd)
        return folder if os.path.isabs(folder) and os.path.isdir(folder) else ""
    return "" if repository else caller


def _dead_name(prompt: str, folder: str):
    """((rule, reason, matched) or None, note or "") from brief_dead_name_check, ended at NAME_CHECK_SECONDS."""
    found = []

    def judge():
        try:
            from guard_brief import brief_dead_name_check
            found.append((brief_dead_name_check(CREATE_SESSION_TOOL, {"prompt": prompt}, folder), ""))
        except Exception as error:
            found.append((None, "%s: %s" % (type(error).__name__, error)))

    worker = threading.Thread(target=judge, daemon=True)
    worker.start()
    worker.join(NAME_CHECK_SECONDS)
    if not found:
        return None, "not done in %d seconds" % NAME_CHECK_SECONDS
    dead, note = found[0]
    return (("brief-dead-name", dead[0].replace("`", "'"), dead[1][:120]) if dead else None), note


def desktop_start_check(session: str, agent, tool: str, prompt: str, cwd: str = "", repository: str = "",
                        caller: str = "") -> None:
    """Print what the session-board mod reads for one desktop start: `deny` and the refusal when a rule is broken and
    not lifted, `note` and a line when a check could not run. Each rule has its own override and guard.log line. A check
    that fails never silences another. Ends the process, so a name check still running cannot hold it."""
    hits, notes = [], []
    try:
        hits = desktop_lane_hits(prompt)
    except Exception as error:
        notes.append("lane rules not checked: %s: %s" % (type(error).__name__, error))
    if "Step:" in prompt or "Ruling:" in prompt:
        folder = _start_folder(cwd, repository, caller)
        if folder:
            dead, why = _dead_name(prompt, folder)
            # The dead name leads: a cut at the mod's limit then takes a lane rule's text, never the name.
            hits = ([dead] if dead else []) + hits
            if why:
                notes.append("Step and Ruling names not checked: " + why)
    standing = []
    if hits:
        g.set_log_session(session)
        g.set_override_context(session, agent or None)
    for rule, reason, matched in hits:
        try:
            lifted = override.take(session, agent or None, override.now(), rule)
        except Exception:
            lifted = None
        ok = lifted in override.LIFTS
        g.record(tool, lifted if ok else "deny", rule, matched)
        if not ok:
            standing.append((rule, reason))
    if standing:
        offers = ", ".join("override " + rule for rule, _ in standing)
        print("deny\nStart refused. To lift, the owner types: %s. %s" % (
            offers, " ".join("Rule %s: %s" % (rule, " ".join(reason.split())) for rule, reason in standing)))
    if notes:
        print("note\n" + " ".join("; ".join(notes).split()))
    sys.stdout.flush()
    os._exit(0)


def owner_names_family(payload, family, role=None, turn=None) -> bool:
    """True when the session holds the model `family` (held_model, scoped to the roles it names, hold_covers_role), or when
    the owner's last typed turn names `family` and no mention of it is negated. The one reader of an owner-typed model word,
    for any family of shared_names.MODEL_FAMILIES: owner_names_model reads it for the floor's Haiku, hooks/start_check.py for
    the model a started session runs. A hold that names other roles lifts no spawn of `role`, though the text match below
    may. A hold the latest turn negates ("Do not use haiku") is no hold (override.model_override). The plain text match
    stays beside the hold, so a judge that fails never refuses what the text match lets through. The turn is
    override.latest_owner_text, read from the payload's transcript_path on demand, and its mentions are read by
    override.model_mentions (pasted and machine blocks stripped: that text is not the owner's words; a mention is a word
    that holds the family word, so `claude-haiku-4-5` and `haiku-4.5` count; one negated mention refuses the whole turn, "use
    haiku. No, not haiku, use sonnet"; "Not sonnet but haiku" and "Instead use haiku" name it). No transcript_path, an
    unreadable transcript or no mention is False. `turn`, when it is a string, is the owner's words to read in place of the
    transcript's last turn: a caller that judges an earlier turn (hooks/start_check.py reads the turn before a start_session
    call) passes it, and "" is a turn with no words."""
    held = held_model(payload)
    if held and held["model"] == family and hold_covers_role(held, role):
        return True
    transcript = payload.get("transcript_path") if isinstance(payload, dict) else None
    if not isinstance(turn, str) and (not isinstance(transcript, str) or not transcript):
        return False
    try:
        import override
        named, negated = override.model_mentions(turn if isinstance(turn, str) else override.latest_owner_text(transcript), family)
    except Exception:
        return False
    return named and not negated


def owner_names_model(payload, model, role=None) -> bool:
    """True when the owner names the floor's model `model` (a Haiku name): owner_names_family for FLOOR_WORD. A model that
    is not Haiku is False, so the refusal stands. The Opus ceiling (agent-model-cap) never reads it."""
    return below_the_floor(model) and owner_names_family(payload, FLOOR_WORD, role)


# The lane-start rules, judged together for one create_session that is a lane start (is_lane_create_session). The order is the order the rules refused
# in one at a time, so the first broken rule is the one a refusal is filed under. Each rule keeps its own override.
LANE_START_COUNT = "%d lane-start rules broken:"


def lane_start_hits(tool: str, tool_input, cwd: str, transcript: str = "", judge_step: bool = True,
                    session_id: str = "") -> list:
    """[(rule, reason, matched)] for each lane-start rule a create_session call breaks, in judge order, or [] for a call
    that breaks none. A call that is no lane start is judged by the two prompt rules alone (_prompt_hits), which
    come last for a lane start. Of the rest, the five rules come first; lane-step-dup (part one, the live
    carrier read from `transcript`) follows them. The one collection, read by judge() and by bin/lane-start, so the
    helper checks its own start with the rules the guard applies. Each rule is judged by its own function, so a read that
    fails open there fails open here. `judge_step` False leaves lane-step-dup out, for a caller with no transcript to
    read: with none, step_dup_hit can only answer "unknown", which is a refusal."""
    if not is_lane_create_session(tool, tool_input):
        return _prompt_hits(tool, tool_input)
    hits = []
    briefed = brief_hit(tool, tool_input, transcript, cwd=cwd)
    if briefed:
        hits.append(("lane-one-topic", briefed[1], briefed[0]))
    # lane-step-dup part two sits where main judged it, right after lane-one-topic and ahead of the rest, so a start that
    # breaks another rule and holds a step an open pull request holds is still filed under it and names the pull request.
    held = step_pr_hit(tool, tool_input, transcript, cwd=cwd) if judge_step else None
    if held:
        hits.append(("lane-step-dup", held[1], held[0]))
    named_id = brief_roster_hit(tool, tool_input, cwd)
    if named_id:
        hits.append(("brief-ids-in-roster", named_id[1], named_id[0]))
    floor_model = floor_hit(tool, tool_input)
    # The owner's model name lifts the floor here as at step 9; the transcript is read only when the floor fires.
    if floor_model and not owner_names_model({"transcript_path": transcript, "session_id": session_id}, floor_model):
        hits.append(("agent-model-floor", LANE_MODEL_FLOOR_REASON, floor_model))
    lane_prompt = lane_effort_hit(tool, tool_input)
    if lane_prompt:
        hits.append(("lane-effort-pin", LANE_EFFORT_REASON, lane_prompt))
    lane_missing = lane_start_settings_hit(tool, tool_input)
    if lane_missing:
        hits.append(("lane-start-settings", LANE_START_SETTINGS_REASON, lane_missing))
    doubled = step_dup_hit(tool, tool_input, transcript, cwd=cwd) if judge_step else None
    if doubled:
        hits.append(("lane-step-dup", doubled[1], doubled[0]))
    return hits + _prompt_hits(tool, tool_input)


def lane_start_text(hits: list) -> str:
    """The refusal text for the broken rules `hits`: their own remedy for one, else a count line and a line per rule."""
    if len(hits) == 1:
        return hits[0][1]
    return "\n".join([LANE_START_COUNT % len(hits)] + [rule + ": " + reason for rule, reason, _ in hits])


def refuse_lane_start(tool: str, hits: list) -> None:
    """Refuse once for the broken lane-start rules `hits`, under the first one's name, listing every one still broken. An
    override names one rule: when it lifts the first, the call goes on to the rules still broken, refused the same way
    under the next one's name. When it lifts the last, refuse() ends the call as for any lifted rule. Never lifts another
    rule's refusal."""
    for at in range(len(hits)):
        rest = hits[at:]
        rule, _, matched = rest[0]
        # The table gives the refusal audit a literal id for each lane-start rule, with a reason that rule can print. The
        # printed text is lane_start_text(rest). An id outside the table still refuses, under lane-one-topic.
        code, why = {
            "lane-one-topic": ("lane-one-topic", BRIEF_TOPIC_REASON),
            "lane-step-dup": ("lane-step-dup", STEP_DUP_REASON),
            "brief-ids-in-roster": ("brief-ids-in-roster", BRIEF_ID_REASON),
            "agent-model-floor": ("agent-model-floor", LANE_MODEL_FLOOR_REASON),
            "lane-effort-pin": ("lane-effort-pin", LANE_EFFORT_REASON),
            "lane-start-settings": ("lane-start-settings", LANE_START_SETTINGS_REASON),
            "lane-start-no-brief-line": ("lane-start-no-brief-line", LANE_NO_BRIEF_REASON),
            "lane-start-merge-away": ("lane-start-merge-away", LANE_MERGE_AWAY_REASON),
        }.get(rule, ("lane-one-topic", BRIEF_TOPIC_REASON))
        last = len(rest) == 1
        refuse(tool, "deny", code, lane_start_text(rest), matched if last else "; ".join(m for _, _, m in rest),
               continue_on_lift=not last)
