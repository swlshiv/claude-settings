# Gripe loop and the checked ledger push

## Where the sheets live

The consultant works the owner's claude-settings gripes with Sim Manager, the session that holds the sheets. The sheets are plain files on branch `ledger/sim-manager`, under `ledger/`. `bin/push-ledger` pushes them. They are never merged into main.

- `ledger/claude-settings-open-work.md`: the open sheet. Open gripes sit in its gripe section.
- `ledger/claude-settings-done-work.md`: the done sheet. Completed gripes go here.
- `ledger/claude-settings-gripes-owner-decisions.md`: the owner-decisions sheet. Gripes that need the owner go here, with the owner's words by time.

The branch also holds `README.md`, `ledger/group-plans/` and `ledger/handoff/`. The push check allows only those (rule L1, below).

## Gripe ruling

Owner, 2026-11-22:

- **One gripe at a time** (23:16 CST). The consultant asks Sim Manager for the single top-ranked open gripe only.
- **Build what it can settle** (23:16 CST). Agents build a gripe only when the decision is clear, by the 23:34 CST test below, which governs. Lanes do not build gripes. The change merges to main. Sim Manager moves the gripe to the done sheet; the consultant then asks for the next gripe.
- **Three in work at most** (23:16 CST). At most three gripes are in work at once.
- **Owner-needed gripes** (23:16 CST). A gripe that needs the owner goes to the owner-decisions sheet, with the gripe and the consultant's questions. A gripe paused after work began names its branch, PR or commit in that sheet.
- **Gripe questions go only to that sheet** (23:24 CST, owner's option a on where questions go). Gripe questions never go to the page. Owner: "There is no claude-settings page to be managed at this time on this account nor am i asking for one." This narrows rule `questions-go-to-owner` for gripe questions only.
- **Build on a clear decision** (23:34 CST). Owner: "one clear fix is not the bar, just is one option with the context of the gripe make it a clear DECISION (so a slightttly lower bar)". The consultant builds a gripe when, with the gripe's context, the decision is clear, even if several fixes are possible. It lists that build under the report's Done label, so the owner can undo it. A gripe goes to the owner when the decision is not clear, or when the consultant parks it under the 23:36 CST bullet.
- **Park a gripe it should not fix** (23:36 CST). The consultant may park a gripe in the owner-decisions sheet when it judges the gripe one it should not fix on its own, even when the decision is clear. Owner: "i will allow u to decide if a gripe u get feels like one u shudnt fix (like its a bad gripe to fix on ur own even if it has a clear decision) then u can park it in for owner too".

## Why

- Gripes come with context. Owner: "the gripes come with context, you will be able to make informed decisions a good amount of the time to need no further ruling from me on."
- The owner has no claude-settings page to manage at this time on this account, so gripe questions wait in one sheet.
- The ruling gives no reason for the three-gripe cap or for the top-gripe-only pick.

## Rulings on gripes

The worktree-removal rule for the gripe "Worktree removed while its lane ran" is in the record `when-a-worktree-may-be-removed`.

## Ledger push ruling

Owner, 18:21 CST Dec 3, 2026, relayed by the Mac lane's mail:

- on 42a (the five rules, L1 to L5 below): "approved"
- on 42d (the holes review of 42a, with its SHAPE, CITE and L3 changes): "approved for now but i lean towards c at some point soon since the page/branch ought to be the place for it i feel it's just the page has been down for so long"
- "also ensure that it checks the pointers to the plan files that it has kept in its handoff that htey've been read recently so it's aware of what those plan files were to do"

Owner, 23:50 CST Dec 3, 2026 (Mac mail id fb-2350-1), on closing items: "closed items need proof before closing btw else it'll just close everything it's forgotten or that disagrees with potentially stlae rulings on main". The outcome: an item leaves the open sheet only on proof that it is done, never on the push's own say-so or on a ruling that may be stale. Two picks carry that ruling into the check. Both are the Sim Manager's pick, not an owner ruling:

- A `--dropped` reason for an id takes a PR of this repo that is merged or closed, or an owner time with its date. It no longer takes `decision <slug>`, since a decision may be one of the stale rulings the owner named. A dropped plan path keeps its older cites, decision cites included.
- An `owner <h:mm>` cite counts only when that time and its date stand on one line of the owner-decisions sheet. A time alone matches by chance: 356 of the 1,440 clock times are on that sheet, about 1 in 4.

The owner's earlier words that set the outcome, 09:33 CST Dec 2, 2026: "the size is A problem but just if u cut space doesn't mean u stay current, i thought i have very strong enfroced ruligns that all prose needs to always be rewritten/kept current, now, it's fair that if the entire file is like stale and shd just not be referenced that maybe thats a gap in my planning? a one time cleanup for now is for sure approved tho btw, i'd send a planner to determine a route though"

The outcome: text that a session keeps for itself stays current. A stale file is not something a session can lean on.

## Ledger push rules

`bin/push-ledger` runs the check before it commits, and refuses the push when the check returns a problem. Each refusal names the rule, the file and line, and the remedy (`lint/test_check_ledger.py` `CliTests`). Each rule's red tests sit in the class named after it.

- **SHAPE**, the item-line form (`ShapeTests`). Every line of the open sheet that is not blank or a heading is an item line: `- <id> <body> | <lane> | <state> | PR <field>`. A heading is one to six `#` and a space; `#3354 closed` is not one.
  - id: one token. A letter or digit, then letters, digits, `.`, `:`, `_` or `-`.
  - body: any text. It may hold `|`, backticks, `#` or quotes. The check reads the tail from the end of the line.
  - tail: the last three ` | ` fields. Lane and state hold no `|`. The last field is `PR <field>`.
  - PR field: `none`; `<n>`, a PR of this repo; `<repo>#<n>` or `<owner>/<repo>#<n>` with this repo's name, also a PR of this repo; or `<other repo>#<n>`, a PR of another repo, which is not judged. A list joins with `, `. This repo's name is the constant `THIS_REPO`, and `problems(name=...)` overrides it.
  - Refused: a prose line, an indented sub-bullet, a code fence, an item with no id, and an item with no PR field or an empty one.
  - Remedy: write the item form, or move the line's words to the owner-decisions sheet and pass `--dropped <id>=owner <h:mm> <zone> <Mon d>`, with that time and its date on one line of the owner-decisions sheet. L5 counts a bullet with an id even when it is not an item line, so deleting it alone refuses.
  - The done sheet is free bullets. Each id is the first token of a bullet, and its cite sits on that line. The check does not shape-check it.
- **L1**, the file set (`AllowedSetTests`). Allowed: `README.md`, the three sheets, `ledger/group-plans/**` (its `restart/` folder included), and `ledger/handoff/` for the files named in one constant list, six now. Any other file refuses, and so does a symlink or junction anywhere in the folder, and a folder with no `README.md`. The remedy for a stray file is to move it out of the ledger folder.
- **L2**, a plan that no item names (`PlanTests`). A plan under `ledger/group-plans/` that no open item line names refuses. The remedy is `--prune` for a plan that is not in the base tree, and `--prune` with `--dropped <path>=<cite>` for one that is: a pruned plan counts as absent from the folder (L6). The check deletes nothing. `bin/push-ledger` leaves the plan out of the pushed tree and deletes the file only after a push the remote accepted. With `--prune` and no `--push` it prints `would delete <path>` for each plan and deletes nothing. A refused push deletes nothing. `restart/` is exempt.
- **L3**, a PR that is not open (`PrReadTests`). An open item whose PR field names a PR of this repo that is not open refuses. An open item whose field drops a PR of this repo that the base item named, and that is not open, refuses too unless the head field names an open PR of this repo in its place. A not-open PR may change only to an open PR of this repo (the PR that replaced it), and the item stays open. To `none`, to another not-open PR, or kept, it refuses; a field that lists the not-open PR beside the open one refuses until the not-open one goes. The one remedy: move the item to the done sheet with a cite, or name the open PR that replaced it. The open set comes from `merge --reviewed --json`, read once per push.
- **L4**, the byte ratchet (`RatchetTests`). A file over 87,500 bytes may not grow against the base tree (line 0 stands for the whole file). In the open sheet, a line over 2,000 bytes may not grow, matched to its base line by item id, and a new long line counts as growth. In any other file, the sum of the bytes over 2,000 a line may not grow, so a long line cut or split passes. The done sheet and the owner-decisions sheet are exempt (see Readings). The 87,500 is one Read's token cap at 3.5 bytes a token; the 3.5 is unmeasured.
- **L5**, ids kept (`IdTests`). Every item id open at the base is, at the head, in the open sheet, or in a new done entry that has the proof under CITE, or named in `--dropped id=reason`. An old done line of the base frees no id. A `--dropped` entry for an id that is not gone is refused. An id that is still on the open sheet in a line SHAPE refuses is told to fix the line's form; SHAPE still refuses the line. The reasons go into the commit message, with their count.
- **L6**, append-only (`AppendOnlyTests`). The done sheet and the owner-decisions sheet keep every base line. A line may grow in place: the head holds a line that starts with the whole base line. A line that shrinks, changes or vanishes refuses. A heading line (one to six `#` and a space, as under SHAPE) is exempt: a title or heading may be reworded, and a status change on any other line is made by growing the line. A leading BOM on a sheet, at the head or the base, is dropped before any rule reads it. An allowed file in the base tree that the folder lacks refuses unless `--dropped <path>=<cite>` names it. `README.md` has its own L1 refusal, and a stray file removed under L1 is not an L6 case.
- **CITE**, proof for a move (`IdTests`). Each new done entry and each `--dropped` reason of an id carries one proof, under the 23:50 CST Dec 3, 2026 words above. A new done entry is a new bullet together with the new lines under it that are not bullets; one cite anywhere in the entry proves the entry. A line grown in place from a base line is old text, not a new entry (L6 reads it as growth), and no old line is judged again. A new bullet cut short from an old line is new text, and needs its own proof (L6 judges the old line). The proof is one of:
  - `PR <n>` of this repo whose REST state is MERGED or CLOSED. A number that names no pull request, or an open one, refuses as CITE. A read that fails, or that the read budget does not reach, refuses as UNKNOWN, never as a pass.
  - `owner <h:mm> <zone> <Mon d>`, such as `owner 18:21 CST Dec 3`, where that time and that date stand on one line of the owner-decisions sheet at the head. A year in the cite must equal the year the sheet line gives; a cite with no year matches by month and day, and a leading zero on the hour is the same time. A time alone, or a date that is not on the time's line, refuses.
  - A decision cite proves neither. A dropped plan path (a file) keeps its older cites: `PR <n>` of this repo that is not open (a number that names no PR passes), `decision <slug>` naming a file `docs/decisions/<slug>.md` at `origin/main` (`bin/push-ledger` fetches it; a failed fetch leaves the last one), or `owner <time>` whose time appears in the owner-decisions sheet.
- **HANDOFF**, pointers in the handoff (`HandoffTests`). With `--handoff <path>`, each plan under `ledger/group-plans/` that the session handoff names must have been read by that session since its last compaction. A read is a Read tool call on that file, after the last `compact_boundary` in the session's transcript. With no boundary, it counts from the start. A shell `cat` and a quoted plan name are not reads. An unread pointer refuses. The remedy: read it, or drop the pointer from the handoff. A `--transcript` must be named for the handoff's session id. The transcript and boundary lookup reuses `hooks/precompact_handoff.py` `find_transcript` and `_boundary_lines`, and does not copy them.
- **UNKNOWN**, a read that could not run (`PrReadTests`). Five reads can fail: the merge read (`merge --reviewed --json` fails or prints no readable object), the REST read of a cited PR's state, the git read (the base tree, a base file, or the decision list, which includes a decisions folder that does not resolve at `origin/main`), the handoff file, and the session's transcript. Each is UNKNOWN and refuses. The remedy is "retry" or to pass the right path. A failed read never counts as clear.
- **Push owed**, the Stop check (`ledger_owed` in `hooks/precompact_handoff.py`; cases in `hooks/test_precompact_handoff.py` `case_nudge`, ledger section; limit row `ledger-push-owed-minutes` in `hooks/limits.json`; decision `precompact-handoff`, item 19). After each push the remote accepts, with or without `--handoff`, `bin/push-ledger` records the ledger folder and the push time in `<config dir>/state/ledger-push.json` (`CliTests`; a refused push writes none). The marker is local, keyed on the folder and never on the public branch. A session whose handoff names a ledger folder is told the push is owed when a sheet there is newer than the recorded push (or none is recorded) and was edited more than 30 minutes ago. It is told once per sheet time, and the message names `bin/push-ledger`, the folder and branch `ledger/sim-manager`. Until a push of that folder is recorded it is a notice, not a block: the session cannot obey while every checked push is refused. After one, it blocks. The 30 minutes is the Sim Manager's pick (plan question Q3 a), not an owner ruling.

## Readings (Sim Manager's, not owner rulings)

The owner did not rule these. They are Sim Manager's readings.

- `ledger/handoff/` is kept for the named list in L1, not for any file.
- "Read recently" means read since the session's last compaction. A compaction is when a session loses what a plan was for.
- The done sheet and the owner-decisions sheet are exempt from L4. The owner's words live in the owner-decisions sheet. Both only grow, and L6 enforces it.
- L6 lets a line grow in place and never shrink, so a status note appended to a line keeps what the owner or a session wrote there.

## Cost

The check runs once per push (not pinned), inside `bin/push-ledger`, before the commit. It is not a hook, a timer or a new process beyond the reads below. `lint/test_check_ledger.py` `CostTests` pins the check at one git process and one merge-tool read. The transcript scan is not pinned.

- REST reads of PR state: at most one per distinct PR that a new done entry or a dropped id's reason cites, none for an old line, pinned by `lint/test_check_ledger.py` `test_each_new_cited_pr_is_read_once_and_old_cites_are_not_read`. They go through `read_pr_states`, with the repo named, up to `PR_READ_MAX` PRs and within `PR_READ_BUDGET` seconds; a PR past either limit is UNKNOWN, and a count of more new PRs than the cap or the budget reaches is pinned by `test_more_new_prs_than_the_read_cap_or_budget_leave_the_rest_unknown`. `PR_READ_MAX` is 200 PRs and `PR_READ_BUDGET` is 120 seconds: our own cap, unmeasured, with no source. The reads add no process beyond each read's own `gh` start, no timer, no log and no file.

- Files read: the head folder (the sheets and the plan files), the base tree through one git process (pinned by `lint/test_check_ledger.py` `CostTests`), and, with `--handoff`, the handoff file and its session transcript.
- Git starts by the check: one, `git cat-file --batch`, kept open for the base tree, the base files and the decision list at `origin/main`.
- Git starts by `bin/push-ledger` (not pinned): a fetch of main, a fetch of the ledger branch and one rev-parse, then the check's one. After a clean check (not pinned): one hash-object per file, one mktree per folder and one for the root, one diff-tree, and with `--push` one commit-tree and one push.
- Merge-tool read: at most one, `merge --reviewed --json`, and only when an open item names a PR or a dropped plan path cites one. It is `merge --reviewed`'s own gh calls, which this check does not count.
- Transcript scan: one, only with `--handoff`.
- The marker: one small JSON read and one small file write (a temp file and a replace) per accepted push, about 2.7 pushes an hour. No process, timer or log.
- The Stop check (the Push owed rule), per Stop in any session: one stat of the marker and one read of the handoff. A handoff that names path tokens adds up to 40 tokens, each climbed up to 5 folders, 2 stats a folder. A folder holding `README.md` and `ledger/` also loads `lint/check_ledger.py` for the sheet names, reads the marker (when it exists) and stats the three sheets. The once-per-sheet-time key `ledger_mtime` sits in the existing `nudge.json`. No process, timer, log or new file. Pinned by `case_nudge` (a handoff that names no folder reads no sheet and opens no marker, with one stat of it).
- Ledger refs as no home: the filter in `_list_refs` runs on the ref list the slow path already reads, so it adds no git start (`hooks/test_feedback_inbox.py` `CostTests` pins the git starts per Stop).

## Unguarded

- Narrative packed into an item line, up to the 2,000-byte line limit. SHAPE and L4 pass it.
- A session that stops pushing, and whose handoff names no ledger folder. The Push owed check reads only a session whose handoff names one, so any other session is never told.
- A plan moved into `ledger/group-plans/restart/` leaves L2. L6 still sees the old path leave the folder.
- A PR cite on a dropped plan path that names no PR: only "not open" is checked there. A done entry or a dropped id is held to MERGED or CLOSED.
- A done entry's cite that names a real PR which has nothing to do with the item. The check reads the PR's state, not its subject.
- A cite with several PR numbers passes when one of them is merged or closed, as on main. The others are not judged.
- A sub-bullet under a proven bullet rides that bullet's proof, since an entry is a bullet with the lines under it.
- An owner line added to the owner-decisions sheet in the same push can prove a cite in that push. This is the Sim Manager's pick, not an owner ruling.
- A heading used as free text. L6 exempts heading lines on the done sheet and the owner-decisions sheet, so words put in a heading may be reworded away.
- A deleted duplicate done line. A head line that starts with a base line keeps it, so deleting one of two identical done lines passes.

## Old script, exception and later route

- The old untracked `push-ledger.py`, outside the repo, is deleted by Sim Manager when this merges. No guard is built for it.
- `ledger/sim-manager` is the named exception to decision `memory-is-never-a-rulings-only-home` (memory is never a ruling's only home), which bars a standing per-session record branch. A ledger ref is no home: `ruling_home._list_refs` drops each ref whose branch name, after `refs/heads/` or `refs/remotes/<remote>/`, starts with `LEDGER_REF_PREFIX` or with `archive/` plus it (the ledger branches and their archive copies, numbered ones included), so a closed note's file home, a memory `home:` line and a step home do not resolve on one. The match is anchored, not any path segment, so a lane branch such as `fix/ledger/x` keeps its homes. This is the Sim Manager's reading of decisions gripe-loop and memory-is-never-a-rulings-only-home, and the anchored match is the Sim Manager's pick after a refuter consult, not an owner ruling. Open point: a lane that names its branch `ledger/<slug>` would lose its homes.
- The planner measured on Dec 4 that the change refuses none of today's inbox items: 280 items, none closed, none with a home under `ledger/`, and no memory `home:` line that names a ledger path. Two open notes, fb-1010-1 and fb-1036-8, name the ledger as a home only in their text. No guard reads that text, so they need a hand rehome, which this change does not do.
- `hooks/question_form.py` `past_rulings` still reads `## Open gripes` bullets on the ledger sheets as past rulings. This change leaves it, and it is a separate question for the owner.
- The later route is 42c, the record branch or the page. The owner leans to it in the 42d words above.

Kind: process
Home: rule:questions-go-to-owner
Home: lint/check_ledger.py
Home: bin/push-ledger
Landed 2026-11-22 (gripe rules). Ledger push ruled 2026-12-03 18:21 CST.
