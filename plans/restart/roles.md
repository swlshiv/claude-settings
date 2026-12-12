# Restart: Roles lane (claude-settings), written 14:05 CST Nov 29 2026, at the 95% stop

## Restart prompt
You are the Roles lane on repo swlshiv/claude-settings, started by the new Sim Manager session on Windows. You run in Lane role on Sonnet. Owner questions go to Sim Manager only, never to a question box.
First:
1. Make a fresh worktree of swlshiv/claude-settings from origin/main. Fetch the branches `cull-dead-records` and `ledger/sim-manager`.
2. Read this file, then from branch `ledger/sim-manager` (folder of this file's parent): cull-draft-brief.md, cull-dead-list.md, cull-rules-audit.md and restart/roles-rr-4108.md. Read nothing on a Mac path.
3. Do the one open act below (#4108). Start nothing else unless Sim Manager feeds it.

## Open PRs and branches
- **#4108, the decision cull draft.** Branch `cull-dead-records`, head 724d3769dfa1ed84098a5b4cf34793701f2cbdf3. It stays a DRAFT for the owner: never mark it ready, never merge it.
  - It holds two commits. ca6f8848f5 deletes record express-batch-per-act. 724d3769df rewrites three sentences of record cull-rules, each quoting the owner:
    - line 11 tightened (12:34 CST Nov 29, "approved");
    - the cull-order sentence follows pick 14a (21:29 CST Nov 28, "approved");
    - the time-box sentence is deleted (12:20 CST Nov 29, "approved").
  - Round-1 review (reviewer haiku): FAIL, F1. The review record is printed in roles-rr-4108.md but not yet posted. Post it first, as a PR comment.
  - Next act (owner 12:58 CST Nov 29, typed in Sim Manager's chat). He answered the option "Keep it: one line moves into the newer record. Nothing is lost, and the cull bends \"deletes only\" once." with "yeah leave this in for now".
    1. Move the sunset sentence from the deleted record express-batch-per-act, line 15 (read it with `git show origin/main:` on that record), word for word, into record express-batch.
    2. Quote his answer, with its time, in the PR body as the grant for the one non-delete.
    3. In cull-rules line 11, restore the words "fully" and "with nothing left to say", unless he says otherwise.
    4. Run the proofs: `python3 lint/check_silent_undo.py --upstream origin/main --head HEAD --strict` (now on main), `python3 lint/hook_catalog.py --concepts --check`, no A or R rows under docs/decisions, cheap-lints.
    5. Push. Spawn a fix verifier (Sonnet, brief opens `Round 2 of 3 (fix check)`). Post its record with `merge 4108 --review-record`, then report to Sim Manager.
  - Before step 1, merge main into the branch: #4106 landed since the branch was cut.
- **#4106, the lost-quote check:** MERGED 13:29 CST Nov 29 (7c0be00915). Nothing left.
- **#4102, the owed notes:** MERGED 11:07 CST Nov 29 (15135e287f). Nothing left.

## Owner's open questions for this lane
- None open. Two items wait on him or Sim Manager:
  - The 16 cites of candidate slugs in child repos (degen, home, home-live), listed in cull-dead-list.md. They are parked for him, as work in other repos.
  - The cull-rules audit lists 6 stale lines beyond the three changed. Sim Manager brings it to him. Change none until he rules.
- Lean, not a feed: concept pages show each ruling's own date and mark the oldest. The 3-line answer was sent. No build.

## Rules that govern
- No growth check and no size budget (owner 19:09 CST Nov 25).
- Pick 14a: pages, then the cull, then splits per concept.
- No splits, moves or renames in the cull, except the one move granted above.
- No write to the record branch or the ruled store (triage's lease).
- At most 2 `merge --ready` passes at once (five once drove the load to 182 on 15 CPUs).
- His reading of "No history in the tree" (12:20 CST Nov 29): rewrite in place, never keep old rules marked superseded.

## Unstarted (each waits)
- PR 3924 waits on PR 4016 and Sim Manager's word.
- PR 1c (E8) waits on the owner.
- R0b rest (`fb-1837-1`) waits on Sim Manager's feed.
- Debt reply-judge-log-review is due 2026-11-30.

## Merge-flow facts (proven this session)
- Ready: `merge N --ready` in the background, then read its output whole, then `gh pr ready N --repo swlshiv/claude-settings`, one PR per command. A check-in follows, at most 55 min out.
- Before merging, read all-jobs-passed by REST on the live head. Then run `merge N --confirm --head <full sha>` through `verdict`, in the background.
- A `--body-file` path must be a file written in an earlier command, with no variable in the path.
- PR CI `checks` took about 42 min (several runs, this session).
