# section 43940
FAMILY = "merge"
# The guard's header table holds one row for each rule. The merge-checks row names what the rule refuses: a merge
# while the head has a check pending or red, or when the read could not run. A merge waits only on its own head's
# checks, so the row must not name a wait on another ready pull request's CI run (decision standing-merge-grant).
# The check reads the row from GUARD, the copy the run under test loads, so a GUARD_UNDER_TEST copy is read too.
MC_ROW = "  merge-checks "           # the row starts at column 2: the rule name, then its padding
MC_CONT = " " * 20                   # a row's wrapped lines start past the rule-name column
MC_OWN_HEAD = "pending or red"       # what the row must still name: the head's own refusal
MC_OLD_WAIT = "another ready PR on the base runs CI"  # the refusal the row named before the fix


def merge_checks_row_text(path=GUARD):
    """The merge-checks row of the guard's header table, its wrapped lines joined and whitespace collapsed. None when the
    file holds no single row of that name."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith(MC_ROW)]
    if len(starts) != 1:
        return None
    row = [lines[starts[0]]]
    for line in lines[starts[0] + 1:]:
        if not line.startswith(MC_CONT):
            break
        row.append(line)
    return " ".join(" ".join(row).split())


def merge_checks_row_case():
    """The merge-checks row names the head's own refusal, and names no wait on another ready pull request's CI run."""
    text = merge_checks_row_text()
    if text is None:
        return False, "scope: %s holds no single merge-checks row in its header table" % GUARD
    if MC_OWN_HEAD not in text:  # scope first: a row that lost its own-head refusal must not pass the wait check by vanishing
        return False, "scope: the merge-checks row no longer names the head's %s check: %r" % (MC_OWN_HEAD, text[:160])
    if MC_OLD_WAIT in text:
        return False, "the merge-checks row still names a merge waiting on another ready pull request's CI: %r" % text[:160]
    return True, "the merge-checks row names only the head's own refusal"


MC_LABEL = "merge-checks: the header row names no refusal for another ready pull request"
LOG_FAMILY[MC_LABEL] = FAMILY
LOG_CHECKS = LOG_CHECKS + ((MC_LABEL, merge_checks_row_case),)
FIXTURELESS_CHECKS.add(merge_checks_row_case)  # it reads the guard's text only and builds no fixture
