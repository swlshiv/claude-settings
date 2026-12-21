"""The guard's lane-start combiner: the owner-typed model-word reader and the one-pass lane-start rules.

guard.py is the only entry point. The family holds `owner_names_family` and `owner_names_model` (the one reader of an
owner-typed model word), and the lane-start combiner: `lane_start_hits` collects each lane-start rule a create_session call
breaks, `lane_start_text` words the refusal and `refuse_lane_start` files it, with `LANE_START_COUNT`. judge() in guard.py,
bin/lane-start and hooks/start_check.py read them through `guard`. Each rule it calls stays in its own module. The rule
index stays in guard.py's header.
"""
# INSTALL_ID = "uninstalled"

from guard_agent_spawn import hold_covers_role
from guard_core import refuse
from guard_merge import (
    BRIEF_ID_REASON, BRIEF_TOPIC_REASON, STEP_DUP_REASON, brief_hit, brief_roster_hit, step_dup_hit, step_pr_hit,
)
from guard_rule9 import (
    FLOOR_WORD, LANE_EFFORT_REASON, LANE_MODEL_FLOOR_REASON, LANE_REPO_TAG_REASON, LANE_START_SETTINGS_REASON,
    LANE_TITLE_REASON, below_the_floor, floor_hit, held_model, lane_effort_hit, lane_repo_tag_hit,
    lane_start_settings_hit, lane_title_hit,
)
from shared_names import REPO_TAG, is_lane_create_session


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
    """[(rule, reason, matched)] for each lane-start rule a create_session call that is a lane start breaks, in judge order,
    or [] for a call that is no lane start or breaks none. The seven rules come first; lane-step-dup (part one, the live
    carrier read from `transcript`) follows them. The one collection, read by judge() and by bin/lane-start, so the
    helper checks its own start with the rules the guard applies. Each rule is judged by its own function, so a read that
    fails open there fails open here. `judge_step` False leaves lane-step-dup out, for a caller with no transcript to
    read: with none, step_dup_hit can only answer "unknown", which is a refusal."""
    if not is_lane_create_session(tool, tool_input):
        return []
    hits = []
    briefed = brief_hit(tool, tool_input, transcript, cwd=cwd)
    if briefed:
        hits.append(("lane-one-topic", briefed[1], briefed[0]))
    # lane-step-dup part two sits where main judged it, right after lane-one-topic and ahead of the rest, so a start that
    # breaks another rule and holds a step an open pull request holds is still filed under it and names the pull request.
    held = step_pr_hit(tool, tool_input, transcript) if judge_step else None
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
    repo_tag_hit_tags, lane_repo = lane_repo_tag_hit(tool, tool_input, cwd)
    if repo_tag_hit_tags:
        hits.append(("lane-repo-tag", LANE_REPO_TAG_REASON % (REPO_TAG + (lane_repo or "<owner>/<name>")), repo_tag_hit_tags))
    lane_missing = lane_start_settings_hit(tool, tool_input)
    if lane_missing:
        hits.append(("lane-start-settings", LANE_START_SETTINGS_REASON, lane_missing))
    lane_title = lane_title_hit(tool, tool_input)
    if lane_title:
        hits.append(("lane-title-slug", LANE_TITLE_REASON, lane_title))
    doubled = step_dup_hit(tool, tool_input, transcript, cwd=cwd) if judge_step else None
    if doubled:
        hits.append(("lane-step-dup", doubled[1], doubled[0]))
    return hits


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
            "lane-repo-tag": ("lane-repo-tag", LANE_REPO_TAG_REASON),
            "lane-start-settings": ("lane-start-settings", LANE_START_SETTINGS_REASON),
            "lane-title-slug": ("lane-title-slug", LANE_TITLE_REASON),
        }.get(rule, ("lane-one-topic", BRIEF_TOPIC_REASON))
        last = len(rest) == 1
        refuse(tool, "deny", code, lane_start_text(rest), matched if last else "; ".join(m for _, _, m in rest),
               continue_on_lift=not last)
