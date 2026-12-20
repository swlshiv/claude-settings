# section 43932
# Slice 2 of the step-lease reader plan: a lane start is also known by its brief line. The start's prompt holds
# `Lane brief: <step>. Topic: <topic>.` on the first non-blank line after its Grant line, with or without a lane tag.
# Four readers take the brief line where they took only the tag: lane_repo_tag_hit reads the repo of a start with no tags
# from its source_url; _step_call and _step_subject read the step of a start with no step tag; created_sessions records the
# step of each start a transcript made. Each case calls its reader straight, as lane_settings_direct_case does (section
# 30130). Each case asserts the brief-line reading first. The readers do not take the brief line yet, so that assert
# fails until they do. The controls after it are the readings of the tag, which must hold beside the new key.
FAMILY = "rule9"  # the lane_repo_tag_hit case; the step cases below set lane-step-dup

LBS_TOKEN = "lane-brief-start"  # every label carries it, so MUTATE_ONLY=lane-brief-start runs these cases alone
LBS_OTHER_REPO = "someoneelse/other-repo"  # a repo that is not the checkout LANE_REPO names


def lbs_module(name):
    """A hook module by its name, from the folder of GUARD, the copy under test, as _guard_under_test loads guard.py."""
    import importlib
    folder = os.path.dirname(GUARD)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return importlib.import_module(name)


def lbs_repo_case():
    """lane_repo_tag_hit judges a brief-line start with no tags by the repo its source_url names, against the calling
    checkout (LANE_REPO, origin swlshiv/claude-settings). A source_url for another repo is a hit. The matching repo
    passes. A tagged start is judged by its tags, as before, whatever its source_url says."""
    rule9 = lbs_module("guard_rule9")
    shared = lbs_module("shared_names")
    materialize(LANE_REPO)
    create = shared.CREATE_SESSION_TOOL
    base = {"title": LANE_TITLE, "prompt": LANE_GRANT + "\n" + shared.lane_brief_line("lane-x", "alpha"),
            "effort": LANE_EFFORT_FIELD, "model": "sonnet"}
    other_url = shared.LANE_SOURCE_HOST + LBS_OTHER_REPO
    this_url = shared.LANE_SOURCE_HOST + "swlshiv/claude-settings"

    def hit(tool_input):
        return rule9.lane_repo_tag_hit(create, tool_input, LANE_REPO)[1] is not None

    if not hit(dict(base, source_url=other_url)):
        return False, "lane_repo_tag_hit reads no hit for a brief-line start with no tags and a source_url of another repo"
    controls = (
        ("the matching repo passes", dict(base, source_url=this_url), False),
        ("a tagged start with another repo's tag is a hit, whatever its source_url",
         dict(base, tags=[shared.LANE_TAG, shared.REPO_TAG + LBS_OTHER_REPO], source_url=this_url), True),
        ("a tagged start with this repo's tag passes, whatever its source_url",
         dict(base, tags=[shared.LANE_TAG, shared.REPO_TAG + "swlshiv/claude-settings"], source_url=other_url), False),
    )
    for why, tool_input, want in controls:
        if hit(tool_input) != want:
            return False, "%s: lane_repo_tag_hit hit is %r, want %r" % (why, not want, want)
    return True, "a brief-line start with no tags is judged by its source_url; the tag read holds beside it"


def lbs_step_fields():
    """A start with a cs-topic and a cs-repo tag and no step tag, whose brief line names the step dup-step-a."""
    shared = lbs_module("shared_names")
    tags = [shared.LANE_TAG, shared.TOPIC_TAG + "dup-topic", shared.REPO_TAG + "o/r"]
    if any(str(tag).startswith(shared.STEP_TAG) for tag in tags):
        raise AssertionError("scope: the start carries a step tag, so its brief line is not its only step")
    return {"tags": tags, "prompt": LANE_GRANT + "\n" + shared.lane_brief_line("dup-step-a", "dup-topic")}


def lbs_step_call_case():
    """_step_call reads the step of a create_session from its brief line when the start has no step tag. The read is
    the brief line's step, `dup-step-a`."""
    merge = lbs_module("guard_merge")
    shared = lbs_module("shared_names")
    got = merge._step_call(shared.CREATE_SESSION_TOOL, lbs_step_fields())
    if got is None or tuple(got[0]) != ("dup-step-a",):
        return False, "_step_call reads %r from a start with a brief line for dup-step-a and no step tag, want ['dup-step-a']" % (
            got,)
    return True, "_step_call reads the step from the brief line of a start with no step tag"


def lbs_step_subject_case():
    """_step_subject returns the steps of a create_session subject. A start with no step tag takes its step from its brief
    line, `dup-step-a`."""
    merge = lbs_module("guard_merge")
    tags, steps = merge._step_subject(lbs_step_fields(), "", None)
    if tuple(steps) != ("dup-step-a",):
        return False, "_step_subject reads steps %r for a start with a brief line for dup-step-a and no step tag, want ['dup-step-a']" % (
            steps,)
    return True, "_step_subject reads the step from the brief line of a start with no step tag"


def lbs_created_case():
    """created_sessions records a create_session that carries a brief line and no tags under the step its brief line
    names. The value is the tag list of that session, as the callers read it (step_dup_hit reads the step tags from it),
    so it holds the step tag cs-step:<step>."""
    own = lbs_module("own_session")
    shared = lbs_module("shared_names")
    os.makedirs(ROLE_DIR, exist_ok=True)
    path = os.path.join(ROLE_DIR, "lbs-brief-made.jsonl")
    made_id = "session_LBSMADE01"
    lines = [role_use("c1", CREATE_SESSION, {"title": "a lane session",
                                             "prompt": LANE_GRANT + "\n" + shared.lane_brief_line("dup-step-a", "dup-topic")}),
             role_result("c1", json.dumps({"id": made_id}))]
    with open(path, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    made = own.created_sessions(path)
    if made_id not in made:
        return False, "created_sessions holds no entry for a create with a brief line and no tags, want %s" % made_id
    if (shared.STEP_TAG + "dup-step-a") not in list(made[made_id] or ()):
        return False, "created_sessions entry for the brief-line start holds %r, want the step tag cs-step:dup-step-a" % (
            made[made_id],)
    return True, "created_sessions records a brief-line start with no tags under its step"


def _lbs_log(label, check):
    """Join one log check to LOG_CHECKS with its family. Section 40805 joins LOG_CHECKS_EXTRA before this section runs, so an
    append to LOG_CHECKS_EXTRA here would be dropped; the family is set on LOG_FAMILY, as section 43500 does."""
    global LOG_CHECKS
    LOG_FAMILY[label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((label, check),)


_lbs_log(LBS_TOKEN + ": lane-repo-tag reads a brief-line start's repo from its source_url, judged against the checkout",
         lbs_repo_case)
FAMILY = "lane-step-dup"
_lbs_log(LBS_TOKEN + ": _step_call reads the step of a brief-line start with no step tag", lbs_step_call_case)
_lbs_log(LBS_TOKEN + ": _step_subject reads the step of a brief-line start with no step tag", lbs_step_subject_case)
_lbs_log(LBS_TOKEN + ": created_sessions records a brief-line start with no tags under its step", lbs_created_case)
