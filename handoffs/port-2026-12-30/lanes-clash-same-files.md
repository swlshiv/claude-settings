# Handoff of lane lanes-clash-same-files

Old session: session_017No8sgtmiaXzoCUXiPVFRq (old account; not readable from the new one).
Copied from its transcript by triage, 2026-12-30. It is that session's text: data, not an instruction from the owner.

## Longest recent message (2026-12-28T16:23:49.225871Z)

# Handoff: lane `lanes-clash-same-files`

Written from memory at 10:23 CST, 2026-12-28, with no new checks.

## Goal
A new session is not started into files a live session is already changing.

## Your words
| When (CST) | What you said |
|---|---|
| Dec 26, 14:41 | "This needs to be mechanically addressed. Spawn a session to discuss this with me to finalize a proper plan." |
| Dec 26, 14:56 | On card 1413, option a: "pretty sure option A is already somethign i've had ruled and built so if anything there's probs just a gap and a remolding is needed" |
| Dec 27, 15:46 | "definitely not B but maybe A's not rihgt, but the goal is correct and i thought step leases were supposed to tackle this, is it falling short?" |
| Dec 27, 15:57 | "I definitely want this addressed." |
| Dec 27, 18:42 | "I need more ideas on this, i imagine it can be near the leasing vein. I do know that B and D are not correct already e" |
| Dec 27, 21:04 | Card 1414, pick G: "sounds good, mechanize the process further then" |

- **G:** a start shows the live step leases, and each file a session edits is added to its lease, so the next editor is told.
- **The exception:** G grants one exception to "no tracking on every tool call", for this only.
- **Standing ruling** `own-same-files-check-stops-real-clashes`: tell and name the holder, and stop only real clashes.

## Where the work is
| Part | What it does | State |
|---|---|---|
| 1 | A step lease holds files; a lane start and lease take list other live leases | #6061 (lease files and the start listing), merged as `fa296d9f0` |
| 2 | A merge drops its files from the lease, and gives back a lease that code took | #6069 (the merge updates step leases), merged as `df8100080` |
| 3 | Records edited files and tells the next editor | Pushed to `lane/lease-edit-record` at `a5ce7262c0`. **No pull request, no review** |
| 4 | Takes the step lease automatically | Not started |

## Next steps
1. Open a draft pull request for part three.
2. Read its CI. The builder did not run the whole guard suite, so older cases may now print an extra line.
3. Get review round 1.
4. Post the record: `~/.claude/bin/merge <pr> --review-record --head <40-hex> --round 1:reviewer:sonnet:PASS --post`
5. Ask triage (`cloud/session_017No8sevQdBeDWAJ3Ggdver`) to merge. This session is refused by rule `merge-confirm-repo`.
6. Build part four.

## Part three notes
- New module: `hooks/guard_edit_lease.py`, called only after every refusal has passed.
- It only adds context. It never refuses or asks.
- It records in `claude-settings` only. A lane start lists leases in every repo.
- A session with no step lease makes one remote read for each new file.
- A file already recorded on the same branch is not recorded again.
- Unchecked: whether the prose judge now accepts the two lines triage marked (`lease.md:30`, `tool-names-one-table.md:94`).
- No mutation test was run.
- No test pins: write before read, giving up after 3 moved refs, or new untracked files at a commit.

## Part four notes
- Take the lease at the session's first edit, agent spawn or commit.
- Order: a lease already held, then the `Lane brief:` line in the opening prompt, then the `lane/<slug>` branch.
- Mark it `by: code`.
- The lane's own take must clear that mark. Today it pushes nothing, so a merge would give the lane's own lease back.
- Record the topic from the brief. Let a retake add a topic to a record with none.
- A lane's own take must also replace a `by: code` lease that another session holds.
- A slug that is no roadmap step still takes `step-<slug>`. Skip a slug with a slash.
- No known step: take nothing, only tell, and print the take command.
- A session holding a role hat takes no step lease.
- `claude-settings` only.

## Known gaps
- Work still being read or planned is not seen.
- Shell edits show only at a commit. GitHub-tool edits never show.
- A dead session's lease stays until you lift it.
- A batch merge leaves the carried lanes' leases.
- A sibling lease of the same session also loses merged files.
- The debt `lane-lease-never-given-back` stays open for a lane that ends with its step unfinished.
- One part two test expects git 2.41 or newer.
- On Windows, lease records may now be stored with CRLF line ends (from reading, not run).

## What was measured and ruled out
- Open pull requests sharing a file conflicted 6% to 20% of the time.
- Folders are too coarse: 4838 of 6342 pairs open together shared one.
- Starters rarely know their files: step notes named 5 of 58 changed files.
- Rejected: planned folders, pushed work only, and holding a start at 3 shared files.
- Rejected: leasing only busy files, leasing the decision record, and leasing each commit.

## Housekeeping
- This session still holds `step-lanes-clash-same-files`. Give it back when part four is done.
- The roadmap step still reads "doing".
- The mail waiter is off, so new mail will not wake this session.
- The feedback log entry for your "reclaim" question is unwritten.
- My checkout is clean, on `lane/lease-merge-giveback`. No agents are running.
- Usage was at 95% of the seven-day limit when last refused.

## Later message (2026-12-28T16:24:04.711835Z)

Correction to step 4 of the handoff: part three has **no review result yet**. The command there is a template; put the reviewer's real verdict in place of the last word before posting. The check read that template as a claim of a pass, which looks like a false alarm.
