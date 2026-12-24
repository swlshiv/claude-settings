# Mutant rows for how the guards read a lane start: by its brief line and source_url, never by its tags.
# Row shape: (label, old text, new text, target, required case name), read by hooks/mutate_shared.py folder_files.

ROWS = [
    ("lane-brief-start: a lane tag marks a lane start again",
     "    return any(LANE_BRIEF_MARKER_LINE.match(line.strip()) for line in prompt.splitlines())",
     '    return any(LANE_BRIEF_MARKER_LINE.match(line.strip()) for line in prompt.splitlines()) or any(str(t).strip().casefold() == LANE_TAG for t in tool_input.get("tags") or [])',
     "guard", "a call with a lane tag and no brief line is no lane start"),
    ("lane-brief-start: no call is a lane start, so no lane check fires",
     "    return any(LANE_BRIEF_MARKER_LINE.match(line.strip()) for line in prompt.splitlines())",
     "    return False",
     "guard", "lane-start-settings: lane start with no model is denied"),
    ("lane-brief-start: every create_session with a prompt is a lane start",
     "    return any(LANE_BRIEF_MARKER_LINE.match(line.strip()) for line in prompt.splitlines())",
     "    return True",
     "guard", "lane-start-settings: coordinator call with no model and no source_url is allowed"),
    ("lane-brief-start: _step_call reads a leftover cs-step tag over the brief line",
     "        step = lane_brief_step(tool_input)\n        return ([step], None) if step else None",
     '        step = next((str(t)[len(STEP_TAG):] for t in tool_input.get("tags") or [] if str(t).startswith(STEP_TAG)), "") or lane_brief_step(tool_input)\n'
     "        return ([step], None) if step else None",
     "guard", "_step_call reads the brief line's step over a leftover step tag"),
    ("lane-brief-start: _step_subject reads a leftover cs-repo tag over source_url",
     "        repo, step = lane_source_repo(tool_input).lower(), lane_brief_step(tool_input)\n",
     "        repo, step = lane_source_repo(tool_input).lower(), lane_brief_step(tool_input)\n"
     '        repo = next((str(t)[len(REPO_TAG):] for t in tool_input.get("tags") or [] if str(t).startswith(REPO_TAG)), repo)\n',
     "guard", "_step_subject reads source_url and the brief line over leftover tags"),
    ("lane-brief-start: created_sessions keeps a leftover cs-step tag over the brief line",
     '    return step.lower(), lane_source_repo(call_input).lower(), (topic or "").lower()',
     '    step = next((str(t)[8:] for t in call_input.get("tags") or [] if str(t).startswith("cs-step:")), step)\n'
     '    return step.lower(), lane_source_repo(call_input).lower(), (topic or "").lower()',
     "guard", "created_sessions gives step, repo and topic from the brief line and source_url"),
    ("lane-effort-pin: a Grant line that holds nothing passes the pin",
     "    if grant_line_holds_words(first):",
     '    if first.startswith("Grant:"):',
     "guard", "a grant line that is only a comma is denied"),
    # git_reads.origin_slug, which the lane guards share with decision merge-confirm-repo.
    ("lane-brief-start: a local path origin is not parsed, so it reads as no repo",
     "    else:\n        path = url\n",
     '    else:\n        path = url.partition(":")[2]\n',
     "guard", "origin_slug reads a local path origin"),
    ("lane-brief-start: an scp origin keeps its host in the owner",
     '    elif ":" in url.partition("/")[0]:\n',
     '    elif False:\n',
     "guard", "origin_slug reads an scp origin"),
]
