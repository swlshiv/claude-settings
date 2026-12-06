#!/usr/bin/env python3
"""Ports the claude-settings open-work sheet into roadmap step files, for one run.

    port_open_work.py [--repo DIR] [--sheets-ref REF] [--steps-ref REF] [--list BUCKET] [--write CHECKOUT]

Without --write it is a dry run: it reads the three sheets and the existing steps from git refs (fetch them first), prints
the count of each bucket and writes nothing. Each line of each sheet lands in exactly one bucket. --list prints the rows
of one bucket or note. --write puts each new step in CHECKOUT/roadmap/data/steps/, never over an existing file, and never
commits or pushes. The done sheet makes no step: each of its rows is cited against a done step, or dropped. The
owner-decisions sheet makes no step either: it logs the owner's words, and its gripe entries are only counted. Open
gripes are rows of the open sheet (decision gripe-loop).
A row the sheet left untitled costs one GitHub REST read of its PR's title. Home folders are cut from written text.
A new row that names a step, or shares a PR with one, is judged in SAME_ROW, PARTLY or APART. `--list unjudged` shows
those no table holds: read them before --write.
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
ROOT = os.path.dirname(HERE)
for folder in ("hooks", "lint", os.path.join("skills", "roadmap")):
    sys.path.insert(0, os.path.join(ROOT, folder))
import _nowindow  # noqa: E402  the one home of a no-window child start
import build  # noqa: E402  skills/roadmap/build.py: the step statuses and the note word cap
import check_artifact_cites  # noqa: E402  the step folder on the record branch
import check_ledger  # noqa: E402  the sheet paths, the row form and the git object reader
import layout  # noqa: E402  the record branch's name
import local_time  # noqa: E402  the Central stamp
import shared_names  # noqa: E402  this repo's owner/name

STEPS = check_artifact_cites.STEP_FOLDER
SLUG_CAP = 32  # time-pinned-ok: the house slug length (rule git-slug-then-claim-number), not an outsider's number
TITLE_CAP = 120  # time-pinned-ok: our own title width, not a limit
PHASE = "next"  # the sheet names no phase; `now` would put every ported step in the ready list

FINISHED = re.compile(r"(?:done|closed|dropped|landed|folded|superseded|merged)\b", re.I)
# A gripe entry of the owner-decisions sheet: `## <gripe> (T<n>, <kind>) - <status>`.
GRIPE_ENTRY = re.compile(r"## .*\(T\d[^()]*\) - (.+)")
# The PR a row is about: its head starts `PR <n>` or `step:pr-<n>`. A PR named later in a row is not its subject.
SUBJECT_PR = re.compile(r"- (?:step:pr-?|PR )(\d+)\b")
# A row that names its own step in its text: `(step <slug>)` or `(step:<slug>)`, the slug alone in the brackets.
NAMED_STEP = re.compile(r"\(step[ :]+(?:step:)?`?([a-z0-9][a-z0-9\-]*)`?\)")
# A home folder carries the account name and a step file is public, so each form of it is cut: a path, and the
# dashed form a project folder's name takes.
HOME_PATH = re.compile(r"(?:[A-Za-z]:)?[\\/]Users[\\/][^\\/\s`'\"),;:|]+")
DASHED_HOME = re.compile(r"-Users-[A-Za-z0-9._]+")
NO_TITLE = "(title not on the sheet)"
PULL_TITLE_TIMEOUT = 60  # time-pinned-ok: a hang guard on one REST read
# PR rows whose existing step is the same work under another title, judged by reading both. Titles alone cannot show it.
SAME_WORK = {
    2851: "pass-claim-cites-verdict",
    2869: "pr-ledger-round-ages",
    3097: "allow-merge-base-red-ok",
    3244: "pre-existing-needs-main-run",
    3286: "model-layout-to-table",
    3335: "hold-names-its-end",
    3339: "spawn-guard-marker-any-line",
    3370: "cloud-snapshot-age-check",
    3409: "ci-batch-mac-runner",
    3415: "ready-step-hang-no-timeout",
    3421: "root-clause-done-at-fix-check",
    3470: "check-glossary-installed-root",
    3478: "base-red-ok-checks-revert",
    3519: "review-carries-live-head",  # the step records this PR, though the PR's text names a step with no file
}
# The judgments below are of rows by the slug the script derives, each read against the step it names or shares a PR with.
# SAME_ROW: the live step covers the whole row, so the row matches it.
SAME_ROW = {
    "g15-b-step-state-reads-live": "step-state-reads-live",
    "g16-i-queue-score-plus-agent-no": "queue-score-plus-agent",
    "g18-f-build-from-the-last-dry": "combine-tournament",
    "g5-fix-brief-suite-scope-may-be": "fix-brief-suite-scope",
    "k13-heartbeat-rebase-b16-2-pr": "ready-step-hang-no-timeout",
    "k26-question-form-widening": "widening-rule-guideline",
    "k29-fence-marker-skip-b19-2-pr": "spawn-guard-marker-any-line",
    "k38-starter-revive-reopen-pr": "ios-apps-test-shapes",
    "k39-pr-template-copies-b15-4-pr": "pr-3579-pr-template-copies-equal",
    "k41-time-pinned-tests-b16-4": "time-pinned-tests-go",
    "k42-stale-snapshot-warning-b19-3": "cloud-snapshot-age-check",
    "page-item-540-usage-brake": "usage-brake",
    "r-brake-b14-3-l2-usage-brake": "usage-brake",
}
_ROLE_ROWS = "model-layout-to-table role-md-no-override-opus"
# PARTLY: the step covers part of the row, or the row follows one up. The row stays new and its note names the step.
PARTLY = {
    "answered-needs-source-refuses-a": "answered-needs-source",
    "b15-7-d-pr-3471-record-gate": "child-repos-decision-claude-md-gap",
    "checked-stamp-terminal-reads": "handoff-checked-stamp",
    "cite-resolver-one-home": "brief-claim-has-probe spawn-searches-existing-builds",
    "g14-step-states-triage-retitles": "usage-brake",
    "g20-lane-a-records-close-pr-3231": "one-owner-per-pr",
    "gripe-ready-pass-redirected-not": "ready-mcp-mark-guard",
    "gs-report-re-port-stale-drafts-3": _ROLE_ROWS + " pr-3575-deadline-ask-census spawn-guard-marker-any-line",
    "k1-archive-branch-lease-remedy": "lease-remedy-form pr-3580-lease-remedy-form step-done-check-field",
    "k19-close-batch-prs-3478-3097-as": "allow-merge-base-red-ok base-red-ok-checks-revert batch-label-setter "
                                        "check-glossary-installed-root hold-names-its-end "
                                        "lane-lint-names-clashing-open-pr step-done-check-field",
    "k21-dirty-copies-label-in-the": "pr-3572-path-cap-census",
    "lint-seconds-3600-in-merge-merge": "time-pinned-tests-go",
    "merge-py-drafts-on-no-list": "live-rebuild-named-limits lock-refusal-names-holder review-carries-live-head",
    "n1-roadmap-and-page-writer": _ROLE_ROWS,
    "n18-each-owner-question-split": "pr-3581-lane-ack-question-revive pr-3582-task-options-departs",
    "n19-unstarted-check-spawner-s": "pr-3581-lane-ack-question-revive",
    "n23-revive-mailbox-prs-3137-3211": "mail-guards-read-send-message mail-read-receipt",
    "n29-90-93-97-weekly-usage": "usage-brake",
    "n9-how-a-session-takes-a-hat": _ROLE_ROWS,
    "note-usage-brake-account-scope": "usage-brake",
    "open-draft-prs-on-no-list-found": "ci-batch-mac-runner open-asks-listed-at-wake pr-3578-revive-open-asks-at-wake",
    "pr-3354": "stylisms-apply-six-changes",
    "pr-3471-rewrite-stale-switch-and": "child-repos-decision-claude-md-gap",
    "pr-3702-a-stale-live-file-is": "live-rebuild-named-limits",
    "q26-b-close-pr-2869-ledger-round": "pr-ledger-round-ages",
    "q26-c-rebuild-pr-2851-from-main": "base-hash-on-base pass-claim-cites-verdict pre-existing-needs-main-run",
    "r-rul-record-five-owner-rulings": _ROLE_ROWS + " pr-3575-deadline-ask-census",
    "ready-mark-hook": "ready-mcp-mark-guard",
    "ready-mcp-mark-guard-misses-the": "ready-mcp-mark-guard",
    "ready-mcp-mark-guard-refuses-gh": "ready-mcp-mark-guard",
    "roadmap-writer-refuses-triage": "roadmap-one-writer",
    "session-start-card-is-back-owner": "start-session-not-pretooluse",
    "spend-log-on-demand-report-for-n": "spend-line-format spend-log-per-batch",
    "stale-idle-drafts-nobody-revives": _ROLE_ROWS + " pr-3581-lane-ack-question-revive pr-3582-task-options-departs",
    "start-session-decision-narrow": "start-session-not-pretooluse",
    "step-writes-that-need-the-triage": "check-glossary-installed-root",
}
# APART: the row only mentions the step, or shares a PR number for other work.
APART = {
    "a-debts-retire-check-that-is-a-w": "debt-close-runs-retire",
    "b14-5-archive-the-branches-of": "spend-log-per-batch",
    "b9-3-order-against-pr-3270-page": "page-data-one-store waiting-copy-age-read",
    "e7-queued-guards-a-read-only": "answered-needs-source",
    "k1-archive-branch-lease-remedy": "brief-from-step",
    "local-hats-work-only-partly": "local-triage-tier-proof",
    "override-window-warns-unrelated": "spawn-searches-existing-builds",
    "stale-allow-batch-label": "batch-label-setter",
}
CLOSED = ("done", "done-obsolete", "dropped", "folded")  # an open row never matches a step in one of these
STILL_OWED = re.compile(r"\bleft:|\bdrop once\b", re.I)  # a "merged ..." state that still names work
NEXT = {"queued": "todo", "no item on the sheet": "todo", "held": "blocked", "in build": "doing"}
# Read in order; the first match wins. A state that matches none is skipped, never guessed.
STATE_RULES = (
    ("blocked", r"waiting on|^waits\b|^held\b|^needs you|^needs owner|^his own edit|\bdrop once\b|his words still land|\bwaits on owner"),
    ("doing", r"\bin build\b|^auditing|^measuring|^planning|^ready, CI running|^draft; round\b|^plan re-check running"),
    ("todo", r"^(?:queued|open\b|unfed|fed\b|gripe|proof missing|needs plan|needs brainstorm|part merged|measured|ruled|plan first|(?:slice|first PR|Route)\b.*\bmerged\b)"),
)
# A lower-case, hyphenated id this long is a slug already. A shorter id (K27, R-brake) takes words from its row.
SLUG_ID = re.compile(r"(?=.{12})(?:(?:gripe|note):)?[a-z0-9]+(?:-[a-z0-9]+)+")

Row = collections.namedtuple("Row", "line bucket row_id slug text step suffixed", defaults=(False,))


def status_of(state):
    """-> a step status, "finished", or None for a state no rule reads."""
    if FINISHED.match(state) and not STILL_OWED.search(state):
        return "finished"
    found = re.match(r"(?:draft|ready); next: (.+)", state)
    if found:
        return NEXT.get(found.group(1))
    return next((status for status, rule in STATE_RULES if re.search(rule, state, re.I)), None)


def cap_slug(text, cap=SLUG_CAP):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(slug) <= cap:
        return slug
    cut = slug[:cap + 1]
    return (cut.rsplit("-", 1)[0] if "-" in cut else slug[:cap]).strip("-")


def free_slug(slug, taken):
    number, found = 2, slug
    while found in taken:
        tail = "-%d" % number
        found, number = cap_slug(slug, SLUG_CAP - len(tail)) + tail, number + 1
    return found


def row_names(head, item_id):
    """-> (row id as the sheet writes it, or None; slug; the row's text) of an item line's head."""
    body = head[2:].strip()
    after_id = body.split(None, 1)[1] if len(body.split(None, 1)) > 1 else body
    if item_id.startswith("step:"):
        return item_id, item_id[len("step:"):], after_id
    pull = re.match(r"PR (\d+)\b", body)
    if pull:
        return "PR " + pull.group(1), cap_slug(body), body
    if SLUG_ID.fullmatch(item_id):
        return item_id, cap_slug(item_id), after_id
    # A plain first word (Page, the, Gripe) is no id.
    return (item_id if re.search(r"[0-9_:\-]", item_id) else None), cap_slug(body), body


def title_of(text, slug):
    title = re.split(r"; |\. | \[gate", text, maxsplit=1)[0].strip()
    if len(title) > TITLE_CAP:
        title = title[:TITLE_CAP].rsplit(" ", 1)[0]
    return title.rstrip(" :,;.") or slug


def step_of(row_id, slug, status, parts, text, also, line, commit, blocked_by, stamp):
    words = (text + also).split()
    why = " ".join(words[:build.NOTE_WORDS])
    note = "Ported once from the open-work sheet. Lane: %s. State: %s. %s." % (parts[1], parts[2], parts[3])
    if len(words) > build.NOTE_WORDS:
        why += " [cut]"
        note += " The why is cut at %d words; the full row is at the source line." % build.NOTE_WORDS
    note = " ".join(note.split()[:build.NOTE_WORDS])
    source = "open-work sheet %s at commit %s, line %d, %s" % (
        check_ledger.OPEN, commit[:10], line, "row id " + row_id if row_id else "a row with no id")
    return {"id": slug, "title": title_of(text, slug), "status": status, "phase": PHASE, "blockedBy": blocked_by,
            "repo": shared_names.SETTINGS_REPO, "updatedAt": stamp, "why": why, "note": note, "source": source}


def no_home_paths(text):
    return DASHED_HOME.sub("-Users-NAME", HOME_PATH.sub("~", text))


def pull_title(number):
    """The pull request's title from GitHub (one REST read), or None when it cannot be read."""
    try:
        done = _nowindow.run(["gh", "api", "repos/%s/pulls/%d" % (shared_names.SETTINGS_REPO, number), "--jq", ".title"],
                             capture_output=True, text=True, encoding="utf-8", timeout=PULL_TITLE_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return None
    return " ".join(done.stdout.split()) or None if done.returncode == 0 else None


def fill_titles(lines, read=pull_title):
    """-> (lines, {line number filled}, [PR numbers unread]): a row the sheet left untitled takes its PR's title."""
    out, filled, unread = list(lines), set(), []
    for number, line in enumerate(lines, 1):
        about = SUBJECT_PR.match(line)
        if about and NO_TITLE in line:
            title = read(int(about.group(1)))
            if title:
                # `|` splits the row's tail, so a title may not carry one into the head.
                out[number - 1] = line.replace(NO_TITLE, title.replace("|", "/"), 1)
                filled.add(number)
            else:
                unread.append(int(about.group(1)))
    return out, filled, unread


def is_live(step):
    return step.get("status") not in CLOSED


def judged_step(slug, steps, why):
    """The step a table names, which must be there and live: writing the row as new instead would file it twice."""
    if slug not in steps or not is_live(steps[slug]):
        raise SystemExit("%s names step %s, and there is no such live step" % (why, slug))
    return slug


def named_step(head, steps):
    return next((slug for slug in NAMED_STEP.findall(head) if slug in steps and is_live(steps[slug])), None)


def plain_title(text):
    """A title or row body as it is compared: lower case, words only, with no leading `PR <n>`."""
    return re.sub(r"^pr ?\d+ ", "", re.sub(r"[^a-z0-9]+", " ", text.lower()).strip())


def repeated_step(pull, body, steps):
    """-> the slug of the existing step a PR row repeats, else None: the same title, or the same PR with a title that
    one side cuts short (the sheet cuts titles)."""
    mine = plain_title(body)
    titles = {slug: plain_title(str(step.get("title", "")))
              for slug, step in sorted(steps.items()) if is_live(step)}
    same = [slug for slug, theirs in titles.items() if theirs == mine]
    if not same:
        same = [slug for slug, theirs in titles.items()
                if (pull_number(steps[slug].get("pr")) == pull or slug.startswith("pr-%d-" % pull))
                and ((theirs + " ").startswith(mine + " ") or (mine + " ").startswith(theirs + " "))]
    return same[0] if same and mine else None


def pr_groups(lines, parsed, steps):
    """-> ({line: the line that stands for its PR}, {that line: the existing step it repeats}) over the open rows that
    are about one PR. The `step:` row stands for the PR, since others cite its slug; else the first row does."""
    groups = collections.defaultdict(list)
    for number, line in enumerate(lines, 1):
        about = SUBJECT_PR.match(line)
        if about and parsed[number]:
            parts = line.rstrip().rsplit(" | ", 3)
            if status_of(parts[2]) not in (None, "finished"):
                groups[int(about.group(1))].append((number, parsed[number][0], parts[0]))
    stands, repeats = {}, {}
    for pull, found in groups.items():
        judged = SAME_WORK.get(pull) and judged_step(SAME_WORK[pull], steps, "SAME_WORK for PR %d" % pull)
        first = next((row for row in found if row[1].startswith("step:")), found[0])
        stands.update({row[0]: first[0] for row in found})
        twins = [judged] + [item_id[len("step:"):] for _, item_id, _ in found if item_id[len("step:"):] in steps
                 and item_id.startswith("step:")]
        twins += [named_step(head, steps) for _, _, head in found]
        twins += [repeated_step(pull, row_names(head, item_id)[2], steps) for _, item_id, head in found]
        twin = next((slug for slug in twins if slug), None)
        if twin:
            repeats[first[0]] = twin
    return stands, repeats


def pull_number(value):
    return int(value) if str(value).isdigit() else None


def sheet_lines(data):
    lines = check_ledger.text_lines(check_ledger.clean_bytes(data))
    return lines[:-1] if lines and lines[-1] == "" else lines


def shape(line):
    """The bucket of a line that is no bullet, else None."""
    if not line.strip():
        return "blank"
    if check_ledger.HEADING.match(line):
        return "heading"
    return None if line.startswith("- ") else "other-text"


def port_open(lines, steps, commit, stamp):
    """-> [Row], one per line of the open sheet."""
    lines = [no_home_paths(line) for line in lines]
    parsed = {n: check_ledger.parse_item(line) for n, line in enumerate(lines, 1)}
    # The step: slugs are the sheet's own cites, so a derived slug gives way to them.
    named = {item[0][len("step:"):] for item in parsed.values() if item and item[0].startswith("step:")}
    stands, repeats = pr_groups(lines, parsed, steps)
    also = collections.defaultdict(str)
    for number, first in stands.items():
        if number != first:
            body = row_names(lines[number - 1].rstrip().rsplit(" | ", 3)[0], parsed[number][0])[2]
            also[first] += " Also on the sheet, line %d: %s" % (number, body)
    rows, taken, used = [], set(), set()
    for number, line in enumerate(lines, 1):
        item = parsed[number]
        bucket = shape(line) or (None if item else "unparsed")
        if bucket:
            rows.append(Row(number, bucket, None, None, line, None))
            continue
        parts = line.rstrip().rsplit(" | ", 3)
        row_id, slug, text = row_names(parts[0], item[0])
        state = parts[2]
        status = status_of(state)
        own = item[0].startswith("step:")
        step, suffixed = None, False
        if status == "finished":
            bucket = "finished"
        elif own and slug in steps:
            bucket = "match:%s" % steps[slug].get("status")
        elif status is None:
            bucket = "unknown-state"
        elif stands.get(number, number) != number:
            bucket, slug = "second-row-of-pr", repeats.get(stands[number], slug)
        elif number in repeats:
            slug = repeats[number]
            bucket = "match:%s" % steps[slug].get("status")
        elif named_step(parts[0], steps):
            slug = named_step(parts[0], steps)
            bucket = "match:%s" % steps[slug].get("status")
        elif slug in SAME_ROW:
            used.add(slug)
            slug = judged_step(SAME_ROW[slug], steps, "SAME_ROW for line %d" % number)
            bucket = "match:%s" % steps[slug].get("status")
        elif own and slug in taken:
            bucket = "duplicate"
        elif not own and slug in steps:
            bucket = "collision"
        else:
            if not own:
                derived, slug = slug, free_slug(slug, taken | named)
                suffixed = slug != derived
            taken.add(slug)
            if status == "doing":
                status = "todo"  # a step names no lane here, and a doing step with no live lane reads stalled
            after = re.findall(r"\b(?:after|behind) step:([a-z0-9][a-z0-9\-]*)", state)
            step = step_of(row_id, slug, status, parts, text, also[number], number, commit, after, stamp)
            bucket = "new:%s" % status
        rows.append(Row(number, bucket, row_id, slug, line, step, suffixed))
    unused = sorted(set(SAME_ROW) - used)
    if unused:
        raise SystemExit("SAME_ROW keys no row has: %s" % ", ".join(unused))
    finish_steps(rows, steps)
    return rows


def finish_steps(rows, steps):
    """What a new step can say only once every row has its slug: its related steps, and its blockers."""
    written = {row.slug for row in rows if row.step}
    for step in (row.step for row in rows if row.step):
        related = PARTLY.get(step["id"], "").split()
        if related:
            step["note"] += " Related step, only partly the same work: %s." % ", ".join(
                "%s (%s)" % (name, steps[name].get("status") if name in steps else "no step file") for name in related)
        gone = [name for name in step["blockedBy"] if name not in steps and name not in written]
        if gone:
            step["blockedBy"] = [name for name in step["blockedBy"] if name not in gone]
            step["note"] += " It waits on %s, which has no step file." % ", ".join(gone)


def port_done(lines, steps):
    """-> [Row], one per line of the done sheet. A row is cited by a done step it names, else by a done step of this repo
    whose `pr` it names, else dropped."""
    by_pull = collections.defaultdict(list)
    for slug, step in sorted(steps.items()):
        repo = step.get("repo")
        if step.get("status") == "done" and (repo is None or str(repo).endswith("claude-settings")):
            by_pull[pull_number(step.get("pr"))].append(slug)
    by_pull.pop(None, None)
    rows = []
    for number, line in enumerate(lines, 1):
        bucket, slug = shape(line), None
        if not bucket:
            lead = re.match(r"- (?:step:)?([A-Za-z0-9][A-Za-z0-9._\-]*)", line)
            names = re.findall(r"\bstep:([a-z0-9][a-z0-9\-]*)", line)
            names += [lead.group(1).rstrip(".:,;")] if lead else []
            names = [name for name in names if name in steps]
            done = [name for name in names if steps[name].get("status") == "done"]
            pulls = [found for n in check_ledger.CITE_PR.findall(line) for found in by_pull.get(int(n), [])]
            if done:
                bucket, slug = "done-cited-slug", done[0]
            elif pulls:
                bucket, slug = "done-cited-pr", pulls[0]
            elif names:
                bucket, slug = "done-dropped-step-not-done", names[0]
            else:
                bucket = "done-dropped"
        else:
            bucket = "done-" + bucket
        rows.append(Row(number, bucket, None, slug, line, None))
    return rows


def port_gripes(lines):
    """-> [Row], one per line of the owner-decisions sheet. An entry whose heading says SETTLED or ANSWERED, with no
    `nothing built`, is settled. Any other entry is unsure. No row makes a step."""
    rows, entry = [], None
    for number, line in enumerate(lines, 1):
        head = GRIPE_ENTRY.match(line)
        if head:
            status = head.group(1)
            entry = "settled" if re.match(r"SETTLED|ANSWERED", status) and "nothing built" not in status else "unsure"
        elif re.match(r"#{1,2} ", line):
            entry = None
        if not line.strip():
            bucket = "gripes-blank"
        elif entry:
            bucket = "gripes-%s%s" % (entry, "" if head else "-body")
        else:
            bucket = "gripes-log"
        rows.append(Row(number, bucket, None, None, line, None))
    return rows


def unplanned_gripes(rows):
    """The new steps whose row sits under an `Unplanned gripes:` heading of the open sheet."""
    found, inside = [], False
    for row in rows:
        if row.bucket == "heading":
            inside = "Unplanned gripes" in row.text
        elif inside and row.step:
            found.append(row)
    return found


def pulls_named(text, field):
    """The PR numbers a row names: its PR field, and each number written after `PR` or in a list that follows it."""
    found = {int(n) for n in re.findall(r"\d{3,4}", field)}
    for match in re.finditer(r"\bPRs?[ -]#?(\d{3,4})((?:(?:, | and |, and |/| to )(?:PR )?#?\d{3,4})*)", text):
        found.add(int(match.group(1)))
        found.update(int(n) for n in re.findall(r"\d{3,4}", match.group(2)))
    return found


def ties(rows, steps):
    """-> {new row's line: the existing steps it names, or shares a PR with}. A step holds a PR by its `pr` field, its
    slug or its title, and a matched row's PR field gives its step that PR."""
    by_pull = collections.defaultdict(set)
    for slug, step in steps.items():
        repo = step.get("repo")
        if repo is None or str(repo).endswith("claude-settings"):
            numbers = re.findall(r"^pr-(\d+)-", slug) + re.findall(r"(?:PR ?#?|#)(\d{3,4})\b", str(step.get("title", "")))
            for number in [pull_number(step.get("pr"))] + [int(n) for n in numbers]:
                by_pull[number].add(slug)
    by_pull.pop(None, None)
    for row in rows:
        if row.bucket.startswith("match:"):
            for number in re.findall(r"\d{3,4}", row.text.rstrip().rsplit(" | ", 1)[1]):
                by_pull[int(number)].add(row.slug)
    found = {}
    for row in rows:
        if row.step:
            low = row.text.lower()
            named = set(re.findall(r"(?<![a-z0-9_\-])([a-z0-9]+(?:-[a-z0-9]+)+)(?![a-z0-9_\-])", low))
            named |= {name.rstrip("-") for name in re.findall(r"\bsteps?[ :]+`?([a-z0-9][a-z0-9\-]*)", low)}
            for number in pulls_named(row.text, row.text.rstrip().rsplit(" | ", 1)[1]):
                named |= by_pull.get(number, set())
            named = {name for name in named if name in steps and name != row.slug}
            if named:
                found[row.line] = named
    return found


def unjudged(rows, steps):
    """The new rows tied to a step that neither PARTLY nor APART has judged: read them before any write."""
    tied = ties(rows, steps)
    return [row for row in rows if tied.get(row.line, set())
            - set(PARTLY.get(row.slug, "").split()) - set(APART.get(row.slug, "").split())]


def notes(rows, steps):
    """Overlapping lists a reader should check; they are not buckets."""
    new = [row for row in rows if row.step]
    pulls = {pull_number(step.get("pr")) for step in steps.values()}
    return {
        "unplanned-gripe": unplanned_gripes(rows),
        "partly": [row for row in new if row.slug in PARTLY],
        "unjudged": unjudged(rows, steps),
        "names-missing-step": [row for row in rows if row.bucket != "heading"
                               and any(name not in steps for name in NAMED_STEP.findall(row.text))],
        "long-slug": [row for row in new if len(row.slug) > SLUG_CAP],
        "suffixed": [row for row in new if row.suffixed],
        "why-cut": [row for row in new if row.step["why"].endswith(" [cut]")],
        "pr-row": [row for row in new if (row.row_id or "").startswith("PR ")],
        "pr-row-step-has-pr": [row for row in new if (row.row_id or "").startswith("PR ") and int(row.row_id[3:]) in pulls],
        "text-names-a-step": [row for row in new
                              if any(name in steps for name in re.findall(r"\bstep[: ]([a-z0-9][a-z0-9\-]*-[a-z0-9\-]+)", row.text))],
    }


def git_text(repo, *args):
    done = _nowindow.run(["git", "-C", repo, *args], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit("git %s failed: %s" % (" ".join(args), done.stderr.strip()))
    return done.stdout.strip()


def read_inputs(repo, sheets_ref, steps_ref):
    """-> (sheets commit, steps commit, [open, done, owner-decisions lines], {slug: step}) from one `git cat-file --batch`."""
    commits = [git_text(repo, "rev-parse", "--verify", ref + "^{commit}") for ref in (sheets_ref, steps_ref)]
    batch = check_ledger.Batch(repo)
    try:
        sheets = []
        for path in (check_ledger.OPEN, check_ledger.DONE, check_ledger.GRIPES):
            got = batch.get("%s:%s" % (commits[0], path))
            if got is None:
                raise SystemExit("no %s at %s" % (path, sheets_ref))
            sheets.append(sheet_lines(got[1]))
        steps = {}
        for name, sha in check_ledger.tree_files(batch, "%s:%s" % (commits[1], STEPS)).items():
            if name.endswith(".json") and "/" not in name:
                steps[name[:-len(".json")]] = json.loads(batch.get(sha)[1].decode("utf-8-sig"))
    finally:
        batch.close()
    return commits[0], commits[1], sheets, steps


def tally(counts, prefix):
    found = {key[len(prefix):]: count for key, count in counts.items() if key.startswith(prefix)}
    detail = ", ".join("%s %d" % pair for pair in sorted(found.items()))
    return "%d (%s)" % (sum(found.values()), detail) if found else "0"


def report(sheets_ref, steps_ref, commit, steps_commit, rows, done_rows, gripe_rows, steps):
    counts, done = (collections.Counter(row.bucket for row in group) for group in (rows, done_rows))
    gripes = collections.Counter(row.bucket for row in gripe_rows)
    not_rows = counts["blank"] + counts["heading"] + counts["other-text"]
    done_not_rows = done["done-blank"] + done["done-heading"] + done["done-other-text"]
    out = [
        "ledger commit read: %s (%s)" % (commit[:10], sheets_ref),
        "existing steps: %d at %s (%s)" % (len(steps), steps_commit[:10], steps_ref),
        "",
        "open sheet %s: %d lines" % (check_ledger.OPEN, len(rows)),
        "  not rows: blank %d, heading %d, other text %d" % (counts["blank"], counts["heading"], counts["other-text"]),
        "  item rows (parse_item reads them): %d" % (len(rows) - not_rows - counts["unparsed"]),
        "  rows matching an existing step: %s" % tally(counts, "match:"),
        "  new steps: %s" % tally(counts, "new:"),
        "  second row of a PR (one step or match stands for the PR): %d" % counts["second-row-of-pr"],
        "  skipped, unparsed (parse_item refuses the row): %d" % counts["unparsed"],
        "  skipped, finished (the state says so): %d" % counts["finished"],
        "  skipped, collision (derived slug is an existing step): %d" % counts["collision"],
        "  skipped, unknown-state (no status rule reads it): %d" % counts["unknown-state"],
        "  skipped, duplicate (a second row of one step: id): %d" % counts["duplicate"],
        "",
        "done sheet %s: %d lines" % (check_ledger.DONE, len(done_rows)),
        "  not rows: blank %d, heading %d, other text %d" % (done["done-blank"], done["done-heading"], done["done-other-text"]),
        "  rows: %d" % (len(done_rows) - done_not_rows),
        "  done-cited-slug (names a done step): %d" % done["done-cited-slug"],
        "  done-cited-pr (a done step carries its PR): %d" % done["done-cited-pr"],
        "  done-dropped-step-not-done (names a step that is not done): %d" % done["done-dropped-step-not-done"],
        "  done-dropped (no step): %d" % done["done-dropped"],
        "",
        "owner-decisions sheet %s: %d lines, new steps: 0 (a log of the owner's words, not a sheet of open gripes)"
        % (check_ledger.GRIPES, len(gripe_rows)),
        "  gripe entries settled: %d (%d more lines)" % (gripes["gripes-settled"], gripes["gripes-settled-body"]),
        "  gripe entries unsure, counted only: %d (%d more lines)" % (gripes["gripes-unsure"], gripes["gripes-unsure-body"]),
        "  log lines outside a gripe entry: %d, blank %d" % (gripes["gripes-log"], gripes["gripes-blank"]),
        "",
        "to check (these overlap the buckets above): %s"
        % ", ".join("%s %d" % (name, len(found)) for name, found in notes(rows, steps).items()),
    ]
    return "\n".join(out)


def listing(wanted, rows, done_rows, gripe_rows, steps):
    """The lines of --list: a bucket, a group (`new`, `match`) or a note name."""
    found = notes(rows, steps).get(wanted)
    if found is None:
        found = [row for row in rows + done_rows + gripe_rows if row.bucket == wanted or row.bucket.startswith(wanted + ":")]
    prefix = next((name for name in ("done", "gripes") if wanted.startswith(name + "-")), "open")
    return ["%s:%d %s %s | %s" % (prefix, row.line, row.bucket, row.slug or "-", row.text[:160]) for row in found]


def write(checkout, rows):
    """-> (written, [slug left alone because its file is there])."""
    folder = os.path.join(checkout, *STEPS.split("/"))
    if not os.path.isdir(folder):
        raise SystemExit("no %s folder in %s: not a record-branch checkout" % (STEPS, checkout))
    written, kept = 0, []
    for row in rows:
        if not row.step:
            continue
        try:
            with open(os.path.join(folder, row.slug + ".json"), "x", encoding="utf-8", newline="\n") as handle:
                json.dump(row.step, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            written += 1
        except FileExistsError:
            kept.append(row.slug)
    return written, kept


def main(argv):
    ap = argparse.ArgumentParser(description="Port the open-work sheet into roadmap steps, once. Dry run by default.")
    ap.add_argument("--repo", default=ROOT, help="the checkout the refs are read from")
    ap.add_argument("--sheets-ref", default="origin/ledger/sim-manager")
    ap.add_argument("--steps-ref", default="origin/" + layout.record_branch(ROOT))
    ap.add_argument("--list", metavar="BUCKET", help="print the rows of one bucket or note instead of the counts")
    ap.add_argument("--write", metavar="CHECKOUT", help="write the new step files into this record-branch checkout")
    args = ap.parse_args(argv)
    commit, steps_commit, (open_lines, done_lines, gripe_lines), steps = read_inputs(args.repo, args.sheets_ref, args.steps_ref)
    stamp = local_time.central_iso(local_time.clock())
    open_lines, filled, unread = fill_titles(open_lines)
    rows = port_open(open_lines, steps, commit, stamp)
    for row in rows:
        if row.step and row.line in filled:
            row.step["note"] += " The PR title is read from GitHub."
    done_rows = port_done(done_lines, steps)
    gripe_rows = port_gripes(gripe_lines)
    unknown = {row.step["status"] for row in rows if row.step} - set(build.KNOWN_STATUS)
    if unknown:
        raise SystemExit("a status the roadmap build does not know: %s" % ", ".join(sorted(unknown)))
    if args.list:
        print("\n".join(listing(args.list, rows, done_rows, gripe_rows, steps)))
    else:
        print(report(args.sheets_ref, args.steps_ref, commit, steps_commit, rows, done_rows, gripe_rows, steps))
        print("PR titles the sheet lacked: read from GitHub %d, unread %d %s"
              % (len(filled), len(unread), " ".join(map(str, unread))))
    if args.write:
        written, kept = write(args.write, rows)
        print("written: %d step files; left alone, file already there: %d %s" % (written, len(kept), " ".join(kept)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
