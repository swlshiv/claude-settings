#!/usr/bin/env python3
"""At Stop, after a turn that landed (git commit, push, merge, revert or cherry-pick, gh pr merge or create, or a GitHub MCP write tool), blocks once unless the reply ends with the report: the bold labels Done, Deviations, Input Needed, Next, in order. Fails open on any error.

Reads the hook JSON on stdin. Always exits 0. Fails open on bad input, a missing
transcript, or a parse error.

Stop: when this turn ran `git commit`, `git push`, `git merge`, `git revert` or `git cherry-pick`
(not with --abort, --quit, -n, --no-commit, -h or --help; --skip and --continue commit), `gh pr merge`,
`gh pr create` or `gh pr update-branch` (not with --help or -h, nor `--disable-auto` on merge or `--web` on create),
or a landing GitHub MCP tool (LANDING_TOOLS, which includes delete_file, update_pull_request_branch
and enable_pr_auto_merge) after the last human message (a call a hook or a permission refused lands nothing, and
neither does `git merge --ff-only origin/main` or origin/master; a landing that an accepted report of the turn already
followed owes no second one; `records_since_report` says which report is accepted), refuse once unless the reply ends with one blockquote holding
the bold labels Done, Deviations, Input Needed, Next, in that order (CLAUDE.md, "Reports, in
order"; the blockquote and no-fence rule lives in the `shiv-stylisms` output style). Prose may sit above the report on any turn. Nothing may follow the report.
When stop_hook_active is set, the reply is already a rewrite, so the guard stays quiet, with two
exceptions. The first: a refusal for notification markup leaves its own empty marker
(local_time.notification_marker_path), and the next stop_hook_active Stop checks the rewrite once for that markup
alone. The second: a refusal for the missing report or a wrong model name leaves a marker file
(local_time.report_marker_path, holding the index of the turn's human record, and for a wrong name the word
"names"). The next stop_hook_active Stop consumes it and checks the rewrite once for model names (a "names"
marker: the wrong name alone), the `Unstarted:` line, an unsourced "answered" line, an unsourced recovered
item, the notification markup and the plain-form faults (a bare id, a UTC time, a contradiction with no question). A failure is refused with a correction.
Cost: one small file per missing-report or wrong-name refusal, written at that refusal, deleted at the next Stop with
stop_hook_active; no process, timer or log. A correction's refusal leaves no marker, so no loop follows.

On landed turns whose report has the right shape, it also blocks a Deviations item that admits a mistake
the writer made ("I broke ...", a first-person clause with a fault word and no negator before it) and names no
guard: `step:<slug>`, the word debt, or a guard, check or hook word with a PR or commit ref
(`building-mistake-names-its-guard`). Quoted text, fences and URLs never count as an admission.

Every refusal reaches the owner in chat (decision `guard-remedy-not-to-owner`). So each opens with one
owner line from owner_line(): the check, what is wrong, and a cite of that decision. The steps to fix it live in
that record, never in the reason.

Each refusing Stop appends one guard.log `block` line per check (log_blocks). The cost lines of the single checks
below leave that line out.

On the same landed turns it also blocks (one block, all reasons joined) when a Done item lacks
BUILT, RECORDED, or OTHER or a PR or commit ref (`reports-done-format`), or when the reply holds
an id with no short gloss (a record id, `#N` or a session ref; `speak-cite-id-plus-gloss`), or when a clock time says UTC or GMT
(`style-time-central-24h`), or when Deviations says "Contradiction:" or "picks neither" and Input Needed asks no question
(`output-bring-decisions-as-question`), or when a builder, reviewer,
test-author or record-writer spawned since the last human message goes unnamed in Done, or a
named "role model" pair matches no spawn of that role (`reports-done-names-models`), or when
a turn that spawned a builder reports with no `Unstarted:` line, or any landed turn's `Unstarted:` line parks an item
behind another lane's merge with no checkable reason (`reports-name-unstarted-items`).
A reply with the report shape is also blocked when its `Unstarted:` line waits on the owner with no ask shown, in every
turn that reports, landed or not (owner, 14:43 CST Dec 12, 2026; decision guard-remedy-not-to-owner, Owner check).
When the report is there, no refusal holds correction text; the step lives in decision guard-remedy-not-to-owner.

On any turn whose reply holds an Input Needed item that asks the owner a question (a pick with
options, or a sentence ending in "?" outside quotes and backticks), it also blocks unless the turn
holds a qualifying act (`questions-reach-page`: every question goes to the page writer in the same
turn it is asked, no clock). The turn is every record after the last
incoming message, a peer's included; the ack of a send this turn made to the writer or the parent
starts no turn. Owner-facing session: a send to
the page writer (the `writer` in the newest meta/page read, else the send id of the repo's live lease/triage row, else its extras
key `page-writer`), or an ArtifactData set, update or batch under
collection items to this repo's page; the question box (main session) counts only in a repo with no page. A session whose own
get_session record names a parent also passes by a send to @parent or the parent id; @parent counts only then. A lane is a session whose checkout at the hook's cwd is on a
lane/ branch (no session tag is read). For a session with a parent, the branch
matters only when no send to the parent counted. A lane with a parent that does not hold lease/triage (the page writer) passes by a
send to the writer a meta/page read names, with no chat-form check, and is else told to send to its parent; an items write and the box
do not pass it. Every other session is judged on the page writer path. A promise or a page link passes nothing. A
repo with no waiting page gets a systemMessage and no block, unless the session is a lane with a parent
that does not hold lease/triage. This check
does not wait for a git write: the reply's labels are what it reads. Cost: no file written. Reads: the
transcript this hook already holds. Only on a turn that asks with no send to the writer: the
own-record import (hooks/own_session.py) and one more transcript read, in a session with a remote id, and, for a session with a parent whose send did not count,
the guard_merge import and one git start for the branch, shared with the review check, and
on a lane branch one more for the lease read. A lane with a parent
that does not hold lease/triage reads no layout; any other turn with no counted send, when the transcript has no meta/page read, reads the lease/triage row first
(one local `git for-each-ref` start), then the extras file for the writer key when no row has a send id, then for the page;
a send to the lease or key writer returns before the page read (`decisions-reach-a-clickable-pick`).
A reply that holds Input Needed or a prose line ending in `?` also gets the past-ruling check (one Sonnet call, rule
`past-ruling`, or the Unvetted remedy) and the option-key check (rule `question-keys`), both from hooks/question_form.py.
The same pick must carry a valid "Departs from:" line in that Input Needed item (`question-departs`, judged by
hooks/question_form.py departs_hit, on landed and unlanded turns alike). Cost: one regex read of that item and one module import, no file.
A pick in an Input Needed item, blockquoted or plain, also carries the Goal, Problem and Based on lines (`question-form`, `owner-judge`: form_problem, question_form.reply_form_hit). A `Based on (read)` or
`(measured)` line must name a source (a path, URL, backticked command or run id) that the transcript shows this session read since its last
compaction (`question-form`: based_source_problem, question_form.based_source_hit, swlshiv_precompaction.read_call_texts, the reader the handoff's
Checked stamp uses). Both run on landed and unlanded turns. A transcript that cannot be read reads unknown and does not refuse a named source.
Cost: one regex read of the item; a scan of the records already held only when such a line exists; no file, process or model call.
On landed turns it also refuses a reply sentence that says a decision was rewritten (rewritten, rewrote,
rewrites, rewrite of) for a ruling when that decision's record was last committed before the ruling, on
every local branch, every remote branch and HEAD (`rewrite-cite-predates-ruling`, named incident F119:
a report said a decision was rewritten for a ruling that its record's last commit predates). A cited id is a word next to the rewrite word that names a file in the
decisions folder; no "decision" word is needed, and an id after under, by, per, following or see is not
checked. A queued sentence (pending, queued), or a rewrite word just after a negation or a modal (not,
no, never, will, should, must, can, may, could, needs and the like), claims no rewrite. The ruling time is
the stamp next to the word "ruling" ("the <stamp> ruling", "ruling at <stamp>", "ruling of <stamp>"):
`YYYY-MM-DD HH:MM <zone>`, or `HH:MM <zone>` on the turn's Central date, the day before when that is
later than the turn. With no such stamp the sentence passes. "In place" alone does not trigger. An id
with no record file or a failed git read passes. Cost: one regex read of the reply, and only on a reply
that matches it, one `git log -1` process per distinct cited id with a record file in the reply, at most
REWRITE_CAP; no file written, no timer, no log.

The notification-markup check (rule `no-self-written-notification`): on every Stop that is not a stop_hook_active
rewrite, landed or not, with or without a human record, it refuses each line of the last reply that holds notification
markup as an opening tag (NOTIFICATION_TAGS: `<task-notification`, `<cross-session-message`, `<agent-message`, `<teammate-message`, `<side-sessions-event`, `<ci-monitor-event`, `<webhook-payload`,
`<system-reminder`, `<local-command-caveat`, `<child-session-event`, `<wake` with `reason=`, `<event` with `source=`; any
case, mid-line or in a blockquote), outside fences and inline code spans, read as CommonMark: a fence closes at a bare run
of its own character at least as long as its opener, and a backslash before a backtick makes it plain text. An unclosed
fence runs to the end of the reply. One refusal per turn lists the lines and joins any other reason. It does not read a
Stop when the hook is no Stop, its JSON is bad, the transcript is missing or unreadable, or stop_hook_active is set with
no marker. A rewrite after a missing-report refusal is checked too. A refusal of this check leaves a marker
(local_time.notification_marker_path, an empty file): the next stop_hook_active Stop consumes it and checks the rewrite
once for the markup only, and the Stop after that is quiet. An error inside the check adds a systemMessage
"Notification-markup guard: UNKNOWN, the check did not run". Risk kind and incident: decision no-self-written-notification.
Cost: one read of the last reply at Stop, no process, no log; one empty file per refusal of this check, written at the
block and deleted at the next Stop.

The answered-source check (rule `answered-needs-source`): on any turn, landed or not, it refuses each line of the last reply
that holds the whole word "answered" (any case, outside fences and inline code spans, not hyphen-joined to another word)
unless the same line cites a source: a URL, `#<n>`, a commit hash, a repo path, `item <n>`, `page:<n>`, an `fb-` id, a
`session_` id or `HH:MM`. A negator in the same clause before the word exempts it, as do `[question] -> answered`, the
guard's own name "Answered guard", an adjective in a condition, a modal followed by a condition word, "a claim that" with
no third-person owner after it, and the writer's own act on an object that names no person. One
refusal per turn lists the lines and joins any other reason. A rewrite after a missing-report refusal is checked too. Risk
kind and incident: decision answered-needs-source. Cost: regex over the reply, no file, no process.

The test-churn check (rule `outcomes-tests-are-statements`): on any turn, landed or not, it refuses a reply sentence that
keeps an outcome and gives test churn as the reason, and a pick line whose Gain says no test churn. Code, links, a negated
rule and the guard's own name are skipped. Cost: regex over the reply, no file, no process.

The page-path check: on any turn, landed or not, it refuses a reply that names an old Home Assistant page path, `/hassio/...`,
bare or inside a URL. App pages are `/<app slug>` now. `/api/hassio/...` is the supervisor API and passes. Fences, question
lines and inline code spans are skipped, as in the answered check. Cost: regex over the reply, no file, no process.

After a compaction, each report also holds a `Recovered:` line and a `Handoff gave:` line (each
may say `none`) in the report blockquote, until one lands (`compaction-carry`, decision
precompact-handoff, item 'Recovered line after compaction'). A label counts only where it starts an item: at line start (after
a bullet, and after a Done-item tag BUILT, RECORDED or OTHER that follows the bullet), after a report label, or after "; " or
". ". A compaction is the newest `compact_boundary` system record.
Each line is tracked alone: any main-session reply after it that holds the line satisfies that
demand; the current reply counts by its blockquote. A bare `Recovered:` takes the lines below it as
its items; with nothing below, it is missing. While the Recovered demand is pending, each item of
the current Recovered line (split on ";" outside parentheses) names a whole-word source: git, page
or digest. An item that starts with "none" or "nothing" needs no source. The demand holds on landed turns and unlanded turns
whose reply has the report shape, and in the rewrite after a missing-report block when the rewrite
has the report shape. Cost: a scan of the records main()
already loaded (the rewrite reads the transcript once, as before); no file, log or process.
On every Stop, landed or not, it also reads <config dir>/state/refusals/<session_id>.jsonl, which
hooks/refusal_note.py writes for each tool the auto-mode classifier refused. A pending tool the reply
does not name in its Input Needed section blocks. A built-in tool counts only in backticks; an MCP
tool counts by its full name. Each tool the reply names is cleared, on a
stop_hook_active rewrite too, which never blocks on a refusal (decision refusals-reach-the-owner).
Cost: one stat per Stop when the session had no refusal.

The triage hold (a roadmap build's `stalled step:` lines): a session that holds lease/triage
(hooks/guard_merge.py _own_role_proved) cannot end a turn while the newest roadmap build output in its
transcript (the result of a Bash run of build.py) has an entry line, `stalled step: <id> (...)` or
`stalled step: item <n> (...)`. An unknown line is no entry. The hold also covers a Stop after a refusal
(stop_hook_active), which it releases only when the report's Input Needed section names every entry's id and item
number. An owner `override` typed for the session lifts it, taken as guard_core's refuse() takes it, and the Stop
it lifts spends a one-act override. A build run through
verdict is read from the log file verdict printed (a missing log reads as no entries for that run). Cost: no
transcript read of its own on a plain Stop (it shares main's read). Only when a Bash run of build.py is in it: the
build module's import, and one log read for a verdict run. Only when an entry prints: the lease read and one
override read.

Route-row flags (hooks/route_match.py holds the rows, the surface and the match): a refused call that a "works" row
matches gets a `route_flag` in its refusals row (hooks/refusal_note.py), and a successful call of the turn that a
"refused" row matches gets one here. Each flag rides in the systemMessage of the line this Stop prints and never
changes its decision. The dedupe file <config dir>/state/route-flags/<session_id>.json holds the keys already
shown. Cost: one small file per session, written only when a flag shows, read at Stop; its one reader and writer is
_shown_flags, and a turn with no flag and no successful call reads no rows file. Cleanup: none. Nothing prunes
state/ per session (janitor/session_end_sweep.py runs the branch and worktree sweep only), and a file holds a few
short keys, so it stays as the refusals do.

Hand-off cite (rule output-never-hand-off-doable-step): a "Why yours:" line, in prose above the report or in the Input
Needed or Next item (plain, behind a list marker, or in bold), that gives a capability reason (can't, cannot, refuse,
refused, unable to, denied, forbidden, no access, lack access, don't have access, no permission to, not allowed,
not permitted, unavailable, 403, blocked, not available)
must cite `(route <id>)` for a route row whose outcome on this surface is refused or asks, a
tool in backticks that hooks/refusal_note.py recorded for this session, or `(measured <date>, <check and result>)`. A
line with a choice, login or safety-kept phrase needs no cite, and "blocked until" or "not available until" is a
dependency, not a capability. A "works" row, a dead id, an undated measurement and no cite block,
with an owner line that names no act. A rows file, a refusals file or an outcome that did not read is a systemMessage with
the word UNKNOWN, never a block, and never clears a "works" row or a dead id. Cost: a reply with no such line opens nothing new and imports nothing; one with it reads
the session's refusals file, and the rows file (hooks/route_match.py read_rows) when a line carries a route cite. It
runs on landed and unlanded turns and not on a stop_hook_active rewrite.

Cannot-claim check (rule output-never-hand-off-doable-step): a prose sentence of the reply that says this session cannot do a
table act (pr-open, pr-merge, push, pr-edit, github-reach), named by the verb the phrase governs, passes only when the
turn after the last human message holds a failed try of that act, or the sentence carries a hand-off cite (a route row
that says refused or asks, a dated `(measured ...)`, or a tool the classifier refused), and the sentence names its check
(a backtick span, an MCP tool name, a word such as returned or refused, an HTTP 4xx, a non-zero exit). A try is a call
whose result has an error flag or an exit code above zero (an HTTP 4xx or 5xx counts only in an error result, or in an
agent's relayed text); a later success of the same act, program, verb and target cancels it, and a --dry-run call is no
try. A local merge is no try of pr-merge. A notice is no try. An act outside the table is the probe check's (below). Not read: a
subject that is not the writer's own, a question, a Why yours line (the hand-off guard's), a line or sentence that starts
with Unvetted:, quoted or coded text, a conditional, a dependency (until, before) and a sentence that names a rule. One
block, then the rewrite runs unchecked. A check that cannot run prints an UNKNOWN note to stderr and allows.
Cost: a regex over the reply; on a claim, one pass over the transcript this hook already holds and one refusals file read;
on a claim with a slug in parentheses, one read of the rule files per run; no file written, no timer, no log.

Probe check (decision cant-claim-needs-probe, rule output-never-hand-off-doable-step): a prose sentence that says this session
cannot do an act outside the table (the cannot-claim check's phrases, which also hold "have no access", "no access to" and
"unable") passes only when the turn after the last incoming message holds a main-session tool call (a peer's ack of a send of
the turn starts no turn; only the parent, by the id in its own record, acks a send to @parent), or the sentence is in the past tense (could not) with no hand-off to the owner in it or in the next sentence, names its check (an
exit code, a status form such as HTTP 500 or 500 error, or a backtick span or tool name beside a result word; a span alone
names the object, and a bare word such as failed names none), says `unchecked` as a whole word or carries a route or measured
cite. A claim whose object is a fact, a choice or a size (_clause.judged_object: "can't see why", "can't fix this in one
line") is a judgement, not a claim. A table act
keeps the cannot-claim verdict, and the one block joins any other reason. Not read, for this form only: a blockquote with no
report label (an agent's report or a pasted refusal), a row that another writer's label opens ("Agent report:") and a Why yours line. One refusal line per sentence: a sentence that holds a table claim is listed under that reason alone. The remedy names no act. Cost: the cannot-claim
check's regex and the turn's records already in hand; no file, no process, no timer, no log.

One-line relay check (rule output-tracking-turn-one-line; incident: the owner, 16:38 CST Dec 6, "you're typing too much to me man"):
a turn whose first message is a relay frame (a peer note, or a frame of ONE_LINE_FRAMES, derived from the lists in
hooks/shared_names.py; also behind an app block, also queued while the session ran) is refused for a reply of more than one non-blank line, unless the turn landed something (then the report rules
above apply), the reply holds a word that reports something broken (RELAY_BROKEN_RE), or it asks the owner (an Input Needed
item or a prose line ending in `?`). A message the owner typed (origin.kind human) is never judged, and neither is any
message that is no relay frame. The turn is the one the cannot-claim check reads: a peer's ack of this turn's send starts none.
The check runs on an unlanded stop only, and in a pure lane too (a transcript whose input is peer messages alone). A message queued
while the session ran (a queued_command attachment) counts as a message: the owner's queued prompt makes the turn the owner's, a queued
notice or peer note starts a relay turn; only this check counts a queued message, the other turn readers do not. A frame that NOT_ONE_LINE_HEADS names is no relay frame, so such a turn is not judged;
"broken" is the word list RELAY_BROKEN_RE, not a reading of the reply. An AskUserQuestion box is no exemption: only the reply's own text counts (an Input Needed item or a line ending in `?`). A relay turn that landed nothing after an earlier landing since the owner's last message
is judged by the landing rules above, and owes no second report after an accepted one. The refusal offers the one-line form and names no act. Cost: a regex read of the
reply, plus the turn's records already in hand and one `_turn_acks` read; no file, process, timer or log.

Review-record check (incident: on Nov 7, 3 of 67 open PRs had a review record): in a lane (checkout on a lane/ branch, with or without a parent), a reply line outside fences
that holds `round <N>` or `reviewer` and a capital PASS or PASSED claims a PASS, in either order; an inline code span counts. A PASS a negation governs ("not PASS",
"did not PASS") claims nothing, nor does a PASS whose clause places it in the past ("was before the fix", "went stale"). Clauses split on `,`, `;` and `--`; a
history word in another clause hides no claim. The line claims it for each PR it names, as
`#<N>`, `PR <N>` or a github pull URL. The Stop is refused unless each such PR has a review record comment for its live head: the newest comment whose first line is
the review marker, read by merge/merge_review_log.py parse_review (never retyped here), naming the PR, and that merge/merge_review_read.py live_review_state calls done for the live head,
the one read `merge --reviewed` makes: a record survives clean merges of main, and a clean-merge read that cannot run keeps it stale, so it still blocks. A claim with no
PR on its line is refused and asks for the PR. With no record for the live head, the remedy names the act (`~/.claude/bin/merge <pr> --review-record ... --post`, which posts the
review log) and never the live head; a record live_review_state reads open or held is refused with that state and its why, and no post act. A newest record that exists but does not parse is refused in its own words (PR named, "does not parse", the same
remedy as a missing record, with the post as a new comment), not as a missing record; it names the CI line as the cause only when text follows that line before the first `---` line. merge/merge.py is loaded by hooks/guard_merge.py merge_module: beside the hooks' real path (the installed symlink), then in the
checkout the global rules file names (the copied cloud layout); a tool it cannot load is UNKNOWN. Reads: `gh api` REST only, two per claimed PR
(the PR, then its issue comments, every page); a Stop with no claim reads nothing, and a session that is not a lane runs no `gh` read. A failed read, or an error in the check, never
blocks: it adds a systemMessage that says UNKNOWN. Cost: 2 gh reads per claimed PR in a lane Stop, plus the guard_merge and merge module imports and the one git start for the branch; no file,
process kept or timer. A stale record adds the clean-merge read (merge/merge_review_read.py clean_merges_after): one commit read and one compare per merge
commit, local git starts, and at most one `git fetch origin`. No read has a total time (decision hang-stop). A stop_hook_active rewrite is not checked.
"""
import bisect
import datetime
import html
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from _transcript import (  # noqa: E402
    SEND_TOOLS, delivered_tool_use_ids, failed_tool_use_ids, inactive_tool_use_ids, is_incoming, is_last_human, is_peer, is_stop_feedback, items_write, last_incoming_index, last_reply, opens_with_frame, page_read_ran, page_writer_id, peer_sender, queued_send_cleared, queued_tool_use_ids, store_writes, tool_verb, undelivered_tool_use_ids,
    read_transcript, records_after_last_human, send_targets, tool_results, tool_uses, is_mail_wait_notice, mail_answered_ids, mail_owed_ids, mail_sends, mail_wait_ids, mail_taken_ids, mail_targets,
    is_page_call, page_call_is_read, written_docs)
import layout  # noqa: E402
import _clause  # noqa: E402
import search_claims  # noqa: E402  the Sheet check parser and search matcher (one home)
from _transcript import queued_prompt, _record_text  # noqa: E402

HOOKS_DIR = os.path.join(HERE, "..", "hooks")
_STAMP = re.compile(rb'^INSTALL_ID = "([^"]+)"', re.MULTILINE)
# The stamp sits near byte 30000 of the 320 KB hooks/guard.py; the cap leaves room for the file to grow.
_STAMP_HEAD_BYTES = 64 * 1024
_hooks_dirs_answer = None  # hooks_dirs() sets it on its first call


def hooks_dirs():
    """The hooks folders to import helpers from, first to last. The installer stamps hooks/guard.py with
    `INSTALL_ID = "<id>"` and lands guard.py, the guard_*.py files, shared_names, git_reads, question_form, own_session
    and swlshiv_precompaction in hooks/guard.d/<id>/ (install.sh land_guard_set). A stamp with that folder present puts it
    before the flat one. A module the folder lacks falls through to the flat one. No stamp (the repo copy), an
    unreadable file or no folder gives the flat folder alone.

    The stamp is matched in the first 64 KB of bytes, never an import and never a strict decode, so a stray non-UTF-8
    byte in guard.py cannot stop this module importing. The answer is kept in a module global, so a run reads guard.py
    once however many lazy helper imports ask. A run as the script starts from a fresh module, so each hook run reads
    it once. question_form imports this module a second time, as a fresh module whose global starts empty; an install
    lands between processes, not inside one. So an import (not a run as the script) that finds shared_names already
    loaded from the flat folder or a guard.d folder takes that folder as the answer and skips the read."""
    global _hooks_dirs_answer
    if _hooks_dirs_answer is None:
        loaded = _loaded_hooks_dir() if __name__ != "__main__" else None
        _hooks_dirs_answer = loaded if loaded is not None else _find_hooks_dirs()
    return list(_hooks_dirs_answer)


def _loaded_hooks_dir():
    """The answer a shared_names already in sys.modules gives: its own folder, or None when it came from elsewhere."""
    origin = getattr(sys.modules.get("shared_names"), "__file__", None)
    if not origin:
        return None
    folder = os.path.dirname(os.path.realpath(origin))
    flat = os.path.realpath(HOOKS_DIR)
    if folder == flat:
        return [flat]
    if os.path.dirname(os.path.dirname(folder)) == flat and os.path.basename(os.path.dirname(folder)) == "guard.d":
        return [folder, flat]
    return None


def _find_hooks_dirs():
    try:
        with open(os.path.join(HOOKS_DIR, "guard.py"), "rb") as handle:
            stamp = _STAMP.search(handle.read(_STAMP_HEAD_BYTES))
    except OSError:
        stamp = None
    if stamp:
        folder = os.path.join(HOOKS_DIR, "guard.d", stamp.group(1).decode("ascii", "replace"))
        if os.path.isdir(folder):
            return [folder, HOOKS_DIR]
    return [HOOKS_DIR]


def _hooks_on_path():
    """Put hooks_dirs() at the front of sys.path, in order: the one call every lazy helper import makes."""
    for folder in reversed(hooks_dirs()):
        sys.path.insert(0, folder)


_hooks_on_path()
from shared_names import MAKE_VALUE_FLAGS  # noqa: E402
from shared_names import SHELL_TOOLS  # noqa: E402  the one home of the shell tool names
from shared_names import CI_CHECKIN_TOOLS  # noqa: E402  the one home of the check-in tool names, shared with hooks/stall_watch.py
from shared_names import MODEL_FAMILIES  # noqa: E402  the one home of the model list, shared with hooks/guard.py and hooks/override.py
from shared_names import QUIET_REPORT_MARK  # noqa: E402  the one home of the quiet-report mark, shared with hooks/start_check.py
from shared_names import (  # noqa: E402  the one home of the machine tag names, so NOTIFICATION_TAGS repeats none of them (TASK_NOTIFICATION_TAG comes in below)
    CHILD_SESSION_EVENT_NAME, CI_MONITOR_EVENT_NAME, EVENT_NAME, HAND_BACK_NAME, PEER_FRAME_NAME, SIDE_SESSIONS_EVENT_NAME,
    SYSTEM_REMINDER_TAG, TEAMMATE_MESSAGE_NAME, WAKE_NAME, WEBHOOK_PAYLOAD_NAME)
from shared_names import MACHINE_TAGS, NOTICE_FRAMES, TASK_NOTIFICATION_TAG  # noqa: E402  the one home of the notice frames: the relay check derives its frames from the lists, and the turn start reads a queued notice by them

import cut_list  # noqa: E402  the one home of a cut list's total line (hooks/cut_list.py)

# guard.py owns the one shell parser this repo trusts: quote-aware segment splitting,
# heredoc-body stripping, and `git_calls`, which resolves each `git` invocation past `sudo`
# and past the pre-subcommand options that take a value (`-C <dir>`, `--git-dir=<path>`, and
# the rest of `GIT_OPT_WITH_VALUE`) to the subcommand it actually runs. lint/ and hooks/ land
# side by side, both under the repo root and under ~/.claude, so the hop from one to its
# sibling holds in both places. A regex over
# the raw command text cannot tell a quoted probe string, or a heredoc body, from an
# actual git write. See docs/decisions/predicate-is-the-act.md.
# It loads only when the turn ran a shell or landing tool, so an event the guard ignores,
# a rewrite turn and an idle turn never pay for it.
guard = None


def _load_guard():
    global guard
    _hooks_on_path()
    try:
        import guard as loaded
    except ImportError:
        # A guard that cannot read cannot accuse. Fail open, the same posture every other guard
        # here takes on a missing or unreadable input: turn_landed() below reports no landing at
        # all when guard did not load, so this Stop hook never demands a report it cannot judge.
        return
    guard = loaded

GIT_LANDING_SUBCOMMANDS = {"commit", "push", "merge"}
# These two make a commit unless the call carries a flag from the two tables below, which
# `_stops_before_a_commit` reads.
GIT_PICK_SUBCOMMANDS = {"revert", "cherry-pick"}
# (full flag, shortest prefix git's parse-options accepts for it: no other option of revert or
# cherry-pick shares it). `--skip` and `--continue` are absent on purpose: both commit.
# `--help` prints and stops, as `-h` does (the short-letter read below).
PICK_NO_COMMIT_FLAGS = (("--abort", "--ab"), ("--quit", "--q"), ("--no-commit", "--no-c"),
                        ("--help", "--help"))
# Short options of revert and cherry-pick that take a value, glued or as the next word: the rest of
# a cluster after one of them is its value, never more flags (`-Xignore-space-change` holds an n).
PICK_SHORT_VALUE_FLAGS = "mXS"
# A `git merge --ff-only` to one of these, with no flag but a quiet one, only brings a checkout up to date. The names are
# written out: a read of origin's default branch would start a process.
ORIGIN_DEFAULT_REFS = {"origin/main", "origin/master"}
FF_ONLY_FLAGS = {"--ff-only", "-q", "--quiet"}
# `update-branch` merges the base into the PR branch: a commit on the remote.
GH_LANDING_PR_VERBS = {"merge", "create", "update-branch"}
# Per verb, the flags that make the call write nothing. `gh pr create --dry-run` is absent on
# purpose: it may still push the branch.
GH_NO_WRITE_FLAGS = {
    "merge": {"--disable-auto"},
    "create": {"--web", "-w"},
}
LANDING_TOOLS = {
    "mcp__github__merge_pull_request",
    "mcp__github__create_pull_request",
    "mcp__github__push_files",
    "mcp__github__create_or_update_file",
    "mcp__github__delete_file",
    "mcp__github__update_pull_request_branch",
    "mcp__github__enable_pr_auto_merge",
    "mcp__ccd_pr__set_auto_merge",
}
LABEL_ORDER = ["Done", "Deviations", "Input Needed", "Next"]
# A bold "**Departs from:**" starts a line of the item (rule `question-departs`), and a bold
# "**Recovered:**" or "**Handoff gave:**" is a compaction-carry line below; none is a report label.
LABEL_RE = re.compile(r"^\*\*(?!(?i:Departs from|Recovered|Handoff gave))(.+?)\*\*")
# A label may carry its colon inside the bold, as in "**Done:**". Both forms read the same,
# so the colon is stripped before the label is matched against LABEL_ORDER.

REMEDY_CITE = "decision guard-remedy-not-to-owner"


def owner_line(check, wrong):
    """The one owner line that opens every refusal: the check's name, what is wrong, and the record that
    holds the steps (the one home; no site writes its own). The owner reads each refusal in chat, so a refusal holds
    facts only, never an instruction to the session. `wrong` may hold a %s slot for the caller to fill."""
    return check + ": " + wrong + " (" + REMEDY_CITE + ")."


# The one shared line that ends every refusal of a reply but a missing report. `emit_stop` is its only writer, so a
# new reply guard gets it with no work.
CORRECTION_TAIL = "Post only the missing or corrected lines. Do not resend the reply."


def own_line_id(reason):
    """The guard.log rule id of the `deny` line that the check of `reason` writes itself (the past-ruling refusal and
    the triage hold), else None."""
    head = reason.split(":", 1)[0]
    if head == HOLD_REASON.split(":", 1)[0]:
        return HOLD_RULE
    if head == RELAY_RULE_REASON.split(":", 1)[0]:
        _hooks_on_path()
        import question_form
        return question_form.PAST_RULING_RULE
    return None


def check_id(reason):
    """The fixed guard.log rule id of the check that wrote `reason`, read from its check name, the text before the
    first colon: the `rule x` it cites, else the name without "guard", as a slug ("Page-path guard" is page-path).
    None for the past-ruling refusal and the triage hold, which write their own `deny` line."""
    if reason.startswith(MODEL_LINE_REASON.split("%s")[0]):  # this reason opens with no check name
        return "agent-model-cap"
    head = reason.split(":", 1)[0]
    if head.startswith("Based-on guard"):  # it cites the question-form rule, which is another check's id
        return "based-on"
    if own_line_id(reason):
        return None
    cited = re.search(r"\brule ([a-z0-9-]+)", head)
    if cited:
        return cited.group(1)
    return re.sub(r" guard\b.*| \(.*", "", head).lower().replace(" ", "-")


def check_ids(reason):
    """check_id of `reason`, plus the owner-wait claim's own id "owner-wait". cannot_problem joins that claim into one
    reason with the cannot claims, so it is read from the whole text: alone it replaces the shared id, beside another
    claim it adds to it."""
    ids = [check_id(reason)]
    if OWNER_WAIT_NO_CHECK in reason:
        ids = ["owner-wait"] if reason.startswith(OWNER_WAIT_NO_CHECK) else ids + ["owner-wait"]
    return ids


def stopped_text(reason, rule):
    """What `rule` stopped, for its log line: from the first listed line ("- " on a line of its own) of its own part of
    `reason`, else what follows the check's name. A character the log cannot encode is replaced. The log cuts the text
    (guard_core.LOG_MAX_MATCHED)."""
    part = reason.split(OWNER_WAIT_NO_CHECK, 1)[-1] if rule == "owner-wait" else reason
    listed = part.split("\n- ", 1)
    part = listed[1] if len(listed) > 1 else part.split(": ", 1)[-1]
    return part.strip(" -\n").encode("utf-8", "replace").decode("utf-8")


def log_blocks(reasons, session):
    """One guard.log `block` line for each check among the refusal `reasons`, holding what it stopped, so claimed false
    alarms can be counted and judged against refusals. `block` is no deny and no ask, so a bare owner `override` never binds to it. Cost: one appended
    line per refusing check, no process and no other file. A log that cannot be written changes nothing."""
    if not reasons:  # another hook's block through emit_stop keeps the session its own lines carry
        return
    try:
        _hooks_on_path()
        import guard_core
        guard_core.set_log_session(session)
        stopped = {}
        for reason in filter(None, reasons):
            for rule in filter(None, check_ids(reason)):
                stopped.setdefault(rule, stopped_text(reason, rule))
        for rule, text in stopped.items():
            guard_core.record("Stop", "block", rule, text)
    except Exception as exc:
        print("refusal log line not written: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)


def emit_stop(payload, missing_report=False, refused=(), session=None):
    """The one emitter of the Stop hook's output. A block ends with CORRECTION_TAIL unless the reply is missing its
    report, which asks for the report itself. A payload that is no block prints as it is. Every reply guard prints
    through here, so none can forget the tail. `refused` holds the reasons a block joins, one per check, for the log
    lines of session `session` and for the closing tag, which names each check's guard.log rule id."""
    if payload and payload.get("decision") == "block":
        ids = dict.fromkeys(own_line_id(reason) or check_id(reason) for reason in refused if reason)
        if ids:
            payload = dict(payload, reason="%s (refused by: %s)" % (payload.get("reason"), ", ".join(ids)))
    if payload and payload.get("decision") == "block" and not missing_report:
        reason = str(payload.get("reason") or "")
        if CORRECTION_TAIL not in reason:
            payload = dict(payload, reason=(reason + " " + CORRECTION_TAIL).strip())
    if "decision_watch" in sys.modules:  # a judge call of this hook ran: a failed one adds the shared alert (decision_watch.with_judge_alert)
        try:
            _hooks_on_path()
            import guard_core
            payload = guard_core.with_judge_alert(payload)
        except Exception:  # no guard_core: the output prints as it is
            pass
    if payload and payload.get("decision") == "block":
        log_blocks(refused, session)
    if payload:
        print(json.dumps(payload))


# Wording that tells the session what to do. A refusal reaches the owner in chat, so it holds facts only.
# `session_wording` is the one detector; the remedy suite imports it. A phrase here is matched case-insensitively.
SESSION_PHRASES = (
    "send it again", "send the report", "post only", "never send", "add the line", "remedy:",
    "do not write it again", "keep the reply", "would reach the owner", "as the next thing you write",
    "send it now", "send the questions again",
)
# A unit that opens with one of these words (after a connector such as "so") is an order to the session. "Pick" is
# left out on purpose: "Pick guard" is the check name of an owner line.
SESSION_IMPERATIVES = frozenset((
    "add", "send", "post", "keep", "write", "drop", "give", "name", "move", "run", "never", "do", "don't", "resend",
    "rewrite", "mark", "resume", "pause", "fix", "ship", "wait", "reply", "put", "cite", "check", "answer", "close",
    "open", "update", "remove", "include", "set", "make", "stop", "let", "tell", "ask", "see", "read", "dispose",
))
# A unit ends at a sentence mark, a clause mark (; : ,) or a line break, so an order after a clause is seen too.
_UNIT_END = re.compile(r"(?<=[.!?;:,])\s+|\n+")
_CONNECTORS = frozenset(("so", "then", "and", "but", "now", "first", "next", "also", "please"))
_WORD = re.compile(r"[a-z][a-z'-]*")
# A list of backtick spans ("refused `Agent`, `Write` this session") ends each unit but the last in span + comma. The
# unit after it that opens directly with a span names the next item and holds no order. A connector before the span
# ("`Next`, so `add` it") makes it an order, so the unit must open with the backtick itself. A span never crosses a
# comma, a sentence mark or a line, so a lone backtick cannot pair with a later one and hide an order.
_SPAN_COMMA_END = re.compile(r"`[^`\n.!?;:,]+`,$")
# A modal that binds the reader: "you should send it", "the reply must end with the report".
_MODAL = re.compile(r"\b(?:must|should|need to|needs to|have to|has to|ought to)\b", re.IGNORECASE)


def session_wording(text):
    """The phrase in `text` that tells the session what to do, or '' when `text` holds facts only: a listed phrase,
    a clause that opens with an order word, or a modal ("must", "should"). CORRECTION_TAIL is the one ruled order
    in a refusal, so it is read as no wording."""
    text = text.replace(CORRECTION_TAIL, "")
    low = text.lower()
    for phrase in SESSION_PHRASES:
        if phrase in low:
            return phrase
    previous = ""
    for unit in _UNIT_END.split(text):
        is_list_item = unit.lstrip().startswith("`") and bool(_SPAN_COMMA_END.search(previous))
        previous = unit.strip()
        if is_list_item:
            continue
        words = _WORD.findall(unit.lower())
        while words and words[0] in _CONNECTORS:
            words.pop(0)
        if words and words[0] in SESSION_IMPERATIVES:
            return unit.strip()
    found = _MODAL.search(text)
    return found.group(0) if found else ""


BLOCK_REASON = owner_line(
    "Report-shape guard",
    "this turn landed a commit, push, or merge, and the reply does not end with the report in one blockquote "
    "with the bold labels Done, Deviations, Input Needed, Next")
# The owner has read the report before a refusal lands, so a resent report doubles it. The missing-report refusal
# asks for the report itself; every other refusal asks for a short correction. Both asks live in the record.
# A Stop hook cannot read a reply before it is shown. The correction runs with stop_hook_active
# set, so this guard stays quiet on it. The rewrite after a missing-report refusal is one
# exception, as is the rewrite after a wrong-name refusal: rewrite_problems() checks it once, and its own refusal
# leaves no marker.

MODELS_REASON = owner_line(
    "Model-name guard",
    "a Done item that agents built or reviewed does not name each one's role and model (%s)")
UNSTARTED_REASON = owner_line(
    "Unstarted guard", "this turn ran a builder, and Next holds no \"Unstarted:\" line")
UNSTARTED_FILE_REASON = owner_line(
    "Unstarted guard", "an Unstarted item waits on another lane's merge or PR and names no code need (needs PR #N's "
    "code: `symbol`) or measured conflict (measured conflict in <file>), and a shared file alone is no reason to wait")


UNSTARTED_OWNER_REASON = owner_line(
    "Unstarted guard", "an Unstarted item waits on the owner, and this report does not show that he was asked. Start "
    "the work now, or ask him in Input Needed (or name where you asked him: the page item, the fb id, or a time with \"asked\", such as \"asked at 14:05 CST\"). If he gave "
    "the hold, write his word with its time, such as \"owner, 14:28 CST\"")


# is_last_human and tool_uses live in lint/_transcript.py, imported above.


def _stops_before_a_commit(args):
    """True when a `git revert` or `git cherry-pick` call carries a flag that makes no commit:
    `--abort` and `--quit` clear the sequence, `-n` and `--no-commit` stage the change only.
    Words after `--` are paths. Short options read letter by letter, so `-nx` counts and
    `-m 1` does not read its value as flags."""
    for arg in args:
        if arg == "--":
            return False
        if arg.startswith("--"):
            if any(guard.guard_core.long_flag_abbrev(arg, full, shortest)
                   for full, shortest in PICK_NO_COMMIT_FLAGS):
                return True
        elif arg.startswith("-"):
            for letter in arg[1:]:
                if letter in "nh":
                    return True
                if letter in PICK_SHORT_VALUE_FLAGS:
                    break
    return False


GH_API_VALUE_FLAGS = {"-X", "--method", "-f", "-F", "--field", "--raw-field", "-H", "--header",
                      "--input", "-q", "--jq", "-t", "--template", "--hostname", "--cache", "-p",
                      "--preview", "-R", "--repo"}
GH_API_FIELD_FLAGS = {"-f", "-F", "--field", "--raw-field", "--input"}
# A pull's merge route, and the repo's merges route (a merge commit on a branch).
GH_API_MERGE_ROUTE_RE = re.compile(r"(^|/)pulls/[^/]+/merge/?$")
GH_API_MERGES_ROUTE_RE = re.compile(r"(^|/)repos/[^/]+/[^/]+/merges/?$")


def _gh_api_lands(args):
    """True when a `gh api` call (the tokens after `api`) merges. The route is the first word that
    is no flag and no flag's value. The method is `-X`/`--method` when given, else POST once any
    field or `--input` is given (gh's own default), else GET. A PUT to a pull's merge route and a POST
    to the repo's merges route land; GET, a POST to a pull's merge route, `--help` and every other
    route do not."""
    method, has_fields, route, i = None, False, None, 0
    while i < len(args):
        arg = args[i]
        i += 1
        if arg in ("-X", "--method"):
            method = args[i].upper() if i < len(args) else method
            i += 1
        elif arg.startswith("--method=") or arg.startswith("-X"):
            method = arg.split("=", 1)[1].upper() if "=" in arg else arg[2:].upper()
        elif arg in ("--help", "-h"):
            return False   # prints help and makes no request
        elif arg in GH_API_FIELD_FLAGS:
            has_fields = True
            i += 1
        elif arg in GH_API_VALUE_FLAGS:
            i += 1
        elif arg.startswith("--"):
            has_fields = has_fields or arg.split("=", 1)[0] in GH_API_FIELD_FLAGS
        elif arg.startswith("-") and len(arg) > 1:
            has_fields = has_fields or arg[:2] in ("-f", "-F")
        elif route is None:
            route = arg.split("?", 1)[0]
    if route is None:
        return False
    method = method or ("POST" if has_fields else "GET")
    if GH_API_MERGE_ROUTE_RE.search(route):
        return method == "PUT"
    return method == "POST" and bool(GH_API_MERGES_ROUTE_RE.search(route))


def _segment_lands_a_gh_write(segment):
    """True when the segment's command word is `gh` and the call is `pr merge`, `pr create` or
    `pr update-branch` without a flag that writes nothing (GH_NO_WRITE_FLAGS, `--help`, `-h`), or
    a `gh api` merge call (`_gh_api_lands`). `guard.gh_call_of` reads the
    command word past wrappers and a subshell, the same read the merge guard takes."""
    rest = guard.gh_call_of(segment)
    if rest is not None and rest[:1] == ["api"]:
        return _gh_api_lands(rest[1:])
    if rest is None or rest[:1] != ["pr"] or rest[1:2] == [] or rest[1] not in GH_LANDING_PR_VERBS:
        return False
    no_write = GH_NO_WRITE_FLAGS.get(rest[1], set()) | {"--help", "-h"}
    return not any(arg in no_write for arg in rest[2:])


def _fast_forwards_to_origin_default(args):
    """True when the `git merge` args are `--ff-only`, one of ORIGIN_DEFAULT_REFS and nothing else but a quiet flag."""
    refs = [a for a in args if a not in FF_ONLY_FLAGS]
    return "--ff-only" in args and len(refs) == 1 and refs[0] in ORIGIN_DEFAULT_REFS


def _segment_lands_a_git_write(segment):
    """True when one of the segment's own `git` calls resolves to `commit`, `push`, or `merge`,
    or to a `revert` or `cherry-pick` that makes its commit (`_stops_before_a_commit`).

    `guard.git_calls` is the parser every git rule in guard.py already trusts: it walks past
    `sudo`, and past the pre-subcommand options that take a value (`-C <dir>`,
    `--git-dir=<path>`, and the rest of `GIT_OPT_WITH_VALUE`), to the subcommand a call would
    actually run. Reusing it, rather than a second hand-rolled skip, is what keeps
    `git -C /path commit` counted as a landing. `git merge-base` resolves to the subcommand
    `merge-base`, a different word than `merge`, and never matches.
    """
    for subcommand, args in guard.git_calls(segment):
        if subcommand == "merge" and _fast_forwards_to_origin_default(args):
            continue
        if subcommand in GIT_LANDING_SUBCOMMANDS:
            return True
        if subcommand in GIT_PICK_SUBCOMMANDS and not _stops_before_a_commit(args):
            return True
    return False


# A merge the turn's own tool output shows (rule output-landing-turn-ends-with-report). The merge tool prints
# MERGED_BY_QUEUE_LINE and MERGED_AS_LINE (hooks/shared_names.py, the one home of both) for a pull request that is merged; the
# patterns below are built from them. One merge lands one turn: the first turn of the session whose tool output shows the pull
# request merged (_merge_firsts). A later showing of the same number lands nothing.
_merged_line_res = []


# What a tool puts before a line it shows: the Read tool's line number and a tab (`4<tab>`), and `grep`'s `file:` over several
# files and `N:` with -n. Anything else before the merged line (a word, a space) makes it prose, not the tool's output.
SHOWN_LINE_PREFIX = r"(?:[ ]*\d+\t)?(?:[^\s:]+:)?(?:\d+:)?"


def _merged_line_re(template):
    """The pattern for one merged line: `template` with {n} read as a number and {commit} as a hex word. The line starts a line,
    after at most the prefix a read tool adds (SHOWN_LINE_PREFIX)."""
    before, rest = template.split("{n}", 1)
    between = rest.split("{commit}", 1)[0]
    return re.compile("^" + SHOWN_LINE_PREFIX + re.escape(before) + r"(\d+)" + re.escape(between) + "[0-9a-f]+", re.M)


def queue_merged_line_res():
    """The patterns of the merged lines, read once. A shared_names that lacks the constants (an older install) is UNKNOWN: no
    pattern, so no merge is read from a result and the verdicts are today's."""
    if not _merged_line_res:
        try:
            from shared_names import MERGED_AS_LINE, MERGED_BY_QUEUE_LINE
            _merged_line_res.extend(_merged_line_re(t) for t in (MERGED_BY_QUEUE_LINE, MERGED_AS_LINE))
        except Exception as err:
            print("queue-merge read: UNKNOWN, the merged lines could not be read from shared_names (%s), so a merge shown "
                  "in a tool result counts as no landing." % type(err).__name__, file=sys.stderr)
            _merged_line_res.append(None)
    return [rx for rx in _merged_line_res if rx is not None]


# The pull request a create prints: its URL. A `gh api` read names its pull request in the path.
PR_URL_NUMBER_RE = re.compile(r"/pull/(\d+)\b")
PR_API_PATH_RE = re.compile(r"/pulls/(\d+)(?:\?|$)")
# What a started background command's result says: the file its output goes to (`... written to: <path>. You will ...`).
BACKGROUND_OUTPUT_RE = re.compile(r"Output is being written to:\s*(\S+?)\.?(?:\s|$)")


# The pull request of a merge call that names it by a shell variable (`merge $N --confirm`): the call's own merged lines say which.
ANY_PR = "any"


def _merge_tool_pr(segment):
    """The pull request number a segment that runs the merge tool names, read with the tool's own parser (guard_merge._merge_flags:
    a flag's value, such as `--session 7`, is no pull request). ANY_PR when it names a shell variable, 0 when it names none. A call the parser refuses (an unknown flag, a
    prefix) is a call the tool refuses, which merges nothing, so it names none. The launcher's `--dev` is stripped first, as the launcher does. A parser that cannot load is UNKNOWN: the first
    number among the words is read, as before."""
    import guard_merge  # on the path once guard loaded
    words = guard_merge._command_words(guard_merge.merge_tool_args(guard_merge.strip_redirections(segment)) or [])
    try:   # the launcher strips its own flag before the parser reads the rest; a shared_names without it (an older install) strips none
        from shared_names import MERGE_DEV_FLAG
        words = [w for w in words if w != MERGE_DEV_FLAG]
    except ImportError:
        pass
    if guard_merge.merge_module() is None:
        print("queue-merge read: UNKNOWN, the merge tool's parser could not load, so the pull request is the first number "
              "among the words of its call.", file=sys.stderr)
        number = next((a.lstrip("#") for a in words if a.lstrip("#").isdigit()), "")
    else:
        try:
            number = str(guard_merge._merge_flags(words).pr or "").lstrip("#")
        except guard_merge._FlagsUnreadable:
            return 0
    if number.isdigit():
        return int(number)
    return ANY_PR if number.strip("\"'").startswith("$") else 0


def _segments_of(command, tool):
    """The simple commands of the command line of a `tool` call, one of SHELL_TOOLS (hooks/ci_wake.py shell_segments, the
    one home). Each call sets the guard's reading for its own tool, so read its segments before the next call's.
    Needs `guard` loaded."""
    from ci_wake import shell_segments
    return shell_segments(command, tool == "PowerShell")


def _pr_calls(command, tool="Bash"):
    """[(kind, pull request number)] for the segments of a `tool` call's `command`: kind "merge" for a run of the merge tool
    (`merge 12 --confirm`), kind "read" for a read of one pull request's state: `gh pr view 12` (the number may follow the
    flags) or `gh api repos/o/r/pulls/12`. Needs `guard` loaded."""
    import guard_merge  # on the path once guard loaded
    calls = []
    if not any(word in command for word in ("merge", "view", "pulls")):
        return calls
    for segment in _segments_of(command, tool):
        merge_args = guard_merge.merge_tool_args(segment)   # the one reader of which segment runs the merge tool
        if merge_args is not None:
            number = _merge_tool_pr(segment)
            if number:
                calls.append(("merge", number))
            continue
        rest = guard.gh_call_of(segment)
        if rest is None:
            continue
        if rest[:2] == ["pr", "view"]:
            number = next((a.lstrip("#") for a in rest[2:] if a.lstrip("#").isdigit()), None)
        elif rest[:1] == ["api"]:
            number = next((m.group(1) for m in map(PR_API_PATH_RE.search, rest[1:]) if m), None)
        else:
            number = None
        if number:
            calls.append(("read", int(number)))
    return calls


def own_prs(records):
    """The pull request numbers that are this session's own, read from the whole transcript `records`: each one the session
    ran the merge tool on, and each one a pull request create of the session printed (the gh create, or the GitHub MCP tool)."""
    if guard is None:
        _load_guard()
    if guard is None:
        return set()
    import guard_merge  # on the path once guard loaded
    own, creates = set(), set()
    for rec in records:
        if rec.get("isSidechain"):
            continue
        for b in tool_uses(rec):
            cmd = (b.get("input") or {}).get("command")
            if b.get("name") == guard_merge.CREATE_PR_MCP_TOOL:
                creates.add(b.get("id"))
            elif b.get("name") in SHELL_TOOLS and isinstance(cmd, str) and ("merge" in cmd or "create" in cmd):
                own.update(n for kind, n in _pr_calls(cmd, b.get("name")) if kind == "merge" and n != ANY_PR)
                segments = _segments_of(cmd, b.get("name"))
                if any((rest := guard.gh_call_of(seg)) is not None and rest[:2] == ["pr", "create"] for seg in segments):
                    creates.add(b.get("id"))
        for result in tool_results(rec):
            if result.get("tool_use_id") in creates and result.get("is_error") is not True:
                text = _result_text(result.get("content"))
                try:   # the MCP tool prints the pull request as JSON: its own number, not a number in its body
                    number = json.loads(text).get("number")
                except (ValueError, AttributeError):
                    number = None
                own.update([number] if isinstance(number, int) else map(int, PR_URL_NUMBER_RE.findall(text)))
    return own


def _read_says_merged(text):
    """True when `text`, the result of a `gh pr view` or `gh api` read of a pull request, says it is merged: a JSON object
    with state MERGED, `merged` true or a merge time (mergedAt, merged_at), or the bare word MERGED (`--json state -q .state`)."""
    text = text.strip()
    if text == "MERGED":
        return True
    try:
        read = json.loads(text)
    except ValueError:
        return False
    return isinstance(read, dict) and (read.get("state") == "MERGED" or read.get("merged") is True
                                       or bool(read.get("mergedAt") or read.get("merged_at")))


def _names_file(command, path):
    """True when the Bash `command` names the file `path`: by its whole path, by its bare name with its whole folder named
    too (`cd <folder> && tail <name>`), or by the task id of a background output file (`<id>.output`) as a word of its own,
    which a loop over ids (`for j in <id> ...; do cat $T/$j.output`) or a brace list (`{<id>,...}.output`) gives. A name is a
    whole word: a longer path that starts or ends with it is another file (`tasks2/a.output`, `xa.output`), and a longer
    folder that starts with the folder is another folder. A relative `cd` that names no folder is not read."""
    folder, name = os.path.split(path)
    task_id, ext = os.path.splitext(name)
    return (_names_path(command, path) or (_names_path(command, name, bare=True) and _names_path(command, folder, folder=True))
            or (ext == ".output" and _names_path(command, task_id)))


def _names_path(command, name, bare=False, folder=False):
    """True when `command` holds `name` as a whole path word. Before it stands no path character (a `./` may stand before a
    bare name); after it stands no name character, and after a folder a `/` may stand when it ends the word."""
    for found in re.finditer(re.escape(name), command):
        before, after = command[:found.start()], command[found.end():]
        if bare and before.endswith("./"):
            before = before[:-2]
        if before[-1:] and re.match(r"[\w.~/-]", before[-1]):
            continue
        if re.match(r"/?(?![\w.~/-])" if folder else r"(?![\w.~/-])", after):
            return True
    return False


_firsts_memo = []   # [history, its length, its firsts]: one read per Stop, though two checks ask


def _merge_firsts(history):
    """{pull request number: index in `history` of the first main-session tool result that shows it merged}. A result shows a
    merge when it holds a merged line (queue_merged_line_res) for the pull request its call named, or reads a pull request of
    this session's own (own_prs) MERGED (_read_says_merged). A call is a shell run of the merge tool, a read of the pull request,
    or a shell read (`tail`, `cat` or `grep`) of the output file of a run of the merge tool that went to the
    background: its start result says `Output is being written to: <file>`, whether the call typed run_in_background or the app
    moved it there when a message arrived (BACKGROUND_OUTPUT_RE). A
    result that is an error still counts: the merge tool can print the line and then fail an after-merge step. A sidechain's
    calls are an agent's, not this session's."""
    if _firsts_memo and _firsts_memo[0] is history and _firsts_memo[1] == len(history):
        return _firsts_memo[2]
    calls, background, files = {}, {}, {}   # tool_use id to its calls; id to the merges of a background run; output file to those merges
    firsts, own = {}, None
    for i, rec in enumerate(history):
        if rec.get("isSidechain"):
            continue
        for b in tool_uses(rec):
            inp, id_ = b.get("input") or {}, b.get("id")
            cmd = inp.get("command")
            if b.get("name") in SHELL_TOOLS and isinstance(cmd, str) and cmd.strip():
                found = _pr_calls(cmd, b.get("name"))
                runs = [n for kind, n in found if kind == "merge"]
                if runs:   # whether the output goes to a file is told by the start result's own text, not by the typed flag
                    background[id_] = runs
                if inp.get("run_in_background") is not True:
                    calls[id_] = found + [("merge", n) for out, ns in files.items() if _names_file(cmd, out) for n in ns]
        for result in tool_results(rec):
            text = _result_text(result.get("content"))
            id_ = result.get("tool_use_id")
            started = BACKGROUND_OUTPUT_RE.search(text) if background.get(id_) else None
            if started:
                files[started.group(1)] = background[id_]
            for kind, n in calls.get(id_, ()):
                if n == ANY_PR:   # a run that names its pull request by a variable: the pull request its own merged line names
                    for rx in queue_merged_line_res():
                        for m in rx.finditer(text):
                            firsts.setdefault(int(m.group(1)), i)
                    continue
                if n in firsts:
                    continue
                if kind == "merge" and any(int(m.group(1)) == n for rx in queue_merged_line_res() for m in rx.finditer(text)):
                    firsts[n] = i
                elif kind == "read" and _read_says_merged(text):
                    own = own_prs(history) if own is None else own   # read once, and only when a read says MERGED
                    if n in own:
                        firsts[n] = i
    _firsts_memo[:] = [history, len(history), firsts]
    return firsts


def _refused_call_ids(records):
    """The tool_use ids of the calls a hook or a permission turned away, so they never ran: swlshiv_precompaction's
    refusal read, the one home. A PostToolUse hook error follows a call that ran. A read that cannot load gives none."""
    failed = [b for rec in records for b in tool_results(rec) if b.get("is_error") is True]
    if not failed:
        return set()
    try:
        _hooks_on_path()
        from swlshiv_precompaction import _refusal_line
        return {b.get("tool_use_id") for b in failed
                if (line := _refusal_line(b)) is not None and not line.startswith("PostToolUse:")}
    except Exception as exc:
        print("refused-call read: UNKNOWN, a refused call counts as a landing (%s)." % type(exc).__name__, file=sys.stderr)
        return set()


def turn_landed(records, history=None, start=None):
    """True when the turn's `records` landed something: a git or gh write, a landing tool, or a tool result that first shows one
    of this session's own pull requests merged (_merge_firsts) after the message at index `start` of `history`, the whole
    transcript, that began the turn. With no `history` or `start`, a merge shown in a result is not read."""
    if not any(b.get("name") in SHELL_TOOLS or b.get("name") in LANDING_TOOLS
               for rec in records for b in tool_uses(rec)):
        return False
    if guard is None:
        _load_guard()
    if guard is None:
        return False
    refused = _refused_call_ids(records)
    for rec in records:
        for b in tool_uses(rec):
            if b.get("id") in refused:
                continue
            name = b.get("name")
            if name in SHELL_TOOLS:
                cmd = (b.get("input") or {}).get("command") or ""
                if not isinstance(cmd, str) or not cmd.strip():
                    continue
                for segment in _segments_of(cmd, name):
                    if _segment_lands_a_git_write(segment) or _segment_lands_a_gh_write(segment):
                        return True
            elif name in LANDING_TOOLS and guard.merge_tool_merges(name, b.get("input") or {}):
                return True   # the app's auto-merge switch turned off lands nothing, as `gh pr merge --disable-auto`
    return history is not None and start is not None and any(i > start for i in _merge_firsts(history).values())


def landed_in_turn(records, start):
    """turn_landed over the turn that the message at index `start` of `records` began: the records after it. One merge lands
    one turn: a merge an earlier turn showed is not read again."""
    return turn_landed(records[start + 1:], history=records, start=start)


def find_block_start(lines):
    """Return the index of the first blockquote line, else None.

    Shared by `report_shape_ok` and by `block_text`, so a second caller (such as
    `hooks/decision_watch.py`'s merge-report check) locates the same block this guard judges,
    rather than re-deriving its own idea of where the report starts.
    """
    for i, line in enumerate(lines):
        if line.lstrip().startswith(">"):
            return i
    return None


def block_text(text, keep_indent=False):
    """Return the reply's report block, quote markers stripped, or "" when there is none.

    This does not judge shape (label order, fencing, trailing text): that is `report_shape_ok`'s
    job. It only hands back the block's own text, so a caller that needs to
    know whether the block already SAYS something (such as a PR number) can search it without
    hand-rolling a second blockquote parser.
    """
    lines = text.splitlines()
    start = find_block_start(lines)
    if start is None:
        return ""
    out = []
    for line in lines[start:]:
        if not line.strip():
            continue
        if not line.lstrip().startswith(">"):
            break
        stripped = line.lstrip()[1:]
        # keep_indent: drop `>` and one space only, so a caller can tell a sub-bullet from a bullet.
        out.append(stripped[1:] if keep_indent and stripped.startswith(" ") else
                   stripped if keep_indent else stripped.lstrip())
    return "\n".join(out)


def report_shape_ok(text):
    lines = text.splitlines()
    start = find_block_start(lines)
    if start is None:
        return False
    seen = []
    any_label = False
    for line in lines[start:]:
        if not line.strip():
            continue
        if not line.lstrip().startswith(">"):
            return False
        if "```" in line:
            return False
        stripped = line.lstrip()
        stripped = stripped[1:] if stripped.startswith(">") else stripped
        stripped = stripped.lstrip()
        m = LABEL_RE.match(stripped)
        if not m:
            continue
        label = m.group(1).strip()
        if label.endswith(":"):
            label = label[:-1].strip()
        any_label = True
        if label not in LABEL_ORDER:
            return False
        seen.append(label)
    if not any_label:
        return False
    if seen and seen[0] != "Done":
        return False
    idxs = [LABEL_ORDER.index(l) for l in seen]
    if idxs != sorted(set(idxs)) or len(set(idxs)) != len(idxs):
        return False
    return True


# reports-done-format: each Done item says BUILT, RECORDED, or OTHER; BUILT and RECORDED also name a PR or commit.
# A ref is `#12`, `PR 12`, a /pull/N or /commit/<sha> URL, or a hex sha of 6 to 40 digits that
# holds at least one digit (so a plain word like "added" is not a sha).
DONE_KIND_RE = re.compile(r"\b(?:BUILT|RECORDED|OTHER)\b")
DONE_REF_RE = re.compile(
    r"(?:#\d+|\bPRs?\s*#?\d+|/pull/\d+|/commit/[0-9a-f]{6,40}|\b(?=[0-9a-f]*\d)[0-9a-f]{6,40}\b)")
BULLET_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+")


def done_items(block):
    """Return the Done label's items from `block_text` output: its bullets, else its one inline text."""
    body = []
    inside = False
    for line in block.splitlines():
        m = LABEL_RE.match(line)
        if m:
            label = m.group(1).strip().rstrip(":").strip()
            if inside:
                break
            inside = label == "Done"
            if inside:
                body.append(line[m.end():].lstrip(": "))
            continue
        if inside:
            body.append(line)
    inline = body[0].strip() if body else ""
    items = []
    top = None  # indent of the first bullet; deeper bullets are details, not items
    in_detail = False
    for line in body[1:]:
        text = line.strip()
        if not text:
            continue
        indent = len(line) - len(line.lstrip())
        if BULLET_RE.match(text):
            if top is None:
                top = indent
            in_detail = indent > top
            if not in_detail:
                items.append(text)
        elif items and not in_detail:
            items[-1] += " " + text
    if items:
        return ([inline] if DONE_KIND_RE.search(inline) else []) + items
    text = " ".join(l.strip() for l in body if l.strip())
    return [text] if text else []


def done_format_problem(text):
    """Name the first Done item lacking a BUILT/RECORDED/OTHER word or a PR/commit ref, else ''."""
    for item in done_items(block_text(text, keep_indent=True)):
        kinds = set(DONE_KIND_RE.findall(item))
        if not kinds or (kinds & {"BUILT", "RECORDED"} and not DONE_REF_RE.search(item)):
            return item[:60]
    return ""


# speak-cite-id-plus-gloss: a record id is `D<digits>` or `decision <digits>`. A bare `#N` is
# NOT read as a record id: a Done line must cite PRs as `#N` (reports-done-format), so the two
# cannot be told apart. Skipped text: fenced code, inline code, URLs, markdown links. An id
# carries a gloss when 2 or more words follow it after a separator (`D12, short titles`,
# `D12: ...`, `D12 (..)`), or `D12's two words`, or it sits in parentheses after words
# (`short titles (D12)`).
CITE_ID_RE = re.compile(r"(?<![\w/.#:$-])(?:D\d{1,4}|[Dd]ecisions?\s+#?\d{1,4})(?!\w|\.\d|:[A-Z]\d)")
CITE_SKIP_RE = re.compile(r"```.*?```|`[^`\n]*`|https?://\S+|\[[^\]\n]*\]\([^)\n]*\)", re.S)
GLOSS_AFTER_RE = re.compile(
    r"""^["')\]]*\s*(?:[,:;(=—–-]|\s-{1,2}\s)\s*\(?[A-Za-z][\w'-]*\s+[\w'-]+"""
    r"""|^["')\]]*\s+(?:says|means|is|covers|rules)\s+[A-Za-z][\w'-]*\s+[\w'-]+""")
GLOSS_POSSESSIVE_RE = re.compile(r"^['’]s\s+[A-Za-z][\w'-]*\s+[\w'-]+")
GLOSS_BEFORE_RE = re.compile(r"[A-Za-z]{2,}[^\n(]{0,60}\(\s*$")
# a gloss before the id: two words, then a comma, colon, or dash, then the id
GLOSS_LEAD_RE = re.compile(r"[A-Za-z]{2,}\s+[A-Za-z]{2,}\s*(?:[,:—–=]|--|\s-)\s*$")


# Two more id forms need the same gloss: a `#N` (3 to 5 digits) and a session ref `s02747` or `s02747:941`.
# They use a stricter gloss than a record id: the separator form needs two real words after it (a word that starts
# with a letter, so "(env -vC, want ask)" is no gloss), and the possessive form ("#2015's own rows") and the
# "two words, then a colon" lead are no gloss. A `#N` passes right after "PR", "PRs", "pull request", "issue",
# "commit" or "by" or "via", alone or as a list ("PRs #N, #M", "PR #N and #M", "PR: #N"); after
# "in" only when a past participle comes first ("built in #1300", which the mistake guard asks for, but not
# "rows in #1300"); and anywhere in a Done item, where `reports-done-format` makes the writer cite a PR as `#N`.
# A `#N` glued to a word ("PR#N") or to a hyphen ("#2015-check") is no PR ref and no gloss. After the separator,
# a gloss starts with a noun, so a verb or a link word ("needs review", "is open") is no gloss.
REF_ID_RE = re.compile(r"(?<![\w/.#:$&-])s\d{4,6}(?::\d+)?(?!\w|\.\w)|(?<![/.#:$&-])#\d{3,5}(?!\w|\.\w)")
REF_GLOSS_AFTER_RE = re.compile(
    r"""^["')\]]*\s*(?:[,:;(=—–]|\s-{1,2}\s)\s*\(?(?!(?:needs?|is|are|was|were|has|have|had|will|would|should|could|can|may|"""
    r"""must|does|did|stays?|remains?|blocks?|fails?|passes?|looks?|seems?|still|not|now|also|and|or|but|then|so|which|"""
    r"""that|because|since|while|when|if)\b)[A-Za-z][\w'-]*\s+[A-Za-z][\w'-]*""")
_PR_LIST = r"(?:#\d{3,5}(?:,\s*and\s+|,\s*|\s+and\s+|\s*&\s*|\s*/\s*))*"
PR_WORD_BEFORE_RE = re.compile(
    r"\b(?:(?:PRs?|pull requests?|issues?|commits?)\s*:?\s+" + _PR_LIST + r"|(?:by|via)\s+|(?:built|added|fixed|landed|"
    r"shipped|merged|made|written|recorded|done|closed|opened|filed|tracked|covered|handled|queued|raised|set|put|"
    r"noted|logged|pinned|guarded|checked|caught|stopped|refused)\s+in\s+)$", re.I)


def _done_spans(text):
    """The (start, end) character spans of the lines in the reply's Done item."""
    spans, inside, pos = [], False, 0
    for line in text.splitlines(keepends=True):
        m = LABEL_RE.match(QUOTE_PREFIX.sub("", line, count=1))
        name = m.group(1).strip().rstrip(":").strip() if m else None
        if name in LABEL_ORDER:
            inside = name == "Done"
        if inside:
            spans.append((pos, pos + len(line)))
        pos += len(line)
    return spans


def bare_cite(text):
    """Return the first id in `text` (a record id, `#N` or a session ref) with no short gloss beside it, else ''."""
    clean = CITE_SKIP_RE.sub(lambda m: " " * len(m.group(0)), text)
    found = [(m.start(), m, False) for m in CITE_ID_RE.finditer(clean)]
    done = _done_spans(clean)
    for m in REF_ID_RE.finditer(clean):
        if m.group(0).startswith("#") and (PR_WORD_BEFORE_RE.search(clean[max(0, m.start() - 120):m.start()])
                                           or any(a <= m.start() < b for a, b in done)):
            continue
        found.append((m.start(), m, True))
    for _, m, strict in sorted(found, key=lambda f: f[0]):
        after = clean[m.end():m.end() + 80]
        before = clean[max(0, m.start() - 80):m.start()]
        if strict:
            if REF_GLOSS_AFTER_RE.match(after):
                continue
            if GLOSS_BEFORE_RE.search(before) and after.lstrip().startswith(")"):
                continue
            return m.group(0)
        if GLOSS_AFTER_RE.match(after) or GLOSS_POSSESSIVE_RE.match(after):
            continue
        if GLOSS_BEFORE_RE.search(before) and after.lstrip().startswith(")"):
            continue
        if GLOSS_LEAD_RE.search(before) or before.rstrip().lower().endswith("vitamin"):
            continue
        return m.group(0)
    return ""


# style-time-central-24h: a clock time in the reply is US Central (CST or CDT). A time that carries UTC, GMT or a
# trailing Z is refused. A clock time is `H:MM` or `H:MM:SS`; "UTC-06:00" (an offset) is no time. Skipped text:
# fenced code, inline code, URLs and markdown links, as in bare_cite.
UTC_TIME_RE = re.compile(
    r"(?<![\d:])\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:\s*(?:UTC|GMT|Z)\b)|\b(?:UTC|GMT)\s+\d{1,2}:\d{2}", re.I)


def utc_time(text):
    """Return the first UTC clock time in `text`, else ''."""
    found = UTC_TIME_RE.search(CITE_SKIP_RE.sub(" ", text))
    return found.group(0) if found else ""


# output-bring-decisions-as-question: a Deviations item that says "Contradiction:" or "picks neither" holds a
# choice the owner must make, so Input Needed asks it: a sentence ending in "?" or a pick with options. The
# match is the existence of that question, not its subject. "Contradiction: resolved", "settled" or "none" and
# "No contradiction:" claim no open choice, so they pass. "none of" still names a choice.
CONTRADICTION_RE = re.compile(
    r"(?<!\bno )\bcontradiction(?:\s*:|\s+(?:—|–|--?)(?=\s))(?!\s*(?:resolved|settled|none(?!\s+of))\b)"
    r"|\b(?:pick|picks|picked|picking|choose|chooses|chose|chosen|choosing)\s+neither\b", re.I)


def contradiction_problem(text):
    """Return the first contradiction phrase in Deviations when Input Needed asks nothing, else ''."""
    deviations = CITE_SKIP_RE.sub(" ", report_section(text, "Deviations"))
    found = CONTRADICTION_RE.search(deviations)
    if not found or asks_a_question(text) or offers_a_pick(text):
        return ""
    return found.group(0)


PLAIN_TIME_REASON = owner_line(
    "Time guard (rule style-time-central-24h)",
    "%r is a UTC time; the house form is US Central, 24-hour clock, with the zone CST or CDT")
PLAIN_CONTRADICTION_REASON = owner_line(
    "Contradiction guard (rule output-bring-decisions-as-question)",
    "Deviations says %r and Input Needed asks the owner no question: no sentence there ends in \"?\" and no "
    "pick there offers options")


def plain_form_reasons(text):
    """The refusals for the plain-form faults of a report: a bare id (rule speak-cite-id-plus-gloss), a UTC time
    and a contradiction with no Input Needed question. Each check fails open alone."""
    reasons = []
    try:
        cite = bare_cite(text)
        if cite:
            reasons.append(owner_line("Cite-gloss guard (rule speak-cite-id-plus-gloss)",
                                      "%r is an id with no short gloss; each id needs a few plain words that say "
                                      "what it is, as in \"D12, short titles for records\"" % cite))
    except Exception:
        pass
    try:
        clock = utc_time(text)
        if clock:
            reasons.append(PLAIN_TIME_REASON % clock)
    except Exception:
        pass
    try:
        phrase = contradiction_problem(text) if report_shape_ok(text) else ""
        if phrase:
            reasons.append(PLAIN_CONTRADICTION_REASON % phrase)
    except Exception:
        pass
    return reasons


# answered-needs-source: a reply line that says "answered" names where the answer came from. The source
# patterns reuse DONE_REF_RE (`#<n>`, PR refs, commit hashes, /pull/ and /commit/ URLs) and CODE_SPAN. Fence lines
# are found as in prose_questions. A quote pairs only inside one line. A repo path is a token with `/` that has a
# file extension or a known top dir, or a bare file name with a known extension, so "and/or" is no source.
# The word is not part of a hyphen-joined name (a rule anchor such as answered-needs-source). A negator in the
# same clause before it (a clause breaks at . ; : ! ? , or a dash) exempts it: not, n't, no, none, nothing,
# nobody, never, cannot, yet to. A line that ends in `?` asks and claims nothing. Four uses pass: "answered" as an
# adjective after a determiner and before a noun in a condition ("when an answered page item"); a modal clause with a
# condition word after the modal ("should end once the items are answered"); "a claim that" with no third-person owner
# after it; and the writer's own act ("I answered", "I sent ... and answered") on an object that names no person.
# The guard's printed name ("the answered guard") is removed before the read.
ANSWERED_RE = re.compile(r"(?<![\w-])answered(?![\w-])", re.I)
ANSWERED_INBOX_RE = re.compile(r"\[question\]\s*(?:->|\u2192)\s*answered\b", re.I)
ANSWERED_NEGATOR_RE = re.compile(r"\bnot\b|n['\u2019]t\b|\bno(?:ne|thing|body)?\b|\bnever\b|\bcannot\b|\byet\s+to\b", re.I)
ANSWERED_MODAL_RE = re.compile(r"\b(?:should|would|could|might|may|will|must|shall)\b", re.I)
ANSWERED_CHECK = "Answered guard (rule answered-needs-source)"  # the check name the refusal prints
ANSWERED_GUARD_NAME = ANSWERED_CHECK.split(" (")[0]  # a reply that names the guard claims nothing
_ANSWERED_DET = r"(?:the|this|that|these|those|an?|its|their|his|her|my|our|your|any|each|every|all|some|one|other)"
# the printed name only at a line start or after a determiner or preposition, so "The owner answered guard questions" still claims
ANSWERED_GUARD_NAME_RE = re.compile(
    r"(?:^|(?<![\w-])(?:" + _ANSWERED_DET + r"|on|of|in|for|to|with|by|per|fix(?:ing)?)\s+)"
    + r"\s+".join(map(re.escape, ANSWERED_GUARD_NAME.split())) + r"\b", re.I)
# "answered" as an adjective in a rule or condition: a condition word in its clause, a determiner before it, a noun-like word after it
ANSWERED_CONDITION_RE = re.compile(r"\b(?:when|whenever|if|unless|once|while|until|after|before|whichever|any\s+time|each\s+time|every\s+time)\b", re.I)
ANSWERED_BEFORE_ADJ_RE = re.compile(r"(?<![\w-])" + _ANSWERED_DET + r"\s+$", re.I)
# the words that follow "answered" when it is a verb, not an adjective before a noun
ANSWERED_FUNCTION_WORDS = (
    "in", "on", "at", "by", "for", "to", "with", "from", "of", "as", "and", "or", "but", "so", "it", "that", "the", "a",
    "an", "its", "their", "his", "her", "my", "our", "your", "them", "him", "too", "also", "again", "already", "yet",
    "now", "then", "today", "yesterday", "once", "after", "before", "when", "while", "if", "because", "since", "until",
    "is", "was", "were", "are", "be", "been", "has", "have", "had", "here", "there", "not", "all", "both", "this",
    "these", "those")
ANSWERED_AFTER_FUNCTION_RE = re.compile(r"\s+(?:" + "|".join(ANSWERED_FUNCTION_WORDS) + r")\b", re.I)
ANSWERED_NOUN_START_RE = re.compile(r"\s+[A-Za-z]")
# "a claim that X were answered" talks about a claim, unless a named third-person owner follows "that"
ANSWERED_CLAIM_NOUN_RE = re.compile(r"\ban?\s+claims?\s+that\b", re.I)
ANSWERED_THIRD_OWNER_RE = re.compile(r"\b(?:owner|user|shivam|he|she|they)\b", re.I)
# a person who could have answered: the owner by any name or pronoun
ANSWERED_PERSON_RE = re.compile(r"\b(?:owner|user|shivam|he|him|she|her|they|them|you)\b", re.I)
# a modal clause proposes a condition only with one of these words in it; a narrower list than ANSWERED_CONDITION_RE,
# because "while" or "before" after a modal ("may have answered it while I slept") hedges a claim
ANSWERED_MODAL_CONDITION_RE = re.compile(r"\b(?:when|whenever|once|after|if|until)\b", re.I)
# the writer's subject words come from _clause, the one home of them
_ANSWERED_WRITER = _clause.WRITER_PATTERN + r"(?:['\u2019](?:ve|d|ll))?(?!\w)"
ANSWERED_FIRST_PERSON_RE = re.compile(r"\b" + _ANSWERED_WRITER, re.I)
_ANSWERED_ADVERB = r"(?:%s|already|then|again|first|since)" % _clause.ADVERB_PATTERN
# "I answered" or "we already answered": the first person, at most one adverb, then the word
ANSWERED_I_BEFORE_RE = re.compile(r"\b" + _ANSWERED_WRITER + r"\s+(?:" + _ANSWERED_ADVERB + r"\s+)?$", re.I)
# "I sent ... and answered": a verb joined to a first-person subject by "and"
ANSWERED_AND_BEFORE_RE = re.compile(r"\band\s+(?:" + _ANSWERED_ADVERB + r"\s+)?$", re.I)
# a person word and "and" right before the writer's word: a joint subject
ANSWERED_JOINT_BEFORE_RE = re.compile(ANSWERED_PERSON_RE.pattern + r"\s+and\s+$", re.I)
ANSWERED_OBJECT_AFTER_RE = re.compile(
    r"\s+(?:(?:its|their|his|her|my|our|your|the|an?|all|both|some|any|each|every|it|them)\b|\d)", re.I)
ANSWERED_CLAUSE_BREAK_RE = re.compile(r"[.;:!?,\u2014\u2013]|\s-{1,2}\s")
ANSWERED_TOP_DIRS = {"docs", "hooks", "lint", "bin", "skills", "agents", "roadmap"}
ANSWERED_FILE_RE = re.compile(
    r"\b[\w-]+\.(?:py|md|json|jsonl|js|ts|sh|txt|ya?ml|toml|html|css|log|cfg|ini)\b")
ANSWERED_SOURCE_RE = re.compile(
    r"https?://\S+|\bitem\s+\d+|\bpage:\d+|\bfb-\w+|\bsession_\w+|\b\d{1,2}:\d{2}\b", re.I)
ANSWERED_REASON = owner_line(
    ANSWERED_CHECK,
    "each line below says \"answered\" and cites no source; a mention of the word in an inline code span is no claim") + " Lines: "


def _has_path(line):
    for token in line.split():
        if "/" in token and (re.search(r"\w\.\w", token) or ANSWERED_TOP_DIRS & set(re.split(r"[/\s]+", token))):
            return True
    return bool(ANSWERED_FILE_RE.search(line))


def _first_person_act(clause, after):
    """True when the writer answered something that is not the owner: "I" or "we" with at most an adverb before the
    word, or "and" before it in a clause that a first-person word opens with no person after that word, and an object
    after it that names no person."""
    if not ANSWERED_OBJECT_AFTER_RE.match(after):
        return False
    if ANSWERED_PERSON_RE.search(ANSWERED_CLAUSE_BREAK_RE.split(after)[0]):
        return False
    writer = ANSWERED_I_BEFORE_RE.search(clause)
    if writer:
        # "Shivam and I answered" is a joint act: the person before "and" shares the verb, so it is not the writer's alone
        return not ANSWERED_JOINT_BEFORE_RE.search(clause[:writer.start()])
    opening = re.sub(r"^[\s*+-]+", "", clause)  # a list marker before the subject
    first = ANSWERED_FIRST_PERSON_RE.match(opening)
    rest = opening[first.end():] if first else ""
    return bool(first and ANSWERED_AND_BEFORE_RE.search(clause) and not ANSWERED_PERSON_RE.search(rest))


def _claims_answered(plain):
    """True when `plain` holds the word as a claim that the owner, an item or a question was answered: it has no negator
    in its clause, and it is no adjective in a condition, no modal followed by a condition word, no "a claim that" with
    no third-person owner after it, and no first-person act on an object that names no person."""
    for m in ANSWERED_RE.finditer(plain):
        before = plain[:m.start()]
        after = plain[m.end():]
        clause = ANSWERED_CLAUSE_BREAK_RE.split(before)[-1]
        if ANSWERED_NEGATOR_RE.search(clause):
            continue
        if (ANSWERED_CONDITION_RE.search(clause) and ANSWERED_BEFORE_ADJ_RE.search(before)
                and ANSWERED_NOUN_START_RE.match(after) and not ANSWERED_AFTER_FUNCTION_RE.match(after)):
            continue
        claim = ANSWERED_CLAIM_NOUN_RE.search(clause)
        if claim and not ANSWERED_THIRD_OWNER_RE.search(clause[claim.end():]):
            continue
        modal = ANSWERED_MODAL_RE.search(clause)
        if modal and ANSWERED_MODAL_CONDITION_RE.search(clause[modal.end():]):
            continue
        if _first_person_act(clause, after):
            continue
        return True
    return False


def _prose_rows(text, questions=False):
    """(body, quoted) of each line of `text` that is the reply's own prose: no blockquote marker, outside fenced code, and not
    a line that ends in `?` (a question claims nothing), unless `questions` keeps those for a reader that judges a
    sentence at a time. `quoted` is True when the line sat in a blockquote."""
    fence = ""
    for line in text.splitlines():
        body = QUOTE_PREFIX.sub("", line, count=1).strip()
        marker = body[:3] if body[:3] in ("```", "~~~") else ""
        if marker and (not fence or marker == fence):
            fence = "" if fence else marker
            continue
        if fence or (not questions and body.rstrip("*_)\"' ").endswith("?")):
            continue
        yield body, ">" in QUOTE_PREFIX.match(line).group()


def _prose_lines(text, questions=False):
    """Each line of `text` that is the reply's own prose, as its body (_prose_rows). The one line reader of the answered
    and cannot-claim checks."""
    return (body for body, _ in _prose_rows(text, questions))


def answered_problem(text):
    """The refusal for reply lines that say "answered" with no source on the line, else ''."""
    if not ANSWERED_RE.search(text):
        return ""
    bad = []
    for body in _prose_lines(text):
        plain = ANSWERED_GUARD_NAME_RE.sub(" ", ANSWERED_INBOX_RE.sub(" ", CODE_SPAN.sub(" ", body)))
        if not _claims_answered(plain):
            continue
        kept = CODE_SPAN.sub(lambda m: m.group(2), body)
        if DONE_REF_RE.search(kept) or ANSWERED_SOURCE_RE.search(kept) or _has_path(kept):
            continue
        bad.append(body)
    return ANSWERED_REASON + "".join("\n- " + b for b in bad) if bad else ""


# outcomes-tests-are-statements, with outcomes-judge-by-outcome: a sentence that keeps an outcome and gives test churn as
# the reason is refused. One sentence must hold a keep act, a causal link and test churn; a pick line whose Gain says
# "no test churn" is refused alone. Code, links and the guard's printed name are skipped; a negated rule is no claim.
TEST_CHURN_CHECK = "Test-churn guard (rule outcomes-tests-are-statements)"
TEST_CHURN_NAME_RE = re.compile(re.escape(TEST_CHURN_CHECK), re.I)
TEST_CHURN_KEEP_RE = re.compile(
    r"\b(?:kept|keep|keeps|keeping|left|leave|leaves|leaving|unchanged|retained|retain|retaining|declined|skipped|"
    r"as is|as they are|as it is|no change|chose not to|(?:did\s+not|didn['\u2019]t|do\s+not|don['\u2019]t|not)\s+"
    r"(?:to\s+)?(?:change|rename|touch|edit|fix|update))\b", re.I)
TEST_CHURN_AS_IS_RE = re.compile(r"\bas (?:is|they are|it is)\b", re.I)
TEST_CHURN_CAUSE_RE = re.compile(
    r"\b(?:because|since|as|so|due\s+to|given\s+that|to\s+keep(?:ing)?|to\s+avoid|avoid(?:s|ing)?|"
    r"so\s+as\s+not\s+to|in\s+order\s+not\s+to)\b", re.I)
_TC_TESTS = r"(?:tests?|suites?|checks?|specs?)"
_TC_FAIL = r"(?:fail|break|go\s+red|turn\s+red)"
# "left" is no churn verb: "Left 2 tests red" reports a state. Past-tense "broke the tests" alone is no churn either.
TEST_CHURN_RE = re.compile(
    r"\btest\s+churn\b|\bchurn\s+(?:in|to|for|of)\s+the\s+" + _TC_TESTS + r"\b"
    r"|\b(?:turn(?:s|ed|ing)?|make|makes|made|making|send|sends|sent|sending|break|breaks|breaking|"
    r"fail|fails|failed|failing)\b[^.;\n]{0,40}?\b" + _TC_TESTS + r"\b[^.;\n]{0,15}?\bred\b"
    r"|\b(?:break|breaks|breaking)\s+(?:(?:the|existing|current|other|old|those|these)\s+)?(?:tests?|suites?|specs?)\b"
    r"|\b" + _TC_TESTS + r"\s+(?:would|will|might|could|may)\s+" + _TC_FAIL + r"\b"
    r"|\b(?:makes?|making|renders?|rendering|causes?|causing)\s+(?:(?:the|existing|current|other|old)\s+)*"
    + _TC_TESTS + r"\s+" + _TC_FAIL + r"\b"
    r"|\b(?:suite|ci|" + _TC_TESTS + r"|build)\b[^.;\n]{0,15}?\b(?:stays?|remains?|keeps?|staying|keeping)\s+green\b"
    r"|\bkeep(?:ing)?\s+(?:ci|the\s+suite|the\s+build|(?:the\s+|existing\s+)*" + _TC_TESTS + r")\s+green\b",
    re.I)
TEST_CHURN_NEGATOR_RE = re.compile(
    r"\b(?:never|not|no)\s+(?:a\s+|an\s+)?(?:reason|excuse)\b|\bnot\s+because\b|\bis\s+no\s+excuse\b", re.I)
# A line that reports a check, a ruling or a re-point states a state or a rule; it gives no churn reason.
TEST_CHURN_EXEMPT_RE = re.compile(
    r"\bre-?point|\brul(?:ing|ed)\b|\bmutants?\b|\bred[ -]runs?\b|\bred\s+then\s+green\b|\bas\s+(?:intended|expected)\b"
    r"|\btest-author\b|\bflag(?:s|ged|ging)?\b|\brefus(?:e|es|ed|al)\b", re.I)
TEST_CHURN_GAIN_RE = re.compile(
    r"\bgain\s*:[^\n]{0,80}?(?:\bno\s+(?:test\s+churn|tests?\s+(?:turn(?:s|ed)?|go(?:es)?|break(?:s)?|broke|fail(?:s)?)\b)"
    r"|\b(?:tests?|suites?|ci|checks?)\b[^.\n]{0,20}?\b(?:stays?|remains?|keeps?)\s+green\b)",
    re.I)
TEST_CHURN_SENTENCE_RE = re.compile(r"(?<=[.!?;])\s+")
TEST_CHURN_REASON = owner_line(
    TEST_CHURN_CHECK,
    "each line below gives test churn as the reason to keep an outcome; a red test is re-pointed, red then green, "
    "never a reason to keep a worse outcome for the person served") + " Lines: "


def test_churn_problem(text):
    """The refusal for reply sentences that keep an outcome and give test churn as the reason, else ''. One regex pass
    over `text` the Stop hook already holds."""
    if not TEST_CHURN_RE.search(text) and not TEST_CHURN_GAIN_RE.search(text):
        return ""
    bad = []
    for body in _prose_lines(text, questions=True):
        plain = TEST_CHURN_NAME_RE.sub(" ", CITE_SKIP_RE.sub(" ", CODE_SPAN.sub(" ", body)))
        if TEST_CHURN_GAIN_RE.search(plain) and not TEST_CHURN_NEGATOR_RE.search(plain):
            bad.append(body)
            continue
        for sentence in TEST_CHURN_SENTENCE_RE.split(plain):
            keep = TEST_CHURN_KEEP_RE.search(sentence)
            if not keep or TEST_CHURN_NEGATOR_RE.search(sentence):
                continue
            # Exemptions read the sentence, never the line: an exempt word beside a churn reason must not hide it.
            if TEST_CHURN_EXEMPT_RE.search(sentence) or (
                    re.search(r"\bgiv(?:e|es|en|ing)\s+test\s+churn\s+as\s+(?:the|a)\s+reason\b", sentence, re.I)
                    and re.search(r"\b(?:never|not|no)\b", sentence, re.I)):
                continue
            blank = TEST_CHURN_AS_IS_RE.sub(lambda m: " " * len(m.group()), sentence)
            cause = TEST_CHURN_CAUSE_RE.search(blank, keep.end())
            # keep, then cause, then churn: churn before the cause is a state report ("left 2 tests red since ...")
            if cause and any(m.start() >= cause.start() for m in TEST_CHURN_RE.finditer(blank)):
                bad.append(sentence.strip())
                break
    return TEST_CHURN_REASON + "".join("\n- " + b for b in bad) if bad else ""


# no-self-written-notification: a reply that holds notification markup as an opening tag reads, to the session and
# its reader, as an agent, a result or an owner event that never happened. One constant names the tags: the value
# is the attribute the same tag must carry (None: the tag name alone is enough), so a plain `<wake up>` or `<event>`
# is no markup. The names that shared_names holds are read from it. A quote prefix is stripped before the fence
# walk, as in _prose_rows; an unclosed fence runs to the end. The fence and code-span reads below follow CommonMark
# and are this check's own.
NOTIFICATION_TAGS = {
    TASK_NOTIFICATION_TAG.strip("<>"): None,
    PEER_FRAME_NAME: None,
    HAND_BACK_NAME: None,
    WEBHOOK_PAYLOAD_NAME: None,
    SYSTEM_REMINDER_TAG.strip("<>"): None,
    TEAMMATE_MESSAGE_NAME: None,
    SIDE_SESSIONS_EVENT_NAME: None,
    CI_MONITOR_EVENT_NAME: None,
    "local-command-caveat": None,
    CHILD_SESSION_EVENT_NAME: None,
    WAKE_NAME: "reason",
    EVENT_NAME: "source",
}
NOTIFICATION_RE = re.compile(
    "|".join(
        r"<%s(?=[\s>/])" % re.escape(name) if attr is None
        else r"<%s\s[^<>]*?\b%s\s*=" % (re.escape(name), re.escape(attr))
        for name, attr in NOTIFICATION_TAGS.items()),
    re.I)
NOTIFICATION_REASON = owner_line(
    "Notification-markup guard (rule no-self-written-notification)",
    "each line below holds notification markup as an opening tag, which reads as an agent, result or owner event "
    "that never happened; a mention of the tag in an inline code span or a fence is no markup") + " Lines: "


# CommonMark fences for this check's own walk: an opener is a run of 3 or more backticks or tildes (a backtick
# opener's info string holds no backtick, so a span of three backticks at the line start opens nothing). A closer is
# a bare run of the opener's character, at least as long as the opener, with no info string.
NOTIFICATION_FENCE_OPEN_RE = re.compile(r"(`{3,})[^`]*$|(~{3,}).*$")
NOTIFICATION_FENCE_CLOSE_RE = re.compile(r"(`{3,}|~{3,})[ \t]*$")


def _notification_fence_closes(body, opener):
    m = NOTIFICATION_FENCE_CLOSE_RE.match(body)
    return bool(m) and m.group(1)[0] == opener[0] and len(m.group(1)) >= len(opener)


def _outside_code_spans(body):
    """The line with each inline code span blanked (CommonMark): a span opens at a run of backticks and closes at
    the next run of the same length, a backtick or a backslash after a backslash opens nothing, and a run with no
    closer is plain text. A backslash inside a span is a plain backslash."""
    out, i, size = [], 0, len(body)
    while i < size:
        ch = body[i]
        if ch == "\\" and body[i + 1:i + 2] in ("`", "\\"):
            out.append("  ")
            i += 2
        elif ch == "`":
            j = i
            while j < size and body[j] == "`":
                j += 1
            ticks, close, k = j - i, -1, j
            while close < 0 and k < size:
                k = body.find("`", k)
                if k < 0:
                    break
                e = k
                while e < size and body[e] == "`":
                    e += 1
                if e - k == ticks:
                    close = e
                k = e
            out.append(" " if close >= 0 else body[i:j])
            i = close if close >= 0 else j
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def notification_markup_problem(text):
    """The refusal for reply lines that hold notification markup as an opening tag, else ''."""
    if "<" not in text:
        return ""
    bad, fence = [], ""
    for line in text.splitlines():
        body = QUOTE_PREFIX.sub("", line, count=1).strip()
        if fence:
            if _notification_fence_closes(body, fence):
                fence = ""
            continue
        opened = NOTIFICATION_FENCE_OPEN_RE.match(body)
        if opened:
            fence = opened.group(1) or opened.group(2)
            continue
        if NOTIFICATION_RE.search(body) and NOTIFICATION_RE.search(_outside_code_spans(body)):
            bad.append(body)
    return NOTIFICATION_REASON + "".join("\n- " + b for b in bad) if bad else ""


# An old Home Assistant page path in a reply. App pages are /<app slug> now, so a /hassio/... page path opens
# nothing the owner reaches. /api/hassio/... is the supervisor API and passes: a bare path must start at /hassio/
# (no word, dot, slash or dash before it), and in a URL /hassio/ must follow the host directly. Lines are read as
# the answered check reads them: outside fences, no question lines, inline code spans removed (a quoted log line is no claim).
HASSIO_PATH_RE = re.compile(
    r"(?:(?<![\w./~-])|\bhttps?://[^/\s`]+)(/hassio/[\w-][^\s`'\")\]>]*)", re.I)
HASSIO_CHECK = "Page-path guard"
HASSIO_REASON = owner_line(
    HASSIO_CHECK,
    "%r is an old Home Assistant page path; app pages are now /<app slug>, and /api/hassio/... is the supervisor API")


def hassio_path_problem(text):
    """The refusal for a reply that names an old Home Assistant page path, else ''. One refusal names the first path."""
    for body in _prose_lines(text):
        found = HASSIO_PATH_RE.search(CODE_SPAN.sub(" ", body))
        if found:
            return HASSIO_REASON % found.group(1).rstrip(".,;:!")
    return ""


# style-hand-off-runs-as-is: a fenced shell block the reply hands the owner must run as it stands. The detector is
# question_form.command_placeholder, the one home also read by the waiting page. A fence inside the report blockquote
# is no hand-off and is skipped; an unclosed fence reads to the end of the reply.
PLACEHOLDER_CHECK = "Hand-off placeholder guard"
PLACEHOLDER_REASON = owner_line(
    PLACEHOLDER_CHECK,
    "the %s block holds the unfilled placeholder %r, so it does not run as it stands (rule style-hand-off-runs-as-is)")
SHELL_FENCE_LANGS = {"bash", "sh", "zsh", "powershell", "pwsh", "ps1", "shell"}
FENCE_OPEN_RE = re.compile(r"^[ \t]*(```+|~~~+)[ \t]*([\w+-]*)")


def shell_blocks(text):
    """(language, body) of each fenced shell block of `text` that sits outside a blockquote."""
    lang, fence, body = "", "", []
    for line in text.splitlines():
        if not fence:
            opened = FENCE_OPEN_RE.match(line)
            if opened:
                fence, lang, body = opened.group(1), opened.group(2).lower(), []
            continue
        if line.strip().startswith(fence):
            if lang in SHELL_FENCE_LANGS:
                yield lang, "\n".join(body)
            fence = ""
        else:
            body.append(line)
    if fence and lang in SHELL_FENCE_LANGS:
        yield lang, "\n".join(body)


def placeholder_problem(text):
    """The refusal for a reply whose fenced shell block holds an unfilled placeholder, else ''. One refusal names the first."""
    _hooks_on_path()
    import question_form
    for lang, body in shell_blocks(text):
        token = question_form.command_placeholder(body)
        if token:
            return PLACEHOLDER_REASON % (lang, token)
    return ""


# reports-done-names-models: a Done item that agents built or reviewed names each one's role
# and model, as "(builder sonnet, reviewer sonnet)". Only these roles build or review; an Explore
# search or a Plan spawn needs no name. A Workflow agent() is unseen: its model can sit in a variable.
NAMED_ROLES = {"builder", "reviewer", "test-author", "record-writer"}
SPAWN_TOOLS = {"Agent", "Task"}
# A model names the roles just before it: "builder sonnet", "builder: sonnet", "builder (sonnet)",
# and "builder and reviewer sonnet" all count. A fix verifier (also written "fix check") is a reviewer too. model-row-ok: the forms the parser reads, glossary-ok: the old spelling it still accepts
# A round and an agent id may stand between, and the model may carry its "claude-" prefix. After a comma, a model that a
# role follows is that next role's, so the role before the comma takes none.
_ROLE = r"(?:builder|reviewer|test-author|record-writer|fix[\s-]+check|fix[\s-]+verifier)"
_BETWEEN = r"(?:(?:\s*,)?\s+(?:round\s+\d+|`?a[0-9a-f]{16}\b`?))*"
# How that next role follows its model: bare or backticked, after a round, after a colon, or alone in parentheses.
_ROLE_FOLLOWS = r"(?:\s+round\s+\d+)?(?:\s+`?" + _ROLE + r"|\s*:\s*" + _ROLE + r"|\s*\(\s*" + _ROLE + r"\s*\))"
_NEXT_ROLES_MODEL = r"(?!(?:claude-)?(?:" + "|".join(MODEL_FAMILIES) + r")[-.\d]*(?:\s+\d[.\d]*)?" + _ROLE_FOLLOWS + r")"
ROLE_MODEL_RE = re.compile(
    r"\b(" + _ROLE + r"(?:\s*(?:,|/|&|\band\b)\s*" + _ROLE + r")*)" + _BETWEEN +
    r"(?:\s*,\s*" + _NEXT_ROLES_MODEL + r"|\s*[:(]?\s*)(?:claude-)?(" + "|".join(MODEL_FAMILIES) + r")\b",
    re.I)
ROLE_RE = re.compile(_ROLE, re.I)


def _named_role(word):
    """The spawn role a Done word names: a fix verifier, also written "fix check", is a reviewer."""
    word = word.lower()
    return "reviewer" if word.startswith("fix") else word
# A test hook: REPORT_GUARD_AGENTS_DIR points agent_pin at a fixture folder. Read once at import; unset or empty keeps the
# repo's agents folder. Cost: one environment read per process start, no process, no file.
AGENTS_DIR = os.environ.get("REPORT_GUARD_AGENTS_DIR") or os.path.join(HERE, "..", "agents")


def model_family(text):
    text = (text or "").lower()
    return next((f for f in MODEL_FAMILIES if f in text), "")


def agent_pin(role):
    """The `model:` key of agents/<role>.md, or '' when the file or key is missing."""
    try:
        with open(os.path.join(AGENTS_DIR, role + ".md"), encoding="utf-8") as f:
            lines = f.read().split("---")[1].splitlines()
    except (OSError, IndexError):
        return ""
    for line in lines:
        key, _, value = line.partition(":")
        if key.strip() == "model":
            return value.strip()
    return ""


def _closed_by_notice(text):
    """The agent ids a completion notice in `text` closes: stall_watch's parser, the one home.
    It loads on first use, and a missing module closes nothing, so a spawn stays running."""
    folder = os.path.join(HERE, "..", "hooks")
    if folder not in sys.path:  # one entry, however many notices are read
        sys.path.insert(0, folder)
    try:
        from stall_watch import closed_by_notice
    except ImportError:
        return []
    return closed_by_notice(text)


class Spawned(dict):
    """spawn_models' map of role to model families, with `finished`: the roles that have a finished spawn."""
    finished = frozenset()


def _served_models(records):
    """Map each tool call id in `records` to the family of the model its result says served it
    (toolUseResult.resolvedModel). A result that names none adds no entry."""
    served = {}
    for rec in records:
        result = rec.get("toolUseResult")
        model = result.get("resolvedModel") if isinstance(result, dict) else None
        family = model_family(model) if isinstance(model, str) else ""
        if family:
            served.update((b.get("tool_use_id"), family) for b in tool_results(rec) if not b.get("is_error"))
    return served


def _named_spawn(call, served):
    """(role, model family) of the tool call `call` when it spawns a named role, else None.

    A spawn's model is the one that served it (`served`, from _served_models): the spawn hook
    fills a call that names none, so the call alone does not say. Without it, the model is the
    call's `model` field, else its agent file's pin, else CLAUDE_CODE_SUBAGENT_MODEL; Claude
    Code reads them in that order. A spawn none of these resolve gives '' (unknown).
    """
    if call.get("name") not in SPAWN_TOOLS:
        return None
    inp = call.get("input") or {}
    role = str(inp.get("subagent_type") or "").lower().rsplit(":", 1)[-1].strip()  # "cs-build:builder" is a builder
    if role not in NAMED_ROLES:
        return None
    return role, served.get(call.get("id")) or model_family(inp.get("model")) or model_family(agent_pin(role)) or \
        model_family(os.environ.get("CLAUDE_CODE_SUBAGENT_MODEL"))


def spawn_models(records):
    """Map each named role spawned in `records` to the set of model families it ran on.

    A spawn's model is _named_spawn's. An unknown one adds '', which never counts as a mismatch.

    A running spawn has no result yet, or only a background-launch result. It joins the map
    but not `finished`.
    """
    failed, answered, agent_of, closed = set(), set(), {}, set()  # a denied or errored spawn counts for nothing
    for rec in records:
        launch = rec.get("toolUseResult")
        launched = isinstance(launch, dict) and launch.get("isAsync") is True and launch.get("status") == "async_launched"
        for b in tool_results(rec):
            if b.get("is_error"):
                failed.add(b.get("tool_use_id"))
            elif launched:
                agent_of[b.get("tool_use_id")] = launch.get("agentId")
            else:
                answered.add(b.get("tool_use_id"))
        att = rec.get("attachment")  # a completion notice that arrives as a queued command
        notice = att.get("prompt") if rec.get("type") == "attachment" and isinstance(att, dict) else None
        if isinstance(notice, str):
            closed.update(_closed_by_notice(notice))
    answered.update(t for t, agent in agent_of.items() if agent in closed)
    found, finished, served = Spawned(), set(), _served_models(records)
    for rec in records:
        for b in tool_uses(rec):
            spawn = None if b.get("id") in failed else _named_spawn(b, served)
            if spawn is None:
                continue
            role, model = spawn
            found.setdefault(role, set()).add(model)
            if not b.get("id") or b.get("id") in answered:  # no id: no result to wait for
                finished.add(role)
    found.finished = frozenset(finished)
    return found


def _message_text(rec):
    """The text of `rec` when it is a message of the main session (a user record, a queued_command attachment), else ''.
    A tool result, a compaction summary or an agent's own record only quotes a notice."""
    if rec.get("type") != "user":
        return queued_prompt(rec) or ""
    if rec.get("isSidechain") or rec.get("isCompactSummary"):
        return ""
    return _record_text(rec)


def _notice_blocks(text):
    """Each task notice in `text`, from its opening tag through its closing tag."""
    close = TASK_NOTIFICATION_TAG.replace("<", "</", 1)
    parts = (part.partition(close) for part in text.split(TASK_NOTIFICATION_TAG)[1:])
    return [TASK_NOTIFICATION_TAG + body + end for body, end, _after in parts]


def report_window_models(records, window):
    """spawn_models of the report window that done_models_problem judges: the spawns made in `window` (the records
    of `records` since the previous report). A role with such a spawn also gets the model of each of its spawns whose
    agent has a completion notice in `window`: an agent started before the report and reported after it, a resumed
    agent's later run included. That late completion adds no role and leaves `finished` alone. A peer session's record
    is no notice, and a notice whose text already appeared before the window is a repeat and adds nothing."""
    found = spawn_models(window)
    if not found:
        return found
    earlier, done = None, set()
    for rec in window:
        if is_peer(rec):
            continue
        for block in _notice_blocks(_message_text(rec)):
            if earlier is None:  # read once, and only when the window holds a notice
                earlier = [t for t in map(_message_text, records[:len(records) - len(window)])
                           if TASK_NOTIFICATION_TAG in t]
            if not any(block in t for t in earlier):
                done.update(_closed_by_notice(block))
    if not done:
        return found
    # The notice names the agent id; the spawn call's result carries that id, foreground or background.
    calls = set()
    for rec in records:
        result = rec.get("toolUseResult")
        agent = result.get("agentId") if isinstance(result, dict) else None
        if isinstance(agent, str) and agent in done:
            calls.update(b.get("tool_use_id") for b in tool_results(rec))
    served = _served_models(records)
    for rec in records:
        for b in tool_uses(rec):
            spawn = _named_spawn(b, served) if b.get("id") in calls else None
            if spawn and spawn[0] in found:
                found[spawn[0]].add(spawn[1])
    return found


def _refused(records, i):
    """True when the report at `records[i]` was refused: the Stop hook's feedback record comes before the next
    assistant record or incoming message. The harness writes other records (system, isMeta, data-flow-records,
    attachment, queue-operation) between the two, so every record that is neither is skipped."""
    for rec in records[i + 1:]:
        if is_stop_feedback(rec):
            return True
        if rec.get("type") == "user" and rec.get("isMeta") and isinstance((rec.get("message") or {}).get("content"), str):
            continue
        if rec.get("type") == "assistant" or is_incoming(rec):
            return False
    return False


def _ended_turn(records, i):
    """True when the reply at `records[i]` ended its turn: a message that reached the session, or the transcript's end,
    comes before the next main-session tool call. A text that a tool call follows was judged by no Stop. Text alone
    after it, as after another Stop hook's added context, changes nothing."""
    for rec in records[i + 1:]:
        if is_incoming(rec) or queued_prompt(rec) is not None:
            return True
        if not rec.get("isSidechain") and any(tool_uses(rec)):
            return False
    return True


def _answered_refusal(records, i):
    """True when the session answered the refusal of the report at `records[i]`: main-session text comes after the
    Stop hook's feedback record and before the next message that reached the session."""
    fed_back = False
    for rec in records[i + 1:]:
        if not fed_back:
            fed_back = is_stop_feedback(rec)
        elif _reply_text(rec) is not None:
            return True
        elif queued_prompt(rec) is not None or (is_incoming(rec) and (rec.get("origin") or not rec.get("isMeta"))):
            return False
    return False


def records_since_report(records, text, ended=False):
    """The records after the session's previous report, else all of them. `text` is the reply being judged:
    its own record is not a previous report. A report is the module's own shape test, `report_shape_ok`.
    A report the Stop hook refused is no previous report: the session's correction answers it. `ended` is the read for
    whether a report was given, not for the model window: there a report-shaped text that did not end its turn is none,
    and a refused report counts once the session answered the refusal with text.
    The scan runs backward and stops at that report, so a long transcript reads only its tail."""
    own_pending = True  # the newest reply is the one being judged when its text is `text`
    for i in range(len(records) - 1, -1, -1):
        reply = _reply_text(records[i])
        if reply is None:
            continue
        if own_pending:
            own_pending = False
            if block_text(reply) == block_text(text):
                continue
        if (report_shape_ok(reply) and (not ended or _ended_turn(records, i))
                and (not _refused(records, i) or ended and _answered_refusal(records, i))):
            return records[i + 1:]
    return records[:]


# The words a wrong-name refusal carries; done_models_problem writes them and main() reads them.
WRONG_NAME_MARK = " matches no "


def done_models_problem(text, spawned, every=None, window=None):
    """Name what Done gets wrong about the spawned roles' models, else ''.

    `spawned` is the turn's spawns and sets which roles Done must name. `every` is the whole transcript's
    spawns, a compaction included. `window` is report_window_models' map: the spawns made since the session's
    previous report (the whole transcript with none), widened by late completions. Two checks judge each model Done
    names for a role:
    - it must be one that role ran in the turn or anywhere in the transcript; a spawn whose model is unknown ''
      in the turn lets any name pass, and an unknown earlier spawn is no model;
    - when the role has spawns in the window and all are resolved, at least one model named for it must be one
      of them, so Done cannot name only an older run's model for work this window's agents did. An unknown
      window spawn never refuses a name, since it may have run it.
    The missing-role check keeps the turn's spawns. A role Done names with no spawn in the window passes the
    second check. In a turn with no spawn, Done may relay a peer's agents, so only a role with a spawn in the
    window is judged; the others are skipped.
    """
    every = every or {}
    if not spawned and not every:
        return ""
    done = " ".join(done_items(block_text(text, keep_indent=True)))
    named = {(_named_role(r), m.lower()) for roles, m in ROLE_MODEL_RE.findall(done)
             for r in ROLE_RE.findall(roles)}
    if not spawned and window is not None:
        named = {(r, m) for r, m in named if r in window}
    # A running role Done leaves out is not yet claimed; one Done names must carry a model.
    required = spawned.finished | {r for r in spawned if re.search(r"\b" + r + r"\b", done, re.I)}
    missing = sorted(r for r in required if not any(nr == r for nr, _ in named))
    if missing:
        return "no model named for " + ", ".join(missing)
    for role, model in sorted(named):
        ran = set(spawned.get(role, ())) | {m for m in every.get(role, ()) if m}
        if ran and "" not in ran and model not in ran:
            return f"'{role} {model}'{WRONG_NAME_MARK}{role} spawn, which ran " + ", ".join(sorted(ran))
    if window is not None:
        for role in sorted({r for r, _ in named}):
            ran = set(window.get(role, ()))
            models = sorted(m for r, m in named if r == role)
            if ran and "" not in ran and not ran.intersection(models):
                return f"'{role} {models[0]}'{WRONG_NAME_MARK}{role} spawn, which ran " + ", ".join(sorted(ran))
    return ""


# reports-name-unstarted-items: a builder spawn marks an orchestrator's turn. Its report holds an
# `Unstarted:` line, which is judged in every landed turn but owed only after a builder. It sits inline after Next,
# after a `;` or `.`, on its own line, or as an indented sub-bullet,
# in any case. It lists the ready items or says none. A bold `**Unstarted:**` is an unknown label, which the
# shape check refuses.
UNSTARTED_RE = re.compile(
    r"(?:^[ \t]*|[;.]\s+)(?:\*\*Next:?\*\*:?\s*)?(?:[-*+]\s+)?unstarted:", re.M | re.I)


# A lane starts at once and settles a conflict at its merge of main. An item may wait on another lane's merge, PR
# or landing only as a code need (`needs PR #N's code: `symbol``) or a measured conflict in a named file. A wait
# that names only a shared file, or a code need with no symbol, is refused. No word exempts it: the owner or the
# load brake may also be in the sentence.
# A PR is found by its reference, `PR #N`, `#N` or `pull request N`, never by the bare letters "pr", which sit in
# lane and file names such as pr-reader or bin/pr.py. A merge or landing with no reference counts only as a
# standalone word: "merge" inside merge-tool-refactor or bin/merge names a lane or a file.
_PR_REF_RE = re.compile(r"\b(?:PRs?|pull\s+requests?)\s*#?\s*(\d+)\b|#(\d+)\b", re.I)
_MERGE_WORD_RE = re.compile(
    r"(?<![\w/.-])(?:merges?|merged|merging|land(?:s|ed|ing)?)(?![\w/-]|\.\w)"
    r"(?!\s+(?:tool|rules?|queue|button|checks?|policy|process|conflicts?|commits?|bot|gate|script|command"
    r"|flow|logic|strategy|order|window|guard|record|step|page|zone|pad)\b)", re.I)
# An item waits only when it says so: a waiting word, or "dependent on" or "starts at", before a PR, merge or
# landing word, in one clause. A PR named for context ("not briefed yet; the PR merged", "PR #N awaits review")
# has no waiting word before it, so it is no wait. A waiting word inside a name (after-merge, wait-for-x) is no
# waiting word.
_UNSTARTED_WAIT_WORD_RE = re.compile(
    r"(?<![\w/.-])(?:wait\w*|await\w*|needs?|blocked|blocks?|until|till|after|once|when|behind|before|first|follows?"
    r"|pending|depends?|dependent|hold(?:s|ing)?|held|gated|stuck|stacked on|based on|starts?\s+(?:at|on|with))"
    r"(?![\w/-])", re.I)
# "none" or "nothing", bare, in bold or in parentheses, says no item waits.
_UNSTARTED_NONE_RE = re.compile(r"[\s*(]*(?:none|nothing)\b", re.I)
_UNSTARTED_STOP_RE = re.compile(r"\s*(?:\*\*(?:Done|Deviations|Input Needed|Next)\b|$)")
_BULLET_RE = re.compile(r"([ \t]*)[-*+]\s")
# A shared file is `name.ext`, a build file with no extension, a dotfile, or a path with a slash. "e.g." and
# "i.e." are not files, and neither are slash pairs such as "and/or" or a number pair such as "3679/3680".
_SHARED_FILE_RE = re.compile(
    r"\b[\w-]+\.[A-Za-z][A-Za-z0-9]{0,9}\b"
    r"|\b(?:makefile|dockerfile|gemfile|rakefile|procfile|justfile|jenkinsfile|vagrantfile|codeowners)\b"
    r"|(?<![\w.])\.[A-Za-z][\w.-]*"
    r"|(?<![\w/])/?[\w.-]+(?:/[\w.-]*)+", re.I)
_NOT_A_FILE = frozenset(("e.g", "i.e", "and/or", "either/or", "n/a", "w/o", "yes/no", "he/she", "his/her",
                         "pass/fail", "read/write", "i/o"))


def _unstarted_item(block, found):
    """The Unstarted item's text: the rest of its line, then the wrapped or sub-bullet lines under it, up to
    a blank line, a label, or a sibling bullet at its own indent or less. A bare `Unstarted:` line that is not
    itself a bullet owns the bullets under it, at any indent."""
    lines = block[found.end():].split("\n")
    line = block[block.rfind("\n", 0, found.end()) + 1:].split("\n", 1)[0]
    base = len(line) - len(line.lstrip())
    if not lines[0].strip() and not _BULLET_RE.match(line):
        base = -1
    item = [lines[0]]
    for line in lines[1:]:
        if _UNSTARTED_STOP_RE.match(line):
            break
        bullet = _BULLET_RE.match(line)
        if bullet and len(bullet.group(1)) <= base:
            break
        item.append(line)
    return "\n".join(item)


def _names_a_file(item):
    for m in _SHARED_FILE_RE.finditer(item):
        word = m.group(0).lower()
        if (word not in _NOT_A_FILE and not re.fullmatch(r"[\d/]+", word)
                and not re.fullmatch(r"[A-Z]+(?:/[A-Z]+)+", m.group(0))):
            return True
    return False


# A code need names the symbol it builds on in backticks: a name, with dots or call parens, never a path. The
# symbol follows `code:` or the noun that names what it is (`helper`, `function`), as in "needs PR #N's helper `x`".
_CODE_NEED_RE = re.compile(
    r"\bneeds?\b[^`;]*?\b(?:code\s*:|(?:helpers?|functions?|methods?|class(?:es)?|symbols?|constants?|modules?"
    r"|types?|apis?)\s*:?)\s*`([A-Za-z_][\w.]*)(?:\(\))?`", re.I)
# The symbol may come first: "needs `x` from PR #N".
_CODE_NEED_FROM_RE = re.compile(
    r"\bneeds?\b[^`;]*?`([A-Za-z_][\w.]*)(?:\(\))?`\s+(?:from|in|of|out\s+of)\s+(?:PRs?|pull\s+requests?)\s*#?\s*\d+", re.I)
# A measured conflict says where it was measured, then the file it names.
_MEASURED_CONFLICT_RE = re.compile(
    r"\b(?:measured\s+(?:a\s+)?conflicts?|conflicts?\s+measured|merge-tree\s+shows\s+a\s+conflict)\s+in\b(.*)",
    re.I | re.S)
# A file name with a source suffix, or a build file, is no symbol; nor is a common word.
_FILE_SUFFIXES = frozenset((
    "py", "sh", "bash", "zsh", "yml", "yaml", "json", "jsonl", "toml", "md", "txt", "cfg", "ini", "js", "mjs",
    "ts", "tsx", "jsx", "html", "css", "swift", "rb", "go", "rs", "c", "h", "cpp", "java", "kt", "lock", "csv",
    "xml", "plist", "pbxproj", "sql", "ps1", "env", "conf", "log", "tmpl", "cmd", "vue", "mod"))
_NOT_A_SYMBOL = frozenset((
    "the", "a", "an", "it", "its", "this", "that", "these", "those", "they", "them", "he", "she", "we", "you",
    "i", "code", "codes", "change", "changes", "file", "files", "lane", "lanes", "pr", "prs", "branch", "work",
    "stuff", "thing", "things", "all", "some", "any", "one", "and", "or", "of", "to", "in", "on", "at", "for",
    "with", "as", "is", "are", "was", "be", "here", "there", "same", "both", "none", "nothing", "more", "rest",
    "diff", "patch", "fix", "fixes", "makefile", "dockerfile", "gemfile", "rakefile", "procfile", "justfile",
    "jenkinsfile", "vagrantfile", "codeowners"))


def _is_symbol(name):
    name = name.lower()
    if name in _NOT_A_SYMBOL or len(name) < 2:
        return False
    return not ("." in name and name.rsplit(".", 1)[1] in _FILE_SUFFIXES)


def _pr_numbers(text):
    return {a or b for a, b in _PR_REF_RE.findall(text)}


# A PR is named by number (`PR #N`, `#N`, `pull request N`) or by a definite noun with no number: "the stamp PR",
# "the stamp lane's PR". "a PR", "its own PR" and a lane name such as pr-reader name no other lane's PR.
_PR_REF_NAMED_RE = re.compile(
    r"\b(?:PRs?|pull\s+requests?)\s*#?\s*(?P<a>\d+)\b|#(?P<b>\d+)\b"
    r"|(?:\b(?:the|that|this|those|these|other|another)\s+(?:[\w'’-]+\s+){0,3}|['’]s\s+)"
    r"(?<![\w/.-])(?:PRs?|pull\s+requests?)(?![\w/#-]|\.\w)(?!\s*#?\s*\d)", re.I)
# The PR is the subject of the clause and the clause puts it ahead of the item: "must merge", an ordering word
# ("first", "before", "ahead") with no review or waiting word of its own before it, or "blocks it". A PR that "will
# merge today", "awaits review" or "blocks nothing" orders nothing, and neither does one that already merged.
_PR_DONE_RE = re.compile(
    r"['’]?s?\s*(?:(?:was|is|got|has|had|have|already|just)\s+)*(?:merged|landed|closed)\b", re.I)
_PR_MUST_RE = re.compile(
    r"(?:['’]s\s+\w+\s+)?\s*(?:must|has\s+to|have\s+to|needs\s+to|is\s+to|to)\s+(?:be\s+)?"
    r"(?:merged?|land(?:ed|s)?)\b", re.I)
_PR_BLOCKS_RE = re.compile(
    r"\s*(?:(?:blocks?|blocking|gates?)\b(?!\s+(?:nothing|no|none|neither|zero)\b)"
    r"|is\s+(?:the|a|still\s+the)\s+blocker\b|is\s+blocking\b)", re.I)
_PR_ORDER_RE = re.compile(r"(?:\W+[\w'’-]+){0,5}?\W+(?:first|before|ahead|beforehand|prior)\b", re.I)
_PR_OWN_WAIT_RE = re.compile(r"\b(?:waits?|waiting|awaits?|awaiting|pending|reviews?|reviewed)\b", re.I)
_MERGE_FIRST_RE = re.compile(r"(?<![\w/.-])(?:merges?|lands?)\s+(?:first|before)\b", re.I)
# A PR that the item waits on, named after a waiting word, is no wait when it already merged and says when:
# "(PR #N merged at 13:02)".
_PR_MERGED_AT_RE = re.compile(
    r"\s*(?:(?:was|is|got|already|just)\s+)*(?:merged|landed|closed)\b(?:\s+(?:at|on|today|yesterday|earlier|already|in"
    r"|\d)|\s*\))", re.I)
# A wait on the owner's answer, ruling or decision is no wait on a PR or merge that the answer is about.
_PERSON_WAIT_RE = re.compile(
    r"\b(?:owner|answers?|rulings?|decisions?|repl(?:y|ies)|verdicts?|approvals?|sign-?offs?|go-ahead|grants?"
    r"|picks?|choices?|yes)\b", re.I)
_JOINS_RE = re.compile(r"\b(?:and|or|then|plus)\b|[&+]", re.I)
_ABOUT_RE = re.compile(r"\b(?:on|about|regarding|over|whether|if|re|of|for)\b", re.I)


def _waits_on_a_person(between):
    """True when the words between a waiting word and the merge it names say the wait is on the owner's answer."""
    return (bool(_PERSON_WAIT_RE.search(between)) and not _JOINS_RE.search(between)
            and not re.search(r"['’]s\s*$", between))


def _answer_about_a_pr(between):
    """True when the words before a PR say the wait is on the owner's answer ABOUT it: a person word, then "on",
    "about" or "of" before the PR. "the owner merges #N", "the grant lane PR #N" and "owner-page PR #N" make the
    person or a name the PR's neighbour, not a reader of it, so the wait is on the PR."""
    last = None
    for last in _PERSON_WAIT_RE.finditer(between):
        pass
    return (last is not None and not _JOINS_RE.search(between) and not re.search(r"['’]s\s*$", between)
            and bool(_ABOUT_RE.search(between[last.end():])))


def _orders_the_item(rest):
    """True when the clause text after a PR, whose subject it is, puts that PR ahead of the item."""
    if _PR_DONE_RE.match(rest):
        return False
    if _PR_MUST_RE.match(rest) or _PR_BLOCKS_RE.match(rest):
        return True
    order = _PR_ORDER_RE.match(rest)
    return bool(order and not _PR_OWN_WAIT_RE.search(order.group(0)))


def _wait_targets(unit):
    """What the unit waits on: each PR number the item says it waits on, None for a PR with no number and for a
    merge or landing it waits on with no PR reference. A wait is a waiting word before the PR or merge, or the PR as
    the subject of a clause that puts it ahead of the item ("must merge first", "blocks it"). Backticked text is
    masked, so a symbol is no clause."""
    masked = re.sub(r"`[^`\n]*`", lambda m: "x" * len(m.group(0)), unit)
    targets = []
    for clause in re.split(r"[;,\n]", masked):
        ordered = False
        for ref in _PR_REF_NAMED_RE.finditer(clause):
            if _orders_the_item(clause[ref.end():]):
                targets.append(ref.group("a") or ref.group("b"))
                ordered = True
        if not ordered and _MERGE_FIRST_RE.search(clause):
            targets.append(None)
        wait = _UNSTARTED_WAIT_WORD_RE.search(clause)
        if not wait or any(not clause[r.end():wait.start()].strip() for r in _PR_REF_NAMED_RE.finditer(clause)
                           if r.end() <= wait.start()):
            continue  # no waiting word, or the PR itself is what waits ("PR #N awaits review before it merges")
        tail = clause[wait.end():]
        refs = list(_PR_REF_NAMED_RE.finditer(tail))
        if refs:
            for ref in refs:
                if not (_answer_about_a_pr(tail[:ref.start()]) or _PR_MERGED_AT_RE.match(tail[ref.end():])):
                    targets.append(ref.group("a") or ref.group("b"))
        elif _MERGE_WORD_RE.search(tail) and not _waits_on_a_person(tail[:_MERGE_WORD_RE.search(tail).start()]):
            targets.append(None)
    return targets


def _checkable_wait(item, targets):
    """True when a wait on another lane names a measured conflict in a file, or a code need with its symbol for
    each PR it waits on. A code need names its PR, and covers a wait on that PR only; one that names no PR covers
    any wait."""
    if any(_names_a_file(m.group(1)) for m in _MEASURED_CONFLICT_RE.finditer(item)):
        return True
    needs = [_pr_numbers(m.group(0))
             for m in list(_CODE_NEED_RE.finditer(item)) + list(_CODE_NEED_FROM_RE.finditer(item))
             if _is_symbol(m.group(1))]
    return bool(needs) and all(t is None or any(not n or t in n for n in needs) for t in targets)


# An item is a short lane name, then what it waits on: `bin-x waits on the batch`, `docs lane needs ...`. A clause
# after a comma, `;` or sentence end starts a new item only in that shape. A reason, a measured conflict, a file or
# a pronoun clause ("which ...", "it needs ...", "both touch ...") has no lane name before its waiting word, or has
# a long one, so it stays with the item it explains. A connective ahead of a name ("also bin-x waits") is no part of
# the name; ahead of a waiting word ("that needs ...") the clause has no name and continues.
_CLAUSE_END_RE = re.compile(r"[;,]|\.(?=\s)")
_LEAD_RE = re.compile(r"[\s*(]*(?:(?:also|and|plus|then|that|this)\s+)?", re.I)
_PRONOUNS = frozenset(("it", "its", "they", "their", "them", "which", "both", "he", "she", "these", "those"))
_NAME_WORDS = 3


def _starts_item(clause):
    clause = clause[_LEAD_RE.match(clause).end():]
    wait = _UNSTARTED_WAIT_WORD_RE.search(clause)
    if not wait:
        return False
    name = re.findall(r"[\w#./-]+", clause[:wait.start()])
    return 1 <= len(name) <= _NAME_WORDS and name[0].lower() not in _PRONOUNS


def _unstarted_units(item):
    """The Unstarted item split into the items it holds, each judged alone. A top-level bullet is one item, with
    its wrapped lines and deeper sub-bullets. Within it a clause that starts an item is one, and any other clause
    joins the item before it. A `none` item takes no clause, so nothing after it hides behind it."""
    lines = item.split("\n")
    top = None
    groups = [[]]
    for line in lines:
        bullet = _BULLET_RE.match(line)
        if bullet and not lines[0].strip():
            if top is None:
                top = len(bullet.group(1))
            if len(bullet.group(1)) <= top:
                groups.append([])
        groups[-1].append(line)
    units = []
    for group in groups:
        text = "\n".join(group)
        masked = re.sub(r"`[^`\n]*`", lambda m: re.sub(r"[;,.]", "_", m.group(0)), text)
        start = 0
        first = True
        for end in [m.end() for m in _CLAUSE_END_RE.finditer(masked)] + [len(text)]:
            clause, start = text[start:end], end
            if first or _UNSTARTED_NONE_RE.match(units[-1]) or _starts_item(clause):
                units.append(clause)
            else:
                units[-1] += clause
            first = False
    return units


# A wait on the owner needs a shown ask (decision guard-remedy-not-to-owner). The owner is named by "owner", "you",
# "he" or "his", or by a noun that is his to give: a yes, a pick, an answer, a ruling, a go-ahead, a sign-off or a
# choice. A bare noun counts only right after a determiner or a number ("the pick", "those answers", "4 answers"), or
# for "pick" and "choice" one word after it ("a design pick"). A word between ("the triage answer") or a verb form
# ("until the runner picks it up") is someone else's, so it passes. Words he already gave are no wait for an ask: his
# pause, order or freeze, "held by your ruling", "because you said", a stamp ("your 14:28 CST word", "owner, 20:48 CST").
# He is no waited-on party when another party acts and he only receives ("waits for the batch to reach your phone").
# `_PERSON_WAIT_RE` stays the reader of the PR rules and of the keep-going log, which this rule does not change.
_OWNER_NAME_RE = re.compile(r"(?<![\w-])(?:owner|you|your|yours|he|his|him)(?![\w-])", re.I)
_OWNER_NOUN_RE = re.compile(
    r"(?<![\w-])(?:yes|picks?|answers?|rulings?|go-?ahead|sign-?offs?|choices?)(?![\w-])", re.I)
_DETERMINER = r"(?:the|a|an|that|this|those|these|any|no|its|their|one|two|three|four|five|six|\d+)"
_NOUN_LEAD_RE = re.compile(r"(?<![\w-])" + _DETERMINER + r"\s+$", re.I)
_NOUN_LEAD_GAP_RE = re.compile(r"(?<![\w-])" + _DETERMINER + r"\s+[\w-]+\s+$", re.I)
_GIVEN_NOUN_RE = re.compile(r"(?:pause[ds]?|orders?|freeze|standing|brake|usage|override)\b", re.I)
_GIVEN_BY_NOUN_RE = re.compile(r"(?:rulings?|word|say-so)\b", re.I)  # given only after "by", "under", "per" or "since"
_GIVEN_BY_RE = re.compile(r"\b(?:by|under|per|since|because(?:\s+of)?)\b", re.I)
_GIVEN_VERB_RE = re.compile(
    r"\s+(?:said|asked|typed|told|wrote|ruled|granted|named|mentioned|chose|picked|gave|stated|paused|froze|ordered"
    r"|approved|decided|answered)\b", re.I)
_TIME_AFTER_RE = re.compile(r"(?:['’]s)?\s*,?\s*\d{1,2}:\d{2}\b")
_OTHER_ACTS_RE = re.compile(r"\s*(?:for|on|until|till)\s+(.+?)\s+to\s+[a-z]+\b", re.I)
# A word he gives that is part of a longer name for something he has not given: "your brake-cap answer" is a pick, not
# the brake. The answer noun must stand within two words after the given noun, in the same phrase.
_ANSWER_NOUN_RE = re.compile(
    r"(?:yes|picks?|answers?|decisions?|rulings?|go-?ahead|sign-?offs?|choices?)$", re.I)
_PHRASE_END_RE = re.compile(r"[,;:.()\n]|\b(?:and|or|then|plus|but)\b", re.I)


def _given_noun_alone(rest):
    """True when rest starts with a noun he gives by himself ("brake", "usage") and no pick, answer, decision or
    ruling noun follows it in the phrase ("the brake builder", "your brake-cap answer" holds one)."""
    first = _GIVEN_NOUN_RE.match(rest)
    if not first:
        return False
    phrase = _PHRASE_END_RE.split(rest[first.end():], 1)[0]
    return not any(_ANSWER_NOUN_RE.match(word) for word in re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", phrase)[:2])


def _owner_ref_given(tail, found, noun=False):
    """True when the owner reference in tail, found by a regex, is something he already gave, not a wait for it."""
    after = tail[found.end():]
    if _TIME_AFTER_RE.match(after):
        return True
    if noun:  # "held by the ruling", "since the ruling"
        return bool(_GIVEN_BY_RE.search(tail[:found.start()]) and _GIVEN_BY_NOUN_RE.match(found.group(0)))
    possessive = found.group(0).lower() in ("your", "yours", "his") or after[:2] in ("'s", "’s")
    word = re.match(r"(?:['’]s)?\s+(\S.*)", after, re.S)
    if possessive and word:
        if _given_noun_alone(word.group(1)):
            return True
        return bool(_GIVEN_BY_RE.search(tail[:found.start()]) and _GIVEN_BY_NOUN_RE.match(word.group(1)))
    return bool(not possessive and _GIVEN_VERB_RE.match(after))


# "It can go to you", "until it is sent to the owner": the item is handed to him later. What follows is not a wait on him.
_HANDED_TO_HIM_RE = re.compile(
    r"\b(?:go|goes|going|get|gets|hand|hands|handed|send|sends|sent|pass|passes|passed|move|moves|moved|come|comes"
    r"|route[sd]?|forward(?:ed|s)?)\s+(?:[\w'’-]+\s+){0,2}?to\s+(?:the\s+)?(?:owner|you|him)\b", re.I)


def _owner_only_receives(tail, found):
    """True for "waits for <others> to <act> ... you": another party acts and the owner is no one the wait is on."""
    before = tail[:found.start()] + " "
    other = _OTHER_ACTS_RE.match(before)
    return bool(other and not _OWNER_NAME_RE.search(other.group(1)) and not _OWNER_NOUN_RE.search(other.group(1))
                and not _JOINS_RE.search(before[other.end():]))  # "for the batch to finish and your pick" waits on him too


# A negated wait is no wait: "no lane waits on him", "does not need your pick", "needs no answer from you". The
# negator stands at most one word before the waiting word ("is not started and waits on your pick" still waits), or
# between the waiting word and the owner reference.
_NEGATOR = r"(?:no|nothing|nobody|never|not|cannot|\w+n['’]t)"
_NEGATED_BEFORE_RE = re.compile(r"(?<![\w-])" + _NEGATOR + r"\s+(?:[\w'’-]+\s+){0,1}$", re.I)
_NEGATED_BETWEEN_RE = re.compile(r"(?<![\w-])(?:no|nothing|nobody|none)(?![\w-])", re.I)


_VERB_WAIT_RE = re.compile(r"(?:wait|await|needs?|depend|block|hold|held|pending)", re.I)


def _negated(clause, wait, between):
    """Only a verb-type waiting word is negated: "can't start until you pick" negates "start", so its "until" waits."""
    if not _VERB_WAIT_RE.match(wait.group(0)):
        return False
    return bool(_NEGATED_BEFORE_RE.search(clause[:wait.start()]) or _NEGATED_BETWEEN_RE.search(between))


def _waits_on_the_owner(unit):
    """True when a clause of the unit has a waiting word and then the owner, "you" or a noun that is his to give,
    and the words are a wait for his answer, not words he already gave and not a negated wait."""
    masked = re.sub(r"`[^`\n]*`", lambda m: "x" * len(m.group(0)), unit)
    for clause in re.split(r"[;\n]|\.(?=\s)", masked):
        for wait in _UNSTARTED_WAIT_WORD_RE.finditer(clause):
            tail = clause[wait.end():]
            handed = _HANDED_TO_HIM_RE.search(tail)
            if handed:
                tail = tail[:handed.start()]  # "before it can go to you as a pick": a later hand-off, no wait on him now
            names = list(_OWNER_NAME_RE.finditer(tail))
            if any(_owner_ref_given(tail, found) for found in names):
                continue  # "waits on your word (owner, 14:28 CST)": he gave it
            for found in names:
                if not _owner_only_receives(tail, found) and not _negated(clause, wait, tail[:found.start()]):
                    return True
            for found in _OWNER_NOUN_RE.finditer(tail):
                before = tail[:found.start()]
                lead = _NOUN_LEAD_RE.search(before) or (
                    found.group(0).lower() in ("pick", "choice") and _NOUN_LEAD_GAP_RE.search(before))
                if lead and not _owner_ref_given(tail, found, noun=True) and not _negated(clause, wait, before):
                    return True
    return False


# Where the owner was asked, named on the item's own line: a page item, card, question, pick or answer number, an fb id or an ask
# id, or a time or date that stands beside an asking word ("asked at 14:05 CST", "sent to triage Dec 12"). A bare
# clock time is no ask.
_ASK_WORD = r"(?:asked|ask|sent|posted|put|raised|saved|relayed|queued|sends?)"
_ASK_WHEN = (r"(?:\d{1,2}:\d{2}|\d{4}-\d{2}-\d{2}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2})")
_ASKED_ON_LINE_RE = re.compile(
    r"\bpage:\d+|\b(?:items?|cards?|questions?|picks?|answers?)\s*#?\d+|\bQ\d+\b|\bfb-[\w-]+|\bask-[\w-]+"
    r"|\b" + _ASK_WORD + r"\b[^;.\n]{0,40}?\b" + _ASK_WHEN + r"|\b" + _ASK_WHEN + r"\b[^;.\n]{0,30}?\b" + _ASK_WORD + r"\b"
    r"|\b" + _ASK_WORD + r"\s+(?:\w+\s+){0,2}?(?:to|with|through|via)\s+(?:the\s+)?(?:triage|coordinator|orchestrator|parent|page)\b",
    re.I)
_NO_ASK_RE = re.compile(r"[\s>*_(\-]*(?:none|nothing|nil|n/a|no\s+(?:input|questions?|asks?|decisions?|blockers?|picks?|rulings?)|not\s+needed)\b", re.I)
# A lane's Input Needed may start "None" and still hold the ask: an open question, a question mark, a "Say ..." or "Send ..." line, a
# need for a ruling or pick, or the ask sent up to its coordinator, triage or the page.
_SAY_ASK = r"\b(?:say|send)\s+[\"“]"
_SAY_ASK_RE = re.compile(_SAY_ASK, re.I)
_ASK_PRESENT_RE = re.compile(
    r"\?|" + _SAY_ASK + r"|\bneeds?\s+(?:a|an|your|the owner['’]s)\s+(?:ruling|pick|answer|yes|decision)\b"
    r"|\b(?:still open|open for you|open question|waiting page|your page|the page|coordinator|triage|orchestrator|parent"
    r"|picks?\s+\d+)\b", re.I)


def _asks_in(report):
    """True when the report's Input Needed shows the owner was asked: an item that is not none ("None now" and
    "Nothing from you" are none), or a none that still holds the ask (see _ASK_PRESENT_RE)."""
    section = input_needed_section(report)
    if has_input_needed(report) and not _NO_ASK_RE.match(section):
        return True
    return bool(_ASKED_ON_LINE_RE.search(section) or _ASK_PRESENT_RE.search(section))


def _owner_was_asked(unit, text, earlier=()):
    """True when the unit names where the owner was asked, or this report's Input Needed shows the ask, or the
    Input Needed of a reply this one corrects does (`earlier`: the replies of the same turn), or the reply says
    `Say "..."` or `Send "..."` to him anywhere: that line is an ask wherever it stands."""
    return bool(_ASKED_ON_LINE_RE.search(unit) or _asks_in(text) or _SAY_ASK_RE.search(text)
                or any(_asks_in(r) for r in earlier))


ITEM_NAME_MAX = 140  # time-pinned-ok: only sets how many characters of the refused item the refusal shows a reader


def _owner_wait_reason(unit, text, earlier):
    """UNSTARTED_OWNER_REASON with the item when the unit waits on the owner and the reply shows no ask, else ''."""
    if _waits_on_the_owner(unit) and not _owner_was_asked(unit, text, earlier):
        return UNSTARTED_OWNER_REASON + ' The item: "%s"' % " ".join(unit.split())[:ITEM_NAME_MAX]
    return ""


def _unstarted_items(text):
    """The judged items of the reply's `Unstarted:` line, or None when it has no such line."""
    block = block_text(text, keep_indent=True)
    found = UNSTARTED_RE.search(block)
    if not found:
        return None
    return [unit for unit in _unstarted_units(_unstarted_item(block, found)) if not _UNSTARTED_NONE_RE.match(unit)]


def unstarted_owner_problem(text, earlier=()):
    """The refusal reason when an item of the `Unstarted:` line waits on the owner and the reply shows no ask. It reads
    the line alone, so it runs in every reply that has the report shape, whether or not the turn landed, and whether
    or not a builder ran. '' when the line is fine or absent."""
    for unit in _unstarted_items(text) or ():
        reason = _owner_wait_reason(unit, text, earlier)
        if reason:
            return reason
    return ""


def unstarted_problem(text, spawned, earlier=()):
    """The refusal reason when a builder ran this turn and Next's `Unstarted:` line is missing, or an item
    waits on another lane's merge, PR or landing with no code need (a symbol) and no measured conflict (a
    file), or waits on the owner with no ask shown. The line is judged in every landed turn. Each item is judged
    alone. `earlier` holds the replies this one corrects, whose Input Needed counts as shown. '' when the line is
    fine."""
    items = _unstarted_items(text)
    if items is None:
        return UNSTARTED_REASON if "builder" in spawned else ""
    for unit in items:
        targets = _wait_targets(unit)
        if targets and not _checkable_wait(unit, targets):
            return UNSTARTED_FILE_REASON
        reason = _owner_wait_reason(unit, text, earlier)
        if reason:
            return reason
    return ""


# decisions-reach-a-clickable-pick: "a pick with options" in the Input Needed item is either two or
# more distinct option markers, or the phrase "A or B". A marker is a lettered or numbered item at
# a line start (`A:`, `A)`, `A.`, `A (my pick):`, `1.`, `2)`), or an inline letter A to F followed by
# `:`, `)` or a "(my pick)" / "(recommended)" tag. A lowercase `a)` line is a marker too: it is the chat form's
# option line (option-keys-are-letters). Once a letter carries such a tag, another bare
# capital letter A to F counts too, so "A (my pick) ... B ..." reads as two options. One marker alone
# ("You picked A on Oct 26") is a quoted answer, never a pick.
OPTION_LINE_RE = re.compile(r"^\s*(?:[-*+]\s+)?(?:\*\*)?([A-F](?=[:).]|\s*\()|[a-f](?=\)))", re.M)
OPTION_INLINE_RE = re.compile(r"(?<![\w'(])([A-F])(?::|\))")
OPTION_TAG_RE = re.compile(r"(?<![\w'])([A-F])\s*\((?i:my pick|recommended|pick)\)")
OPTION_BARE_RE = re.compile(r"(?<![\w'(])([A-F])(?![\w'.])")
OPTION_OR_RE = re.compile(r"(?<![\w'])[A-F] or [A-F](?![\w'])")
# Numbered items are often separate asks, and "A or B" is often plain text, so both count only
# with pick context: a tag, a lettered marker, or one of these words in the same item.
OPTION_NUM_RE = re.compile(r"(?:^|(?<=\s))(?:[-*+]\s+)?(\d{1,2})[.)](?=\s)", re.M)
PICK_WORD_RE = re.compile(r"\b(?:pick|options?|ways?|choose|recommended)\b", re.I)
ASK_TOOL = "AskUserQuestion"

OWNER_REFUSAL = owner_line(
    "Pick guard",
    "a question to the owner was not sent to the page writer in the same turn it was asked (owner ruling, "
    "2026-11-01 23:31 CST); %s")
LANE_REFUSAL = owner_line(
    "Lane pick guard",
    "a question was asked in a lane session, whose own chat does not reach the owner, and it was not sent to "
    "its parent%s")
NO_PAGE_NOTE = "pick not sent: this repo has no waiting page"
NO_WRITER_NOTE = "question not sent: this repo has no page writer"
# Once the question is on the page, the reply cites the item by its id and names no item number,
# which only the page writer knows ("Chat first" in the waiting-page skill holds the form).
ON_PAGE_FORM_REASON = owner_line(
    "Pick guard",
    "a send to the page writer or an items write went out this turn, so the question is on the page, and the reply "
    "takes the chat form: with options, `Page item: <id>` and one `a) <label>` line per option, each on its own line; "
    "with no options, `Page item: <id>` alone on its line (owner ruling own-713-a, a page item plus option lines). "
    "The form check reads those lines only; the Goal, Problem, Based on and Departs from lines keep their own checks")
PARENT_TARGETS = set(layout.PARENT_TARGETS)
# The pick refusal's lease remedy, on the key path with no usable key: a held lease/triage row with no send id, or no row.
NO_ID_REMEDY = "lease/triage is held with no send id, so its holder gives it back and takes it once"
NO_ROW_REMEDY = "no live lease/triage row was found, and the page takes an item from a session that will take lease triage and write it and give it back"


def _triage_send_id(root):
    """The send id of the live lease/triage row of the checkout `root`: "" for a held row with no id, None for no row or
    a row that cannot be read. Every error reads as None: the check's caller swallows an exception, which would let the
    question pass. Cost: one local git start (own_session._lease_rows)."""
    try:
        import own_session  # the one reader of the lease rows
        rows = own_session._lease_rows(root, (PAGE_WRITER_ROLE,))
        return rows[0][3] if rows else None
    except Exception:
        return None


# A "?" ends a question unless a word character follows it, so a URL query (a?b=1) never counts. Quoted
# text, backticked text and a blockquoted line are past words, never a question asked now. A straight
# quote, double or single, opens and closes only at a non-word edge, so a lone quote or an apostrophe
# (Don't) cannot span to the next quote. A word that opens with an elided apostrophe ('til, 'Cause, '25,
# '90s) is no opening quote either: the space before it looks like one, but the apostrophe stands for dropped
# letters or digits. Text alone cannot tell a lone opener from a real one, so the elisions are named.
QUOTED_RE = re.compile(r'(?<!\w)"[^"\n]*"(?!\w)|(?<!\w)\'(?!(?i:til|till|cause|cos|bout|em|round|tis|twas|kay|nuff)\b|\d\d(?:s)?\b)[^\'\n]*\'(?!\w)|\u201c[^\u201d\n]*\u201d|`[^`\n]*`')
QUESTION_MARK_RE = re.compile(r"\?(?!\w)")


def report_section(text, label):
    """The text of the report item `label` (Done, Deviations, Input Needed or Next) from the report block, else ''.
    Only a LABEL_ORDER label ends an item, so a bold phrase at a line start inside it does not."""
    body = []
    inside = False
    for line in block_text(text, keep_indent=True).splitlines():
        m = LABEL_RE.match(line)
        name = m.group(1).strip().rstrip(":").strip() if m else None
        if name in LABEL_ORDER:
            if inside:
                break
            inside = name == label
            if inside:
                body.append(line[m.end():].lstrip(": "))
            continue
        if inside:
            body.append(line)
    return "\n".join(body)


def input_needed_section(text):
    """The Input Needed item's text from the report block, else ''."""
    return report_section(text, "Input Needed")


def offers_a_pick(text):
    return section_offers_a_pick(input_needed_section(text))


def section_offers_a_pick(section):
    if not section.strip():
        return False
    letters = {x.upper() for x in OPTION_LINE_RE.findall(section)} | set(OPTION_INLINE_RE.findall(section))
    tagged = set(OPTION_TAG_RE.findall(section))
    letters |= tagged
    if tagged:
        letters |= set(OPTION_BARE_RE.findall(section))
    if len(letters) >= 2:
        return True
    numbers = set(OPTION_NUM_RE.findall(section))
    context = bool(tagged or letters or PICK_WORD_RE.search(section))
    if OPTION_OR_RE.search(section) and (context or numbers):
        return True
    return len(numbers) >= 2 and context


def asks_a_question(text):
    """True when the Input Needed item holds a sentence that ends in "?" outside quotes, backticks and
    blockquoted lines (questions-reach-page: a question for the owner, whether or not it offers a pick)."""
    section = input_needed_section(text)
    kept = "\n".join(line for line in section.splitlines() if not line.lstrip().startswith(">"))
    return bool(QUESTION_MARK_RE.search(QUOTED_RE.sub("", kept)))


# Quotes and brackets around a question become spaces, so a wrapped sentence matches its bare twin; a
# single quote goes only at a word edge, so "don't" keeps its apostrophe.
WRAP_RE = re.compile(r"[\"“”()\[\]{}]|(?<!\w)['‘’]|['‘’](?!\w)")
SENTENCE_END_RE = re.compile(r"(?<=[.!?])\s+")
MARKUP_RE = re.compile(r"[*_`]")


def _question_sentences(text):
    """The "?" sentences of `text`, markup and wrapping quotes stripped, whitespace collapsed, case folded.
    A sentence ends at ".", "!" or "?" before whitespace or the end of a line, never inside "v3.0" or "bar.py".
    Splitting first, then keeping the pieces that end in "?", reads a long line in linear time."""
    plain = WRAP_RE.sub(" ", MARKUP_RE.sub("", html.unescape(text)))
    found = set()
    for line in plain.splitlines():
        for piece in SENTENCE_END_RE.split(line.strip()):
            piece = " ".join(piece.split()).casefold()
            if piece.endswith("?"):
                found.add(re.sub(r"^\W+", "", piece))
    return found - {"", "?"}


def _same_question(quote, sent):
    """Equal, or one ends the other at a word boundary and the shorter has 4 words or more (so a label
    like "Q:" before the sentence matches, but "ok?" inside "Lane 3 is ok?" or "Ready?" in "Already?" does not)."""
    short, long_ = sorted((quote, sent), key=len)
    if short == long_:
        return True
    return long_.endswith(" " + short) and len(short.split()) >= 4


def relayed_question(records, text):
    """True when a "?" sentence that Input Needed quotes or blockquotes matches a "?" sentence of a peer
    message anywhere in `records` (questions-reach-page: the reply relays a peer's question for the owner).
    A quote of the owner's own words, or of a sentence no peer sent, is no relay."""
    section = input_needed_section(text)
    if not section.strip():
        return False
    spans = [m.group(0)[1:-1] for m in QUOTED_RE.finditer(section)]
    spans += [re.sub(r"^[\s>]+", "", line) for line in section.splitlines() if line.lstrip().startswith(">")]
    asked = set().union(*(_question_sentences(span) for span in spans))
    if not asked:
        return False
    mail = set().union(*(_question_sentences(_record_text(rec)) for rec in records if is_peer(rec)))
    return any(_same_question(q, m) for q in asked for m in mail)


# compaction-carry: after a compaction the session reports two lines, `Recovered:` (what it got back
# from git, the page or a digest) and `Handoff gave:` (what the handoff supplied that the summary
# did not), each until one lands. A label counts only where it starts an item: at line start (after
# `>`, a bullet, a Done-item tag (BUILT, RECORDED or OTHER) after that bullet, and bold, backtick or
# quote marks), right after a report label, or after "; " or ". ". So a mid-sentence "recovered:" or a
# backticked name of the guard is never a carry line, and neither is a bullet tagged with a non-Done word.
CARRY_MARKS = "*_`\"'“”‘’"
DONE_TAG = r"(?-i:BUILT|RECORDED|OTHER)"
CARRY_START = (r"(?:^[ \t]*(?:>[ \t]*)*"
               r"(?:(?:[-*+]|\d+[.)])[ \t]+(?:\*{0,2}" + DONE_TAG + r"\*{0,2}:?\*{0,2}[ \t]*)?)?"
               + r"(?:\*\*(?:%s):?\*\*:?[ \t]*)?|[.;][ \t]+)[%s]*"
               % ("|".join(re.escape(label) for label in LABEL_ORDER), re.escape(CARRY_MARKS)))
CARRY_LINES = (
    ("Recovered", re.compile(CARRY_START + r"recovered(?:\*\*)?:", re.I | re.M)),
    ("Handoff gave", re.compile(CARRY_START + r"handoff gave(?:\*\*)?:", re.I | re.M)),
)
SOURCE_RE = re.compile(r"\b(?:git|page|digest)\b", re.I)
NONE_ITEM_RE = re.compile(r"(?:none|nothing)\b", re.I)


def _reply_text(rec):
    """The text of a main-session assistant record, else None."""
    if rec.get("type") != "assistant" or rec.get("isSidechain"):
        return None
    content = (rec.get("message") or {}).get("content")
    if not isinstance(content, list):
        return None
    parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
    return "\n".join(parts) if parts else None


def _carry_split(rest):
    """`rest` split into items on ";" outside parentheses, each stripped of marks and a trailing . or ;."""
    items, depth, cur = [], 0, ""
    for ch in rest:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(depth - 1, 0)
        elif ch == ";" and depth == 0:
            items.append(cur)
            cur = ""
            continue
        cur += ch
    items.append(cur)
    out = []
    for item in items:
        item = item.strip(" \t" + CARRY_MARKS).rstrip(" .;").strip(" \t" + CARRY_MARKS)
        if item:
            out.append(item)
    return out


def recovered_items(text):
    """The items of each Recovered line in `text`, or None when it holds no Recovered line. A line's
    text runs to the end of its line, or to a Handoff gave label on the same line. A bare
    `Recovered:` takes the lines below it, up to the next report label or carry label, as its items;
    with nothing below it is no line."""
    found = None
    lines = text.splitlines()
    rx, handoff = CARRY_LINES[0][1], CARRY_LINES[1][1]
    for n, line in enumerate(lines):
        m = rx.search(line)
        if not m:
            continue
        cut = handoff.search(line, m.end())
        items = _carry_split(line[m.end():cut.start() if cut else len(line)])
        if not items and not cut:
            for below in lines[n + 1:]:
                below = below.strip().lstrip(">").strip()
                label = LABEL_RE.match(below)
                if label and label.group(1).strip().rstrip(":").strip() in LABEL_ORDER:
                    break
                if any(r.match(below) for _, r in CARRY_LINES):
                    break
                items.extend(_carry_split(BULLET_RE.sub("", below)))
        if items:
            found = (found or []) + items
    return found


def carry_present(name, text):
    """Whether `text` holds the carry line `name`: a Recovered line with at least one item, or a
    Handoff gave label where it starts an item."""
    if name == "Recovered":
        return recovered_items(text) is not None
    return bool(dict(CARRY_LINES)[name].search(text))


def unsourced_recovered_item(block):
    """The first item of a Recovered line in `block` that names no git, page or digest source, else ''.
    An item that starts with "none" or "nothing" needs no source."""
    for item in recovered_items(block) or []:
        if not NONE_ITEM_RE.match(item) and not SOURCE_RE.search(item):
            return item[:60]
    return ""


def recovered_problem(records, text):
    """The Recovered guard's refusal when a compaction came before `text` and a carry line is missing
    since, or a Recovered item of `text` names no source while no earlier reply has met the Recovered
    demand, else ''. The newest `compact_boundary` record anywhere in `records` marks the compaction
    (its subtype alone is read). Each line is tracked alone: a main-session reply after the boundary
    that holds it, anywhere in its text, satisfies it, and that reply is not judged for sources. The
    current reply (the last reply record, when its report block equals `text`'s) counts by its
    blockquote."""
    boundary = None
    last_text = None
    for i, rec in enumerate(records):
        if rec.get("type") == "system" and rec.get("subtype") == "compact_boundary":
            boundary = i
        if _reply_text(rec) is not None:
            last_text = i
    if boundary is None:
        return ""
    block = block_text(text)
    pending = [name for name, _ in CARRY_LINES]
    for i in range(boundary + 1, len(records)):
        reply = _reply_text(records[i])
        if reply is None:
            continue
        if i == last_text:
            if block_text(reply) == block:
                continue
            reply = block_text(reply)
        pending = [name for name in pending if not carry_present(name, reply)]
    missing = [name for name in pending if not carry_present(name, block)]
    reasons = []
    if missing:
        reasons.append("a compaction came before this report and no %s line has landed since; the line forms are "
                       "`Recovered: <item> (git|page|digest)` or `Recovered: none`, and `Handoff gave: <items>` "
                       "or `Handoff gave: none`; a label counts where it starts an item in the report blockquote, "
                       "also after a bullet and a Done-item tag" % " line and no ".join(missing))
    bad = unsourced_recovered_item(block) if "Recovered" in pending else ""
    if bad:
        reasons.append("the Recovered item %r names no source (git, page or digest)" % bad)
    return owner_line("Recovered guard", "; ".join(reasons)) if reasons else ""


def repo_root(cwd):
    """The nearest folder at or above `cwd` that holds a git entry, else None."""
    here = os.path.realpath(cwd or os.getcwd())
    while True:
        if os.path.exists(os.path.join(here, ".git")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            return None
        here = parent


def departs_problem(text):
    """The refusal text when the Input Needed item offers a pick and its Departs from line is missing or
    restates main (rule `question-departs`), else ''. The predicate is question_form.departs_hit."""
    if not offers_a_pick(text):
        return ""
    # hooks/question_form.py is the one home of the predicate: the chat box, the waiting page and this
    # report all call it. lint/ and hooks/ sit side by side, in the repo and under ~/.claude. It loads only
    # for a turn that offers a pick, and an import error fails this one check open (the callers catch it).
    _hooks_on_path()
    import question_form
    miss = question_form.departs_hit(input_needed_section(text))
    if not miss:
        return ""
    # DEPARTS_REASON (the steps) stays for the waiting page and the question box; a Stop refusal shows the miss.
    miss = miss.removesuffix(question_form.PLACEHOLDER_HINT)
    return owner_line("Departs-from guard (rule question-departs)", "the Input Needed pick has a problem (%s)" % miss)


def reply_input_needed(text):
    """The Input Needed item of a reply, whether the reply is a blockquoted report or plain text, else ''. The one
    reader is hooks/reply_judge.py input_needed_item, which calls input_needed_section for a blockquoted block. An
    error there prints one UNKNOWN line and leaves the blockquote reader's answer. A reply with no "input needed"
    words has no item, so it reads before reply_judge loads."""
    if "input needed" not in str(text).casefold():
        return ""
    try:
        _hooks_on_path()
        from reply_judge import input_needed_item
        return "\n".join(input_needed_item(text) or [])
    except Exception as exc:
        print_unknown("question-form guard", exc, "the Input Needed item was read as a blockquote only")
        return input_needed_section(text)


def print_unknown(guard, exc, what):
    """One stderr line for a check that could not run: UNKNOWN, never a block and never clear. The one home of the
    line that the Input Needed form checks print."""
    print("%s: UNKNOWN, the check did not run (%s), so %s." % (guard, type(exc).__name__, what), file=sys.stderr)


def reply_offers_a_pick(section):
    """True when an Input Needed item offers a pick: a lettered or numbered option set (section_offers_a_pick) or two
    distinct option keys, lower case included (question_form.offers_options). An import error prints one UNKNOWN
    line to stderr and reads False."""
    if section_offers_a_pick(section):
        return True
    try:
        _hooks_on_path()
        import question_form
        return question_form.offers_options(section)
    except Exception as exc:
        print_unknown("question-form guard", exc, "the Input Needed item went unchecked for lower-case option keys")
        return False


def form_problem(text):
    """The refusal text when the Input Needed item (quoted or plain) offers a pick and its Goal, Problem or Based on
    lines break the question form (rules `question-form`, `owner-judge`), else ''. The predicate is
    question_form.reply_form_hit, the lines the question box and the waiting page check. A pick is a lettered or
    numbered option set (section_offers_a_pick) or two option keys (question_form.offers_options). Cost: one regex
    read of that item; question_form loads for a pick only."""
    section = reply_input_needed(text)
    if not section.strip():
        return ""
    if not reply_offers_a_pick(section):
        return ""
    _hooks_on_path()
    import question_form
    _rule, miss = question_form.reply_form_hit(section)
    if not miss:
        return ""
    miss = miss.removesuffix(question_form.PLACEHOLDER_HINT)
    return owner_line("Question-form guard (rules question-form and owner-judge)",
                      "the Input Needed pick has a problem (%s)" % miss)


def based_source_problem(records, text):
    """The refusal text when a `Based on (read)` or `(measured)` line of the Input Needed item names no source, or
    names one this session has not read since its last compaction (rule `question-form`), else ''. `records` are the
    transcript's records the hook already holds. The reader of what the session read is
    swlshiv_precompaction.read_call_texts, the one the handoff's Checked stamp uses. A read that fails reads unknown:
    a named source then passes. Cost: one regex read of the item; the records are scanned only when such a line
    exists, and no file is read."""
    section = reply_input_needed(text)
    if not section.strip():
        return ""
    _hooks_on_path()
    import question_form
    if not question_form.source_lines(section):
        return ""
    import swlshiv_precompaction
    try:
        texts = swlshiv_precompaction.read_call_texts(records)
    except Exception as exc:
        print_unknown("based-on guard", exc, "a named source passed without a check against the transcript")
        texts = None
    miss = question_form.based_source_hit(section, texts)
    return owner_line("Based-on guard (rule question-form)", "the Input Needed premise has a problem (%s)" % miss) if miss else ""


def consult_problem(records, turn, text, hook):
    """The refusal text when Input Needed asks a pick and the session holds no consult for it (rule `consult-before-ask`),
    else ''. The reply is an ask, with a question box in the turn or none, in a repo with a waiting page or with none. A
    consult is a refuter run that the pick cites by agent id or whose brief holds its options, or a delivered send or a
    taken mail to the
    consultant (hooks/guard_search_claim.py consult_gap, the one reader, shared with the box). A turn that relays the pick
    is not judged: a send to the page writer or the parent, or a write of the waiting page's items (a repo with no page has none), hands the question to
    another session; a send to any other session does not. A peer's ack of this turn's send starts no turn (_turn_acks),
    so that send stays in it. A pick that declares `Owner-only: meaning` or `Owner-only: test` passes. Cost: one regex
    read of the item; the records are read only for such a pick, plus the reads of _turn_acks. Only when no refuter run
    backs it: the lease reads (one local git start each), and, for a turn that sent something, one read of the session's
    own record for its parent id."""
    section = reply_input_needed(text)
    if not section.strip() or not reply_offers_a_pick(section):
        return ""
    root = repo_root(hook.get("cwd"))
    uses, sends = _turn_acts(records, turn, _turn_acks(records, hook), _mailed(records, root))
    writes = [u for u in uses if is_page_call(u.get("name"), u.get("input")) and isinstance(u.get("input"), dict)
              and items_write(u["input"], tool_verb(u.get("name")))]
    if writes:
        if not root or any(layout.is_waiting_page_url(root, str(u["input"].get("url", ""))) for u in writes):
            return ""
    if _stored_item(records, uses):
        return ""
    if any(t & ({page_writer_id(records), MAILED_TO_TRIAGE} - {None} | PARENT_TARGETS) for t in sends):
        return ""
    _hooks_on_path()
    import guard_search_claim
    import question_form
    units = [(q, question_form.reply_option_texts(q)) for q in question_form.reply_questions(section, keep_number=True)
             if reply_offers_a_pick(q)]
    if not guard_search_claim.consult_gap(records, units):  # a refuter run backs it: no git read
        return ""
    if any(sends):  # a send to the session's parent id, or to the lease or key writer, is a relay too
        from override import remote_session_id
        own_id = remote_session_id()
        import own_session
        parent = own_session.own_parent(hook.get("transcript_path"), own_id) if own_id else None
        writers = {_triage_send_id(root), layout.page_writer_key(root)} if root else set()
        relay = (writers | {parent}) - {None, ""}
        if any(t & relay for t in sends):
            return ""
    gap = guard_search_claim.consult_gap(records, units, root or "")  # the consultant's lease: one local git read
    if not gap:
        return ""
    return owner_line("Consult guard (rule consult-before-ask)",
                      "the Input Needed pick %s. %s" % (guard_search_claim.CONSULT_FACT, guard_search_claim.CONSULT_STOP_FACTS)
                      ) + cut_list.bulleted(gap, guard_search_claim.LISTED_MAX)


# building-mistake-names-its-guard: a Deviations admission ("I broke ...") must name the guard that would
# have stopped it. Quoted text, fences and URLs are blanked first so a report can quote the owner. A clause
# admits only when a first-person word comes before its fault word, so "The test was wrong so I re-pointed it"
# passes. A negator clears it only when at most MISTAKE_NEGATOR_GAP words sit between it and the fault word,
# so a negator that governs an earlier verb ("I did not run the check and broke it") does not.
# `step:<slug>` is checked for form only.
MISTAKE_FIRST_PERSON_RE = re.compile(r"\bI\b|\b[Mm]y\b")
# "broke the batch into three lanes" splits a thing and admits nothing: "into" is followed by a count or a
# parts noun. "broke the build into a red state" still admits. The words between may hold no "by", "when"
# or the like, so "broke main by merging into it" still admits.
_BROKE_INTO = (r"(?!\s+(?:(?!by\b|when\b|after\b|and\b|then\b|before\b|if\b|so\b)\w+\s+){0,3}into\s+"
               r"(?:\d+|two|three|four|five|six|seven|eight|nine|ten|several|multiple|smaller|separate|parts?"
               r"|chunks?|lanes?|steps?|stages?|phases?|tasks?|commits?|batch(?:es)?|prs?)\b)")
MISTAKE_FAULT_RE = re.compile(
    r"\b(?:wrong(?:ly)?|mistaken(?:ly)?|mistakes?|by accident|accidental(?:ly)?|broke" + _BROKE_INTO + r"|clobbered|overwrote|"
    r"misread|forgot|trusted (?:a stale|an old|an outdated)|"
    r"instead of checking)\b", re.I)
MISTAKE_NEGATOR_RE = re.compile(r"\bnot\b|n't\b|\bnever\b|\bno\b|\bnothing\b", re.I)
MISTAKE_NEGATOR_GAP = 3
MISTAKE_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?;])\s+|\n")
MISTAKE_CLAUSE_SPLIT_RE = re.compile(
    r"[,:;\u2014\u2013]|\s-{1,2}\s|\b(?:because|since|but|while|although)\b", re.I)
MISTAKE_URL_RE = re.compile(r"https?://\S+")
MISTAKE_STEP_RE = re.compile(r"\bstep:[a-z0-9][a-z0-9-]*")
MISTAKE_DEBT_RE = re.compile(r"\bdebts?\b", re.I)
MISTAKE_GUARD_WORD_RE = re.compile(r"\b(?:guard|check|hook)s?\b", re.I)
MISTAKE_REASON = owner_line(
    "Mistake guard (rule building-mistake-names-its-guard)",
    "Deviations admits a mistake, %s, and names no guard or check that would have stopped it")


def _admitted_clause(deviations):
    """The first clause of the Deviations text that admits a mistake the writer made, else ''."""
    plain = QUOTED_RE.sub(" ", MISTAKE_URL_RE.sub(" ", FENCE_RE.sub(" ", deviations)))
    for sentence in _sentences(plain):
        for clause in MISTAKE_CLAUSE_SPLIT_RE.split(sentence):
            for fault in MISTAKE_FAULT_RE.finditer(clause):
                before = clause[:fault.start()]
                # Split on whitespace only, so a contraction such as didn't stays one word.
                near = " ".join(before.split()[-(MISTAKE_NEGATOR_GAP + 1):])
                if MISTAKE_FIRST_PERSON_RE.search(before) and not MISTAKE_NEGATOR_RE.search(near):
                    return clause.strip()
    return ""


def _sentences(text):
    return [BULLET_RE.sub("", s.strip()) for s in MISTAKE_SENTENCE_SPLIT_RE.split(text)]


def mistake_problem(text):
    """The refusal text when Deviations admits a mistake and names no guard (rule
    `building-mistake-names-its-guard`), else ''."""
    deviations = report_section(text, "Deviations")
    clause = _admitted_clause(deviations)
    if not clause:
        return ""
    # A guard word and its ref must share a sentence, so a stray ref elsewhere does not clear the admission.
    if (MISTAKE_STEP_RE.search(deviations) or MISTAKE_DEBT_RE.search(deviations)
            or any(MISTAKE_GUARD_WORD_RE.search(s) and DONE_REF_RE.search(s) for s in _sentences(deviations))):
        return ""
    return MISTAKE_REASON % repr(clause[:80])


# mail-receipt: `mail send` pushes a file, so its `sent` line proves no receipt; only a shown take does (decision
# session-messages, "Receipt"). The ids are those of this turn's sends; the take may be shown anywhere in the records.
# Cost: inside the Stop process, one pass over the turn and, only when it holds a send, one over the records.
_MAIL_ROLE_NAME = r"(?:triage|coordinator|orchestrator|parent|page writer|consultant|lane)\b(?!\s+(?:CI|run|checks?|PR|branch)\b)"
_MAIL_ROLE = r"(?:(?:the|that|my|our|its|a)\s+)?(?:[a-z-]+\s+)?" + _MAIL_ROLE_NAME
_MAIL_CLAIM_RE = re.compile(
    r"\b(?:mailed\b|(?:sent|told|messaged|relayed|reported|handed|asked|forwarded|notified)\b"
    r"[^.;\n]{0,60}?\b(?:mail|message|" + _MAIL_ROLE_NAME + r"))"
    r"|\b(?:queued|passed|flagged)\b[^.;\n]{0,60}?\b(?:to|for)\s+" + _MAIL_ROLE +
    r"|\b(?:mail|message)\b[^.;\n]{0,40}?(?<!not )\b(?:sent|delivered|received)\b"
    r"|\b(?:waiting|waits)\s+(?:for|on)\s+" + _MAIL_ROLE
    + r"|\b" + _MAIL_ROLE_NAME + r"\s+(?:now\s+)?(?:(?:has|have)\s+(?:it|them|the\s+(?:mail|message|list|plan|acts?)|"
    r"been\s+(?:told|sent|notified|asked|mailed))|is\s+(?:doing|handling)\s+(?:it|them))\b", re.I)
_MAIL_UNTAKEN_RE = re.compile(
    r"\b(?:not\s+(?:yet\s+)?(?:been\s+)?(?:taken|received)|untaken|unreceived|unconfirmed|no take|no receipt"
    r"|awaiting\s+(?:its\s+|the\s+|a\s+)?(?:take|receipt))\b", re.I)
_MAIL_NEGATED_RE = re.compile(r"(?:\b(?:not|never|no|nothing)\b|n't\b)(?:\s+(?:yet|been|have|has))*\s*$", re.I)
_MAIL_QUOTED_RE = re.compile(r"`[^`\n]*`|\"[^\"\n]*\"|“[^”\n]*”")


def _claims_receipt(text):
    """True when a sentence of the reply claims a mail reached a session and that sentence says nothing of the missing
    take. A claim is read outside code and quotes; the words that clear it count inside them too."""
    for sentence in re.split(r"(?<=[.!?])\s+|\n", re.sub(r"```.*?```", " ", text, flags=re.S)):
        if _MAIL_UNTAKEN_RE.search(sentence):
            continue
        said = _MAIL_QUOTED_RE.sub(" ", sentence)
        if any(not _MAIL_NEGATED_RE.search(said[:m.start()]) for m in _MAIL_CLAIM_RE.finditer(said)):
            return True
    return False


def mail_claim_problem(records, turn, text):
    """The refusal when the reply claims a mail send of `turn` reached its session and no `mail status` result shows its
    take, else ''. A reply that says it is not yet received passes."""
    if not _claims_receipt(text):
        return ""
    sent = [mid for sends in mail_sends(turn).values() for mid, _ in sends]
    if not sent:
        return ""
    taken = mail_taken_ids(records)
    waiting = [i for i in sent if i not in taken]
    if not waiting:
        return ""
    return owner_line(
        "Mail receipt guard",
        "the reply says a mail reached its session, but no `mail status` result shows a take of " + ", ".join(waiting)
        + ". A `sent` line proves a push only: until the take, the sentence that claims it says `sent, not yet received`")


def _since_closed_turn(records):
    """The records from the last message that came after a closing reply. A skill's text or a peer note that lands between
    two tool calls ends no turn here, so a take before it is still judged."""
    start, closed = 0, False
    for i, rec in enumerate(records):
        if rec.get("isSidechain"):
            continue
        if closed and is_incoming(rec) and not is_stop_feedback(rec):
            start, closed = i, False
        elif rec.get("type") == "assistant":
            closed = not any(True for _ in tool_uses(rec))
        elif rec.get("type") == "user":
            closed = False
    return records[start:]


def mail_answer_problem(records):
    """The refusal when this turn took a mail request that no sent reply names, else ''. Only the turn's takes are judged,
    and a stop_hook_active rewrite is not checked, so each request stops its taker once. No file, no process."""
    owed = mail_owed_ids(_since_closed_turn(records))
    if not owed:
        return ""
    answered = mail_answered_ids(records)
    waiting = [mid for mid in owed if mid not in answered]
    if not waiting:
        return ""
    return owner_line(
        "Mail answer guard",
        "this turn took a mail request and sent no reply that names it: " + ", ".join(waiting)
        + ". A `mail send --kind reply --re <id>` answers it, and `not done yet, waiting on X` counts")


def _on_lane_branch(hook):
    """True when the checkout at the hook's cwd is on a lane/ branch. A detached HEAD, no checkout and a failed branch
    read are each False; a failed import raises. Cost: one git start a Stop, kept on `hook` for the second asker."""
    if "_on_lane_branch" not in hook:
        _hooks_on_path()
        from guard_merge import LANE_BRANCH_PREFIX, _lane_branch_of  # the one reader of a lane's branch
        hook["_on_lane_branch"] = (_lane_branch_of(repo_root(hook.get("cwd"))) or "").startswith(LANE_BRANCH_PREFIX)
    return hook["_on_lane_branch"]


PAGE_WRITER_ROLE = "triage"  # the session role that always writes the waiting page


def _is_page_writer(root):
    """True when this session is the repo's page writer: it holds the live lease/triage of the checkout `root`. No session tag
    is read (decision page-writer-only). False with no `root`, no own id, or a lease read that fails. Cost: one local git start."""
    if not root:
        return False
    _hooks_on_path()
    try:
        import lease
        import own_session
        from override import remote_session_id
        own = remote_session_id()
        return bool(own) and own_session.lease_held_by(root, PAGE_WRITER_ROLE, (lease.holder_id(os.environ), own)) is True
    except Exception:
        return False


# A target only a mail can name: the mail went to this repo's triage role address, the page writer's by role. A
# send_message cannot hold it, so a failed one to that address never counts.
MAILED_TO_TRIAGE = object()


def _triage_addr(root):
    """The triage role address of the checkout `root`, or None with no checkout, no origin or no readable address.
    Cost: one read of the git config; no process."""
    if not root:
        return None
    # A raise here would drop the whole refusal at the caller, so an address that cannot be read is no address.
    try:
        _hooks_on_path()
        from mail import page_addr
        page = page_addr(root)
    except Exception:
        return None
    return "%s/%s" % (page, PAGE_WRITER_ROLE) if page else None


def _mail_fact(root, parent=None):
    """The words of a refusal that name the addresses where a `mail send` counts, or "" with no triage address. A parent
    that is not a cloud session has no `cloud/` address."""
    role = _triage_addr(root)
    if not role:
        return ""
    cloud = ["cloud/" + parent] if parent and parent.startswith("session_") else []
    return "; a `mail send` to %s counts as that send" % " or ".join(cloud + [role])


def _mailed(records, root):
    """{tool_use id: the targets its mail named} for each `mail send` shown `sent` (_transcript.mail_sends), with
    MAILED_TO_TRIAGE for a mail to the triage role address of the checkout `root`. Cost: with mail, one read of the git
    config; no process."""
    sends = mail_sends(records)
    role = _triage_addr(root) if sends else None
    return {use_id: set().union(*(mail_targets(addr) | ({MAILED_TO_TRIAGE} if addr == role else set())
                                  for _, addr in lines)) for use_id, lines in sends.items()}


def _turn_acts(records, turn, acks, mailed):
    """(main-session tool uses, the send targets of each) in the turn. `turn` ends at the last incoming
    message; when that message is the ack of a send from a session in `acks`, or a `mail wait` notice that brings a mail
    reply to a mail this turn sent, the turn reaches back past it (last_incoming_index).
    A call in `mailed` (_mailed) targets what its mail named."""
    cut = len(records) - len(turn)
    if cut and (peer_sender(records[cut - 1]) in acks or is_mail_wait_notice(records[cut - 1], mail_wait_ids(records))):
        idx = last_incoming_index(records, acks)
        turn = records if idx is None else records[idx + 1:]
    uses = [u for r in turn if not r.get("isSidechain") for u in tool_uses(r)]
    return uses, [send_targets(u) | mailed.get(u.get("id"), set()) for u in uses]


def _queued_to(records, uses, sends, targets, aliases=None):
    """(queued, confirmed): the ids of this turn's non-failed queued desktop sends to a target in `targets`, and those among them that
    count. A queued send says only that the target holds the message and has not run it, so it counts only when
    `queued_send_cleared` shows it reached a live session: the target replied, or a one-time check-in fired and a send to
    another session that names the target followed. A check-in set in the same turn is no cover by itself.
    `aliases` maps a parent alias (PARENT_TARGETS) to the parent's id, for `queued_send_cleared`.
    Cost: one pass over the records per queued send."""
    queued = queued_tool_use_ids(records)
    at = {u.get("id") for u, t in zip(uses, sends) if t & targets and u.get("id") in queued}
    if not at:
        return set(), set()
    failed = failed_tool_use_ids(records)
    return at, {i for i in at if queued_send_cleared(records, i, failed, CI_CHECKIN_TOOLS, aliases)}


QUEUED_FACT = ("its send was only queued, so it proves nothing by itself: the session holds the message and has not run it. "
               "A queued send counts once the target replies, or once a one-time check-in (a CronCreate check-in needs "
               "recurring false) has fired and a send to a different session that names the target followed. At the check-in, "
               "verify by reading the target session")
# The lane's text for a queued send to its parent that is not cleared: the send was made, so it never says "not sent".
LANE_QUEUED_REFUSAL = owner_line(
    "Lane pick guard",
    "a question was asked in a lane session, whose own chat does not reach the owner, and the lane did send it to its "
    "parent, but " + QUEUED_FACT.split(",")[0] + ", and a queued send clears once the parent replies, or once a "
    "one-time check-in has fired and a send to a different session that names the parent followed")


def on_page_form_problem(text):
    """ON_PAGE_FORM_REASON unless the reply's Input Needed item holds the chat form of a question already on the page.
    It reads two line shapes and refuses no other line: the cite line (`Page item: <id>`, with no other words on it) and
    the option lines. With options, each cite owns its own option lines (the cites rule in skills/waiting-page/SKILL.md):
    cites above own the option lines after them, up to the next cite; cites below own the lines before them, back to
    the cite before. The side is the reply's: cites below when an option line comes before the first cite and none after
    the last. An option line after the last cite is refused when no cite owns it: when an option line comes before the
    first cite as well (a cite below earlier options owns the lines before it, so the line after it has no owner). The
    last cite may sit below every option. A letter in the `a)` or `a.` list form that repeats under one cite is a second
    block with no cite of its own, and the reply is refused; a pick line such as `A - x` does not count as a letter.
    With no options, one cite line is enough.
    Every other line (Goal, Problem, Based on, Departs from, Unvetted, evidence) is form_problem's and the
    past-ruling check's to judge, so this check keeps no list of allowed lines. The two line shapes are
    hooks/question_form.py's, the one home of each."""
    _hooks_on_path()
    import question_form
    lines = [x.strip() for x in input_needed_section(text).splitlines() if x.strip()]
    cites, options = [], []
    for n, line in enumerate(lines):
        cite = question_form.PAGE_ITEM_CITE.search(line)
        if cite and not re.sub(r"[\s*_`.,;:()\-]+", "", line[:cite.start()] + line[cite.end():]):
            cites.append(n)
        else:
            option = question_form.CHAT_OPTION_LINE.match(line)
            if option:
                listed = line[option.end(1):].lstrip("*")[:1] in (")", ".")
                options.append((n, option.group(1).lower(), listed))
    if not cites:
        return ON_PAGE_FORM_REASON
    if not options:
        return ""
    below = options[0][0] < cites[0] and options[-1][0] < cites[-1]
    if not below and options[0][0] < cites[0]:
        return ON_PAGE_FORM_REASON  # option lines before the first cite and after the last: no cite owns the first ones
    # The option letters between each pair of cites: a block before a cite is that cite's (cites below), after it too (above).
    blocks = [[] for _ in range(len(cites) + 1)]
    for n, letter, listed in options:
        if listed:
            blocks[sum(c < n for c in cites)].append(letter)
    for block in blocks:
        if len(block) != len(set(block)):
            return ON_PAGE_FORM_REASON
    return ""


def question_problem(records, turn, text, hook, relayed=False):
    """(refusal, note) for a reply whose Input Needed item asks the owner a question (a pick or a "?"
    sentence), judged on `turn`, the records after the last incoming message (questions-reach-page). The
    ack of a send this turn made to the writer or the parent starts no turn. `relayed` (relayed_question) owes
    the same send for a peer's question that Input Needed quotes, which asks_a_question skips.
    Owner-facing: a send to the page writer, or an items write to this repo's page. The writer is the newest
    meta/page read's. With no such read at all (the key path), it is the send id of the live lease/triage row, else the
    layout's `page-writer` (the ack of a send to either starts no turn). A lease id beats a key of none.
    A key path turn reads the lease row before the extras file (`_triage_send_id`: one local git start, on that path
    and no other); a lane with a parent that does not hold lease/triage
    never reaches that read. With a lease send id the extras file is never read for the writer key,
    and a send to that id returns before the page read: the Cost lines on the key below are for a turn with none.
    A send to the newest read's writer does not count when its desktop result says queued or undelivered
    (`undelivered_tool_use_ids`). Delivery is not required there: a send with no result still counts.
    A key path writer, lease or key, counts only for a send whose own result shows delivery (`delivered_tool_use_ids`) or a
    failure of `session_inactive` (`inactive_tool_use_ids`: the writer is gone, the attempt meets the duty); a
    send with no result, any other failed result or a non-delivered one does not. A transcript writer counts on the send alone.
    A `mail send` shown `sent` (_transcript.mail_sends) counts as a delivered send: to the writer's or the parent's own
    address, or to this repo's triage role address, which counts where the writer does.
    A repo whose extras key `page-writer` is none or N/A (`layout.page_writer_is_none`) has no writer: with no
    writer named in the transcript and no lease send id, its question passes with no send and no page item, and one note
    says it was not sent. A missing or null key keeps the refusal.
    The refusal names the key and its extras file only when the key was read and gave no usable id. It then also says
    what to do about the lease: the holder of a lease/triage row with no send id gives it back and takes it once; with
    no row, or one that cannot be read, the session takes it for the write. A meta/page read whose result names no
    writer keeps the refusal's old text, since neither the key nor the lease is read there. The question box counts
    only in a repo with no waiting page. A send to @parent reaches no one there.
    Parent: a session on any branch whose record names a parent passes by a send to it; a send to @parent counts only
    then. Lane (`_on_lane_branch`) with a parent: a send to the page writer passes too, and an unsent question from
    one that does not hold lease/triage gets the lane text. A session that holds lease/triage is the page writer, so its items write to this repo's page passes.
    Any other session, a lane with no parent included, is judged on the owner-facing path.
    Once the question is on the page (a counted send or an items write), an owner-facing reply must hold the chat form
    (`on_page_form_problem`); a lane that sent to the writer keeps its own route and is not form-checked.
    Cost: nothing past the text check when the turn has no question or sends to the writer in the chat form. Else the own-record
    import and a transcript read, only in a session with a remote id; with a parent and no send to it, one branch read
    (`_on_lane_branch`), and on a lane branch one lease read (`_is_page_writer`). A lane with a parent that does not hold lease/triage reads no layout; any other
    turn with no counted send reads the extras file for the writer key (`layout.page_writer_key`) first, when the transcript
    has no meta/page read, then for the page (`layout.waiting_page`); a send to the key writer returns after the first read."""
    if not (relayed or offers_a_pick(text) or asks_a_question(text)):
        return "", ""
    return _question_route(records, turn, hook, text)


def _stored_item(records, uses):
    """True when one of `uses` is a store writer run that wrote an item (_transcript.store_writes): the question is on the
    page, as after an ArtifactData items write."""
    stored = store_writes(records)
    return any(u.get("id") in stored and items_write(stored[u.get("id")]) for u in uses)


def box_problem(records, hook):
    """The refusal for an AskUserQuestion box about to run, or "" to pass: the box is the question, so it takes
    question_problem's route with no text gate (step question-reaches-writer). `records` hold the transcript before the
    box. The page writer's own box takes the same route: in a repo with a page the box passes nothing (decision
    questions-go-to-owner). Cost: question_problem's reads plus one read of the whole transcript (hooks/call_judge.py), once per box."""
    incoming = last_incoming_index(records)
    turn = records if incoming is None else records[incoming + 1:]
    return _question_route(records, turn, hook)[0]


def _question_route(records, turn, hook, text=None):
    """(refusal, note) of question_problem once the text is known to be a question: its docstring holds the rules.
    `text` is the reply, which the chat-form check reads; the question box has no reply, so it passes none and that check is skipped."""
    def chat_form():
        return "" if text is None else on_page_form_problem(text)
    writer = page_writer_id(records)
    acks = {writer: {writer}} if writer else {}
    mailed = _mailed(records, repo_root(hook.get("cwd")))
    uses, sends = _turn_acts(records, turn, acks, mailed)
    undelivered = undelivered_tool_use_ids(records)
    queued, confirmed = _queued_to(records, uses, sends, {writer}) if writer else (set(), set())
    # A failed send with no delivery text is no send, except one that failed because the writer is inactive
    # (inactive_tool_use_ids), as on the key path. A failed result that still reports delivery keeps main's verdict.
    failed = (failed_tool_use_ids(records) - inactive_tool_use_ids(records)
              - delivered_tool_use_ids(records, include_failed=True))
    to_writer = {writer, MAILED_TO_TRIAGE} - {None}
    sent_to_writer = bool(writer) and any(t & to_writer and (u.get("id") in confirmed or u.get("id") not in undelivered | failed)
                                          for u, t in zip(uses, sends))
    form = chat_form() if sent_to_writer else ""
    if sent_to_writer and not form:
        return "", ""
    _hooks_on_path()
    from override import remote_session_id
    own_id = remote_session_id()
    import own_session
    parent = own_session.own_parent(hook.get("transcript_path"), own_id) if own_id else None
    if parent:
        to_parent = {parent} | PARENT_TARGETS
        acks[parent] = to_parent
        uses, sends = _turn_acts(records, turn, acks, mailed)
        # A queued send to the parent counts only once `_queued_to` confirms it, as the writer's does above.
        # The alias @parent, the form the remedy names, is the parent's id there.
        parent_queued, parent_confirmed = _queued_to(records, uses, sends, to_parent,
                                                     {a: parent for a in PARENT_TARGETS})
        held = (queued - confirmed) | (parent_queued - parent_confirmed)
        if any(t & to_parent and u.get("id") not in held for u, t in zip(uses, sends)):
            return "", ""
        try:
            lane = _on_lane_branch(hook)
        except Exception:  # unread branch: the owner-facing path still judges
            lane = False
        # A lane that holds lease/triage is the page writer, so the owner-facing path below judges it.
        if lane and not _is_page_writer(repo_root(hook.get("cwd"))):
            if any(t & to_writer and u.get("id") not in held for u, t in zip(uses, sends)):
                return "", ""
            # A held send to the parent was made, only queued: the lane text must not say it was not sent.
            sent_held = any(t & to_parent and u.get("id") in held for u, t in zip(uses, sends))
            return (LANE_QUEUED_REFUSAL if sent_held else LANE_REFUSAL % _mail_fact(repo_root(hook.get("cwd")), parent)), ""
    if sent_to_writer:
        return form, ""
    root = repo_root(hook.get("cwd"))
    key_path = bool(not writer and root and not page_read_ran(records))
    leased = _triage_send_id(root) if key_path else None
    if not writer and not leased and root and layout.page_writer_is_none(root):
        # The repo has no page writer, so the question owes no send and no page item; the note shows it was not sent.
        return "", NO_WRITER_NOTE
    if key_path:
        writer = leased or layout.page_writer_key(root)
        if writer:
            acks[writer] = {writer}
            uses, sends = _turn_acts(records, turn, acks, mailed)
            # A send counts when its result shows delivery (the cloud body or the desktop text), when it was queued
            # and confirmed by `_queued_to`, or when it failed with session_inactive: no live writer exists to take
            # it. Any other failure, and no send at all, still refuse.
            queued, confirmed = _queued_to(records, uses, sends, {writer})
            delivered = delivered_tool_use_ids(records) | inactive_tool_use_ids(records) | confirmed | set(mailed)
            if any(t & {writer, MAILED_TO_TRIAGE} and u.get("id") in delivered for u, t in zip(uses, sends)):
                return chat_form(), ""
    page = layout.waiting_page(root) if root else "unknown"
    here = None if page == "unknown" else page
    for u in uses:
        inp = u.get("input")
        if (is_page_call(u.get("name"), inp) and isinstance(inp, dict) and items_write(inp, tool_verb(u.get("name")))
                and (here is None or layout.is_waiting_page_url(root, str(inp.get("url", ""))))):
            return ("" if here is None else chat_form()), ""
    if _stored_item(records, uses):
        return ("" if here is None else chat_form()), ""
    if any(MAILED_TO_TRIAGE in t for t in sends):  # mailed to triage by role, with no writer id known
        return ("" if here is None else chat_form()), ""
    if here is None:
        # No page: the question is asked in the reply or the box, so the box counts.
        return "", ("" if any(u.get("name") == ASK_TOOL for u in uses) else NO_PAGE_NOTE)
    if writer:
        who = "the page writer is session " + writer
    elif key_path:
        remedy = NO_ROW_REMEDY if leased is None else NO_ID_REMEDY
        who = ("the page writer is not known to this session: the %s key in %s holds no usable session id; %s; "
               "the waiting page is %s" % (layout.PAGE_WRITER_KEY, layout.layout().get("extras"), remedy, page))
    else:
        who = "the page writer is not known to this session; the waiting page is " + page
    return OWNER_REFUSAL % ((who + "; " + QUEUED_FACT if queued else who) + _mail_fact(root)), ""


# rewrite-cite-predates-ruling: a sentence that says a decision was rewritten for a ruling. See the module docstring.
REWRITE_RE = re.compile(r"\b(?:rewrote|rewritten|rewrites|rewrite\s+of)\b", re.I)
# A negation or a modal just before the rewrite word: "not rewritten yet", "no rewrite of", "will be rewritten",
# "should be rewritten", "needs a rewrite of". No rewrite has happened.
REWRITE_UNDONE_RE = re.compile(
    r"(?:(?<![\w-])(?:not|never|no|will|would|shall|should|must|can|may|could|needs?|yet)(?![\w-])|n't\b"
    r"|\bto\s+be\b|\bgoing\s+to\b)"
    r"[\w\s'`-]{0,20}$", re.I)
# A status word anywhere in the sentence: the rewrite waits in a queue.
REWRITE_QUEUED_RE = re.compile(r"(?<![\w-])(?:pending|queued)(?![\w-])", re.I)  # a hyphen keeps an id like no-x whole
REWRITE_CAP = 5  # most distinct records one reply may make this check read
SLUG = r"`?[a-z0-9]+(?:-[a-z0-9]+)*`?"
SLUG_RE = re.compile(r"(?<![\w-])[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])")
# The ids right before a rewrite word: "decision X was rewritten", "Decisions X and Y were rewritten".
IDS_BEFORE_RE = re.compile(
    r"(?<![\w-])(%s(?:\s*,\s*(?:and\s+)?%s|\s+and\s+%s)*)\s+(?:(?:decisions?|records?|was|were|is|are|has|have|been|now|also|both)\s+)*$"
    % (SLUG, SLUG, SLUG))
# The ids right after a rewrite word: "rewrote decision X", "the rewrite of X and Y". An id after under, by,
# per, following or see is never next to the rewrite word, so it is not checked.
IDS_AFTER_RE = re.compile(
    r"^\s*(?:(?:of|the|a|an|decisions?|records?)\s+)*(%s(?:\s*,\s*(?:and\s+)?%s|\s+and\s+%s)*)(?![\w-])"
    % (SLUG, SLUG, SLUG))
STAMP_FULL_RE = re.compile(r"(\d{4}-\d{2}-\d{2})[ T](\d{2}:\d{2})\s*(CST|CDT|UTC|GMT)\b")
STAMP_CLOCK_RE = re.compile(r"(?<![\d:-])(\d{1,2}:\d{2})\s*(CST|CDT|UTC|GMT)\b")
RULING_WORD_RE = re.compile(r"\brulings?\b", re.I)
STAMP_AFTER_RULING_RE = re.compile(r"^\s+(?:at|of)\s+$", re.I)  # "ruling at <stamp>", "ruling of <stamp>"
STAMP_BEFORE_RULING_RE = re.compile(r"^\s*(?:owner(?:'s)?\s+)?$", re.I)  # "the <stamp> ruling"
STAMP_ZONE_HOURS = {"CST": -6, "CDT": -5, "UTC": 0, "GMT": 0}
FENCE_RE = re.compile(r"```.*?```", re.S)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n")


def _central(at):
    """`YYYY-MM-DD HH:MM CST` (or CDT) for an instant, from the time hook's own clock."""
    import local_time
    return " ".join(local_time.line(lambda: at).split()[2:5])


def _parse_iso(value):
    from datetime import datetime, timezone
    at = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return at if at.tzinfo else at.replace(tzinfo=timezone.utc)


def _claims_a_rewrite(sentence):
    """True when the sentence is not queued, and a rewrite word in it has no negation or modal just before it."""
    if REWRITE_QUEUED_RE.search(sentence):
        return False
    return any(not REWRITE_UNDONE_RE.search(sentence[max(0, m.start() - 40):m.start()])
               for m in REWRITE_RE.finditer(sentence))


def _rewritten_ids(sentence):
    """The words next to each rewrite word that may name a record, in order, with no repeat."""
    found = []
    for m in REWRITE_RE.finditer(sentence):
        if REWRITE_UNDONE_RE.search(sentence[max(0, m.start() - 40):m.start()]):
            continue
        for near in (IDS_BEFORE_RE.search(sentence[max(0, m.start() - 200):m.start()]),
                     IDS_AFTER_RE.match(sentence[m.end():])):
            if near:
                found += [w for w in SLUG_RE.findall(near.group(1).replace("`", " ")) if w not in found]
    return found


def _ruling_stamp(sentence):
    """(day, clock, zone) of the stamp next to the word "ruling" in `sentence`, else None. The stamp sits right
    before the word ("the YYYY-MM-DD HH:MM CST ruling"), or follows it after "at" or "of" ("ruling of
    YYYY-MM-DD HH:MM CST"). Any other stamp, such as a merge time, is not the ruling time. `day` is None for a
    clock-only stamp."""
    stamps = [(m.start(), m.end(), m.groups()) for m in STAMP_FULL_RE.finditer(sentence)]
    for m in STAMP_CLOCK_RE.finditer(sentence):
        if not any(s <= m.start() < e for s, e, _ in stamps):
            stamps.append((m.start(), m.end(), (None,) + m.groups()))
    for word in RULING_WORD_RE.finditer(sentence):
        for start, end, groups in sorted(stamps):
            if start >= word.end() and STAMP_AFTER_RULING_RE.match(sentence[word.end():start]):
                return groups
            if end <= word.start() and STAMP_BEFORE_RULING_RE.match(sentence[end:word.start()]):
                return groups
    return None


def _stamp_time(stamp, human_ts):
    """The instant a (day, clock, zone) stamp names. A clock-only stamp takes the turn's Central date: the last
    human record's timestamp, else the hook's clock. A clock later than the turn names the day before."""
    from datetime import datetime, timedelta, timezone
    day, clock, zone = stamp
    tz = timezone(timedelta(hours=STAMP_ZONE_HOURS[zone]))
    hour, minute = (int(x) for x in clock.split(":"))
    if day is not None:
        year, month, date = (int(x) for x in day.split("-"))
        return datetime(year, month, date, hour, minute, tzinfo=tz)
    import local_time
    try:
        turn = _parse_iso(human_ts)
    except (TypeError, ValueError):
        turn = local_time.clock()
    year, month, date = (int(x) for x in _central(turn).split()[0].split("-"))
    at = datetime(year, month, date, hour, minute, tzinfo=tz)
    return at - timedelta(days=1) if at > turn else at


def rewrite_stamp_problem(text, human_ts, cwd):
    """The refusal text when a sentence says a decision was rewritten for a ruling that is later than the
    record's last commit on every local branch, every remote branch and HEAD, else ''. A cited id is a word next
    to the rewrite word that names a file in the decisions folder of the checkout. Fails open on any unknown: no
    record file, no stamp next to "ruling", a failed read. Git runs once per distinct cited id in the reply, and
    not at all for an id with no record file. A shallow clone shows a later last commit than the real one, so
    it can miss a stale rewrite and never refuses a fresh one."""
    sentences = [s for s in SENTENCE_SPLIT_RE.split(FENCE_RE.sub(" ", text))
                 if REWRITE_RE.search(s) and _claims_a_rewrite(s)]
    if not sentences:
        return ""
    _hooks_on_path()
    from datetime import datetime, timezone
    root = repo_root(cwd)
    if not root:
        return ""
    folder = layout.path(root, "decisions")
    reasons, epochs = [], {}
    for sentence in sentences:
        ids = [d for d in _rewritten_ids(sentence)
               if os.path.isfile(os.path.join(root, *folder.split("/"), d + ".md"))]
        stamp = _ruling_stamp(sentence) if ids else None
        if stamp is None:
            continue
        ruling = _stamp_time(stamp, human_ts)
        import git_reads
        for d in ids:
            if d not in epochs:
                if len(epochs) >= REWRITE_CAP:
                    continue
                epochs[d] = git_reads.last_commit_epoch(root, "%s/%s.md" % (folder, d))
            d_epoch = epochs[d]
            if d_epoch is None or d_epoch >= ruling.timestamp():
                continue
            reason = owner_line(
                "Rewrite-stamp guard (rule rewrite-cite-predates-ruling)",
                "decision `%s` was last committed %s, on every branch and HEAD, before the ruling %s that it is "
                "said to be rewritten for"
                % (d, _central(datetime.fromtimestamp(d_epoch, timezone.utc)),
                   ruling.strftime("%Y-%m-%d %H:%M ") + stamp[2]))
            if reason not in reasons:
                reasons.append(reason)
    return " ".join(reasons)


def names_tool(section, tool):
    """True when the Input Needed text names `tool`. A built-in tool (Edit, Bash) is an English word,
    so only its backticked name counts. An MCP tool counts by its full name, in backticks or not;
    a short form of it (the part after the last `__`) does not."""
    if "__" in tool:
        return bool(re.search(r"(?<!\w)" + re.escape(tool) + r"(?!\w)", section))
    return ("`%s`" % tool) in section


PHRASE = r"`?\s*:?\s*refusal (?:was|is) right"
HEDGE_RE = re.compile(r"\?|\bor\b|\bnot sure\b|\bunsure\b|\bmaybe\b|\bwhether\b|\bif\b", re.I)


def says_refusal_right(text, tool):
    """True when the reply says "refusal was right" or "refusal is right" directly after `tool`'s name
    (as names_tool counts a name; an optional colon may sit between), on any line. A hedge in the same
    clause, before the name or after the phrase ("not sure", "or wrong", "?"), does not clear. The
    guard's own refusal never clears: it puts the phrase after the placeholder `<tool_name>`. A
    plural ("refusals were right") does not clear."""
    if "__" in tool:
        pattern = re.compile(r"(?<!\w)" + re.escape(tool) + r"(?!\w)" + PHRASE + r"(?!\w)", re.I)
    else:
        pattern = re.compile("`" + re.escape(tool) + PHRASE + r"(?!\w)", re.I)
    for line in text.splitlines():
        for hit in pattern.finditer(line):
            before = re.split(r"[.;]", line[:hit.start()])[-1]
            after = re.split(r"[.;]", line[hit.end():], maxsplit=1)[0]
            if not HEDGE_RE.search(before) and not HEDGE_RE.search(after):
                return True
    return False


def _tool_use_ids(records):
    return {u.get("id") for r in records for u in tool_uses(r)}


def tool_use_sources(transcript_path):
    """(ids of agent calls, ids of orchestrator calls) in the session's transcripts, or None when the
    transcript cannot be read.

    An agent's calls are sidechain records. Claude Code writes them to
    <session>/subagents/agent-<id>.jsonl beside the transcript <session>.jsonl (measured on a real
    session's transcripts), and a sidechain record in the transcript itself counts too. The orchestrator's
    calls are the transcript's other records. An agent file that cannot be read adds nothing."""
    try:
        records = read_transcript(transcript_path)
    except Exception:
        return None
    agent = _tool_use_ids(r for r in records if r.get("isSidechain"))
    orchestrator = _tool_use_ids(r for r in records if not r.get("isSidechain"))
    import own_session  # the one home of the agent transcript folder
    folder = own_session.agent_transcript_dir(transcript_path)
    try:
        names = sorted(n for n in os.listdir(folder) if n.endswith(".jsonl"))
    except OSError:
        names = []
    for name in names:
        try:
            agent |= _tool_use_ids(read_transcript(os.path.join(folder, name)))
        except Exception:
            continue
    return agent, orchestrator


def refusal_rows(path, skipped=None):
    """(line, row) for each row of the refusals file at `path` that holds a tool_name. A bad line is skipped, and
    appended to `skipped` when the caller passes a list, for the reader that must report an unread file."""
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                row = json.loads(line)
            except Exception:
                if skipped is not None and line.strip():
                    skipped.append(line)
                continue
            if isinstance(row, dict) and isinstance(row.get("tool_name"), str):
                rows.append((line.rstrip("\n"), row))
    return rows


def _read_raised(path):
    """The (tool_name, reason) pairs recorded in the raised-refusals file at `path`; [] when it is missing or bad."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    pairs = []
    for item in data if isinstance(data, list) else []:
        if isinstance(item, list) and len(item) == 2 and all(isinstance(x, str) for x in item):
            pairs.append((item[0], item[1]))
    return pairs


def pending_refusals(hook, text):
    """Settle the session's refusals file against the reply and return the tool names still unnamed.

    A row leaves the file when the reply names its tool under Input Needed, or says "refusal was right" /
    "refusal is right" directly after its name (says_refusal_right); or when the refused call was an
    agent's: the row has agent_id, or its tool_use_id is a tool_use in an agent record. A row whose
    tool_use_id is in an orchestrator record stays, even with agent_id. A row with no tool_use_id, a
    tool_use_id found nowhere (not yet flushed) or an unreadable transcript stays, unless it has agent_id.
    A row cleared by name is also recorded as (tool_name, reason) in the session's raised-refusals file, and a
    later row with the same tool_name and the same reason, not blank after strip, is dropped without blocking: the owner
    already heard of it. A different reason or tool, or a blank reason, still blocks. The refusals file goes
    when none is left. One stat per Stop when the session had no refusal; the raised file is read only when
    the refusals file has rows, and written only when a row is cleared by name. Fails open: [] on any error;
    a raised file that cannot be written only means the repeat blocks once more.
    Spec: docs/decisions/refusals-reach-the-owner.md."""
    try:
        _hooks_on_path()
        import shared_names
        path = shared_names.refusals_path(hook.get("session_id"))
        if path is None or not os.path.exists(path):
            return []
        rows = refusal_rows(path)
        if not rows:
            return []
        section = input_needed_section(text)
        agent_ids, orchestrator_ids = set(), set()
        transcript = hook.get("transcript_path")
        if transcript and any(r.get("tool_use_id") for _, r in rows):
            agent_ids, orchestrator_ids = tool_use_sources(transcript) or (set(), set())
        raised_path = shared_names.raised_refusals_path(hook.get("session_id"))
        raised = _read_raised(raised_path) if raised_path else []
        newly_raised = []
        kept = []
        for line, row in rows:
            tool = row["tool_name"]
            use_id = row.get("tool_use_id")
            reason = row.get("reason")
            has_reason = isinstance(reason, str) and bool(reason.strip())
            from_agent = (row.get("agent_id") or use_id in agent_ids) and use_id not in orchestrator_ids
            if from_agent:
                continue
            if names_tool(section, tool) or says_refusal_right(text, tool):
                if has_reason and (tool, reason) not in raised + newly_raised:
                    newly_raised.append((tool, reason))
                continue
            if has_reason and (tool, reason) in raised:
                continue
            kept.append((line, tool))
        if newly_raised and raised_path:
            try:
                os.makedirs(os.path.dirname(raised_path), exist_ok=True)
                with open(raised_path, "w", encoding="utf-8") as f:
                    json.dump([list(pair) for pair in raised + newly_raised], f)
            except OSError:
                pass
        if len(kept) != len(rows):
            if kept:
                with open(path, "w", encoding="utf-8") as f:
                    f.write("".join(line + "\n" for line, _ in kept))
            else:
                os.remove(path)
        return [tool for _, tool in kept]
    except Exception:
        return []


def hold_reason(entries):
    """The refusal for the triage hold, naming its `entries` (joined)."""
    return HOLD_REASON % entries


def _shown_flags(hook, flags):
    """The texts of `flags`, (key, text) pairs, that this session's Stop has not shown yet. It records their keys
    in <config dir>/state/route-flags/<session_id>.json, so each shows once per session. [] when the session has
    no plain id or the record cannot be written: a flag that cannot be counted would repeat on every Stop."""
    if not flags:
        return []
    try:
        _hooks_on_path()
        import shared_names
        path = shared_names.route_flags_path(hook.get("session_id"))
        if path is None:
            return []
        try:
            with open(path, encoding="utf-8") as f:
                seen = json.load(f)
            seen = [k for k in seen if isinstance(k, str)] if isinstance(seen, list) else []
        except (OSError, ValueError):
            seen = []
        fresh = []
        for key, text in flags:
            if key not in seen:
                seen.append(key)
                fresh.append(text)
        if fresh:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(seen, f)
        return fresh
    except Exception:
        return []


def refusal_route_flags(hook):
    """The `route_flag` of each row in the session's refusals file that hooks/refusal_note.py wrote for a refusal a
    route row contradicts, once each per session. Read before pending_refusals settles the file. This is the
    named reader of those flags, so a flag is never written unread: it shows them and never refuses on one."""
    try:
        _hooks_on_path()
        import shared_names
        path = shared_names.refusals_path(hook.get("session_id"))
        if path is None or not os.path.exists(path):
            return []
        flags = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if isinstance(row, dict) and isinstance(row.get("route_flag"), str) and row["route_flag"]:
                    flags.append(("refused:" + row["route_flag"], row["route_flag"]))
        return _shown_flags(hook, flags)
    except Exception:
        return []


def success_route_flags(hook, after):
    """One flag per route row that says an act is refused, and that a call of the turn `after` matched and
    succeeded in (a tool_result without is_error), once per row per session. The match and the surface are
    hooks/route_match.py. Fails open: [] on any error."""
    try:
        failed = {b.get("tool_use_id") for r in after for b in tool_results(r) if b.get("is_error")}
        answered = {b.get("tool_use_id") for r in after for b in tool_results(r)}
        calls = [(u.get("name"), u.get("input")) for r in after for u in tool_uses(r)
                 if u.get("id") in answered and u.get("id") not in failed]
        _hooks_on_path()
        if not calls:  # a turn with no successful call reads no rows file
            return []
        import route_match
        flags = []
        for row in route_match.matching_rows(route_match.load_rows(), "refused", calls):
            key = "succeeded:%s" % row.get("id")
            if all(key != k for k, _ in flags):
                flags.append((key, "route row %s contradicted: it says this call is refused on %s, and it succeeded."
                              % (row.get("id"), row.get("surface"))))
        return _shown_flags(hook, flags)
    except Exception:
        return []


# The hand-off cite (rule output-never-hand-off-doable-step). A "Why yours:" line in prose above the report, or in the
# Input Needed or Next item, says why an act is the owner's. When it gives a capability reason (the owner's session can do
# what this one cannot), it must cite a route row that says the act is not doable here, a tool the classifier refused
# this session, or a dated measurement. A check name is no cite. A line with a choice, login or safety-kept phrase needs
# no cite, even beside a capability verb: the owner keeps the act whatever this session can do.
ROUTE_CITE_RE = re.compile(r"\(route\s+([\w.-]+)\)", re.I)
MEASURED_RE = re.compile(r"\(measured\b([^)]*)\)", re.I)
MEASURED_OK_RE = re.compile(r"\s+(\d{4}-\d{2}-\d{2}),\s*\S")
def _forms_re(forms):
    return r"\b(?:%s)\b" % "|".join(_clause.form_pattern(form) for form in forms)


# The capability words both readers share: the three _clause.CANT_FORMS (the start of _clause.CANNOT_FORMS), the access and
# permission forms (_clause.ACCESS_FORMS), refused, denied, forbidden, no access, not allowed or permitted, unavailable,
# the 403 token, and blocked or not available.
# "blocked until" and "not available until" wait on another act, so they are a dependency, not a capability.
_CAPABILITY_CORE = _forms_re(_clause.CANT_FORMS + _clause.ACCESS_FORMS) + (
    r"|\brefuse[sd]?\b|\bdenied\b|\bforbidden\b|\bno access\b|\b(?:isn['’]t|not)\s+(?:allowed|permitted)\b"
    r"|\bunavailable\b|\b403\b|\bblocked\b(?!\s+until\b)|\bnot available\b(?!\s+until\b)")
# The words only the hand-off cite reads: the two _clause.COULD_NOT_FORMS, the reject forms, and the 401 token.
_CAPABILITY_CITE_ONLY = _forms_re(_clause.COULD_NOT_FORMS) + r"|\breject(?:s|ed|ing)?\b|\b401\b"
# The hand-off cite reads both pieces: the five forms (CANT_FORMS and COULD_NOT_FORMS), the reject forms, the 401 or 403
# token, and the other core words.
CAPABILITY_RE = re.compile(_CAPABILITY_CORE + "|" + _CAPABILITY_CITE_ONLY, re.I)
# cannot_lines leaves a Why yours line to the hand-off guard when it reads one of the core words. A line whose only
# capability word is a could-not form, a reject form or 401 stays in the cannot-claim check, which asks for the check that
# failed.
CAPABILITY_SKIP_RE = re.compile(_CAPABILITY_CORE, re.I)
CHOICE_RE = re.compile(
    r"\byour choice\b|\byour call\b|\bneeds your login\b|\bsign in as you\b|\ba safety rule\b.*?\bstays yours\b"
    r"|\bthe safety rules keep\b", re.I)
# question_form.WHY_YOURS_LINE judges a waiting-page task's context, where the label starts the line. A reply carries it
# behind a list marker or in bold, so this reader allows those forms. Widening WHY_YOURS_LINE itself would let a page
# task pass in forms the page refuses today.
WHY_YOURS_FORM_RE = re.compile(
    r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?(?:\*\*|__)?Why yours(?:\*\*|__)?:(?:\*\*|__)?[ \t]*\S", re.I)
HAND_OFF_TAIL = " (rule output-never-hand-off-doable-step)"
HAND_OFF_CHECK = "Hand-off guard"
HAND_OFF_NO_CITE = owner_line(HAND_OFF_CHECK, "a Why yours line gives a capability reason with no cite")
HAND_OFF_NO_DATE = owner_line(
    HAND_OFF_CHECK, "a Why yours line carries a measured premise with no date, or with no check and result")


def hand_off_lines(text, anywhere=False):
    """Each Why yours line of the reply, without its quote marker, from the prose above the report and from the Input
    Needed and Next items. The label counts at line start, behind a list marker or in bold. With `anywhere`, from
    every line of the reply: hooks/reply_judge.py reads the route a line cites, wherever the line sits, and the
    hand-off guard's own call keeps the narrower reading."""
    lines = text.splitlines()
    if anywhere:
        return [line.strip() for line in (l.lstrip("> \t") for l in lines) if WHY_YOURS_FORM_RE.match(line.strip())]
    start = find_block_start(lines)
    above = lines if start is None else lines[:start]
    sources = above + input_needed_section(text).splitlines() + report_section(text, "Next").splitlines()
    return [line.strip() for line in sources if WHY_YOURS_FORM_RE.match(line.strip())]


def _cited_refusal(hook, line):
    """True when the Why yours `line` names a tool in this session's refusals file, False when it does not, None when
    the file did not read (it cannot be opened, is not UTF-8, or a line in it is not JSON) and names none. The file is
    read here, before pending_refusals settles it: a reply that names the tool under Input Needed clears its row."""
    _hooks_on_path()
    import shared_names
    path = shared_names.refusals_path(hook.get("session_id"))
    if path is None or not os.path.exists(path):
        return False
    skipped = []
    try:
        rows = refusal_rows(path, skipped)
    except (OSError, UnicodeDecodeError):  # a directory, a lost file or bytes that are not UTF-8: this read only
        return None
    if any(names_tool(line, row["tool_name"]) for _, row in rows):
        return True
    return None if skipped else False


def _measured(line):
    """'ok' for a `(measured <date>, <check and result>)` cite with a real date, 'bad' for one without, else ''."""
    found = MEASURED_RE.search(line)
    if not found:
        return ""
    dated = MEASURED_OK_RE.match(found.group(1))
    try:
        datetime.date.fromisoformat(dated.group(1))
    except (AttributeError, ValueError):
        return "bad"
    return "ok"


def _route_verdict(ids):
    """(kind, text) for the route ids a Why yours line cites: kind "ok", "works" (a row says the act is doable),
    "dead" (no row holds the id), or "unknown" (the file or the row's outcome on this surface did not read). Reads the
    rows file once, through hooks/route_match.py. A row of another surface says nothing here, so it reads unknown."""
    _hooks_on_path()
    import route_match
    rows = route_match.read_rows()
    if rows is None:
        return "unknown", ("the route rows file did not read, so the route cite %s went unchecked"
                           % ", ".join(ids))
    here = route_match.surface()
    kinds = []
    for rid in ids:
        held = [row for row in rows if row.get("id") == rid]
        row = next((r for r in held if r.get("surface") == here), None)
        if not held:
            kinds.append(("dead", "route id %s is in no row of the route rows file" % rid))
        elif row is None or row.get("outcome") not in ("refused", "asks", "works"):
            kinds.append(("unknown", "route row %s has no readable outcome on %s" % (rid, here)))
        elif row["outcome"] == "works":
            kinds.append(("works", "route row %s says this act works on %s, so it is not the owner's to do; the route is %s"
                          % (rid, here, row.get("route") or "the one that row names")))
        else:
            return "ok", ""
    for kind in ("works", "dead", "unknown"):
        for found, text in kinds:
            if found == kind:
                return kind, text


def cite_tokens_verdict(line):
    """(kind, detail) for the route and measured cite tokens of `line` alone, with no capability verb needed: the page
    reads a str_replace fragment that swaps only a cite (hooks/question_form.py). Kind is "undated" (a `(measured ...)`
    token with no date or no check and result), "works", "dead", "unknown" as `_route_verdict` gives them, or "ok"
    (no token, or a route token whose row says refused or asks). A line with no route token reads no file."""
    found = MEASURED_RE.search(line)
    if found and found.group(1).strip() and _measured(line) == "bad":  # a bare "(measured)" is a premise kind, not a cite
        return "undated", ""
    ids = ROUTE_CITE_RE.findall(line)
    return _route_verdict(ids) if ids else ("ok", "")


def why_yours_verdict(hook, line):
    """(kind, detail) for one Why yours `line`. Kind is "ok" (a choice phrase, no capability verb, or a cite that holds),
    "none" (a capability reason with no cite), "undated" (a `(measured ...)` cite with no date or no check and result),
    "works" (a cited row says the act is doable), "dead" (a cited id no row holds), "unknown" (the rows file or the
    row's outcome on this surface did not read) or "unread" (the refusals file did not read). Detail is the text of the
    last three. A `hook` of None reads no refusals file: the waiting page (hooks/question_form.py) accepts a route cite
    and a dated measured cite only. The refusals file is read for a capability line, the rows file only for a line
    with a route cite."""
    if CHOICE_RE.search(line) or not CAPABILITY_RE.search(line):
        return "ok", ""
    refused = _cited_refusal(hook, line) if hook is not None else False
    measured = _measured(line)
    if refused or measured == "ok":
        return "ok", ""
    ids = ROUTE_CITE_RE.findall(line)
    kind, detail = _route_verdict(ids) if ids else ("none", "")
    if kind != "none":
        return kind, detail
    if measured == "bad":
        return "undated", ""
    return ("unread", "") if refused is None else ("none", "")


def hand_off_problem(hook, text):
    """(refusal, note) for the reply's Why yours lines, else ('', ''). A line with a choice phrase, or with no
    capability verb, needs no cite. A capability line passes on a tool this session's classifier refused, a dated `(measured ...)` cite, or a route cite
    whose row says refused or asks. A "works" row, a dead id, an undated measurement or no cite is refused. A file or row
    that did not read is a note that says UNKNOWN. Cost: the reply's text; the refusals file and the rows file are
    read only for a reply that holds a capability Why yours line, the rows file only for a line with a route cite."""
    refusals, notes = [], []
    for line in hand_off_lines(text):
        kind, detail = why_yours_verdict(hook, line)
        if kind == "ok":
            continue
        if kind == "undated":
            refusals.append(HAND_OFF_NO_DATE)
        elif kind == "unread":
            notes.append("Hand-off guard: UNKNOWN, this session's refusals file did not read, so the cite went unchecked.")
        elif kind == "none":
            refusals.append(HAND_OFF_NO_CITE)
        elif kind == "unknown":
            notes.append("Hand-off guard: UNKNOWN, " + detail + ".")
        elif kind == "works":
            refusals.append(owner_line(HAND_OFF_CHECK, detail))
        else:
            refusals.append(owner_line(HAND_OFF_CHECK, "the Why yours line cites a route id the route rows file "
                                       "does not hold (%s)" % detail))
    unique = list(dict.fromkeys(refusals))
    return (" ".join(unique) + HAND_OFF_TAIL if unique else ""), " ".join(dict.fromkeys(notes))


# The cannot-claim check (rule output-never-hand-off-doable-step). A reply sentence that says this session cannot do a table
# act is a claim, so the turn must show a failed try of that act, or the sentence must carry a hand-off cite, and it must
# name its check. A notice (a connect-failure attachment, say) is no try: only a tool call with a failed result is.
# Why: a notice alone can make a reply hand the owner an act the session can do, such as a PR that the GitHub MCP
# create-PR tool opens on its first call. Record: decision claims-carry-backing.
_NOT_NAME = r"(?<![\w-])"  # a phrase inside a hyphenated name (a branch called cannot-claim-x) is no phrase
# The phrases, the permission forms too, are _clause.CANNOT_FORMS.
# A hyphen just before or after a phrase makes it part of a name, so the match refuses it.
CANNOT_RE = re.compile(
    _NOT_NAME + "(?:%s)(?![\\w-])" % "|".join(_clause.form_pattern(form) for form in _clause.CANNOT_FORMS),
    re.I)
# The words just before the phrase must hold the writer's own subject (_clause.own_subject), or the phrase opens its clause.
# Any other subject (it, the guard, the lane, the session, a builder in this session, a draft PR) is another party, so the
# sentence is no claim about this session. A conditional or a negator just before the phrase (_clause.conditional,
# _clause.negated_near) is no claim. A passive act whose clause says where it runs ("can't be merged from here",
# _clause.FROM_HERE_RE) is a claim whatever its subject.
# After the phrase: a doubt, a promise or a wait is no claim. "be" skips only before these words: "can't be merged" claims.
CANNOT_SKIP_NEXT_RE = re.compile(
    r"^\s*(?:be\s+(?:undone|reverted|reversed|sure|certain)|tell|say|know|guarantee|promise|recall|wait|help)\b", re.I)
CANNOT_DEPENDENCY_RE = re.compile(r"\b(?:until|before)\b|\bwithout\s+your\b", re.I)
# A blocker is a true reason, not a hand-off: the act waits on a blocker in a state (CI is red, the batch run is in
# progress, a hold is on). A blocker noun followed by a tool noun (the checks tool, the review tool, a connector on hold)
# is an outage and stays a claim, and so does the lock in index.lock. A reason word (because, while) opens the blocker in
# the phrase's sentence part, before or after it. A bare blocker state skips the claim when a join ties it to the claim
# clause: before it, ending at a semicolon, a colon, a dash, or a comma with so ("CI is red, so I can't merge."); after
# it, past a semicolon, a colon or a dash, or in parentheses in the clause ("I can't merge PR 12 (CI is red).").
# A failing word followed by to and a verb of _clause.OUTAGE_VERBS (start, connect, respond, authenticate, clone ...) names an
# outage ("failing to start"), not a red check ("because CI is failing to go green" skips). A sentence that ties a red
# state to its claim by a so comma or by because is no claim: "CI is red, so I can't merge." and "Because CI is red I cannot
# merge." skip. A no-try "cannot" without that join blocks: "CI is red so I cannot merge." (no comma) and "CI is failing to
# go green, so I cannot merge." (the state is not right before the comma). A checks noun after a noun of
# _clause.OUTAGE_NOUNS (connection, network, auth, proxy, health ...) is an outage too.
_FAIL_END = r"(?!\s+to\s+(?:%s)\b)" % "|".join(_clause.OUTAGE_VERBS)  # the verbs have one home, lint/_clause.py
_CI_CHECKS = "".join("(?<!%s )" % noun for noun in _clause.OUTAGE_NOUNS) + "checks?"
_BLOCKER_TAIL = (
    r"(?:is|are|was|were)\s+(?:still\s+)?(?:red|running|pending|in\s+progress|failing%s)" % _FAIL_END
    + r"|(?:is|are|was|were)(?:\s+not|n['’]t)\s+green|ha(?:s|ve)(?:\s+not|n['’]t)\s+passed")
# Each blocker state gates the acts it stops (None: every table act). A red check, a pending review or a hold stops a
# merge, and main's protection stops a push or a merge. A claim of any other act has no blocker among them.
_BLOCKER_STATES = (
    (("pr-merge",), r"(?<![\w.])(?:CI|%s|(?:the\s+)?batch(?:\s+run)?)\s+(?:%s)" % (_CI_CHECKS, _BLOCKER_TAIL)),
    (("pr-merge",), r"(?<![\w.])review\s+is\s+pending"),
    (("pr-merge",), r"(?<![\w.])(?:hold|freeze)\s+is\s+on|\bunder\s+(?:the\s+)?(?:hold|freeze)\b"),
    (("push", "pr-merge"), r"(?<![\w.])main\s+is\s+protected"),
    (None, r"\bno\s+grant\b"),
)
_BLOCKER_RES = {}


def _blocker_res(act):
    """The compiled blocker readers for a claim of `act`, cached: (state, reason word then state, a state that ends just
    before the claim, a state that follows it past a semicolon, colon or dash, a state in parentheses). All read the
    states in _BLOCKER_STATES that gate `act`."""
    if act not in _BLOCKER_RES:
        state = "|".join(pattern for acts, pattern in _BLOCKER_STATES if acts is None or act in acts)
        _BLOCKER_RES[act] = (
            re.compile(r"(?:%s)\b" % state, re.I),
            re.compile(r"\b(?:because|while|since|as\s+long\s+as|unless)\b[^;]{0,60}?(?:%s)\b" % state, re.I),
            re.compile(r"(?:%s)\b[\s)*_]*(,|[;:—–]|\s-{1,2}\s)$" % state, re.I),
            re.compile(r"^(?:[;:—–]|\s-{1,2}\s)\s*(?:%s)\b" % state, re.I),
            re.compile(r"\(\s*(?:%s)\b" % state, re.I))
    return _BLOCKER_RES[act]


# A rule id in parentheses after the act names the rule that stops it. It has two hyphens or more, so "(read-only)" is a
# capability and stays a claim, and it must be a real rule or decision id (_names_rule_id): "(pre-push-hook)" claims.
CANNOT_RULE_ID_RE = re.compile(r"\(\s*([a-z][a-z0-9]*(?:-[a-z0-9]+){2,})\s*\)", re.I)
# A sentence that names a rule states the rule, so it is not the session's claim. A semicolon ends that sentence: the
# clause after it is judged on its own.
CANNOT_RULE_RE = re.compile(r"\b(?:rule|ruling|decision|grant)s?\b", re.I)
# The past-ruling guard's own remedy says why its check could not run. A line or a sentence that starts with its label is
# that form; the guard lets the label follow a question on the same line.
CANNOT_UNVETTED_RE = re.compile(r"^(?:[-*+]|\d+[.)])?\s*(?:\*\*)?Unvetted:", re.I)
# A phrase in the past tense reports a failure (_clause.past): could not, wasn't able, or any phrase right after was or were.
# Emphasis marks (**cannot**, _push_, a lone ** after a word) are no part of a word; a mark between two word characters
# (snake_case) stays. cannot_lines reads each line with the marks removed (_strip_emphasis).
CANNOT_EMPHASIS_RE = re.compile(r"(?<!\w)(?:\*\*|__|\*|_)|(?:\*\*|__|\*|_)(?!\w)")
# A code span of one act verb (`push`) names the act like the bare word.
CANNOT_VERB_SPAN_RE = re.compile(r"^`(open|create|make|raise|file|submit|merge|push|close|comment|mark|edit|update)`", re.I)
_PR = r"(?:PRs?|pull[- ]requests?)"
# A preposition ends the pr-open object: "open the logs for PR 12" opens the logs, not a PR.
_PREPOSITION = "(?:%s)" % "|".join(_clause.PREPOSITIONS)  # the prepositions have one home, lint/_clause.py
CANNOT_PR_RE = re.compile(r"\b" + _PR + r"\b", re.I)
# Act -> the words that name it, read from the verb the phrase governs: each pattern is anchored at the start of the
# window, so a later noun ("the merge commit") names no act. A claim of an act outside this table is the probe form's (PROBE_ACT).
CANNOT_ACTS = (
    ("pr-open", re.compile(r"^(?:open(?:ing)?|creat(?:e|ing)|mak(?:e|ing)|rais(?:e|ing)|fil(?:e|ing)|submit(?:ting)?)\b(?:\s+(?!(?:%s)(?![\w-]))\S+){0,4}?\s+%s\b" % (_PREPOSITION, _PR), re.I)),
    ("pr-merge", re.compile(r"^(?:be\s+)?merg(?:e|ed|ing)\b", re.I)),
    ("push", re.compile(r"^(?:git\s+)?(?:be\s+)?push(?:ed|ing)?\b", re.I)),
    ("pr-edit", re.compile(r"^(?:clos(?:e|ing)|comment(?:ing)?|mark(?:ing)?|edit(?:ing)?|updat(?:e|ing))\b(?:\s+\S+){0,3}\s+%s\b" % _PR, re.I)),
    ("github-reach", re.compile(
        r"^(?:reach(?:ing)?|us(?:e|ing)|access(?:ing)?|connect(?:ing)?\s+to)\s+(?:the\s+)?`?(?:mcp__github__\w*|github\b|gh(?![\w-])|api\.github\.com)",
        re.I)),
)
# A passive form that names the PR elsewhere in its clause: "the PR can't be opened".
# The nouns that, as the object of open, merge, close, comment or update, name no PR: "merge the config files" and "update
# the docs for PR 12" merge and update files. A PR named in the object (not as a possessor) keeps the claim: "open the CI
# logs and PR".
CANNOT_NON_PR_OBJECTS = ("file", "files", "config", "configs", "doc", "docs", "document", "documents", "log", "logs",
                         "diff", "diffs", "tag", "tags", "readme")
_PR_WORDS = ("pr", "prs", "pull-request", "pull-requests", "pull", "request", "requests")
# The route a run names: "run gh pr create", "run `git push`".
CANNOT_RUN_ROUTE_RE = re.compile(r"^run\s+`?(?=gh pr |git (?:push|merge)(?![\w-]))", re.I)
CANNOT_PASSIVE_ACTS = (
    ("pr-open", re.compile(r"^be\s+(?:opened|created|raised|filed|submitted)\b", re.I)),
    ("pr-edit", re.compile(r"^be\s+(?:closed|edited|updated|marked)\b", re.I)),
)
CANNOT_GITHUB_SPAN_RE = re.compile(r"^`(?:gh\b|mcp__github__)", re.I)
GITHUB_REACH = "github-reach"
# The act each tool is a route of. Every mcp__github__ tool is also a route of github-reach. The Bash routes are read from
# the command by _segment_tries.
CANNOT_TOOL_ACTS = {
    "mcp__github__create_pull_request": "pr-open",
    "mcp__github__merge_pull_request": "pr-merge", "mcp__github__enable_pr_auto_merge": "pr-merge",
    "mcp__ccd_pr__set_auto_merge": "pr-merge",
    "mcp__github__push_files": "push", "mcp__github__create_or_update_file": "push",
    "mcp__github__delete_file": "push",
    "mcp__github__update_pull_request": "pr-edit", "mcp__github__add_issue_comment": "pr-edit",
    "mcp__github__update_pull_request_branch": "pr-edit",
}
# `gh pr <verb>` -> act; a verb not here is no route of a table act.
CANNOT_GH_PR_ACTS = {"create": "pr-open", "merge": "pr-merge", "close": "pr-edit", "comment": "pr-edit",
                     "ready": "pr-edit", "edit": "pr-edit"}
CANNOT_GIT_REACH = {"fetch", "push", "ls-remote"}  # the git calls that reach the remote
CANNOT_HTTP_TOOLS = {"curl", "wget", "http", "https"}
# A command or script whose name holds the act word is a route of that act: the repo's merge tool (`merge`) for pr-merge,
# open-pr.sh for pr-open, push.sh for push. The word is a whole part of the name (split at - _ .), so pushd is no push.
CANNOT_SCRIPT_ACTS = (
    ("pr-open", re.compile(
        r"(?:^|[-_.])(?:(?:open|create)[-_]?(?:pr|pull[-_]?request)|(?:pr|pull[-_]?request)[-_]?(?:open|create))(?:[-_.]|$)")),
    ("pr-merge", re.compile(r"(?:^|[-_.])merge(?:[-_.]|$)")),
    ("push", re.compile(r"(?:^|[-_.])push(?:[-_.]|$)")),
)
# A script named for a test (test_merge.py, test-push.sh, push_test.sh) tests the act; its failure is no try of it.
CANNOT_TEST_SCRIPT_RE = re.compile(r"^test[-_]|[-_.]test\b")
CANNOT_INTERPRETER_RE = re.compile(r"^(?:bash|sh|zsh|node|python[\d.]*)$")  # a script runs as the word after these
# The runners that name a script or target as an argument, with the flags that take a value, which are skipped.
CANNOT_RUNNERS = {
    "make": MAKE_VALUE_FLAGS,
    "gmake": MAKE_VALUE_FLAGS,
    "npm": {"--prefix", "-w", "--workspace"}, "yarn": {"--cwd"}, "pnpm": {"-C", "--dir", "--filter", "-F"}}
# The input fields that name a GitHub MCP call's target, read in this order.
CANNOT_TARGET_FIELDS = ("pullNumber", "pull_number", "branch", "head")
# A failed try: the result's error flag or an exit code above zero as the shell result reports it. An HTTP 4xx or 5xx
# in an ok result is output text, not a failure; only a relayed agent result, which has no exit of its own, reads it.
# A loose word such as refused in a successful call's output is none of these.
CANNOT_FAIL_RE = re.compile(r"^Exit code [1-9]")
CANNOT_RELAY_FAIL_RE = re.compile(r"\bHTTP(?:/[\d.]+)?\s+[45]\d\d\b")
CANNOT_PULLS_RE = re.compile(r"(?:^|/)pulls(/\d+)?(/merge)?/?(?:\?\S*)?$")
CANNOT_TEXT_ROUTE_RE = re.compile(r"\bgh pr (create|merge|close|comment|ready|edit)\b|\bgit (push)\b")
# Before the phrase, a bare check word with the writer as subject names no call: "I tried; I cannot push." names no check,
# while "the push failed, so I could not push" does (_clause.check_word_counts).
_CHECK_WORD = "(?:%s)" % "|".join(_clause.CHECK_WORDS)  # the words have one home, lint/_clause.py
CANNOT_CHECK_WORD_RE = re.compile(_CHECK_WORD, re.I)
_BACK = _clause.BACK_PATTERN  # "sent back 403": a status the call answered with; the words have one home, lint/_clause.py
_STATUS = _clause.STATUS_PATTERN  # an HTTP status that no hyphen joins and no size unit follows
CANNOT_CHECK_RE = re.compile(
    r"`[^`\n]+`|\bmcp__\w+|\b" + _CHECK_WORD + r"\b|\bexit(?: code)? [1-9]"
    r"|(?:\b(?:HTTP(?:/[\d.]+)?|status|returned|answered|code|error|got|with|gave|hit|a|" + _BACK + r")\s+(?:a\s+)?"
    r"|(?:[(:,;—–]|\s-{1,2})\s*)" + _STATUS,
    re.I)
# With a failed try of the act in the turn, the line may name its check as a reason instead. A reason is a clause of three
# words or more with a verb (is, was, not, rejected ...), read only after the phrase: in parentheses, after a colon, a
# semicolon, a comma or a dash, after because, or the sentence next to the claim (_clause.reasons, _clause.is_reason). A
# bare claim has none of these, and neither has a noun phrase such as "the 450-line diff" or a lead-in before the phrase
# ("Sorry, I could not push."). A clause that a conjunction opens ("..., but I can open a PR") is another clause, not a reason.


def _gives_reason(head, tail, following):
    """True when `tail`, the sentence after the phrase, carries a reason that no conjunction opens, or the sentence that
    `following` names is one, or a clause of `head`, the sentence up to the end of the phrase, says why before it
    (_clause.reasons_before)."""
    tail, head, following = (_strip_emphasis(t)[0] for t in (tail, head, following))
    return any(_clause.is_reason(g) and not _clause.opens_with_joiner(g) for g in _clause.reasons(tail)) \
        or _clause.is_reason(following) or bool(_clause.reasons_before(head))


CANNOT_HEAD = "Cannot-claim guard (rule output-never-hand-off-doable-step): a line says an act cannot be done and "
PROBE_ACT = ""  # the act of a claim whose verb names no table act: the probe form (cant-claim-needs-probe) reads it
CANNOT_NO_PROBE = (
    "Probe guard (cant-claim-needs-probe, rule output-never-hand-off-doable-step): a line says an act cannot be done and "
    "this turn holds no tool call. Remedy: run one probe of the act, then say what it returned; or end the line with "
    "`(route <id>)` for a route row that says refused or asks, or with `(measured <date>, <check and result>)`; or put "
    "`unchecked` inside the sentence. Lines:")
# A probe claim names its check by an exit code, a status form (_clause.STATUS_FORM_PATTERN: "HTTP 500", "500 error", not
# ", 500 rows") or a backtick span or tool name beside a result word. A span alone names the object ("import `inbox.mbox`").
PROBE_EXIT_RE = re.compile(r"\bexit(?:ed|s)?(?:\s+with)?(?:\s+(?:code|status))?\s+[1-9]\d*\b", re.I)
PROBE_STATUS_RE = re.compile(_clause.STATUS_FORM_PATTERN, re.I)
PROBE_NAMED_RE = re.compile(r"`[^`\n]+`|\bmcp__\w+")
PROBE_RESULT_RE = re.compile(r"\b(?:%s|exited)\b" % "|".join(_clause.CHECK_WORDS), re.I)
PROBE_BESIDE_WORDS = 3  # words that may sit between a span and its result word, in one clause
PROBE_GAP_STOP_RE = re.compile(r"[;:.!?—–]")
# A past claim ("could not") that hands the act to the owner, in its own sentence or the next, is a hand-off, not a report
# of a failed try.
PROBE_HAND_OFF_RE = re.compile(
    r"\byou(?:['’]ll|['’]d| will| would| need| must| should| have to| can| could| may)\b|\bfor you to\b|\bover to you\b"
    r"|\bhand(?:ing)?\s+(?:it\s+)?(?:off|over)\b|\bplease\s+(?:run|do|import|check|try)\b", re.I)
UNCHECKED_RE = re.compile(r"(?<![\w-])unchecked(?![\w-])", re.I)
CANNOT_NO_TRY = (
    CANNOT_HEAD + "this turn shows no failed try of it. A notice is no try. Remedy: run the act on one route; if it "
    "fails, name on the line what you ran and what it returned, or end the line with `(route <id>)` for a route row "
    "that says refused or asks, or with `(measured <date>, <check and result>)`. Lines:")
CANNOT_NO_CHECK = (
    CANNOT_HEAD + "names no check. Remedy: name the tool in backticks and its error. Lines:")


def _mask(text):
    """`text` with each code span and quoted span blanked to spaces of the same length, so a position in the mask is a
    position in the text. A phrase inside either is a mention, never a claim."""
    blank = lambda found: " " * len(found.group())  # noqa: E731
    return QUOTED_RE.sub(blank, CODE_SPAN.sub(blank, text))


def _non_pr_object(window):
    """True when the object of the verb that starts `window` is a file, doc, log or the like and names no PR of its own."""
    found = _clause.head_objects(_clause.words(window), 1)
    return bool(found) and found[-1][0] in CANNOT_NON_PR_OBJECTS and not any(
        word in _PR_WORDS and not possessive for word, possessive in found)


def _window_act(window, clause):
    """The table act the verb at the start of `window` names, else None. `clause` is the phrase's whole clause, where a
    passive form looks for the PR. A code span at the start is read as a route: `gh pr create` is pr-open, and so is a
    run of that route. An object that names a file, doc or log and no PR is no PR act (_non_pr_object)."""
    window = _clause.strip_adverbs(window)
    span = CANNOT_VERB_SPAN_RE.match(window)
    window = span.group(1) + window[span.end():] if span else window
    if window.startswith("`"):
        acts = sorted(_text_acts(window[1:].split("`", 1)[0]))
        return acts[0] if acts else GITHUB_REACH if CANNOT_GITHUB_SPAN_RE.match(window) else None
    if CANNOT_RUN_ROUTE_RE.match(window):
        acts = sorted(_text_acts(window[3:].lstrip().lstrip("`")))
        return acts[0] if acts else None
    for act, rx in CANNOT_ACTS:
        if rx.match(window):
            return None if act in ("pr-open", "pr-merge", "pr-edit") and not window.lower().startswith("be ") \
                and _non_pr_object(window) else act
    for act, rx in CANNOT_PASSIVE_ACTS:
        if rx.match(window) and CANNOT_PR_RE.search(clause):
            return act
    return None


def _scan(parts):
    """(parts, starts, conjs) of one sentence's clauses (_clause.clauses): where each starts, and the clauses that a comma
    and an and, but or or open."""
    return parts, [c.start for c in parts], [c for c in parts if c.lead == "," and c.join in ("and", "but", "or")]


def _claim(body, mask, hit, floor, scan):
    """(act, window, past) when the phrase `hit` claims this session cannot do an act, else None. The act is a table act, or
    PROBE_ACT (the empty string) when the phrase governs an act outside the table. `body` and `mask` are one
    sentence and `scan` its clauses (_scan); `floor` is where the previous phrase of the sentence ended, so words that
    condition it do not condition this one. The phrase's clause starts after the last separator (a comma, a dash, but, a
    stop) before it and ends at the first stop after it (a comma does not end it). Not a claim: a conditional or a negator
    just before the phrase, a subject that is not the writer's own (_clause.own_subject), a verb of telling or waiting
    after it, a dependency (until, before, without your) in its clause, a judgement on an act outside the table (its object
    is a fact, a choice or a size: _clause.judged_object), a blocker of that
    act (_blocker_res) in its own clause (a comma and, but or or starts another) or in the part after the next semicolon
    or joined to the clause (_joined_blocker), a sentence that names a rule, or a real rule or decision id in parentheses
    in its clause (_names_rule_id, read last, so only a line that is otherwise a claim pays its file read). A blocker is a
    table act's: an act outside the table has the no-grant blocker alone."""
    parts, starts, conjs = scan
    at = max(bisect.bisect_right(starts, hit.start()) - 1, 0)
    first = at
    while first and parts[first].join in _clause.REASON_LINKS and not parts[first].lead:  # because ends no scope
        first -= 1
    opener = parts[first]
    start = max(opener.start + len(opener.join) if opener.join == "but" else opener.lead_end if opener.lead else opener.start,
                floor)
    end = parts[at].hard_end
    before, after = body[start:hit.start()], body[hit.end():end]
    shown = _clause.veil(before, mask[start:hit.start()])  # a code span or quote negates and conditions nothing
    if _clause.conditional(shown) or _clause.negated_near(shown):
        return None
    words = after.split()
    if not words or CANNOT_SKIP_NEXT_RE.match(after) or CANNOT_DEPENDENCY_RE.search(
            _clause.veil(after, mask[hit.end():end])):  # "until" in a code span waits on nothing
        return None
    if not _clause.own_subject(before) and not (
            after.lstrip().lower().startswith("be ") and _clause.FROM_HERE_RE.search(after)):
        return None
    left = mask.rfind(";", 0, hit.start()) + 1  # the sentence part between the semicolons around the phrase
    right = mask.find(";", hit.end())
    right = len(mask) if right < 0 else right
    if CANNOT_RULE_RE.search(_clause.veil(body[left:right], mask[left:right])):  # `rules.md` names no rule
        return None
    window = _clause.first_words(after)
    act = _window_act(window, before + " " + after) or PROBE_ACT  # no table act: the probe form reads it
    if not act and _clause.judged_object(window, after):
        return None  # "can't agree more", "can't see why", "can't fix this in one line": a judgement, not an act on a system
    state_re, reason_re = _blocker_res(act)[:2]
    clause_left = max((c.start + len(c.join) for c in conjs if c.lead_at >= left and c.start + len(c.join) <= hit.start()),
                      default=left)
    conj = next((c.lead_at for c in conjs if c.lead_at >= hit.end() and c.start + len(c.join) <= right), None)
    if reason_re.search(body[clause_left:right if conj is None else conj]):
        return None
    if right < len(mask):
        reach = mask.find(";", right + 1)
        if state_re.search(body[right + 1:len(mask) if reach < 0 else reach]):
            return None
    so = _clause.opens_with(before, "so")
    if _joined_blocker(act, body[floor:start], so, after, body[end:]) or _names_rule_id(after):
        return None
    return act, window, _clause.past(hit.group(), before)


def _joined_blocker(act, lead, so, after, tail):
    """True when a bare blocker state of `act` is joined to the claim clause. `lead` is the sentence up to the clause start,
    `so` whether the clause opens with so, `after` the clause after it, and `tail` the sentence from the clause
    break on. Before: the state ends at a semicolon, colon or dash, or at a comma that so follows. After: a semicolon,
    colon or dash, then the state, or the state in parentheses in the clause."""
    _, _, before_re, after_re, paren_re = _blocker_res(act)
    hit = before_re.search(lead)
    if hit and (hit.group(1) != "," or so):
        return True
    return bool(after_re.match(tail) or paren_re.search(after))


_RULE_IDS = []  # (roots, anchors), read once per hook run on the first slug that follows a claim


def _names_rule_id(clause, slug_re=CANNOT_RULE_ID_RE):
    """True when a slug of `slug_re` in `clause` (by default one in parentheses) is a real rule or decision id: a `rule:<id>`
    anchor in the rule files (rule_audit.RULE_FILES, the one home of that list) or an <id>.md file in the decisions
    folder (layout.path). Both are read in this file's checkout and in the checkout the global CLAUDE.md points at
    (guard.pointer_checkout): an installed copy holds only the pointer and no decisions. Cost: on the first such slug of
    a hook run, the guard import (cannot_problem needs it next anyway), one read of the pointer, of each rule file and
    of the layout per checkout; per slug, one file stat per checkout. A guard that does not load prints UNKNOWN and
    reads this checkout alone. A checkout whose layout path does not read uses the layout's default; when that does not
    read either, the hook prints UNKNOWN and the slug skips. When no checkout's rule files can be read, the slug skips
    with no note: a guard that cannot read cannot accuse."""
    slugs = [m.group(1).lower() for m in slug_re.finditer(clause)]
    if not slugs:
        return False
    if not _RULE_IDS:
        import rule_audit
        if guard is None:  # the Stop run judges claims before cannot_problem loads the guard
            _load_guard()
        if guard is None:
            print("cannot-claim guard: UNKNOWN, the guard did not load, so the pointer checkout's rule ids went unread.",
                  file=sys.stderr)
        pointer = guard.pointer_checkout() if guard is not None else ""
        roots = list(dict.fromkeys(os.path.realpath(r) for r in (os.path.join(HERE, ".."), pointer) if r))
        ids, read = set(), False
        for root in roots:
            try:
                ids.update(rule_audit.claude_md_anchors(rule_audit.rule_text(root)))
                read = True
            except (OSError, UnicodeDecodeError):
                continue
        folders = []  # each checkout's decisions folder: its layout path, else the layout's default path, else unknown
        for root in roots:
            folder = None
            for read_folder in (lambda: layout.path(root, "decisions"), lambda: layout.kinds()["decisions"]["path"]):
                try:
                    folder = os.path.join(root, *read_folder().strip("/").split("/"))
                    break
                except (layout.LayoutError, OSError, KeyError):
                    continue
            folders.append(folder)
        if None in folders:
            print("cannot-claim guard: UNKNOWN, the layout did not read, so a slug in parentheses was not checked "
                  "against the decisions.", file=sys.stderr)
        _RULE_IDS.append((folders, ids if read else None))
    folders, ids = _RULE_IDS[0]
    return ids is None or None in folders or any(
        slug in ids or any(os.path.isfile(os.path.join(folder, slug + ".md")) for folder in folders) for slug in slugs)


def _report_label_end(body):
    """Where a bold report label (LABEL_ORDER) that starts `body` ends, else 0. "**Input Needed** Could not ..." opens
    its clause after the label, so the phrase has no other subject."""
    m = LABEL_RE.match(body)
    return m.end() if m and m.group(1).strip().rstrip(":").strip() in LABEL_ORDER else 0


def _strip_emphasis(text):
    """(`text` with each emphasis mark (CANNOT_EMPHASIS_RE) removed, `keep`), where keep[i] is the index in `text` of
    character i of the stripped text and keep[-1] is len(text). The one home of the emphasis strip."""
    out, keep, last = [], [], 0
    for mark in CANNOT_EMPHASIS_RE.finditer(text):
        out.append(text[last:mark.start()])
        keep.extend(range(last, mark.start()))
        last = mark.end()
    out.append(text[last:])
    keep.extend(range(last, len(text) + 1))
    return "".join(out), keep


# A row that another writer's label opens ("Agent report:", "Builder note:", "Report from the lane:"): its claim is that writer's.
OTHER_WRITER_ROW_RE = re.compile(
    r"^\W*(?:(?:agent|subagent|builder|reviewer|designer|refuter|explore|lane|peer|worker)\b[^:\n]{0,30}"
    r"|report\s+(?:from|of)\b[^:\n]{0,40}):", re.I)


def _read_quote(text_rows):
    """[(body, probe_ok)] for the (body, quoted) rows of `text_rows` (_prose_rows): probe_ok is False for a blockquote that
    holds no report label (LABEL_ORDER), and, in a quote that holds one, for each row another writer's label opens
    (OTHER_WRITER_ROW_RE). A quote with a label is the writer's own report. Any other quote is an agent's report or a pasted
    refusal, which states another party's claim."""
    rows = list(text_rows)
    ok, i = [True] * len(rows), 0
    while i < len(rows):
        j = i
        while j < len(rows) and rows[j][1]:
            j += 1
        if j > i:
            report = any(_report_label_end(body) for body, _ in rows[i:j])
            ok[i:j] = [report and not OTHER_WRITER_ROW_RE.match(body) for body, _ in rows[i:j]]
        i = max(j, i + 1)
    return [(body, flag) for (body, _), flag in zip(rows, ok)]


def _read_claims(text):
    """(sentence, act, window, past, prior, following, tail) for each phrase of the reply's prose that claims this session
    cannot do an act; `tail` is the sentence after the phrase. The act is a table act, or PROBE_ACT for an act outside the
    table, kept only on a line the probe form reads (_read_quote, and no Why yours line, which the hand-off guard judges).
    The text is read a sentence at a time, with emphasis marks removed (_strip_emphasis); the sentences returned keep them.
    A sentence that ends in `?` asks and claims nothing, one that starts with Unvetted: (the past-ruling guard's form) is
    not read, and neither is a line that starts with it or a Why yours line of a table act (the hand-off guard's). Every
    phrase of a sentence is judged."""
    if not CANNOT_RE.search(CANNOT_EMPHASIS_RE.sub("", text)):
        return []
    found, hand_off = [], None
    for raw, probe_ok in _read_quote(_prose_rows(text, questions=True)):
        body, keep = _strip_emphasis(raw)
        if CANNOT_UNVETTED_RE.match(raw) or not CANNOT_RE.search(_mask(body)):
            continue
        if hand_off is None:
            hand_off = {line for line in hand_off_lines(text) if CHOICE_RE.search(line) or CAPABILITY_SKIP_RE.search(line)}
        if raw in hand_off:
            continue
        probe_ok = probe_ok and not WHY_YOURS_FORM_RE.match(raw)
        mask = _mask(body)
        flags = [char != blank for char, blank in zip(body, mask)]  # True where the mask hides a character
        spans = _clause.sentences(body, flags)
        label = _report_label_end(raw)
        at = lambda i: keep[i - 1] + 1 if i else 0  # noqa: E731  where stripped index i starts in `raw`, marks before it kept
        for k, (begin, stop) in enumerate(spans):
            piece, shadow = body[begin:stop], mask[begin:stop]
            sentence = raw[at(begin):keep[stop]].strip()
            if sentence.rstrip("*_)\"' ").endswith("?") or CANNOT_UNVETTED_RE.match(sentence):
                continue
            # a report label opens the clause after it
            floor = next((i for i, at in enumerate(keep) if at >= label), 0) if begin == 0 and label else 0
            scan = _scan(_clause.clauses(piece, flags[begin:stop]))
            for hit in CANNOT_RE.finditer(shadow):
                claim = _claim(piece, shadow, hit, floor, scan)
                floor = hit.end()
                if claim and (claim[0] or probe_ok):
                    prior = raw[at(spans[k - 1][0]):keep[spans[k - 1][1]]].strip() if k else ""
                    following = raw[at(spans[k + 1][0]):keep[spans[k + 1][1]]].strip() if k + 1 < len(spans) else ""
                    tail = raw[keep[begin + hit.end()]:keep[stop]]
                    found.append((sentence, claim[0], claim[1], claim[2], prior, following, tail))
    return found


def cannot_lines(text):
    """The claims of `_read_claims` that name a table act: the cannot-claim check's, which the hand-off guard leaves to it."""
    return [claim for claim in _read_claims(text) if claim[1]]


def _pulls_act(token):
    """The act of a GitHub pulls URL or API path: pr-merge for .../pulls/<n>/merge, pr-edit for .../pulls/<n>, pr-open
    for .../pulls, else ''."""
    hit = CANNOT_PULLS_RE.search(token.strip("\"'"))
    return "" if not hit else "pr-merge" if hit.group(2) else "pr-edit" if hit.group(1) else "pr-open"


def _script_tries(tokens):
    """{(act, key)} when the command word of one shell segment (or the script an interpreter runs) names an act, else
    empty. The key is the command's name and its first plain argument, so a later success of the same call cancels it."""
    index = guard.resolve_command(tokens)
    if index is None:
        return set()
    if CANNOT_INTERPRETER_RE.match(os.path.basename(tokens[index]).lower()):
        index = next((i for i in range(index + 1, len(tokens)) if not tokens[i].startswith("-")), None)
        if index is None:
            return set()
    name = os.path.basename(tokens[index]).lower()
    plain, skip = [], False
    for token in tokens[index + 1:]:
        if skip:
            skip = False
        elif token.startswith("-"):
            skip = token in CANNOT_RUNNERS.get(name, ())
        else:
            plain.append(token)
    if name in CANNOT_RUNNERS:
        scripted = plain[:1] in (["run"], ["run-script"])
        if name == "npm" and not scripted:  # npm has no push or merge command: only npm run names a script
            return set()
        plain = plain[1:] if scripted and name not in ("make", "gmake") else plain
        if not plain:
            return set()
        name, plain = os.path.basename(plain[0]).lower(), plain[1:]
    if CANNOT_TEST_SCRIPT_RE.search(name):
        return set()
    target = plain[0] if plain else ""
    return {(act, ("script", name, target)) for act, rx in CANNOT_SCRIPT_ACTS if rx.search(name)}


def _gh_target(verb, args, branch=""):
    """The target of a `gh pr <verb>` call. A create names no PR, so its target is its --head branch, else `branch` (the
    branch the same command checked out). Any other verb names its PR by number or URL wherever it sits among the flags,
    else by its first plain argument; a number is qualified by its --repo, so a PR of another repo is another target. A
    URL names its own repo, so it matches a number only when --repo names the URL's repo. A call that names no
    target is keyed by its own arguments, tagged so they match no named target: an identical retry is the same call, and
    a call with other arguments is not. A call with no arguments has the empty target ''."""
    flags = {"--head": "head", "-H": "head", "--repo": "repo", "-R": "repo"}
    named, plain = {}, []
    for k, token in enumerate(args):
        name, _, value = token.partition("=")
        if name in flags:
            named.setdefault(flags[name], value or (args[k + 1] if k + 1 < len(args) else ""))
        elif token.startswith("-") or k and args[k - 1] in flags:
            continue
        else:
            plain.append(token)
    own = "args " + " ".join(args) if args else ""
    if verb == ["create"]:
        return named.get("head") or branch or own
    for token in plain:
        if re.fullmatch(r"#?\d+", token) or "/pull/" in token:
            url = re.search(r"([^/]+/[^/]+)/pull/(\d+)", token)
            if url:  # a PR's URL names its repo, as --repo does
                return url.group(1) + "#" + url.group(2)
            return (named["repo"] + "#" if named.get("repo") and "/pull/" not in token else "") + token.lstrip("#")
    return (named["repo"] + "#" if named.get("repo") else "") + plain[0] if plain else own


def _checked_out(segment):
    """The branch a `git checkout` or `git switch` in `segment` moves to, else ''."""
    for subcommand, args in guard.git_calls(segment):
        if subcommand in ("checkout", "switch"):
            for k, arg in enumerate(args):
                if arg in ("-b", "-B", "-c", "-C"):
                    return args[k + 1] if k + 1 < len(args) else ""
            return next((a for a in args if not a.startswith("-")), "")
    return ""


def _segment_tries(segment, branch=""):
    """{(act, key)} for the routes one shell segment is a try of: gh (every gh call reaches GitHub; gh pr and gh api
    name table acts), git push, fetch and ls-remote, curl, wget or httpie to github.com, and a command or script
    whose name holds an act word (_script_tries). The key is the
    program, its verb and the target the call names (a PR number, a branch or a URL), so a later success cancels only
    a failure of the same call. A gh pr call that names no target is keyed by its own arguments (_gh_target);
    `branch` is the branch an earlier segment of the same command checked out, the target of a create with no --head.
    A segment with --dry-run is no try."""
    tokens = guard.segment_tokens(segment) or segment.split()
    if "--dry-run" in tokens:
        return set()
    tries = set()
    rest = guard.gh_call_of(segment)
    if rest is not None:
        pr = rest[:1] == ["pr"]
        key = ("gh " + " ".join(rest[:2] if pr else rest[:1]), _gh_target(rest[1:2], rest[2:], branch) if pr else " ".join(rest[1:2]))
        tries.add((GITHUB_REACH, key))
        if pr and rest[1:2]:
            tries.add((CANNOT_GH_PR_ACTS.get(rest[1], ""), key))
        elif rest[:1] == ["api"]:
            tries.update((_pulls_act(token), key) for token in rest[1:])
    for subcommand, args in guard.git_calls(segment):
        key = ("git " + subcommand, " ".join(a for a in args if not a.startswith("-")))
        if subcommand in CANNOT_GIT_REACH:
            tries.add((GITHUB_REACH, key))
        if subcommand == "push":
            tries.add(("push", key))
    tries |= _script_tries(tokens)
    if any(os.path.basename(t) in CANNOT_HTTP_TOOLS for t in tokens):
        for token in (t for t in tokens if "github.com" in t):
            tries.add((GITHUB_REACH, ("http", token)))
            if "api.github.com" in token:
                tries.add((_pulls_act(token.split("api.github.com", 1)[1]), ("http", token)))
    return {(act, key) for act, key in tries if act}


def _text_acts(text):
    """The acts whose routes a text names: a route tool, `gh pr <verb>` or `git push`. A GitHub MCP tool
    name is also github-reach."""
    acts = {act for tool, act in CANNOT_TOOL_ACTS.items() if tool in text}
    if "mcp__github__" in text:
        acts.add(GITHUB_REACH)
    for hit in CANNOT_TEXT_ROUTE_RE.finditer(text):
        acts.add(CANNOT_GH_PR_ACTS[hit.group(1)] if hit.group(1) else "push")
    return acts


def _is_relay(use):
    return use.get("name") in SPAWN_TOOLS or use.get("name") in SEND_TOOLS


def _tool_acts(name):
    """The acts a tool name is a route of: its table act, and github-reach for every GitHub MCP tool."""
    acts = {CANNOT_TOOL_ACTS[name]} if name in CANNOT_TOOL_ACTS else set()
    if isinstance(name, str) and name.startswith("mcp__github__"):
        acts.add(GITHUB_REACH)
    return acts


def _call_tries(use, text):
    """{(act, key)} for one tool call. A shell call is read a segment at a time; a relay (an agent spawn or a send) by the
    route its result text names; any other tool by its name, keyed by the target its input names."""
    name = use.get("name")
    given = use.get("input") if isinstance(use.get("input"), dict) else {}
    if name in SHELL_TOOLS:
        command = given.get("command")
        tries = set()
        if isinstance(command, str):
            branch = ""
            for segment in _segments_of(command, name):
                tries |= _segment_tries(segment, branch)
                branch = _checked_out(segment) or branch
        return tries
    if _is_relay(use):
        return {(act, ("relay", use.get("id"))) for act in _text_acts(text)}
    target = next((str(given[f]) for f in CANNOT_TARGET_FIELDS if given.get(f) not in (None, "")), "")
    return {(act, (name, target)) for act in _tool_acts(name)}


def failed_tries(records, refused=(), recovered=None):
    """{act: {key, ...}} for each failed tool try in `records`, sidechains skipped. A call failed when its result has
    is_error or an exit code above zero as a shell result reports it (CANNOT_FAIL_RE); a relay's text also fails on an HTTP
    4xx or 5xx (CANNOT_RELAY_FAIL_RE), an ok call's does not. A later call
    that did not fail cancels the earlier failures of the same act and key (the same program, verb and target). A gh pr
    act verb (CANNOT_GH_PR_ACTS) with no arguments has the empty target, which is no identity and cancels nothing; a relay's
    text is no call of its own, so it cancels nothing. A tool in `refused` (the classifier's refusals file) counts as a
    failed try. When `recovered` is a set, each act whose failure a later call cancelled is added to it."""
    uses, tries = {}, {}
    for rec in records:
        if rec.get("isSidechain"):
            continue
        for use in tool_uses(rec):
            if use.get("id"):
                uses[use["id"]] = use
        for result in tool_results(rec):
            use = uses.get(result.get("tool_use_id"))
            if use is None:
                continue
            text = _result_text(result.get("content"))
            found = _call_tries(use, text)
            if (result.get("is_error") is True or CANNOT_FAIL_RE.search(text)
                    or (_is_relay(use) and CANNOT_RELAY_FAIL_RE.search(text))):
                for act, key in found:
                    tries.setdefault(act, set()).add(key)
            elif not _is_relay(use):
                for act, key in found:
                    if not key[1] and key[0].startswith("gh pr ") and key[0][6:] in CANNOT_GH_PR_ACTS:
                        # CANNOT_GH_PR_ACTS holds every act verb: each one with no arguments has the empty key
                        continue  # a bare `gh pr merge` or `gh pr create` names no PR: it cancels nothing
                    if key in tries.get(act, ()) and recovered is not None:
                        recovered.add(act)
                    tries.get(act, set()).discard(key)
    for tool in refused:
        for act in _tool_acts(tool):
            tries.setdefault(act, set()).add(("refused", tool))
    return tries


def refused_tools(hook):
    """The tool names in this session's refusals file, () when it holds none. Raises on a file that cannot be read.
    Called before pending_refusals settles the file away."""
    _hooks_on_path()
    import shared_names
    path = shared_names.refusals_path(hook.get("session_id"))
    if path is None or not os.path.exists(path):
        return ()
    return tuple(row["tool_name"] for _, row in refusal_rows(path))


def _cited(line, refused, act):
    """True when the claim `line` of `act` carries a hand-off cite: a dated measurement, a tool the classifier refused that
    is a route of that act, or a route row that says refused or asks."""
    if _measured(line) == "ok" or any(act in _tool_acts(tool) and names_tool(line, tool) for tool in refused):
        return True
    ids = ROUTE_CITE_RE.findall(line)
    return bool(ids) and _route_verdict(ids)[0] == "ok"


CANNOT_MERGE_TOOL_RE = re.compile(r"\bthe\s+merge\s+tool\b", re.I)  # the repo's merge tool, named in prose


def _backed(tries, act, sentence):
    """True when a failed try of `act` backs `sentence`. A try read from a command's name (a script, a make target; its key
    starts with "script") backs only a line that names it: the name as a whole token. A name that is only the act word
    (merge, push) is named only inside a backtick span, since the prose of any such claim holds that word."""
    for key in tries.get(act, ()):
        if key[0] != "script" or key[1] == "merge" and CANNOT_MERGE_TOOL_RE.search(sentence):
            return True
        token = r"(?<![\w.-])%s(?![\w-])" % re.escape(key[1])
        if re.search(r"`[^`\n]*%s[^`\n]*`" % token if re.fullmatch(r"\w+", key[1]) else token, sentence, re.I):
            return True
    return False


def _head(sentence, tail):
    """`sentence` up to the end of the phrase: what is left once `tail`, the text after the phrase, is cut off."""
    return sentence[:len(sentence) - len(tail.rstrip())]


def _names_a_call(text, writer_counts=False):
    """True when `text` holds a check (CANNOT_CHECK_RE) that names a call. A bare check word (CANNOT_CHECK_WORD_RE) counts
    only when it lies outside a claim phrase ("blocked from" is the claim, not its check) and _clause.check_word_counts
    accepts it: the writer as its subject names no call ("I tried"), unless `writer_counts`, and a speech word needs a
    tool, hook, check, command or remote as its subject. The one home of that test."""
    phrases = [hit.span() for hit in CANNOT_RE.finditer(_mask(text))]
    return any(not CANNOT_CHECK_WORD_RE.fullmatch(m.group()) or (
        _clause.check_word_counts(text[:m.start()], m.group(), writer_counts)
        and not any(a <= m.start() < b for a, b in phrases))
        for m in CANNOT_CHECK_RE.finditer(text))


def _names_check(sentence, tail):
    """True when `sentence` names its check (CANNOT_CHECK_RE), read with its emphasis marks removed (_strip_emphasis). In
    `tail`, the text after the phrase, any form counts but a bare check word that the phrase holds or that a speech word
    with no tool, hook, check, command or remote as its subject makes. Before the phrase, a bare check word counts only when the
    writer is not its subject (_names_a_call)."""
    head = _strip_emphasis(_head(sentence, tail))[0]
    return _names_a_call(_strip_emphasis(tail)[0], writer_counts=True) or _names_a_call(head)


# The act a sentence's own words are about: the verb of a table act, a PR act's verb only beside the PR word. github-reach
# has no prose word: a sentence about GitHub is about every act.
CANNOT_PROSE_ACTS = (
    ("push", re.compile(r"\bpush(?:ed|es|ing)?\b", re.I)),
    ("pr-merge", re.compile(r"\bmerg(?:e|es|ed|ing)\b", re.I)),
    ("pr-open", re.compile(r"\b(?:open(?:ed|ing|s)?|creat(?:e|es|ed|ing)|rais(?:e|es|ed|ing)|fil(?:e|es|ed|ing)|submit\w*)\b", re.I)),
    ("pr-edit", re.compile(r"\b(?:clos(?:e|es|ed|ing)|comment\w*|edit\w*|updat(?:e|es|ed|ing)|mark(?:s|ed|ing)?)\b", re.I)),
)


def _prose_acts(prose):
    """The table acts the words of `prose` (a sentence without its code spans) are about; a PR act needs the PR word."""
    prose = _clause.unopen(prose)  # "PR 12 is open" is a state, so it opens no PR
    return {act for act, rx in CANNOT_PROSE_ACTS
            if rx.search(prose) and (act in ("push", "pr-merge") or CANNOT_PR_RE.search(prose))}


def _prior_names_check(prior, act):
    """True when the sentence before a claim of `act` names a check of that act: a check word (CANNOT_CHECK_RE) outside
    code spans, in a sentence that is not about another act alone ("The push failed." checks no merge), or a code span that
    names a route of `act`, in a sentence that names no route of another act. A route of another act ("`gh pr create`
    returned 403") is the check of that act, and a span of another command ("`ls` printed a list") names no check."""
    prior = _strip_emphasis(prior)[0]
    acts = _text_acts(prior)
    if acts and act not in acts:
        return False
    prose = CODE_SPAN.sub(" ", prior)
    about = _prose_acts(prose)
    return _names_a_call(prose) and (not about or act in about or act == GITHUB_REACH) or any(
        act in _text_acts(span.group(2)) for span in CODE_SPAN.finditer(prior))


# The owner-wait claim (decision cant-claim-needs-probe): the writer says it left an act undone because the act needs the
# owner's grant. No cannot phrase and no own subject is needed, and an unrelated call does not back it. The shape is kept
# narrow, since a wait on the owner is often true: a decline, a joining word, then the need, in one sentence.
# A stake that keeps an act for the owner: the sentence that names one passes.
OWNER_STAKE_RE = re.compile(
    r"\bundone\b|\birreversib\w+|\bdelet\w+|\bmoney\b|\bspend\w*|\bpay\w*|\bcosts?\b|\blog[- ]?in\b|\bpassword\b|"
    r"\bsign[- ]?in\b|\bsen(?:d\w*|t)\b|\bmessag\w+|\be-?mail\w*", re.I)
ANY_RULE_ID_RE = re.compile(r"(?<![\w-])([a-z][a-z0-9]*(?:-[a-z0-9]+)+)(?![\w-])", re.I)
RULE_FILE_READ_RE = re.compile(r"docs/decisions|CLAUDE\.md|shiv-stylisms|output-styles", re.I)
OWNER_WAIT_HEAD = "Owner-wait guard"
OWNER_WAIT_NO_CHECK = (
    OWNER_WAIT_HEAD + " (cant-claim-needs-probe, log id owner-wait, rule output-never-hand-off-doable-step): a line says an act was left "
    "because it needs the owner, with no rule named and no try or check. Remedy: read the rule or search the tools for "
    "it, then say what that showed; or name the rule id; or put `unchecked` inside the sentence. Lines:")


def _owner_wait_checked(records, sentence):
    """True when the turn shows a try or a check for `sentence`: a failed call, a ToolSearch, a call of a tool whose name
    shares a word with the sentence, or a read of a rule file. The input of a call that worked is never matched for the
    act's words: a note that only mentions the act is no check."""
    mine = [rec for rec in records if not rec.get("isSidechain")]
    if failed_tool_use_ids(mine):
        return True
    said = set(re.findall(r"[a-z]{4,}", sentence.casefold()))
    for rec in mine:
        for use in tool_uses(rec):
            name = str(use.get("name") or "").casefold()
            if name == "toolsearch" or said & (set(name.rsplit("__", 1)[-1].split("_")) - {"session", "send", "list"}):
                return True
    _hooks_on_path()
    from swlshiv_precompaction import read_call_texts
    return any(RULE_FILE_READ_RE.search(call) for call in read_call_texts(mine))


def owner_wait_lines(records, text):
    """The reply sentences that leave an act to the owner's grant with nothing behind them. Read: the writer's own prose
    (_read_quote), outside quotes and code spans, no question. A sentence passes when it says `unchecked`, names a check,
    a rule or decision id, a route or measured cite or a stake (OWNER_STAKE_RE), or the turn shows one
    (_owner_wait_checked). Cost: a regex over the reply; on a hit, the turn's records already in hand and the rule files
    once. No file written, no process, no timer, no log."""
    if not _clause.OWNER_WAIT_CLAIM_RE.search(CANNOT_EMPHASIS_RE.sub("", text)):
        return []
    found = []
    for raw, own in _read_quote(_prose_rows(text, questions=True)):
        body = _strip_emphasis(raw)[0]
        mask = _mask(body)
        if not own or not _clause.OWNER_WAIT_CLAIM_RE.search(mask):
            continue
        for begin, stop in _clause.sentences(body, [char != blank for char, blank in zip(body, mask)]):
            sentence = body[begin:stop].strip()
            claim = _clause.OWNER_WAIT_CLAIM_RE.search(mask[begin:stop])
            if (sentence.rstrip("*_)\"' ").endswith("?") or not claim
                    or _clause.OWNER_WAIT_NEGATED_RE.search(" ".join(claim.group("why").split()[-3:]))
                    or UNCHECKED_RE.search(sentence) or OWNER_STAKE_RE.search(sentence) or CANNOT_CHECK_RE.search(sentence)
                    or _measured(sentence) == "ok" or ROUTE_CITE_RE.search(sentence)
                    or _names_rule_id(sentence, ANY_RULE_ID_RE) or _owner_wait_checked(records, sentence)):
                continue
            found.append(sentence)
    return found


def cannot_problem(records, text, refused=()):
    """The refusal for reply sentences that claim a table act cannot be done, else ''. `records` are those after the last
    human message. A sentence passes when a failed try of its act sits in them (failed_tries) or it carries a cite
    (_cited), and it names its check (_names_check, or a reason when a failed try sits in the turn: _gives_reason). A
    sentence in the past tense (could not) whose failed try a later call of the same act and target cancelled reports a past
    failure and is let pass; a present claim (cannot) after that later success still blocks.
    A sentence with no try is listed under the no-try reason, one with a try and no check under the no-check reason. The remedy names no act (git-remedy-never-names-target).
    The probe form (decision cant-claim-needs-probe): a sentence that claims an act outside the table (PROBE_ACT) is listed
    under the probe reason when `records` hold no main-session tool call, unless it reports a failure (a past phrase:
    could not), names its check (_names_probe_check), says `unchecked` as a whole word or carries a route or measured cite. The one refusal joins whichever reasons apply."""
    claims = _read_claims(text)
    waiting = owner_wait_lines(records, text)
    table = [claim for claim in claims if claim[1]]
    on_table = {claim[0] for claim in table}  # a sentence that holds a table claim is listed under that reason alone
    probes = [] if not claims or _main_tool_calls(records) else list(dict.fromkeys(
        claim[0] for claim in claims if not claim[1] and claim[0] not in on_table
        and (not claim[3] or PROBE_HAND_OFF_RE.search(claim[0]) or PROBE_HAND_OFF_RE.search(claim[5]))
        and not UNCHECKED_RE.search(claim[0])
        and not _names_probe_check(claim[0]) and not _cited(claim[0], refused, PROBE_ACT)))
    no_try, no_check = [], []
    if table and guard is None:
        _load_guard()
        if guard is None:  # a guard that cannot read cannot accuse
            print("cannot-claim guard: UNKNOWN, the transcript parser did not load, so the claims went unchecked.",
                  file=sys.stderr)
            table = []
    recovered = set()
    tries = failed_tries(records, refused, recovered) if table else {}
    for sentence, act, _, past, prior, following, tail in table:
        backed = _backed(tries, act, sentence)
        if past and not tries.get(act) and act in recovered:  # every failed try of the act was later cancelled
            continue
        if not backed and not _cited(sentence, refused, act):
            if sentence not in no_try:
                no_try.append(sentence)
        elif not (_names_check(sentence, tail) or backed and (_prior_names_check(prior, act)
                                                                  or _gives_reason(_head(sentence, tail), tail, following))) \
                and sentence not in no_check:
            no_check.append(sentence)
    reported = {_strip_emphasis(line)[0] for line in no_try + no_check + probes}  # listed once, under its own reason
    waiting = [line for line in waiting if line not in reported]
    return " ".join(head + "".join("\n- " + line for line in lines)
                    for head, lines in ((CANNOT_NO_TRY, no_try), (CANNOT_NO_CHECK, no_check), (CANNOT_NO_PROBE, probes),
                                        (OWNER_WAIT_NO_CHECK, waiting))
                    if lines)


def _names_probe_check(sentence):
    """True when the sentence of a probe claim names its check: an exit code (PROBE_EXIT_RE), a status form
    (PROBE_STATUS_RE), or a backtick span or tool name (PROBE_NAMED_RE) beside a result word (PROBE_RESULT_RE): in the
    same clause, with at most PROBE_BESIDE_WORDS words between. A word the claim phrase holds does not count, nor a bare
    word of the writer (_clause.check_word_counts: "I ran `make build`" names no result). A span alone names the object
    of the act, and a bare word names no call."""
    text = _strip_emphasis(sentence)[0]
    if PROBE_EXIT_RE.search(text) or PROBE_STATUS_RE.search(text):
        return True
    names = [m.span() for m in PROBE_NAMED_RE.finditer(text)]
    phrases = [hit.span() for hit in CANNOT_RE.finditer(_mask(text))]
    for word in PROBE_RESULT_RE.finditer(text):
        at = word.start()
        if any(a <= at < b for a, b in names + phrases) or not _clause.check_word_counts(text[:at], word.group()):
            continue
        for a, b in names:
            gap = text[b:at] if b <= at else text[word.end():a]
            if not PROBE_GAP_STOP_RE.search(gap) and len(gap.split()) <= PROBE_BESIDE_WORDS:
                return True
    return False


def _turn_acks(records, hook):
    """The ack map of last_incoming_index for the cannot-claim turn: each peer sender acks a send to its own session id.
    Only the parent, whose id this session's own record names (own_session.own_parent), also acks a send to @parent. A send to
    @parent that another peer answers is no ack, so that peer's message starts a turn. The own record is read only when
    the transcript holds a peer message and a send to a parent target."""
    senders = {sender for sender in map(peer_sender, records) if sender}
    acks = {sender: {sender} for sender in senders}
    if not senders or not any(send_targets(use) & PARENT_TARGETS for rec in records if not rec.get("isSidechain")
                              for use in tool_uses(rec)):
        return acks
    _hooks_on_path()
    from override import remote_session_id
    own_id = remote_session_id()
    import own_session
    parent = own_session.own_parent(hook.get("transcript_path"), own_id) if own_id else None
    if parent in senders:
        acks[parent] = {parent} | PARENT_TARGETS
    return acks


def _main_tool_calls(records):
    """True when `records` hold a tool call of the main session (a sidechain's calls are an agent's, not this turn's)."""
    return any(True for rec in records if not rec.get("isSidechain") for _ in tool_uses(rec))


# One-line relay check (rule output-tracking-turn-one-line): a turn that began with a relay frame is a tracking turn, and
# its reply is one line unless the turn landed something, the reply reports something broken, or it asks the owner.
QUEUED_NOTICE_FRAMES = tuple(MACHINE_TAGS) + tuple(NOTICE_FRAMES)  # a queued message that opens with one is a machine's, never the owner's typed words
# Not relay frames: <system-reminder> is the harness's wrapper and no notice; a ci-monitor-event asks for a fix.
NOT_ONE_LINE_HEADS = (SYSTEM_REMINDER_TAG, "<" + CI_MONITOR_EVENT_NAME)
ONE_LINE_FRAMES = tuple(f for f in QUEUED_NOTICE_FRAMES if not f.startswith(NOT_ONE_LINE_HEADS))
RELAY_ONE_LINE_REASON = owner_line(
    "One-line relay guard (rule output-tracking-turn-one-line)",
    "this turn began with a peer note or an app notice, landed nothing, and the reply runs %d lines with nothing broken "
    "and no question for the owner in it; such a turn gets one line")
# Words that report a broken thing. A reply with one is a report of trouble, kept at full length (rule
# style-keep-critical-full). The list is short on purpose: a miss lets a long reply through, a false hit does the same.
RELAY_BROKEN_RE = re.compile(
    r"\b(?:fail(?:s|ed|ing|ure|ures)?|broke|broken|breaks|crash(?:es|ed|ing)?|errors?|errored|red|stuck|blocked|"
    r"conflicts?|regress(?:ed|es|ion)|timed out|cannot|can't|refused)\b", re.I)


QUIET_MARK_REASON = owner_line(
    "Quiet-report guard (rule output-quiet-report-mark)",
    "this reply opens with the quiet-report mark, and %s; the mark means the parent has nothing to do, and the parent's "
    "hook drops a report that opens with it")


def quiet_mark_problem(text, landed):
    """The refusal for a reply that opens with the quiet-report mark and is not a clean one-line report, else ''. Not clean:
    the turn landed something, the reply holds a broken word, a question or an Input Needed item, or it runs past one
    non-blank line (a line after the mark would be dropped with it). Cost: a regex read of the reply."""
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines or not lines[0].lstrip().startswith(QUIET_REPORT_MARK):
        return ""
    if landed:
        return QUIET_MARK_REASON % "the turn landed something"
    if len(lines) > 1:
        return QUIET_MARK_REASON % ("it runs %d lines" % len(lines))
    if RELAY_BROKEN_RE.search(text):
        return QUIET_MARK_REASON % "it reports something broken"
    if has_input_needed(text) or prose_questions(text):
        return QUIET_MARK_REASON % "it asks a question"
    return ""


def one_line_turn_opened(first):
    """True when message record `first`, the one that began the turn, is a relay frame: a peer note or a frame of
    ONE_LINE_FRAMES (also behind an app block). A record the owner typed (origin.kind human) never is."""
    origin = first.get("origin")
    if isinstance(origin, dict) and origin.get("kind") == "human":
        return False
    return is_peer(first) or opens_with_frame(first, ONE_LINE_FRAMES)


def relay_reply_problem(records, start, text):
    """The refusal for a reply of more than one non-blank line on a relay turn, else ''. `start` is the index of the
    message that began the turn (last_incoming_index, which leaves out the ack of a send this turn made). The reply is
    exempt when the turn landed something (turn_landed: the report rules judge it), reports something broken
    (RELAY_BROKEN_RE), or asks the owner (an Input Needed item or a prose line ending in `?`). Cost: a regex read of the
    reply, and the records already in hand: the turn's, and the history that landed_in_turn scans for a merge a result
    shows (_merge_firsts, memoised). No file read, no process, no log."""
    if start is None or not one_line_turn_opened(records[start]):
        return ""
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) <= 1 or landed_in_turn(records, start):
        return ""
    if RELAY_BROKEN_RE.search(text) or has_input_needed(text) or prose_questions(text):
        return ""
    return RELAY_ONE_LINE_REASON % len(lines)


# Review-record check: a lane's round PASS claim needs a review record for the PR's live head. See the module docstring.
REVIEW_TRIGGER_RE = re.compile(r"(?i:\bround\s+\d+\b|\breviewer\b)")
REVIEW_PASS_RE = re.compile(r"\bPASS(?:ED)?\b")
# A PASS that a negator governs: the negator, at most one word, then PASS.
REVIEW_NEGATED_RE = re.compile(r"(?i:(?:\b(?:not|never|nor|cannot)|n't)\s+(?:\w+\s+)?)PASS(?:ED)?\b")
# A clause that puts its PASS in the past: stale, replaced, or "was ... before/earlier".
REVIEW_HISTORY_RE = re.compile(
    r"(?i:\b(?:stale|outdated|superseded|invalidated|previously|formerly|no longer)\b"
    r"|\b(?:was|were)\s+(?:\w+\s+){0,2}(?:before|prior|earlier)\b)")
REVIEW_CLAUSE_SPLIT_RE = re.compile(r"[,;]|--")
REVIEW_PR_RE = re.compile(r"(?<![\w&])#(\d+)\b|\bPRs?\s*#?(\d+)\b|/pull/(\d+)\b", re.I)
REVIEW_NO_PR = (
    "Review-record guard: a line of this reply claims a review PASS but names no pull request. Name it as #<n> on that "
    "line, and give it a review record for its live head (`~/.claude/bin/merge <pr> --review-record ... --post` posts it on the PR)."
)
REVIEW_NO_RECORD = (
    "Review-record guard: this reply claims a review PASS for PR #%d, and that PR has no review record for its live head. "
    "Remedy: have the reviewer run `~/.claude/bin/merge %d --review-record --head <the head the reviewer read> "
    "--round <N:ROLE:MODEL:VERDICT> --post`, which posts the log as a comment on PR #%d, then report again."
)
# The record for the live head is posted, but merge's review_state reads it open or held: name that state and its why.
REVIEW_NOT_DONE = (
    "Review-record guard: this reply claims a review PASS for PR #%d, but merge reads its review record for the live head "
    "as %s: %s. Review is not done, so no PASS claim yet. Report the review state as it stands."
)
REVIEW_UNPARSED = (
    "Review-record guard: this reply claims a review PASS for PR #%d, and the newest review record on that PR does not parse, "
    "so merge reads no record from it.%s Remedy: have the reviewer run `~/.claude/bin/merge %d --review-record --head <the head the reviewer "
    "read> --round <N:ROLE:MODEL:VERDICT> --post`, which posts the log as a new comment on "
    "PR #%d, then report again."
)
REVIEW_UNPARSED_CI = (" Cause: the CI line must be the last line before `---`, and nothing may follow it; a line after the CI "
                      "line makes the record unreadable.")


REVIEW_UNREAD = "Review-record guard: UNKNOWN, the check read nothing for PR #%d (%s)."


def review_claims(text):
    """The reply lines that claim a review PASS, outside fences: [(line, PR numbers on it)]. Inline code spans are read as
    their content. A negated PASS, and a PASS whose clause places it in the past, claim nothing."""
    claims, fence = [], ""
    for line in text.splitlines():
        body = QUOTE_PREFIX.sub("", line, count=1).strip()
        marker = body[:3] if body[:3] in ("```", "~~~") else ""
        if marker and (not fence or marker == fence):
            fence = "" if fence else marker
            continue
        if fence:
            continue
        plain = CODE_SPAN.sub(lambda m: m.group(2), body)
        if not REVIEW_TRIGGER_RE.search(plain):
            continue
        if not any(REVIEW_PASS_RE.search(REVIEW_NEGATED_RE.sub(" ", clause)) and not REVIEW_HISTORY_RE.search(clause)
                   for clause in REVIEW_CLAUSE_SPLIT_RE.split(plain)):
            continue
        numbers = [int(g) for m in REVIEW_PR_RE.finditer(plain) for g in m.groups() if g]
        claims.append((body, list(dict.fromkeys(numbers))))
    return claims


def _review_window():
    """The silence window of the review check's reads (hooks/git_reads.py silence_window)."""
    _hooks_on_path()
    import git_reads
    return git_reads.silence_window()


def _gh_json(args, cwd):
    """The parsed JSON of one `gh api` read, or raises: a failed or unparseable read is never an answer. The read has no total
    time: a silent one is stopped on the hook's window and raises _nowindow.ChildHung (decision hang-stop)."""
    import _nowindow  # the one home of a no-window child start (hooks/_nowindow.py)
    # By full path, as merge/merge.py's sh() starts it: Windows CreateProcess reads no PATHEXT, so a bare `gh` skips a gh.cmd shim ahead on PATH.
    # Every argument here is a fixed REST route or flag (a PR number is an int), so a .cmd start through cmd.exe meets no & | < > ^ %.
    run = _nowindow.run([_nowindow.resolve_program("gh"), "api", *args], cwd=cwd or None, capture_output=True, text=True,
                        hang=_review_window())
    if run.returncode:
        raise RuntimeError("gh api exited %d" % run.returncode)
    return json.loads(run.stdout)


def _newest_record(n, comments, merge_mod):
    """(parsed record, body) of the newest review record comment of `comments` (oldest first). No marked comment is
    (None, None); a marked comment that does not parse is (None, its body), so the caller needs no second read."""
    bodies = [c.get("body") or "" for c in comments if isinstance(c, dict)]
    marked = [b for b in bodies if b.splitlines()[:1] == [merge_mod.REVIEW_MARKER]]
    return (merge_mod.parse_review(marked[-1]), marked[-1]) if marked else (None, None)


def _text_after_ci_line(body, merge_mod):
    """True when non-blank text follows the last CI line before the first `---` line: the one cause named for an unparsed record."""
    lines = body.splitlines()
    if "---" in lines:
        lines = lines[:lines.index("---")]
    at = [i for i, line in enumerate(lines) if line == merge_mod.REVIEW_CI_LINE]
    return bool(at) and any(line.strip() for line in lines[at[-1] + 1:])


def review_record_problem(hook, text):
    """(refusal, note) for a lane reply that claims a review PASS. A reply with no claim reads nothing; a session that is not a lane
    runs no `gh` read. A claim with no PR is refused. Else two REST reads (the PR's live head, its issue comments); the newest
    review log must name the PR, and merge's live_review_state must call it done for the live head (_live_state). A read
    of the PR or its comments that could not run, or a merge tool that could not load, is a note with UNKNOWN, never a block.
    A clean-merge read that could not run keeps a stale record stale, so it blocks, with a note that says so. The first hung
    read ends the group, and each PR left unread gets an UNKNOWN note: a hung read of a PR or its comments leaves that PR unread
    too, and a hung clean-merge read leaves only the later ones."""
    claims = review_claims(text)
    if not claims:
        return "", ""
    _hooks_on_path()
    import _nowindow
    if not _on_lane_branch(hook):
        return "", ""
    unnamed = [c for c in claims if not c[1]]
    numbers = list(dict.fromkeys(n for _line, nums in claims for n in nums))
    reasons, notes = ([REVIEW_NO_PR] if unnamed else []), []
    hung = []  # the clean-merge reads a hang stop ended
    for at, n in enumerate(numbers):
        try:
            from guard_merge import merge_module  # the one home of the merge tool lookup (hooks/guard_merge.py)
            merge_mod = merge_module()
            if merge_mod is None:
                raise ImportError("merge/merge.py not found")
            cwd = hook.get("cwd")
            live = _gh_json(["repos/{owner}/{repo}/pulls/%d" % n], cwd)["head"]["sha"]
            pages = _gh_json(["repos/{owner}/{repo}/issues/%d/comments" % n, "-X", "GET", "-f", "per_page=100",
                              "--paginate", "--slurp"], cwd)
            comments = [c for page in pages for c in (page if isinstance(page, list) else [page])]
            rec, body = _newest_record(n, comments, merge_mod)
        except _nowindow.ChildHung as err:  # one silence window a reply, not one a PR: the rest are unknown unread
            notes += [REVIEW_UNREAD % (left, type(err).__name__) for left in numbers[at:]]
            break
        except Exception as err:  # a read that could not run is UNKNOWN, never clear and never a block
            notes.append(REVIEW_UNREAD % (n, type(err).__name__))
            continue
        if rec is None and body is not None:
            cause = REVIEW_UNPARSED_CI if _text_after_ci_line(body, merge_mod) else ""
            reasons.append(REVIEW_UNPARSED % (n, cause, n, n))
        elif not rec or rec["n"] != n:
            reasons.append(REVIEW_NO_RECORD % (n, n, n))
        else:
            state, why = _live_state(merge_mod, rec, live, cwd, hung)
            if state == "open":
                reasons.append(REVIEW_NOT_DONE % (n, state, why))
            elif state != "done":
                reasons.append(REVIEW_NO_RECORD % (n, n, n))
            if getattr(merge_mod, "REVIEW_SURVIVAL_UNKNOWN", None) and merge_mod.REVIEW_SURVIVAL_UNKNOWN in why:
                notes.append("Review-record guard: PR #%d reads stale: %s." % (n, why))
        if hung:  # one silence window a reply: the later PRs are unknown unread
            notes += [REVIEW_UNREAD % (left, _nowindow.ChildHung.__name__) for left in numbers[at + 1:]]
            break
    return " ".join(reasons), " ".join(notes)


def _live_state(merge_mod, rec, live, cwd, hung):
    """(state, why) of `rec` for the live head, from merge/merge_review_read.py live_review_state: the one read `merge --reviewed` makes, so the guard and
    the list agree on a record that survives clean merges of main. Any error reads as stale, so
    a record this check cannot prove done still blocks, as a stale record did before the clean-merge read. `hung` takes each
    read that a hang stop ends. The tool is in its hook mode (merge_module enters it), so each read stops on silence alone."""
    try:
        host = merge_mod.Host(cwd=cwd or None)
        return merge_mod.live_review_state(host, rec, live, host.base, hung=hung)  # a fresh Host: its base is main, as `merge --reviewed` reads it
    except Exception as err:  # never a pass: the record is not proven done
        return "stale", "%s: %s" % (getattr(merge_mod, "REVIEW_SURVIVAL_UNKNOWN", "the clean-merge read is unknown"), type(err).__name__)


def refusal_reason(tools, hold=""):
    """The refusal for refused tools the reply has not raised, and for the triage hold's entries, or ''."""
    held = hold_reason(hold) if hold else ""
    if not tools:
        return held
    names = ", ".join("`%s`" % tool for tool in tools)
    return (held + " " if held else "") + owner_line(
        "Refusal guard (decision refusals-reach-the-owner)",
        "the auto-mode classifier refused %s this session, and the reply does not raise it with the owner. "
        "A refused tool clears when the reply names it in backticks under Input Needed, "
        "or writes \"`<tool_name>`: refusal was right\". "
        "An MCP tool counts by its full name, with or without backticks" % names)


def _marker_path(hook):
    _hooks_on_path()
    import local_time
    return local_time.report_marker_path(hook.get("session_id"))


def rewrite_problems(hook):
    """Reasons for the rewrite that follows a missing-report or a wrong-model refusal, or []. The marker is
    consumed before any check, so a second rewrite finds none and stays quiet. It holds the
    index of the turn's human record, so the spawns are read from the same turn whether or not
    the hook's feedback record counts as human. Fails open on any error."""
    try:
        marker = _marker_path(hook)
        if marker is None:
            return []
        with open(marker, encoding="utf-8") as f:
            idx, _, kind = f.read().strip().partition(" ")
        idx = int(idx)
        os.remove(marker)
        path = hook.get("transcript_path")
        if not path or not os.path.exists(path):
            return []
        records = []
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except Exception:
                    continue
                if isinstance(rec, dict):
                    records.append(rec)
        if idx >= len(records):
            return []
        text = last_reply(hook)
        spawned = spawn_models(records[idx + 1:])
        reasons = []
        models = done_models_problem(text, spawned, spawn_models(records), report_window_models(records, records_since_report(records, text)))
        if kind == NAMES_MARKER:  # the correction of a wrong-name refusal: only the wrong name is judged again
            return [MODELS_REASON % models] if WRONG_NAME_MARK in models else []
        if models:
            reasons.append(MODELS_REASON % models)
        unstarted = unstarted_problem(text, spawned, earlier_replies(records[idx + 1:], text))
        if unstarted:
            reasons.append(unstarted)
        answered = answered_problem(text)
        if answered:
            reasons.append(answered)
        churn = test_churn_problem(text)
        if churn:
            reasons.append(churn)
        notification = notification_markup_problem(text)
        if notification:
            reasons.append(notification)
        hassio = hassio_path_problem(text)
        if hassio:
            reasons.append(hassio)
        recovered = recovered_problem(records, text) if report_shape_ok(text) else ""
        if recovered:
            reasons.append(recovered)
        reasons += plain_form_reasons(text)
        return reasons
    except Exception:
        return []


def _notification_marker_path(hook):
    _hooks_on_path()
    import local_time
    return local_time.notification_marker_path(hook.get("session_id"))


def write_notification_marker(hook):
    """Arm one re-check of the next stop_hook_active rewrite for notification markup. The file holds nothing:
    its existence is the signal, so a turn with no human record arms it too. Fails open."""
    try:
        marker = _notification_marker_path(hook)
        if marker is not None:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            with open(marker, "w", encoding="utf-8"):
                pass
    except Exception:
        pass


def clear_notification_marker(hook):
    """True when a marker was there; it is deleted either way. Fails open."""
    try:
        marker = _notification_marker_path(hook)
        if marker is None:
            return False
        os.remove(marker)
        return True
    except Exception:
        return False


def rewrite_notification_problem(hook):
    """The refusal for a rewrite after this check's own block, or ''. The marker is consumed first, so a second
    rewrite finds none and stays quiet. Only the markup check runs here: the other rewrite checks belong to
    rewrite_problems and a missing-report block. Fails open on any error."""
    try:
        if not clear_notification_marker(hook):
            return ""
        return notification_markup_problem(last_reply(hook))
    except Exception:
        return ""


# The marker's second word after a wrong-name refusal; a missing-report marker holds the index alone.
NAMES_MARKER = "names"


def write_marker(hook, idx, kind=""):
    try:
        marker = _marker_path(hook)
        if marker is not None:
            os.makedirs(os.path.dirname(marker), exist_ok=True)
            with open(marker, "w", encoding="utf-8") as f:
                f.write(("%s %s" % (idx, kind)).strip())
    except Exception:
        pass


# A relayed question (spec past-rulings): a coordinator puts a lane's question in its reply, under Input Needed or as
# a prose line that ends in `?`, so neither check in hooks/call_judge.py sees it. This Stop hook checks it, SYNC, with
# the same candidates and the same item 8 as the question judge, and one more rule: option keys (question-keys).
# Cost: one git process and one Sonnet call (the row's time left, limits.judge_seconds_left) on a Stop whose reply asks
# something; none on any other Stop. The call adds one judge-call guard.log line and a refusal one more.
RELAY_RULE_REASON = owner_line("Past-ruling guard (rule past-ruling)", "%s")
UNVETTED_REASON = owner_line(
    "Unvetted guard (rule past-ruling)",
    "a question to the owner went out without the past-ruling check, which could not run (%s)")
KEYS_REASON = owner_line(
    "Question-keys guard (rule question-keys)",
    "two questions to the owner use the option key(s) %s, so his answer could mean either")
ASK_TEXT_MAX = 6000
# A `?` that ends a sentence: before white space or the line end, and after any closing mark. A `?` inside a URL or a
# code span is no question.
SENTENCE_QUESTION = re.compile(r"\?[*_)\"']*(?:\s|$)")
# A code span: a run of backticks, its text, and a closing run of the same length (CommonMark).
CODE_SPAN = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)")
QUOTE_PREFIX = re.compile(r"^[ ]{0,3}(?:>[ ]?)*")
INDENTED_CODE = re.compile(r"^(?: {4}|\t)")
UNVETTED_AFTER_SENTENCE = re.compile(r"([.?!][*_)\"']*)[ \t]+(?=Unvetted:[ \t]*\S)", re.I)
LIST_ITEM = re.compile(r"^[ ]{0,3}(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)")


def prose_questions(text):
    """The reply's own prose lines that hold a sentence ending in `?` (see prose_question_lines)."""
    return [body for _, body in prose_question_lines(text)]


def input_needed_item_starts(text):
    """Line numbers (from 0) where an Input Needed item starts, whether or not it holds a `?`: the text after the label,
    the first line under it, a list item, a bold lead, and a line after a blank line. A Based on line never starts one,
    and a line outside Input Needed starts none. A pick that asks with no `?` is a question of its own."""
    _hooks_on_path()
    import question_form
    found, inside, first, blank = [], False, False, True
    for number, line in enumerate(text.splitlines()):
        inner = QUOTE_PREFIX.sub("", line, count=1)
        body = inner.strip()
        label = LABEL_RE.match(body)
        name = label.group(1).strip().rstrip(":").strip() if label else None
        if name in LABEL_ORDER:
            inside, first, blank = name == "Input Needed", True, False
            if inside and body[label.end():].strip(" :*_"):
                found.append(number)
                first = False
            continue
        if not body or not inside:
            blank = not body
            continue
        starts = first or blank or bool(LIST_ITEM.match(inner)) or bool(label)
        if starts and not question_form.is_based_line(inner):
            found.append(number)
        first = blank = False
    return found


def relay_questions(whole, asked):
    """The questions of `whole` that the judge was given in `asked`, one piece each with its own Based on lines
    (question_form.split_questions). With an Input Needed item the judge read the tail of `whole`, so that tail is cut;
    else it read the prose question lines, so a question line that is not in `asked` is left out."""
    _hooks_on_path()
    import question_form
    if has_input_needed(whole):
        starts = [n for n, _ in prose_question_lines(asked)] + input_needed_item_starts(asked)
        return question_form.split_questions(asked, starts)
    pieces = question_form.split_questions(whole, [n for n, _ in prose_question_lines(whole)])

    def seen(piece):  # asked_text puts an Unvetted marker that follows a question's sentence on a line of its own
        first = QUOTE_PREFIX.sub("", (piece.splitlines() or [""])[0], count=1).strip()
        return UNVETTED_AFTER_SENTENCE.sub(r"\1\n", first).split("\n")[0] in asked
    return [p for p in pieces if seen(p)]


def prose_question_lines(text):
    """(line number from 0, line) of the reply's own prose lines that hold a sentence ending in `?`, outside fenced
    code, indented code and code spans. A blockquote line counts. Indented code opens after a blank line or another
    code line, as in CommonMark; inside a list an indented line is list text, never code."""
    found, fenced, code_ok, in_list = [], False, True, False
    for number, line in enumerate(text.splitlines()):
        inner = QUOTE_PREFIX.sub("", line, count=1)
        body = inner.strip()
        if body.startswith("```"):
            fenced, code_ok = not fenced, True
            continue
        if fenced:
            continue
        if not body:
            code_ok = True
            continue
        indented = bool(INDENTED_CODE.match(inner))
        if code_ok and indented and not in_list:
            continue  # code_ok stays True: the next indented line is code too
        code_ok = False
        if LIST_ITEM.match(inner):
            in_list = True
        elif not indented:
            in_list = False
        if SENTENCE_QUESTION.search(CODE_SPAN.sub("", body)):
            found.append((number, body))
    return found


def has_input_needed(text):
    """True when the reply's Input Needed label holds an item (hooks/reply_judge.py, the one reader)."""
    if "input needed" not in text.casefold():
        return False
    try:
        _hooks_on_path()
        from reply_judge import has_input_needed as home
        return home(text)
    except Exception:
        return True  # an unreadable reader means the item is judged, never skipped


def asked_text(text):
    """The text that asks the owner something, capped from the front so the end of a report stays: the whole text
    when Input Needed holds an item, else its prose question lines with its `Unvetted:` lines, else ''. The
    Unvetted lines stay so the Unvetted remedy can be met in a prose question."""
    if has_input_needed(text):
        return text[-ASK_TEXT_MAX:]
    questions = prose_questions(text)
    if not questions:
        return ""
    _hooks_on_path()
    import question_form  # the one home of the Unvetted line
    # An Unvetted marker after the question's own sentence, on its line, goes on a line of its own.
    questions = [UNVETTED_AFTER_SENTENCE.sub(r"\1\n", q) for q in questions]
    unvetted = [line.strip() for line in text.splitlines() if question_form.UNVETTED_LINE.match(line)]
    return "\n".join(questions + [u for u in unvetted if u not in questions])[-ASK_TEXT_MAX:]


def cannot_run(asked, why):
    """The Unvetted refusal for a check that could not run, or '' when the asked text carries its own
    `Unvetted:` line. The marker is read only here, so it never skips a check that can run."""
    _hooks_on_path()
    import question_form
    return "" if question_form.has_unvetted(asked) else UNVETTED_REASON % why


HOOK_STARTED = []  # [the hook's time.monotonic reading at the start of main()]: the past-ruling call waits the time left after it


def past_ruling_problem(asked, cwd, whole=None, session=None):
    """The refusal text for asked text that a past ruling may decide, or that could not be checked, else ''.
    `whole` is the full text the question sits in (its Based on lines need not end in `?`); `asked` when none.
    `session` is the hook's session id, which the guard.log line carries."""
    _hooks_on_path()
    import question_form
    candidates, unknown = question_form.past_rulings(asked, repo_root(cwd) or cwd or os.getcwd())
    print(question_form.unknown_line(unknown), file=sys.stderr)
    unreadable = question_form.unreadable_sources(unknown)
    if unreadable:
        return cannot_run(asked, "; ".join(unreadable))
    import call_judge  # the one home of item 8, its model and its time limit
    import decision_watch
    units = relay_questions(whole or asked, asked)  # cut once: the judge reads them under labels, and the refusal counts them
    prompt = ("Review this text, which a session sends the owner and which asks him something:\n<<<\n" + asked
              + "\n>>>\nJudge only item 8 below. Answer {\"ok\": true} at once when no listed ruling settles what "
              "it asks.\n8. " + call_judge.PAST_RULING_ITEM + "\nReply JSON only: {\"ok\": true} or {\"ok\": false, "
              "\"item\": 8, \"reason\": \"<the listed id, the ruling's date, and what it decides, one line>\", "
              "\"questions\": [\"<label>\", ...]}."
              + question_form.candidates_block(candidates, unknown, units))
    import limits  # the one home of the judge's time left
    started = HOOK_STARTED[0] if HOOK_STARTED else time.monotonic()
    verdict, error = decision_watch.invoke_model(
        prompt, timeout=limits.judge_seconds_left(started),
        shape=call_judge.OK_SHAPE, row="report guard past-ruling check", log_as=("Stop", session))
    if error:
        return cannot_run(asked, " ".join(str(error).split()))
    if verdict.get("ok") is not False:
        return ""
    reason = verdict.get("reason")
    reason = reason.strip() if isinstance(reason, str) and reason.strip() else ""
    ids = question_form.candidate_ids(question_form.shown_candidates(candidates, unknown))
    if question_form.ruling_cite(reason, ids, strict=True) != "cited":
        return cannot_run(asked, "the review cited a record that was not in the list")
    # A listed ruling named in a unit's own Based on (ruling) line passes that unit by code, whatever the judge answered;
    # the judge's labels only narrow which units are refused.
    text = question_form.past_ruling_text(reason, ids, candidates, units, verdict.get("questions"), whole or asked)
    if not text:
        return ""
    try:
        # Cost: one appended guard.log line per refusal, no new file and no process. Reader: the guard cull
        # (lint/guard_log_report.py), which weighs the false alarms of rule past-ruling. A log that cannot be
        # written never turns the refusal into an Unvetted one. The line's matched field holds the model call's durations.
        import guard_core
        guard_core.set_log_session(session)
        guard_core.record("Stop", "deny", question_form.PAST_RULING_RULE, decision_watch.with_durations(verdict))
    except Exception as exc:
        print("past-ruling log line not written: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
    return RELAY_RULE_REASON % text


def since_last_message(after):
    """The records after the last user record that is not a tool result: an owner message or a peer's message. A
    past-ruling check reads only the replies to that message, so an older question is not judged again."""
    start = 0
    for i, rec in enumerate(after):
        content = (rec.get("message") or {}).get("content")
        if rec.get("type") != "user" or rec.get("isSidechain"):
            continue
        if isinstance(content, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            continue
        start = i + 1
    return after[start:]


def earlier_replies(after, text):
    """The assistant text replies since the last human message, without the reply being judged."""
    texts = []
    for rec in after:
        content = (rec.get("message") or {}).get("content")
        if rec.get("type") != "assistant" or rec.get("isSidechain") or not isinstance(content, list):
            continue
        parts = [b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"]
        if parts:
            texts.append("\n".join(parts))
    if texts and texts[-1].strip() == text.strip():
        texts.pop()
    return texts


def question_keys_problem(after, text):
    """The refusal text when two questions share an option key (question_form.key_overlap), else ''."""
    if "input needed" not in text.casefold():
        return ""
    _hooks_on_path()
    import question_form
    clash = question_form.key_overlap(text, earlier_replies(after, text))
    return KEYS_REASON % clash if clash else ""


def relay_reasons(after, text, cwd, session=None):
    """Refusals for the questions the reply relays to the owner, read from every assistant text since the last
    human message. An error in the option-key check allows, with one stderr line. An error in the past-ruling check
    is a check that could not run, so it refuses as Unvetted."""
    reasons = []
    try:
        reasons.append(question_keys_problem(after, text))
    except Exception as exc:
        print("question-keys check failed open: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
    try:
        whole = "\n\n".join(earlier_replies(since_last_message(after), text) + [text])
        asked = asked_text(whole)
        if asked:
            try:
                reasons.append(past_ruling_problem(asked, cwd, whole, session))
            except Exception as exc:
                print("past-ruling check failed: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
                reasons.append(cannot_run(asked, "the check failed with " + type(exc).__name__))
    except Exception as exc:
        print("past-ruling check could not start: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
    return [r for r in reasons if r]


def rewrite_relay(hook):
    """The relay refusals for the rewrite that follows a block: it is checked again, so a rewrite that keeps a ruled
    question is refused again. At most one model call per Stop."""
    try:
        path = hook.get("transcript_path")
        records = read_transcript(path) if path and os.path.exists(path) else []
        return relay_reasons(records_after_last_human(records), last_reply(hook), hook.get("cwd"), hook.get("session_id"))
    except Exception as exc:
        print("relay check on a rewrite failed open: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return []


HOLD_TIER = "triage"
HOLD_RULE = "session-tiers"  # glossary-ok: the decision's existing id, as HOLD_REASON cites it (its check name must stay a literal); the guard.log line carries it
HOLD_REASON = owner_line(
    "Triage hold (decision session-tiers)",
    "the newest roadmap build prints stalled step lines for %s, and the reply does not name each one under "
    "Input Needed")
# A Bash command that runs the roadmap build: python, its flags, then a path that ends in build.py. A quoted or
# piped mention (cat build.py, grep 'python3 build.py') is no run.
BUILD_CALL_RE = re.compile(r"(?:^|[\s;&|(])python[\d.]*\s+(?:-\S+\s+)*(?:\S*/)?build\.py(?=[\s;&|)]|$)")


def _roadmap_build_prefix():
    """build.STALLED_LINE, the one emitter's line prefix (skills/roadmap/build.py), loaded only when a build ran."""
    import importlib.util
    path = os.path.join(HERE, "..", "skills", "roadmap", "build.py")
    spec = importlib.util.spec_from_file_location("roadmap_build_for_hold", path)
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, os.path.dirname(path))
    spec.loader.exec_module(module)
    return module.STALLED_LINE


def _result_text(content):
    if isinstance(content, list):
        content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict))
    return content if isinstance(content, str) else ""


# The verdict line bin/verdict prints for a run: `PASS|FAIL|SKIP <cmd> ... log=<path>`.
VERDICT_LOG_RE = re.compile(r"^(?:PASS|FAIL|SKIP) .* log=(\S+)\s*$", re.M)
VERDICT_RUN_HEADER = "=== verdict run "


def _verdict_log_text(path):
    """The last run's text in the verdict log at `path` (a log can hold several runs, each under a header line),
    or None when the file is missing or unreadable."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except Exception:
        return None
    cut = text.rfind(VERDICT_RUN_HEADER)
    return text if cut < 0 else text[cut:]


def stalled_entries(records):
    """The entries ("<step id>" or "item <n>") of the newest roadmap build output in `records`: each line
    `<STALLED_LINE>: <id> (...)` or `<STALLED_LINE>: item <n> (...)`. An unknown line is no entry. A newer build
    that prints none leaves none. Cost: no process, and the build module loads only when a build ran."""
    runs, text = set(), None
    for rec in records:
        if rec.get("isSidechain"):
            continue
        for use in tool_uses(rec):
            inp = use.get("input")
            if use.get("name") in SHELL_TOOLS and isinstance(inp, dict) and BUILD_CALL_RE.search(str(inp.get("command", ""))):
                runs.add(use.get("id"))
        for result in tool_results(rec):
            if result.get("tool_use_id") in runs:
                shown = _result_text(result.get("content"))
                logged = VERDICT_LOG_RE.search(shown)
                if logged:  # a run through verdict shows failure lines only; its log holds the build's own lines
                    shown = _verdict_log_text(logged.group(1))
                    if shown is None:
                        continue  # a missing or unreadable log reads as no entries for this run; the older ones stand
                text = shown
    if not text:
        return []
    line = re.compile(r"^%s: (?:item (\d+)|(?!unknown )([^\s()]+)) \(" % re.escape(_roadmap_build_prefix()), re.M)
    return ["item " + n if n else step for n, step in line.findall(text)]


def _names_every(section, entries):
    for entry in entries:
        item = re.fullmatch(r"item (\d+)", entry)
        pattern = r"(?<![\w-])item\s+%s(?!\d)" % item.group(1) if item else r"(?<![\w-])%s(?![\w-])" % re.escape(entry)
        if not re.search(pattern, section, re.I if item else 0):
            return False
    return True


def triage_hold(hook, records, active):
    """The entries, joined, when this is a triage session whose newest roadmap build prints a stalled entry, else ''.
    A Stop after a refusal is released when Input Needed names every entry. An owner override lifts the hold, and a
    one-act override is spent here, after every other release has been ruled out. Fails open on any error."""
    try:
        entries = stalled_entries(records)
        if not entries:
            return ""
        _hooks_on_path()
        from guard_merge import _own_role_proved
        if not _own_role_proved(hook.get("transcript_path"), HOLD_TIER, hook.get("session_id") or "", hook.get("cwd")):  # glossary-ok: HOLD_TIER is the existing name
            return ""
        if active and _names_every(input_needed_section(last_reply(hook)), entries):
            return ""
        import override
        if override.take(hook.get("session_id"), None, override.now(), HOLD_RULE) in override.LIFTS:
            return ""
        # The hold logs its own refusal, as refuse() does, so a bare `override` typed at it binds to this rule and not
        # to some other recent refusal. Cost: one appended guard.log line per held Stop; reader: override._recent_refusal.
        try:
            import guard_core
            guard_core.set_log_session(hook.get("session_id"))
            guard_core.record("Stop", "deny", HOLD_RULE, "")
        except Exception as exc:
            print("triage hold log line not written: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return ", ".join(entries)
    except Exception as exc:
        print("triage hold failed open: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return ""


MODEL_LINE_REASON = (
    "The owner's model hold is on (model %s) and this turn started agents: open your reply with one line that says so, in "
    "this form: `Model %s is on for %s; say \"no %s\" to end it.` Only the reply that is your report, which ends the "
    "hold, goes without it. (rule agent-model-cap, the owner's model name)")
MODEL_LINE_WHY_MAX = 80  # characters of the owner's words the reason offers as the line's <why>


def _turn_spawned(records, hook):
    """True when the current turn holds a spawn call of the main session: the guard's spawn names (guard.SPAWN_TOOLS and
    guard.WORKFLOW_TOOL). The turn starts at the last incoming message (last_incoming_index: the owner's typed prompt, a
    machine notice such as a task-notification, or a peer message, never a tool_result record), read with the ack map as the
    other turn readers read it: a peer's reply to a send of this turn is an ack and starts no turn. An agent's own call
    (isSidechain) is no spawn of the session. A guard that does not load cannot say, so it counts no spawn (it asks for no
    line)."""
    start = last_incoming_index(records, _turn_acks(records, hook))
    turn = records if start is None else records[start + 1:]
    if guard is None:
        _load_guard()
    if guard is None:
        return False
    names = tuple(guard.SPAWN_TOOLS) + (guard.WORKFLOW_TOOL,)
    return any(b.get("name") in names for rec in turn if not rec.get("isSidechain") for b in tool_uses(rec))


def model_line_problem(hook, records, reply):
    """The reason the reply must carry the model line, or "". While the session's judged model hold is live
    (override.model_override, the one reader the guard also uses: no write here, so the line and the guard cannot
    disagree) and the current turn spawned an agent (_turn_spawned), the reply carries one line
    `Model <m> is on for <why>; say "no <m>" to end it.` A turn that spawned nothing asks for none: the line is there to
    show the model an agent runs on. A reply that is a report ends the hold and needs none, and a hold a keyword grant wrote
    (it names no model) asks for none. A rewrite (stop_hook_active) is never asked again: main checks this before that
    branch. Cost: one open of the pass file, none when it is absent; a hold that ends at the report also reads the replies
    and typed prompts since it from `records`, in memory; the spawn read walks the turn's records once."""
    if report_shape_ok(reply or ""):
        return ""
    import override  # the hooks folders are on sys.path (_hooks_on_path)
    hold = override.model_override(hook.get("session_id"), hook.get("transcript_path"), records, report_shape_ok)
    if not hold or not hold.get("judged") or not _turn_spawned(records, hook):
        return ""
    model = hold["model"]
    if re.search(r'^Model %s is on for .+; say "no %s" to end it\.$' % (re.escape(model), re.escape(model)),
                 reply or "", re.M):
        return ""
    why = " ".join((hold.get("said") or "").replace(";", ",").split()).rstrip(".!?")[:MODEL_LINE_WHY_MAX] or "<his words>"
    return MODEL_LINE_REASON % (model, model, why, model)


# Search-claim check (decision search-claim-matches-search, rule search-claim-matches-search). Incident, Nov 30: three
# `Sheet check:` lines went out before any search ran, and a "no merge queue" reached the owner after a search of two files
# that were not the sheet. A reply line `Sheet check: <words> -> <result>` must rest on a search that ran earlier in the
# session, whose pattern holds each word and whose path covers the open sheet (lint/search_claims.py). A reply that asks a
# question and says "no X" of a place (the repo, the sheet, PRs, branches) must carry a Sheet check line that says none, and
# a none "in any state" of PRs needs a PR search that lists every state.
SEARCH_CLAIM_CHECK = "Search-claim guard"
SEARCH_CLAIM_REASON = owner_line(
    SEARCH_CLAIM_CHECK, "a Sheet check line or a none asked of the owner rests on no search this session over the place it names")
SEARCH_CLAIM_CUE_RE = search_claims.CUE_RE  # the cheap first test: no match, no further read
_SEARCH_NONE_VERBS = (r"(?:has|have|had|holds?|contains?|names?|lists?|mentions?|shows?|adds?|exists?|matche?s?|plans?|"
                      r"builds?|defines?|records?|finds?|found|" + _clause.EXISTENTIAL_PATTERN + r")")
SEARCH_NONE_RE = re.compile(
    r"\b" + _SEARCH_NONE_VERBS + r"\s+(?:no|none)\b|^\W*(?:no|none)\b[^.!?\n]*?\b" + _SEARCH_NONE_VERBS + r"\b"
    r"|\bnone\s+(?:found|exists?)\b", re.I)
SEARCH_PLACE_RE = re.compile(
    r"\b(?:sheet|ledger|repo|repository|PRs?|pull\s+requests?|branch(?:es)?)\b|\b(?:on|in|at|of|from)\s+(?:origin/)?main\b",
    re.I)
# A none arms the Sheet check demand only when it names the open sheet, the ledger or open work, or says "the repo has no".
# A none of a branch or a PR beside a question is no claim about the sheet.
SEARCH_ARM_RE = re.compile(
    r"\b(?:open\s+sheet|the\s+sheet|ledger|open\s+work)\b|\bthe\s+repo(?:sitory)?\s+(?:has|have|had)\s+no\b", re.I)
SEARCH_EVERY_STATE_RE =re.compile(r"\b(?:any|every|all)\s+states?\b", re.I)
SEARCH_PR_RE = re.compile(r"\b(?:PRs?|pull\s+requests?)\b", re.I)
SEARCH_NEGATED_RE = re.compile(r"\bnot\b|n['’]t\b|\bnever\b|\bcannot\b", re.I)
SEARCH_LISTED_MAX = 5  # most lines one refusal lists


def _search_reply_index(records):
    """The index of the last main-session record that holds reply text, else the record count: a search counts only when
    its call comes before it."""
    for i in range(len(records) - 1, -1, -1):
        rec = records[i]
        content = (rec.get("message") or {}).get("content")
        if (rec.get("type") == "assistant" and not rec.get("isSidechain") and isinstance(content, list)
                and any(isinstance(b, dict) and b.get("type") == "text" and b.get("text") for b in content)):
            return i
    return len(records)


def _none_sentences(rows):
    """The sentences of `rows` (the reply's own prose) that say none of a place, outside quotes and code, and that no
    negation, modal or condition shapes. A Sheet check line is the form itself and is skipped."""
    found = []
    for body in rows:
        if search_claims.SHEET_LINE_RE.match(body):
            continue
        for sentence in SENTENCE_SPLIT_RE.split(body):
            plain = QUOTED_RE.sub(" ", CODE_SPAN.sub(" ", sentence))
            if (not sentence.rstrip("*_)\"' ").endswith("?") and SEARCH_NONE_RE.search(plain)
                    and SEARCH_PLACE_RE.search(plain) and not SEARCH_NEGATED_RE.search(plain)
                    and not ANSWERED_MODAL_RE.search(plain) and not ANSWERED_CONDITION_RE.search(plain)):
                found.append(sentence.strip())
    return found


def search_claim_rows(text):
    """The rows of `text` that make a claim: its own prose, outside fences and blockquotes with no report label. The one
    row reader of the Sheet check line, for the Stop check below and for the send-time check (hooks/guard_search_claim.py)."""
    return [body for body, ok in _read_quote(_prose_rows(text, questions=True)) if ok]


BOX_LABEL_RE = re.compile(r"^\s*[A-Z][A-Za-z ]{0,24}(?:\([a-z ]+\))?:\s+")  # `Problem (risk): ` opens a line of a question box


def armed_none_sentences(rows, labelled=False):
    """The sentences of `rows` that say none of the open sheet, the ledger, open work or "the repo has no" (SEARCH_ARM_RE):
    the nones that demand a Sheet check line. `labelled`: each row of a question box opens with a label (`Problem (risk):`)
    that is cut first, so the sentence under it reads as a sentence. A Sheet check line keeps its label, being the form."""
    if labelled:
        rows = [row if search_claims.SHEET_LINE_RE.match(row) else BOX_LABEL_RE.sub("", row, count=1) for row in rows]
    return [s for s in _none_sentences(rows) if SEARCH_ARM_RE.search(s)]


def search_claim_problem(records, text, path):
    """The refusal for a reply whose Sheet check line rests on no earlier search that covers the sheet, whose
    none asked of the owner carries no Sheet check line that says none, or whose none "in any state" of PRs rests on no PR
    search over every state; else ''. A quoted or fenced row and a blockquote with no report label claim nothing. Cost:
    one pass over the reply, and over the records in hand for a claim; agent files are read only for a line the session's
    own searches leave unbacked."""
    if not SEARCH_CLAIM_CUE_RE.search(text):
        return ""
    rows = search_claim_rows(text)
    claims = [c for c in (search_claims.sheet_check_claim(body) for body in rows) if c]
    asked = any(QUESTION_MARK_RE.search(QUOTED_RE.sub("", CODE_SPAN.sub(" ", body))) for body in rows)
    nones = _none_sentences(rows) if asked else []
    armed = [s for s in nones if SEARCH_ARM_RE.search(s)]
    every_state = [s for s in nones if SEARCH_EVERY_STATE_RE.search(s) and SEARCH_PR_RE.search(s)]
    if not claims and not armed and not every_state:
        return ""
    found = search_claims.searches(records[:_search_reply_index(records)])
    unbacked = [c for c in claims if not search_claims.backed(c, found)]
    if unbacked:
        found += search_claims.agent_searches(path)
        unbacked = [c for c in claims if not search_claims.backed(c, found)]
    bad = [c.line for c in unbacked]
    if armed and not any(c.none for c in claims):
        bad.append(armed[0])
    if every_state and not search_claims.every_state_pr_search(claims, found):
        bad += [s for s in every_state if s not in bad]
    return SEARCH_CLAIM_REASON + cut_list.bulleted(bad, SEARCH_LISTED_MAX) if bad else ""


def mark_turn_landed(records, hook, text):
    """True when the turn a marked reply closes landed something, read for a lane with no human record and for the
    stop_hook_active re-check: the turn the last incoming message began, and the records after the last closing reply (a plain
    peer reply mid-turn counts as incoming, so a commit before it is read from the closing reply). False for an unmarked reply
    and on any read error, which the caller's own checks then judge."""
    if not text.lstrip().startswith(QUIET_REPORT_MARK):
        return False
    try:
        first = last_incoming_index(records, _turn_acks(records, hook), queued=True, after_reply=True, notice_frames=QUEUED_NOTICE_FRAMES)
        if first is not None and landed_in_turn(records, first):
            return True
        closing = [i for i, rec in enumerate(records[:-1]) if rec.get("type") == "assistant" and not list(tool_uses(rec))
                   and any(b.get("type") == "text" for b in (rec.get("message") or {}).get("content") or [] if isinstance(b, dict))]
        return turn_landed(records[closing[-1] + 1 if closing else 0:])
    except Exception:
        return False


def unlisted_page_call_problem(records):
    """The refusal text for the page database writes in `records` by tool names settings.json does not list, so no check
    judged them (rule page-call-unlisted), else ''. A failed call and a known read are none, and a later write of the same
    documents by a listed name clears one."""
    failed, owed = None, []
    for rec in records:
        for use in tool_uses(rec):
            name, inp = use.get("name"), use.get("input")
            if not isinstance(inp, dict) or not is_page_call(name, inp) or page_call_is_read(name, inp):
                continue
            failed = failed_tool_use_ids(records) if failed is None else failed
            if use.get("id") in failed:
                continue
            _hooks_on_path()
            import shared_names
            docs = written_docs(inp)
            if name in shared_names.PAGE_HOOK_TOOLS:
                owed = [(other, sent) for other, sent in owed if not sent <= docs]
            else:
                owed.append((name, docs))
    if not owed:
        return ""
    return owner_line(
        "page-call-unlisted", "no check judged the page write by %s, a tool name the settings do not list; "
        "the same write is owed again through db_write" % ", ".join("`%s`" % n for n in dict.fromkeys(n for n, _ in owed)))


def unlisted_page_call_refusal(records):
    """unlisted_page_call_problem of a Stop's own window, or '' with one stderr line when the check cannot run."""
    try:
        return unlisted_page_call_problem(records)
    except Exception as exc:
        print_unknown("page-call-unlisted guard", exc, "the page calls went unchecked")
        return ""


def main():
    HOOK_STARTED[:] = [time.monotonic()]
    try:
        return _stop_hook()
    finally:
        HOOK_STARTED.clear()  # a later call in the same process (a test) counts from its own start


def _stop_hook():
    try:
        hook = json.load(sys.stdin)
    except Exception:
        return
    if not isinstance(hook, dict):
        return
    if hook.get("hook_event_name") != "Stop":
        return
    path = hook.get("transcript_path")
    hold = ""
    active = bool(hook.get("stop_hook_active"))
    records, read_failed = [], False
    if path and os.path.exists(path):
        try:
            records = read_transcript(path)  # the one read of a plain Stop: the hold and the checks below share it
        except Exception:
            read_failed = True
        try:
            hold = triage_hold(hook, records, active)
        except Exception:
            pass
    if active:
        pending_refusals(hook, last_reply(hook))  # clears what the rewrite names; never blocks on a refusal
        reasons = rewrite_problems(hook)
        marked = rewrite_notification_problem(hook)  # a block of the notification check armed this re-check
        if marked and marked not in reasons:  # a missing-report block's rewrite checks the markup already
            reasons.append(marked)
        reasons += rewrite_relay(hook)
        unlisted = unlisted_page_call_refusal(records_after_last_human(records))  # the calls made since the block
        if unlisted:
            reasons.append(unlisted)
        try:  # a rewrite that keeps the mark must still be a clean one-line report
            reply = last_reply(hook)
            mark = quiet_mark_problem(reply, mark_turn_landed(records, hook, reply)) if isinstance(reply, str) else ""
            if mark:
                reasons.append(mark)
        except Exception:
            pass
        if hold and not reasons:
            held = hold_reason(hold)  # the hold logged its own line: `refused` is here for the closing tag
            emit_stop({"decision": "block", "reason": held}, refused=[held])
            return
        if hold:
            reasons.insert(0, hold_reason(hold))
        if reasons:
            emit_stop({"decision": "block", "reason": " ".join(reasons)},
                      refused=reasons, session=hook.get("session_id"))
        else:  # nothing blocks: a failed judge's alert stays on screen, as telling Claude would start a turn on each failed call
            home = sys.modules.get("decision_watch")
            if home:
                home.drop_judge_events()
            emit_stop(None)
        return
    # A marker left by a rewrite that never ran must not reach a later turn: only the Stop
    # straight after a missing-report block may consume one.
    try:
        os.remove(_marker_path(hook))
    except Exception:
        pass
    clear_notification_marker(hook)

    # Route-row flags ride in the systemMessage of whichever line this Stop prints, and never change its decision.
    # The refusals file is read for them before pending_refusals settles it.
    route = refusal_route_flags(hook)

    def finish(payload, missing_report=False, refused=()):
        if route:
            payload = dict(payload or {})
            payload["systemMessage"] = " ".join(filter(None, [payload.get("systemMessage"), *route]))
        emit_stop(payload, missing_report, refused, hook.get("session_id"))

    # The hand-off cite reads the refusals file before pending_refusals settles it away.
    reply = last_reply(hook)  # one read of the reply for the hand-off cite, the refusals and the report checks
    model_line = ""
    try:  # a live model hold asks a reply that spawned an agent for one line, until the report or his next typed prompt ends the hold
        model_line = model_line_problem(hook, records, reply)
    except Exception as exc:  # a read that could not run is UNKNOWN, never a block
        print("model-line guard: UNKNOWN, the check did not run (%s), so the hold went unchecked."
              % type(exc).__name__, file=sys.stderr)
    hand_off, hand_note = "", ""
    try:
        _hooks_on_path()
        hand_off, hand_note = hand_off_problem(hook, reply)
    except Exception as err:  # a read that could not run is UNKNOWN, never clear
        hand_note = "Hand-off guard: UNKNOWN, the check did not run (%s)." % type(err).__name__

    # The cannot-claim check reads the refusals file here too, and only when a line claims. A read that fails skips it.
    cannot_refused = ()
    try:
        if cannot_lines(reply):
            cannot_refused = refused_tools(hook)
    except Exception as exc:
        cannot_refused = None
        print("cannot-claim guard: UNKNOWN, the check did not run (%s), so the claims went unchecked."
              % type(exc).__name__, file=sys.stderr)

    # Every Stop, landed or not, settles the refusals file; the reason joins whichever block follows.
    pending = pending_refusals(hook, reply)
    refusal = refusal_reason(pending, hold)  # the triage hold joins the refusals
    # `refusal` is one text for two checks, the hold and the refused tools: the log and the closing tag read each alone.
    refusal_checks = [hold_reason(hold) if hold else "", refusal_reason(pending)]

    def per_check(reasons):
        return [part for r in reasons for part in (refusal_checks if r == refusal else [r])]

    def stop_for_refusal():
        finish({"decision": "block", "reason": refusal} if refusal else None, refused=refusal_checks)

    if not path or not os.path.exists(path):
        return stop_for_refusal()

    if read_failed:
        return stop_for_refusal()

    last_human_idx = None
    for i, rec in enumerate(records):
        if is_last_human(rec):
            last_human_idx = i

    text = reply
    # The pick check reads the turn after the last incoming message, a peer's included (a lane's input),
    # and runs whether or not the transcript holds a human record. Landing and the report's shape still
    # anchor on the last human message.
    incoming = last_incoming_index(records)
    turn = records if incoming is None else records[incoming + 1:]
    after = [] if last_human_idx is None else records[last_human_idx + 1:]
    route += success_route_flags(hook, after)
    note = ""
    pick_reason = ""
    try:
        try:
            relayed = relayed_question(records, text)
        except Exception:  # a relay check that could not run reads as no relay, so the older checks still run
            relayed = False
        pick_reason, note = question_problem(records, turn, text, hook, relayed=relayed)
    except Exception:
        pass
    # The chat-form refusal joins last, so each other check's reason still opens the refusal.
    page_form = ""
    if pick_reason == ON_PAGE_FORM_REASON:
        page_form, pick_reason = pick_reason, ""
    review, review_note = "", ""
    try:
        review, review_note = review_record_problem(hook, text)
    except Exception as err:  # a check that could not run is UNKNOWN, never silence and never a block
        review_note = "Review-record guard: UNKNOWN, the check did not run (%s)." % type(err).__name__
    notification, notification_note = "", ""
    try:
        notification = notification_markup_problem(text)  # every Stop, with or without a human record
    except Exception as err:  # a check that could not run is UNKNOWN, never silence and never a block
        notification_note = "Notification-markup guard: UNKNOWN, the check did not run (%s)." % type(err).__name__
    note = " ".join(filter(None, [note, hand_note, review_note, notification_note]))
    relay = []
    if last_human_idx is not None:  # a transcript with no human message never ran the relay and answered checks
        relay = relay_reasons(after, text, hook.get("cwd"), hook.get("session_id"))
        try:
            relay.append(answered_problem(text))  # one block per turn, joined with any other reason, landed or not
        except Exception:
            pass
        try:
            relay.append(test_churn_problem(text))
        except Exception:
            pass
        try:
            relay.append(hassio_path_problem(text))
        except Exception:
            pass
        try:
            relay.append(placeholder_problem(text))
        except Exception:
            pass
    # A session that no owner typed in, such as a lane fed by peers, is read from its last message.
    relay.append(unlisted_page_call_refusal(turn if last_human_idx is None else after))
    relay.append(notification)
    try:
        relay.append(mail_claim_problem(records, turn, text))
    except Exception as exc:  # a read that could not run is UNKNOWN, never a block
        print("mail receipt guard: UNKNOWN, the check did not run (%s), so the claims went unchecked."
              % type(exc).__name__, file=sys.stderr)
    try:
        relay.append(mail_answer_problem(records))
    except Exception as exc:
        print("mail answer guard: UNKNOWN, the check did not run (%s), so no take was judged."
              % type(exc).__name__, file=sys.stderr)
    cannot = ""
    if last_human_idx is not None and cannot_refused is not None:
        try:
            # A try backs a claim only in this turn: after the last message, a peer's included. A peer's reply to a send of
            # this turn is an ack and starts no turn, as in the question check.
            acks = _turn_acks(records, hook)
            idx = last_incoming_index(records, acks)
            ack_turn = records if idx is None else records[idx + 1:]
            cannot = cannot_problem(ack_turn, text, cannot_refused)
        except Exception as exc:
            print("cannot-claim guard: UNKNOWN, the check did not run (%s), so the claims went unchecked."
                  % type(exc).__name__, file=sys.stderr)
    search_claim = ""
    try:
        search_claim = search_claim_problem(records, text, path)
    except Exception as exc:  # a read that could not run is UNKNOWN, never a block
        print("search-claim guard: UNKNOWN, the check did not run (%s), so the claims went unchecked."
              % type(exc).__name__, file=sys.stderr)
    landed = False
    mark_landed = last_human_idx is None and mark_turn_landed(records, hook, text)
    if last_human_idx is not None:
        # Git writes and landing tools are read over the owner's whole turn. A tool result that shows a merge is read only
        # from the start of the turn that the last message after a closing reply began, a queued owner prompt or a notice
        # included: a notice that arrives between two tool calls joins its turn and starts none, so the merge shown before it is
        # not lost. One merge earns one report, and a turn that lands one ends with it whoever started it (rule
        # output-landing-turn-ends-with-report).
        # A Stop hook's feedback record is a human record to the checks above, but it begins no turn here (the correction
        # answers the turn the hook refused), so the turn starts at the last human record that is not that feedback.
        human_start = max((i for i, rec in enumerate(records) if is_last_human(rec) and not is_stop_feedback(rec)), default=last_human_idx)
        turn_start = human_start
        try:
            turn_start = max(turn_start, last_incoming_index(records, _turn_acks(records, hook), queued=True, after_reply=True, notice_frames=QUEUED_NOTICE_FRAMES) or 0)
        except Exception as exc:
            print("queue-merge read: UNKNOWN, the turn's start could not be read (%s), so a merge shown in a tool result "
                  "is read from the owner's last prompt." % type(exc).__name__, file=sys.stderr)
        landed = turn_landed(records[human_start + 1:], history=records, start=turn_start)
    if last_human_idx is None or not landed:
        # An unlanded turn is judged on the question check, the Departs from check and, for a reply with the report
        # shape, the owner wait in Unstarted. An error in any fails open on its own: the Departs from check never
        # drops the question refusal.
        pick = [pick_reason]
        try:
            pick.append(departs_problem(text))
        except Exception:
            pass
        for name, check in (("question-form guard", form_problem),
                            ("based-on guard", lambda t: based_source_problem(records, t)),
                            ("consult guard", lambda t: consult_problem(records, turn, t, hook))):
            try:
                pick.append(check(text))
            except Exception as exc:
                print_unknown(name, exc, "the Input Needed pick went unchecked")
        pick += relay
        try:
            pick.append(quiet_mark_problem(text, mark_landed))
        except Exception:
            pass
        try:  # the turn the cannot-claim check reads, with a queued message counted: a peer's ack of this turn's send left out. A pure lane (no owner message) is judged too.
            pick.append(relay_reply_problem(
                records, last_incoming_index(records, _turn_acks(records, hook), queued=True, after_reply=True, notice_frames=QUEUED_NOTICE_FRAMES), text))
        except Exception as exc:
            print("one-line relay guard: UNKNOWN, the check did not run (%s), so the reply went unchecked."
                  % type(exc).__name__, file=sys.stderr)
        pick.append(hand_off)
        pick.append(cannot)
        pick.append(search_claim)
        pick.append(review)
        pick.append(model_line)
        try:
            if report_shape_ok(text):
                pick.append(recovered_problem(records, text))
        except Exception:
            pass
        try:  # a wait on the owner needs a shown ask in every reply with the report shape, landed or not
            if report_shape_ok(text):
                pick.append(unstarted_owner_problem(text))
        except Exception:
            pass
        try:
            pick.append(refusal)
            pick.append(page_form)
            pick = [r for r in pick if r]
            if pick:
                if notification:
                    write_notification_marker(hook)
                finish({"decision": "block", "reason": " ".join(pick)}, refused=per_check(pick))
            else:
                finish({"systemMessage": note} if note else None)
        except Exception:
            pass
        return

    shape_ok = report_shape_ok(text)
    missing = not shape_ok
    if missing:  # an accepted report this turn covers the landings before it: only a later one owes a report
        since = records_since_report(records, text, ended=True)
        base = len(records) - len(since)
        if base > human_start:
            missing = turn_landed(since, history=records, start=max(turn_start, base - 1))
    reasons = [BLOCK_REASON] if missing else []
    item = done_format_problem(text) if shape_ok else ""
    if item:
        reasons.append(owner_line(
            "Report-shape guard",
            "a Done line does not say BUILT, RECORDED or OTHER, or says BUILT or RECORDED with no PR or commit: "
            + repr(item)))
    spawned = spawn_models(after)
    models = (done_models_problem(text, spawned, spawn_models(records), report_window_models(records, records_since_report(records, text)))
              if shape_ok else "")
    if models:
        reasons.append(MODELS_REASON % models)
    if shape_ok and unstarted_problem(text, spawned):
        reasons.append(unstarted_problem(text, spawned))
    if pick_reason:
        reasons.append(pick_reason)
    try:
        departs = departs_problem(text)
        if departs:
            reasons.append(departs)
    except Exception:
        pass
    for name, check in (("question-form guard", form_problem),
                        ("based-on guard", lambda t: based_source_problem(records, t)),
                        ("consult guard", lambda t: consult_problem(records, turn, t, hook))):
        try:
            found = check(text)
            if found:
                reasons.append(found)
        except Exception as exc:
            print_unknown(name, exc, "the Input Needed pick went unchecked")
    if shape_ok:
        try:
            mistake = mistake_problem(text)
            if mistake:
                reasons.append(mistake)
        except Exception as exc:
            print("mistake check failed open: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
    reasons += [r for r in relay if r]
    try:
        mark = quiet_mark_problem(text, landed or mark_landed)
        if mark:
            reasons.append(mark)
    except Exception:
        pass
    if hand_off:
        reasons.append(hand_off)
    if cannot:
        reasons.append(cannot)
    if search_claim:
        reasons.append(search_claim)
    if review:
        reasons.append(review)
    if model_line:
        reasons.append(model_line)
    try:
        rewrite = rewrite_stamp_problem(text, records[last_human_idx].get("timestamp"), hook.get("cwd"))
        if rewrite:
            reasons.append(rewrite)
    except Exception:
        pass
    try:
        recovered = recovered_problem(records, text) if shape_ok else ""
        if recovered:
            reasons.append(recovered)
    except Exception:
        pass
    reasons += plain_form_reasons(text)
    if refusal:
        reasons.append(refusal)
    if page_form:
        reasons.append(page_form)
    if reasons:
        # A wrong-name refusal leaves a marker, as a missing report does: the harness's feedback record then counts as
        # the last human message, so only the marker lets the correction's rewrite read this turn's spawns. The
        # marker's second word, NAMES_MARKER, limits that rewrite to the wrong name. A "no model named" refusal
        # leaves no marker.
        if missing:
            write_marker(hook, last_human_idx)
        elif WRONG_NAME_MARK in models:
            write_marker(hook, last_human_idx, NAMES_MARKER)
        if notification:
            write_notification_marker(hook)
        finish({"decision": "block", "reason": " ".join(reasons)}, missing_report=missing, refused=per_check(reasons))
    else:
        finish({"systemMessage": note} if note else None)


if __name__ == "__main__":
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hooks"))
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    main()
