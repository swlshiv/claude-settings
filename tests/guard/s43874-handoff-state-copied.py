# section 43874
# The flag handoff-state-copied (decision precompact-handoff, rule 6; owner, 19:10 CST Dec 30, 2026, yes to card 1471's C
# as a flag, not a refusal). A write to a session handoff that leaves a line copying a changing state (draft, open,
# queued ...) beside a PR or card number goes through, with one context line that names each such line by its number.
# An Edit or MultiEdit is flagged only for a line it adds. Final states, the owner's quotes, code, a dated premise and
# a number with no state word are silent. The write is never refused.
#
# The handoff-sections fixtures (s38287) build every handoff here, so handoff-sections never decides a case.
import importlib

FAMILY = "handoff-state-copied"
HSF_RULE = "handoff-state-copied"


def hsf_handoff(lines):
    """The six-section handoff with `lines` under Work in flight."""
    body = HS_BODIES["Work in flight"]
    return hs_text().replace(body, body + lines + "\n", 1)


def hsf_case(what, want, tool="Write", session=HS_SID, config=HS_CFG, path=HS_HANDOFF, **tool_input):
    """A row: the write is allowed, and its stdout is one note naming the rule and exactly the line numbers of `want`,
    a tuple of line texts found in the written text; with `want` empty, stdout holds nothing."""
    label = "handoff-state-copied: %s" % what

    def check():
        case = _rr_case("", NOGIT)
        case.update(tool=tool, tool_input=dict(tool_input, file_path=path), session=session, config=config)
        got, reason = decide(case)
        stdout = case.get("stdout", "")
        note = lift_line.note_of(stdout)
        if got == "deny":
            return False, "%s: refused, want a write that goes through: %s" % (what, reason[:90])
        if not want:
            return got == "allow" and not stdout.strip(), "%s: want silence, got %s %s" % (what, got, stdout[:120])
        if note is None:
            return False, "%s: no note on stdout (%s)" % (what, got)
        text = tool_input.get("content")
        if text is None:
            text = _read_hsf(path)
            for edit in tool_input.get("edits", [tool_input]):
                text = text.replace(edit["old_string"], edit["new_string"], 1)
        rows = text.split("\n")
        numbers = ", ".join(str(rows.index(line) + 1) for line in want)
        expected = "Lines %s " % numbers
        return (HSF_RULE in note and expected in note), "%s: want %r, got %r" % (what, expected, note[:200])

    LOG_FAMILY[label] = FAMILY
    global LOG_CHECKS
    LOG_CHECKS = LOG_CHECKS + ((label, check),)


def _read_hsf(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


HSF_FLAGGED = (
    ("a PR in draft, the word a few words on", "- #6117 ready-made transcript reader, draft in review"),
    ("the state word before the number", "- draft #551 holds the reader"),
    ("an open card", "- card 1347, still open"),
    ("an open page item", "- page:1388 unanswered"),
    ("a queued PR", "- #6058 is in the merge queue, queued"),
    ("a list of open card numbers", "- Page items on this work, open: 1262, 1347, 1388"),
    ("a premise with no checked date", "- P2 [notes] card 1438 is open. Source: the page. Checked never."),
    ("a state word right after a colon", "- #6122: draft"),
    ("a PR written without the hash", "- PR 6122 is still a draft"),
    ("a PR written with PR and a hash", "- PR#6122 draft"),
    ("another repo's PR", "- swlshiv/q_max#955 draft"),
    ("a list of open cards with words before the colon", "- Open page items: 1262, 1347, 1388"),
    ("a list of open ids with no commas", "- open: #1262 #1347"),
)
for _what, _line in HSF_FLAGGED:
    hsf_case("%s is flagged by its line number" % _what, (_line,), content=hsf_handoff(_line))

hsf_case("two bad lines are both named, in one note",
         ("- #11 draft", "- card 12 open"), content=hsf_handoff("- #11 draft\n- card 12 open"))

HSF_SILENT = (
    ("a merged PR", "- #6110 merged"),
    ("a closed card", "- card 1347 closed, answered"),
    ("a number with no state word", "- #6117 next: run the review"),
    ("a state word with no number", "- The draft is not written yet."),
    ("a hyphenated word", "- #6117 ready-made transcript reader"),
    ("a condition written with a colon", "- #745 green: merge it"),
    ("an unmerged PR in option text", "- Leave #68 unmerged"),
    ("the owner's quoted words", "- Owner, 18:07: \"leave #68 a draft\" (#68)"),
    ("inline code", "- #12: read `gh api pulls?state=open` for its state"),
    ("a closed fence", "```\n#11 draft\n```"),
    ("a premise with a checked date", "- P1 [read] #11 is a draft. Source: REST. Checked 2026-12-30 19:00."),
    ("a word in another clause", "- #11 landed the reader; the next report is a draft"),
    ("a word far from the number", "- #11 adds the reader that the audit uses to find every ask still open"),
    ("a reviewed head", "- #11 reviewed at head 71d60b1"),
    ("a line written as the prompt says", "- #11: review it, then merge with the merge tool"),
)
for _what, _line in HSF_SILENT:
    hsf_case("%s is silent" % _what, (), content=hsf_handoff(_line))

# Edits judge only the lines they add. Own config folder: these cases read a handoff on disk.
HSF_CFG = os.path.join(ROOT, "hsf-cfg")
HSF_SID = "3f0a9d21-0000-4000-8000-00000000f1a9"
HSF_PATH = hs_handoff(HSF_CFG, HSF_SID)
HSF_OLD = "- #9 draft"


def _build_hsf():
    hs_install(HSF_CFG, hs_prompt_text())
    write(HSF_PATH, hsf_handoff(HSF_OLD))


lazy_fixture([HSF_CFG], _build_hsf)
_hsf_edit = dict(session=HSF_SID, config=HSF_CFG, path=HSF_PATH)
hsf_case("an Edit that adds a bad line is flagged", ("- #10 open",), tool="Edit",
         old_string=HSF_OLD, new_string=HSF_OLD + "\n- #10 open", **_hsf_edit)
hsf_case("an Edit that leaves an old bad line alone is silent", (), tool="Edit",
         old_string=HSF_OLD, new_string=HSF_OLD + "\n- #10 next: review", **_hsf_edit)
hsf_case("a MultiEdit that adds a bad line in its second edit is flagged", ("- card 7 open",), tool="MultiEdit",
         edits=[{"old_string": HSF_OLD, "new_string": HSF_OLD + "\n- #10 next: review"},
                {"old_string": "- #10 next: review", "new_string": "- #10 next: review\n- card 7 open"}],
         **_hsf_edit)

add("handoff-state-copied: a Write to a file that is not a session handoff is not judged",
    "allow", tool="Write", cwd=NOGIT, session=HS_SID, config=HS_CFG, silent=True,
    file_path=os.path.join(NOGIT, "notes.md"), content="- #11 draft\n")


def hsf_no_process():
    """The flag's stated cost: it starts no process."""
    module = importlib.import_module("guard_handoff")
    started, real = [], subprocess.Popen
    subprocess.Popen = lambda *args, **kwargs: started.append(args)
    try:
        hits = module.handoff_state_lines((None, hsf_handoff("- #11 draft")))
    finally:
        subprocess.Popen = real
    return len(hits) == 1 and not started, "want one line found and no process start, got %r and %d" % (hits, len(started))


_label = "handoff-state-copied: finding the lines starts no process"
LOG_FAMILY[_label] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((_label, hsf_no_process),)
