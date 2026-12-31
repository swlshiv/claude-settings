"""Bake a repo's roadmap into one read-only page that opens straight from disk.

    python3 ~/.claude/skills/roadmap/build.py --repo <checkout> [--record-branch NAME] [--out FILE] [--block]
        [--status-json FILE] [--sessions-source NAME]

--sessions-source NAME (default live-file) names where the stale-draft row reads the live sessions. live-file is the
live file's own sessions list. A name in SESSION_SOURCES replaces it for the lane check (live_lane_holds): its reader
takes no arguments and returns (rows, None) or (None, why), rows being {session id: [step id, ...]}. held and reviewLog
still come from the live file's pulls rows. A name the registry does not hold, or a reader that raises or returns a bad
shape, reads the row unknown. The registry holds only live-file until the owner names a source (owner page item 894); no
token or network source is wired, and no new REST read is made.

The steps, topics and numbers come from the repo's record branch, under roadmap/data/. In a
checkout that stands on the record branch, this script reads the working tree and writes
roadmap/roadmap.html there. In any other checkout it reads the branch through git (origin's copy
first, else the local one) and writes to --out. The record homes (decisions, debts, plans and the
rest) come from the checkout itself, at the paths lint/layout.py gives. Without --record-branch the
branch is the one the checkout's extras file names ("record-branch", a fork worktree's own), else
"roadmap"; the flag wins.

With --block this script writes only the marked data block (window.ROADMAP_DATA and window.ROADMAP_BUILD,
never ROADMAP_DB) to --out. The one page of a repo is the waiting page: its writer splices that block into
the live page and alone publishes (skills/waiting-page/splice.py). This script publishes nothing.

With --items-from <waiting folder> (the record branch's `waiting`, the store of a page that moved to the hosted page), the
waiting page's items are read from items/<id>.json in place of the live file's `items`; a missing `lane` counts as null, and
a missing `home` stays a bad row. A folder with no meta/page.json, which every store holds, reads
the items unknown, as an unreadable doc does. Without --live, which every reader of the items needs, it is refused (exit 2) and nothing is written. It adds no git process and no network.

A step blocked with `wait.who` owner or trial that no open item names in its `home` prints `step <id> waits on the
owner or a trial, and no open item names it`, and the exit code is unchanged. The items are those of --wait-items FILE
(a JSON list of item docs; the two page writers pass the store's items), else the live file's. Items that cannot be
read give one unknown line. It adds no process and writes no file.

With --status-json FILE this script also writes the same data ROADMAP_DATA holds, and under `build` the fields of
ROADMAP_BUILD that the Status tab draws (status_build), as canonical JSON (sorted keys, a trailing newline), to FILE. Without --out or --block it writes only that file, and needs no --out.
The folder of FILE must exist: a missing folder stops the build before anything is written.

The viewer in page/index.html reads its data through the artifact database (window.claude.use('db')).
This script puts a small read-only stand-in for that database (window.ROADMAP_DB), holding every JSON
file, in front of the page's own script, so the same viewer runs from disk and as the published
artifact. It also writes window.ROADMAP_BUILD: the commit each panel read, or "unknown" and why.

Live work (step o8, option a) comes from --live FILE: the project threads and the open pull requests
and branches, which the publisher reads just before the build (live_file.py writes the pulls and the
ledger). The build takes them from the file, so it only checks the file's shape and bakes it in. A step has landed by a `Step:` trailer on
main (landed_marks) or by a row in the file's optional `landedPulls` list (pull_landed_marks): the closed pull requests
of the last 14 days with their head ref, head sha and merged flag, which the publisher fills from GitHub.
With a live file, the build also reads the repo's live `step-<slug>` leases from origin (read_step_leases): each marks its step
live beside the session tags. Cost: one `git remote get-url` for the origin check, plus the processes `lease.tips` starts (one `ls-remote`, plus one `fetch` and one `log` for a
record new to the process, each git call stopped only on a hang; five on a git without `--porcelain`, unmeasured), once per build run.

After it runs, this script prints an upkeep list for the triage thread (step c55): open-step notes over
NOTE_WORDS words; in phases that hold a doing or active step (a live phase), todo, ready, doing and
active steps untouched for STALE_DAYS days and with no note (blocked and folded steps, a step with no phase, and a
later phase wait on purpose, so flagging them would cry wolf); and steps that
entered the top TOP open places in the last day without a "Placed ahead of" line.

A step reads doing while an open pull has a `Step:` line for it (read_doing, decision stalled-steps). No step file
stores it, and a stored doing with no such pull reads todo. The pulls are the live file's rows (`steps`); with no --live,
--status-json reads them through open_pulls_rest. With neither read, each step keeps its stored status and the build's
`doingWhy` says why doing is unknown.

The upkeep list also names each step that reads doing and has no live lane session and no open
pull request on its head refs, so triage can act on it (step roadmap-matches-lanes). A step is live when a session in
the live file's "sessions" list is not archived (any other status counts) and carries both
the tag cs-repo:<this repo's GitHub name> and the tag cs-step:<step id>, or when an open pull request's
branch equals the step id or lane/<step id>. The step id matches exactly; the GitHub name ignores case. A session row
with no tags key, or null tags, has no tags. The cs-repo tag is needed because list_sessions is
account-wide and step ids repeat across repos. A step whose status is none of todo, ready, blocked, folded,
doing, active or done is listed as unknown status. The row reads one unknown entry, never an empty list, when the live
file is missing or unreadable; its readAt is not an ISO time, has no time zone, is over STALE_LIVE_MINUTES
old or is more than FUTURE_MINUTES ahead; it has no sessions list; the repo's GitHub name cannot be read;
or a session row or pull row has the wrong shape.

The upkeep list also holds the row "status drift" (status_drift): a step whose hand status differs from the derived one
(done on a merged proof, else doing on an open pull with a `Step:` line for it, else the hand status; hand active counts as doing;
no session tag is a source). The build prints `status drift: <id> (hand <x>, derived <y>)` per entry and the exit code is
unchanged. The row reads `unknown (<why>)` when the read is unknown. Cost: no GitHub read; it reads the live file's pulls
and landedPulls and one more git log of main, and repeats the landed rows' git merge-base per unmerged row head.

The upkeep list also holds two rows for the stale-ready report (step triage-stale-ready-report): "ready todo
steps" (each todo step whose note holds the sentence "Ready.", not gated on live phases) and "draft PRs over
STALE_DRAFT_HOURS h with no live lane" (each open draft pull whose GitHub updated_at is that far before this build
run). That row reads GitHub's REST open-PR list itself (open_pulls_rest: draft, updated_at, head ref, head repo; token from
GH_TOKEN, else GITHUB_TOKEN), not the live file's pulls. The list is read a page of 100 at a time, so the cost is
N // 100 + 1 REST calls per build run for N open pulls (floor, not ceil: a full page is followed by the page that ends
the read), at most 20; it writes no file, starts no timer and keeps no log. Sessions, `held` and `reviewLog` still come
from a fresh live file (a pull's marks are matched by number): a draft is skipped when a live session step equals its
branch or its `lane/<id>` form, or its live row has `held` or `reviewLog` true. The row also reads each REST-stale
draft's newest branch commit time (branch_commit_times, one `git log -1` of refs/remotes/origin/<branch> per
stale-looking draft; no network, no REST call, no file): a commit under STALE_DRAFT_HOURS old drops the draft from the
row, so the commit can only suppress, and a fresh REST draft gets no read. The commit read applies only to a pull whose
head.repo.full_name is the base repo's slug: a fork's head ref can equal an origin branch name, so a fork, or a pull
whose head repo is gone (null), reads unknown. A commit dated after this build run is a skewed clock and reads
unknown, never fresh. A draft with no usable commit time (no ref, a ref on no commit, a git failure, a time that does
not parse, no checkout named, a fork, a deleted fork, a future date) reads `unknown (#N branch X has no commit
time)`, unless a live lane, `held` or `reviewLog` already skips it. Those three still need the live file.
draft_table holds the one reading (number, branch, lane, commit, verdict per REST draft) that the entries derive from. When the sessions cannot be read the row is one
`unknown (sessions not read: <why>; REST read: N stale-looking drafts)`, a count with no number or branch. A stale
draft with no live pulls row reads `unknown (#N has no live pulls row, ...)`, never listed. The row reads one
`unknown (<why>)` entry when the REST read cannot finish whole: no token or GitHub name, an HTTP error (403 and 429
name the rate limit), a transport error cut short, a rate-limit count of 0 before the last page, a reply that is not a JSON list, a row of the wrong shape, or
more than 20 pages. A pull names a step when its branch equals the step id or
its title holds the id as a whole token (names_step), used by the pair line below. The stale-draft row's lane check is
unlaned's: the branch, bare or as lane/<id>, equals a live session step. On each live pulls row, triage sets `held` from a hold list (no role keeps one now) and `reviewLog`
from the pull's posted review log. A present key must be a JSON bool (`null` and text are not); absent means false. A
pull row with a non-bool value is skipped, so the stale-draft, pair, unlaned and lanes-to-archive rows read unknown.

The row "lanes to archive" (idle_lanes) lists each completed or review-ready lane session whose steps have all landed, or whose pull an open or
merged pull replaced whatever its step status, and that no open pull (on lane_head_refs) or open page item holds; `merge --idle-lanes` prints the same list. An idle lane
not to archive now reads `hold (<reason>; lane <session id>)` and is left out of the row's count. The reason is no
cs-step tag, a step unproven on main, or a step whose `lane` is the session and that is still doing or active and not
landed; the last clears when the step's status is set to todo or done. A lane whose pull an open or merged pull replaced reads none of these holds.
A lane that waits (step not done, open pull, open item) prints no line. A lane tagged `cs-archive-ready:<slug>` whose
`roadmap/outbox/<slug>-handoff.md` is not on the record branch carries a `HOLD: handoff <slug> is not on the record
branch` flag (a bad slug, or a handoff read that fails, reads the lane unknown); the merge summary then reads
`N lanes to archive, M held`, N counting only the clear lanes. Cost: one batched `git cat-file --batch-check`, none with no tagged lane.

This script goes red (step roadmap-pr-without-step) when a todo step is named by an open pull: it prints
"todo step with an open PR: <id> (#N)" per pair, writes the page, then exits 1. Without a usable readAt and pulls read (sessions are not
needed) it prints one "todo step with an open PR: unknown (<why>)" line and exits 0. The conflict-marker refusal also exits 1; the
printed line tells them apart.

The build goes red (decision mockup-home) when an open step (status not done) has a note, why or ask that cites a
mockup by its id (`item<N>-<letter>`, a whole token) and the step's `mockups` field, {"<id>": "<path>"}, holds no
file for it. It prints "mockup with no file: <step id> <mockup id> (<remedy>)" per miss, writes the page, then exits
1. The remedy names git fetch, since a stale or unfetched origin ref reads as a miss. An
entry is a miss when its path is outside the design folder (lint/layout.py mockup_homes; a machine-home path is
outside it), is a link or a folder, or names a file that no origin ref holds (mockup_on_origin below: any
remote-tracking ref under refs/remotes/origin/, an open PR's branch too, not the checkout). It reads unknown,
never a miss, and prints "mockup file unread: <step id> <mockup id> (<why>)" with exit 0, when origin cannot be
shown: no origin ref, a shallow checkout, a failed git read, or a layout that cannot be read. Cost: at most four
git processes per build, however many entries and origin refs (the ref listing, the shallow check, one batched
`git cat-file --batch-check` type read, and one batched link read when some ref holds a blob at an entry's path);
no file or log.

The upkeep list also names each closed waiting-page item whose home is an open step that never cites
the item (step page-ruling-reaches-step). The live file's optional "items" list holds one row per item
of the repo's waiting page: {"n": int, "status": str, "home": str}. An item is listed when its status
is "closed", its home (trimmed, with an optional leading "step " dropped) equals the id of a step that
is not done, and none of that step's note, why or ask matches `item <n>` (any case, an optional #).
Each entry reads `<step id> (page item <n>)`. The row reads one unknown entry, never an empty list,
when the live file is missing or unreadable, its readAt is bad (the stale-step row's readAt cases), it has no
items list, or it holds an item row of the wrong shape. A skipped session row does not blank this row.

The upkeep list also names each doing or active step whose note holds a stale dated claim, so triage asks
for a re-check on main before a lane starts (step stale-note-recheck). A claim is the whole word Finding or
Checked (any case; no letter, digit or hyphen may touch it, so "Findings", "Rechecked", "Re-checked" and
"c146-checked-map" do not count), then within 40 characters, with no "." or newline between, a date:
`Mon D` or `Month D` with an optional `, YYYY` or ` YYYY`, or ISO `YYYY-MM-DD`. A month name needs a
capital first letter, so "May 2" counts and "may 2" does not. A
date with no year takes the build year, or the year before if it would be in the future. A date that does
not exist is skipped. When the newest claim in a note is STALE_DAYS or more days old, the entry reads
`<step id> (<date as written>)`. The row reads the notes only, so it needs no live file.

The upkeep row "rulings with no step", after the status-drift row, names each open ruling in the store on origin/roadmap
that names no step (open as lint/ruled_store.py open_entries reads it, no step as its steps_of reads it). Each entry is
the ruling's id. An unreadable store, or no named checkout, reads one unknown entry.

The upkeep row "notes expired or undated" (notes_summary) counts the note files of the checkout whose last Seen date is
over 30 days old (decision notes-sightings-expiry) plus those with no valid Seen date, and prints the split and the oldest
expired slug. It lists no note per line and never changes the exit code. No named checkout, or an unreadable layout, reads
unknown. Cost: one folder listing and one file read per note, inside the build; no process start, no file written.

The "untouched" row lists each step while there are STALE_LIST_MAX or fewer. Over that it prints a line per phase (the
STALE_PHASES with most steps, the rest folded into one line), each with its count and its STALE_OLDEST oldest steps and their
age in days (stale_by_phase). The age is updatedAt, which a bulk triage edit resets; the steps hold no creation date. Cost:
no read beyond the steps the row already reads; no process start, no file written.

The upkeep row "open debts" (debts_summary) counts the debt files of the checkout and prints `next: <slug>`, the slug that
`lint/check_record_slugs.py --next-debt` names (open_debts and next_debt). It never changes the exit code. Cost: one folder
listing and one file read per debt, inside the build; no process start, no file written.

The upkeep row "done without check" names each done step that closed without showing its Done check green on
main (step done-needs-check). Only a done step whose updatedAt is on or after DONE_CHECK_SINCE (an ISO UTC time) is read.
Its note, why and ask are searched for the whole phrase `Done check` (any case; `Done checks` does not count). With no
such phrase the entry is `<step id>`. With the phrase, one of the three texts must hold exactly `Done check green on
main:` (any case, single spaces), then optional spaces, then a ref that DONE_REF_RE in lint/report_guard.py accepts
(the one home: `#<digits>`, `PR <n>`, a /pull/ or /commit/ URL, a hex commit hash) with no word between. Nothing else shows it green: not `met on main`, not a bare `green on main`.
With none the entry is `<step id> (not shown green on main)`. A missing or
unparsable updatedAt gives `<step id> (updatedAt unreadable)`. The row reads the step files only, so it needs no live
file. It adds no process, file, timer or log: it reads the notes already loaded.

The last upkeep row, "test spot check" (spot_check_summary, decision test-spot-check), shows only in a checkout that holds
lint/spot_check_labelled.json. It reads roadmap/data/meta/test-spot-check.json (the last-run file), which triage copies there
from the file lint/spot_check_pack.py writes in score mode. It reads `due`, and prints the whole pack command (it starts with
`git fetch origin main &&`, then the start commit and `--head origin/main`), when the last run is over 7 days old (the command
starts at the commit judged), when a pack of it was not trusted or the file holds fewer packs than the run wrote (the command
starts at the commit the run started from, "since"), and when there is no file (the command starts at the seed commit
SPOT_CHECK_SEED). A file that parses and lacks a field reads `unknown`; so does a cut-off one, which prints the command from
the seed commit. Each row that read a whole file ends with the pack tally ("35 packs, 34 checked, 1 not checked"; a pack with
no plant is not checked). A cut-off meta file is skipped with a line on stderr and never stops the build.
It adds no process, file, timer or log: the last-run file is read with the other meta files.

Before it builds, it refuses a record branch with git conflict markers (step c72) in any file under
SCANNED, and writes no page.

Cost per build: about six git processes, one read of each scanned file, one page written. No
watcher, no timer, no log. The stale-step row adds no git process, file, timer or log to the build. It
adds to triage's publish, already running: one more list_sessions walk (every page) and three more
fields (id, session_status, tags) per session in the live file it already writes. The lane board and nudge rows
(ruling R54 and R56) add one more per session (updated_at) and one optional key (lastReadAt), and no process, file,
log or timer. The page-ruling row adds
one read of the waiting page's items (n, status, home) to that same publish. This script adds no git
process, file, timer or log for it. The dated-claim row adds no git process, file, timer or log: it reads
the notes already loaded.
The next act (`next_act`) serves the ready steps and the stalled steps. A ready step (status todo or ready, or blocked
with `wait.who` session; phase now,
no live lane, no open pull naming it, no valid pause, no open lane-less page item, not landed) prints `ready not
started: <id> (<age>h)`; one more than READY_AGE_LIMIT_HOURS old also prints `ready over limit: <id> (start lane;
owner <owner>; age <N>h)` and the build exits 1, as on a stalled step. An unknown age is never over. A todo step with
a missing or wrongly cased phase prints `ready not started: unknown (<id> has no usable phase)`. Every build prints
`ready not started count: <N>`, or `unknown (<why>)` when the live read, main or a phase is unknown. An ended lane
(status_bucket completed or failed) holds no step and no draft. These add no process, file, timer or log: they use
the steps and the live file this script already reads.
Unmeasured limits: age counts from the step's updatedAt, so a weekend or a note edit moves it; a landed doing step
goes red, but a landed todo step is excluded.
The red line and the ready row add no process, file, timer or log: they read the live file this script already
reads. The publisher adds one field (createdAt) per pull row, from the GitHub list call it already makes; only the
joint line (stale_draft_pull) reads it now.
"""
import argparse
import datetime
import http.client
import json
import math
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

NOTE_WORDS = 250
STALE_DAYS = 5
# The untouched row lists each step up to STALE_LIST_MAX steps. Over that it prints a line per phase (the STALE_PHASES
# phases with most steps; the rest fold into one line), each naming its STALE_OLDEST oldest steps. At most 1 + 12 + 1 = 14
# lines. Without the grouping, hundreds of untouched steps print as one unreadable line of ids.
STALE_LIST_MAX = 12  # time-pinned-ok: sets only how many lines a person reads
STALE_PHASES = 12  # time-pinned-ok: sets only how many lines a person reads
STALE_OLDEST = 3  # time-pinned-ok: sets only how many lines a person reads
# A live file older than this counts a dead lane as live, so the stale-step row reads unknown.
STALE_LIVE_MINUTES = 60
STALE_DRAFT_HOURS = 12
PAIR_LINE = "todo step with an open PR"
# The words of each line about a step that waits with no open item; the page writers forward the lines that hold them.
UNASKED_WAIT = "waits on the owner or a trial"
# Every stalled line starts with this. An unknown read prints `<STALLED_LINE>: unknown (<why>)` and exits 0.
STALLED_LINE = "stalled step"
# The upkeep row's label and the start of each printed drift line: `status drift: <id> (hand <x>, derived <y>)`.
DRIFT_LINE = "status drift"
# Every ready line starts with this. It never changes the exit code.
READY_LINE = "ready not started"
# A ready step whose age is more than this many whole hours goes red (a `ready over limit` line, exit 1). Unmeasured:
# 24 is a guess at one working day, not read from how long ready steps wait; revise it once the ages are on record.
READY_AGE_LIMIT_HOURS = 24
READY_OVER_LINE = "ready over limit"
READY_COUNT_LINE = "ready not started count"
# Who may decide a paused step (the `paused.decides` field, written by triage).
PAUSE_DECIDES = ("owner", "coordinator", "triage")
MOCKUP_LINE = "mockup with no file"
MOCKUP_UNREAD_LINE = "mockup file unread"
# A miss line's remedy. A stale or unfetched origin ref reads as a miss, so the remedy names the fetch.
MOCKUP_REMEDY = "commit the file under the design folder and push it; if it is pushed, run git fetch"
# One found record of `git cat-file --batch-check=%(objectname) %(objecttype)`: a sha-1 or sha-256 name, then the type.
CAT_FOUND = re.compile(r"([0-9a-f]{40}|[0-9a-f]{64}) (\w+)")
# The two-line records `--follow-symlinks` prints for a link it cannot resolve to an object: the word and a size.
CAT_LINK_WORDS = ("symlink", "dangling", "loop", "notdir")
# A mockup id cited in a step's text: item<N>-<letter>, a whole token (no letter, digit, "_" or "-" touches it).
MOCKUP_ID = re.compile(r"(?<![A-Za-z0-9_-])item\d+-[a-z](?![A-Za-z0-9_-])", re.I)
MOCKUP_TEXT = ("note", "why", "ask")
READY_SENTENCE = re.compile(r"(?:^|[.!?]\s+)Ready\.(?=\s|$)")
# A session keeps its step live unless its status is archived (session-tiers, Live-coordinator check).
# An unseen status reads live: a false "set to todo" resets a working lane's step; a missed flag only delays cleanup.
ARCHIVED_SESSION = "SESSION_STATUS_ARCHIVED"
# list_sessions' five status_bucket enum names. A live lane row with none of them is a wrong form, so the lanes read unknown.
SESSION_BUCKETS = ("SESSION_STATUS_BUCKET_WORKING", "SESSION_STATUS_BUCKET_BLOCKED", "SESSION_STATUS_BUCKET_REVIEW_READY",
                   "SESSION_STATUS_BUCKET_COMPLETED", "SESSION_STATUS_BUCKET_FAILED")
# The buckets that mark a lane as done working: only these two can list a lane to archive.
IDLE_BUCKETS = SESSION_BUCKETS[2:4]
# The buckets of a lane that has ended: it holds no step for the ready, doing or draft rule (coordinator, 14:40 CST Nov 7).
# Idle and review ready lanes stay live. A waiting-page item's lane (laneTags) is unchanged.
ENDED_BUCKETS = SESSION_BUCKETS[3:5]
# A waiting-page item in one of these statuses no longer holds its lane. The page writes open and closed only
# (skill waiting-page, the database), so any other status holds.
ITEM_DONE_STATUSES = ("closed",)
# A live file with no items list: the open items are unknown, so the lanes to archive read unknown.
ITEMS_MISSING_WHY = "unknown (the live file has no items list)"
THREADS_MISSING_WHY = "unknown (the live file has no threads list)"
IDLE_LANES_LINE = "lanes to archive"
LANE_BOARD_LINE = "lane board"
NUDGE_LINE = "lanes to nudge"
# A WORKING lane whose session updated_at is older than this reads silent. Unmeasured: 60 is a guess at an hour of no
# session activity, not read from how long working lanes go quiet; revise it once the ages are on record.
LANE_SILENT_MINUTES = 60  # time-pinned-ok: only changes which lanes the board prints as silent, no verdict reads it
# A lane tagged ARCHIVE_READY_TAG:<slug> is listed with IDLE_HOLD when its handoff is not on the record branch. merge
# --idle-lanes counts the held lanes by IDLE_HOLD_MARK, the text every such entry holds.
IDLE_HANDOFF = "roadmap/outbox/%s-handoff.md"
IDLE_HOLD = "HOLD: handoff %s is not on the record branch"
IDLE_HOLD_MARK = " HOLD: handoff "
# A readAt this far past the build time is clock skew; further than that is a bad stamp.
FUTURE_MINUTES = 5
# `ready` reads as todo.
TODO_STATUS = ("todo", "ready")
LIVE_STATUS = ("doing", "active")
KNOWN_STATUS = TODO_STATUS + ("blocked", "folded") + LIVE_STATUS + ("done",)
# The statuses the stale and empty rows read: blocked and folded steps wait on purpose, so they are never listed.
LISTED_STATUS = TODO_STATUS + LIVE_STATUS
TOP = 5
# ISO UTC: a done step updated before this time is not read for a Done check. Set to the first midnight after this
# row ships: the 44 done steps updated Nov 7-8 CST (measured on origin/roadmap) carry no `Done check green on main:`
# line, so an earlier cutoff would list all 44 at launch.
DONE_CHECK_SINCE = "2026-11-10T06:00:00Z"
DONE_CHECK = re.compile(r"(?<![\w-])done check(?![\w-])", re.I)
# The whole phrase a close writes to show its Done check green; DONE_REF_RE then reads the ref after it.
GREEN_PHRASE = re.compile(r"(?<![\w-])done check green on main: *", re.I)
# roadmap.html is left out: this script rewrites it, so a conflict there is resolved by building.
SCANNED = ("roadmap", "briefs", "plans", "handoffs")
OUTPUT = "roadmap/roadmap.html"
# The layout kinds whose homes the page reads, with the panel name each one gets.
HOMES = (("decisions", "Decisions"), ("debts", "Debts"), ("debt-notes", "Debt notes"),
         ("notes", "Notes"), ("todo", "To-do"), ("plans", "Plans"), ("specs", "Specs"))

# A merge subject that names its pull request: GitHub's merge commit, or a squash title ending "(#N)".
PR_SUBJECT = re.compile(r"^Merge pull request #(\d+)\b|\(#(\d+)\)\s*$")

# The listed kinds the Records panel counts. Each shows its count and its NEWEST newest entries.
LISTED = ("decisions", "debts", "plans")
NEWEST = 5
# The extras: {"map": "<path of the repo map>", "github": "<owner>/<repo>"}. The rolled-out layout
# extras file holds them under "roadmap"; else the record branch holds them in EXTRAS.
EXTRAS = "roadmap/extras.json"
COMPLIANCE_WHY = "unknown (no home yet: the scorecard lives only in chat until compliance-check writes one)"
BOARD_WHY = ("unknown (session-board's store lives on one machine, so a cloud build cannot read it; "
             "Live work reads project threads and GitHub instead)")
# The thread states the publisher's live file may carry, in the order the page lists them.
STATES = ("blocked", "working", "review_ready", "failed", "stopped", "done")

HEADER = re.compile(r"^@[0-9a-f]{40,64} \S+$")

HERE = pathlib.Path(__file__).resolve().parent
LINT = HERE.parent.parent / "lint"
sys.path.insert(0, str(HERE.parent.parent / "hooks"))
import _nowindow  # noqa: E402  the one home of a no-window child start (hooks/_nowindow.py)
import git_reads  # noqa: E402  the one home of a checkout's GitHub repo, shared with the guard (hooks/git_reads.py)
import local_time  # noqa: E402  the one home of the Central time form (hooks/local_time.py)
from shared_names import lane_head_refs  # noqa: E402  the one home of the lane head refs, shared with the guard (hooks/shared_names.py)
try:
    import title_status  # noqa: E402  the one home of the title codes and the title form (hooks/title_status.py)
except ImportError:  # a title then shows whole
    title_status = None
sys.path.insert(0, str(LINT))
try:
    from report_guard import DONE_REF_RE  # noqa: E402  the one home of a source ref in a Done line (lint/report_guard.py)
    import ruled_store  # noqa: E402  the one home of the ruling store reader (lint/ruled_store.py)
    import check_record_slugs  # noqa: E402  the one home of Seen dates, expired notes and open debts (lint/check_record_slugs.py)
    import spot_check_pack  # noqa: E402  the one home of the pack tally line the spot-check row prints (lint/spot_check_pack.py)
finally:
    sys.path.remove(str(LINT))


# The session tags the parked live-work and idle-lanes reads take (ruling own-live-file-park-and-stop-line). Nothing writes
# them now (ruling own-1163-tags-removed-everywhere).
REPO_TAG = "cs-repo:"
STEP_TAG = "cs-step:"
# TOPIC_TAG held a lane's topic, BUILD_TAG plus a role word a standing session's role, and LANE_TAG marked a lane.
TOPIC_TAG = "cs-topic:"
BUILD_TAG = "cs-build:"
LANE_TAG = BUILD_TAG + "lane"
# A lane that wrote its handoff carries ARCHIVE_READY_TAG plus the handoff's slug; the lanes-to-archive list checks that
# roadmap/outbox/<slug>-handoff.md is on the record branch before the lane is archived.
ARCHIVE_READY_TAG = "cs-archive-ready:"


def repo_tag_names(tag: object, slug: str) -> bool:
    """True when `tag` is exactly REPO_TAG plus `slug` (owner/name), the slug compared without case. No strip, the exact
    prefix."""
    return isinstance(tag, str) and tag.startswith(REPO_TAG) and tag[len(REPO_TAG):].lower() == slug.lower()


def step_tag_ids(tags):
    """The step ids the cs-step: tags name, stripped as the guard reads them, never empty. The one home both the live
    read (sessionSteps, liveSteps) and idle_lanes call."""
    stripped = [t.strip() for t in tags if isinstance(t, str)]
    return {t[len(STEP_TAG):].strip() for t in stripped if t.startswith(STEP_TAG)} - {""}


def git(repo, *args, stdin=None, err=None):
    """git's stdout, or None when git cannot run or fails. A list `err` takes (exit code, stderr) when it fails."""
    try:
        done = _nowindow.run(["git", "-C", str(repo), *args], input=stdin, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
    except OSError:
        return None
    if done.returncode != 0 and err is not None:
        err.append((done.returncode, done.stderr.strip()))
    return done.stdout if done.returncode == 0 else None


class Tree:
    """The record branch as the working tree of a checkout that stands on it."""

    def __init__(self, repo):
        self.repo, self.ref = repo, "HEAD"
        self.label = "working tree of %s" % repo.name

    def names(self, *prefixes):
        out = git(self.repo, "ls-files", "-z", "--", *prefixes)
        if out is None:
            raise SystemExit("git ls-files failed in %s" % self.repo)
        return sorted(set(filter(None, out.split("\0"))))

    def data_texts(self, folders):
        return ruled_store.tree_data_texts(self.repo, folders)

    def read(self, names):
        found = {}
        for name in names:
            try:
                found[name] = (self.repo / name).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
        return found


class Ref:
    """The record branch as a git ref, read with no checkout."""

    def __init__(self, repo, ref):
        self.repo, self.ref, self.label = repo, ref, ref

    def names(self, *prefixes):
        out = git(self.repo, "ls-tree", "-r", "-z", "--name-only", self.ref, "--", *prefixes)
        if out is None:
            raise SystemExit("git ls-tree failed on %s" % self.ref)
        return sorted(set(filter(None, out.split("\0"))))

    def data_texts(self, folders):
        texts = ruled_store.ref_data_texts(self.repo, self.ref, folders)
        if texts is None:
            raise SystemExit("git ls-tree failed on %s" % self.ref)
        return texts

    def read(self, names):
        return ruled_store.blob_texts(self.repo, self.ref, names)


def fetch_origin_record(repo, branch):
    """origin/<branch>, fetched by explicit refspec, or None when there is no origin or origin lacks the branch.

    A single-branch clone's `git fetch origin <branch>` writes only FETCH_HEAD, so the refspec names the
    remote-tracking ref. Origin holding the branch but not answering, or not fetching, exits non-zero: a page
    baked from an unread branch would claim the repo has no roadmap.
    """
    err = []
    if git(repo, "remote", "get-url", "origin", err=err) is None:
        if err and err[0][0] == 2:  # "No such remote": the only failure that means there is no origin
            return None
        raise SystemExit("Cannot read the origin remote, so nothing was written: %s" % (err[0][1] if err else "git did not run"))
    err = []
    heads = git(repo, "ls-remote", "--heads", "origin", branch, err=err)
    if heads is None:
        raise SystemExit("Cannot ask origin whether it has the %s branch, so nothing was written: %s"
                         % (branch, err[0][1] if err else "git ls-remote failed"))
    want = "refs/heads/" + branch
    if not any(line.split("\t")[-1] == want for line in heads.splitlines()):
        return None
    if git(repo, "fetch", "--quiet", "origin", "+%s:refs/remotes/origin/%s" % (want, branch), err=err) is None:
        raise SystemExit("Origin has the %s branch but fetching it failed, so nothing was written: %s"
                         % (branch, err[0][1] if err else "git fetch failed"))
    return "origin/" + branch


def record_source(repo, branch, fetch=False):
    """(source, why): the record branch to read, or None and the reason it cannot be read.

    `fetch` (the build) asks origin on every call, because the build's own fetch leaves origin/<branch> behind and a
    later build would read that ref as current. When origin cannot be asked or read, a local record is read with a
    warning on stderr; with no local record the build exits non-zero. A read-only caller never starts network.
    """
    here = git(repo, "symbolic-ref", "--quiet", "--short", "HEAD")
    if here is not None and here.strip() == branch and ruled_store.has_data_dir(repo):
        return Tree(repo), None
    local = next((ref for ref in ("origin/" + branch, branch)
                  if git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}") is not None), None)
    if fetch:
        try:
            fetched = fetch_origin_record(repo, branch)
        except SystemExit as stop:
            if local is None:
                raise
            print("warning: %s. Reading the local %s, which may be behind origin." % (stop, local), file=sys.stderr)
            return Ref(repo, local), None
        if fetched:
            return Ref(repo, fetched), None
    if local:
        return Ref(repo, local), None
    return None, "no %s branch in this checkout" % branch


def conflict_markers(source):
    """file:line of each conflict marker in the files under SCANNED.

    A `=======` line counts only between `<<<<<<< ` and `>>>>>>> `, so a Markdown setext heading passes.
    """
    names = [n for n in source.names(*SCANNED) if n != OUTPUT]
    hits = []
    for name, text in sorted(source.read(names).items()):
        inside = False
        for n, line in enumerate(text.splitlines(), 1):
            if line.startswith("<<<<<<< "):
                inside = True
            elif line.startswith(">>>>>>> "):
                inside = False
            elif not (inside and line == "======="):
                continue
            hits.append(f"{name}:{n}: {line}")
    return hits


class Meta(dict):
    """The meta files, {file stem: JSON}, and `unreadable`: the stems of the spot check file when it was skipped as cut off. Page data
    stays as it was, since a skipped file is not in it."""

    def __init__(self):
        super().__init__()
        self.unreadable = set()


def load(source):
    """{steps, topics, meta}, each {file stem: JSON}, in file-name order."""
    folders = ("steps", "topics", "meta")
    texts = source.data_texts(folders)
    data = {}
    for folder in folders:
        data[folder] = Meta() if folder == "meta" else {}
        for name, text in texts[folder].items():
            try:
                data[folder][pathlib.PurePosixPath(name).stem] = json.loads(text)
            except ValueError as err:
                # The spot check's last-run file is written by a script and may be cut off. It is left out of the data, and its
                # stem is kept for the row that reads it, so it never stops the build. Every other file stays a hard error: a
                # step or a topic, since the whole page rests on it, and each other meta file, since the page reads it.
                stem = pathlib.PurePosixPath(name).stem
                if folder != "meta" or stem != SPOT_CHECK_LAST_RUN:
                    raise
                data[folder].unreadable.add(stem)
                print("%s: unreadable, skipped (%s)" % (name, err), file=sys.stderr)
    return data


def short(repo, ref):
    out = git(repo, "rev-parse", "--short", ref)
    return out.strip() if out else None


def main_ref(repo, branch):
    for ref in ("origin/" + branch, branch):
        if git(repo, "rev-parse", "--verify", "--quiet", ref + "^{commit}") is not None:
            return ref
    return None


def step_trailers(repo, ref):
    """[(step id, commit, pull request or None)] for each `Step:` trailer on `ref`, from one git log.

    A commit's pull request is the one whose merge put it on the first-parent line of `ref`. Walking
    that line oldest first, each merge owns the commits its other parents bring that no earlier
    commit on the line already holds. None when git cannot read `ref`.
    """
    out = git(repo, "log", ref, "--format=%H%x1f%P%x1f%s%x1f%(trailers:key=Step,valueonly,separator=%x2C)%x1e")
    if out is None:
        return None
    parents, subject, steps = {}, {}, {}
    for rec in out.split("\x1e"):
        fields = rec.strip("\n").split("\x1f")
        if len(fields) != 4:
            continue
        sha, ps, subj, trail = fields
        parents[sha], subject[sha] = ps.split(), subj
        ids = [t for t in re.split(r"[,\s]+", trail) if t]
        if ids:
            steps[sha] = ids
    line, at = [], out.split("\x1f", 1)[0].strip("\n")
    while at in parents:
        line.append(at)
        at = parents[at][0] if parents[at] else None
    owner, seen = {}, set()
    for sha in reversed(line):
        hit = PR_SUBJECT.search(subject[sha])
        pr = "#" + (hit.group(1) or hit.group(2)) if hit else None
        stack = list(parents[sha][1:])
        while stack:
            x = stack.pop()
            if x in seen or x not in parents:
                continue
            seen.add(x)
            owner[x] = pr
            stack.extend(parents[x])
        seen.add(sha)
        owner[sha] = pr
    return [(sid, sha, owner.get(sha)) for sha, ids in steps.items() for sid in ids]


def landed_marks(repo, ref, branch, steps, with_done=False):
    """({open step: [pull request or commit]}, [trailer that names no step], why or None). With `with_done` a step
    whose status is done is marked too, so status_drift can read a merged proof for it; the marks that drive the
    landed rows never pass it."""
    found = step_trailers(repo, ref) if ref else None
    if found is None:
        return {}, [], "no %s branch in this checkout" % branch if ref is None else "git log failed on " + ref
    marks, strays = {}, []
    for sid, sha, pr in reversed(found):
        where = pr or sha[:7]
        if sid not in steps:
            strays.append("%s in %s%s" % (sid, sha[:7], " (%s)" % pr if pr else ""))
        elif (with_done or steps[sid].get("status") != "done") and where not in marks.setdefault(sid, []):
            marks[sid].append(where)
    return {k: v for k, v in marks.items() if v}, strays, None


HEAD_SHA = re.compile(r"[0-9a-fA-F]{7,64}")
# The joint line closes a draft only on a full commit sha, so a short or mangled head never reads as shown off main.
FULL_HEAD_SHA = re.compile(r"[0-9a-fA-F]{40}")


def head_on_main(repo, ref, head, seen=None):
    """True when the commit `head` (a 7-64 hex sha) is an ancestor of `ref`. A bad sha, no ref or a failed git read is
    False, so nothing reads as landed that git did not prove. `seen` caches the git answer per sha."""
    if not isinstance(head, str) or not HEAD_SHA.fullmatch(head) or not ref:
        return False
    seen = {} if seen is None else seen
    if head not in seen:
        seen[head] = git(repo, "merge-base", "--is-ancestor", head, ref) is not None
    return seen[head]


def pull_landed_marks(repo, ref, steps, work, with_done=False):
    """{open step: ["#N", ...]} from the live file's landedPulls rows (closed pulls the publisher read from GitHub).

    A row marks step S when its branch is S or lane/S (lane_head_refs), S is a known step that is not done, and the
    pull is merged (JSON true, merged into main: the row has no base field) or its head sha is an ancestor of `ref`.
    A closed pull that was never merged and whose head is off main marks nothing: its work did not land. With no
    `ref` nothing marks, as landed_marks marks nothing then. With `with_done` a done step is marked too (status_drift)."""
    rows = (work or {}).get("landedPulls") or []
    if not steps or not rows or not ref:
        return {}
    by_branch = {name: sid for sid, d in steps.items() if with_done or d.get("status") != "done"
                 for name in lane_head_refs(sid)}
    marks, seen = {}, {}
    for row in sorted(rows, key=lambda r: r["number"]):
        sid = by_branch.get(row["branch"])
        if sid is None or not (row.get("merged") is True or head_on_main(repo, ref, row.get("head"), seen)):
            continue
        if "#%d" % row["number"] not in marks.setdefault(sid, []):
            marks[sid].append("#%d" % row["number"])
    return {k: v for k, v in marks.items() if v}


def superseded_marks(steps, work):
    """{step: ["#N", ...]} from the landedPulls rows closed unmerged with a `replacedBy` pull number, matched by the row's branch (the step id or
    lane/<id>) whatever the step's status: the replacing pull carries the step on, so the lane may be archived. The replacement must be an open
    pull (work["pulls"]) or a merged landedPulls row; one closed unmerged, or in neither list, replaces nothing, so the lane waits. Only idle_lanes
    reads these. The landed upkeep rows never do, because the work is not on main yet: a step set to done from one would read landed too soon."""
    rows = (work or {}).get("landedPulls") or []
    carried = {p["number"] for p in (work or {}).get("pulls") or []} | {r["number"] for r in rows if r.get("merged") is True}
    marks = {}
    for row in sorted(rows, key=lambda r: r["number"]):
        if row.get("merged") is True or type(row.get("replacedBy")) is not int or row["replacedBy"] not in carried:
            continue
        for sid in steps or {}:
            if row["branch"] in lane_head_refs(sid) and "#%d" % row["number"] not in marks.setdefault(sid, []):
                marks[sid].append("#%d" % row["number"])
    return {k: v for k, v in marks.items() if v}


def add_marks(marks, more):
    """A new dict: `marks` with `more` ({step: [mark]}) merged in, each mark listed once per step."""
    out = {k: list(v) for k, v in marks.items()}
    for sid, found in more.items():
        for mark in found:
            if mark not in out.setdefault(sid, []):
                out[sid].append(mark)
    return out


def homes(repo):
    """{kind: (path, why)}: each HOMES kind's folder in the checkout, or None and why it is unknown. A layout kind set
    "optional" has no folder in a checkout that never wrote one: that is empty, so its why is None."""
    try:
        sys.path.insert(0, str(LINT))
        import layout
        optional = {name for name, kind in layout.kinds(str(repo)).items() if kind.get("set") == "optional"}
        found = {}
        for kind, _ in HOMES:
            paths = layout.candidates(str(repo), kind)
            hit = next((p for p in paths if (repo / p).exists()), None)
            found[kind] = (hit, None if hit or kind in optional else "no %s in this checkout" % " or ".join(paths))
        return found
    except Exception as err:  # the layout is a shared file; any fault in it makes every home unknown
        return {kind: (None, "the layout could not be read: %s" % err) for kind, _ in HOMES}
    finally:
        if str(LINT) in sys.path:
            sys.path.remove(str(LINT))


# copy-of: lint/layout.py: the same default as layout.py, for when layout.py cannot be imported
DEFAULT_RECORD_BRANCH = "roadmap"


def default_record_branch(repo):
    """The record branch the checkout's extras file names, else "roadmap"."""
    sys.path.insert(0, str(LINT))
    try:
        import layout
        try:
            return layout.record_branch(str(repo))
        except layout.BranchNameError as err:  # a bad key must not read as "roadmap": it would build the wrong record
            raise SystemExit("The record branch cannot be read from the layout extras file: %s" % err)
    except SystemExit:
        raise
    except Exception as err:  # an extras file that cannot be parsed builds as it did before the key existed
        print("warning: %s; reading the record branch %s" % (err, DEFAULT_RECORD_BRANCH), file=sys.stderr)
        return DEFAULT_RECORD_BRANCH
    finally:
        if str(LINT) in sys.path:
            sys.path.remove(str(LINT))


def extras(repo, source):
    """(extras dict, where it came from) or ({}, None)."""
    try:
        sys.path.insert(0, str(LINT))
        import layout
        if layout.has_extras(str(repo)):
            path = repo / layout.layout()["extras"]
            found = json.loads(path.read_text(encoding="utf-8")).get("roadmap")
            if isinstance(found, dict):
                return found, layout.layout()["extras"]
    except Exception:  # an unreadable extras file falls through to the record branch's
        pass
    finally:
        if str(LINT) in sys.path:
            sys.path.remove(str(LINT))
    if source is not None:
        text = source.read([EXTRAS]).get(EXTRAS)
        try:
            found = json.loads(text) if text else None
        except ValueError:
            found = None
        if isinstance(found, dict):
            return found, "%s on %s" % (EXTRAS, source.label)
    return {}, None


def github_slug(repo, extra):
    """The repo's `owner/name`: the extras' "github" key, else the origin (git_reads.github_repo, shared with the guard)."""
    return git_reads.github_repo(repo, extra, hang=_nowindow.hang_seconds_default())


def shallow_edge(repo):
    """The commits where a shallow clone's history stops. git shows each as adding every file it holds,
    so their add dates are not real and the newest lists skip them."""
    name = (git(repo, "rev-parse", "--git-path", "shallow") or "").strip()
    try:
        return set((repo / name).read_text(encoding="utf-8").split()) if name else set()
    except OSError:
        return set()


def title_of(path):
    """The first Markdown heading of a file, else its name."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for n, line in enumerate(handle):
                if line.startswith("# "):
                    return line[2:].strip()
                if n > 40:
                    break
    except OSError:
        pass
    return path.name


def records(repo, found, slug, branch):
    """Per listed kind: its count (as `ls | wc -l` counts), its newest entries, or why it is unknown."""
    here = {kind: found[kind][0] for kind in LISTED if found.get(kind, (None,))[0]}
    added, cut = {}, set()
    if here:
        # -z keeps non-ASCII names unquoted; --no-renames counts a file renamed in as added.
        out = git(repo, "log", "HEAD", "--diff-filter=A", "--no-renames", "-z", "--format=@%H %cI", "--name-only",
                  "--", *here.values()) or ""
        cut = shallow_edge(repo)
        when, rank, skip = None, 0, False
        for line in out.split("\0"):
            line = line.strip("\n")
            if HEADER.match(line):
                sha, when = line[1:].split(" ", 1)
                rank, skip = rank + 1, sha in cut
            elif line and not skip:
                # A file in a subfolder dates the subfolder, the entry `ls` shows.
                for home in here.values():
                    if line.startswith(home + "/"):
                        added.setdefault(home + "/" + line[len(home) + 1:].split("/")[0], (rank, when))
    rows = []
    for kind in LISTED:
        name = dict(HOMES)[kind]
        home = here.get(kind)
        if home is None:
            rows.append({"kind": kind, "name": name, "home": None, "count": None, "newest": [],
                         "why": "unknown (%s)" % found.get(kind, (None, "no such kind"))[1]})
            continue
        folder = repo / home
        if not folder.is_dir():
            rows.append({"kind": kind, "name": name, "home": home, "count": None, "newest": [],
                         "why": "unknown (%s is not a folder)" % home})
            continue
        entries = sorted(e for e in os.listdir(folder) if not e.startswith("."))
        # git log lists newest first, so a lower rank is a newer add, and same-second commits keep their order.
        dated = sorted((added[home + "/" + e], e) for e in entries if home + "/" + e in added)
        newest = []
        for (_, at), entry in dated[:NEWEST]:
            rel = home + "/" + entry
            newest.append({"name": entry, "title": title_of(folder / entry), "added": at,
                           "url": blob_url(slug, branch, rel)})
        undated = len(entries) - len(dated)
        why = None
        if undated:
            why = "%d of %d entries have no add commit here (%s), so the list leaves them out" % (
                undated, len(entries), "a shallow clone, or not yet committed" if cut else "not yet committed")
            if not newest:
                why = "unknown (%s)" % why
        rows.append({"kind": kind, "name": name, "home": home, "count": len(entries), "newest": newest,
                     "why": None, "newestWhy": why})
    return rows


def blob_url(slug, branch, rel):
    if not slug:
        return None
    return "https://github.com/%s/blob/%s/%s" % (slug, urllib.parse.quote(branch), urllib.parse.quote(rel))


def health(repo, extra, where, slug, branch):
    """The Health panel: the repo map, the compliance scores and the session board."""
    path = extra.get("map")
    if not isinstance(path, str) or not path:
        repo_map = {"name": "Repo map", "home": None,
                    "read": "unknown (no extras file names a map%s)" % (": " + where if where else "")}
    elif not (repo / path).exists():
        repo_map = {"name": "Repo map", "home": path, "read": "unknown (%s is not in this checkout)" % path}
    else:
        last = (git(repo, "log", "-1", "--format=%h", "--", path) or "").strip()
        repo_map = {"name": "Repo map", "home": path, "read": last or "unknown (git has no commit for it)",
                    "url": blob_url(slug, branch, path)}
    return [repo_map, {"name": "Compliance scores", "home": None, "read": COMPLIANCE_WHY},
            {"name": "Session board", "home": None, "read": BOARD_WHY}]


def session_row_ok(row):
    """The shape a sessions row must have to be read: a string id and session_status, and tags absent or a list. One home for live_work's keep and live_ledger's lane reason."""
    return (isinstance(row.get("id"), str) and isinstance(row.get("session_status"), str)
            and (row.get("tags") is None or isinstance(row["tags"], list)))


def bare_title(title):
    """`title` less its leading status code and repo mark when title_status reads it as a title form or a cloud lane's
    label, else whole."""
    title = title.strip()
    if title_status is None:
        return title
    body = title_status.code_of(title)[1]
    lead = title_status.CLOUD_LEAD.match(body)
    if lead:
        return body[lead.end():]
    found = title_status._TITLE.match(body)
    return body.partition("] ")[2] if found and not found.group("code") else title


def add_session_titles(pulls, sessions):
    """Set each pull's `sessionTitle` from the sessions row its `session` names, whatever that row's status or repo. A bad
    or missing title gives none; the key is never taken from the pull row itself."""
    titles = {r["id"]: bare_title(r["title"]) for r in (sessions if isinstance(sessions, list) else [])
              if isinstance(r, dict) and isinstance(r.get("id"), str) and isinstance(r.get("title"), str)
              and r["title"].strip()}
    for pull in pulls:
        pull.pop("sessionTitle", None)
        if isinstance(pull.get("session"), str) and pull["session"] in titles:
            pull["sessionTitle"] = titles[pull["session"]]


def read_step_leases(repo, slug=None):
    """({step slug: send id}, None) of the live `step-<slug>` leases on the checkout's origin, or (None, why). A released lease or an act
    lease with a dead pid is not live (`lease.tips`), so it adds nothing. The send id is `own_session.record_send_id` of the record, and
    is "" when the holder is a bare local uuid that no send can name: the lease still marks its step live. With `slug` given, an origin
    that is a different repo (compared without case, as repo_tag_names does) reads unknown. Cost: one `git remote get-url` for the origin
    check, plus the processes `lease.tips` starts (one `ls-remote`, plus one `fetch` and one `log` for a record new to the process,
    each git call stopped only on a hang; five on a git without `--porcelain`, unmeasured), once per build run."""
    import lease, own_session  # lease loads own_session and override: only a build that reads leases pays for them
    from shared_names import step_lease_name
    origin = git_reads.github_repo(repo, {}, hang=_nowindow.hang_seconds_default())
    if slug and (origin or "").casefold() != slug.casefold():
        return None, "unknown (the step leases could not be read: origin is %s, not %s)" % (origin, slug)
    try:
        got = lease.tips(str(repo), "origin", step_lease_name(""))
    except Exception as err:  # lease.Unknown, or a git that did not start: the read is unknown, never an empty list
        return None, "unknown (the step leases could not be read: %s)" % err
    return {name[len(step_lease_name("")):]: own_session.record_send_id(rec.fields) for name, rec in got.items()}, None


def store_items(folder):
    """(the items rows of the `waiting` folder of the record branch, None), or (None, why). Sessions set no `lane` on a new
    item there, so a missing one reads as null; any other missing field is a bad row, as in the live file."""
    sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent / "waiting-page"))
    try:
        from export_page import Stop, store_docs  # the one loader of that folder, shared with stale_pages --store
    except ImportError as err:
        return None, "unknown (the waiting folder's reader cannot be loaded: %s)" % err
    try:
        docs = store_docs(folder, "items")
    except Stop as err:
        return None, "unknown (%s)" % str(err).replace("unknown - ", "", 1)
    rows = [dict({"lane": None}, **doc) for doc in docs.values()]
    return sorted(rows, key=lambda r: r["n"] if type(r.get("n")) is int else 0), None


def live_work(path, steps, slug=None, leases=(None, None), items_from=None):  # leases: the answer, or a no-argument function that gives it
    """window.ROADMAP_BUILD.live: the publisher's threads, pull requests and branches, or why unknown.

    Shape: {"readAt": ISO, "threads"?: [{"title", "state", "lastActivity"?, "step"?, "pr"?}],
    "pulls": [{"number", "title", "branch"?, "draft"?, "createdAt"?, "held"?, "reviewLog"?, "url"?, "checks"?}], "branches"?: [{"name", "updatedAt"?}],
    "sessions"?: [{"id", "session_status", "tags"?, "title"?}]} (triage copies the list_sessions rows, every page;
    list_sessions omits the tags key on a tagless session, so a missing or null tags reads as no tags).
    A file with no pulls list reads unknown, so a dropped key never shows as "none". A file with no threads list stays
    valid: `threads` is None and `threadsWhy` says why, so only the thread count reads unknown (never zero) and `strays`
    holds that reason. An entry with the wrong shape is counted in `skipped`, never dropped silently. A step a thread
    names that is not an open step is listed in `strays`. One list of lane rows (not archived, carrying this repo's
    cs-repo tag) feeds liveness: `sessionSteps` holds their step ids and `laneTags` their topic and build tags, for an
    item's lane; `liveSteps` holds the step ids of those rows not ended (ENDED_BUCKETS), for a step's lane and a
    draft; `liveRows` maps each such row's session id to its step ids, so a reader can leave one lane's own row out.
    `leases` is `read_step_leases`' answer, ({slug: send id}, why), or a function with no argument that gives it: live_work calls it
    only when the live file's read is not unknown and its sessions list is a list, so a build that cannot use the answer starts no process.
    Each live lease adds its step slug to `liveSteps` and
    `sessionSteps` only (a local lane's bare-uuid holder never equals a live-file session id, so `liveRows` is left alone), when
    the sessions list is read. A failed read (None, why) adds nothing and `leaseWhy` says why; the tag read stays beside it.
    `staleWhy` says why the live reading is unknown, or None. `pullWhy` says why the todo-with-open-PR line reads
    unknown, or None; it reads only readAt and the pulls list, never the sessions.
    A live file with no sessions list still renders Live work.
    "items" (optional, the waiting page's rows `{"n", "status", "home", "lane"?, "owner"?}`) feeds the page-ruling upkeep
    row, the stalled items and the lanes-to-archive row: `pageItems` holds the rows, or None with `itemsWhy` saying why
    they read unknown. `lane` is where the item's answer went (text, or null for none) and `owner` is a session id that only
    an older item carries (a new item's receiver is its `home` step); a row keeps each only when the file has the key.
    `laneTags` holds the cs-topic: and cs-build: tags of the live sessions, for lane_live.
    Two more optional keys feed the lanes-to-archive row (idle_lanes): a sessions row's `status_bucket` (list_sessions'
    enum name; missing reads as not completed) and a pulls row's `head` (the head commit sha). `laneSessions` holds the
    kept session rows, or None. Old files without them read as before. A sessions row's `updated_at` (ISO time, text;
    None when missing or not text) is copied the same way for the lane board and the nudge row; the live file's optional
    `lastReadAt` (ISO time with a zone, the previous R54 read) is kept as `lastReadAt` for the nudge row.
    Two more optional keys on a sessions row feed the joint line (idle_lanes): `idle_since` (ISO time with a zone, when
    the lane last did anything) and `unarchived_epoch` (JSON int, the lane's commits not yet archived). `laneSessions`
    keeps each as the file has it, and idle_lanes reads their type; a missing or wrong-typed one never makes the lane joint.
    A pulls row's optional `steps` (the ids its body's `Step:` lines name, open_pulls_rest's) is what a step's doing is read from (read_doing).
    One more optional key, `landedPulls`: [{"number": int, "branch": str, "head"?: sha, "merged"?: bool, "replacedBy"?: int}], the closed
    pull requests of the last 14 days (head ref, head sha, GitHub's merged flag, and for a pull closed as replaced the
    number of the pull that replaced it, which superseded_marks reads). The publisher (triage) fills it from
    GitHub: a merged lane branch is gone from the open pulls and may leave no Step trailer on main. `landedPulls` holds
    the kept rows, which pull_landed_marks reads. A row that is not an object, whose number is not an int, whose
    branch is not text, whose `merged` is present and not a JSON bool or whose `replacedBy` is present and not an int is counted in `skipped`; a value that is not a
    list adds one skipped entry and reads as no list (`landedPulls` is None); an absent key adds nothing. Each skipped row makes staleWhy and pullWhy read unknown.
    A pulls row's optional `held` (a hold list names the pull) and `reviewLog` (the
    pull carries a posted review log) are JSON bools that triage fills; a present non-bool value skips the row.
    stale_drafts skips a draft pull whose `held` or `reviewLog` is true.
    `path` is a file path, or the live file already parsed (a dict).
    One more optional key, `keepSessions` ([{"id", "reason"?}], the lane sessions the owner keeps), is read by keep_sessions:
    `keepSessions` holds {id: reason}; a value that is not a list of {id} rows sets `keepWhy`, which only idle_lanes reads.
    """
    if isinstance(path, dict):  # the live file already parsed (merge reads it from origin's record branch): no file is made
        raw = path
    elif not path:
        return {"read": "unknown (no --live file: the publisher writes it from the project threads and GitHub)"}
    else:
        try:
            raw = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as err:
            return {"read": "unknown (the live file could not be read: %s)" % err}
    if not isinstance(raw, dict):
        return {"read": "unknown (the live file is not a JSON object)"}
    read = raw.get("readAt")
    try:
        datetime.datetime.fromisoformat(read.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        read = "unknown (the live file's readAt is not an ISO time: %r)" % (read,)
    if not isinstance(raw.get("pulls"), list):
        return {"read": "unknown (the live file has no pulls list)"}
    has_threads = isinstance(raw.get("threads"), list)
    skipped, strays = [], []

    def keep(kind, rows, ok):
        good = []
        for n, row in enumerate(rows if isinstance(rows, list) else []):
            if isinstance(row, dict) and ok(row):
                good.append(row)
            else:
                skipped.append("%s %d" % (kind, n + 1))
        if not isinstance(rows, list):
            skipped.append("%s (not a list)" % kind)
        return good

    text = lambda row, key: isinstance(row.get(key), str) and row[key].strip()
    threads = keep("thread", raw["threads"] if has_threads else [], lambda r: text(r, "title") and r.get("state") in STATES
                   and (r.get("step") is None or isinstance(r["step"], str)))
    before_pulls = len(skipped)
    pulls = keep("pull", raw.get("pulls", []),
                 lambda r: type(r.get("number")) is int and text(r, "title")
                 and (r.get("branch") is None or isinstance(r["branch"], str))
                 # `held` and `reviewLog` are JSON bools; text such as "true" is a wrong shape, not a guess.
                 and all(isinstance(r.get(k), bool) for k in ("held", "reviewLog") if k in r)
                 and ("steps" not in r or isinstance(r["steps"], list) and all(isinstance(k, str) for k in r["steps"])))
    pulls_skipped = len(skipped) - before_pulls
    add_session_titles(pulls, raw.get("sessions"))
    branches = keep("branch", raw.get("branches", []), lambda r: text(r, "name"))
    if not has_threads:
        strays = [THREADS_MISSING_WHY]  # a count of 0 would read as "no thread names a stray step"
    before_landed = len(skipped)
    # `merged` is the JSON true or false the publisher read from GitHub; text such as "true" is a wrong shape, not a guess.
    landed_pulls = keep("landedPull", raw["landedPulls"], lambda r: type(r.get("number")) is int
                        and isinstance(r.get("branch"), str)
                        and ("merged" not in r or isinstance(r["merged"], bool))
                        and ("replacedBy" not in r or type(r["replacedBy"]) is int)) if "landedPulls" in raw else None
    landed_skipped = len(skipped) - before_landed
    for row in threads:
        sid = row.get("step") or None
        if sid and steps is None:
            strays = ["unknown (the steps could not be read)"]
            break
        if sid and (sid not in steps or steps[sid].get("status") == "done"):
            strays.append("%s (%s)" % (sid, row["title"]))
    threads.sort(key=lambda r: (STATES.index(r["state"]), r.get("title")))
    why, session_steps, live_steps, live_rows, lane_rows = [], [], [], {}, None  # the first reason wins
    lane_tags = []  # the cs-topic: and cs-build: tags of the same live sessions, for lane_live
    if read.startswith("unknown"):
        why.append(read)
    else:
        minutes = live_age_minutes(read)
        if minutes is None:
            why.append("unknown (the live file's readAt has no time zone: %r)" % (read,))
        elif minutes > STALE_LIVE_MINUTES:
            why.append("unknown (the live file was read %d minutes ago; read it again)" % minutes)
        elif minutes < -FUTURE_MINUTES:
            why.append("unknown (the live file's readAt is in the future)")
    read_why = why[0] if why else None  # the page-ruling row takes the readAt reasons only, never the sessions ones
    pull_why = read_why  # the red pair line reads readAt and pulls only, never sessions
    if not isinstance(raw.get("sessions"), list):
        why.append("unknown (the live file has no sessions list)")
    elif not slug:
        why.append("unknown (the repo's GitHub name could not be read)")
    else:
        before = len(skipped)
        sessions = keep("session", raw["sessions"], session_row_ok)
        # list_sessions is account-wide and step ids repeat across repos, so a session counts only with this repo's tag.
        # GitHub names ignore case, so the slug compare does too.
        ours = lambda t: repo_tag_names(t, slug)
        # One filtered list of lane rows (not archived, this repo's tag) feeds every liveness reading: sessionSteps and
        # laneTags for items, liveSteps for steps and drafts. Only liveSteps drops the ended rows (ENDED_BUCKETS).
        rows = [r for r in sessions if r["session_status"] != ARCHIVED_SESSION and any(map(ours, r.get("tags") or []))]
        tags = [t for r in rows for t in r.get("tags") or [] if isinstance(t, str)]
        session_steps = sorted(step_tag_ids(tags))
        live_rows = {r["id"]: sorted(step_tag_ids(r.get("tags") or [])) for r in rows
                     if r.get("status_bucket") not in ENDED_BUCKETS}
        live_steps = sorted({k for ids in live_rows.values() for k in ids})
        lane_tags = sorted({t for t in tags if t.startswith((TOPIC_TAG, BUILD_TAG))})
        lane_rows = [{"id": r["id"], "session_status": r["session_status"], "tags": r.get("tags") or [],
                          "status_bucket": r.get("status_bucket") if isinstance(r.get("status_bucket"), str) else None,
                          "updated_at": r.get("updated_at") if isinstance(r.get("updated_at"), str) else None,
                          **{k: r[k] for k in JOINT_SESSION_KEYS if k in r}}
                         for r in sessions]
        if len(skipped) > before:
            why.append("unknown (%d session rows skipped)" % (len(skipped) - before))
    if pulls_skipped:
        why.append("unknown (%d pull rows skipped)" % pulls_skipped)
        pull_why = pull_why or why[-1]
    if landed_skipped:
        # A dropped row could be the one that proves a step landed, so the stale and pull readings go unknown.
        why.append("unknown (%d landedPulls rows skipped)" % landed_skipped)
        pull_why = pull_why or why[-1]
    stale_why = why[0] if why else None
    lease_map, lease_why = None, None
    if not read.startswith("unknown") and isinstance(raw.get("sessions"), list):
        lease_map, lease_why = leases() if callable(leases) else leases
    if lease_map:
        session_steps = sorted(set(session_steps) | set(lease_map))
        live_steps = sorted(set(live_steps) | set(lease_map))
    keep, keep_why = keep_sessions(raw)
    page_items, items_why = None, None
    if items_from is not None:  # the store replaces the live file's `items`, and its rows are checked the same way
        rows, items_why = store_items(items_from)
        raw = dict(raw, items=rows)
    if items_why:
        pass
    elif read_why:
        items_why = read_why
    elif not isinstance(raw.get("items"), list):
        items_why = ITEMS_MISSING_WHY
    elif not all(isinstance(r, dict) and type(r.get("n")) is int and isinstance(r.get("status"), str)
                 and isinstance(r.get("home"), str) and (r.get("lane") is None or isinstance(r["lane"], str))
                 for r in raw["items"]):
        items_why = "unknown (an items row has the wrong shape)"
    else:
        # A row's `lane` (where its answer went, str or null) and `owner` are copied only when the file has the key, so
        # a publisher that does not send `lane` reads unknown in stalled_items, never "no lane".
        page_items = [dict({"n": r["n"], "status": r["status"], "home": r["home"]},
                           **{k: r[k] for k in ("lane", "owner") if k in r}) for r in raw["items"]]
    return {"read": read, "threads": threads if has_threads else None,
            "threadsWhy": None if has_threads else THREADS_MISSING_WHY, "pulls": sorted(pulls, key=lambda r: r["number"]),
            "branches": branches, "skipped": skipped, "strays": strays,
            "sessionSteps": session_steps, "liveSteps": live_steps, "liveRows": live_rows, "laneTags": lane_tags, "staleWhy": stale_why, "pullWhy": pull_why,
            "pageItems": page_items, "itemsWhy": items_why, "laneSessions": lane_rows,  # glossary-ok: the returned key stays laneSessions, the name its readers use
            "landedPulls": landed_pulls if isinstance(raw.get("landedPulls"), list) else None, "keepSessions": keep, "keepWhy": keep_why,
            "lastReadAt": raw.get("lastReadAt"), "leaseWhy": lease_why}


def keep_sessions(raw):
    """({session id: reason}, why) from the live file's optional `keepSessions` ([{"id": str, "reason"?: str}]), whatever the
    file's age. An absent key keeps nothing. A value that is not a list of objects with a text id gives why, never an empty
    keep list: an unreadable keep list is unknown. A padded id still names its session."""
    if "keepSessions" not in raw:
        return {}, None
    rows = raw["keepSessions"]
    if not (isinstance(rows, list) and all(isinstance(r, dict) and isinstance(r.get("id"), str) and r["id"].strip() for r in rows)):
        return {}, "unknown (the live file's keepSessions is not a list of {id, reason} rows)"
    return {r["id"].strip(): (r["reason"].strip() if isinstance(r.get("reason"), str) and r["reason"].strip() else "no reason given")
            for r in rows}, None


def live_age_minutes(read):
    """Whole minutes since the ISO time `read`, or None when it has no time zone."""
    at = datetime.datetime.fromisoformat(read.replace("Z", "+00:00"))
    if at.tzinfo is None:
        return None
    return int((datetime.datetime.now(datetime.timezone.utc) - at).total_seconds() // 60)


LEDGER_ACT_UNKNOWN = "act unknown"  # a pull request whose act the build cannot read: never blank, never "none"
LEDGER_NO_LIVE_LANE = "no live lane"  # a round-1 draft that no live lane holds; the coordinator owns it
LEDGER_LANE_UNKNOWN = "lane unknown"  # the same draft when no lane hold can be told: sessions unread or skipped, or the draft has no branch
LEDGER_ROW_WRONG_SHAPE = "its ledger row has the wrong shape"  # a pull whose row exists but failed ledger_shape_why: the row's own reason, not "no row"
# live_work's own words for a sessions list it could not read (its body is the one home; it appends them to `why` inline, so these repeat them).
LANE_WHY_NO_LIST = "unknown (the live file has no sessions list)"
LANE_WHY_NO_NAME = "unknown (the repo's GitHub name could not be read)"
LANE_WHY_SKIPPED = "unknown (a session row was skipped)"
LANE_WHY_NO_BRANCH = "unknown (the draft has no branch)"


def ledger_shape_why(row):
    """Why a ledger row is unusable, or None: {number: int, act: text, owner: text, ageHours: number, red: bool, blockedOn: int or null}."""
    if not isinstance(row, dict):
        return "not an object"
    # JSON reads NaN and Infinity as numbers, and a negative age is no age: each is a wrong shape, so no page prints "waited NaN days".
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0
    if type(row.get("number")) is not int:
        return "number is not an int"
    if not (isinstance(row.get("act"), str) and row["act"].strip() and isinstance(row.get("owner"), str) and row["owner"].strip()):
        return "act or owner is not text"
    if not num(row.get("ageHours")) or not isinstance(row.get("red"), bool):
        return "ageHours is not a number or red is not a bool"
    if row.get("blockedOn") is not None and type(row["blockedOn"]) is not int:
        return "blockedOn is not an int or null"
    return None


def ledger_read(raw):
    """(rows by pull number, readAt text, why or None, skipped row names, numbers of the wrong-shaped rows) of the live file's `ledger` value: `merge --reviewed --json`
    whole, {readAt, rows}. The reason is the ledger's own: it is missing, not an object, has no rows list, or its readAt is not an
    ISO time with a zone, is over STALE_LIVE_MINUTES old, or is in the future. It reads no other key of the live file, so a
    skipped landedPulls row cannot blank the acts. A row with the wrong shape is left out and named in the skipped list, and its pull number
    (when it has an int one) in the last value, so that pull reads its own reason; the first row for a number wins."""
    skipped, wrong = [], set()
    if not isinstance(raw, dict):
        return {}, None, "unknown (the live file has no ledger, so no act is known)", skipped, wrong
    at = raw.get("readAt")
    if zoned_time(at) is None:
        return {}, None, "unknown (the ledger's readAt is not an ISO time with a zone: %r)" % (at,), skipped, wrong
    minutes = live_age_minutes(at)
    if not isinstance(raw.get("rows"), list):
        return {}, at, "unknown (the ledger has no rows list)", skipped, wrong
    if minutes > STALE_LIVE_MINUTES:
        return {}, at, "unknown (the ledger was read %d minutes ago, past the %d-minute limit)" % (minutes, STALE_LIVE_MINUTES), skipped, wrong
    if minutes < -FUTURE_MINUTES:
        return {}, at, "unknown (the ledger's readAt is in the future)", skipped, wrong
    rows = {}
    for n, row in enumerate(raw["rows"]):
        if ledger_shape_why(row):
            skipped.append("ledger row %d" % (n + 1))
            if isinstance(row, dict) and type(row.get("number")) is int:
                wrong.add(row["number"])
        else:
            rows.setdefault(row["number"], row)
    return rows, at, None, skipped, wrong


def live_ledger(path, work):
    """Bake each open pull's next act into `work` (live_work's result), from the live file's `ledger` key (step status-tab-lists-coord-prs).

    Every row of work["pulls"] gains `act`, `owner`, `ageHours` and `red`; `work` gains `ledgerAt` (the ledger's readAt, when it is a
    time), `ledgerWhy` (None, or why every act reads unknown: said once, for the list head, never on a row) and `laneWhy` (None, or why
    a draft reads `lane unknown`, shaped like ledgerWhy). A pull with no ledger row reads act `act unknown`, owner None; one whose row has
    the wrong shape reads the same, with `actWhy` naming that. A draft whose ledger act is the lane's first act (merge_pr_ledger.py pr_next_act sets it for a draft) is the parked mark: with the sessions list read,
    no live lane holding its branch (live_lane_holds) reads act `no live lane`, owner `coordinator`, never red; with the sessions list
    unread, a session row skipped, or no branch on the draft, it reads act `lane unknown`, owner `unknown`. A ledger row with the wrong shape is added to `skipped`. A live file that gave
    no pulls list (work has no `pulls`) is left alone. The ledger comes from `merge --reviewed --json`; this reads the live file again
    and nothing else: no GitHub read, no process."""
    if "pulls" not in work:
        return work
    try:
        raw = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = {}
    rows, at, why, skipped, wrong = ledger_read(raw.get("ledger") if isinstance(raw, dict) else None)
    work["ledgerAt"], work["ledgerWhy"] = at if zoned_time(at) else None, why
    work["skipped"] = list(work.get("skipped") or []) + skipped
    # Why no lane hold can be told, from the sessions list alone. A malformed session row may be the lane that holds a draft, and its tags were never
    # read. live_work skips such a row only when it can read the GitHub name, so the row is judged here by the same shape test, whatever the name.
    sessions = raw.get("sessions") if isinstance(raw, dict) else None
    if not isinstance(sessions, list):
        list_why = LANE_WHY_NO_LIST
    elif not all(isinstance(r, dict) and session_row_ok(r) for r in sessions):
        list_why = LANE_WHY_SKIPPED
    elif work.get("laneSessions") is None:  # glossary-ok: the key live_work returns, the name its readers use
        list_why = LANE_WHY_NO_NAME
    else:
        list_why = None
    work["laneWhy"] = None
    for pull in work["pulls"]:
        row = rows.get(pull["number"])
        if row is None:
            pull.update(act=LEDGER_ACT_UNKNOWN, owner=None, ageHours=None, red=False)
            if pull["number"] in wrong:
                pull["actWhy"] = LEDGER_ROW_WRONG_SHAPE
            continue
        pull.update(act=row["act"], owner=row["owner"], ageHours=row["ageHours"], red=row["red"])
        if pull.get("draft") is True and row["act"] == "lane round 1":
            branch = pull.get("branch")
            no_branch = not (isinstance(branch, str) and branch)  # with no branch no lane's hold can be told, so it is unknown, never absent
            lane_why = list_why or (LANE_WHY_NO_BRANCH if no_branch else None)
            if lane_why:
                pull.update(act=LEDGER_LANE_UNKNOWN, owner="unknown")
                work["laneWhy"] = work["laneWhy"] or lane_why
            elif not live_lane_holds(work, branch):
                pull.update(act=LEDGER_NO_LIVE_LANE, owner="coordinator", red=False)
    return work


def build_info(repo, source, why):
    """window.ROADMAP_BUILD: the build time and, per panel, the home it read and the commit it read at."""
    if source is None:
        steps = {"name": "Steps", "home": "roadmap/data", "read": "unknown (%s)" % why}
    else:
        at = short(repo, source.ref)
        read = at or "unknown (git could not name the commit)"
        if isinstance(source, Tree) and at:
            read = at + " with any edits not yet committed"
        steps = {"name": "Steps", "home": "%s, roadmap/data" % source.label, "read": read}
    head = short(repo, "HEAD")
    panels = [steps]
    found = homes(repo)
    there = [found[kind][0] for kind, _ in HOMES if found[kind][0]]
    # The homes are read from the working tree, so a home with uncommitted or untracked files says so.
    status = git(repo, "status", "--porcelain=v1", "-z", "-uall", "--", *there) if there else ""
    dirty = [n[3:] for n in (status or "").split("\0") if len(n) > 3]
    for kind, name in HOMES:
        path, missing = found[kind]
        if path is None:
            panels.append({"name": name, "kind": kind, "home": None,
                           "read": "unknown (%s)" % missing if missing else "empty (this checkout has no folder for it)"})
            continue
        read = head or "unknown (git could not name the commit)"
        if status is None:
            read += " (unknown whether it has edits not yet committed)"
        elif head and any(n == path or n.startswith(path + "/") for n in dirty):
            read += " with edits not yet committed"
        panels.append({"name": name, "kind": kind, "home": path, "read": read})
    return {"repo": repo.name, "builtAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "panels": panels}


STUB = """<script>
(() => {
  const DATA = %s;
  const snap = docs => ({docs: docs.map(([id, d]) => ({id, data: () => d}))});
  const byOrder = (a, b) => (typeof a[1].order === 'number' ? a[1].order : 1e9) - (typeof b[1].order === 'number' ? b[1].order : 1e9);
  const collection = name => ({
    orderBy: () => ({onSnapshot: ok => ok(snap(Object.entries(DATA[name] || {}).sort(byOrder)))}),
  });
  const doc = path => {
    const [col, id] = path.split('/');
    const d = (DATA[col] || {})[id];
    return {
      onSnapshot: ok => ok({exists: !!d, data: () => d}),
      update: () => Promise.reject(new Error('read only')),
    };
  };
  window.ROADMAP_DB = {use: async () => ({collection, doc, readOnly: true})};
})();
</script>
"""
# No record branch: the viewer finds no database and says the plan cannot be read.
NO_DB = "<script>\nwindow.ROADMAP_DB = null;\n</script>\n"
BUILD_BLOCK = "<!-- build:info -->\n<script>\nwindow.ROADMAP_BUILD = %s;\n</script>\n<!-- /build:info -->\n"


def as_script(value):
    """JSON for inside a <script>: no `</` to end it and no `<!--` to change how the browser reads it."""
    return json.dumps(value, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "\\u003c!--")


def render(data, info):
    page = (HERE / "page" / "index.html").read_text(encoding="utf-8")
    stub = NO_DB if data is None else STUB % as_script(data)
    head, sep, rest = page.partition("<body>")
    if not sep:
        raise SystemExit("page/index.html has no <body> tag")
    return head + sep + "\n" + stub + BUILD_BLOCK % as_script(info) + rest


MARK_OPEN, MARK_CLOSE = "<!-- roadmap:data -->", "<!-- /roadmap:data -->"


def render_block(data, info):
    """Only the marked data block of the one page: the two globals the Status tab reads, never ROADMAP_DB.
    The page writer splices it into the live page (skills/waiting-page/splice.py)."""
    return "%s\n<script>window.ROADMAP_DATA = %s; window.ROADMAP_BUILD = %s;</script>\n%s\n" % (
        MARK_OPEN, as_script(data), as_script(info), MARK_CLOSE)


STATUS_THREADS_WHY = "unknown (the status file carries no thread list)"


def wait_items(path):
    """(the item rows of the --wait-items file at `path`, None), or (None, why)."""
    try:
        rows = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as err:
        return None, "unknown (the items file could not be read: %s)" % err
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return None, "unknown (the items file is not a list of items)"
    return rows, None


def unasked_lines(steps, items, why):
    """One line per step blocked on the owner or a trial that no open item of `items` names as its home, or one unknown
    line, from `why`, when `items` is None. No step that waits gives no line."""
    waiting = sorted(sid for sid, step in steps.items()
                     if step.get("status") == "blocked" and isinstance(step.get("wait"), dict)
                     and step["wait"].get("who") in ("owner", "trial"))
    if not waiting:
        return []
    if items is not None:
        sys.path.append(str(pathlib.Path(__file__).resolve().parent.parent / "waiting-page"))
        try:
            from stale_pages import home_step_names  # the one reader of an item's home
        except ImportError as err:
            items, why = None, "unknown (the home reader cannot be loaded: %s)" % err
    if items is None:
        return ["a step that %s: %s" % (UNASKED_WAIT, why)]
    named = {name for row in items if row.get("status") != "closed" for name in home_step_names(row.get("home"))}
    return ["step %s %s, and no open item names it" % (sid, UNASKED_WAIT) for sid in waiting if sid not in named]


def status_build(info, slug):
    """The parts of window.ROADMAP_BUILD that the Status tab draws, for the status file's `build` key. Each field is
    taken by name, so a new one goes in only on purpose. A pull row whose URL is not under this repo's GitHub name `slug` is left out, and `skipped`
    counts it with no detail of the row. A list whose every row was left out is None, never empty."""
    def only(row, *keys):
        return {k: row[k] for k in keys if k in row}

    def rows(value, *keys):
        return None if value is None else [only(r, *keys) for r in value]

    home = "https://github.com/%s/" % (slug or "").lower()

    def ours(row):
        url = row.get("url")
        return not url or str(url).lower().startswith(home)

    live, stall = info["live"], info["stalled"]
    out = only(live, "read", "skipped", "ledgerAt", "ledgerWhy", "laneWhy")
    out.update(threads=None, threadsWhy=STATUS_THREADS_WHY)

    # page.html tells a left-out entry from a wrong-shape one by the words "<kind> pull row(s) left out".
    def kept(value, kind):
        if value is None:
            return None
        good = [r for r in value if ours(r)]
        left = len(value) - len(good)
        if left:
            out["skipped"] = out.get("skipped", []) + [
                "%d %s pull row%s left out: URL not under this repo" % (left, kind, "" if left == 1 else "s")]
        return good if good or not left else None

    # With no slug no pull row can be told from another repo's, so the lists stay unread, never empty.
    if "pulls" in live and not slug:
        out["read"] = "unknown (the repo's GitHub name is unknown, so no pull row was read)"
    elif "pulls" in live:
        out["pulls"] = rows(kept(live["pulls"], "open"), "number", "title", "draft", "url", "branch", "checks",
                            "act", "actWhy", "owner", "ageHours", "red", "session",
                            "sessionTitle")
        out["branches"] = rows(live["branches"], "name", "updatedAt")
        out["landedPulls"] = rows(kept(live["landedPulls"], "landed"), "number", "title", "url", "mergedAt", "merged")
    stalled_out = only(stall, "why", "paused", "itemsWhy")
    stalled_out.update(steps=rows(stall["steps"], "id", "fix"), badPause=rows(stall["badPause"], "id", "why"),
                       items=rows(stall.get("items"), "n", "lane"))
    built = {"builtAt": info["builtAt"], "panels": rows(info["panels"], "name", "home", "read"), "landed": info["landed"],
             "stalled": stalled_out, "live": out}
    if info.get("doingWhy"):
        built["doingWhy"] = info["doingWhy"]
    return built


def status_json(data, info, slug, steps_tree=None):
    """The status file: the data render_block embeds as ROADMAP_DATA, and under `build` what status_build takes and, when
    given, `stepsTree` (the tree id of the step folder it was built from), as canonical JSON (sorted keys at every level, a
    trailing newline). build.builtAt changes at each run."""
    build = status_build(info, slug)
    if steps_tree:
        build["stepsTree"] = steps_tree
    return json.dumps(dict(data, build=build), sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def status_path_refusal(raw):
    """Why `raw`, the --status-json PATH, cannot be written, else None. main asks this before it writes anything, so a bad PATH
    leaves the page and the PATH as they were. The empty string is a PATH the caller named, not a missing flag."""
    if not raw:
        return "the PATH is empty. Name a file"
    path = pathlib.Path(raw)
    if path.is_dir():
        return "%s is a folder. Name a file in it" % path
    parent = path.resolve().parent
    if parent.exists() and not parent.is_dir():
        return "the parent %s is a regular file, not a folder. Name a file in a folder" % parent
    if not parent.is_dir():
        return "the folder %s does not exist. Make it, or name a file in a folder that exists" % parent
    if not os.access(parent, os.W_OK | os.X_OK):
        return "the folder %s is not writable. Name a file in a folder you can write to" % parent
    if path.exists() and not os.access(path, os.W_OK):
        return "%s is not writable. Name another file" % path
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description="Bake a repo's roadmap into one read-only page.")
    ap.add_argument("--repo", default=".", help="the checkout to read (default: the current folder)")
    ap.add_argument("--record-branch", default=None,
                    help="the branch that holds roadmap/data/ (default: the checkout's record-branch key, else roadmap)")
    ap.add_argument("--record-ref", metavar="COMMIT",
                    help="read the record from this commit, with no fetch and no working tree (the two store writers name the "
                         "commit they write on)")
    ap.add_argument("--main-branch", default="main", help="the branch whose merges carry Step: trailers")
    ap.add_argument("--live", help="the publisher's live-work file: project threads, open pull requests and branches")
    ap.add_argument("--sessions-source", default=LIVE_FILE_SOURCE, metavar="NAME",
                    help="where the stale-draft row reads the live sessions (default %s; SESSION_SOURCES holds the names)"
                    % LIVE_FILE_SOURCE)
    ap.add_argument("--out", help="the page to write; needed unless the checkout stands on the record branch")
    ap.add_argument("--block", action="store_true",
                    help="write only the roadmap data block (needs --out), for the page writer to splice in")
    ap.add_argument("--status-json", metavar="FILE",
                    help="write the Status tab's data as canonical JSON to FILE; with no --out it writes only FILE")
    ap.add_argument("--items-from", metavar="FOLDER",
                    help="read the waiting page's items from the `waiting` folder of the record branch (items/<id>.json) in "
                         "place of the live file's `items`; a missing `lane` reads as null; a folder with no meta/page.json reads unknown; refused (exit 2) without --live")
    ap.add_argument("--wait-items", metavar="FILE",
                    help="a JSON list of the waiting page's items, read only for the steps that wait with no open item "
                         "(default: the live file's items)")
    args = ap.parse_args(argv)
    status_path = pathlib.Path(args.status_json) if args.status_json is not None else None
    refusal = status_path_refusal(args.status_json) if status_path is not None else None
    if refusal:
        print("--status-json: %s, so nothing was written." % refusal, file=sys.stderr)
        raise SystemExit(1)
    if args.items_from is not None and args.live is None:
        print("--items-from needs --live, which every reader of the items needs, so nothing was written.", file=sys.stderr)
        raise SystemExit(2)
    page_wanted = not status_path or bool(args.out) or args.block
    repo = pathlib.Path(args.repo).resolve()
    if args.record_branch is None:
        args.record_branch = default_record_branch(repo)
    if args.record_ref:
        source, why = Ref(repo, args.record_ref), None
        source.label = args.record_branch  # the page names the steps' home by its branch, never by the commit
    else:
        source, why = record_source(repo, args.record_branch, fetch=True)
    if args.block and not args.out:
        raise SystemExit("--block writes the data block to a file, so name it with --out FILE.")
    if args.out:
        out = pathlib.Path(args.out)
    elif not page_wanted:
        out = status_path
    elif isinstance(source, Tree):
        out = repo / OUTPUT
    else:
        raise SystemExit("This checkout is not on the %s branch, so name the page to write with --out FILE."
                         % args.record_branch)
    data = None
    if source is not None:
        hits = conflict_markers(source)
        if hits:
            print("Conflict markers on %s, so no page was written. Resolve them, then build again:" % source.label)
            print("\n".join("  " + h for h in hits))
            raise SystemExit(1)
        data = load(source)
    info = build_info(repo, source, why)
    ref = main_ref(repo, args.main_branch)
    marks, strays, unread = landed_marks(repo, ref, args.main_branch, data["steps"] if data else {})
    extra, where = extras(repo, source)
    slug, found = github_slug(repo, extra), homes(repo)
    info["records"] = records(repo, found, slug, args.main_branch)
    info["health"] = health(repo, extra, where, slug, args.main_branch)
    info["live"] = live_ledger(args.live, live_work(args.live, data["steps"] if data else None, slug,
                                           lambda: read_step_leases(repo, slug), args.items_from))
    marks = add_marks(marks, pull_landed_marks(repo, ref, data["steps"] if data else None, info["live"]))
    # Every reader below takes doing from the open pulls: the live file's, else, for the status file, GitHub's list. With
    # neither read, each step keeps its stored status and doingWhy says that doing is unknown.
    stored, rest, named = data["steps"] if data else {}, None, None
    if args.live:
        why_doing = pair_why(info["live"])
        if not why_doing:
            named = live_doing(info["live"])
    elif status_path is not None:
        rest = open_pulls_rest(slug)
        rows, why_doing = rest
        if not why_doing:
            named = {sid for row in rows for sid in row.get("steps") or []}
    else:
        why_doing = info["live"]["read"]
    if why_doing:
        info["doingWhy"] = why_doing
    if data and named is not None:
        data["steps"] = read_doing(stored, named)
    info["landed"] = marks
    info["stalled"] = (stalled(data["steps"], marks, info["live"]) if data else
                       {"why": "unknown (steps unknown)", "steps": None, "paused": [], "badPause": [],
                        "items": None, "itemsWhy": "unknown (steps unknown)"})
    info["panels"].append({"name": "Live work", "home": "project threads and GitHub" if args.live else None,
                           "read": info["live"]["read"]})
    info["panels"].insert(1, {"name": "Merges", "home": ref or args.main_branch,
                              "read": "unknown (%s)" % unread if unread else short(repo, ref) or "unknown (git could not name the commit)"})
    info["ready"] = (ready_steps(data["steps"], info["live"], marks, unread) if data else
                     {"why": "unknown (steps unknown)", "steps": None, "unknown": []})
    if page_wanted:
        out.write_text(render_block(data, info) if args.block else render(data, info), encoding="utf-8")
    if status_path is not None and data is not None:
        # a checkout read as a Tree names HEAD's step folder
        tree = ruled_store.step_tree_id(repo, source.ref if isinstance(source, Ref) else "HEAD")
        status_path.write_text(status_json(data, info, slug, tree), encoding="utf-8")
    if data is None:
        print(f"{out.name}: steps unknown ({why})")
        print("%s: unknown (steps unknown)" % PAIR_LINE)
        print("\n".join(stalled_lines(info["stalled"])))
        print("\n".join(ready_lines(info["ready"])))
        if status_path is not None:
            # A null status file would replace a good one with nothing, so none is written and the run fails.
            print("--status-json: no status file was written, because the steps are unknown (%s)." % why, file=sys.stderr)
            raise SystemExit(1)
        return
    print(f"{out.name}: {len(data['steps'])} steps, {len(data['topics'])} topics, {len(data['meta'])} meta")
    pairs = todo_pairs(data["steps"], info["live"])
    if pairs is None:
        print("%s: %s" % (PAIR_LINE, pair_why(info["live"])))
    for k, number in pairs or []:
        print("%s: %s (#%d)" % (PAIR_LINE, k, number))
    misses, unread_files = mockup_misses(repo, data["steps"])
    for sid, mid in misses:
        print("%s: %s %s (%s)" % (MOCKUP_LINE, sid, mid, MOCKUP_REMEDY))
    for sid, mid, why in unread_files:
        print("%s: %s %s (%s)" % (MOCKUP_UNREAD_LINE, sid, mid, why))
    upkeep(data["steps"], added_at(source), marks, strays if not unread else ["unknown (%s)" % unread], info["live"],
           slug, repo, args.main_branch, unread, ref, source.ref if source is not None else None, args.sessions_source,
           data["meta"], rest)
    lines = stalled_lines(info["stalled"])
    if lines:
        print("\n".join(lines))
    lines = ready_lines(info["ready"])
    if lines:
        print("\n".join(lines))
    if args.wait_items is not None:
        items, items_why = wait_items(args.wait_items)
    else:
        items = info["live"].get("pageItems")
        items_why = info["live"].get("itemsWhy") or info["live"]["read"]
    for line in unasked_lines(stored, items, items_why):  # a wait stays a wait while a pull for the step is open
        print(line)
    if pairs or misses or info["stalled"]["steps"] or info["stalled"]["items"] or over_limit(info["ready"]):
        raise SystemExit(1)


def mockup_cites(step):
    """The mockup ids a step's note, why and ask cite, lowercased, in first-cited order, each once."""
    found = []
    for field in MOCKUP_TEXT:
        text = step.get(field)
        for hit in MOCKUP_ID.findall(text) if isinstance(text, str) else []:
            if hit.lower() not in found:
                found.append(hit.lower())
    return found


def cat_check(repo, asks, follow=False):
    """[(objectname, objecttype) or None, one per ask in order] from one `git cat-file --batch-check` fed the asks
    (`<rev>:<path>`, no line break) on stdin. An ask git reports missing or ambiguous is None, and so, with `follow`
    (--follow-symlinks), is a link git cannot resolve to an object. The whole result is None when git fails or
    prints a record this does not know, so a failed read is never read as an absent file."""
    out = git(repo, "cat-file", "--batch-check=%(objectname) %(objecttype)", *(["--follow-symlinks"] if follow else []),
              stdin="".join(ask + "\n" for ask in asks))
    if out is None:
        return None
    lines, rows = iter(out.split("\n")), []
    for ask in asks:
        line = next(lines, None)
        found = CAT_FOUND.fullmatch(line) if line is not None else None
        word, _, size = (line or "").partition(" ")
        if found:
            rows.append((found[1], found[2]))
        elif line in (ask + " missing", ask + " ambiguous"):
            rows.append(None)
        elif follow and word in CAT_LINK_WORDS and size.isdigit() and next(lines, None) is not None:
            rows.append(None)  # the record's second line names the link's target or the ask
        else:
            return None
    return rows if not any(lines) else None


def mockup_on_origin(repo, rels):
    """{rel: (state, why)} for design-folder files, each named by its checkout path as git names it: "ok" when some
    origin ref holds it as a file, "miss" when origin is readable and none does, "unknown" with the reason when it
    cannot tell. Origin is every remote-tracking ref under refs/remotes/origin/, as a fetch leaves them (an open PR's
    branch counts); the checkout's own files do not. A folder, a link or a submodule at the path is no file: the type
    read finds no blob there, or the link read resolves the blob to another object. A failed read, no origin ref, or
    a shallow checkout is unknown, never a miss or a pass. Cost: at most four git processes for all the files and
    refs (the ref listing, the shallow check, one batched type read, and one batched link read when some ref holds a
    blob at a path). The one home of the origin check (decision mockup-home)."""
    def every(state, why, among):
        return {rel: (state, why) for rel in among}
    if not rels:
        return {}
    refs = git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/")
    shallow = git(repo, "rev-parse", "--is-shallow-repository")
    if refs is None or shallow is None:
        return every("unknown", "the checkout could not be read", rels)
    if shallow.strip() == "true":
        return every("unknown", "a shallow checkout cannot show origin's files", rels)
    present = refs.split()
    if not present:
        return every("unknown", "no origin ref", rels)
    verdict = every("unknown", "the path holds a line break, which a batched git read cannot carry",
                    [rel for rel in rels if "\n" in rel or "\r" in rel])
    asks = [(rel, "%s:%s" % (ref, rel)) for rel in rels if rel not in verdict for ref in present]
    types = cat_check(repo, [ask for _, ask in asks])
    if types is None:
        verdict.update(every("unknown", "origin's files could not be read", [rel for rel, _ in asks]))
        return verdict
    blobs = [(rel, ask, row) for (rel, ask), row in zip(asks, types) if row and row[1] == "blob"]
    followed = cat_check(repo, [ask for _, ask, _ in blobs], follow=True) if blobs else []
    # A file resolves to its own blob when links are followed; a link resolves to its target, or to no object.
    held = {rel for (rel, _, row), again in zip(blobs, followed or []) if again == row}
    unread = {rel for rel, _, _ in blobs} if followed is None else set()
    for rel, _ in asks:
        if rel in held:
            verdict[rel] = ("ok", "")
        elif rel in unread:
            verdict[rel] = ("unknown", "origin's files could not be read")
        else:
            verdict[rel] = ("miss", "")
    return verdict


def mockup_state(repo, layout, file):
    """(state, detail) for one `mockups` entry, read with no process. state is "miss" for a path outside the design
    folder (a machine-home path, a link), "unknown" with detail as the reason for a layout that cannot be read (a
    malformed extras file) or a file outside the checkout, never a raise, and "origin" with detail as the file's
    checkout path as git names it, for mockup_on_origin to judge; the checkout's own file does not count."""
    try:
        found, _ = layout.mockup_file(str(repo), file)
    except Exception as err:  # a fault in the shared layout reads unknown
        return "unknown", "the layout could not be read: %s" % err
    if not found:
        return "miss", ""
    rel = os.path.relpath(found, str(repo)).replace(os.sep, "/")
    if rel == ".." or rel.startswith("../"):
        return "unknown", "the file is outside the checkout"
    return "origin", rel


def mockup_misses(repo, steps):
    """([(step id, mockup id)], [(step id, mockup id, why)]): each cited mockup id that has no file, and each whose
    file could not be read here. Only open steps (status not done) are judged. A step with no cited id holds none. The layout failing to load reads every cited
    id as unknown."""
    cites = {sid: mockup_cites(step) for sid, step in sorted(steps.items())
             if isinstance(step, dict) and step.get("status") != "done"}
    if not any(cites.values()):
        return [], []
    try:
        sys.path.insert(0, str(LINT))
        import layout
    except Exception as err:  # the layout is a shared file; a fault in it makes every file unknown
        return [], [(sid, mid, "the layout could not be read: %s" % err) for sid, ids in cites.items() for mid in ids]
    finally:
        if str(LINT) in sys.path:
            sys.path.remove(str(LINT))
    judged = []
    for sid, ids in cites.items():
        entries = steps[sid].get("mockups")
        entries = {str(k).lower(): v for k, v in entries.items()} if isinstance(entries, dict) else {}
        for mid in ids:
            judged.append((sid, mid, *(mockup_state(repo, layout, entries.get(mid)) if mid in entries else ("miss", ""))))
    # Origin is read once for every entry the layout sends to it, so the cost does not grow with the entries.
    on_origin = mockup_on_origin(repo, list(dict.fromkeys(detail for _, _, state, detail in judged if state == "origin")))
    misses, unread = [], []
    for sid, mid, state, detail in judged:
        if state == "origin":
            state, detail = on_origin[detail]
        if state == "miss":
            misses.append((sid, mid))
        elif state == "unknown":
            unread.append((sid, mid, detail))
    return misses, unread


def added_at(source):
    """Each step's first-commit time, from one git log; empty when git cannot answer."""
    return ruled_store.step_first_commits(source.repo, source.ref) or {}


def is_feel(d):
    """A step is a feel-fix unless `feel` is absent, false or null; a misread value keeps it open, never closes it."""
    feel = d.get("feel")  # identity tests: 0 == False in Python, and 0 is a misread value
    return feel is not None and feel is not False


def device_check(d):
    """"none" (absent or null), "valid" (how is simulator or device, at is an ISO time with a zone), or "bad"."""
    check = d.get("deviceCheck")
    if check is None:
        return "none"
    if not isinstance(check, dict) or check.get("how") not in ("simulator", "device") or not isinstance(check.get("at"), str):
        return "bad"
    try:
        zoned = datetime.datetime.fromisoformat(check["at"].replace("Z", "+00:00")).tzinfo is not None
    except ValueError:
        zoned = False
    return "valid" if zoned else "bad"


def names_step(pull, sid):
    """True when the pull's branch is the step id, or its title holds the id as a whole token, ignoring case.
    An empty id names nothing."""
    if not sid:
        return False
    if pull.get("branch") == sid:
        return True
    edge = "[A-Za-z0-9_-]"
    return re.search("(?<!%s)%s(?!%s)" % (edge, re.escape(sid), edge), pull["title"], re.I) is not None


def live_why(work):
    """Why the live read is unknown (no file, unreadable, stale, no sessions list), or None when it can be used."""
    work = work or {"read": "unknown (no --live file)"}
    return work["staleWhy"] if "staleWhy" in work else work["read"]


def pair_why(work):
    """Why the red pair line is unknown, or None. It reads readAt and pulls only: a missing sessions list or a bad
    session row must not mute it."""
    work = work or {"read": "unknown (no --live file)"}
    return work["pullWhy"] if "pullWhy" in work else work["read"]


def todo_pairs(steps, work):
    """(id, pull number) for each todo step that an open pull names, or None when the pulls read is unknown."""
    if pair_why(work):
        return None
    return [(k, p["number"]) for k, d in sorted(steps.items()) if d.get("status") in TODO_STATUS
            for p in work["pulls"] if names_step(p, k)]


def zoned_time(value):
    """`value` as an aware datetime, or None when it is not a string or not ISO with a zone. device_check keeps an older copy of this parse."""
    try:
        at = datetime.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return at if at.tzinfo else None


def created_at(pull):
    """The pull's createdAt as an aware datetime, or None when missing, not a string, or not ISO with a zone."""
    return zoned_time(pull.get("createdAt"))


def live_lane_holds(work, branch, skip=None):
    """True when a live lane holds the pull branch `branch`: a step of a live session row (liveRows: not ended,
    ENDED_BUCKETS) whose head refs (lane_head_refs: bare or lane/<id>) name it. `skip` is a session id whose row is left
    out, so a lane's own row does not hold its own draft. The one reading of "a live lane holds this draft", read by
    stale_drafts and stale_draft_pull."""
    return bool(branch) and any(branch in lane_head_refs(k) for sid, ids in work["liveRows"].items() if sid != skip
                                for k in ids)


REST_PAGE_SIZE = 100
REST_PAGE_CAP = 20


def rest_get(url, token):
    """(parsed JSON body, response headers) for one GitHub REST GET. Raises urllib.error.HTTPError on a non-2xx reply and
    ValueError on a body that is not JSON. The one place that touches the network, so a test replaces it."""
    request = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "roadmap-build"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.loads(reply.read().decode("utf-8")), reply.headers


def pull_shape_why(row):
    """Why a pulls-list row is unusable, or None. A row that is not shaped as the build reads it is never skipped."""
    if not isinstance(row, dict):
        return "a row is not an object"
    head = row.get("head")
    if type(row.get("number")) is not int:
        return "a row has no integer number"
    if not isinstance(row.get("draft"), bool):
        return "#%d has no boolean draft" % row["number"]
    if not isinstance(head, dict) or not isinstance(head.get("ref"), str):
        return "#%d has no head.ref" % row["number"]
    if zoned_time(row.get("updated_at")) is None:
        return "#%d has no usable updated_at" % row["number"]
    return None


# A cloud or local session id with no word character on either side.
SESSION_ID = re.compile(r"(?<!\w)(?:session_[0-9][A-Za-z0-9]{19,}|local_[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})(?!\w)")


def rest_rows(url, token, what, row_why, last=None):
    """(rows, None) or (None, why): the GitHub list at `url` (with a query), read a page at a time. `what` names the list
    in a why, and `row_why` says why a row is unusable, or None. `last(row)` true on a page's last row ends the read. A
    full page is otherwise followed by one more, at most REST_PAGE_CAP: the answer is complete or unknown, never a
    partial list."""
    rows = []
    for page in range(1, REST_PAGE_CAP + 1):
        try:
            body, headers = rest_get("%s&per_page=%d&page=%d" % (url, REST_PAGE_SIZE, page), token)
        except urllib.error.HTTPError as err:
            if err.code in (403, 429):
                return None, "unknown (GitHub refused the read, HTTP %d: rate limit or no access)" % err.code
            return None, "unknown (the %s read failed: HTTP %d)" % (what, err.code)
        except ValueError:
            return None, "unknown (the %s reply was not JSON)" % what
        except (OSError, http.client.HTTPException) as err:
            return None, "unknown (the %s read failed: %s)" % (what, err or type(err).__name__)
        if not isinstance(body, list):
            return None, "unknown (the %s reply was not a list)" % what
        for row in body:
            bad = row_why(row)
            if bad:
                return None, "unknown (%s read: %s)" % (what, bad)
        rows += body
        if len(body) < REST_PAGE_SIZE or (last and last(body[-1])):
            return rows, None
        left = headers.get("X-RateLimit-Remaining") if headers is not None else None
        if left is not None and str(left).strip() == "0":
            return None, "unknown (GitHub rate limit reached before the last page of %s)" % what
    return None, "unknown (more than %d %s: the read stopped at %d pages)" % (
        REST_PAGE_CAP * REST_PAGE_SIZE, what, REST_PAGE_CAP)


def github_token():
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")


def step_line_reader():
    """The step_line module, the one reader of a body's `Step:` lines, loaded on the first need."""
    if str(HERE) not in sys.path:  # a caller that loads this file by its path has no such entry
        sys.path.append(str(HERE))
    import step_line
    return step_line


def line_steps(body):
    """The step ids that the `done` and `left` lines of a pull body name, in body order, each once."""
    if not isinstance(body, str) or "Step:" not in body:
        return []
    lines, _bad = step_line_reader().parse(body)
    return list(dict.fromkeys(line["id"] for line in lines if line["kind"] != "none"))


def live_doing(work):
    """The step ids that the live pull rows name. The caller has checked pair_why(work)."""
    return {sid for pull in work["pulls"] for sid in pull.get("steps") or []}


def read_doing(steps, named):
    """`steps` with `doing` read from `named`, the ids that open pulls have a `Step:` line for (decision stalled-steps,
    Doing). A named step reads doing, unless it is done or folded or its status is none the build knows. A stored doing
    or active with no such line reads todo. A changed step is a copy, so no reading reaches a step file."""
    out = {}
    for sid, step in steps.items():
        status = step.get("status")
        read = status
        if sid in named:
            if status in KNOWN_STATUS and status not in ("done", "folded"):
                read = "doing"
        elif isinstance(status, str) and status.strip().casefold() in LIVE_STATUS:
            read = "todo"
        out[sid] = step if read == status else dict(step, status=read)
    return out


def open_pulls_rest(slug):
    """([{number, title, branch, head_repo, draft, updated_at, head, createdAt, url, session, steps}], None) for every open pull
    of `slug`, or (None, why). steps is line_steps of the body, left out when it names no step. head_repo is head.repo.full_name, None when GitHub gives no head repo (a deleted fork).
    head, createdAt and url are each left out when GitHub gave none. session is the last session id the pull's body
    names, or None when the body names none; the body is not kept.

    Reads GitHub's pulls list through rest_rows, so N open pulls cost N // 100 + 1 calls, at most REST_PAGE_CAP.
    """
    token = github_token()
    if not slug:
        return None, "unknown (the repo's GitHub name could not be read)"
    if not token:
        return None, "unknown (no GH_TOKEN or GITHUB_TOKEN to read the open pulls)"
    found, why = rest_rows("https://api.github.com/repos/%s/pulls?state=open" % urllib.parse.quote(slug, safe="/"),
                           token, "open pulls", pull_shape_why)
    if why:
        return None, why
    rows = []
    for row in found:
        head_repo = row["head"].get("repo")
        full_name = head_repo.get("full_name") if isinstance(head_repo, dict) else None
        rows.append({"number": row["number"], "title": row.get("title") if isinstance(row.get("title"), str) else "",
                     "branch": row["head"]["ref"], "head_repo": full_name if isinstance(full_name, str) else None,
                     "draft": row["draft"], "updated_at": zoned_time(row["updated_at"])})
        sessions = SESSION_ID.findall(row["body"]) if isinstance(row.get("body"), str) else []
        added = (("head", row["head"].get("sha")), ("createdAt", row.get("created_at")),
                 ("url", row.get("html_url")))
        rows[-1].update((key, value) for key, value in added if isinstance(value, str))
        rows[-1]["session"] = sessions[-1] if sessions else None
        named = line_steps(row.get("body"))
        if named:
            rows[-1]["steps"] = named
    return rows, None


SETTLED_MARK = "roadmap/data/meta/settled.json"


def merged_shape_why(row):
    """Why a closed-pulls row is unusable to settle, or None."""
    why = pull_shape_why(row)
    if why:
        return why
    if not isinstance(row.get("base"), dict) or not isinstance(row["base"].get("ref"), str):
        return "#%d has no base.ref" % row["number"]
    if row.get("merged_at") is not None and zoned_time(row["merged_at"]) is None:
        return "#%d has no usable merged_at" % row["number"]
    return None


def close_step(step, number, check):
    """Files a proved `done` on `step`: done, with the proof that done_without_check reads. A feel step with no valid
    device trial waits for it instead."""
    if is_feel(step) and device_check(step) != "valid":
        step["status"] = "blocked"
        step["wait"] = {"who": "trial", "text": "device trial, after: %s" % check, "pr": number}
        return
    step["status"] = "done"
    step.pop("wait", None)
    proof = "Done check green on main: #%d" % number
    note = step.get("note")
    step["note"] = "%s %s" % (note, proof) if isinstance(note, str) and note else proof


def parts_done(steps, step):
    """True when `step` has no `parts` list, or each part it names is `done`."""
    parts = step.get("parts")
    if not isinstance(parts, list):
        return True
    return all(isinstance(p, str) and (steps.get(p) or {}).get("status") == "done" for p in parts)


def file_line(steps, step, line, number):
    """Files one `done` or `left` line of pull `number` on `step`. False when a `done` is refused because another pull's
    wait holds the step and the line does not cover it. A `done` on a step with a part not done changes nothing."""
    if line["kind"] == "left":
        step["status"] = "blocked"
        step["wait"] = {"who": line["who"], "text": line["text"], "pr": number}
        return True
    held = step.get("wait")
    if held:
        by = held.get("pr") if isinstance(held, dict) else None
        if by is None or by not in (number, line["covers"]):
            return False
    if parts_done(steps, step):
        close_step(step, number, line["text"])
    return True


def took(step):
    """The pull numbers `step` records as taken."""
    return step["settled"] if isinstance(step.get("settled"), list) else []


def close_parents(steps, dirty, filed):
    """Closes each step whose `parts` are all done and that holds no wait, citing the newest pull a part took. A pull it
    already took closes it no second time, unless a part is in `filed`, the ids this run filed a line on. (ids changed,
    True when an uncommitted step was skipped)."""
    changed, skipped, again = set(), False, True
    while again:
        again = False
        for sid, step in steps.items():
            parts = step.get("parts")
            if not isinstance(parts, list) or not parts or step.get("wait") or step.get("status") in ("done", "folded"):
                continue
            if not parts_done(steps, step):
                continue
            number = max((n for p in parts for n in took(steps[p])), default=None)
            fresh = any(p in filed or p in changed for p in parts)
            if number is None or (number in took(step) and not fresh):
                continue
            if sid in dirty:
                skipped = True
                continue
            if number not in took(step):
                step["settled"] = took(step) + [number]
            close_step(step, number, "each part is done")
            changed.add(sid)
            again = True
    return changed, skipped


def write_json(path, value, ascii_only=False):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=ascii_only) + "\n", encoding="utf-8", newline="\n")


def settle(repo, slug, main_branch="main", wrote=None):
    """Files the `Step:` lines of the pulls merged into `main_branch` since the mark on the step files of the record
    checkout `repo`, oldest merge first. {"why": None or "unknown (...)", "noLine": [pull number]}. `noLine` lists each
    pull that names a step with no valid line, has a malformed `Step:` line or a line naming no step, or has a `done`
    another pull's wait refused. A body's `done` lines are not filed when it holds a malformed line, and a `done` is
    not filed on a step the same body has a `left` line for.

    The mark, SETTLED_MARK {"since": ISO}, is the newest `updated_at` GitHub gave, so no local clock is compared. It
    stays when a read fails or an uncommitted step is skipped. The steps are read again after GitHub, so one another
    writer edits during that read counts as uncommitted.

    It commits nothing. A dict passed as `wrote` gets {repo path: (prior bytes, written bytes or None, clean)} for each
    file written, filled before the write so a caller can put back a partial run. `clean` is False for a mark that was
    already uncommitted. Cost: at most two git status, two git ls-files, and one GitHub read for each REST_PAGE_SIZE
    pulls updated since the mark; no process per step."""
    repo = pathlib.Path(repo)

    def unknown(why):
        return {"why": why, "noLine": []}

    def read():
        try:
            return load(Tree(repo)), None
        except (ValueError, SystemExit) as err:
            return None, "unknown (the step files could not be read: %s)" % err

    data, why = read()
    if why:
        return unknown(why)
    mark = data["meta"].get("settled")
    since = zoned_time(mark.get("since")) if isinstance(mark, dict) else None
    if since is None:
        return unknown("unknown (%s holds no usable since)" % SETTLED_MARK)
    token = github_token()
    if not slug or not token:
        return unknown("unknown (no repo name, GH_TOKEN or GITHUB_TOKEN to read the merged pulls)")
    url = "https://api.github.com/repos/%s/pulls?state=closed&base=%s&sort=updated&direction=desc" % (
        urllib.parse.quote(slug, safe="/"), urllib.parse.quote(main_branch, safe=""))
    rows, why = rest_rows(url, token, "closed pulls", merged_shape_why,
                          last=lambda row: zoned_time(row["updated_at"]) < since)
    if why:
        return unknown(why)
    dirty = ruled_store.uncommitted_steps(str(repo))
    if dirty is None:
        return unknown("unknown (git status could not run)")
    data, why = read()
    if why:
        return unknown(why)
    steps = {k: d for k, d in data["steps"].items() if isinstance(d, dict)}
    mark = data["meta"].get("settled")
    if not isinstance(mark, dict):
        return unknown("unknown (%s holds no usable since)" % SETTLED_MARK)
    step_line = step_line_reader()
    fresh = [r for r in rows if zoned_time(r["updated_at"]) >= since]
    merged = {r["number"]: r for r in fresh if r.get("merged_at") and r["base"]["ref"] == main_branch}
    changed, no_line, skipped = set(), set(), False
    for row in sorted(merged.values(), key=lambda r: (zoned_time(r["merged_at"]), r["number"])):
        number, title = row["number"], row.get("title") if isinstance(row.get("title"), str) else ""
        lines, bad = step_line.parse(row.get("body") if isinstance(row.get("body"), str) else "")
        if bad:
            no_line.add(number)
        if not lines:
            pull = {"branch": row["head"]["ref"], "title": title}
            if any(pull["branch"] in lane_head_refs(k) or names_step(pull, k) for k in steps):
                no_line.add(number)
            continue
        before = {sid for sid, step in steps.items() if number in took(step)}
        left = {line["id"] for line in lines if line["kind"] == "left"}
        # parents last, so one body's line on a part is filed before its line on the parent
        for line in sorted(lines, key=lambda x: bool((steps.get(x["id"]) or {}).get("parts"))):
            sid = line["id"]
            if line["kind"] == "none" or sid in before or (line["kind"] == "done" and (bad or sid in left)):
                continue
            if sid in dirty:
                skipped = True
            elif sid not in steps:
                no_line.add(number)
            else:
                step = steps[sid]
                if not file_line(steps, step, line, number):
                    no_line.add(number)
                if number not in took(step):
                    step["settled"] = took(step) + [number]
                changed.add(sid)
    parents, parent_skipped = close_parents(steps, dirty, changed)
    now = local_time.central_iso(local_time.clock())

    def put(rel, value, ascii_only=False, clean=True):
        path = repo / rel
        prior = path.read_bytes()
        if wrote is not None:
            wrote[rel] = (prior, None, clean)
        write_json(path, value, ascii_only)
        if wrote is not None:
            wrote[rel] = (prior, path.read_bytes(), clean)

    for sid in sorted(changed | parents):
        steps[sid]["updatedAt"] = now
        put(ruled_store.step_path(sid), steps[sid], ruled_store.step_is_ascii(repo, sid))
    newest = max((r["updated_at"] for r in fresh), key=zoned_time, default=None)
    if not (skipped or parent_skipped) and newest and zoned_time(newest) > since:
        clean = ruled_store.uncommitted_paths(str(repo), [SETTLED_MARK]) == []
        put(SETTLED_MARK, dict(mark, since=newest), clean=clean)
    return {"why": None, "noLine": sorted(no_line)}


LIVE_FILE_SOURCE = "live-file"
# name -> reader of the sessions the lane check reads. `reader()` takes no arguments and returns (rows, None) or
# (None, why), rows being liveRows-style: {session id: [step id, ...]}. LIVE_FILE_SOURCE maps to None: its sessions are
# the live file's own list, which live_work reads, so it has no reader of its own. The registry holds only that name
# until the owner names a source (owner page item 894); no token or network source is wired.
SESSION_SOURCES = {LIVE_FILE_SOURCE: None}


def read_sessions_source(name):
    """(liveRows-style rows, None) or (None, why) from the registered reader `name`. A reader that raises, returns
    something other than a pair, gives neither rows nor a why, or gives rows of the wrong shape reads (None, why). A
    why the reader gives wins over rows it also gives."""
    try:
        got = SESSION_SOURCES[name]()
    except Exception as err:  # a reader is outside code: whatever it raises reads unknown and never stops the build
        return None, "the sessions source %s failed: %s" % (name, err or type(err).__name__)
    bad = "the sessions source %s returned a bad shape" % name
    if not isinstance(got, tuple) or len(got) != 2:
        return None, bad
    rows, why = got
    if why is not None:
        return (None, why) if isinstance(why, str) and why else (None, bad)
    if not isinstance(rows, dict) or not all(isinstance(sid, str) and isinstance(ids, list)
                                              and all(isinstance(k, str) for k in ids) for sid, ids in rows.items()):
        return None, bad
    return rows, None


def unknown_inner(why):
    """`why` without its `unknown (...)` wrapper, for a longer unknown entry."""
    return why[len("unknown ("):-1] if why.startswith("unknown (") and why.endswith(")") else why


def branch_commit_times(repo, branches):
    """({branch: aware datetime}, why or None): the newest commit time of each branch's remote ref, one `git log -1` per
    branch and no network. A branch whose time cannot be read (no ref, a ref on no commit, a git failure, text that is
    not an ISO time with a zone) is left out of the dict, so the caller reads it unknown. `why` is set only when no read
    could run at all (no checkout named)."""
    if repo is None:
        return {}, "the checkout was not named"
    times = {}
    for branch in dict.fromkeys(branches):
        read = git(repo, "log", "-1", "--format=%cI", "refs/remotes/origin/" + branch)
        at = zoned_time(read.strip()) if read else None
        if at is not None:
            times[branch] = at
    return times, None


def head_is_base(row, slug):
    """True when the pull's head branch lives in the base repo `slug`, so a commit read from origin is its commit. A
    fork's head ref can equal an origin branch name, and a deleted fork has no head repo (head_repo None). A row with no
    head_repo key counts as the base's."""
    if "head_repo" not in row:
        return True
    head = row["head_repo"]
    return isinstance(head, str) and isinstance(slug, str) and head.casefold() == slug.casefold()


def draft_table(rows, now, lanes, marks, marks_why, times, slug=None):
    """One row per open draft pull of `rows` (open_pulls_rest's), the one reading the stale-draft entries derive from:
    {number, branch, lane, commit, verdict}. lane is `live` (a live lane holds the branch), `held` (held or reviewLog
    true), `none`, or `unknown` (the marks are unread or the pull has no live row). commit is the branch's newest
    commit time from `times`, taken only for a draft whose updated_at is over STALE_DRAFT_HOURS old, whose head is in
    the base repo `slug` (head_is_base), and whose commit is not dated after `now`; else None. verdict is `fresh`
    (updated_at or the commit is under STALE_DRAFT_HOURS old), `unknown` (stale updated_at, no usable commit time: a
    fork, a deleted fork, an unread ref or a future-dated commit) or `stale`. A commit moves a stale-looking draft to
    fresh, never a fresh one to stale."""
    limit = STALE_DRAFT_HOURS * 3600
    table = []
    for p in rows:
        if not p["draft"]:
            continue
        mark = marks.get(p["number"])
        if live_lane_holds(lanes, p["branch"]):
            lane = "live"
        elif marks_why or mark is None:
            lane = "unknown"
        else:
            lane = "held" if mark.get("held") is True or mark.get("reviewLog") is True else "none"
        looks_stale = (now - p["updated_at"]).total_seconds() > limit
        commit = times.get(p["branch"]) if looks_stale and head_is_base(p, slug) else None
        # A commit dated after `now` is a skewed clock, not recent work: it reads unknown (as a future readAt does).
        if commit is not None and commit > now:
            commit = None
        if not looks_stale or (commit is not None and (now - commit).total_seconds() < limit):
            verdict = "fresh"
        else:
            verdict = "stale" if commit is not None else "unknown"
        table.append({"number": p["number"], "branch": p["branch"], "lane": lane, "commit": commit, "verdict": verdict})
    return table


def stale_drafts(work, rest=None, now=None, source=LIVE_FILE_SOURCE, repo=None, slug=None):
    """Entries for each draft pull whose updated_at is over STALE_DRAFT_HOURS before `now` and whose newest branch
    commit is not under that old, with no live lane (an ended lane holds none), or unknown entries. `rest` is
    open_pulls_rest's (rows, why). `source` names where the sessions come from (SESSION_SOURCES). Under live-file they
    are the live file's sessions list, and a live file that cannot be read makes the row one unknown entry that counts
    the stale-looking drafts and names none. A registered reader's rows replace those sessions for the lane check, so
    the live file need not be fresh for them; the reader is read only when a draft is stale, and one that gives a why,
    raises or returns a bad shape makes the same one unknown entry. A name the registry does not hold reads `unknown
    (sessions source NAME is not wired)`. The held and reviewLog marks come from the live pulls rows under every
    source. A stale draft with no live pulls row, or whose marks come from a live file that is not usable, reads
    unknown naming its number, never listed. Each stale-looking draft's commit time is read once from `repo`'s
    checkout (branch_commit_times), only for a pull whose head repo is the base repo `slug`; one whose time is unread,
    dated after `now`, or from a fork or a deleted fork, and that no lane, hold or review log silences reads
    `unknown (#N branch X has no commit time)`. Every entry derives from draft_table."""
    rows, rest_why = rest if rest else (None, "unknown (the open pulls were not read)")
    if rest_why:
        return [rest_why]
    if source not in SESSION_SOURCES:
        return ["unknown (sessions source %s is not wired)" % source]
    now = now or datetime.datetime.now(datetime.timezone.utc)
    old = [p for p in rows if p["draft"] and (now - p["updated_at"]).total_seconds() > STALE_DRAFT_HOURS * 3600]
    marks_why = None  # why the live pulls marks cannot be trusted; live-file's check below covers its own
    if source == LIVE_FILE_SOURCE:
        lanes, why = work, live_why(work)
    else:
        lanes, why = {"liveRows": {}}, None
        if old:
            held_rows, why = read_sessions_source(source)
            lanes = {"liveRows": held_rows}
        marks_why = pair_why(work)
    if why:
        return ["unknown (sessions not read: %s; REST read: %d stale-looking drafts)" % (unknown_inner(why), len(old))]
    marks = {} if marks_why else {p["number"]: p for p in work["pulls"]}
    times, _ = branch_commit_times(repo, [p["branch"] for p in old if head_is_base(p, slug)])
    titles = {p["number"]: p["title"] for p in rows}
    out = []
    for row in draft_table(rows, now, lanes, marks, marks_why, times, slug):
        # A pull that a hold list names or whose review log is posted waits on a named owner, not forgotten.
        if row["verdict"] == "fresh" or row["lane"] in ("live", "held"):
            continue
        if row["lane"] == "unknown":
            # A draft with no live pulls row has unread held and reviewLog marks, so it reads unknown, never listed.
            out.append("unknown (#%d held and reviewLog are unread: %s)" % (row["number"], unknown_inner(marks_why))
                       if marks_why else
                       "unknown (#%d has no live pulls row, so held and reviewLog are unread)" % row["number"])
        elif row["verdict"] == "unknown":
            out.append("unknown (#%d branch %s has no commit time)" % (row["number"], row["branch"]))
        else:
            out.append("#%d (%s)" % (row["number"], row["branch"] or titles[row["number"]]))
    return out


# The words that say a step waits on pull request #N. One list, so a placement check can share it.
WAIT_ON_PULL_PHRASES = ("after", "once", "until", "when", "blocked on", "stacked on", "stacks on", "stack on",
                        "built on", "wait on", "waits on", "wait for", "waits for", "waiting on", "waiting for",
                        "lands with")
# `PR ` may sit before #N. A match followed by closed or merged is history ("continues here after #46 closed"), not a wait.
WAIT_ON_PULL = re.compile(r"\b(?:%s)\s+(?:PR\s+)?#(\d+)\b(?!\s+(?:closed|merged)\b)"
                          % "|".join(r"\s+".join(map(re.escape, ph.split())) for ph in WAIT_ON_PULL_PHRASES), re.I)


def waits_on_closed_pulls(open_, work, repo=None, ref=None):
    """Entries `step (#N)` for each open step whose title, why or note waits on a pull request #N that the live file
    shows closed and not merged (a landedPulls row with merged false, and no pulls row or merged row for N), or one
    unknown entry (also when the live file has no landedPulls key). A merged-false row whose head is an ancestor of
    `ref` (head_on_main) is skipped: its work landed, as pull_landed_marks reads it. With no `ref` none is skipped.
    The live file holds only the closed pulls the publisher reads, so a PR closed earlier is not seen."""
    why = pair_why(work)
    if why:
        return [why]
    if work["landedPulls"] is None:
        return ["unknown (the live file has no landedPulls list)"]
    dead = {r["number"] for r in work["landedPulls"] if r.get("merged") is False}
    dead -= {r["number"] for r in work["landedPulls"] if r.get("merged") is True}
    dead -= {p["number"] for p in work["pulls"]}
    waits = []
    for k, d in open_:
        text = " ".join(str(d.get(f) or "") for f in ("title", "why", "note"))
        waits.append((k, {int(m) for m in WAIT_ON_PULL.findall(text)} & dead))
    waited = set().union(*(ns for _, ns in waits)) if waits else set()
    seen = {}
    dead -= {r["number"] for r in work["landedPulls"]
             if r["number"] in waited and head_on_main(repo, ref, r.get("head"), seen)}
    return ["%s (#%d)" % (k, n) for k, ns in waits for n in sorted(ns & dead)]


def lane_live(work, lane, item=False):
    """True when `lane` has live work: a live session of this repo carries cs-step:<lane>, or an open pull's branch
    is `<lane>` or `lane/<lane>`. An item's lane (`item=True`, a waiting-page item's answer route) is also live on
    cs-topic:<lane> and cs-build:<lane>, so a topic lane or a tier such as arbiter counts. A step never is: a
    topic session does not work one step, and every lane session carries cs-build:lane. The caller has checked
    live_why(work) first. A step's lane session counts unless it has ended (liveSteps)."""
    tags = work["laneTags"]
    held = work["sessionSteps"] if item else work["liveSteps"]  # an ended lane holds no step, but still holds its item
    return (lane in held or (item and (TOPIC_TAG + lane in tags or BUILD_TAG + lane in tags))
            or any(p.get("branch") in lane_head_refs(lane) for p in work["pulls"]))


def laneless(open_, marks, work):
    """(why, [(id, fix)]): each doing or active step with no live lane and no open PR, in step order. `why` is the
    reason the live read is unknown, else None, and then the list is the answer. `fix` is "todo", or the landed
    marks (a list of "#N") when the step landed on main. A step with an unknown status is never listed here."""
    why = live_why(work)
    if why:
        return why, []
    out = []
    for k, d in open_:
        if d.get("status") in LIVE_STATUS and not lane_live(work, k):
            if k in marks and is_feel(d) and device_check(d) != "valid":
                continue  # the device row lists it; it must not read "set to done" before a device check
            out.append((k, marks[k] if k in marks else "todo"))
    return None, out


def unlaned(open_, marks, work):
    """Entries for each doing or active step with no live session and no open PR, or one unknown entry."""
    why, rows = laneless(open_, marks, work)
    if why:
        return [why]
    fix = dict(rows)
    out = []
    for k, d in open_:
        status = d.get("status")
        if status not in KNOWN_STATUS:
            out.append('%s (unknown status "%s")' % (k, status))
        elif k in fix:
            out.append("%s (set to todo)" % k if fix[k] == "todo"
                       else "%s (set to done: landed in %s)" % (k, ", ".join(fix[k])))
    return out


def open_steps(steps):
    """(id, step) for each step not done, in step order."""
    return sorted(((k, d) for k, d in steps.items() if d.get("status") != "done"),
                  key=lambda kd: kd[1].get("order", 1e9))


def pause_why(step):
    """None when the step's `paused` field is a valid disposition, else what is wrong with it. Triage writes it:
    {"why": non-empty text, "decides": owner|coordinator|triage, "at": ISO with a zone, "by": "triage"}."""
    p = step.get("paused")
    if not isinstance(p, dict):
        return "paused is not an object"
    if not (isinstance(p.get("why"), str) and p["why"].strip()):
        return "paused has no why"
    if p.get("decides") not in PAUSE_DECIDES:
        return "paused.decides is not one of %s" % ", ".join(PAUSE_DECIDES)
    if zoned_time(p.get("at")) is None:
        return "paused.at is not an ISO time with a zone"
    if p.get("by") != "triage":
        return "paused.by is not triage"
    return None


def stalled_items(work):
    """([{"n", "lane"}], None) for the open waiting-page items whose lane has no live work, else (None, why). An
    open item whose row has no `lane` key reads unknown, never zero: the publisher has not said where its answer
    went. A null lane names no lane and is never stalled."""
    why = live_why(work) or (work or {}).get("itemsWhy")
    if why:
        return None, why
    rows = work["pageItems"]
    if any(r["status"] != "closed" and "lane" not in r for r in rows):
        return None, "unknown (an open items row has no lane key)"
    return [{"n": r["n"], "lane": r["lane"]} for r in rows
            if r["status"] != "closed" and r["lane"] and not lane_live(work, r["lane"], item=True)], None


def stalled(steps, marks, work):
    """The page's stalled block: {"why", "steps", "paused", "badPause", "items", "itemsWhy"}.
    `steps` is a list of next_act entries plus "fix", or None only when `why` says the live read is unknown, never [].
    A step with a valid `paused` field moves to `paused` (ids); a wrong-shaped one stays stalled and is listed in
    `badPause`. `items` is the open waiting-page items whose lane has no live work, or None with `itemsWhy`."""
    why, rows = laneless(open_steps(steps), marks, work)
    out = {"why": why, "steps": None if why else [], "paused": [], "badPause": []}
    read = None if why else live_read(work)
    for k, fix in rows:
        if "paused" in steps[k]:
            bad = pause_why(steps[k])
            if bad is None:
                out["paused"].append(k)
                continue
            out["badPause"].append({"id": k, "why": bad})
        out["steps"].append(dict(next_act(k, steps[k], fix, read), fix=fix))
    out["items"], out["itemsWhy"] = stalled_items(work)
    return out


def stalled_lines(block):
    """The lines the build prints for a stalled block, each beginning STALLED_LINE. An unknown read prints an
    unknown line and no entry, so it never reads as a stall (verification-report-unknown-reads)."""
    out = []
    if block["steps"] is None:
        out.append("%s: %s" % (STALLED_LINE, block["why"]))
    for s in block["steps"] or []:
        out.append("%s: %s (%s)" % (STALLED_LINE, s["id"], fix_act(s["fix"])))
    if block["items"] is None:
        out.append("%s: items %s" % (STALLED_LINE, block["itemsWhy"]))
    for i in block["items"] or []:
        out.append("%s: item %d (lane %s: re-route, close or resume)" % (STALLED_LINE, i["n"], i["lane"]))
    return out


def step_age(step, read):
    """Whole hours from the step's updatedAt to `read`, at least 0, or None when updatedAt is missing or not ISO with a zone."""
    at = zoned_time(step.get("updatedAt"))
    return None if at is None else max(0, int((read - at).total_seconds() // 3600))


def live_read(work):
    """The live file's readAt as a datetime. The caller has checked live_why(work) first."""
    return datetime.datetime.fromisoformat(work["read"].replace("Z", "+00:00"))


def fix_act(fix):
    """The next act of a doing or active step with no lane: `fix` is "todo" or the landed marks (a list of "#N")."""
    return "resume, pause or done" if fix == "todo" else "done: landed in %s" % ", ".join(fix)


def next_act(sid, step, fix, read):
    """The one home of a step's next act: {"id", "act", "owner", "age"}. A ready step passes fix None and its act is
    `start lane`; a doing or active step with no lane passes its fix (fix_act). The owner is the step's `owner` field,
    else coordinator. The age is step_age at `read`, or None."""
    owner = step.get("owner")
    return {"id": sid, "act": "start lane" if fix is None else fix_act(fix),
            "owner": owner if isinstance(owner, str) and owner.strip() else "coordinator", "age": step_age(step, read)}


def phase_unusable(step):
    """True when a step's phase cannot be read as a phase name: missing, not text, or not as phase names are written
    (lower case, no stray space), so a `Now` must not drop out of the ready list unseen."""
    phase = step.get("phase")
    return not isinstance(phase, str) or not phase or phase != phase.strip().lower()


def session_wait(step):
    """True when the step is blocked and a session holds what is left (`wait.who`), so a session can start it."""
    held = step.get("wait")
    return step.get("status") == "blocked" and isinstance(held, dict) and held.get("who") == "session"


def ready_steps(steps, work, marks=None, marks_why=None):
    """The page's ready block: {"why", "steps": [next_act entry] | None, "unknown": [step id]}. A step is listed when
    its status is todo or ready, or it is blocked on a session (session_wait), its phase is now, no live lane holds it (an ended lane does not), no open pull names
    it (pulled_steps), it has no valid `paused` field, no open waiting-page item homed to it lacks a lane (an
    unanswered item), and it has not landed on main (`marks`; the landed upkeep rows name it; a session_wait step
    stays listed, since what landed is not all of it). A todo step with an
    unusable phase is not listed; its id goes in `unknown`. `steps` is None only when `why` says a read is unknown,
    never []: the live read, or main (`marks_why`, landed_marks' why), since then no step can be shown landed."""
    _, why = stalled_items(work)  # live_why, then itemsWhy, then an open row with no lane key
    if not why and marks_why:
        why = "unknown (%s)" % marks_why
    if why:
        return {"why": why, "steps": None, "unknown": []}
    unanswered = {item_home(r) for r in work["pageItems"] if r["status"] != "closed" and not r["lane"]}
    pulled = pulled_steps(steps, work)
    read = live_read(work)
    out, unknown = [], []
    for k, d in open_steps(steps):
        rest = session_wait(d)
        if (not (rest or d.get("status") in TODO_STATUS) or (k in (marks or {}) and not rest) or k in pulled
                or lane_live(work, k)
                or pause_why(d) is None or k in unanswered):
            continue
        if phase_unusable(d):
            unknown.append(k)
        elif d["phase"] == "now":
            out.append(next_act(k, d, None, read))
    return {"why": None, "steps": out, "unknown": unknown}


def pulled_steps(steps, work):
    """The steps the ready list holds back for an open pull: the todo steps one names (todo_pairs, which the pair line
    prints) and the session_wait steps one names. The caller has checked live_why(work), which covers the pulls read."""
    return ({k for k, _ in todo_pairs(steps, work) or []}
            | {k for k, d in steps.items() if session_wait(d) and any(names_step(p, k) for p in work["pulls"])})


def over_limit(block):
    """The listed ready entries more than READY_AGE_LIMIT_HOURS whole hours old. An unknown age is never over."""
    return [s for s in block["steps"] or [] if s["age"] is not None and s["age"] > READY_AGE_LIMIT_HOURS]


def ready_lines(block):
    """The lines the build prints for a ready block: a `ready not started` line per step, a `ready over limit` line per
    step over the limit, then the `ready not started count` line. A step with an unusable phase prints one unknown
    line that names it, and the count then reads unknown. An unknown read prints one unknown line each for the list
    and the count, no entry and no red line, never zero."""
    if block["steps"] is None:
        return ["%s: %s" % (READY_LINE, block["why"]), "%s: %s" % (READY_COUNT_LINE, block["why"])]
    unknown = block.get("unknown") or []
    count = ("unknown (%s has no usable phase)" % ", ".join(unknown)) if unknown else "%d" % len(block["steps"])
    return (["%s: %s (%s)" % (READY_LINE, s["id"], "age unknown" if s["age"] is None else "%dh" % s["age"])
             for s in block["steps"]]
            + ["%s: unknown (%s has no usable phase)" % (READY_LINE, k) for k in unknown]
            + ["%s: %s (%s; owner %s; age %dh)" % (READY_OVER_LINE, s["id"], s["act"], s["owner"], s["age"])
               for s in over_limit(block)]
            + ["%s: %s" % (READY_COUNT_LINE, count)])


CLAIM = re.compile(
    r"(?<![\w-])(?i:finding|checked)(?![\w-])[^.\n]{0,40}?"  # any case; no letter, digit or hyphen touches it
    r"(?:(?P<iso>\d{4}-\d{2}-\d{2})(?!\d)|"
    r"(?P<md>(?P<mon>(?=[A-Z])(?i:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"  # capital first letter
    r"sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?))\s+(?P<day>\d{1,2})(?!\d)"
    r"(?:(?:,\s*|\s+)(?P<year>\d{4})(?!\d))?))")
MONTH_ABBR = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def dated_claims(open_, today):
    """Entries `<step> (<date as written>)` for each doing or active step whose newest dated claim is STALE_DAYS old."""
    out = []
    for k, d in open_:
        note = d.get("note")
        if d.get("status") not in LIVE_STATUS or not isinstance(note, str):
            continue
        newest = None  # (date, as written)
        for m in CLAIM.finditer(note):
            try:
                if m.group("iso"):
                    when, text = datetime.date.fromisoformat(m.group("iso")), m.group("iso")
                else:
                    mon, day = MONTH_ABBR.index(m.group("mon")[:3].lower()) + 1, int(m.group("day"))
                    if m.group("year"):
                        when = datetime.date(int(m.group("year")), mon, day)
                    else:
                        when = datetime.date(today.year, mon, day)
                        if when > today:
                            when = datetime.date(today.year - 1, mon, day)
                    text = m.group("md")
            except ValueError:
                continue
            if newest is None or when > newest[0]:
                newest = (when, text)
        if newest and (today - newest[0]).days >= STALE_DAYS:
            out.append("%s (%s)" % (k, newest[1]))
    return out


def item_home(row):
    """The step id a waiting-page item row is homed to: its `home` without a leading `step `, in any case."""
    return re.sub(r"^step\s+", "", row["home"].strip(), flags=re.IGNORECASE)


def unfiled(steps, work):
    """Entries `<step> (page item <n>)` for each closed page item whose open home step never cites it, or one unknown entry."""
    work = work or {"read": "unknown (no --live file)"}
    if "itemsWhy" not in work:
        return [work["read"]]
    if work["itemsWhy"]:
        return [work["itemsWhy"]]
    out = []
    for row in work["pageItems"]:
        home = item_home(row)
        step = steps.get(home)
        if row["status"] != "closed" or step is None or step.get("status") == "done":
            continue
        cited = re.compile(r"\bitem\s+#?%d\b" % row["n"], re.IGNORECASE)
        words = " ".join(v for v in (step.get(key) for key in ("note", "why", "ask")) if isinstance(v, str))
        if not cited.search(words):
            out.append("%s (page item %d)" % (home, row["n"]))
    return out


def rulings_with_no_step(repo):
    """The id of each open ruling in the store on origin/roadmap that names no step, read by ruled_store (open_entries
    and steps_of), or one unknown entry when the store cannot be read or the checkout was not named."""
    if repo is None:
        return ["unknown (the checkout was not named)"]
    entries, state = ruled_store.read_store(repo, strict=True)  # strict: a lost ruling file reads unreadable, not skipped
    if state == "unreadable":
        return ["unknown (the ruling store could not be read)"]
    return sorted(str(e.get("id", "?")) for e in ruled_store.open_entries(entries, repo) if not ruled_store.steps_of(e))


NOTES_ROW = "notes expired or undated"


class Summary(list):
    """An upkeep row that prints a count of its own and one detail line, not one entry per item."""


def summary_row(count, detail):
    row = Summary([detail] if detail else [])
    row.count = count
    return row


def notes_summary(repo):
    """(count, detail) of the upkeep row NOTES_ROW: the note files of the checkout whose last Seen date is over 30 days
    old, and those with no valid Seen date (decision notes-sightings-expiry). The count is both added; the detail names the
    split and the oldest expired note. One listing and one read per note, inside the build; it writes nothing."""
    if repo is None:
        return 1, "unknown (the checkout was not named)"
    try:
        expired, undated = check_record_slugs.expired_notes(repo, check_record_slugs.today())
    except (check_record_slugs.layout.LayoutError, OSError, ValueError):  # a layout fault is named by the checks that own it
        return 1, "unknown (the note folder could not be read)"
    if not expired and not undated:
        return 0, ""
    oldest = " (%s)" % min(expired)[1] if expired else ""
    return len(expired) + len(undated), "%d expired%s, %d undated" % (len(expired), oldest, len(undated))


def stale_by_phase(stale, ages, steps):
    """The printed lines of the untouched row when it is over STALE_LIST_MAX: a head line, then one per phase (most
    untouched steps first, then name) with its count and its STALE_OLDEST oldest steps, `id (Nd)`, a step whose age cannot
    be read ranking oldest and showing `?`. Phases past STALE_PHASES fold into one `other phases` line. The age is
    updatedAt, which a bulk triage edit resets, so such a step looks young: the steps hold no creation date to use instead."""
    by = {}
    for k in stale:
        by.setdefault(steps[k].get("phase"), []).append(k)
    order = sorted(by, key=lambda ph: (-len(by[ph]), str(ph)))
    label = "untouched %d days in a live phase" % STALE_DAYS
    out = ["  %s: %d in %d phase%s, largest first" % (label, len(stale), len(by), "" if len(by) == 1 else "s")]
    for ph in order[:STALE_PHASES]:
        oldest = sorted(by[ph], key=lambda k: (ages[k] is not None, -(ages[k] or 0), k))[:STALE_OLDEST]  # cut-ok: the count leads the line; these are its oldest
        out.append("    %s: %d (%s)" % (ph, len(by[ph]), ", ".join(
            "%s (%s)" % (k, "?" if ages[k] is None else "%dd" % ages[k]) for k in oldest)))
    rest = order[STALE_PHASES:]
    if rest:
        out.append("    other phases: %d phases, %d steps" % (len(rest), sum(len(by[ph]) for ph in rest)))
    return out


DEBTS_ROW = "open debts"


def debts_summary(repo):
    """(count, detail) of the upkeep row DEBTS_ROW: the debt files of the checkout, and `next: <slug>`, the debt that
    `check_record_slugs.py --next-debt` names (open_debts and next_debt, the one home). One listing and one read per
    debt, inside the build; it writes nothing."""
    if repo is None:
        return 1, "unknown (the checkout was not named)"
    try:
        found = check_record_slugs.open_debts(repo)
        return len(found), ("next: " + check_record_slugs.next_debt(repo, found)) if found else ""
    except (check_record_slugs.layout.LayoutError, OSError, ValueError):
        return 1, "unknown (the debt folder could not be read)"


SPOT_CHECK_ROW = "test spot check"
SPOT_CHECK_PLANTS = "lint/spot_check_labelled.json"
SPOT_CHECK_LAST_RUN = "test-spot-check"  # the stem of roadmap/data/meta/test-spot-check.json
SPOT_CHECK_DAYS = 7  # time-pinned-ok: only when the roadmap row reads due, a line a person reads; it stops no run. The cadence the owner set (14:18 CST Dec 12, 2026): once a week
# The commit the first run starts at: main a week before the cost was measured (decision test-spot-check, "Who runs it").
SPOT_CHECK_SEED = "816aaff2d7"
COMMIT_WORD = re.compile(r"[0-9a-fA-F]{7,40}")


def spot_check_command(since):
    """The whole pack command, runnable as printed from any checkout: it fetches origin/main first, because a checkout with
    an old origin/main reads an empty week. Each run takes a new folder, because a pack run refuses a folder that holds an
    earlier run; the key folder is the default, beside the packs."""
    return 'git fetch origin main && python3 lint/spot_check_pack.py --since %s --head origin/main --out "$(mktemp -d)/packs"' % since


def spot_check_summary(repo, meta):
    """(count, detail) of the upkeep row SPOT_CHECK_ROW, or None when the checkout holds no plants file (a repo that does
    not run the spot check shows no row, never a permanent unknown). The last-run file is meta[SPOT_CHECK_LAST_RUN]:
    {"commit", "since", "time", "packCount", "notChecked", "packs": [{"pack", "score", "trusted"}]}, written by
    lint/spot_check_pack.py's score mode ("since" is the commit the run started from; "commit" is the commit judged, or, when a
    pack was not trusted, "since"; "notChecked" is the packs that held no plant). The row is due, with the whole pack command,
    when the file is over SPOT_CHECK_DAYS old, holds a pack not trusted, or holds fewer packs than the run wrote (the command
    then starts at "since"), or is missing (the command starts at SPOT_CHECK_SEED). Every row that reads a whole file ends its
    detail with the pack tally, "35 packs, 34 checked, 1 not checked". A file that load() skipped as cut off, and a file that
    parses but lacks a field, read unknown; the cut-off one prints the command from SPOT_CHECK_SEED. No process, no file
    written: the file is read by load()."""
    if repo is None or not (pathlib.Path(repo) / SPOT_CHECK_PLANTS).is_file():
        return None
    now = datetime.datetime.now(datetime.timezone.utc)
    where = "roadmap/data/meta/%s.json" % SPOT_CHECK_LAST_RUN
    if SPOT_CHECK_LAST_RUN in getattr(meta, "unreadable", ()):
        return 1, "unknown (the last-run file at %s is cut off or not JSON): %s" % (where, spot_check_command(SPOT_CHECK_SEED))
    last = (meta or {}).get(SPOT_CHECK_LAST_RUN)
    if last is None:
        return 1, "due (no last run at %s): %s" % (where, spot_check_command(SPOT_CHECK_SEED))
    fields = [last.get(k) if isinstance(last, dict) else None for k in spot_check_pack.LAST_RUN_FIELDS]
    at, packs, commit, since, count, not_checked = zoned_time(fields[0]), *fields[1:]
    if (at is None or not isinstance(packs, list) or not all(isinstance(p, dict) for p in packs)
            or not all(isinstance(c, str) and COMMIT_WORD.fullmatch(c) for c in (commit, since))
            or any(isinstance(n, bool) or not isinstance(n, int) for n in (count, not_checked))
            or not 0 <= not_checked <= count):
        return 1, "unknown (no readable last run at %s)" % where
    if len(packs) != count:
        return 1, "due (the run wrote %d packs, the last-run file holds %d): %s" % (count, len(packs), spot_check_command(since))
    tally = spot_check_pack.pack_tally(count, not_checked)
    untrusted = [str(p.get("pack")) for p in packs if p.get("trusted") is not True]
    if untrusted:
        return 1, "due (not trusted: %s; %s): %s" % (", ".join(untrusted), tally, spot_check_command(since))
    age = now - at
    if age <= datetime.timedelta(days=SPOT_CHECK_DAYS):
        return 0, tally
    return 1, "due (judged %d days ago; %s): %s" % (age.days, tally, spot_check_command(commit))


def shown_green(text):
    """True when the text holds `Done check green on main:` (GREEN_PHRASE) and then, with no word between, a ref
    that DONE_REF_RE accepts. A URL holds its ref inside the word, and `PR 12` holds a space, so a ref counts when only
    non-space text lies between the phrase and its start."""
    for m in GREEN_PHRASE.finditer(text):
        ref = DONE_REF_RE.search(text, m.end())
        if ref and not re.search(r"\s", text[m.end():ref.start()]):
            return True
    return False


def done_without_check(steps):
    """Entries for each done step updated on or after DONE_CHECK_SINCE that does not show its Done check green on main."""
    since = zoned_time(DONE_CHECK_SINCE)
    out = []
    for k, d in sorted(steps.items()):
        if d.get("status") != "done":
            continue
        at = zoned_time(d.get("updatedAt"))
        if at is None:
            out.append("%s (updatedAt unreadable)" % k)
            continue
        if at < since:
            continue
        texts = [v for v in (d.get(key) for key in MOCKUP_TEXT) if isinstance(v, str)]
        if not any(DONE_CHECK.search(t) for t in texts):
            out.append(k)
            continue
        if not any(shown_green(t) for t in texts):
            out.append("%s (not shown green on main)" % k)
    return out


def running_under(step, sid):
    """True when the step's `lane` (stripped) is the session `sid` and its status (stripped, casefolded) is in
    LIVE_STATUS. A padded lane id or a cased status still holds the lane."""
    lane, status = step.get("lane"), step.get("status")
    return (isinstance(lane, str) and lane.strip() == sid
            and isinstance(status, str) and status.strip().casefold() in LIVE_STATUS)


# The session keys idle_lanes reads for the joint line; live_work copies them into laneSessions.
JOINT_SESSION_KEYS = ("idle_since", "unarchived_epoch")
# A pull whose title or branch holds this word is a records pull: the lane's records may not have landed yet.
RECORDS_WORD = re.compile(r"(?<![A-Za-z0-9])records(?![A-Za-z0-9])", re.I)


def stale_draft_pull(pull, read, doing, work, sid):
    """True when `pull` is a draft over STALE_DRAFT_HOURS old at `read`, neither held nor carrying a review log, with a
    full 40-hex head sha (so it can be shown off main), on no branch another live lane's row holds (live_lane_holds,
    the lane `sid` left out: its own row holds its own drafts) and no doing step named in its branch or title (`doing`:
    step ids)."""
    at = created_at(pull)
    return (pull.get("draft") is True and pull.get("held") is not True and pull.get("reviewLog") is not True
            and isinstance(pull.get("head"), str) and FULL_HEAD_SHA.fullmatch(pull["head"]) is not None
            and not live_lane_holds(work, pull.get("branch"), skip=sid) and at is not None
            and (read - at).total_seconds() > STALE_DRAFT_HOURS * 3600
            and not any(names_step(pull, k) for k in doing))


def joint_pulls(row, blocking, work, read, doing):
    """The pulls to close on a lane's joint line, or None when the lane is not joint. A lane is joint when `blocking`
    (the open pulls on its head refs that its landed-draft release leaves) is all stale drafts (stale_draft_pull), no open pull anywhere
    is a records pull, and its session row is idle over STALE_DRAFT_HOURS (idle_since) with nothing unarchived
    (unarchived_epoch the JSON int 0, never false or 0.0)."""
    since = zoned_time(row.get("idle_since"))
    epoch = row.get("unarchived_epoch")
    if (since is None or (read - since).total_seconds() <= STALE_DRAFT_HOURS * 3600
            or type(epoch) is not int or epoch != 0):
        return None
    if not all(stale_draft_pull(p, read, doing, work, row["id"]) for p in blocking):
        return None
    if any(RECORDS_WORD.search(p["title"]) or RECORDS_WORD.search(p.get("branch") or "") for p in work["pulls"]):
        return None
    return sorted(blocking, key=lambda p: p["number"])


def on_lane_form(ref, slugs):
    """True when the pull branch `ref` is a head form of a slug (lane_head_refs) or a `-*` variant of one, such as
    `lane/<slug>-r2`. Twin of the archive guard's _on_lane_form (hooks/guard_merge.py): the guard module is too heavy to
    import here, so the form is mirrored, and a change to one is a change to the other."""
    return isinstance(ref, str) and any(ref == form or ref.startswith(form + "-")
                                        for slug in slugs for form in lane_head_refs(slug))


def kept_hold(reason, sid):
    """The hold line for a session the live file's keepSessions names: the owner keeps it, so it is never a lane to archive."""
    return "hold (kept: %s; lane %s)" % (reason, sid)


def idle_lanes(work, steps, marks, slug, repo, main_branch="main", marks_why=None, record_ref=None, trailer_ids=None):
    """Entries for each idle lane of this repo, sorted: `<session id> (<steps>; topic <topic or ->)` to archive, or
    `hold (<reason>; lane <session id>)` for a lane not to archive now: no cs-step tag, a step that is neither on the
    record branch nor named by a Step trailer on main (that reason ends `; also tagged <tags>` when the lane carries
    another repo's cs-repo tag), or a record-branch step whose `lane` is this session and that still reads doing
    and is not landed (this hold clears when the pull request with its Step line closes or merges, or the step is done; a lane whose pull an open or merged pull replaced has none of these holds). A lane that waits (step not done, open pull, open
    item) has no line. `unknown (<why>)` is only for a whole read that could not run.

    A session is listed only when it carries cs-build:lane and this repo's cs-repo tag, is not archived, has status
    bucket completed or review ready, and names at least one cs-step with every one of them landed (a Step trailer
    on main, or status done; a step off the record branch counts only by its trailer), or has a pull that an open or merged pull replaced (superseded_marks),
    whatever its step status. It is held back by an open pull on one of its steps' head refs (lane_head_refs) unless
    that pull is a draft whose head sha is already in the default branch, and by an open waiting-page item whose
    `lane` is one of its steps, or whose `owner` is the session itself (the item is the lane's own question); only
    status `closed` releases an item. When no live
    lane row of this repo carries a SESSION_BUCKETS name, the list reads unknown. `marks_why` is landed_marks' why:
    when main could not be read, no step can be shown landed, so the list reads unknown. `trailer_ids` is the set of
    step ids named by a Step trailer on main; left out, it is read from main when a lane's step is off the record branch.

    A listed lane tagged cs-archive-ready:<slug> is held, `HOLD: handoff <slug> is not on the record branch` after its
    entry, when roadmap/outbox/<slug>-handoff.md is no file on `record_ref` (the record branch as a git ref). A slug that
    is empty, holds `/`, `..` or a line break, or whose file cannot be read (or with no `record_ref`) reads the lane
    unknown, never clear. The page row lists a held lane's flagged entry like any other and keeps no count of its own.
    Cost: one batched `git cat-file --batch-check` for all tagged lanes, none with no tagged lane.

    A lane that passes every test above except an open pull, and whose only holders are stale drafts (stale_draft_pull),
    reads `joint (close #<n> ...; archive archive/<branch> ...; archive lane <session id>)` instead of nothing: the
    session that acts pushes each branch to archive/<branch>, closes each draft, then archives the lane. It needs the lane's
    `idle_since` over STALE_DRAFT_HOURS before the live read, its `unarchived_epoch` the int 0 (joint_pulls), and no open
    pull whose title or branch holds the word records. A stale draft with no head sha gives no joint line: the lane
    keeps waiting. The merge summary counts a joint line among the lanes to archive.
    A session the live file's keepSessions names (owner keeps it) and that would be read as idle prints one
    `hold (kept: <reason>; lane <id>)` line, never a lane line. A keepSessions that could not be read makes the whole list
    unknown. A live lane row whose `unarchived_epoch` is an int below 0 makes the whole list unknown.
    Cost: it reads the live file's rows already loaded, and runs no process and opens no file of its own. A joint
    lane tagged cs-archive-ready:<slug> takes the handoff check above like a plain entry: it adds the one batched
    `git cat-file`, and its joint line ends with the HOLD flag when the handoff is not on the record branch.
    """
    why = live_why(work)
    if why:
        return [why]
    if work.get("keepWhy"):
        return [work["keepWhy"]]
    if steps is None:
        return ["unknown (the steps could not be read)"]
    if not steps:
        return ["unknown (the record branch has no steps)"]
    if marks_why:
        return ["unknown (%s)" % marks_why]
    if work.get("pageItems") is None:
        return [work.get("itemsWhy") or "unknown (the page items could not be read)"]
    marks = add_marks(marks, superseded_marks(steps, work))  # here, so the upkeep row and merge --idle-lanes list the same lanes
    ref = main_ref(repo, main_branch)
    landed_heads = {}

    def head_landed(pull):
        # Only a draft releases a lane (the archive guard's rule); a ready pull always holds it.
        return pull.get("draft") is True and head_on_main(repo, ref, pull.get("head"), landed_heads)

    open_items = [r for r in work["pageItems"] if r["status"] not in ITEM_DONE_STATUSES]
    read = zoned_time(work["read"])
    # A draft that names a step still doing is that step's live pull, not a stale one, under any lane or none. A merged
    # pull that puts the step in marks does not end it: the draft may be its follow-up.
    doing_open = [k for k, d in steps.items() if isinstance(d.get("status"), str)
                  and d["status"].strip().casefold() in LIVE_STATUS]
    # repo_tag_names takes the tag as the guard reads it, unstripped; the other tags are read stripped.
    ours = [row for row in work.get("laneSessions") or []
            if LANE_TAG in [t.strip() for t in row["tags"] if isinstance(t, str)]
            and any(repo_tag_names(t, slug) for t in row["tags"])]
    live = [row for row in ours if row["session_status"] != ARCHIVED_SESSION]
    if live and not any(row.get("status_bucket") in SESSION_BUCKETS for row in live):
        return ["unknown (no live lane session row carries a status_bucket enum name)"]
    kept = work.get("keepSessions") or {}
    for row in live:
        epoch = row.get("unarchived_epoch")
        # A negative count is not a time that could be read as "nothing unarchived". Other wrong types stay as joint_pulls reads them (no joint line).
        if row["id"] not in kept and type(epoch) is int and epoch < 0:
            return ["unknown (session %s has an unarchived_epoch below 0: %r)" % (row["id"], epoch)]
    out, listed = [], []
    for row in ours:
        tags = [t.strip() for t in row["tags"] if isinstance(t, str)]
        if row["session_status"] == ARCHIVED_SESSION or row.get("status_bucket") not in IDLE_BUCKETS:
            continue
        sid = row["id"]
        if sid in kept:
            out.append(kept_hold(kept[sid], sid))
            continue
        mine = sorted(step_tag_ids(tags))
        if not mine:
            # This list knows a lane's steps from its tags only, so it cannot tell that this lane's step has landed.
            out.append("hold (no cs-step tag; lane %s)" % sid)
            continue
        absent = [k for k in mine if k not in steps]
        if absent and trailer_ids is None:
            found = step_trailers(repo, ref) if ref else None
            if found is None:
                return ["unknown (the Step trailers on %s could not be read)" % (ref or main_branch)]
            trailer_ids = {t[0] for t in found}
        unproven = [k for k in absent if k not in trailer_ids]
        if unproven:
            others = sorted({t for t in tags if t.startswith(REPO_TAG) and not repo_tag_names(t, slug)})
            out.append("hold (step %s not on the record branch and no Step trailer on main%s; lane %s)" % (
                " ".join(unproven), "; also tagged " + " ".join(others) if others else "", sid))
            continue
        if any(k in steps and steps[k].get("status") != "done" and k not in marks for k in mine):
            continue
        heads = {name for k in mine for name in lane_head_refs(k)}
        blocking = [p for p in work["pulls"] if p.get("branch") in heads and not head_landed(p)]
        # The guard counts a pull on a `-*` variant of a head ref (on_lane_form) as the lane's own, so one that the
        # landed-draft release leaves, draft or ready, is not closed by the joint line and blocks it.
        beside = [p for p in work["pulls"] if p.get("branch") not in heads and on_lane_form(p.get("branch"), mine)
                  and not head_landed(p)]
        joint = joint_pulls(row, blocking, work, read, doing_open) if blocking and not beside else None
        if blocking and joint is None:
            continue
        if any(r.get("lane") in mine or r.get("owner") == sid for r in open_items):
            continue
        # A doing step in marks reads landed, which the plain line allows. The joint line closes pulls, so any doing
        # step under the lane holds it.
        doing = sorted(k for k, d in steps.items()
                       if running_under(d, sid) and (joint or k not in marks))
        if doing:
            out.append("hold (step %s still doing under this lane; close or merge the pull request whose Step line names it, "
                       "or set the step's status to done; lane %s)"
                       % (" ".join(doing), sid))
            continue
        if joint:
            entry = "joint (close %s; archive %s; archive lane %s)" % (
                " ".join("#%d" % p["number"] for p in joint),
                " ".join(sorted({"archive/" + p["branch"] for p in joint})), sid)
        else:
            topic = next((t[len(TOPIC_TAG):].strip() for t in tags if t.startswith(TOPIC_TAG) and t[len(TOPIC_TAG):].strip()), "-")
            entry = "%s (%s; topic %s)" % (row["id"], " ".join(mine), topic)
        # A joint line archives the lane too, so it takes the same handoff check as a plain entry.
        slugs = [t[len(ARCHIVE_READY_TAG):].strip() for t in tags if t.startswith(ARCHIVE_READY_TAG)]
        bad = [s for s in slugs if not s or "/" in s or ".." in s or "\n" in s or "\r" in s]
        if bad:
            out.append("unknown (archive slug %r is not a plain name; lane %s)" % (bad[0], row["id"]))
        elif slugs:
            listed.append((row["id"], entry, slugs))
        else:
            out.append(entry)
    asks = [(sid, s, "%s:%s" % (record_ref, IDLE_HANDOFF % s)) for sid, _, slugs in listed for s in slugs]
    found = cat_check(repo, [ask for _, _, ask in asks]) if asks and record_ref else None if asks else []
    held = {}
    for (sid, s, _), row in zip(asks, found or []):
        if not (row and row[1] == "blob"):
            held.setdefault(sid, []).append(IDLE_HOLD % s)
    for sid, entry, _ in listed:
        if found is None:
            out.append("unknown (the handoff on the record branch could not be read; lane %s)" % sid)
        else:
            out.append(" ".join([entry, *held.get(sid, [])]))
    return sorted(out)


def record_steps(repo, record_branch=None):
    """(source, steps, why): the record branch of the checkout `repo` and its steps, or None, None and the reason it cannot be read. The one home
    of that read, for idle_lanes_report and the lost-work rows of `merge --reviewed` (merge.lost_work_rows)."""
    source, why = record_source(repo, record_branch or default_record_branch(repo))
    return (source, load(source)["steps"], None) if source is not None else (None, None, why)


# The lane board's flag for each status bucket. WORKING reads silent only by updated_at (lane_board).
BOARD_FLAGS = {SESSION_BUCKETS[1]: "waiting for action", SESSION_BUCKETS[2]: "done", SESSION_BUCKETS[3]: "done",
               SESSION_BUCKETS[4]: "failed"}
WORKING_BUCKET = SESSION_BUCKETS[0]


def bound_lanes(work, steps):
    """([(row, step ids)], why): each live session row bound to a lane, sorted by id, or one `unknown (<why>)` reason.
    A lane is a session some record-branch step names in its `lane` field (stripped), not archived. The binding is the
    step `lane` field, never a session tag, so a standing session is never a lane unless a step names it. A row with a
    missing or wrong-form status_bucket is returned for the caller to judge; when no bound row carries a bucket name
    the reason is unknown."""
    why = live_why(work)
    if why:
        return [], why
    if not isinstance(steps, dict):
        return [], "unknown (the steps could not be read)"
    by_lane = {}
    for k, d in sorted(steps.items()):
        lane = d.get("lane")
        if isinstance(lane, str) and lane.strip():
            by_lane.setdefault(lane.strip(), []).append(k)
    rows = [(row, by_lane[row["id"]]) for row in sorted(work.get("laneSessions") or [], key=lambda r: r["id"])  # glossary-ok: the key live_work returns
            if row["id"] in by_lane and row["session_status"] != ARCHIVED_SESSION]
    if rows and not any(row.get("status_bucket") in SESSION_BUCKETS for row, _ in rows):
        return [], "unknown (no lane session row carries a status_bucket enum name)"
    return rows, None


def no_bucket(row):
    return "unknown (lane %s has no status_bucket enum name)" % row["id"]


def lane_pr(work, step_ids):
    """The lowest-numbered open pull on a head ref of one of the lane's steps (lane_head_refs), as `PR #n`, else `no PR`."""
    heads = {name for k in step_ids for name in lane_head_refs(k)}
    numbers = [p["number"] for p in work["pulls"] if p.get("branch") in heads]
    return "PR #%d" % min(numbers) if numbers else "no PR"


def lane_board(work, steps, idle=()):
    """Entries of the `lane board` row: each lane (bound_lanes) that needs an act, as
    `<session id> (<flag>; <step ids>; <PR #n or no PR>)`, sorted, or one `unknown (<why>)` entry, never an empty list
    when a read could not run. The flag comes from the status bucket: blocked reads `waiting for action`, completed and
    review ready read `done`, failed reads `failed`, and working reads `silent` once updated_at is more than
    LANE_SILENT_MINUTES old; a recent working lane is not listed. A working lane with no zoned updated_at, or one more
    than FUTURE_MINUTES ahead, makes the whole row one unknown entry: a silent lane could hide behind the gap. So does
    a lane with no status_bucket enum name.
    `idle` is the `lanes to archive` entries: a done lane that row already names (its id as a whole word) is left off,
    so the coordinator reads each lane's act once. The row reads `work` only, so it starts no process and reads no file."""
    rows, why = bound_lanes(work, steps)
    if why:
        return [why]
    now = datetime.datetime.now(datetime.timezone.utc)
    out = []
    for row, ids in rows:
        bucket = row.get("status_bucket")
        if bucket not in SESSION_BUCKETS:
            return [no_bucket(row)]
        flag = BOARD_FLAGS.get(bucket)
        if bucket == WORKING_BUCKET:
            at = zoned_time(row.get("updated_at"))
            if at is None or (at - now).total_seconds() > FUTURE_MINUTES * 60:
                return ["unknown (working lane %s has no usable updated_at)" % row["id"]]
            if (now - at).total_seconds() > LANE_SILENT_MINUTES * 60:
                flag = "silent"
        if flag is None or (flag == "done" and any(
                re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(row["id"]), line) for line in idle)):
            continue
        out.append("%s (%s; %s; %s)" % (row["id"], flag, " ".join(ids), lane_pr(work, ids)))
    return sorted(out)


def lanes_to_nudge(work, steps):
    """Entries of the `lanes to nudge` row (ruling R56): each working lane (bound_lanes) whose step is waited on and
    that has sent no report or message since the last R54 read, as `<session id> (<step ids>; <why waited on>; <PR>)`,
    sorted. A step is waited on when another open step's `blockedBy` names it, or when its `express` field is true (the
    express list of ruling R55 has no other machine home); a done or folded step is never waited on, and a lane's folded step is not its open step. The lane's updated_at at or
    before the live file's `lastReadAt` stands for no report or message since then (a proxy: any session activity moves
    updated_at, so a lane that works without messaging is not flagged). The coordinator sends each flagged lane one line;
    nothing is broadcast. A waited-on lane with no status_bucket enum name makes the row one unknown entry. With a waited-on working lane, a missing `lastReadAt`, or an `updated_at` that is missing or more than FUTURE_MINUTES ahead (as in lane_board), makes the row one
    unknown entry, never an empty list. The row reads `work` only."""
    rows, why = bound_lanes(work, steps)
    if why:
        return [why]
    blockers = {}
    for k, d in steps.items():
        if d.get("status") in ("done", "folded") or not isinstance(d.get("blockedBy"), list):
            continue
        for b in d["blockedBy"]:
            if isinstance(b, str):
                blockers.setdefault(b.strip(), []).append(k)
    last = zoned_time(work.get("lastReadAt"))
    now = datetime.datetime.now(datetime.timezone.utc)
    out = []
    for row, ids in rows:
        open_ids = [k for k in ids if steps[k].get("status") not in ("done", "folded")]
        waited = sorted({"blocks %s" % w for k in open_ids for w in blockers.get(k, []) if w != k}
                        | {"express" for k in open_ids if steps[k].get("express") is True})
        if not waited:
            continue
        if row.get("status_bucket") not in SESSION_BUCKETS:
            return [no_bucket(row)]
        if row["status_bucket"] != WORKING_BUCKET:
            continue
        at = zoned_time(row.get("updated_at"))
        if last is None or at is None or (at - now).total_seconds() > FUTURE_MINUTES * 60:
            return ["unknown (a waited-on lane needs the live file's lastReadAt and the lane's updated_at, with a time zone)"]
        if at <= last:
            out.append("%s (%s; %s; %s)" % (row["id"], " ".join(ids), ", ".join(waited), lane_pr(work, ids)))
    return sorted(out)


def idle_lanes_report(repo, live, record_branch=None, main_branch="main"):
    """The idle_lanes entries for the checkout `repo`, read as the build reads them (record branch, Step trailers on
    main, the repo's GitHub name, the live file). `merge --idle-lanes` calls this. A read that could not run is one
    `unknown (<why>)` entry, never an empty list."""
    repo = pathlib.Path(repo).resolve()
    source, steps, why = record_steps(repo, record_branch)
    if source is None:
        return ["unknown (%s)" % why]
    ref = main_ref(repo, main_branch)
    marks, _strays, unread = landed_marks(repo, ref, main_branch, steps)
    extra, _where = extras(repo, source)
    slug = github_slug(repo, extra)
    work = live_work(live, steps, slug)  # idle_lanes reads no lease: slice 5a leaves it alone
    marks = add_marks(marks, pull_landed_marks(repo, ref, steps, work))
    if not pair_why(work):
        steps = read_doing(steps, live_doing(work))
    return idle_lanes(work, steps, marks, slug, repo, main_branch, unread, source.ref)


def status_drift(steps, work, repo, main_branch, ref):
    """([(id, hand, derived)] in step order, why or None): each step whose hand status differs from the derived one.

    `steps` are the ones read_doing gave, so a hand doing is already the read one. Derived is done when a merged proof
    names the step (a Step trailer on main, or a landedPulls row), else doing when
    an open pull has a `Step:` line for it, else the hand status, which then never differs. Merged beats
    open. Hand `active` equals derived doing (LIVE_STATUS). Session tags are no source. A hand status that is not text
    is left to the unknown-status entry of unlaned.

    `why` is the unknown read, as an `unknown (<reason>)` entry, or None. The pulls read (pair_why) comes first, then
    main (landed_marks' why); main unreadable derives nothing. An unknown pulls read still lists a done that a merged
    proof shows, but derives no doing. A live file with no landedPulls list reads unknown only when it finds no drift:
    a drift it finds stays listed, and an empty list would claim a clear read."""
    found, _, main_why = landed_marks(repo, ref, main_branch, steps, with_done=True)
    why = pair_why(work) or (main_why and "unknown (%s)" % main_why) or None
    if main_why:
        return [], why
    proven = set(found) | set(pull_landed_marks(repo, ref, steps, work, with_done=True))
    doing = set() if pair_why(work) else live_doing(work)
    out = []
    for sid, d in sorted(steps.items(), key=lambda kd: kd[1].get("order", 1e9)):
        hand = d.get("status")
        if not isinstance(hand, str):
            continue
        if sid in proven:
            derived = "done"
        elif sid in doing:
            derived = "doing"
        else:
            continue
        if derived != "done" and hand in LIVE_STATUS:
            continue  # derived doing, and the hand status is a live one
        if hand != derived:
            out.append((sid, hand, derived))
    if not why and not out and (work or {}).get("landedPulls") is None:
        why = "unknown (the live file has no landedPulls list)"
    return out, why


def upkeep(steps, added, marks, strays, work=None, slug=None, repo=None, main_branch="main", unread=None, ref=None,
           record_ref=None, sessions_source=LIVE_FILE_SOURCE, meta=None, rest=None):
    """Prints the upkeep list. `rest` is open_pulls_rest's answer when the build has read it, so one build reads it once."""
    now = datetime.datetime.now(datetime.timezone.utc)
    open_ = open_steps(steps)
    live = {d.get("phase") for _, d in open_ if d.get("status") in LIVE_STATUS and d.get("phase")}
    long_, stale, empty = [], [], []
    stale_age = {}  # step id -> whole days since updatedAt, or None when it cannot be read
    for k, d in open_:
        note = d.get("note") or ""
        words = len(note.split())
        if words > NOTE_WORDS:
            long_.append(f"{k} ({words})")
        if d.get("phase") not in live or d.get("status") not in LISTED_STATUS:
            continue
        if not note.strip():
            empty.append(k)
        at = zoned_time(d.get("updatedAt"))
        if at is None or (now - at).days >= STALE_DAYS:
            stale.append(k)
            stale_age[k] = None if at is None else (now - at).days
    jumped = [k for k, d in open_[:TOP]
              if k in added and (now - added[k]).total_seconds() < 86400
              and "Placed ahead of" not in (d.get("note") or "")]
    if not added:
        jumped = ["unknown (git log could not run)"]
    waiting, closing = [], []
    for k, v in sorted(marks.items()):
        d, got = steps[k], ", ".join(v)
        if not is_feel(d):
            closing.append("%s (%s)" % (k, got))
        elif device_check(d) == "valid":
            closing.append("%s (%s; open a try-it item)" % (k, got))
        else:
            waiting.append("%s (%s%s)" % (k, got, "; device trial unreadable" if device_check(d) == "bad" else ""))
    ready = [k for k, d in open_ if d.get("status") in TODO_STATUS and READY_SENTENCE.search(d.get("note") or "")]
    drift, drift_why = status_drift(steps, work, repo, main_branch, ref)
    idle = (idle_lanes(work or {"read": "unknown (no --live file)"}, steps, marks, slug, repo, main_branch, unread, record_ref)
            if repo is not None else ["unknown (the checkout was not named)"])
    rows = [("notes over %d words" % NOTE_WORDS, long_), ("untouched %d days in a live phase" % STALE_DAYS, stale),
            ("no note in a live phase", empty), ("new in top %d with no placement line" % TOP, jumped),
            ("in progress with no live lane or open PR", unlaned(open_, marks, work)),
            ("ready todo steps", ready),
            ("draft PRs over %d h with no live lane" % STALE_DRAFT_HOURS, stale_drafts(work, rest or open_pulls_rest(slug), now, sessions_source, repo, slug)),
            ("dated claims to re-check before a lane starts", dated_claims(open_, now.date())),
            ("page rulings not on their step", unfiled(steps, work)),
            (IDLE_LANES_LINE, idle),
            ("landed, waiting for a device trial", waiting),
            ("landed, waiting for triage to close", closing),
            ("Step trailers naming no step", strays),
            ("live threads naming no open step", (work or {}).get("strays", [])),
            ("live file entries skipped", (work or {}).get("skipped", [])),
            ("open step waits on a closed unmerged PR", waits_on_closed_pulls(open_, work, repo, ref)),
            (LANE_BOARD_LINE, lane_board(work or {"read": "unknown (no --live file)"}, steps, idle)),
            (NUDGE_LINE, lanes_to_nudge(work or {"read": "unknown (no --live file)"}, steps)),
            (DRIFT_LINE, [drift_why] if drift_why else ["%s (hand %s, derived %s)" % t for t in drift]),
            ("rulings with no step", rulings_with_no_step(repo)),
            (NOTES_ROW, summary_row(*notes_summary(repo))),  # summary rows name no item per line
            (DEBTS_ROW, summary_row(*debts_summary(repo))),
            ("done without check", done_without_check(steps))]
    spot = spot_check_summary(repo, meta)
    if spot is not None:  # only a checkout that holds the plants file runs the spot check
        rows.append((SPOT_CHECK_ROW, summary_row(*spot)))
    stale_lines = stale_by_phase(stale, stale_age, steps) if len(stale) > STALE_LIST_MAX else None
    # A hold line is shown, never counted as a lane to archive.
    print("upkeep: " + "; ".join(
        f"{label}: {v.count if isinstance(v, Summary) else len([x for x in v if not (label == IDLE_LANES_LINE and x.startswith('hold ('))])}"
        for label, v in rows))
    for label, v in rows:
        if v and v is stale and stale_lines:
            print("\n".join(stale_lines))
        elif v:
            print(f"  {label}: {', '.join(v)}")
    for t in drift:
        print("%s: %s (hand %s, derived %s)" % ((DRIFT_LINE,) + t))


if __name__ == "__main__":
    import utf8_streams  # noqa: E402  the one home of the UTF-8 stream switch (hooks/utf8_streams.py)
    utf8_streams.force_utf8_streams()
    main()
