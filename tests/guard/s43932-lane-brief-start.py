# section 43932
# A lane start is a create_session whose prompt has a `Lane brief: <step>. Topic: <topic>.` marker line. Its step and
# topic come from that line and its repo from source_url; its tags are never read (step
# session-tags-retired-readers-rest). The first cases run the guard; the rest call a reader straight, as
# lane_settings_direct_case does (section 30130), with leftover tags that differ from the brief line.
FAMILY = "rule9"  # the end-to-end start cases; the reader cases below set lane-step-dup

LBS_TOKEN = "lane-brief-start"  # every label carries it, so MUTATE_ONLY=lane-brief-start runs these cases alone


def lbs_module(name):
    """A hook module by its name, from the folder of GUARD, the copy under test, as _guard_under_test loads guard.py."""
    import importlib
    folder = os.path.dirname(GUARD)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    return importlib.import_module(name)


LBS_LEFTOVER = ("cs-build:lane", "cs-step:other-step", "cs-topic:other-topic", "cs-repo:other/repo")
LBS_START = dict(tool=LANE_TOOL, title=LANE_TITLE, cwd=LANE_REPO, effort=LANE_EFFORT_FIELD, model="sonnet",
                 source_url=LANE_SOURCE_URL)

lane_add(LBS_TOKEN + ": a start with a brief line and no tags is allowed", "allow", prompt=LANE_PROMPT, **LBS_START)
add(LBS_TOKEN + ": a start with a brief line and leftover tags that differ from it is allowed", "allow",
    tags=list(LBS_LEFTOVER), prompt=lane_start_prompt(LANE_PROMPT), transcript=role_path("lane-start-listed"),
    env_path=LANE_START_PATH, **LBS_START)
add(LBS_TOKEN + ": a call with a lane tag and no brief line is no lane start, so it is allowed", "allow",
    tool=LANE_TOOL, cwd=LANE_REPO, tags=["cs-build:lane"], prompt="do the task")


def lbs_step_fields():
    """A start whose brief line names the step dup-step-a on dup-topic in o/r, with leftover tags that each differ."""
    shared = lbs_module("shared_names")
    return {"tags": list(LBS_LEFTOVER), "source_url": shared.LANE_SOURCE_HOST + "o/r",
            "prompt": LANE_GRANT + "\n" + shared.lane_brief_line("dup-step-a", "dup-topic")}


def lbs_step_call_case():
    """_step_call reads the step of a create_session from its brief line, whatever its cs-step tag says."""
    merge = lbs_module("guard_merge")
    shared = lbs_module("shared_names")
    got = merge._step_call(shared.CREATE_SESSION_TOOL, lbs_step_fields())
    if got is None or tuple(got[0]) != ("dup-step-a",):
        return False, "_step_call reads %r from a start whose brief line names dup-step-a, want ['dup-step-a']" % (got,)
    return True, "_step_call reads the step from the brief line, not the tag"


def lbs_step_subject_case():
    """_step_subject returns the repo of source_url and the step of the brief line, whatever the tags say."""
    merge = lbs_module("guard_merge")
    repos, steps = merge._step_subject(lbs_step_fields(), "", None)
    if (tuple(repos), tuple(steps)) != (("o/r",), ("dup-step-a",)):
        return False, "_step_subject reads repos %r and steps %r, want ['o/r'] and ['dup-step-a']" % (repos, steps)
    return True, "_step_subject reads the repo from source_url and the step from the brief line"


def lbs_created_case():
    """created_sessions gives (step, repo, topic) of a start from its brief line and source_url, never from its tags."""
    own = lbs_module("own_session")
    os.makedirs(ROLE_DIR, exist_ok=True)
    path = os.path.join(ROLE_DIR, "lbs-brief-made.jsonl")
    made_id = "session_LBSMADE01"
    call = dict(lbs_step_fields(), title="a lane session")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(role_use("c1", CREATE_SESSION, call) + "\n" + role_result("c1", json.dumps({"id": made_id})) + "\n")
    made = own.created_sessions(path)
    got = made.get(made_id)
    if not isinstance(got, (tuple, list)) or tuple(got) != ("dup-step-a", "o/r", "dup-topic"):
        return False, "created_sessions holds %r for the start, want ('dup-step-a', 'o/r', 'dup-topic')" % (got,)
    return True, "created_sessions gives the step, repo and topic of the brief line and source_url"


def _lbs_log(label, check):
    """Join one log check to LOG_CHECKS with its family. Section 40805 joins LOG_CHECKS_EXTRA before this section runs, so an
    append to LOG_CHECKS_EXTRA here would be dropped; the family is set on LOG_FAMILY, as section 43500 does."""
    global LOG_CHECKS
    LOG_FAMILY[label] = FAMILY
    LOG_CHECKS = LOG_CHECKS + ((label, check),)


FAMILY = "lane-step-dup"
_lbs_log(LBS_TOKEN + ": _step_call reads the brief line's step over a leftover step tag", lbs_step_call_case)
_lbs_log(LBS_TOKEN + ": _step_subject reads source_url and the brief line over leftover tags", lbs_step_subject_case)
_lbs_log(LBS_TOKEN + ": created_sessions gives step, repo and topic from the brief line and source_url", lbs_created_case)
