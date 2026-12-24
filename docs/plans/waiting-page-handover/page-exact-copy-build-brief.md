# Build brief: the page's git copy is exact by machine

Branch: `build/page-exact-copy`, started from docs/page-git-lockstep (87d6b741053, the ruling's record), then merge origin/main once.

Owner, 19:11 CST Dec 23, 2026, on an export whose records a session picked by hand: "that's very wrong it should just be mechanically correct". This is the stopgap until lane off-artifacts makes every write go to git (decision page-moves-off-claude-artifacts).

A refuter read the design and said `revise`; this is the revised design.

## Build
1. `skills/waiting-page/export_page.py --from-session` for the waiting page, with `--out`, `--account`, `--allow-empty`, `--page` and `--no-commit` as today. The script finds this session's own transcript (`$CLAUDE_CODE_SESSION_ID`; reuse `find_transcript` in hooks/swlshiv_precompaction.py or move it to one home; a session that changed folder has several copies). It reads from the end (`tail_records` in lint/_transcript.py; these files reach 288 MB). It takes the newest full set of `db_list` results, one chain per collection of the six, unpacks the saved files itself, and exports them. The session picks and types nothing.
2. It refuses, writes nothing and says why in one line, unless each collection's cursor chain ended empty, each file's document count equals the result's `count`, no document came back `tooLarge`, every list is of the registered page, and no list ran with `asLevel`.
3. Age: refuse a set whose first list is older than the last commit on the copy folder, except a repeat of the set that commit used (Banchi runs it twice to finish a delete).
4. Lists run by a subagent sit in another transcript: refuse, and say so.
5. Page id: the tool uses the page's UUID, the registry holds the short id, which is the same UUID in base58. Put the decoder in `lint/layout.py` beside `artifact_id`, so both forms compare equal everywhere that function is used.
6. Account: with no `--account`, print the label that the link names, and delete nothing, as today.
7. The hand-made folder (`--fetched`) is refused for a single waiting-page export with `--out`, when the session's transcript can be read. `--all`, `--check` and `--merge --live` keep it. Where no transcript is found (the cloud is unread), the folder form still runs and prints that the copy is unproven.
8. `export_check` in hooks/feedback_guard.py (the Stop check for a stale copy) is blind to the new tool: it compares the UUID with the short id, and does not read `db_write_files`. Fix both, and add `db_write_files` to the shaped tool verbs in lint/_transcript.py.
9. Text: `skills/waiting-page/reference/copies-and-accounts.md` steps 2 and 3, the script's header, debt page-copy-lags-the-page (add the hand-picked export and what now stops it), and the last sentence of the "By machine" line in the record.

Not in this change: deleting from git the 529 closed items that the page already dropped. The record says a document missing from the fetch stays.

## Cost to state in the record
One transcript read per export, no new process, no timer, no hook added.

## Cases, each red on the old code
Whole set exports; a chain cut short; a count that differs; a missing collection; another page's list; an older set after a newer one, and the newest wins; a set older than the last copy commit; the same set twice; a subagent's lists; a hand-made folder refused; the same folder with no transcript, allowed and marked unproven; `--all` and `--merge` unchanged; base58 and UUID forms equal, and a malformed id equals nothing; export_check sees a `db_write_files` write by UUID; a document whose text looks like a tool result is data.
Never put real page text in a fixture. The repo is public.

The Mac is busy: runs go to GitHub on a push-triggered `ci/` branch, as the owner allows ("Verified: none: sent to CI, the Mac is busy"). Keep the red run for the `Red-run:` trailer.
Report: succinct, big rocks only.
