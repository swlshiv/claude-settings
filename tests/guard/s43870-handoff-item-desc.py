# section 43870
# The item description rule, handoff-item-desc (decision precompact-handoff, 17:19 CST Nov 26, 2026; pick 00:47 CST
# Dec 2, 2026, part ii). A write to a session handoff is judged on every write, with no baseline and no REST read: a
# line that holds a `step:` or `lane:` token needs 4 or more words outside its tokens, or a pointer (a tracked path, #N,
# page:N, or a step blob). A token-only line also passes under a lead-in: the text line directly above it ends with `:`
# and has 4 or more words (decision precompact-handoff, 01:10 CST Dec 2, 2026). A heading never counts. Its remedy says to add a
# description of 4 words or a pointer, and names no target. A write to a file that is not a session handoff is not judged.
#
# The handoff-sections fixtures (s38287) build every handoff here, so handoff-sections never decides a case. A rewrite
# that strips the text from a lane: line is judged the same way as a fresh bare line: both are one write, with no
# baseline to compare, so one bare-line case covers both.
FAMILY = "handoff-item-desc"
HID_RULE = "handoff-item-desc"


def hid_handoff_with(lines, section="Work in flight"):
    """The six-section handoff (hs_text) with `lines` under `section`, as one or more lines of text."""
    body = HS_BODIES[section]
    return hs_text().replace(body, body + lines + "\n", 1)


add("handoff-item-desc: a handoff Write with a step: line that has no description is refused",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF, content=hid_handoff_with("- `step:foo-bar`"))
add("handoff-item-desc: a bare lane: line is refused, as a rewrite that strips its text would be",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF, content=hid_handoff_with("- `lane:lane-one`"))
add("handoff-item-desc: a step: line with three words beside its token is refused (the count is four)",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF, content=hid_handoff_with("- `step:foo-bar` three words here"))
add("handoff-item-desc: a step: line with four words beside its token passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF, content=hid_handoff_with("- `step:foo-bar` four words of text"))
add("handoff-item-desc: a lane: line with a tracked path passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF, content=hid_handoff_with("- `lane:lane-one` builds hooks/guard_handoff.py"))
add("handoff-item-desc: a lane: line with a #N pointer passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF, content=hid_handoff_with("- `lane:lane-one` waits on #4141"))
add("handoff-item-desc: a step: line with a page:N pointer passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF, content=hid_handoff_with("- `step:foo-bar` answered on page:12"))
# FALSE-ALARM shape, pinned to PASS. One line lists several step: ids with one shared description of 8 words outside
# the tokens: the description counts for the line. The stated rule passes it.
add("handoff-item-desc: FALSE-ALARM shape: several step: ids on one line share a description, and pass, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF,
    content=hid_handoff_with("- step:a-one, step:b-two, step:c-three: the three merge-tool checks wait on PR 4141"))
# A token-only line passes when the text line directly above it ends with `:` and has 4 or more words (a lead-in), per
# decision precompact-handoff, 01:10 CST Dec 2, 2026. A heading never counts. The three cases pin the edges of that rule.
add("handoff-item-desc: a token-only list line under a lead-in line, directly below it, passes",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF,
    content=hid_handoff_with("The three merge-tool checks wait here:\n"
                             "step:d-four, step:e-five, step:f-six, step:g-seven"))
add("handoff-item-desc: the same token-only line with its lead-in two lines up, a blank line between, is refused",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF,
    content=hid_handoff_with("The three merge-tool checks wait here:\n\n"
                             "step:d-four, step:e-five, step:f-six, step:g-seven"))
add("handoff-item-desc: a token-only line under a heading only, with no lead-in above it, is refused",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF,
    content=hs_text().replace(HS_BODIES["Work in flight"],
                              "step:d-four, step:e-five, step:f-six, step:g-seven\n", 1))
# The refusal's reason says where a lead-in goes, and does not promise that a list under a colon line passes: only the
# line directly under the lead-in passes, so a second line of such a list is refused.
add("handoff-item-desc: the refusal of a token-only line whose lead-in is two lines up says the lead-in must be directly above",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF, carries=(("directly above", "just above", "immediately above"),),
    content=hid_handoff_with("The three merge-tool checks wait here:\n\n"
                             "step:d-four, step:e-five, step:f-six, step:g-seven"))
add("handoff-item-desc: the refusal's reason does not promise that a list under a colon line passes",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF, lacks="a list under a line that ends with a colon",
    content=hid_handoff_with("The three merge-tool checks wait here:\n\n"
                             "step:d-four, step:e-five, step:f-six, step:g-seven"))
# Scope: the rule judges the session's handoff only. A file beside it, in no handoff folder, is not judged.
add("handoff-item-desc: a Write to a file that is not a session handoff is not judged, so a bare step: line passes",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=os.path.join(NOGIT, "notes.md"), content="- `step:foo-bar`\n")
# A fence that never closes hides nothing: the lines after it are judged as if it never opened. A fence that closes
# still hides the lines between its two marks, so a bare id inside it passes.
add("handoff-item-desc: a bare step: line after a fence that never closes is refused",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF, content=hid_handoff_with("```\n- `step:foo-bar`"))
add("handoff-item-desc: a bare step: line inside a fence that closes passes, silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF, content=hid_handoff_with("```\n- `step:foo-bar`\n```"))
# A bullet that holds its own lane: id is no lead-in for the bullet below it. The first bullet describes itself (seven
# words outside its id), so the refusal can only come from the second bullet's bare id.
add("handoff-item-desc: a bare lane: bullet under a bullet that holds its own lane: id is refused",
    "deny", HID_RULE, tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG,
    file_path=HS_HANDOFF,
    content=hid_handoff_with("- `lane:a` review the merge lanes for the batch:\n- `lane:b`"))
add("handoff-item-desc: a lane: bullet with its own seven-word description passes silently",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=HS_HANDOFF,
    content=hid_handoff_with("- `lane:a` review the merge lanes for the batch:"))
