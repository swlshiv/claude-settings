# section 43882
FAMILY = "check-before-add"
# The check-before-add guard on the open sheet's `## Open gripes` section (owner, 15:03 CST Dec 2, 2026, ruling 53a; decision
# search-claim-matches-search). An Edit
# that adds a top-level bullet (a line that starts `- `) under that heading must state one result in the bullet, `Check:
# new`, `Check: fits <id>` or `Check: changes <id>`, and an item-search over the sheet must have run earlier in the session:
# its last line names the sheet file among its stores. The guard proves the search ran and that a result is stated. It never
# judges whether the gripe is new. Each DENY row is refused on this rule, and each ALLOW row passes with nothing printed.
# The sheet files are real files in the run folder, so the guard reads the section from disk. A nested bullet, a bullet under
# another heading, an edit of an existing bullet, a heading inside a fence and a non-sheet file are not checked.
GRIPE_RULE = "check-before-add"
GRIPE_DIR = os.path.join(ROOT, "check-before-add")
GRIPE_SHEET = os.path.join(GRIPE_DIR, "ledger", "claude-settings-open-work.md")  # the open sheet, a real file
GRIPE_EMPTY = os.path.join(GRIPE_DIR, "ledger", "empty-open-work.md")  # an Open gripes section with no bullet yet
GRIPE_FULL = os.path.join(GRIPE_DIR, "ledger", "full-open-work.md")  # a sheet of about 2000 lines, the section in the middle
GRIPE_FENCED = os.path.join(GRIPE_DIR, "ledger", "fenced-open-work.md")  # a heading inside a fence under another heading
GRIPE_OTHER = os.path.join(GRIPE_DIR, "README.md")  # a file that is not the sheet, with the same heading
GRIPE_UNSEARCHED = os.path.join(GRIPE_DIR, "unsearched.jsonl")  # the session ran no search of the sheet
GRIPE_SEARCHED = os.path.join(GRIPE_DIR, "searched.jsonl")  # the tool's 0 hits line over the sheet
GRIPE_HITS = os.path.join(GRIPE_DIR, "hits.jsonl")  # the tool printed three hits over the sheet
GRIPE_OTHER_STORE = os.path.join(GRIPE_DIR, "other-store.jsonl")  # the tool's 0 hits line over docs/notes only
GRIPE_GREP = os.path.join(GRIPE_DIR, "grep.jsonl")  # a plain grep of the sheet that exited 1
GRIPE_IN_SHEET = os.path.join(GRIPE_DIR, "in-sheet.jsonl")  # the tool ran with --in on the sheet, and its stores line names it
GRIPE_IN_ABSENT = os.path.join(GRIPE_DIR, "in-absent.jsonl")  # the only call names an --in path with the sheet's file name, absent
GRIPE_ITEM = 'bin/item-search "resume"'
GRIPE_IN_ITEM = "bin/item-search --in ledger/claude-settings-open-work.md resume"
GRIPE_IN_ZERO = "0 hits in docs/notes, ledger/claude-settings-open-work.md for resume"
GRIPE_IN_ABSENT_ITEM = "bin/item-search --in ledger/old/claude-settings-open-work.md resume"
GRIPE_IN_ABSENT_OUT = "absent: ledger/old/claude-settings-open-work.md\n0 hits in docs/notes for resume"
GRIPE_UNRELATED = os.path.join(GRIPE_DIR, "unrelated.jsonl")  # a 0-hit search of an unrelated word over the sheet
GRIPE_ROLLBACK = os.path.join(GRIPE_DIR, "rollback.jsonl")  # a 0-hit search of the rollback word over the sheet
GRIPE_UNRELATED_ITEM = 'bin/item-search "zzqxw"'
GRIPE_UNRELATED_ZERO = "0 hits in ledger/claude-settings-open-work.md for zzqxw"
GRIPE_ROLLBACK_ITEM = 'bin/item-search "rollback"'
GRIPE_ROLLBACK_ZERO = "0 hits in ledger/claude-settings-open-work.md for rollback"
# A gripe with its own id (the words before the colon) and no Check mark, and the same id reworded.
ROLLBACK_BULLET = "- lane-rollback-gap: the open sheet has no rollback item for lanes."
SAME_ID_BULLET = "- existing gripe: the lanes stop at a resume, reworded (fits none)"
# The whole sheet after a Write: the one gripe closed, and ROLLBACK_BULLET added with no Check mark.
GRIPE_CLOSE_AND_ADD = "# Open work\n\n## Open gripes\n\n" + ROLLBACK_BULLET + "\n\n## Other items\n\n- an unrelated item\n"
GRIPE_ZERO = "0 hits in ledger/claude-settings-open-work.md for resume"
GRIPE_THREE = ("ledger/claude-settings-open-work.md:12: the lanes stop at a resume\n"
               "ledger/claude-settings-open-work.md:40: resume the lane\n"
               "ledger/claude-settings-open-work.md:41: resume after a compaction\n"
               "3 hits in ledger/claude-settings-open-work.md for resume")
GRIPE_OTHER_ZERO = "0 hits in docs/notes for resume"
GRIPE_GREP_CMD = 'git show origin/ledger/sim-manager:ledger/claude-settings-open-work.md | grep -n resume'
NEW_MARK = "Check: new"
FITS_MARK = "Check: fits every-reply-judge"
CHANGES_MARK = "Check: changes every-reply-judge"
GRIPE_BODY = "- nothing checks at a resume that every lane has a next item."  # the gripe a lane would add
OLD_BULLET = "- existing gripe: the lanes stop at a resume (fits none)\n"  # present once in each sheet
SHEET_TEXT = ("# Open work\n\n## Open gripes\n\n" + OLD_BULLET + "  - nested sub-bullet under the existing gripe\n\n"
              "## Other items\n\n- an unrelated item\n")
EMPTY_TEXT = "# Open work\n\n## Open gripes\n\n## Other items\n\n- an unrelated item\n"
FULL_TEXT = ("# Open work\n\n## Other items\n\n" + "".join("- filler item %04d\n" % i for i in range(1000))
             + "\n## Open gripes\n\n" + OLD_BULLET + "\n## Later items\n\n"
             + "".join("- later item %04d\n" % i for i in range(1000)))
FENCED_TEXT = "# Open work\n\n## Other items\n\n```\n## Open gripes\n```\n\n- an unrelated item\n"
OTHER_TEXT = "# Readme\n\n## Open gripes\n\n- old\n"


def write_gripe_files():
    for path, text in ((GRIPE_SHEET, SHEET_TEXT), (GRIPE_EMPTY, EMPTY_TEXT), (GRIPE_FULL, FULL_TEXT),
                       (GRIPE_FENCED, FENCED_TEXT), (GRIPE_OTHER, OTHER_TEXT)):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)


def write_gripe_transcripts():
    os.makedirs(GRIPE_DIR, exist_ok=True)
    unsearched = [role_said("Add the resume gripe to the sheet."), role_use("u1", "Bash", {"command": "git status"}),
                  role_result("u1", "")]
    grep_none = [role_use("g1", "Bash", {"command": GRIPE_GREP_CMD}),
                 role_result_block("g1", is_error=True, content=[{"type": "text", "text": "Exit code 1"}])]
    searched = [role_use("s1", "Bash", {"command": GRIPE_ITEM}), role_result("s1", GRIPE_ZERO)]
    hits = [role_use("s2", "Bash", {"command": GRIPE_ITEM}), role_result("s2", GRIPE_THREE)]
    other = [role_use("s3", "Bash", {"command": GRIPE_ITEM}), role_result("s3", GRIPE_OTHER_ZERO)]
    in_sheet = [role_use("i1", "Bash", {"command": GRIPE_IN_ITEM}), role_result("i1", GRIPE_IN_ZERO)]
    in_absent = [role_use("i2", "Bash", {"command": GRIPE_IN_ABSENT_ITEM}), role_result("i2", GRIPE_IN_ABSENT_OUT)]
    unrelated = [role_use("u1", "Bash", {"command": GRIPE_UNRELATED_ITEM}), role_result("u1", GRIPE_UNRELATED_ZERO)]
    rollback = [role_use("r1", "Bash", {"command": GRIPE_ROLLBACK_ITEM}), role_result("r1", GRIPE_ROLLBACK_ZERO)]
    for path, lines in ((GRIPE_UNSEARCHED, unsearched), (GRIPE_SEARCHED, unsearched + searched),
                        (GRIPE_HITS, unsearched + hits), (GRIPE_OTHER_STORE, unsearched + other),
                        (GRIPE_GREP, unsearched + grep_none), (GRIPE_IN_SHEET, unsearched + in_sheet),
                        (GRIPE_IN_ABSENT, unsearched + in_absent), (GRIPE_UNRELATED, unsearched + unrelated),
                        (GRIPE_ROLLBACK, unsearched + rollback)):
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")


lazy_fixture([GRIPE_SHEET, GRIPE_EMPTY, GRIPE_FULL, GRIPE_FENCED, GRIPE_OTHER], write_gripe_files)
lazy_fixture([GRIPE_UNSEARCHED, GRIPE_SEARCHED, GRIPE_HITS, GRIPE_OTHER_STORE, GRIPE_GREP, GRIPE_IN_SHEET, GRIPE_IN_ABSENT,
              GRIPE_UNRELATED, GRIPE_ROLLBACK], write_gripe_transcripts)


def gripe_edit(path, old, new):
    """The Edit input that replaces `old` with `new` in the file at `path`."""
    return {"file_path": path, "old_string": old, "new_string": new}


def gripe_add(path, bullet):
    """The Edit input that adds one line after the existing gripe of the sheet at `path`."""
    return gripe_edit(path, OLD_BULLET, OLD_BULLET + bullet + "\n")


def gripe_refuse(name, transcript, edit):
    """An Edit the rule refuses: its bullet states no result, or no item-search over the sheet ran before it."""
    add("check-before-add: " + name, "deny", rule=GRIPE_RULE, carries=(("search", "item-search"),), tool="Edit",
        cwd=NOGIT, transcript=transcript, **edit)


def gripe_allow(name, transcript, edit):
    """An Edit the rule passes: no new top-level gripe under the heading, or a gripe that states its result after a search."""
    add("check-before-add: " + name, "allow", silent=True, tool="Edit", cwd=NOGIT, transcript=transcript, **edit)


gripe_refuse("a new top-level gripe with no search is refused",
             GRIPE_UNSEARCHED, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))
gripe_refuse("a gripe that states no result is refused after an item-search of the sheet",
             GRIPE_SEARCHED, gripe_add(GRIPE_SHEET, GRIPE_BODY))
gripe_refuse("a gripe stating new after an item-search of docs/notes only is refused",
             GRIPE_OTHER_STORE, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))
# Only the tool's "0 hits" line backs a none (owner, 15:03 CST Dec 2, 2026, ruling 53a): a grep that exited 1 does not.
gripe_refuse("a gripe stating new after a plain grep of the sheet is refused",
             GRIPE_GREP, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))
gripe_refuse("the same gripe with a forward-slash path and no search is refused",
             GRIPE_UNSEARCHED, gripe_add(GRIPE_SHEET.replace("\\", "/"), GRIPE_BODY + " " + NEW_MARK))
gripe_refuse("a gripe under an empty Open gripes section with no search is refused",
             GRIPE_UNSEARCHED, gripe_edit(GRIPE_EMPTY, "## Open gripes\n", "## Open gripes\n\n" + GRIPE_BODY + " " + NEW_MARK + "\n"))
gripe_refuse("a gripe in a sheet of about 2000 lines with no search is refused",
             GRIPE_UNSEARCHED, gripe_edit(GRIPE_FULL, OLD_BULLET, OLD_BULLET + GRIPE_BODY + " " + NEW_MARK + "\n"))
gripe_refuse("a gripe stating new after an item-search whose --in path is absent is refused",
             GRIPE_IN_ABSENT, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))
# The refusal's remedy names the --in form, which searches the sheet when no stores file names it. The old remedy names
# the plain form only, so this case fails there on the printed reason.
add("check-before-add: the refusal's remedy names the bin/item-search --in form", "deny", rule=GRIPE_RULE,
    carries="bin/item-search --in", tool="Edit", cwd=NOGIT, transcript=GRIPE_UNSEARCHED,
    **gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))

gripe_allow("a truly new gripe stating new after an item-search with no hits is allowed",
            GRIPE_SEARCHED, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))
gripe_allow("a gripe stating new after an item-search --in the sheet, with no hits, is allowed",
            GRIPE_IN_SHEET, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))

# A search covers a gripe only when its words share a root with the gripe's first line. The 0-hit search for an unrelated
# word covers no resume gripe; the control is the resume search above, which shares the root of "resume".
gripe_refuse("a 0-hit item-search of an unrelated word over the sheet does not cover a resume gripe",
             GRIPE_UNRELATED, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))

# An added gripe is one whose id is new. Replacing a gripe with a new id, or closing one while adding a new id, adds a
# gripe: the Check mark is then owed. The 0-hit rollback search covers the new gripe, so only the missing mark is the reason.
add("check-before-add: an Edit that replaces a gripe with a new-id gripe that states no check is refused", "deny",
    rule=GRIPE_RULE, carries=("states no",), tool="Edit", cwd=NOGIT, transcript=GRIPE_ROLLBACK,
    **gripe_edit(GRIPE_SHEET, OLD_BULLET, ROLLBACK_BULLET + "\n"))
add("check-before-add: a whole-sheet Write that closes one gripe and adds an unchecked gripe is refused", "deny",
    rule=GRIPE_RULE, carries=("states no",), tool="Write", cwd=NOGIT, transcript=GRIPE_ROLLBACK,
    file_path=GRIPE_SHEET, content=GRIPE_CLOSE_AND_ADD)
# Control: the same id, reworded, is one gripe kept, not an add.
gripe_allow("rewording a bullet with the same gripe id is not an add",
            GRIPE_UNSEARCHED, gripe_edit(GRIPE_SHEET, OLD_BULLET, SAME_ID_BULLET + "\n"))
gripe_allow("a gripe stating new is not judged as new: the search printed three hits and the gripe passes",
            GRIPE_HITS, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + NEW_MARK))
gripe_allow("a gripe that fits an existing item by id is allowed after the search",
            GRIPE_SEARCHED, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + FITS_MARK))
gripe_allow("a gripe that changes an existing item by id is allowed after the search",
            GRIPE_SEARCHED, gripe_add(GRIPE_SHEET, GRIPE_BODY + " " + CHANGES_MARK))
gripe_allow("a bullet under another heading is not checked",
            GRIPE_UNSEARCHED, gripe_edit(GRIPE_SHEET, "- an unrelated item\n", "- an unrelated item\n- a second unrelated item\n"))
gripe_allow("a nested sub-bullet under the gripe is not checked",
            GRIPE_UNSEARCHED, gripe_edit(GRIPE_SHEET, "  - nested sub-bullet under the existing gripe\n",
                                         "  - nested sub-bullet under the existing gripe\n  - a nested addition\n"))
gripe_allow("an edit of an existing gripe adds no top-level bullet",
            GRIPE_UNSEARCHED, gripe_edit(GRIPE_SHEET, OLD_BULLET, "- existing gripe: the lanes stop at a resume (fits none, reworded)\n"))
gripe_allow("a heading inside a fence does not open the section",
            GRIPE_UNSEARCHED, gripe_edit(GRIPE_FENCED, "- an unrelated item\n", "- an unrelated item\n- a second unrelated item\n"))
gripe_allow("a bullet in a file that is not the sheet is not checked",
            GRIPE_UNSEARCHED, gripe_edit(GRIPE_OTHER, "- old\n", "- old\n- a new gripe in a readme\n"))


# Counts the opens of one transcript that the guard makes on an Edit, through the probe the send family uses (sc_opens).
def gripe_control_check():
    """Scope before subject: the probe sees the transcript open on a sheet Edit that adds a gripe. Without that read, the
    no-read pin below proves nothing."""
    verdict, reason, opened = guard_opens("Edit", gripe_add(GRIPE_SHEET, GRIPE_BODY), GRIPE_UNSEARCHED)
    if verdict == "error":
        return False, "the guard run failed under the open counter: %s" % reason
    if opened == 0:
        return False, "a sheet Edit that adds a gripe opened its transcript 0 times, so the probe sees no read"
    return True, "a sheet Edit that adds a gripe opened its transcript %d time(s)" % opened


def gripe_pin_check():
    """Cost pin: an Edit of a file that is not the sheet is allowed and opens its transcript 0 times."""
    verdict, reason, opened = guard_opens("Edit", gripe_edit(GRIPE_OTHER, "- old\n", "- old\n- a new gripe in a readme\n"),
                                          GRIPE_UNSEARCHED)
    if verdict == "error":
        return False, "the guard run failed under the open counter: %s" % reason
    if verdict != "allow":
        return False, "an Edit of a file that is not the sheet was not allowed: %s" % reason[:100]
    if opened:
        return False, "an Edit of a file that is not the sheet opened its transcript %d time(s), not 0" % opened
    return True, "an Edit of a file that is not the sheet opens its transcript 0 times"


GRIPE_CONTROL_LABEL = "check-before-add: the probe sees a transcript open on a sheet Edit that adds a gripe"
GRIPE_PIN_LABEL = "check-before-add: an Edit of a file that is not the sheet opens no transcript"
LOG_FAMILY[GRIPE_CONTROL_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((GRIPE_CONTROL_LABEL, gripe_control_check),)
LOG_FAMILY[GRIPE_PIN_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((GRIPE_PIN_LABEL, gripe_pin_check),)
